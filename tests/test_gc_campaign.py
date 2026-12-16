"""GameCube campaign regression tests without a PC asset dump or an emulator."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'native'),str(ROOT/'tools'),str(Path('C:/dev/helworks/helengine-gc/tools'))]
import gc_campaign as gc
import gc_review
import gc_movie


def room(count,seam=0,boundary=0):
    data = bytearray(148512)
    struct.pack_into('<4sI',data,0,b'S01A',count)
    data[17],data[19] = seam,boundary
    for i in range(count):
        data.extend(struct.pack('<9h10B',*([0]*9),0,0,3,3,1,1,0,0,128,222 if i==count-1 else 0))
    return bytes(data)


class GameCubeCampaign(unittest.TestCase):
    def test_game_required_at_build_and_launch(self):
        with patch.object(gc.gears,'require_game',side_effect=SystemExit), patch('gamecube.send') as send:
            with self.assertRaises(SystemExit):
                gc.launch(None)
            send.assert_not_called()

    def test_duplicate_or_populated_slot_is_not_a_template(self):
        with patch.object(gc,'SLOTS',{'films':1}):
            disc = bytes(28)+bytes.fromhex('c2339f3d')+gc.blank('films')
            gc.check(disc)
            for wrong in (disc+gc.blank('films'),disc[:-1]+b'1',disc[4:]):
                with self.assertRaises(ValueError):
                    gc.check(wrong)

    def test_aligned_bank_bounds(self):
        data = gc.bank(b'FIL1',[b'abc',b'1234'],1)
        self.assertEqual(len(data)%2048,0)
        self.assertEqual(struct.unpack_from('>4I',data,32),(64,3,96,4))
        for entries in ([b''],[bytes(gc.MIB)]):
            with self.assertRaises(ValueError):
                gc.bank(b'FIL1',entries,1)

    def test_vista_does_not_include_the_return_wall(self):
        packet,textures = gc.sectors(room(6,2,4),room(3))
        self.assertEqual(struct.unpack('>II',textures[6]),(5,2))
        self.assertEqual(len(packet),6+9*26)
        self.assertEqual(packet[-6],1)
        self.assertEqual(textures[1][32:],bytes(32))
        with self.assertRaises(ValueError):
            gc.sectors(room(6,2,6),room(3))

    def test_tile_order_and_movie_constraints(self):
        data = gc_movie.tiled(np.arange(32).reshape(4,8))
        self.assertEqual(struct.unpack_from('>5H',data),(0,1,2,3,8))
        self.assertEqual(struct.unpack_from('>H',data,32),(4,))
        self.assertEqual(gc_movie.audio_span(143,None),(137280,1920))
        with self.assertRaises(ValueError):
            gc_movie.validate_packet(None,bytes(gc_movie.VIDEO-1),bytes(1920))

    def test_refuse_unverified_or_overclocked_hardware(self):
        for build in ('', 'ENG_BUILD dolphin CPU 800% RAM 24 MiB EFB 2 MiB TEX 1 MiB ARAM 16 MiB'):
            with self.assertRaisesRegex(ValueError,'hardware profile'):
                gc.verify(build)

    def test_capture_must_cover_door_on_both_tracks(self):
        gc_review.check_tracks(164.7,164.482,163.817)
        for v,a in [(164.,163.8),(163.7,164.),(164.,164.6),(166.,166.)]:
            with self.assertRaises(ValueError):
                gc_review.check_tracks(v,a,163.817)

    def test_clock_requires_every_presented_marker(self):
        frames=gc_review.expected_frames()
        self.assertTrue({7177,7327,7401,7423,9113}.issubset(frames))
        marks={'clock':[[f,20+f/60] for f in frames]}
        times=[20.03+f/60 for f in frames]
        clock,jitter=gc_review.timing(marks,times)
        self.assertEqual(len(clock),len(frames))
        self.assertEqual(jitter,0)
        for damaged in (times[:-1],times[:12]+[times[12]+1]+times[13:]):
            with self.assertRaises(ValueError):
                gc_review.timing(marks,damaged)


if __name__=='__main__':
    unittest.main()
