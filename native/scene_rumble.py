"""Bake S02 controller feedback from the installed PC game's WarWaveForms."""
import math
import struct

import numpy as np

from scene_shakes import shake_fields


def _waveform(script, index):
    fields, raw = script.properties(index)
    # Native ForceFeedbackWaveform repeats the tagged sample in packed form.
    if (script.objects[index][0] != 'ForceFeedbackWaveform'
            or fields.get('Samples') != 1 or len(raw) != 16):
        raise ValueError('Expected a single force feedback sample')
    looping, count, left, right, lf, rf, duration = struct.unpack('<IIBBBBf', raw)
    if (looping or count != 1 or (lf, rf) != (2, 2) or max(left, right) > 100
            or not math.isfinite(duration) or duration <= 0):
        raise ValueError('Expected non-looping WF_LinearDecreasing feedback')
    return right, left, duration


def motors(script, scene, events, hz, sample_count):
    """Unsigned right/small and left/large levels, independent of camera decay."""
    if (script.objects[21578][1] != 'Default__WarWaveForms'
            or script.objects[178][1] != 'Default__WarDamageType'):
        raise ValueError('Unknown feedback defaults')
    waves = script.properties(21578)[0]
    defaults = script.properties(4590)[0]
    camera = shake_fields(script, 4590, 'CameraShake')
    output = np.zeros((sample_count, 2), dtype=np.uint8)
    for event in events:
        kind = scene.objects[event.node][0]
        props = scene.properties(event.node)[0]
        if kind == 'SeqAct_WarCameraShake':
            if not (defaults | props)['bDoControllerVibration']:
                continue
            # WarPC.ClientPlayKismetCameraShake scales FOVAmplitude before
            # WarPC.TryForceFeedback (export 15052) selects one of four curves.
            shake = camera | shake_fields(scene, event.node, 'CameraShake')
            size = 'Big' if shake['FOVAmplitude'] * event.amplitude > 5 else 'Medium'
            length = 'Short' if shake['TimeDuration'] <= 1 else 'Long'
            index = waves['CameraShake' + size + length]
        elif kind == 'SeqAct_CauseDamage' and not props.get('DamageType'):
            index = script.properties(178)[0]['DamagedFFWaveform']
        else:
            raise ValueError(f'Unknown feedback source {event.node}')
        small, large, duration = _waveform(script, index)
        count = math.ceil(duration * hz)
        if not 0 <= event.start < event.start + count <= sample_count:
            raise ValueError('Controller feedback exceeds scene allocation')
        decay = 1 - np.arange(count)[:, None] / (duration * hz)
        levels = np.rint(decay * [small, large] * 255 / 100).astype(np.uint8)
        target = output[event.start:event.start + count]
        np.maximum(target, levels, out=target)
    return output
