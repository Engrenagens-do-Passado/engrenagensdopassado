"""Associate half-second engine measurements with the exact archived replay."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


def windows(log):
    rows = {}
    room = re.search(r'ENG_ROOM source=(\d+) triangles=(\d+) patches=(\d+) mode=0\b', log)
    scene = 'S01-'+'-'.join(room.groups()) if room else 'test'
    dom = re.search(r'ENG_DOM triangles=(\d+) bones=(\d+) keys=(\d+) x=(-?\d+) z=(-?\d+)', log)
    if dom:
        scene += '-Dom-'+'-'.join(dom.groups())
    start = None
    for time, event in re.findall(r'\[ *([\d.]+)\].*?\b(ENG_(?:OBS|STATS) [^\n\x1b]+)', log):
        now = float(time)
        if event.startswith('ENG_OBS tick=0 '):
            start, samples = now, []
        elif start is not None and event.startswith('ENG_STATS '):
            values = dict(re.findall(r'(\w+)=(\d+)', event))
            samples.append([now, *(int(values[k]) for k in ('fps10','ram_kib','update_us','draw_us'))])
        elif start is not None and event.startswith('ENG_OBS end '):
            match = re.fullmatch(r'ENG_OBS end hud=([01]) ticks=3602 hash=(\d+) dropped=0', event.strip())
            if not match or now<=start or not samples:
                raise ValueError('Incomplete OBS performance data')
            # Use the same two boundary markers as the video cut. Each value
            # becomes visible at the end of the window, just like the overlay.
            for sample in samples:
                sample[0] = round((sample[0]-start)*120050/(now-start))
            rows[match[1]] = dict(track=match[2], scene=scene, samples=samples)
            start = None
    if not rows or start is not None:
        raise ValueError('No complete performance window')
    return rows


if __name__=='__main__':
    root = Path(sys.argv[1])
    log = (root/'emulator.log').read_text(errors='replace')
    if root.name not in ('obs','obs1x') or 'ENG_DEV8 ram_banks=4 bank_mib=2' not in log:
        raise ValueError('Expected a PS1 replay with 8 MiB of RAM')
    clocks = set(re.findall(r'CPU clock speed is set to (\d+)%', log))
    if clocks != ({'400'} if root.name=='obs' else set()):
        raise ValueError('Unexpected CPU clock for this replay')
    for hud, data in windows(log).items():
        title = 'replay' if hud=='1' else 'clean'
        if root.name=='obs1x':
            title='cpu100' if hud=='1' else 'cpu100-clean'
        digest = sha256((root/(title+'.mp4')).read_bytes()).hexdigest()[:12]
        filename = 'metrics-'+digest+'.json'
        (root/filename).write_text(json.dumps(data,separators=(',',':')),encoding='ascii')
        print(filename)
