"""Run with python -B tests/test_prison_ps1.py in the game environment."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
import gears
import dom
from dom_ps1 import dom_data
from prison import encode, room_data
from prison_lods import projected_lod
from prison_room import Room
from prison_ue3 import Level


class RoomTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        gears.require_game()
        cls.room = Room(Level())
        cls.room.bake()
        cls.room.model()
        cls.model = projected_lod(cls.room.patches)
        cls.count = sum(cls.room.source.values())

    def packet(self,mode):
        return encode(self.model,self.room.tiles,self.room.draw_settings,self.count,mode)

    def test_real_room(self):
        self.assertEqual(len(self.room.actors),189)
        self.assertIn('door',self.room.tiles)
        self.assertIn('windows',self.room.tiles)
        self.assertGreater(self.count,50000)
        self.assertLessEqual(self.model.indices.size//3,1000)
        self.assertTrue(np.isfinite(self.model.positions).all())
        self.assertLess(self.model.indices.max(),len(self.model.positions))

    def test_ps1_projection_matches_model(self):
        binary = self.packet(0)
        self.assertEqual(len(binary),gears.ROOM_BYTES)
        magic,patches,triangles,originals,mode = struct.unpack_from('<4s4I',binary)
        self.assertEqual((magic,patches,triangles,originals,mode),
                         (b'S01A',len(self.model.submeshes),self.model.indices.size//3,self.count,0))
        pos = 32+64*8*2+192*384*2
        for part in self.model.submeshes:
            row = struct.unpack_from('<9h10B',binary,pos)
            np.testing.assert_allclose(np.array(row[:9]).reshape(3,3),
                                       self.model.positions[list(part.corners)],atol=.5)
            x,y,u,v,cols,rows,page,clut = row[9:17]
            self.assertTrue(x<u and y<v and page<6 and (page<3 or y>=128))
            self.assertEqual(list(self.room.tiles)[clut],part.material)
            self.assertTrue(0<cols<=12 and 0<rows<=8)
            self.assertEqual(cols*rows*6,part.count)
            pos += struct.calcsize('<9h10B')
        self.assertFalse(any(binary[pos:]))

    def test_tour_game_and_replay_share_the_scene(self):
        expected = self.packet(0)
        self.assertEqual(room_data(),expected)
        for mode in (1,3):
            data = self.packet(mode)
            self.assertEqual(data[16],mode)
            self.assertEqual(expected[:16],data[:16])
            self.assertEqual(expected[17:],data[17:])
        print('SHA-256 of S01 upload',sha256(expected).hexdigest())

    def test_two_rooms_share_one_bank(self):
        from prison import connected_data
        packet = connected_data(4)
        self.assertEqual(len(packet),gears.ROOM_BYTES)
        magic,n,triangles,_,mode,seam = struct.unpack_from('<4s3I2B',packet)
        hall=packet[19]
        self.assertEqual((magic,mode,triangles,n,seam,hall),(b'S01A',4,1986,116,32,54))
        offset = 32+64*8*2+192*384*2
        surfaces = [struct.unpack_from('<9h10B',packet,offset+28*i) for i in range(n)]
        self.assertEqual(sum(s[13]*s[14]*2 for s in surfaces[seam:hall]),558)
        self.assertEqual(sum(s[13]*s[14]*2 for s in surfaces[hall:]),516)
        # From the doorway, only the two sides of the broken bridge
        # and the far wall intersect the centre ray at eye height.
        walls=[]
        for face in surfaces[hall:]:
            a,b,c=np.array(face[:9]).reshape(3,3)
            points=np.array([a,b,c,b+c-a])
            self.assertGreaterEqual(points[:,0].min(),928)
            lo,hi=points.min(0),points.max(0)
            if lo[0]==hi[0] and lo[1]<142<hi[1] and lo[2]<112<hi[2]:
                walls.append(lo[0])
        self.assertEqual(sorted(walls),[2758,3038,4800])
        self.assertEqual(max(max(face[0],face[3],face[6]) for face in surfaces[seam:hall]),928)
        self.assertTrue(all(s[15]<6 and s[16]<32 for s in surfaces))
        self.assertTrue(any(s[0]==512 for s in surfaces[:seam]))
        self.assertTrue(any(s[0]==512 for s in surfaces[seam:]))
        self.assertFalse(any(packet[offset+28*n:]))

    def test_dom_at_script_destination_with_animated_attachment(self):
        packet = dom_data()
        self.assertEqual(len(packet),gears.DOM_BYTES)
        magic,n,faces,joints,frames,x,y,z = struct.unpack_from('<4s4H3h',packet)
        self.assertEqual((magic,frames,x,y,z),(b'DOM1',10,723,0,105))
        np.testing.assert_allclose(dom.marker(),[x,y,z],atol=.5)
        self.assertTrue(0<n<=320 and 384<faces<=480 and 0<joints<=80)
        self.assertGreater(self.model.positions[:,0].max(),x)
        off = 20+64+2*128*120
        bind = np.ndarray((n,3),'B',packet,off+12,(20,1))
        self.assertLess(bind[:,:2].max(),joints)
        self.assertGreater(bind[:,2].max(),0)
        hand = bind[-1,0]
        off += n*20
        for i,(a,b,c,u,v,s,t,p,q,page) in enumerate(struct.iter_unpack(
                '<3H7Bx',packet[off:off+14*faces])):
            self.assertTrue(max(a,b,c)<n and max(v,t,q)<120 and page<2)
            if i>=384:
                np.testing.assert_array_equal(bind[[a,b,c]],[[hand,hand,0]]*3)
        off += faces*14
        pose = np.frombuffer(packet,'<i2',frames*joints*12,off).reshape(frames,joints,12)
        self.assertGreater(np.ptp(pose[:,hand,9:],axis=0).max(),32)
        self.assertFalse(any(packet[off+pose.nbytes:]))


if __name__=='__main__':
    unittest.main()
