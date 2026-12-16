"""Run with python -B tests/test_prison_lods.py in the game environment.

For the engine round trip, build tests/CheckLods.csproj with --artifacts-path
inside a Sweet Storage lease, then set HELENGINE_LOD_CHECK to CheckLods.dll.
Pass -p:EngineBin=<directory> to select other prebuilt Helengine assemblies.
"""
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest
from unittest.mock import patch

import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT/'native'))
from prison_lods import Detail, LODS, projected_lod, room_lod, room_lods


class ConversionTest(unittest.TestCase):
    def test_install_required_even_with_supplied_map(self):
        with patch('prison_lods.require_game', side_effect=SystemExit), patch('prison_lods.Level') as level:
            for detail in LODS:
                with self.assertRaises(SystemExit):
                    room_lod(detail, PROJECT/'references/entrada/CookedPC')
            level.assert_not_called()

    def test_projected_coordinates_and_uv(self):
        grid = projected_lod([('wall', (128, 1040, 128), (6, 0, 0), (0, 0, 8), 3, 4)])
        corners = list(grid.submeshes[0].corners)
        np.testing.assert_array_equal(grid.positions[corners], [[0, 0, 0], [-6, 0, 0], [0, 8, 0]])
        np.testing.assert_array_equal(grid.texcoords[corners], [[0, 0], [1, 0], [0, 1]])
        self.assertEqual(grid.indices.size, 3*4*6)
        self.assertRaises(ValueError, Detail, 'invalid', 256, -1)


class S01Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lods = tuple(room_lods())

    def test_wait_marker_has_floor_at_every_detail(self):
        from dom import marker
        x, _, z = marker()
        for lod in self.lods:
            model = lod.model
            faces = model.positions[model.indices.reshape(-1,3)]
            floor = faces[(np.abs(faces[:,:,1]) < .01).all(1)]
            a,b,c = (floor[:,:,[0,2]]-[x,z]).transpose(1,0,2)
            def cross(u,v):
                return u[:,0]*v[:,1]-u[:,1]*v[:,0]
            signs = np.column_stack((cross(a,b),cross(b,c),cross(c,a)))
            self.assertTrue(((signs<=0).all(1)|(signs>=0).all(1)).any(),lod.detail.name)

    def test_geometry(self):
        high, medium, projected = self.lods
        self.assertGreater(high.model.indices.size, medium.model.indices.size)
        self.assertGreater(medium.model.indices.size, projected.model.indices.size)
        self.assertEqual(high.textures.keys(), medium.textures.keys())
        self.assertEqual(high.source_count, medium.source_count)
        self.assertEqual(high.model.indices.dtype, np.uint32)
        self.assertEqual(medium.model.indices.dtype, np.uint16)
        self.assertEqual(len(projected.draw_settings), len(projected.model.submeshes))
        for lod in self.lods:
            model = lod.model
            self.assertEqual(set(lod.textures), {part.material for part in model.submeshes})
            np.testing.assert_allclose(np.linalg.norm(model.normals, axis=1), 1, atol=1e-5)
            a, b, c = model.positions[model.indices.reshape(-1, 3)].transpose(1, 0, 2)
            self.assertTrue((np.linalg.norm(np.cross(b-a, c-a), axis=1) > 0).all())
            for tile in lod.textures.values():
                self.assertLessEqual(max(tile.shape[:2]), lod.detail.texture_limit)
            print(lod.detail.name, len(model.positions), 'vertices,', model.indices.size//3,
                  'triangles,', len(lod.textures), 'materials')

    def test_floor_winding_and_cell(self):
        for lod in self.lods[:2]:
            model = lod.model
            floor = next(p for p in model.submeshes if p.material == 'RB_Prison_Floors_Tile01_Mat')
            idx = model.indices[floor.start:floor.start+floor.count]
            self.assertTrue((model.normals[idx, 1] > .99).all())
            np.testing.assert_allclose(model.positions[idx, 1], 0, atol=.01)
            mask = lod.textures['COG_LostTarp1_CP_Mat'][:, :, 3]
            self.assertLess(mask.min(), mask.max())
            self.assertFalse(any('Gore' in slot for slot in lod.textures))

    @unittest.skipUnless(os.environ.get('HELENGINE_LOD_CHECK'), 'Set HELENGINE_LOD_CHECK for .NET')
    def test_helengine(self):
        for lod in self.lods:
            data = bytearray()
            for _, payload in lod.assets():
                data.extend(struct.pack('<i', len(payload)))
                data.extend(payload)
            data.extend(bytes(4))
            subprocess.run(['dotnet', os.environ['HELENGINE_LOD_CHECK']], input=data, check=True)


class PassageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from prison_s02 import passage_lods
        cls.lods = tuple(passage_lods())

    def test_lods(self):
        self.assertEqual([lod.model.indices.size//3 for lod in self.lods],[29934,12443,558])
        for lod in self.lods:
            self.assertEqual(lod.sector,'s02')
            self.assertTrue(all(name.startswith('rooms/sp_prison_s02/') for name,_ in lod.assets()))
            self.assertEqual(set(lod.textures),{s.material for s in lod.model.submeshes})
            np.testing.assert_allclose(np.linalg.norm(lod.model.normals,axis=1),1,atol=1e-5)
            p = lod.model.positions
            self.assertTrue(((abs(p[:,0]-512)<.01)&(abs(p[:,1])<.01)).any())
            self.assertTrue(((abs(p[:,0]-896)<.01)&(abs(p[:,1])<.01)).any())
        # The opening ends flush with the cell block. No camera-facing cap.
        self.assertEqual(self.lods[-1].model.positions[:,0].max(),928)
        self.assertNotIn('s02view',self.lods[-1].textures)
        for name in ('s02in','s02out'):
            mask = self.lods[-1].textures[name][:,:,3]
            self.assertLess(mask[70,64],108)
            self.assertGreater(mask[0,64],107)

    @unittest.skipUnless(os.environ.get('HELENGINE_LOD_CHECK'), 'Set HELENGINE_LOD_CHECK for .NET')
    def test_engine(self):
        for lod in self.lods:
            data = b''.join(struct.pack('<i',len(asset))+asset for _,asset in lod.assets())
            subprocess.run(['dotnet',os.environ['HELENGINE_LOD_CHECK']],input=data+bytes(4),check=True)


class CellBlockTest(unittest.TestCase):
    def test_interactive_door_is_independent_of_the_static_tour(self):
        from gears import ROOM_BYTES
        from prison import block_data
        packet=block_data(8)
        self.assertEqual(len(packet),ROOM_BYTES)
        self.assertEqual(struct.unpack_from('<4s3IB',packet),(b'S01A',98,2132,462838,8))
        patch=struct.Struct('<9h10B')
        offset=32+32*16*2+384*768//2
        panels=[patch.unpack_from(packet,offset+i*patch.size) for i in range(98)]
        self.assertEqual([p[-1] for p in panels].count(222),1)
        shade,door=panels[-2:]
        self.assertEqual(door[:9],(1232,252,1312,1448,252,1312,1232,0,1312))
        self.assertEqual(door[9:16],(0,192,63,255,4,4,5))
        self.assertGreater(shade[2],door[2])
        self.assertEqual((door[-1],shade[-1]),(222,246))

    def test_block_lods(self):
        from prison_block import block_lods
        from prison import block_data
        sizes=[]
        original=None
        for lod in block_lods():
            model=lod.model
            self.assertEqual(set(lod.textures),{part.material for part in model.submeshes})
            self.assertTrue(np.isfinite(model.normals).all())
            self.assertEqual(lod.source_count,original or lod.source_count)
            original=lod.source_count
            sizes.append(model.indices.size//3)
            if os.environ.get('HELENGINE_LOD_CHECK'):
                data=b''.join(struct.pack('<i',len(asset))+asset for _,asset in lod.assets())
                subprocess.run(['dotnet',os.environ['HELENGINE_LOD_CHECK']],input=data+bytes(4),check=True)
        self.assertGreater(sizes[0],sizes[1])
        self.assertGreater(sizes[1],sizes[2])
        self.assertLess(sizes[2],2400)
        from gears import ROOM_BYTES
        packet=block_data()
        self.assertEqual(len(packet),ROOM_BYTES)
        self.assertEqual(struct.unpack_from('<4s3IB',packet),(b'S01A',len(model.submeshes),sizes[2],original,7))


if __name__ == '__main__':
    unittest.main()
