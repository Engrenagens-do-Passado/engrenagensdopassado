"""Compare PS1 campaign RAM, performance and exact scanout hashes.

Timing and sound come only from normal playback. Fixed cadence builds remove
overlay and wall-clock sound to compare every logical tick at the same camera.
The report intentionally contains no frames, samples or installation data.
"""
import hashlib
import json
from pathlib import Path
import re
import sys
from statistics import mean

from report import build, entries, only, read

HANDOFF = 1643
TICKS = HANDOFF + 840


def check_session(text, *, clock=1):
    if (clock not in (1, 8) or only(text, 'ENG_CLOCK')['multiplier'] != clock
            or only(text, 'ENG_DEV32')['ram_banks'] != 16
            or 'ENG_BUS banks=16 dma_mib=8 cpu_only_mib=24 otc=ok' not in text
            or 'ENG_GEARS ready=1' not in text or 'ENG_STEPS handoff tick=1643 ' not in text
            or 'ENG_OBS end hud=1 ticks=840 hash=2216468728 dropped=0' not in text
            or re.search(r'(?:dropped|underruns)=[1-9]|MEM_FAIL|Abort at', text)):
        raise ValueError('Campaign incomplete, different replay or incorrect machine')


def scanout(text):
    check_session(text)
    done = only(text, 'CAMPAIGN_DONE')
    values = re.findall(r'^ENG_CHECK tick=(\d+) fnv=([0-9a-f]{8})$', text, re.M)
    if (done['frames'] != TICKS or done['fields'] < TICKS or done['dropped'] or
            [int(t) for t, _ in values] != list(range(1, TICKS+1))):
        raise ValueError('Incomplete or unordered scanout')
    return [value for _, value in values], done['fields']


def compare_frames(original, compact):
    before, fields0 = scanout(original)
    after, fields1 = scanout(compact)
    for i, (a, b) in enumerate(zip(before, after, strict=True), 1):
        if a != b:
            raise ValueError(f'Image mismatch at tick {i} ({a} and {b})')
    return dict(matching_ticks=len(before), original_fields=fields0, compact_fields=fields1,
                fnv_list_sha256=hashlib.sha256(bytes.fromhex(''.join(before))).hexdigest())


def sound(text):
    cues = entries(text, 'ENG_AUDIO')
    if [v['line'] for v in cues if 'line' in v] != list(range(11)):
        raise ValueError('Dialogue sequence incomplete')
    handoff = only(text, 'ENG_AUDIO handoff')
    drain = only(text, 'ENG_AUDIO drained')
    end = only(text, 'ENG_AUDIO end')
    if (handoff['lines'] != 11 or handoff['queued']+handoff['music_left'] != 1052192
            or drain['samples'] != 1841336 or drain['underruns'] or not end['contacts']
            or end['spu_live'] != end['permanent']
            or sorted(v['free'] for v in cues if 'free' in v) != list(range(17))):
        raise ValueError('Incomplete music, audio leak or missing contact')
    return dict(music_samples=drain['samples'], underruns=drain['underruns'],
                music_bytes=handoff['queued']+handoff['music_left'], dialogue=handoff['lines'],
                contacts=end['contacts'], permanent_spu_bytes=end['permanent'])


def phase(stats):
    if not stats:
        raise ValueError('No telemetry for this phase')
    return dict(windows=len(stats), hud_peak_kib=max(v['ram_kib'] for v in stats),
                last_hud_kib=stats[-1]['ram_kib'], resident_peak_bytes=max(v['resident'] for v in stats),
                last_resident_bytes=stats[-1]['resident'],
                fps_window_mean=round(mean(v['fps10'] for v in stats)/10, 2),
                update_mean_us=round(mean(v['update_us'] for v in stats), 1),
                draw_mean_us=round(mean(v['draw_us'] for v in stats), 1))


def validate_pcm(pcm, video):
    # PSoXide clocks 263 lines x 2172 cycles. Each CPU run may finish a few
    # cycles past its deadline. Use elapsed cycles and the exact pipe count.
    fields, cycles = video['frames'], video['cycles']
    if (fields <= 0 or not fields*2172*263 <= cycles < (fields+1)*2172*263
            or pcm['samples'] != video['pairs'] or abs(pcm['samples']*768-cycles) >= 768
            or not 0 < pcm['active'] <= pcm['samples'] or not 0 < pcm['peak'] <= 32768):
        raise ValueError('Missing SPU output or incorrect audio duration')


def playback(text, *, clock=1):
    check_session(text, clock=clock)
    gate = only(text, 'CAMPAIGN_LOCK')
    if (gate['blocked'], gate['fields']) != (1, 180):
        raise ValueError('Standalone launch did not stay locked')
    stats, memory = entries(text, 'ENG_STATS'), entries(text, 'ENG_MEMORY')
    ticks = [row['replay_tick'] for row in stats]
    if (not ticks or ticks[0] > 60 or ticks[-1] < TICKS-60 or ticks != sorted(ticks)
            or len(stats) != len(memory) or any(r-l > 90 for l, r in zip(ticks, ticks[1:]))):
        raise ValueError('Incomplete or unordered telemetry')
    video = only(text, 'ENG_VIDEO')
    frames = video['frames']
    if abs(frames-2*TICKS) > 60:
        raise ValueError('Replay duration outside the expected range')
    pcm = only(text, 'CAMPAIGN_PCM')
    validate_pcm(pcm, video)
    pcm['cycles'] = video['cycles']
    bank = only(text, 'CAMPAIGN_BANK')['sha256']
    if not re.fullmatch('[0-9a-f]{64}', str(bank)):
        raise ValueError('Invalid audio bank hash')
    closed = only(text, 'ENG_INTRO closed')
    if closed['captions'] != 2047:
        raise ValueError('Missing captions')
    return dict(intro=phase([r for r in stats if r['replay_tick'] <= HANDOFF]),
                gameplay=phase([r for r in stats if r['replay_tick'] > HANDOFF]),
                audio=sound(text), pcm=pcm, bank_sha256=bank, fields=frames, slot_bytes=closed['available'],
                opening_bytes=only(text, 'ENG_INTRO ready=1')['bytes'],
                vram_peak_bytes=max(x['vram_bytes'] for x in memory),
                spu_peak_bytes=max(x['spu_bytes'] for x in memory),
                cpu_high_peak_bytes=max(x['cpu_only'] for x in memory))


def check_faces(text):
    """Check each parity's overflow accounting without assuming that it was needed."""
    rows = entries(text, 'ENG_FACE_BUDGET')
    if [row['phase'] for row in rows] != ['intro', 'room']:
        raise ValueError('Missing or duplicate packet phase')
    result = {}
    for row, limit, slot in zip(rows, (2250, 2000), (40, 32), strict=True):
        phase = row['phase']
        charge = 128*slot+16
        peak = row['peak']
        base = row['base']
        amount = row['extra_a']+row['extra_b']
        maximum = ((limit-base+127)//128)*charge
        arenas = [e[phase] for e in entries(text, 'ENG_ARENA') if phase in e]
        if (not 0 < peak <= limit or row['capacity'] != limit or not 0 < base < limit
                or arenas != [row['list_bytes']]
                or row['list_bytes'] <= 2*base*slot or row['dropped']
                or any(x % charge or not 0 <= x <= maximum
                       for x in (row['extra_a'], row['extra_b']))
                or row['held'] % charge or not 0 <= row['held'] <= amount
                or (peak <= base and amount) or
                max(row['extra_a'], row['extra_b']) < ((peak-base+127)//128)*charge):
            raise ValueError(f'Invalid packet budget for {phase}')
        result[phase] = row
    return result


def check_disc(text, *, fixed=False):
    """Check the order, deadlines, physical transfers and reuse of the two banks."""
    disc = only(text, 'ENG_SCENE_DISC')
    motion = only(text, 'ENG_MOTION')
    starts = entries(text, 'ENG_SCENE_BEGIN')
    done = entries(text, 'ENG_SCENE_READY')
    order = [4, 5, 0, *range(6, 19), 1, *range(19, 25), 2, 3]
    events = re.findall(r'^ENG_SCENE_(BEGIN|READY) ', text, re.M)
    if ('ENG_SCENE_ERROR' in text or [i['part'] for i in starts] != order
            or events != ['BEGIN', 'READY']*len(order)
            or [i['part'] for i in done] != order or motion['blocks'] != 21
            or motion['returned'] != disc['windows'] or motion['holds']
            or disc['windows'] != 2*65536 or disc['ring'] != 65536
            or disc['ram_audio'] != 1052192 or (not fixed and only(text, 'ENG_CD')['dropped'])):
        raise ValueError('Incomplete scene CD, wrong audio residence or blocking wait')
    lba = 32
    by_id = {}
    last_tick, queued, margin = -10, 0, []
    for start, end in zip(starts, done, strict=True):
        tag = start['part']
        length, output = start['bytes'], end['output']
        sectors = (length+2047)//2048
        if (start['lba'] != lba or end['transferred'] != sectors*2048 or not 0 < length
                or not 0 < output or end['pages'] != (output+8191)//8192
                or end['packed'] > end['pages'] or end['holds'] or not end['dma']
                or not 0 < end['peak'] <= disc['ring'] or end['fields'] <= 0
                or not last_tick <= start['tick'] <= end['tick']
                or not queued <= start['queued'] <= end['queued'] <= disc['ram_audio']):
            raise ValueError(f'Invalid scene transfer or audio cursor for part {tag}')
        if tag >= 4:
            index = tag-4
            if (not 44 < length == output <= 65536 or length % 4 or end['packed']
                    or start['dst'] != index % 2*65536 or (index and start['tick'] < (index-1)*80)
                    or end['tick'] >= index*80):
                raise ValueError(f'Late or overlapping animation window {index}')
            if index:
                margin.append(index*80-end['tick'])
        else:
            expected = (94352, 573440, 163840, 163840)[tag]
            if output != expected or start['dst'] < start['live_end']:
                raise ValueError(f'Overlapping actor or wrong room size for part {tag}')
        lba += sectors
        last_tick, queued = end['tick'], end['queued']
        by_id[tag] = start, end
    anchor = disc['anchor']
    slot = only(text, 'ENG_INTRO closed')['available']
    first = by_id[2][0]['dst']
    handoff = only(text, 'ENG_STEPS handoff')
    if (lba != 32+disc['sectors'] or anchor+disc['span']+disc['tail'] != slot
            or by_id[1][0]['dst'] != anchor or by_id[1][1]['tick'] >= HANDOFF-128-128-48-32
            or first != by_id[3][0]['dst'] or first+163840 != by_id[0][0]['dst']
            or by_id[0][0]['dst']+94352 != anchor+disc['span']
            or by_id[0][0]['tick'] < 80 or by_id[1][0]['tick'] < 1120
            or by_id[2][0]['tick'] < max(1600, only(text, 'ENG_PRELOAD')['tick'])
            or by_id[2][1]['tick'] >= HANDOFF or by_id[3][0]['tick'] < HANDOFF
            or handoff['dropped'] or (not fixed and by_id[3][1]['queued'] <= by_id[3][0]['queued'])):
        raise ValueError('Unsafe scene handoff or stalled music')
    physical = sum(p['transferred'] for p in done)
    fields = sum(p['fields'] for p in done)
    return dict(extents=len(order), motion_blocks=motion['blocks'], boot_polls=motion['boot'],
                packets=check_faces(text), music_bytes=disc['ram_audio'],
                holds=motion['holds'], physical_bytes=physical, fields=fields,
                decoded_bytes=sum(p['output'] for p in done),
                compressed_pages=sum(p['packed'] for p in done), dma_hsync=sum(p['dma'] for p in done),
                ring_bytes=disc['ring'], allocated_motion_bytes=disc['windows'],
                ring_peak=max(p['peak'] for p in done), full_stops=sum(p['stops'] for p in done),
                min_motion_lead_ticks=min(margin), cell_lead_ticks=HANDOFF-by_id[2][1]['tick'],
                hall_start=by_id[3][0]['tick'], hall_ready=by_id[3][1]['tick'],
                kib_per_second=round(physical*33868800/(2172*263)/fields/1024, 2),
                worst_gap_hsync=max(p['gap'] for p in done), dropped=only(text, 'ENG_CD')['dropped'] if not fixed else 0)


def check_load(text, *, fixed=False):
    """Check both the data digest and the values read back from reused record handles."""
    expected = only(text, 'CAMPAIGN_LOAD')
    start = only(text, 'ENG_LOAD_BEGIN')
    end = only(text, 'ENG_LOAD_END')
    records = only(text, 'ENG_LOAD_RECORDS')
    disc = only(text, 'ENG_SCENE_DISC')
    ready = [r for r in entries(text, 'ENG_SCENE_READY') if r['part'] == 3]
    if (end['bytes'] != expected['bytes'] or end['bytes'] != 5*1024*1024
            or len(ready) != 1 or start['tick'] <= ready[0]['tick'] or start['queued'] < ready[0]['queued']
            or start['ring'] != 65536 or end['returned'] != 75344
            or end['digest'] != expected['digest'] or end['witness'] != expected['witness']
            or end['pages'] != 640 or end['fields'] <= 0 or start['lba'] != 32+disc['sectors']
            or not HANDOFF < start['tick'] < end['tick'] < TICKS
            or not 0 < end['peak'] <= start['ring'] < start['reserved'] == end['returned']
            or not 0 < end['dma'] or (not fixed and not start['queued'] < end['queued'] <= 1052192)):
        raise ValueError('Wrong background data, retained memory or stalled music')
    count = end['pages']*records['batch']
    if (records['created'] != count or records['released'] != count or count != 81920
            or records['batch'] != 128 or (not fixed and only(text, 'ENG_CD')['dropped'])
            or records['live'] or not 0 < records['worst_build'] <= records['build_us']
            or not 0 < records['worst_release'] <= records['release_us']
            or records['worst_batch'] < max(records['worst_build'], records['worst_release'])):
        raise ValueError('Incomplete or inconsistent record recycling')
    # Use the actual NTSC field duration of the selected PSoXide machine.
    seconds = end['fields']*2172*263/33868800
    rate = end['bytes']/1024/seconds
    if rate > 301:
        raise ValueError('CD exceeded the 2x transfer budget')
    return dict(start=start, end=end, records=records, seconds=round(seconds, 3),
                kib_per_second=round(rate, 2),
                create_us_per_record=round(records['build_us']/count, 3),
                release_us_per_record=round(records['release_us']/count, 3))


def compare_loads(normal, fast):
    for key in ('bytes', 'pages', 'digest', 'witness', 'returned'):
        if normal[key] != fast[key]:
            raise ValueError(f'Different workload at 8x for {key}')


def check_preload(player, preload, rooms, handoff):
    """Check the measured live spans, including the borrowed audio prefix."""
    if (preload['pages'] != 128 or preload['poses'] != 128
            or preload['bytes'] != 128*59*24 or preload['cache'] != 7*2*59*24
            or not 0 < preload['packed'] < preload['bytes']
            or not 0 < preload['turns'] < 220*59*24
            or not 512*1024+2*59*24 <= preload['queued'] <= handoff['queued']
            or not 0 < preload['tick'] < HANDOFF
            or player['projected'] != 426*16
            or player['player_tail']+player['projected']+preload['cache']+preload['turns']+
               preload['bytes']+32+((426*20+767*14+3) & ~3)+12 != player['room_offset']):
        raise ValueError('Invalid in-place player or room preload')
    if rooms is None:
        return
    if (rooms['tick']-preload['tick'] != rooms['pages']
            or not 0 < preload['tick'] < rooms['tick'] < HANDOFF
            or rooms['pages'] != 48 or rooms['raw'] != rooms['pages']*8192
            or rooms['scratch'] != 4+64*54*2+2*rooms['pages']+8192
            or not 0 < rooms['slot'] < rooms['raw']
            or player['room_offset']+rooms['raw'] != player['player_slot']+rooms['slot']
            or player['player_tail']+player['projected'] < rooms['scratch']):
        raise ValueError('Invalid in-place player or room preload')


def compare_playback(original, compact, *, compact_clock=1, stream=False):
    before, after = playback(original), playback(compact, clock=compact_clock)
    if before['audio'] != after['audio'] or before['bank_sha256'] != after['bank_sha256']:
        raise ValueError('Audio activity differs between profiles')
    pattern = r'^ENG_(?:OBS tick=|PATH ).+$'
    trace = re.findall(pattern, original, re.M)
    if len([s for s in trace if s.startswith('ENG_OBS')]) != 28 or trace != re.findall(pattern, compact, re.M):
        raise ValueError('Motion or route mismatch')
    if before['slot_bytes'] != 3*1024*1024 or not (after['opening_bytes']+32768 <=
            after['slot_bytes'] < before['slot_bytes']):
        raise ValueError('Opening pool not fully released')
    after['arena'] = entries(compact, 'ENG_ARENA')
    def event(name):
        items = [row for row in after['arena'] if name in row]
        if len(items) != 1:
            raise ValueError(f'Expected one arena event for {name}')
        return items[0]
    first, release, opening = event('first_room'), event('rooms_free'), event('uploads')
    room = event('room')
    retained = 0
    if stream:
        after['disc'] = check_disc(compact)
        disc = only(compact, 'ENG_SCENE_DISC')
        retained = disc['span']+disc['tail']
        gap = only(compact, 'ENG_STEPS handoff')['available']
        if (gap != room['opening_free']+disc['tail']+first['remaining']
                or disc['span'] != event('player_slot')['room_offset']+163840+94352):
            raise ValueError('Incomplete release after scene streaming')
    if room['opening_free']+retained != after['slot_bytes']:
        raise ValueError('Incomplete opening release')
    tail = 0
    if 'staging_used' in room:
        if not 0 < room['room'] == room['staging_used'] <= event('intro')['intro']:
            raise ValueError('Room packets exceed the released intro command space')
        player = event('player_slot')
        after['preload'] = only(compact, 'ENG_PRELOAD')
        after['rooms'] = None if stream else only(compact, 'ENG_ROOMS')
        check_preload(player, after['preload'], after['rooms'], only(compact, 'ENG_AUDIO handoff'))
        tail = player['player_tail']
    elif room.get('texture_free', 0)+room['room'] != 512*1024:
        raise ValueError('Invalid texture reuse')
    initial = tail if stream else 160*1024+tail
    if (first['companion_work']+first['remaining'] != first['first_room']
            or first['first_room'] != initial or release['rooms_free'] != initial+224*1024
            or release['returned']+first['remaining'] != release['rooms_free']
            or opening['uploads']+opening['body'] != after['opening_bytes']
            or opening['body']+opening['cache']+opening['scratch']+
                only(compact, 'ENG_INTRO ready=1')['available'] != after['slot_bytes']):
        raise ValueError('Inconsistent room or actor reclamation')
    return before, after


def compare_assets(original, compact, atlas, mask):
    if len(original) != 40960 or compact != original[8192:12288]:
        raise ValueError('Different ADPCM effect')
    glyphs = b''.join(b'\x10\xc2' if v & (1 << bit) else b'\x00\x00'
                      for v in mask for bit in range(8))
    if len(atlas) != 32768 or len(mask) != 512 or glyphs != atlas[16384:24576] or any(atlas[24576:]):
        raise ValueError('Different chapter or launcher glyphs')
    return dict(effect_saved=len(original)-len(compact), atlas_saved=len(atlas)-len(mask))


def sample_costs(text):
    cases = entries(text, 'ENG_CYCLE_BENCH')
    if ([c['mode'] for c in cases] != [0, 1, 2] or
            any(c['count'] != 220 or c['group'] != 5 or not 0 < c['max_us'] <= c['total_us']
                for c in cases) or cases[0]['hash'] != cases[2]['hash']
            or cases[1]['hash'] == cases[0]['hash']):
        raise ValueError('Incomplete, mistimed or inconsistent cycle samples')
    return {name: dict(c, mean_us=round(c['total_us']/c['count'], 1))
            for name, c in zip(('sequential', 'stride17', 'cold'), cases, strict=True)}


def memory_savings(before, after):
    """Count .text once, inside the executable footprint. Keep live bytes separate."""
    saved = dict(static_bytes=before['static_bytes']-after['static_bytes'],
                 text_bytes=before['text_bytes']-after['text_bytes'],
                 opening_bytes=before['opening_bytes']-after['opening_bytes'],
                 low_heap_gain_bytes=after['low_heap_capacity_bytes']-before['low_heap_capacity_bytes'])
    for stage in ('intro', 'gameplay'):
        for name, field in [('peak_kib', 'hud_peak_kib'), ('last_kib', 'last_hud_kib'),
                            ('peak_bytes', 'resident_peak_bytes'), ('last_bytes', 'last_resident_bytes')]:
            saved[stage+'_'+name] = before[stage][field]-after[stage][field]
    if any(saved[k] <= 0 for k in ('static_bytes', 'low_heap_gain_bytes', 'opening_bytes',
                                    'intro_peak_bytes', 'gameplay_peak_bytes', 'gameplay_last_bytes')):
        raise ValueError('Compact profile must reduce startup and live RAM against its reference')
    return saved


def compression_report(original, raw, short, normal):
    """Compare alternate encodings with the same authored replay and CD speed."""
    variants = {}
    for name, text in (('raw', raw), ('rle32', short), ('rle128', normal)):
        _, run = compare_playback(original, text, stream=True)
        disc = run['disc']
        variants[name] = dict(sectors=disc['physical_bytes']//2048, packed=disc['compressed_pages'],
                              output_bytes=disc['decoded_bytes'], fields=disc['fields'],
                              active_seconds=round(disc['fields']*2172*263/33868800, 3),
                              cell_lead_ticks=disc['cell_lead_ticks'], min_motion_lead_ticks=disc['min_motion_lead_ticks'],
                              opening_fps=run['intro']['fps_window_mean'], gameplay_fps=run['gameplay']['fps_window_mean'])
    if (variants['raw']['packed'] or len({v['output_bytes'] for v in variants.values()}) != 1
            or any(v['sectors'] > variants['raw']['sectors'] for v in variants.values())):
        raise ValueError('Incorrect raw profile, larger disc or different scene output')
    return variants


def summarize(root, cycles=False, fast_log=None, *, stream=False, load=False, compression=False):
    def log(name):
        return read(root/name/(name+'.log'))

    result = dict(scanout=compare_frames(log('fixed-original'), log('fixed-compact')))
    if cycles or 'ENG_CYCLE_BENCH' in log('fixed-compact'):
        result['cycle_costs'] = sample_costs(log('fixed-compact'))
    result['assets'] = compare_assets(*((root/variant/name).read_bytes()
                                        for name in ('audio.bin', 'atlas.bin')
                                        for variant in ('original', 'compact')))
    before, after = compare_playback(log('original'), log('compact'))
    for name, data in [('original', before), ('compact', after)]:
        result[name] = data
        data.update(build(root/name))
    result['saved'] = memory_savings(before, after)
    if fast_log is not None:
        _, fast = compare_playback(log('original'), read(fast_log), compact_clock=8)
        result['compact_8x'] = dict(fast, clock=8)
    if stream or load or compression:
        normal = log('steps-cd')
        fixed = log('fixed-steps-cd')
        guard = only(normal, 'CAMPAIGN_CORRUPT')
        if guard != dict(rejected=1, fields=180, workspace=0):
            raise ValueError('Invalid media was not safely rejected')
        result['corrupt'] = guard
        result['stream_scanout'] = compare_frames(log('fixed-original'), fixed)
        result['fixed_disc'] = check_disc(fixed, fixed=True)
        if cycles:
            result['stream_cycle_costs'] = sample_costs(fixed)
        _, cd = compare_playback(log('original'), normal, stream=True)
        cd.update(build(root/'steps-cd'))
        result['stream'] = cd
        result['stream_saved'] = memory_savings(before, cd)
        if compression:
            result['compression'] = compression_report(log('original'), read(root/'steps-cd/raw.log'),
                                                       read(root/'steps-cd/rle32.log'), normal)
        if fast_log is not None:
            _, fast = compare_playback(log('original'), read(root/'steps-cd/fast.log'), compact_clock=8, stream=True)
            result['stream_8x'] = dict(fast, clock=8)
    if load:
        normal = log('load')
        fixed = log('fixed-load')
        result['load_scanout'] = compare_frames(log('fixed-original'), fixed)
        check_disc(fixed, fixed=True)
        result['fixed_load'] = check_load(fixed, fixed=True)
        _, data = compare_playback(log('original'), normal, stream=True)
        data.update(build(root/'load'))
        data['background'] = check_load(normal)
        result['load'] = data
        if fast_log is not None:
            trace = read(root/'load/fast.log')
            _, fast = compare_playback(log('original'), trace, compact_clock=8, stream=True)
            fast_load = check_load(trace)
            # The expected page sequence comes from the launcher. Compare
            # across clocks as well so a different workload cannot pass.
            compare_loads(data['background']['end'], fast_load['end'])
            result['load_8x'] = dict(fast, clock=8, background=fast_load)
    return result


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    fast_log = folder/'compact/fast.log' if '--fast' in sys.argv[2:] else None
    metrics = summarize(folder, '--cycles' in sys.argv[2:], fast_log, stream='--stream' in sys.argv[2:],
                        load='--load' in sys.argv[2:], compression='--compression' in sys.argv[2:])
    (folder/'campaign.json').write_text(json.dumps(metrics, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(metrics['saved']))
    print(json.dumps(metrics['scanout']))
