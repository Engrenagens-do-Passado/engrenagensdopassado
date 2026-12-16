"""Exercise the same editor serializer and runtime ContentManager as the campaign."""
from pathlib import Path
from dataclasses import replace
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native'))
import character_content
import game_content
import helengine_assets as he
import intro_ps1


class ImportedContent(unittest.TestCase):
    def setUp(self):
        self.positions = np.array([[1,2,3],[4,5,6],[7,1,9]],np.float32)
        self.uv = np.array([[0,0],[1,0],[0,1]],np.float32)
        self.indices = np.array([[0,1,2]],np.uint16)
        self.image = np.arange(4*4*4,dtype=np.uint8).reshape(4,4,4)
        self.image[:,:,3] = 255
        model = character_content.surface(self.positions,self.indices,self.uv,'stone')
        self.assets = {
            'room.model':model.serialize('room.model'),
            'room/stone.texture':he.texture_asset('room/stone.texture',self.image),
            'room/stone.material':he.material_asset('room/stone.material',False,False)
        }

    def test_assets_are_resolved_by_slot_and_id(self):
        actual = game_content.load(self.assets.items())
        np.testing.assert_array_equal(actual['room.model'].positions,self.positions @ character_content.AXES.T)
        np.testing.assert_array_equal(actual['room/stone.texture'],self.image)
        self.assertEqual(actual['room.model'].submeshes,(he.Submesh('stone',0,3),))
        self.assertEqual(actual['room/stone.material'],(0,2))
        for key in ('room/stone.texture','room/stone.material'):
            with self.assertRaisesRegex(ValueError,'Missing material or texture'):
                game_content.load((k,v) for k,v in self.assets.items() if k!=key)
        self.assets['other.model'] = self.assets.pop('room.model')
        with self.assertRaisesRegex(ValueError,'identity'):
            game_content.load(self.assets.items())

    def test_cinematic_cook_consumes_the_loaded_model(self):
        vertices = [(p,uv,0,120) for p,uv in zip(self.positions,self.uv)]
        original = game_content.load
        def moved(entries):
            catalog = original(entries)
            name, = [k for k in catalog if k.endswith('.model')]
            model = catalog[name]
            catalog[name] = replace(model,positions=model.positions+[-1,0,0])
            return catalog
        with patch.object(game_content,'load',side_effect=moved):
            verts,_,_ = intro_ps1.scenery_model('side',vertices,self.indices,self.image[:,:,:3])
        self.assertEqual(int.from_bytes(verts[:2],'little',signed=True),32)
        with patch.object(game_content,'load',side_effect=ValueError('missing model')):
            with self.assertRaisesRegex(ValueError,'missing model'):
                intro_ps1.scenery_model('side',vertices,self.indices,self.image[:,:,:3])

    def test_parent_local_animation_and_skin(self):
        from scipy.spatial.transform import Rotation
        import marcus
        r = np.tile(np.eye(3),(2,1,1))
        rig = ([-1,0],[0,1],np.array([[0.,0.,0.],[1.,1.,2.]]),r)
        weights = np.tile([180,75,0,0],(3,1))
        joints = np.tile([0,1,0,0],(3,1))
        body = (self.positions,self.indices,self.uv,joints,weights)
        loaded,rest,pixels = character_content.character('rig',body,rig,self.image[:,:,:3])
        for expected,result in zip(body,loaded,strict=True):
            np.testing.assert_array_equal(result,expected)
        np.testing.assert_array_equal(pixels,self.image[:,:,:3])
        np.testing.assert_allclose(rest[2],rig[2])
        t = np.tile(rig[2],(4,1,1))
        basis = np.tile(r,(4,1,1,1))
        angles = np.array([0,70,140,210])[:,None]
        basis[:,0] = Rotation.from_euler('z',angles,degrees=True).as_matrix()
        expected = marcus.compose(rig[0],t,basis)
        for rate in (15,30):
            actual = character_content.animation_set('rig',rest,{'turn':expected},rate,False)['turn']
            for a,b in zip(actual,expected,strict=True):
                np.testing.assert_allclose(a,b,atol=1.e-5)


if __name__ == '__main__':
    unittest.main()
