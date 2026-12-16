"""The campaign capture must reach the same playable interval as the PC take."""
import sys
import struct
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'native'), str(ROOT/'tools')]
import n64
import n64_opening
import publish_campaign_segment as publish


def trace():
    return """ENG_SEGMENT end=opening ticks=1643 presented=1643 dropped=0 captions=2047
ENG_TRANSITION_TIME 69.5
ENG_PLAY_MATERIALS player=767 companion=480 patches=152 tiles=174
ENG_FLOW opening=1643 stage=3
ENG_GAMEPLAY ready tick=1643 stage=3 live=0
ENG_PLAY_STATS fps10=300 ram_kib=3091 tick=30 frames=30
ENG_LOOK tick=1096 held=1 weight=52
ENG_LOOK tick=1107 held=1 weight=256
ENG_LOOK tick=1208 held=0 weight=204
ENG_LOOK tick=1219 held=0 weight=0
ENG_PLAY_AUDIO contacts=12 voices=7 prompts=1
ENG_PLAY_AV elapsed_us=42006003 played_us=42002345
ENG_ACTIONS mask=31 hud=2133256275
ENG_PROBE end ticks=1260 controls=1766896881 state=451916930 frames=1098 seen=31 tris=1683168 ok=1
"""


class Campaign(unittest.TestCase):
    def test_dialogue_is_audible_close_to_its_own_game_tick(self):
        import check_n64_opening as verify
        import numpy as np
        rate = 11025
        lines = [(30,0),(120,1),(210,2)]
        clips = np.random.default_rng(7).normal(size=(3,rate))
        mix = np.zeros(11*rate)
        shots = [[0,1],[300,11]]
        for tick,i in lines:
            start = round((1+tick/30+.056)*rate)
            mix[start:start+rate] = clips[i]
        offsets = verify.check_dialogue(mix,clips,lines,shots)
        self.assertTrue(all(abs(value-56)<1 for value in offsets))
        for wrong in (np.roll(mix,rate//4),np.zeros_like(mix)):
            with self.assertRaises(ValueError):
                verify.check_dialogue(wrong,clips,lines,shots)

    def test_replay_matches_the_pc_and_releases_the_ceiling_camera(self):
        result = n64.check_campaign(trace())
        self.assertEqual(result['interest'],dict(first=1096, full=1107, release=1208, returned=1219))
        self.assertEqual((result['ticks'],result['presented']), (1260,1098))
        for before, after in [('state=451916930','state=1'),('tick=1096','tick=1095'),
                              ('held=0 weight=0','held=0 weight=100'),('voices=7','voices=3'),
                              ('elapsed_us=420','elapsed_us=423'),('live=0','live=1'),
                              ('patches=152','patches=0')]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                n64.check_campaign(trace().replace(before,after))

    def test_gameplay_clock_uses_the_card_handoff_and_actual_frames(self):
        start = 69.5 + 124/60
        ticks = list(range(0,1260,30))+[1260]
        log = trace()+''.join(f'ENG_PLAY_TIME {i} {start+i/30} {i*1470}\n' for i in ticks)
        game = n64.check_campaign(log, True)
        self.assertEqual(game['transition'],69.5)
        game["shots"][5][0]+=2
        game["shots"][5][1]+=2/30
        points = publish.gameplay_points(game,start+42.07)
        self.assertEqual(points[0], [4985/60,start])
        self.assertEqual(points[-1], [7505/60,start+42])
        self.assertEqual(points[40], [(4985+2400)/60,start+40])
        with self.assertRaises(ValueError):
            publish.gameplay_points(game,start+40)
        game['shots'].pop(40)
        with self.assertRaises(ValueError):
            publish.gameplay_points(game,start+42.07)

    def test_cartridge_has_a_locked_sound_slot_for_each_gameplay_channel(self):
        for i in range(12):
            name=f'play{i}.wav64'
            self.assertIn(name,n64_opening.SIZES)
            self.assertTrue(n64_opening.blank(name).startswith(b'ENG:N64:CAMPAIGN:'))
        self.assertLess(sum(n64_opening.SIZES.values()),63*1024*1024)

    def test_full_campaign_clock_includes_the_last_partial_second(self):
        full = (trace().replace('1260','2064').replace('1766896881','3346998816')
                .replace('451916930','4244293899').replace('2133256275','317213414')
                .replace('42006003','68806003').replace('42002345','68802345'))
        start = 69.5 + 124/60
        log = full + ''.join(f'ENG_PLAY_TIME {i} {start+i/30} {i*1470}\n'
                             for i in [*range(0,2064,30),2064])
        game = n64.check_campaign(log, True, expected_ticks=2064)
        points = publish.gameplay_points(game,start+68.91)
        self.assertEqual(len(points),70)
        self.assertEqual(points[-2],[9065/60,start+68])
        self.assertEqual(points[-1],[9113/60,start+68.8])
        with self.assertRaises(ValueError):
            n64.check_campaign(trace(),expected_ticks=2064)
        with self.assertRaises(ValueError):
            n64.check_campaign(full,expected_ticks=1260)
        with self.assertRaises(ValueError):
            n64.check_campaign(full.replace('4244293899','451916930'))
        with self.assertRaises(ValueError):
            publish.gameplay_points(game,start+42)

    def test_real_pc_sound_bank_fits_the_cartridge(self):
        import campaign_harness
        import numpy as np
        voices = list(campaign_harness.gameplay_sounds(62))
        self.assertEqual(len(voices),12)
        for i,(rate,samples) in enumerate(voices):
            self.assertIn(rate,(11025,22050))
            self.assertTrue(np.isfinite(samples).all() and np.max(np.abs(samples))>.001)
            self.assertLessEqual(len(n64_opening.wave64(rate,samples)),
                                 n64_opening.SIZES[f'play{i}.wav64'])
        hz,bed = voices[0]
        self.assertAlmostEqual(len(bed)/hz, (840+62)/30-.18, places=3)

    def test_playable_materials_share_the_scene_slot(self):
        data = n64_opening.gameplay(False)
        self.assertEqual(len(data),n64_opening.SIZES['play.bin'])
        magic,size = struct.unpack_from('>4sI',data)
        self.assertEqual(magic,b'PLY3')
        self.assertFalse(any(data[2512:19024]))
        start = (size+7)&~7
        tag,tiles,player,companion,patches = struct.unpack_from('>4sHHHH',data,start)
        self.assertEqual(tag,b'TEX1')
        self.assertGreaterEqual(player,750)
        self.assertGreaterEqual(companion,460)
        self.assertEqual(patches,152)
        self.assertGreater(tiles,120)
        pos = start+16
        for tile,u,v,side in struct.iter_unpack('>4B',data[pos:pos+4*(player+companion)]):
            self.assertLess(tile,tiles)
            self.assertLessEqual(u+side,64)
            self.assertLessEqual(v+side,32)
        pos += 4*(player+companion)
        for tile,cols,rows,light in struct.iter_unpack('>4B',data[pos:pos+4*patches]):
            self.assertTrue(1<=cols<=4 and 1<=rows<=4 and light)
            self.assertLessEqual(tile+cols*rows,tiles)
        pos = (pos+4*patches+7)&~7
        self.assertEqual(set(data[pos+512+tiles*2048:]),{0})

    def test_localized_hud_has_nineteen_blits_and_the_pc_atlas(self):
        import n64_menu
        data = n64_menu.game_hud()
        self.assertEqual(data[:4],b'HUD2')
        self.assertLessEqual(len(data),64*1024)
        last=8+19*8+64*54*2
        self.assertTrue(any(data[160:last]))
        for w,h,x,y in struct.iter_unpack('>4H',data[8:160]):
            self.assertEqual(w%8,0)
            self.assertIn(h,(13,26))
            self.assertLessEqual(x+w,320)
            self.assertLessEqual(y+h,240)
            self.assertTrue(any(data[last:last+w*h]))
            last+=w*h
        self.assertEqual(last,len(data))


if __name__ == '__main__':
    unittest.main()
