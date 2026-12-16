"""The Steps conformance case. Keep recorded evidence independent of the runners."""
from hashlib import sha256
import re
from pathlib import Path
import struct

import gears
import obs

SCENE = 'steps-100872-1986-116-Dom-480-41-10-723-105'
TRACK = 2216468728
STATE = 3067241926
REFERENCE = {
    800: ('obs/20261216-165240Z-obs-steps800-48c13d2d67c6.mp4',
          '48c13d2d67c6d2443484ea814aae50d5aaf5014f3d82f53f800ff908ae71de70'),
    100: ('obs/20261216-165616Z-obs-steps100-43cd598c8bb8.mp4',
          '43cd598c8bb8832a5f38c026d5fc7ff472d5004a133b21e2d4038ea108112ac4')
}
# Tick, position, stick yaw, pitch, camera yaw, cumulative state digest.
CHECKS = {
    0:   (0, -22528, 0, 0, 0, 2320077997),
    202: (34171, 6151, 14390, -605, 14390, 2600796376),
    496: (37883, 6742, 14400, -525, 17904, 1564300726),
    542: (37883, 6742, 14400, -525, 17904, 1843065752),
    721: (37883, 6742, 14400, -525, 14400, 4106387904),
    745: (37883, 6742, 14400, -525, 14400, 654957189),
    839: (81713, 2214, 10850, -155, 10850, STATE),
}
COLUMNS = ('tick x z yaw pitch camera age waiting route response block controls state '
           'focusX focusZ pivot distance viewSin viewCos tiltSin tiltCos').split()


def inputs():
    data, _ = obs.steps_track()
    if len(data)!=840*8 or sha256(data).hexdigest()!='71bf8a711ba32c3933b8f2988ed5b60abbcecbc14c75a423feafd68f6c89c364':
        raise ValueError('The controller stream differs from the Steps reference')
    return data


def at_frame(frame):
    relative = frame - 2*gears.HANDOFF_TICK
    start, stop = obs.STEPS_RANGES[-1]
    if relative < 0 or relative >= stop-start:
        raise ValueError('Frame is outside the playable excerpt')
    return dict(frame=frame, sourceFrame=start+relative, tick=relative//2)


def check_tick(tick, fields):
    if tick in CHECKS and tuple(fields)!=CHECKS[tick]:
        raise ValueError(f'Steps drift at tick {tick}: {fields} != {CHECKS[tick]}')


def verify_trace(output):
    rows = []
    for tick, line in enumerate(output.splitlines()):
        values = list(map(int, line.split()))
        if len(values)!=len(COLUMNS) or values[0]!=tick:
            raise ValueError(f'Missing or malformed tick {tick}')
        row = dict(zip(COLUMNS, values))
        check_tick(tick, values[1:6]+[row['state']])
        if (row['route']!=int(tick>=542) or row['block']!=int(tick>=745)
                or row['waiting']!=int(496<=tick<542)):
            raise ValueError(f'Wrong route at tick {tick}')
        rows.append(row)
    if len(rows)!=gears.STEPS_TICKS or rows[-1]['controls']!=TRACK:
        raise ValueError('Incomplete or incorrect replay')
    return rows


def verify_probe(log):
    seen = set()
    for record in re.findall(r'ENG_PROBE tick=(\d+) x=(-?\d+) z=(-?\d+) yaw=(-?\d+) pitch=(-?\d+) camera=(-?\d+) state=(\d+)', log):
        tick, *fields = map(int, record)
        if tick in seen or not 0<=tick<gears.STEPS_TICKS:
            raise ValueError(f'Invalid probe tick {tick}')
        seen.add(tick)
        check_tick(tick, fields)
    if not seen.issuperset(CHECKS) or f'ENG_PROBE end ticks=840 controls={TRACK} state={STATE} ok=1' not in log:
        raise ValueError('Missing device evidence for Steps')


def verify_ps1(log, rows):
    # Validate the original review scene too. A replay hash alone says
    # nothing about which world, camera, actors or route was presented.
    evidence = (
        'ENG_GEARS ready=1', 'ENG_DEV8 ram_banks=4 bank_mib=2',
        'ENG_ROOM source=100872 triangles=1986 patches=116 mode=6',
        'ENG_DOM triangles=480 bones=41 keys=10 x=723 z=105',
        'ENG_MARCUS ready=1 verts=426 triangles=767 joints=59 poses=348',
        'ENG_STEPS handoff tick=1643 available=3145728 dropped=0',
        'ENG_PATH begin=202 ', 'ENG_PATH prompt=496', 'ENG_PATH selected=542 route=1',
        'ENG_PATH return=745 route=1 lines=63', 'ENG_ROOM source=461346',
    )
    for expected in evidence:
        if expected not in log:
            raise ValueError(f'PS1 log is missing {expected}')
    if not re.search(fr'ENG_OBS end hud=[01] ticks=840 hash={TRACK} dropped=0\b', log):
        raise ValueError('Invalid PS1 replay end')
    samples = re.findall(r'ENG_OBS tick=(\d+) yaw=(-?\d+) pitch=(-?\d+) x=(-?\d+) z=(-?\d+)', log)
    if [int(s[0]) for s in samples]!=list(range(0,840,30)):
        raise ValueError('Expected one complete 28-second Steps run')
    for record in samples:
        tick, *values = map(int, record)
        if values!=[rows[tick][key] for key in ('yaw','pitch','x','z')]:
            raise ValueError(f'PS1 motion differs at tick {tick}')
    return len(samples)


def verify_media(root):
    for key, expected in REFERENCE.values():
        if sha256((Path(root)/key).read_bytes()).hexdigest()!=expected:
            raise ValueError(f'Reference changed: {key}')


def verify_material(player, room, companion):
    if (len(player),len(room),len(companion))!=(gears.MARCUS_BYTES,gears.ROOM_BYTES,gears.DOM_BYTES):
        raise ValueError('Wrong material sizes')
    if struct.unpack_from('<4s5H',player)!=(b'MRC1',426,767,59,7,348):
        raise ValueError('Unexpected locomotion rig')
    if struct.unpack_from('<4s3IB',room)!=(b'S01A',116,1986,100872,6):
        raise ValueError('Unexpected prison sector')
    tag,points,tri,bones,keys,x,_,z=struct.unpack_from('<4s4H3h',companion)
    if (tag,points,tri,bones,keys,x,z)!=(b'DOM1',266,480,41,10,723,105):
        raise ValueError('Unexpected companion')
    return SCENE
