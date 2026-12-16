"""Replay the complete PC input track and verify the S02 point of interest."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'native'))
import door
import gears
import interest

VIDEO_SHA = 'f4b3c5228738fa7ddbef2a7f78624dc70d7908f14fe0dd6b84c20a9034ffe95a'
CONTROLS_SHA = 'b7a9679d23e640a85e37083e7cfa3125dd372aafde10e5f74f3df134df66aaae'
FLIGHT_SHA = 'cebcc5f8e9056c60fe423334651c6c9d8f860202de9aa1675939538ef4dc2130'
COLUMNS = ('tick keys x z yaw pitch camera tiltSin tiltCos lens hall event active '
           'targetX targetY targetZ look doorView objectives task near open controls state '
           'mask roll side height small large').split()
# Independent checkpoints for the recorded take. The short Steps case has its own clock.
MARKS = {1095: (30580,89,1019,206), 1096: (28104,9,1023,234), 1107: (18157,-352,961,343),
         1120: (17759,-432,928,343), 1134: (16895,-573,849,343), 1147: (14650,-791,651,343),
         1150: (13581,-847,576,329), 1171: (14185,-934,419,335), 1180: (13554,-771,675,343),
         1192: (13765,-836,591,343), 1198: (14021,-837,589,340), 1207: (13765,-836,591,343),
         1208: (17180,-693,755,315), 1219: (30580,89,1019,206)}


def at_frame(frame):
    tick = (frame-door.PLAY)//2
    if not 0 <= tick < gears.DOOR_TICKS:
        raise ValueError('Use an OBS frame between 4985 and 9112')
    return tick


def run(runner, packet, inputs):
    raw = subprocess.run([str(runner), '--interest'], input=packet+inputs,
                         stdout=subprocess.PIPE, check=True).stdout
    rows = []
    for tick, line in enumerate(raw.splitlines()):
        values = list(map(int, line.split()))
        if len(values) != len(COLUMNS) or values[0] != tick or values[1] != inputs[tick*8+4]:
            raise ValueError(f'Input mismatch at {tick}')
        rows.append(dict(zip(COLUMNS, values), frame=door.PLAY+2*tick))
    if len(rows) != gears.DOOR_TICKS:
        raise ValueError('Incomplete motion trace')
    return rows


def verify(rows, scene):
    if rows[-1]['controls'] != 3346998816 or rows[1990]['open'] != 1 or not rows[1794]['objectives']:
        raise ValueError('Unexpected route or input signature')
    if scene.motion_hash() != FLIGHT_SHA or scene.fox != 35:
        raise ValueError('Matinee flight or event timing changed')
    target = scene.target.round().astype(int).tolist()
    for i, row in enumerate(rows):
        active = 1069 <= i < 1069+scene.window
        if bool(row['keys'] & 64) != (1096 <= i < 1208) or row['active'] != active:
            raise ValueError(f'Wrong Q or event window at {i}')
        if active:
            key = min(len(target)-1, max(0, i-1069-interest.SCENE_START))
            if row['event'] != i-1069 or [row[k] for k in ('targetX','targetY','targetZ')] != target[key]:
                raise ValueError(f'Wrong attachment at {i}')
        n = i-1069-interest.SCENE_START
        signal = (scene.shakes[n,-1], *scene.motors[n]) if 0 <= n < len(scene.shakes) else (0,0,0)
        if (row['mask'],row['small'],row['large']) != signal:
            raise ValueError(f'Wrong impact or feedback at {i}')
        if i in MARKS and tuple(row[k] for k in ('camera','tiltSin','tiltCos','lens')) != MARKS[i]:
            raise ValueError(f'Camera mismatch at {i}')
        if 1096 <= i < 1219 and (row['yaw'],row['pitch']) != (30580,30):
            raise ValueError('Directed camera modified the player orbit')
        if not 1096 <= i < 1219 and row['look']:
            raise ValueError('R3 latched outside its window')


def device(log, rows):
    if not re.search(r'ENG_OBS end hud=[01] ticks=2064 hash=3346998816 dropped=0\b', log):
        raise ValueError('Missing completed PS1 replay')
    keys = ('event','look','camera','tiltSin','tiltCos','lens','mask','roll','side','height','small','large')
    pattern = (r'ENG_INTEREST tick=(\d+) event=(\d+) look=(\d+) yaw=(-?\d+) sin=(-?\d+) cos=(-?\d+) lens=(\d+)'
               r' mask=(\d+) roll=(-?\d+) side=(-?\d+) height=(-?\d+) small=(\d+) large=(\d+)')
    seen = set()
    for sample in re.findall(pattern, log):
        i, *values = map(int, sample)
        if i in seen or i >= len(rows) or not rows[i]['active'] or values != [rows[i][k] for k in keys]:
            raise ValueError(f'Device view differs at tick {i}')
        seen.add(i)
    for start, stop in [(1069,1096),(1096,1108),(1108,1147),(1147,1208),(1208,1219),(1219,1309)]:
        if not any(start <= t < stop for t in seen):
            raise ValueError(f'Missing device evidence in [{start}, {stop})')
    expected = []
    vibrating = False
    for row in rows:
        on = bool(row['small'] or row['large'])
        if (row['mask'] or on) and row['tick'] not in seen:
            raise ValueError(f"Missing active sample at tick {row['tick']}")
        if on != vibrating:
            expected.append((row['event'], row['small'], row['large']))
            vibrating = on
    pattern = r'ENG_RUMBLE event=(\d+) small=(\d+) large=(\d+) ready=(\d+)'
    pulses = [tuple(map(int, m)) for m in re.findall(pattern, log)]
    if not expected or [p[:3] for p in pulses] != expected:
        raise ValueError(f'Unexpected controller commands {pulses}')
    return len(seen), all(p[3] == 1 for p in pulses)


def drawn_samples(log, total):
    """Old probes ran exclusively in render(). Never count simulated views as drawn."""
    flags = re.findall(r'ENG_INTEREST [^\r\n]*? rendered=(\d+)\b', log)
    if ' rendered=' not in log:
        return total
    if len(flags) != total or not set(flags) <= {'0','1'}:
        raise ValueError('Incomplete render evidence')
    return flags.count('1')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runner', type=Path, required=True)
    parser.add_argument('--frame', type=int, default=7177)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ps1-log', type=Path)
    args = parser.parse_args()
    gears.require_game()
    tick = at_frame(args.frame)
    with (ROOT/'footage'/door.SOURCE).open('rb') as source:
        digest = sha256()
        for chunk in iter(lambda: source.read(1024*1024), b''):
            digest.update(chunk)
        if digest.hexdigest() != VIDEO_SHA:
            raise ValueError('Unexpected OBS video')
    data, _ = door.controls(door.recording())
    if sha256(data).hexdigest() != CONTROLS_SHA:
        raise ValueError('Unexpected recording conversion')
    scene = interest.flyby()
    packet = scene.packet()
    rows = run(args.runner, packet, data)
    verify(rows, scene)
    # Exercise a delayed press independently. The helicopter must never rewind.
    delayed = bytearray(data)
    for i in range(1096,1121):
        delayed[i*8+4] &= ~64
    other = run(args.runner, packet, bytes(delayed))
    if other[1120]['look'] or other[1121]['look'] != 1 or any(
            other[i][k] != rows[i][k] for i in range(1133,1208)
            for k in ('event','camera','tiltSin','tiltCos','lens')):
        raise ValueError('Late press restarted the event')
    released = bytearray(data)
    for j in range(4, len(released), 8):
        released[j] &= ~64
    free = run(args.runner, packet, bytes(released))
    if any(r['look'] or any(r[k] != rows[i][k] for k in ('mask','small','large','roll'))
           for i,r in enumerate(free)) or not any(
            r['mask'] and r['roll'] and r['lens'] != 206 for r in free):
        raise ValueError('Effects depend on R3')
    log = args.ps1_log.read_text(errors='replace') if args.ps1_log else ''
    count, ready = device(log, rows) if args.ps1_log else (None, None)
    drawn = drawn_samples(log, count) if args.ps1_log else None
    report = dict(source=door.SOURCE, frame=args.frame, tick=tick, selected=rows[tick],
                  scene='SP_Prison_S02/choppers', deviceSamples=count, renderedSamples=drawn, hz=interest.HZ,
                  controls=rows[-1]['controls'], sceneStart=interest.SCENE_START, motorsReady=ready,
                  impacts=[dict(vars(cue), tick=1069+interest.SCENE_START+cue.start) for cue in scene.impacts],
                  cue=1069, press=1096, release=1208, restored=1219,
                  actor=scene.at(tick-1069-interest.SCENE_START), flightHash=scene.motion_hash(),
                  flightTicks=len(scene.positions), fox1=1069+interest.SCENE_START+scene.fox,
                  fov=scene.fov, cameraBytes=len(packet), trace=rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, separators=(',',':')), encoding='ascii')
    print(f'S02 / {len(rows)} ticks / Q 1096..1207 / late and no press OK / PS1 samples {count} / drawn {drawn} / rumble ready {ready}')
    print(json.dumps(report['selected']))


if __name__ == '__main__':
    main()
