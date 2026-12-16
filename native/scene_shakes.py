"""S02 ceilingCollapseStuff: Kismet delays, timed shakes and the player hit."""
from dataclasses import dataclass
import math
import os
from pathlib import Path
import subprocess
import sys
import struct

import numpy as np

from prison_ue3 import Level, word

GAME = 'WarfareGame.u'
GAME_SHA = 'a2a3d3d0aa00c1b939077699152c0348e2c56ad789ffd637ce25f037816ee066'
# Fixed phases for UE3 ESP_OffsetRandom. Select the same take on every platform.
SEEDS = {7215:611, 6973:582, 7214:535}
SAMPLES = 120  # includes the independent tail of the controller waveform


def tagged(level, index, name, kind):
    data = level.objects[index][3]
    tag = struct.pack('<4i', level.names.index(name), 0, level.names.index(kind), 0)
    offset = data.find(tag)
    while offset >= 0:
        yield offset+24
        offset = data.find(tag, offset+len(tag))


def shake_fields(level, index, name):
    data = level.objects[index][3]
    positions = list(tagged(level, index, name, 'StructProperty'))
    if not positions:
        return {}
    start, = positions
    if level.names[word(data,start)] != 'ScreenShakeStruct':
        raise ValueError(f'Unexpected camera struct in {index}')
    return level.properties(index, start=start+8)[0]


def timing(scene, hz):
    """Follow only the event branches relevant to the camera, in simulation ticks."""
    def linked(source, target):
        data = scene.objects[source][3]
        if not any(word(data,p)==target for p in tagged(scene,source,'LinkedOp','ObjectProperty')):
            raise ValueError(f'Missing S02 sequence link {source} -> {target}')

    def delay(index):
        if scene.objects[index][0] != 'SeqAct_Delay':
            raise ValueError('Expected Kismet delay')
        data = scene.objects[index][3]
        p, = [p for p in tagged(scene,index,'LinkedVariables','ArrayProperty') if word(data,p)]
        value = word(data,p+4)
        if word(data,p)!=1 or scene.objects[value][0]!='SeqVar_Float':
            raise ValueError('Unexpected delay variable')
        return round(hz * scene.properties(value)[0]['FloatValue'])

    # The pilot's Finished pin starts the flyby, the tutorial and the collapse.
    for source, targets in ((7076,(7316,7315,7313)), (7313,(7252,)), (7252,(6980,6985)),
                            (6980,(7031,)), (7031,(7215,6978)), (6978,(7214,)),
                            (6985,(7032,)), (7032,(7234,)), (7234,(6973,7102,7103)),
                            (7102,(6973,)), (7103,(6973,))):
        for target in targets:
            linked(source,target)
    first = delay(6980)
    return {7215:first, 6973:delay(6985), 7214:first+delay(6978)}


@dataclass(frozen=True)
class Impact:
    node: int
    start: int
    ticks: int
    amplitude: float
    frequency: float


def bake_camera(events, hz):
    root = Path(os.environ.get('HELWORKS', 'C:/dev/helworks'))
    project = Path(__file__).resolve().parents[1]/'tools/CameraTrack.csproj'
    build = root/'builds/helengine/engrenagens/camera'
    dll = build/'bin/CameraTrack/release/CameraTrack.dll'
    source = root/'helengine/engine/helengine.core/utils/CameraShakeTimeline.cs'
    if not dll.is_file() or max(path.stat().st_mtime_ns for path in
            (source, project, project.with_suffix('.cs'))) > dll.stat().st_mtime_ns:
        subprocess.run(['dotnet', 'build', project, '-c', 'Release', '-m:1', '-v:q',
                        '--disable-build-servers', '--artifacts-path', build,
                        '-p:Helworks='+str(root)], check=True, stdout=sys.stderr)
    packet = struct.pack('<iii', hz, SAMPLES, len(events)) + b''.join(events)
    raw = subprocess.run(['dotnet', dll], input=packet, stdout=subprocess.PIPE, check=True).stdout
    ticks = struct.unpack_from('<'+str(len(events))+'i', raw)
    return ticks, np.frombuffer(raw, '<f4', offset=4*len(events)).reshape(SAMPLES,7)


def timeline(scene, hz):
    """Bake only the small view offsets. Input, actor pose and HUD stay untouched."""
    script = Level(package=GAME, checksum=GAME_SHA)
    if (script.objects[4590][1]!='Default__SeqAct_WarCameraShake'
            or script.objects[17194][1]!='Default__WarPC'):
        raise ValueError('Unknown camera defaults')
    defaults = shake_fields(script,4590,'CameraShake')
    hit = shake_fields(script,17194,'ShakeTakeDamage')
    from scene_rumble import motors
    cues, events = [], []
    for node,start in timing(scene,hz).items():
        kind = scene.objects[node][0]
        if kind=='SeqAct_WarCameraShake':
            values = defaults | shake_fields(scene,node,'CameraShake')
            props = scene.properties(node)[0]
            amplitude = props['GlobalScale']*props['GlobalAmplitudeScale']
            frequency = props['GlobalScale']*props['GlobalFrequencyScale']
        elif kind=='SeqAct_CauseDamage':
            values = hit
            amplitude = frequency = 1.
        else:
            raise ValueError(f'Unexpected camera event {kind}')
        duration = values['TimeDuration']
        events.append((node,start,amplitude,frequency))
        phase = np.random.default_rng(SEEDS[node]).uniform(0,2*np.pi,7)
        def params(suffix):
            return np.array([*values['Rot'+suffix], *values['Loc'+suffix], values['FOV'+suffix]])
        cues.append(struct.pack('<if21f', start, duration, *(params('Amplitude')*amplitude),
                                *(params('Frequency')*frequency), *(phase+params('SinOffset'))))
    ticks, samples = bake_camera(cues, hz)
    masks = np.zeros(SAMPLES,dtype=int)
    events = tuple(Impact(node,start,length,a,f) for (node,start,a,f),length in zip(events,ticks,strict=True))
    for bit, event in enumerate(events):
        masks[event.start:event.start+event.ticks] |= 1<<bit
    # Rotation uses UE3 turn units. Local translation is in 1/64 world units.
    # Convert FOV deltas to focal-length deltas at both ends of the R3 blend.
    def zoom(lens):
        return 160/np.tan(math.atan(160/lens)+np.radians(samples[:,6])/2)-lens
    if np.any(samples[:,3]):
        raise ValueError('S02 acquired a forward displacement')
    result = np.rint(np.column_stack((samples[:,:3], samples[:,4:6]*64, zoom(206), zoom(343), masks)))
    if not np.isfinite(result).all() or np.abs(result).max()>32767:
        raise ValueError('Invalid shake data')
    return events, result.astype(np.int16), motors(script, scene, events, hz, SAMPLES)
