"""Check the supplied cinematic mesh, both Matinee actors and the PS1 viewer."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native'))
import gears
import wretch


class WretchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lods = tuple(wretch.wretch_lods())

    def test_source_requires_install(self):
        with patch.object(gears,'require_game',side_effect=SystemExit('No game')):
            with self.assertRaises(SystemExit):
                wretch.viewer_data()

    def test_lods_and_skin(self):
        for lod,faces in zip(self.lods,(10292,1536,512),strict=True):
            model = lod.model
            self.assertEqual(model.indices.size,3*faces)
            self.assertLess(model.indices.max(),len(model.positions))
            self.assertEqual(lod.bone_names[0],'Wretch_Root')
            self.assertEqual(len(lod.bone_names),69)
            self.assertEqual(lod.joints.shape,(len(model.positions),4))
            self.assertLess(lod.joints.max(),69)
            np.testing.assert_allclose(lod.weights.sum(1),1,atol=1e-6)
            np.testing.assert_allclose(np.linalg.norm(model.normals,axis=1),1,atol=1e-6)
            self.assertGreater(lod.texture[:,:,:3].std(),8)
            for name in ('Prison_A','Prison_B'):
                a,b = (lod.posed_positions(i,lod.clips[name]) for i in (0,60))
                self.assertTrue(np.isfinite(a).all() and np.isfinite(b).all())
                self.assertGreater(np.linalg.norm(a-b,axis=1).max(),15)

    def test_opening_groups(self):
        tracks = self.lods[0].tracks
        self.assertEqual(set(tracks),{'Wretch02','Wretch04'})
        for actor,expected,at in [('Wretch02','Prison_A',8.0428),('Wretch04','Prison_B',5.2167)]:
            keys = tracks[actor]
            self.assertEqual(keys[-2]['clip'],expected)
            self.assertAlmostEqual(keys[-2]['start'],at,places=3)
            self.assertEqual(keys[-1]['clip'],'climb_turn180')
            self.assertEqual(keys[0]['clip'],'run_a')
            self.assertTrue(all(a['start']<b['start'] for a,b in zip(keys,keys[1:])))
        self.assertEqual(tracks['Wretch02'][-3]['clip'],'Swipe')

    def test_upright_bind_keeps_cinematic_pose(self):
        (pos,_,_,joints,weights),rig,_,clips,_,_ = wretch.source()
        bt,br = wretch.marcus.compose(rig[0],rig[2][None].copy(),rig[3][None].copy())
        local = np.einsum('nkji,nkj->nki',br[0,joints],pos[:,None]-bt[0,joints])
        lod = self.lods[0]
        self.assertGreater(np.ptp(lod.model.positions[:,1]),120)
        for name in ('Prison_A','Prison_B'):
            t,r = clips[name]
            world = np.einsum('nkij,nkj->nki',r[67,joints],local)+t[67,joints]
            expected = np.einsum('nk,nki->ni',weights/255,world) @ wretch.AXES.T
            np.testing.assert_allclose(lod.posed_positions(67,lod.clips[name]),expected,atol=5e-5)

    def test_clip_binding_and_endpoints(self):
        lod = self.lods[-1]
        items = dict(lod.assets())
        self.assertEqual(len(items),9)
        for name,frames in zip(wretch.CLIPS,(20,26,231,266,45),strict=True):
            rig = lod.clips[name]
            self.assertEqual(rig.paths,lod.skeleton.paths)
            clip = items['characters/wretch/lod2/'+name.lower()+'.hanimclip']
            version,duration,count = struct.unpack_from('<Bdi',clip,15)
            self.assertEqual((version,count),(1,69))
            self.assertAlmostEqual(duration,frames/30)
            offset = 28+4+len(rig.paths[0])+1
            count = struct.unpack_from('<i',clip,offset)[0]
            self.assertEqual(count,frames+1)
            keys = np.frombuffer(clip,'<f4',3*count,offset+4+8*count).reshape(-1,3)
            np.testing.assert_allclose(keys[:-1],rig.translations[:,0],atol=1e-4)
            np.testing.assert_array_equal(keys[-1],keys[-2])
        self.assertGreater(np.ptp(lod.clips['run_a'].translations[:,0,2]),250)

    def test_viewer(self):
        data = wretch.viewer_data()
        self.assertEqual(len(data),gears.MARCUS_BYTES)
        header = struct.unpack_from('<4s5H7HHBB',data)
        self.assertEqual(header[:6],(b'MRC1',246,512,56,5,295))
        self.assertEqual(header[6:11],(20,26,231,266,45))
        end = 32+4*256*256*2+246*20+512*14+56*295*24
        self.assertFalse(any(data[end:]))

    @unittest.skipUnless(os.environ.get('HELENGINE_LOD_CHECK'),'Set HELENGINE_LOD_CHECK for .NET')
    def test_helengine(self):
        for lod in self.lods:
            data = b''.join(struct.pack('<i',len(v))+v for _,v in lod.assets())
            subprocess.run(['dotnet',os.environ['HELENGINE_LOD_CHECK']],input=data+bytes(4),check=True)


if __name__=='__main__':
    unittest.main()
