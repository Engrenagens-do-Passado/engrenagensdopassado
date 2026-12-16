"""Build and launch the Nintendo 64 conformance cartridge for Steps."""
import argparse
from pathlib import Path
import re
import shlex
import subprocess

import gears
from review_host import ssh_host
import review_profile

ROM_MAGIC = bytes.fromhex('80371240')
TRACK_SLOT = b'ENG:N64:PROBE2'.ljust(4 + 8 * gears.STEPS_TICKS, b'\0')


def check_pad(log):
    if 'ENG_GAMEPLAY ready tick=1643 stage=3 live=1' not in log:
        raise ValueError('Missing N64 handoff')
    rows = [tuple(map(int, row)) for row in re.findall(
        r'^ENG_PAD keys=(\d+) tick=(\d+) lx=(-?\d+) ly=(-?\d+) x=(-?\d+) z=(-?\d+)$',log,re.M)]
    if (len(rows)<3 or any(rows[0][i] or rows[-1][i] for i in (0,2,3))
            or not any(x or y for _,_,x,y,_,_ in rows[1:-1])
            or rows[0][4:] == rows[-1][4:]):
        raise ValueError(f'Gopher64 did not move and release the stick: {rows}')
    return dict(start=rows[0][4:], end=rows[-1][4:], releaseTick=rows[-1][1])


def opening_clock(log, ticks, rate, marker='ENG_AV'):
    """Keep hardware playback time separate from the capture host's clock."""
    clocks = re.findall(rf'^{marker} elapsed_us=(\d+) played_us=(\d+)$', log, re.M)
    if len(clocks) != 1:
        raise ValueError('Missing N64 audio clock')
    elapsed, audio = map(int, clocks[0])
    period = 1_000_000 / rate
    if not ticks*period <= audio < (ticks+2)*period or abs(elapsed-audio) > 2*period:
        raise ValueError(f'N64 A/V clock mismatch: elapsed={elapsed} audio={audio}')
    return dict(elapsedUs=elapsed, playedUs=audio)


def check_campaign(log, capture=False, expected_ticks=None):
    """Verify the same inputs, camera, controls and HUD as the shared replay."""
    import campaign_replay
    # Validate both campaign profiles including ticks between rendered frames.
    verdict, = campaign_replay.RESULT.findall(log)
    ticks,controls,state,frames,seen,triangles,ok = map(int,verdict)
    checkpoints = {1260:(1766896881,451916930,2133256275),
                   2064:(3346998816,4244293899,317213414)}
    if ticks not in checkpoints or expected_ticks is not None and ticks!=expected_ticks:
        raise ValueError('Unexpected campaign length')
    inputs,simulation,hud = checkpoints[ticks]
    if re.findall(r'ENG_ACTIONS mask=(\d+) hud=(\d+)',log)!=[('31',str(hud))]:
        raise ValueError('Unexpected action or HUD state at the campaign checkpoint')
    steps = ['ENG_SEGMENT end=opening ', 'ENG_FLOW opening=1643 stage=3',
             'ENG_GAMEPLAY ready tick=1643 stage=3 live=0', 'ENG_PLAY_STATS ',
             'ENG_PLAY_AV ', 'ENG_PROBE end ']
    positions = [log.find(s) for s in steps]
    if min(positions)<0 or positions!=sorted(positions):
        raise ValueError('Missing or out-of-order N64 gameplay transition')
    look = [tuple(map(int,row)) for row in
            re.findall(r'^ENG_LOOK tick=(\d+) held=([01]) weight=(\d+)$',log,re.M)]
    if (len(look)<4 or [r[:2] for r in look[:4]]!=[(1096,1),(1107,1),(1208,0),(1219,0)]
            or not 0<look[0][2]<look[1][2]==256 or not 256>look[2][2]>look[3][2]==0):
        raise ValueError(f'N64 ceiling camera mismatch: {look}')
    sound = re.findall(r'^ENG_PLAY_AUDIO contacts=(\d+) voices=(\d+) prompts=(\d+)$',log,re.M)
    if len(sound)!=1 or not int(sound[0][0]) or sound[0][1:]!=('7','1'):
        raise ValueError('Missing gameplay audio events')
    materials, = re.findall(r'^ENG_PLAY_MATERIALS player=(\d+) companion=(\d+) patches=(\d+) tiles=(\d+)$',
                             log,re.M)
    player,companion,patches,tiles = map(int,materials)
    if not (750<=player<=768 and 460<=companion<=480 and patches==152 and 0<tiles<=255):
        raise ValueError('Missing N64 campaign materials')
    if ((controls,state,seen,ok)!=(inputs,simulation,31,1)
            or not 0<frames<=ticks or triangles<frames):
        raise ValueError('N64 replay differs from the shared campaign checkpoint')
    result = dict(ticks=ticks,presented=frames,dropped=ticks-frames,controls=controls,state=state,
                  visible=seen,triangles=triangles,hud=int(re.search(r'ENG_ACTIONS mask=31 hud=(\d+)',log)[1]),
                  interest=dict(zip(('first','full','release','returned'),[row[0] for row in look[:4]])),
                  materials=dict(player=player,companion=companion,patches=patches,tiles=tiles),
                  contacts=int(sound[0][0]),audioClock=opening_clock(log,ticks,30,'ENG_PLAY_AV'))
    if capture:
        result['transition'], = map(float,re.findall(r'^ENG_TRANSITION_TIME ([\d.]+)$',log,re.M))
        result['shots'] = [[int(t),float(when)] for t,when in
                           re.findall(r'^ENG_PLAY_TIME (\d+) ([\d.]+) \d+$',log,re.M)]
    return result


def campaign_memory(log, studios_only, capacity):
    """The N64 panel already counts shared RDRAM, including the framebuffer."""
    from campaign_memory import MemoryProfile
    samples = []
    for line in log.splitlines():
        if line.startswith('ENG_FMV '):
            phase = 'studios'
        elif line.startswith('ENG_MENU_STATS ') and not studios_only:
            phase = 'menu'
        elif line.startswith('ENG_PLAY_STATS ') and not studios_only:
            phase = 'gameplay'
        elif line.startswith('ENG_STATS ') and not studios_only:
            phase = 'opening'
        else:
            continue
        size = re.search(r'\bram_kib=(\d+)\b', line)
        if not size:
            raise ValueError('Missing shared RAM in N64 panel sample')
        samples.append((phase, dict(ram=int(size[1])*1024)))
    phases = ('studios',) if studios_only else ('studios','opening')
    if not studios_only and 'ENG_MENU ready=' in log:
        phases = ('studios','menu','opening')
    if not studios_only and 'ENG_PLAY_STATS ' in log:
        phases += ('gameplay',)
    return MemoryProfile(capacity, capacity).summarize(samples, phases)


def steps_image(image):
    from steps_harness import inputs
    track = inputs()
    if image.count(TRACK_SLOT) != 1 or len(track)+4 != len(TRACK_SLOT):
        raise ValueError('Rebuild the Steps harness for Nintendo 64')
    return image.replace(TRACK_SLOT, b'STP2'+track, 1)


def stats_atlas():
    """Store the fixed 5x7 labels and cells in the two unused campaign UI rows."""
    from hud_font import glyphs
    table = glyphs()
    names, cells = bytearray(320*16), bytearray(320*16)
    for row, name in enumerate(('FPS', 'RAM', 'TRIS', 'DROP', 'DRAW')):
        for col, char in enumerate(name):
            for y, bits in enumerate(table[char]):
                for x in range(5):
                    if bits & (16 >> x):
                        names[(10*row+y)*32+6*col+x] = 255
    for char, rows in table.items():
        for y, bits in enumerate(rows):
            for x in range(5):
                if bits & (16 >> x):
                    cells[(ord(char)-32)*64+8*y+x] = 255
    return names, cells


def prepare(work, campaign=False):
    from PIL import Image, ImageDraw, ImageFont
    fs = work / 'filesystem'
    fs.mkdir(parents=True, exist_ok=True)
    (fs / 'gears.bin').write_bytes(gears.blank_slot(False))
    if campaign:
        from n64_opening import SIZES, blank
        for name in SIZES:
            (fs / name).write_bytes(blank(name))
    else:
        (fs / 'steps.bin').write_bytes(TRACK_SLOT)
    # Pre-render diagnostic text in the native Helengine UI texture format.
    image = Image.new('L', (320, 6*16))
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype('consolab.ttf', 12)
    for i, line in enumerate((review_profile.profile('gopher64').label,
            'ENGRENAGENS  /  STEPS  /  N64', 'USE O LANCADOR DO PROJETO',
            'TESTE DE MOVIMENTO E CAMERA', '840 PASSOS VERIFICADOS', 'DIVERGENCIA NO REPLAY')):
        if campaign and i in (3, 4):
            line = ('C I N Z A S', '14 ANOS APÓS O DIA E')[i-3]
        width = round(font.getlength(line))
        if width > 310:
            raise ValueError(line)
        x = 315-width if not i else (320-width)//2
        draw.text((x, i*16), line, font=font, fill=255)
    labels = bytearray(image.tobytes())
    if campaign:
        names, cells = stats_atlas()
        labels[320*16:320*32] = names
        labels[320*80:] = cells
    (fs / 'labels.bin').write_bytes(labels)


def template(path, campaign=False):
    data = path.read_bytes()
    if campaign:
        from n64_opening import SIZES, blank
        if (not data.startswith(ROM_MAGIC) or data[32:52]!=b'Engrenagens Campaign'
                or any(data.count(blank(name))!=1 for name in SIZES)):
            raise ValueError('Expected the locked campaign cartridge')
        gears.check_template(data, False)
        return data
    if not data.startswith(ROM_MAGIC) or data[32:49] != b'Engrenagens Steps' or data.count(TRACK_SLOT)!=1:
        raise ValueError('Expected the Engrenagens Steps diagnostic cartridge')
    gears.check_template(data, False)
    return data


def run_remote(host, rom, mode):
    runner = Path(__file__).with_name('n64_linux.py').read_text(encoding='utf-8')
    command = shlex.join(['python3', '-B', '-c', runner, mode])
    result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', '--', host, command],
                            input=rom, stdout=subprocess.PIPE)
    log = result.stdout.decode(errors='replace')
    if result.returncode:
        raise RuntimeError(f'Gopher64 exited with {result.returncode}: {log[-1000:]}')
    return log


def launch(rom, host):
    from menu_assets import cover_tile
    from steps_harness import verify_probe
    image = steps_image(gears.session_image(rom, cover_tile(), False))
    if 'ENG_N64 blocked' not in run_remote(host, rom, 'locked'):
        raise ValueError('The unpatched ROM did not stay locked')
    print('ENG_BUILD gopher64', review_profile.profile('gopher64').label)
    log = run_remote(host, image, 'test')
    print(log, end='')
    verify_probe(log)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('pack', 'check', 'test'))
    parser.add_argument('path', type=Path)
    parser.add_argument('--host')
    parser.add_argument('--helworks', type=Path)
    parser.add_argument('--hvid-root', type=Path)
    parser.add_argument('--opening', action='store_true')
    parser.add_argument('--campaign', action='store_true')
    parser.add_argument('--full-campaign', action='store_true')
    parser.add_argument('--studios', action='store_true')
    parser.add_argument('--video', action='store_true')
    parser.add_argument('--check-pad', action='store_true')
    args = parser.parse_args()
    if args.full_campaign:
        args.campaign = True
    if args.campaign:
        if args.studios or args.check_pad:
            parser.error('Use --campaign separately from --studios or --check-pad')
        args.opening = True
    gears.require_game()
    if args.command == 'pack':
        prepare(args.path, args.opening)
    else:
        rom = template(args.path, args.opening)
        if args.command == 'test':
            args.host = ssh_host(args.host)
            if args.opening:
                from campaign_harness import OPENING, CAPTIONS, STUDIOS, check_studios
                from menu_assets import cover_tile
                from n64_opening import session
                import json
                image, report = session(gears.session_image(rom, cover_tile(), False),
                                        args.hvid_root, args.helworks, studios_only=args.studios,
                                        replay_menu=not args.studios,campaign=args.campaign,
                                        full_campaign=args.full_campaign)
                if 'ENG_N64 blocked' not in run_remote(args.host, rom, 'locked'):
                    raise ValueError('Unlocked template')
                mode = ('studios-video' if args.video else 'studios') if args.studios else ('video' if args.video else 'opening')
                if args.campaign:
                    mode = 'campaign-video' if args.video else 'campaign'
                if args.check_pad:
                    if args.video or args.studios:
                        raise ValueError('Run the N64 controller check separately from capture')
                    mode = 'pad'
                log = run_remote(args.host, image, mode)
                print(log, end='')
                movies = check_studios(log, report['movies'], 4*1024*1024)
                segment = STUDIOS if args.studios else OPENING
                manifest = args.path.with_suffix('.json')
                if args.check_pad:
                    report['controller'] = check_pad(log)
                    manifest = args.path.with_name('Engrenagens-Controle.json')
                if args.studios:
                    report = dict(segment=segment.name, ticks=segment.ticks, hz=segment.rate, run=movies,
                                  movies=report['movies'], bytes=report['bytes'])
                    manifest = args.path.with_name('Engrenagens-Studios.json')
                    if args.video:
                        report['second'], = (float(s.split()[1]) for s in log.splitlines() if s.startswith('ENG_SECOND '))
                else:
                    from n64_menu import check_menu
                    report['menu'] = check_menu(log, args.video)
                    report['studios'] = movies
                    report['run'] = OPENING.check(log, 4*1024*1024, CAPTIONS)
                    report['run']['audioClock'] = opening_clock(log, OPENING.ticks, OPENING.rate)
                    if args.campaign:
                        report['gameplay'] = check_campaign(log,args.video,2064 if args.full_campaign else 1260)
                report['run']['memory'] = campaign_memory(log, args.studios, report['run']['ramBytes'])
                report['log'] = log.splitlines()
                hw = review_profile.profile('gopher64')
                report.update(referenceFrames=segment.reference, emulator=hw.emulator, cpu=hw.cpu_percent)
                if args.video:
                    report['video'], = (s.split()[1] for s in log.splitlines() if s.startswith('ENG_VIDEO '))
                    with args.path.with_name(Path(report['video']).stem+'.json').open('x',encoding='utf8') as f:
                        json.dump(report, f, indent=2)
                if not args.video and not args.check_pad:
                    manifest = manifest.with_stem(manifest.stem+'-Teste')
                manifest.write_text(json.dumps(report, indent=2), encoding='utf8')
            else:
                launch(rom, args.host)


if __name__ == '__main__':
    main()
