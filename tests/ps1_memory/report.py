"""Extract reproducible, unit-labelled memory measurements from the Linux logs."""
from pathlib import Path
import argparse
import hashlib
import json
import re
from statistics import mean
from compare import read_log

# Same approximation as the game's HSync-based overlay.
HSYNC_MS = 0.064


def read(path):
    data = path.read_bytes()
    return data.decode('utf-16' if data.startswith(b'\xff\xfe') else 'utf-8')


def entries(text, tag):
    return [dict((k, int(v) if v.removeprefix('-').isdecimal() else v) for k, v in
                 re.findall(r'([a-z0-9_]+)=(-?\w+)', line))
            for line in text.splitlines() if line.startswith(tag+' ')]


def only(text, tag):
    rows = entries(text, tag)
    if len(rows) != 1:
        raise ValueError(f'Expected one {tag}, found {len(rows)}')
    return rows[0]


def build(path):
    layout = json.loads(read(path/'layout.log'))
    linker = read(path/'out/helengine_ps1.map')
    code = re.search(r'^\.text\s+0x[0-9a-f]+\s+(0x[0-9a-f]+)', linker, re.M)
    if code is None:
        raise ValueError(f'{path} missing text section')
    return dict(text_bytes=int(code[1], 16), static_bytes=layout['static_footprint'],
                low_heap_capacity_bytes=layout['heap_capacity'],
                exe_payload_bytes=layout['exe_payload_size'],
                template_sha256=hashlib.sha256((path/'out/helengine_ps1.ps-exe').read_bytes()).hexdigest())


def tour(path, filename):
    log = read(path/filename)
    stats = entries(log, 'ENG_STATS')
    memory = entries(log, 'ENG_MEMORY')
    done = only(log, 'HALL_DONE')
    scene = only(log, 'ENG_TOUR')
    if not stats or not memory or done['dropped'] or scene['dropped']:
        raise ValueError(f'{path} incomplete trace or dropped sector/triangle')
    record = dict(build(path), clock=only(log, 'ENG_CLOCK')['multiplier'],
                  windows=len(stats), hud_peak_kib=max(x['ram_kib'] for x in stats),
                  resident_peak_bytes=max(x['resident'] for x in stats),
                  update_mean_us=round(mean(x['update_us'] for x in stats), 1),
                  draw_mean_us=round(mean(x['draw_us'] for x in stats), 1),
                  fps_window_mean=round(mean(x['fps10'] for x in stats)/10, 2),
                  peak_triangles=scene['peak'], display_intervals=done['frames'],
                  vram_peak_bytes=max(x['vram_bytes'] for x in memory),
                  spu_peak_bytes=max(x['spu_bytes'] for x in memory),
                  cpu_high_peak_bytes=max(x['cpu_only'] for x in memory))
    if entries(log, 'ENG_STREAM'):
        cd = only(log, 'ENG_STREAM')
        if (cd['ok'], cd['pages']) != (1, 31):
            raise ValueError(f'{path} incomplete CD')
        record['cd'] = dict(cd, total_ms=round(cd['total']*HSYNC_MS, 3),
                            including_reset_ms=round(cd['boot']*HSYNC_MS, 3))
    return record


def page_costs(log):
    costs = entries(log, 'MEM_PAGE')
    # Older logs have one MEM_LIVE record without a size sweep.
    if costs and [v['slots'] for v in costs] != [8, 16, 32, 64, 128]:
        raise ValueError('Missing allocator page size')
    for v in costs:
        one = 12+v['slots']*(64+4)
        high = ((200+v['slots']-1)//v['slots'])*one
        if (v['updates'], v['replaced'], v['kept'], v['one'], v['high'], v['shrunk'], v['final']) != (
                1000, 50, 150, one, high, one, 0):
            raise ValueError('Allocator leaked, failed to shrink or measured another workload')
        for field in ('create', 'free'):
            v[field+'_50_ms'] = round(v[field]*HSYNC_MS/v['updates'], 5)
        v['cold_200_ms'] = round(v['cold']*HSYNC_MS, 3)
        v['trim_ms'] = round(v['trim']*HSYNC_MS, 3)
        v['total_200_bytes'] = high+v['metadata']
    cycles = entries(log, 'MEM_CYCLE')
    if cycles:
        if [v['slots'] for v in cycles] != [v['slots'] for v in costs]:
            raise ValueError('Incomplete page cycle sweep')
        for page, cycle in zip(costs, cycles):
            if cycle['rounds'] != 128 or cycle['count'] != 200:
                raise ValueError('Incorrect cycle workload')
            page['cold_200_mean_ms'] = round(cycle['cold']*HSYNC_MS/cycle['rounds'], 5)
            page['trim_to_one_mean_ms'] = round(cycle['trim']*HSYNC_MS/cycle['rounds'], 5)
    return costs


def probe(folder):
    report = {}
    for manifest in sorted(folder.glob('*.json')):
        log = read(manifest.with_suffix('.log'))
        rows = json.loads(read(manifest))
        results = entries(log, 'MEM_STREAM')
        if only(log, 'BENCH_DONE')['dropped'] or len(results) != len(rows) or \
                only(log, 'MEM_END')['cases'] != len(rows):
            raise ValueError(f'Incomplete probe in {folder}')
        for index, (row, result) in enumerate(zip(rows, results)):
            if (index, row['size'], row['sum'], row['output'], row['ring']) != (
                    result['id'], result['bytes'], result['sum'], result['output'], result['ring']):
                raise ValueError(f'Failed probe verification {manifest} #{index}')
            row.update(result, total_ms=round(result['total']*HSYNC_MS, 3),
                       worst_decode_ms=round(result['worst']*HSYNC_MS, 3))
        report[manifest.stem] = rows
        pages = page_costs(log)
        if 'allocator' not in report:
            churn = entries(log, 'MEM_CHURN')
            for v in churn:
                for field in ('create', 'free'):
                    v[field+'_batch_ms'] = round(v[field]*HSYNC_MS/v['batches'], 4)
            report['allocator'] = dict(live=only(log, 'MEM_LIVE'), batches=churn,
                                       limits=only(log, 'MEM_CHECK'), pages=pages)
    if not report:
        raise ValueError(f'No measurements in {folder}')
    return report


def summarize(folder, baseline=None, probe_dir=None):
    result = dict(source=str(folder.resolve()), hsync_ms=HSYNC_MS)
    cases = probe_dir if probe_dir else folder/'probe'
    if cases.is_dir():
        result['experiments'] = probe(cases)
    if (folder/'hall').is_dir():
        result['direct'] = tour(folder/'hall', 'hall-1-1.log')
        result['raw'] = tour(folder/'stream', 'raw-1-1.log')
        result['compressed'] = tour(folder/'stream', 'stream-1-1.log')
        if result['raw']['cd']['sum'] != result['compressed']['cd']['sum']:
            raise ValueError('The CD payloads are different')
        if 'MEM_GATES templates=2 corrupt=2 stable=1' not in read(folder/'guards.log'):
            raise ValueError('Missing startup guard checks')
        checks = {'direct': folder/'fixed-hall/hall-1-1.log',
                  'compressed': folder/'fixed-stream/stream-1-1.log'}
        if baseline:
            checks['control'] = baseline/'fixed-base/run-1.log'
            result['control'] = tour(baseline/'control', 'run-1.log')
        frames, pcm, _ = read_log(checks['direct'])
        fixed = {}
        for name, log in checks.items():
            scanouts, audio, fields = read_log(log)
            if scanouts != frames or audio != pcm:
                raise ValueError(f'Playback mismatch in {name}')
            fixed[name] = fields
        result['deterministic'] = dict(scanouts=len(frames), pcm_hash=pcm,
                                       pcm_stereo_samples=450560, display_intervals=fixed)
    if 'experiments' not in result and 'direct' not in result:
        raise ValueError('Expected a complete tour or a diagnostic')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--probe', type=Path)
    args = parser.parse_args()
    summary = summarize(args.folder, args.baseline, args.probe)
    output = args.folder/'results.json'
    output.write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    print(output)
