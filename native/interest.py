"""Source channels for the S02 flyby. Keep the Matinee data in the launcher."""
from dataclasses import dataclass
from hashlib import sha256
import math
import struct

import numpy as np

import gears
from prison_ue3 import Level, word

PACKAGE = 'Maps/SP_Prison/SP_Prison_S02_Scripting.war'
CHECKSUM = 'b2d47eec273e1cdf44f2877363aba7ef490d658aa45456e80bd2ae55ccd332eb'
HZ = 30
# Measured from the hall trigger to the first tutorial fade in the PC take.
# Both Matinees start at the end of the pilot's line. Q can arrive much later.
LEAD = 254
# One alignment for the entire Kismet sequence relative to the first HUD fade.
# The shot, Matinee and all camera effects advance independently of R3.
SCENE_START = 27


@dataclass(frozen=True)
class Flyby:
    target: np.ndarray  # Y-up world coordinates, held at the final key
    positions: np.ndarray
    rotations: np.ndarray
    fov: float
    window: int
    fox: int
    impacts: tuple
    shakes: np.ndarray
    motors: np.ndarray

    def motion_hash(self):
        # Quantize poses before hashing so host floating-point noise is immaterial.
        return sha256(np.rint(self.positions*16).astype('<i4').tobytes()
                      + np.rint(self.rotations*4096).astype('<i2').tobytes()).hexdigest()

    def at(self, frame):
        """Sample the scene clock in ticks, independent of the player's look input."""
        if not 0 <= frame < len(self.positions):
            return None
        return dict(tick=frame, position=self.positions[frame].tolist(),
                    rotation=self.rotations[frame].tolist(),
                    focus=self.target[min(frame,len(self.target)-1)].tolist() if frame<self.window else None,
                    event='ceilingCollapseRocketHit' if frame==self.fox else None)

    def packet(self, order='<'):
        """Compact camera samples only. The fully animated actor stays available to ports."""
        xyz = np.rint(self.target)
        if (order not in ('<', '>') or not np.isfinite(xyz).all()
                or np.max(np.abs(xyz)) > 32767 or xyz.shape != (55,3)
                or self.shakes.shape != (120,8) or self.motors.shape != (120,2)
                or SCENE_START+len(self.shakes) > self.window
                or not len(xyz)+SCENE_START <= self.window <= 900):
            raise ValueError('Invalid point of interest')
        lens = round(160 / math.tan(math.radians(self.fov / 2)))
        return (struct.pack(order+'4s5H', b'POI2', LEAD, self.window, len(xyz), lens, SCENE_START)
                + xyz.astype(order+'i2').tobytes() + self.shakes.astype(order+'i2').tobytes()
                + self.motors.tobytes())


def flyby():
    gears.require_game()
    from intro import axes, curve
    from prison_lods import _positions
    level = Level(package=PACKAGE, checksum=CHECKSUM)
    objects = level.objects

    def props(index, kind):
        if objects[index][0] != kind:
            raise ValueError(f'Unexpected S02 object {index}')
        return level.properties(index)[0]

    def channel(group, label, track, ticks):
        kind, _, parent, _ = objects[track]
        if (level.names[props(group, 'InterpGroup')['GroupName']] != label
                or kind != 'InterpTrackMove' or parent != group):
            raise ValueError('Unexpected S02 Matinee group')
        times = np.arange(ticks) / HZ
        # S02 uses absolute world tracks. The two zero-time keys constitute a cut.
        return curve(level, track, 0, times), axes(*curve(level, track, 1, times).T)

    poi = props(9141, 'WarPointOfInterest')
    base = props(7530, 'SeqVar_Object')['ObjValue']
    actor = props(7531, 'SeqVar_Object')['ObjValue']
    mesh = props(actor, 'InterpActor')['ReplicatedMesh']
    if (poi['Base'] != base or not poi['bHardAttach'] or poi['ForceLookDuration'] != 0
            or objects[mesh][1] != 'cog_kingraven_cine_air'):
        raise ValueError('Unexpected S02 attachment')
    window = round(props(7421, 'SeqVar_Float')['FloatValue'] * HZ)
    end = word(objects[3460][3], 60) - 1
    last = struct.unpack_from('<f', objects[3460][3], 88+200*end)[0]
    if not 0 < last <= props(3414, 'InterpData')['InterpLength'] <= window/HZ:
        raise ValueError('Point of interest outside the tutorial')
    origin, rotation = channel(3427, 'POI', 3460, math.ceil(last*HZ)+1)
    target = _positions(origin + rotation @ poi['RelativeLocation'])
    length = props(3413, 'InterpData')['InterpLength']
    position, orientation = channel(3426, 'Chopper', 3459, math.ceil(length*HZ))
    basis = np.array([[-1,0,0],[0,0,1],[0,1,0]], dtype=np.float32)
    events = objects[3450][3]
    token = struct.pack('<ii', level.names.index('EventName'), 0)
    fox, = [struct.unpack_from('<f', events, i-4)[0] for i in range(len(events)-31)
            if events.startswith(token, i) and level.names[word(events, i+24)] == 'fox1']
    from scene_shakes import timeline
    impacts, shakes, motors = timeline(level, HZ)
    return Flyby(target, _positions(position), basis @ orientation @ basis.T,
                 poi['DesiredFOV'], window, round(fox * HZ), impacts, shakes, motors)
