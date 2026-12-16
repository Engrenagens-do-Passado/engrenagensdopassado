"""Associate half-second engine measurements with the exact archived replay."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


def windows(log):
    rows = {}
    room = re.search(r'ENG_ROOM source=(\d+) triangles=(\d+) patches=(\d+) mode=([06])\b', log)
    passage = room is not None and room[4]=='6'
    steps = 'ENG_STEPS start' in log
    ticks,duration = (840,82767) if steps else (900,30000) if passage else (3602,120050)
    if steps and 'ENG_OBS ready=1 inputs=2064' in log:
        ticks,duration=2064,123567
    total = 1643+ticks if steps else ticks
    scene = ('steps-' if steps else 'S02-' if passage else 'S01-')+'-'.join(room.groups()[:3]) if room else 'test'
    dom = re.search(r'ENG_DOM triangles=(\d+) bones=(\d+) keys=(\d+) x=(-?\d+) z=(-?\d+)', log)
    if dom:
        scene += '-Dom-'+'-'.join(dom.groups())
    start = None
    for time, event in re.findall(r'\[ *([\d.]+)\].*?\b(ENG_(?:OBS|STATS|STEPS) [^\n\x1b]+)', log):
        now = float(time)
        if event.startswith('ENG_STEPS start' if steps else 'ENG_OBS tick=0 '):
            start, samples = now, []
        elif start is not None and event.startswith('ENG_STATS '):
            values = dict(re.findall(r'(\w+)=(\d+)', event))
            tick = int(values.get('replay_tick', -1))
            samples.append([now, *(int(values[k]) for k in ('fps10','ram_kib','update_us','draw_us')),tick])
        elif start is not None and event.startswith('ENG_OBS end '):
            match = re.fullmatch(rf'ENG_OBS end hud=([01]) ticks={ticks} hash=(\d+) dropped=0', event.strip())
            if not match or now<=start or not samples:
                raise ValueError('Incomplete OBS performance data')
            # Unlimited emulation varies with scene complexity. The PS1's
            # simulation tick remains independent of encoder and host speed.
            for sample in samples:
                tick = sample.pop()
                if not 0 < tick <= total:
                    if tick != -1 or 'ENG_CAPTURE unlimited' in log:
                        raise ValueError('Missing PS1 simulation clock')
                    # Historical real-time captures only have host timestamps.
                    sample[0] = round((sample[0]-start)*duration/(now-start))
                else:
                    sample[0] = round(tick*duration/total)
            rows[match[1]] = dict(track=match[2], scene=scene, samples=samples)
            start = None
    if not rows or start is not None:
        raise ValueError('No complete performance window')
    return rows


if __name__=='__main__':
    root = Path(sys.argv[1])
    log = (root/'emulator.log').read_text(errors='replace')
    if root.name not in ('obs','obs1x','cross','cross1x','steps','steps1x','door','door1x') or 'ENG_DEV8 ram_banks=4 bank_mib=2' not in log:
        raise ValueError('Expected a PS1 replay with 8 MiB of RAM')
    clocks = set(re.findall(r'CPU clock speed is set to (\d+)%', log))
    stock = root.name.endswith('1x')
    if (stock and clocks) or (not stock and clocks not in ({'400'},{'800'})):
        raise ValueError('Unexpected CPU clock for this replay')
    for hud, data in windows(log).items():
        data['cpu'] = 100 if stock else int(next(iter(clocks)))
        title = 'replay' if hud=='1' else 'clean'
        if root.name=='obs1x':
            title='cpu100' if hud=='1' else 'cpu100-clean'
        if root.name.startswith(('cross','steps','door')):
            stem='door' if root.name.startswith('door') else 'steps' if root.name.startswith('steps') else 'passage'
            title=stem+str(data['cpu'])+('-clean' if hud=='0' else '')
        digest = sha256((root/(title+'.mp4')).read_bytes()).hexdigest()[:12]
        filename = 'metrics-'+digest+'.json'
        (root/filename).write_text(json.dumps(data,separators=(',',':')),encoding='ascii')
        print(filename)
