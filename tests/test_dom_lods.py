"""Run python -B tests/test_dom_lods.py with the game and optional HELENGINE_LOD_CHECK."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest

import numpy as np
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native'))
import dom
import marcus
from dom_lods import AXES, LODS, detail_for_distance, dom_lods, simplify_body


class DomTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lods = tuple(dom_lods())

    def test_distance_and_topology(self):
        self.assertEqual([detail_for_distance(d) for d in (0, 400, 800)], list(LODS))
        self.assertEqual(detail_for_distance(300, 100, 200), LODS[-1])
        self.assertRaises(ValueError, detail_for_distance, 0, 200, 100)
        for lod, target in zip(self.lods, (12244, 1536, 384), strict=True):
            model = lod.model
            self.assertEqual(model.indices.size//3, target)
            self.assertEqual(lod.weights.shape, (len(model.positions), 4))
            self.assertEqual(lod.joints.shape, lod.weights.shape)
            self.assertTrue((lod.weights >= 0).all())
            self.assertLess(lod.joints.max(), len(lod.skeleton.paths))
            np.testing.assert_allclose(lod.weights.sum(1), 1, atol=1e-6)
            np.testing.assert_allclose(np.linalg.norm(model.normals, axis=1), 1, atol=1e-6)
            self.assertTrue(((model.texcoords >= 0) & (model.texcoords <= 1)).all())
            self.assertGreater(np.abs(lod.posed_positions(0)-lod.posed_positions(20)).max(), 1)

    def test_welded_body_matches_lowest_variant(self):
        pos, faces, *_ = dom.source()
        points, tri = simplify_body(pos, faces)
        self.assertEqual(len(tri), 384)
        centers = points[tri].mean(axis=1)
        self.assertGreaterEqual(((centers[:,2]>141)&(centers[:,1]>4)).sum(),20)
        self.assertEqual(len(np.unique(tri)), len(points))
        self.assertEqual(len(np.unique(np.sort(tri, axis=1), axis=0)), 384)
        model = self.lods[-1].model
        np.testing.assert_allclose(points[tri.ravel()] @ AXES.T, model.positions[model.indices], atol=1e-5)

    def test_bind_and_idle(self):
        pos, _, _, joints, weights, rig, _ = dom.source()
        translations, rotations = dom.idle(rig)
        bt, br = marcus.compose(rig[0], rig[2][None].copy(), rig[3][None].copy())
        offsets = np.einsum('nkji,nkj->nki', br[0, joints], pos[:, None]-bt[0, joints])
        world = np.einsum('nkij,nkj->nki', rotations[20, joints], offsets)+translations[20, joints]
        expected = np.einsum('nk,nki->ni', weights/255, world) @ AXES.T
        np.testing.assert_allclose(self.lods[0].posed_positions(20), expected, atol=5e-5)

    def test_hand_attachment_and_detail(self):
        _, _, _, _, _, rig, _ = dom.source()
        translation, rotation = dom.idle(rig)
        hand = marcus.HAND_ATTACHMENT
        for lod, count in zip(self.lods, (1530,384,96), strict=True):
            self.assertEqual(lod.accessory.indices.size, 3*count)
            np.testing.assert_allclose(np.linalg.norm(lod.accessory.normals,axis=1), 1, atol=1e-6)
            self.assertGreater(np.abs(lod.posed_accessory(0)-lod.posed_accessory(20)).max(), .1)
        pos = marcus.prop_mesh()[0] @ marcus.PROP_BASIS
        expected = pos @ rotation[20,hand].T + translation[20,hand]
        np.testing.assert_allclose(self.lods[0].posed_accessory(20),expected @ AXES.T,atol=1e-5)

    def test_clip_reconstructs_global_poses(self):
        rig = self.lods[0].skeleton
        clip = rig.idle_clip()
        version, duration, tracks = struct.unpack_from('<Bdi', clip, 15)
        self.assertEqual((version, tracks), (1, 108))
        self.assertAlmostEqual(duration, len(rig.translations)/30)
        cursor = 28
        t, r = [], []
        for path in rig.paths:
            length = struct.unpack_from('<i', clip, cursor)[0]
            cursor += 4
            self.assertEqual(clip[cursor:cursor+length].decode(), path)
            cursor += length+1
            for width, values in ((3, t), (4, r)):
                count = struct.unpack_from('<i', clip, cursor)[0]
                cursor += 4
                times = np.frombuffer(clip, '<f8', count, cursor)
                np.testing.assert_allclose(times, np.arange(count)/30)
                cursor += count*8
                keys = np.frombuffer(clip, '<f4', count*width, cursor).reshape(count, width)
                cursor += count*width*4
                np.testing.assert_array_equal(keys[0], keys[-1])
                values.append(keys[:-1])
            self.assertEqual(struct.unpack_from('<i', clip, cursor)[0], 0)
            cursor += 4
        self.assertEqual(cursor, len(clip))
        local_t = np.stack(t, axis=1).astype(float)
        local_r = Rotation.from_quat(np.stack(r, axis=1).reshape(-1, 4)).as_matrix()
        world_t, world_r = marcus.compose(rig.parents, local_t, local_r.reshape(rig.rotations.shape))
        np.testing.assert_allclose(world_t, rig.translations, atol=5e-5)
        np.testing.assert_allclose(world_r, rig.rotations, atol=1e-6)

    @unittest.skipUnless(os.environ.get('HELENGINE_LOD_CHECK'), 'Set HELENGINE_LOD_CHECK for .NET')
    def test_helengine(self):
        for lod in self.lods:
            data = bytearray()
            for _, payload in lod.assets():
                data.extend(struct.pack('<i', len(payload)))
                data.extend(payload)
            data.extend(bytes(4))
            subprocess.run(['dotnet', os.environ['HELENGINE_LOD_CHECK']], input=data, check=True)


if __name__ == '__main__':
    unittest.main()
