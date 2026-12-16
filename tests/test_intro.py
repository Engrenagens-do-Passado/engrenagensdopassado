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
import intro_captions as captions
import intro_ps1 as ps1


class OpeningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ps1.packet()
        _,cls.end,ticks,count = struct.unpack_from('<4sIHH',cls.data)
        offset = 12+ticks*24
        cls.captions = [captions.CAPTION.unpack_from(cls.data,offset+i*captions.CAPTION.size)
                        for i in range(captions.COUNT)]
        offset += captions.COUNT*captions.CAPTION.size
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
        self.assertEqual(image[16+len(tile):][:4],b'CIN2')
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

    def test_captions(self):
        self.assertEqual([c[0] for c in self.captions],
                         [563,827,870,1100,1206,1302,1333,1430,1520,1561,1620])
        end = 0
        for start,stop,*text in self.captions:
            self.assertTrue(end<=start<stop<=intro.FRAMES)
            self.assertTrue(text[0])
            for glyph in filter(None,text):
                self.assertTrue(0<(glyph&65535)<=308)
                self.assertTrue(200<=((glyph>>16)&255)<=232-14)
                self.assertLess(glyph>>24,90)
            end = stop
        self.assertTrue(any(self.data[-captions.FONT_BYTES:]))
        scene = intro.Level(package=intro.wretch.SCENE,checksum=intro.wretch.SCENE_HASH)
        en,font = captions.typeset(captions.dialogue(scene),intro.FPS,translation=None)
        self.assertEqual(len(en),captions.CAPTION.size*11)
        self.assertEqual(len(font),captions.FONT_BYTES)

    def test_route_ui_preserves_the_replay_and_fits_the_gameplay_texture_page(self):
        import path_ui
        n=path_ui.STEPS_TICKS*8
        inputs=b'X'*n+bytes(path_ui.OBS_BYTES-n)
        for language in (None,path_ui.LOCAL):
            data=path_ui.pack(inputs,language)
            self.assertEqual(len(data),len(inputs))
            self.assertEqual(data[:n],inputs[:n])
            self.assertEqual(struct.unpack_from('<4sI',data,n),(b'UI02',19))
            for i in range(19):
                count,rows,*glyphs=captions.CAPTION.unpack_from(data,n+8+i*260)
                self.assertTrue(0<count<=64 and rows in (1,2))
                for g in glyphs[:count]:
                    self.assertTrue(0<(g&65535)<=308 and (g>>24)<84)
            start=n+8+19*260
            self.assertTrue(any(data[start:start+8192]))
            self.assertFalse(any(data[start+8192:]))
        with self.assertRaises(ValueError):
            path_ui.pack(inputs[:-1]+b'X')

    def test_jack_faces_the_camera_and_clears_the_pillar(self):
        start,fields = next((p,a) for p,a in self.blocks if a[8]==5)
        _,first,end,n,m,joints,frames,page,kind,image,step = fields
        offset = start+ps1.HEADER.size+ps1.TEXTURE
        skin = np.ndarray((n,3),'<i2',self.data,offset,(20,2))/64
        lamps = skin[-16:].reshape(4,4,3).mean(axis=1)
        offset += n*20+m*12
        pose = np.frombuffer(self.data,'<i2',frames*12,offset).reshape(-1,12)
        for tick in (753,769,789):
            row = pose[(tick-first)//step]
            xyz = lamps @ row[:9].reshape(3,3).T/4096+row[9:]/16
            self.assertTrue(np.all((xyz[:,1]>768)&(xyz[:,1]<895)))
            self.assertGreater(xyz[1,2]-xyz[0,2],5)
            self.assertGreater(abs(xyz[0,0]-xyz[2,0]),12)

    def test_retire_without_moving_live_actors(self):
        self.assertEqual(len(self.data),gears.INTRO_BYTES)
        self.assertFalse(any(self.data[self.end:-captions.FONT_BYTES]))
        top = self.end
        self.assertGreaterEqual(len(self.data)-top,15360)
        blocks = self.blocks.copy()
        for tick,kind in [(447,7),(447,6),(829,5),(1076,4)]:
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
