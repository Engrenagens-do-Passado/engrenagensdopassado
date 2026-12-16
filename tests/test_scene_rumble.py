"""Force feedback shares the S02 scene clock and remains independent of the view."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'native'))
import interest
from prison_ue3 import Level
from scene_rumble import motors
from scene_shakes import GAME, GAME_SHA, SAMPLES


class SceneRumble(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.flyby = interest.flyby()
        cls.scene = Level(package=interest.PACKAGE, checksum=interest.CHECKSUM)
        cls.script = Level(package=GAME, checksum=GAME_SHA)

    def test_motor_order_amplitude_and_decay_from_local_waveforms(self):
        signal = self.flyby.motors
        self.assertEqual(signal.dtype, np.uint8)
        self.assertEqual(signal.shape, (SAMPLES, 2))
        self.assertEqual([cue.node for cue in self.flyby.impacts], [7215, 6973, 7214])
        for start, end, first, last in (
                (54, 69, [153, 153], [10, 10]),
                (75, 83, [245, 163], [16, 11]),
                (102, 117, [255, 255], [17, 17])):
            self.assertEqual(signal[start].tolist(), first)
            self.assertEqual(signal[end-1].tolist(), last)
            self.assertTrue((np.diff(signal[start:end].astype(int), axis=0) < 0).all())
            self.assertFalse(signal[[start-1, end]].any())
        self.assertEqual(np.count_nonzero(signal[:, 1]), 38)
        # The last camera shake has already ended, its controller curve has not.
        self.assertEqual(self.flyby.shakes[116, 7], 0)
        for order in ('<', '>'):
            self.assertEqual(self.flyby.packet(order)[-signal.nbytes:], signal.tobytes())

    def test_trigger_delay_and_mask_do_not_truncate_the_wave(self):
        cue = replace(self.flyby.impacts[-1], start=0, ticks=1)
        signal = motors(self.script, self.scene, [cue], interest.HZ, SAMPLES)
        np.testing.assert_array_equal(signal[:15], self.flyby.motors[102:117])
        self.assertFalse(signal[15:].any())
        with self.assertRaises(ValueError):
            motors(self.script, self.scene, [cue], interest.HZ, 14)

    def test_disabled_action_keeps_damage_and_other_shake(self):
        original = self.scene.properties
        def disabled(index, *args, **kwargs):
            fields, raw = original(index, *args, **kwargs)
            if index == 7215 and not kwargs:
                fields['bDoControllerVibration'] = 0
            return fields, raw

        with patch.object(self.scene, 'properties', side_effect=disabled):
            signal = motors(self.script, self.scene, self.flyby.impacts, interest.HZ, SAMPLES)
        self.assertFalse(signal[:75].any())
        np.testing.assert_array_equal(signal[75:], self.flyby.motors[75:])


if __name__ == '__main__':
    unittest.main()
