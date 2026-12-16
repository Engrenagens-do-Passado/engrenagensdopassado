"""Check the in-memory cinematic, attachment lifetimes and the PS1 scene pool."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
import gears
import intro
import intro_ps1 as ps1


class OpeningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ps1.packet()
        _,cls.end,ticks,count = struct.unpack_from('<4sIHH',cls.data)
        offset = 12+ticks*24
        cls.blocks = []
        for _ in range(count):
            fields = ps1.HEADER.unpack_from(cls.data,offset)
            cls.blocks.append((offset,fields))
            offset += fields[0]
        if offset!=cls.end:
            raise ValueError('Mismatched scene block length')

    def test_launch_requires_game(self):
        with patch.object(gears,'require_game',side_effect=SystemExit):
            with self.assertRaises(SystemExit):
                ps1.packet()
        slot = gears.blank_slot(False,True,intro=True)
        self.assertFalse(any(slot[16:]))
        tile = b'\x01'*gears.TILE_BYTES
        image = gears.session_image(slot,tile+self.data,False,True,intro=True)
        self.assertEqual(image[:4],b'GOW2')
        self.assertEqual(image[16+len(tile):][:4],b'CIN1')
        with self.assertRaises(ValueError):
            gears.session_image(slot,tile+bytes(gears.INTRO_BYTES),False,True,intro=True)
        with self.assertRaises(ValueError):
            gears.payload_size(False,True,True,True)

    def test_animated_camera(self):
        self.assertEqual(struct.unpack_from('<H',self.data,8)[0],1724)
        poses = np.frombuffer(self.data,'<i2',intro.FRAMES*12,12).reshape(-1,12)
        r = poses[:,:9].reshape(-1,3,3)/4096
        np.testing.assert_allclose(np.linalg.det(r),1,atol=.001)
        self.assertGreater(np.ptp(poses[:,10]),300*16)

    def test_all_mesh_reads_in_range(self):
        self.assertEqual(len(self.blocks),11)
        for start,(size,first,end,n,m,joints,frames,page,kind,image,step) in self.blocks:
            self.assertTrue(0<=first<end<=intro.FRAMES)
            self.assertTrue(0<n<=768 and 0<joints<=128 and page<9)
            self.assertEqual(frames,(end-first+1)//2 if step else 1)
            offset = start+ps1.HEADER.size+image*ps1.TEXTURE
            bones = np.ndarray((n,2),'B',self.data,offset+12,(20,1))
            self.assertLess(bones[:,0].max(),joints)
            if kind not in (0,8):
                self.assertLess(bones[:,1].max(),joints)
            offset += n*20
            indices = np.ndarray((m,3),'<u2',self.data,offset,(12,2))
            uv = np.ndarray((m,3),'B',self.data,offset+7,(12,2))
            self.assertLess(indices.max(),n)
            self.assertLess(uv.max(),240)
            self.assertEqual(offset+m*12+joints*frames*24,start+size)

    def test_retire_without_moving_live_actors(self):
        self.assertEqual(len(self.data),gears.INTRO_BYTES)
        self.assertFalse(any(self.data[self.end:]))
        top = self.end
        self.assertGreaterEqual(len(self.data)-top,15360)
        blocks = self.blocks.copy()
        for tick,kind in [(447,7),(447,6),(799,5),(1076,4)]:
            pos,fields = blocks.pop()
            self.assertEqual((fields[2],fields[8]),(tick,kind))
            self.assertEqual(pos+fields[0],top)
            self.assertTrue(all(b[2]>=tick for _,b in blocks))
            top = pos
        self.assertGreater(self.end-top,1024*1024)
        self.assertEqual(sum(b[9] for _,b in self.blocks if b[7]==3),1)
        armor,shirt = [b for _,b in self.blocks if b[7]==1]
        self.assertEqual((shirt[8],armor[8]),(4,2))
        self.assertEqual(armor[1],1158)
        self.assertGreater(armor[1]-shirt[2],2)
        self.assertEqual((shirt[9],armor[9]),(1,1))


if __name__=='__main__':
    unittest.main()
