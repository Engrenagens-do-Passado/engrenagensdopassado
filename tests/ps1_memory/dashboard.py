"""Build a self-contained PS1 report from checked campaign logs, never from footage."""
import argparse
from html import escape
import json
from pathlib import Path

import campaign_report as report


def number(value, places=0):
    return f'{value:,.{places}f}'.translate(str.maketrans(',.', '.,'))


def table(caption, headings, rows):
    headers = ''.join(f'<th scope="col"><button type="button">{escape(title)}</button></th>'
                      for title in headings)
    body = []
    for label, *values in rows:
        if len(values)+1 != len(headings):
            raise ValueError(f'Wrong number of columns for {label}')
        cells = ''.join(f'<td data-n="{n}">{number(n, d)}</td>' for n, d in values)
        body.append(f'<tr><th scope="row">{escape(label)}</th>{cells}</tr>')
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="{escape(caption)}">'
            f'<table><caption class="sr">{escape(caption)}</caption><thead><tr>{headers}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def render(root, fast):
    fast_path = root/'compact/fast.log' if fast else None
    data = report.summarize(root, fast_log=fast_path, load=True, compression=True)
    profiles = [('Referência', 'original', 'original/original.log'),
                ('Compacto', 'compact', 'compact/compact.log'),
                ('CD', 'stream', 'steps-cd/steps-cd.log'),
                ('CD + carga', 'load', 'load/load.log')]
    if fast:
        profiles += [('Compacto 8×', 'compact_8x', 'compact/fast.log'),
                     ('CD 8×', 'stream_8x', 'steps-cd/fast.log'),
                     ('CD + carga 8×', 'load_8x', 'load/fast.log')]
    points, summary = [], []
    for label, key, filename in profiles:
        trace = report.entries(report.read(root/filename), 'ENG_STATS')
        points.append([[p['replay_tick'], p['ram_kib'], p['fps10']/10, p['draw_us']/1000, p['update_us']/1000]
                       for p in trace])
        for name, title in [('intro', 'Abertura'), ('gameplay', 'Controle')]:
            m = data[key][name]
            summary.append([label+' · '+title, (m['hud_peak_kib'], 0), (m['last_hud_kib'], 0),
                            (m['fps_window_mean'], 2), (m['update_mean_us']/1000, 2), (m['draw_mean_us']/1000, 2)])
    original, compact, cd = (data[n] for n in ('original', 'compact', 'stream'))
    binary = []
    for title, key in [('Reserva estática', 'static_bytes'), ('Código .text', 'text_bytes'),
                       ('Dados da abertura', 'opening_bytes'), ('Heap na RAM baixa', 'low_heap_capacity_bytes')]:
        binary.append([title, (original[key], 0), (compact[key], 0), (cd[key], 0), (cd[key]-compact[key], 0)])
    runs = []
    for title, key in [('Sem RLE', 'raw'), ('RLE 32', 'rle32'), ('RLE 128', 'rle128')]:
        row = data['compression'][key]
        runs.append([title, (row['sectors'], 0), (row['packed'], 0),
                     (row['active_seconds'], 3), (row['cell_lead_ticks'], 0)])
    background = data['load']['background']
    extra = ''
    if fast:
        clock = data['load_8x']
        rate = number(clock['background']['kib_per_second'], 2)
        fps = number(clock['gameplay']['fps_window_mean'], 2)
        extra = (f'<p>A 800% de CPU, a mesma carga atingiu <b>{rate} KiB/s</b>. '
                 f'O CD continuou a 2× e a partida teve média de {fps} FPS.</p>')
    rec, end = background['records'], background['end']
    cdlog = report.read(root/'steps-cd/steps-cd.log')
    starts, stops = (report.entries(cdlog, event) for event in ('ENG_SCENE_BEGIN', 'ENG_SCENE_READY'))
    extents = []
    for left, right in zip(starts, stops, strict=True):
        tag = left['part']
        name = ['Acompanhante e comandos', 'Personagem', 'Cela', 'Salão'][tag] if tag < 4 else f'Poses {tag-3:02}'
        extents.append([name, (left['tick'], 0), (right['tick'], 0), (left['lba'], 0),
                        (right['transferred']//2048, 0), (right['output'], 0), (right['peak'], 0)])
    checks = (data['scanout'], data['stream_scanout'], data['load_scanout'])
    if len({item['fnv_list_sha256'] for item in checks}) != 1:
        raise ValueError('Non-matching scanout proof')
    stream = cd['disc']
    values = dict(
        MIB=number(cd['static_bytes']/1048576, 2), SAVED=number(compact['static_bytes']-cd['static_bytes']),
        REF=number(original['static_bytes']/1048576, 2), RAM=number(compact['static_bytes']/1048576, 2),
        INTRO=number(cd['intro']['hud_peak_kib']), PLAY=number(cd['gameplay']['hud_peak_kib']),
        LAST=number(cd['gameplay']['last_hud_kib']), RATE=number(background['kib_per_second'], 2),
        SECONDS=number(background['seconds'], 2), CREATED=number(rec['created']),
        RELEASE=number(background['release_us_per_record'], 2), CREATE=number(background['create_us_per_record'], 2),
        COST=number(rec['worst_batch']/1000, 2), RETURNED=number(end['returned']),
        AUDIO=number(cd['audio']['music_bytes']), FRAMES=number(checks[0]['matching_ticks']),
        SECTORS=number(stream['physical_bytes']//2048), BLOCKS=number(stream['extents']),
        FREE=number(stream['allocated_motion_bytes']), MARGIN=number(stream['min_motion_lead_ticks']),
        GAME=number(cd['gameplay']['fps_window_mean'], 2), GAMEOLD=number(compact['gameplay']['fps_window_mean'], 2),
        LOADED=number(data['load']['gameplay']['fps_window_mean'], 2),
        EXE=cd['template_sha256'], HASH=checks[0]['fnv_list_sha256'], TRACE=escape(str(root)),
        FAST='' if fast else 'hidden disabled', LOADFAST=extra, POINTS=json.dumps(points, separators=(',', ':')),
        STAGES=table('Métricas por fase', ['Perfil e fase', 'Pico KiB', 'Final KiB', 'FPS', 'Update ms', 'Draw ms'], summary),
        MEMORY=table('Memória em bytes', ['Bytes', 'Referência', 'Compacto', 'CD', 'CD − compacto'], binary),
        RUNS=table('Compressão no CD', ['Método', 'Setores', 'Páginas RLE', 'Tempo s', 'Folga da cela'], runs),
        LIST=table('Transferências da cena', ['Dados', 'Início', 'Fim', 'LBA', 'Setores', 'Saída B', 'Pico da fila B'], extents))
    html = Path(__file__).with_name('dashboard.html').read_text(encoding='utf-8')
    for key, value in values.items():
        token = '@@'+key+'@@'
        if token not in html:
            raise ValueError(f'Missing placeholder {key}')
        html = html.replace(token, value)
    if '@@' in html:
        raise ValueError('Unresolved template token')
    return html, data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('measurement', type=Path)
    parser.add_argument('--fast', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    root = args.measurement.resolve(strict=True)
    target = (args.output or root/'memoria.html').resolve()
    if target.suffix.lower() != '.html' or target.exists() or target.with_suffix('.json').exists():
        parser.error('Choose a fresh .html output and matching .json path')
    html, metrics = render(root, args.fast)
    target.with_suffix('.json').write_text(json.dumps(metrics, indent=2)+'\n', encoding='utf-8')
    target.write_text(html, encoding='utf-8')
    print(target)
