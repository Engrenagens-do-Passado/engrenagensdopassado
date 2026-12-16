"""Per-prop S01 variants, selected using the camera from Steps."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from detail import detail_index
from steps_lods import Detail, Prop, StepsLods, depth_at
from steps_review import snapshot


def view(z=0, **changes):
    return dict(dict(tick=0, focusX=0, focusZ=z*64, pivot=0, distance=0,
                     viewSin=0, viewCos=1024, tiltSin=0, tiltCos=1024), **changes)


class BandsTest(unittest.TestCase):
    def test_thresholds_hysteresis_and_jumps(self):
        cuts = (20, 40, 80, 160)
        self.assertEqual([detail_index(d, cuts) for d in (0, 20, 40, 80, 160)], list(range(5)))
        self.assertEqual(detail_index(21, cuts, 0, 2), 0)
        self.assertEqual(detail_index(22, cuts, 0, 2), 1)
        self.assertEqual(detail_index(18, cuts, 1, 2), 1)
        self.assertEqual(detail_index(17, cuts, 1, 2), 0)
        self.assertEqual(detail_index(900, cuts, 0, 2), 4)
        self.assertEqual(detail_index(0, cuts, 4, 2), 0)
        for invalid in ((0,), (5, 4), (5, 5), (float('nan'),), (float('inf'),)):
            with self.assertRaises(ValueError):
                detail_index(10, invalid)
        with self.assertRaises(ValueError):
            Prop('heater', 3188, (5,), (Detail('lod0', 64, 0),))

    def test_camera_depth_uses_directed_view_and_pitch(self):
        pos = (-10, 25, 40)
        self.assertEqual(depth_at(view(30, distance=64), pos), 11)
        self.assertEqual(depth_at(view(viewSin=1024, viewCos=0), pos), -10)
        self.assertEqual(depth_at(view(tiltSin=1024, tiltCos=0, pivot=27*64), pos), 2)

    def test_checks_game_before_loading(self):
        with patch('steps_lods.gears.require_game', side_effect=SystemExit), patch('steps_lods.Level') as level:
            self.assertRaises(SystemExit, StepsLods)
            level.assert_not_called()


class StepsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene = StepsLods()

    def test_meshes_have_separate_budgets_and_no_duplicate_surfaces(self):
        self.assertTrue({'door', 'heater'}.isdisjoint(self.scene.base.textures))
        for slot, triangles in [('heater', [628, 386, 136]), ('door', [576, 322, 250])]:
            variants = self.scene.props[slot].meshes.values()
            self.assertEqual([part.model.indices.size//3 for part in variants], triangles)
            for part in variants:
                for image in part.textures.values():
                    self.assertLessEqual(max(image.shape[:2]), part.detail.texture_limit)

    def test_billboards_rotate_around_anchor_without_flipping_uv(self):
        for item in self.scene.props.values():
            first = item.model('billboard', view())
            second = item.model('billboard', view(viewCos=0, viewSin=1024))
            np.testing.assert_array_equal(first.model.texcoords, second.model.texcoords)
            for part, normal in [(first, [0, 0, -1]), (second, [-1, 0, 0])]:
                model = part.model
                self.assertEqual(model.indices.size, 6)
                np.testing.assert_allclose(model.positions.mean(axis=0), item.anchor, atol=1e-4)
                np.testing.assert_allclose(model.normals, [normal]*4)
                a, b, c = model.positions[model.indices[:3]]
                self.assertGreater(np.cross(b-a, c-a) @ normal, 0)
                self.assertTrue((part.textures[item.prop.slot][:, :, 3] < 255).any())

    def test_bake_changes_only_the_receiver_and_leaves_no_extra_draw(self):
        room = self.scene.base
        wall = room.textures['windows'].copy()
        baked, = self.scene.compose(view(), dict(heater='texture', door='behind'))
        self.assertIs(room.model, baked.model)
        self.assertEqual(room.textures.keys(), baked.textures.keys())
        self.assertEqual([k for k in room.textures if room.textures[k] is not baked.textures[k]], ['windows'])
        changed = (wall != baked.textures['windows']).any(axis=2)
        self.assertTrue(changed.any())
        self.assertFalse(changed[:108].any())
        near, heater = self.scene.compose(view(), dict(heater='lod0', door='behind'))
        np.testing.assert_array_equal(wall, near.textures['windows'])
        self.assertEqual(heater.sector, 's01_heater')
        self.assertEqual(near.source_count + heater.source_count, baked.source_count)

    def test_platform_can_skip_meshes_completely(self):
        with patch('steps_lods.actor_lods') as convert:
            scene = StepsLods((Prop('heater', 3188, (), (), receiver='windows'),
                               Prop('door', 3026, (), (Detail('sprite', 48, None),))))
            convert.assert_not_called()
        choices = scene.select(view(-560))
        self.assertEqual(choices, dict(heater='texture', door='sprite'))
        room, door = scene.compose(view(-560), choices)
        self.assertEqual(door.model.indices.size, 6)
        self.assertNotIn('heater', room.textures)

    def test_report_and_adapter_agree_on_the_same_view(self):
        rows = [view(z, tick=i) for i, z in enumerate((-560, -210, 0, 100, 200, 600))]
        report = self.scene.review(rows, 1)
        self.assertEqual([r['lods']['heater'] for r in rows],
                         ['texture', 'billboard', 'lod2', 'lod1', 'lod0', 'behind'])
        self.assertEqual(report['heater']['changes'][1]['frame'], 3288)
        self.assertEqual(report['heater']['mark'], dict(depth=548, level='billboard'))
        self.assertEqual(report['heater']['levels']['texture']['rgbaBytes'], 0)
        self.assertNotIn('texture', report['door']['levels'])
        self.assertEqual(len(self.scene.compose(rows[-1], rows[-1]['lods'])), 1)
        json.dumps(report, allow_nan=False)

    def test_forced_snapshot_preserves_replay(self):
        row = view(-560, lods={'heater': 'texture', 'door': 'billboard'})
        auto = snapshot(self.scene, row)
        forced = snapshot(self.scene, row, ['heater=billboard', 'door=lod2'])
        self.assertEqual(forced['triangles']-auto['triangles'], 250)
        self.assertNotEqual(auto['sha256'], forced['sha256'])
        self.assertEqual(snapshot(self.scene, row), auto)
        for invalid in [['door=texture'], ['lamp=lod0'], ['door=lod0', 'door=lod2']]:
            self.assertRaises(ValueError, snapshot, self.scene, row, invalid)

    @unittest.skipUnless(os.environ.get('HELENGINE_LOD_CHECK'), 'Build CheckLods.csproj first')
    def test_round_trip_with_helengine(self):
        for heater, door in [('lod0', 'lod0'), ('lod1', 'lod1'), ('lod2', 'lod2'),
                             ('billboard', 'billboard'), ('texture', 'behind')]:
            with self.subTest(heater=heater):
                parts = self.scene.compose(view(), dict(heater=heater, door=door))
                data = b''.join(struct.pack('<i', len(raw))+raw for part in parts for _, raw in part.assets())
                subprocess.run(['dotnet', os.environ['HELENGINE_LOD_CHECK']], input=data+bytes(4), check=True)


if __name__ == '__main__':
    unittest.main()
