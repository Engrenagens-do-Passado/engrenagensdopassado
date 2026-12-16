"""The cartridge must follow the shared campaign menu before reading the prison."""
from pathlib import Path
import sys
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from publish_campaign_segment import opening_points
import n64
import n64_menu as menu


LOG = """ENG_FMV ram_kib=3559
ENG_STUDIOS end
ENG_MENU ready=1 page=0 replay=1
ENG_MENU_STATS fps10=300 ram_kib=2943 dropped=0
ENG_MENU_CMD tick=60 key=A
ENG_BUTTON_TIME 2.0
ENG_MENU page=1 row=0 tick=60
ENG_MENU_TIME 1 2.01
ENG_MENU_CMD tick=138 key=A
ENG_BUTTON_TIME 4.6
ENG_MENU page=2 row=0 tick=144
ENG_MENU_TIME 2 4.8
ENG_MENU_CMD tick=178 key=A
ENG_BUTTON_TIME 5.93
ENG_MENU page=11 row=0 tick=184
ENG_MENU_TIME 11 6.14
ENG_MENU_CMD tick=238 key=A
ENG_BUTTON_TIME 7.93
ENG_MENU page=12 row=0 tick=244
ENG_MENU_TIME 12 8.13
ENG_MENU_CMD tick=358 key=DOWN
ENG_BUTTON_TIME 11.93
ENG_MENU card=1 tick=358
ENG_MENU_CMD tick=408 key=A
ENG_BUTTON_TIME 13.6
ENG_MENU page=13 row=0 tick=408
ENG_MENU_TIME 13 13.61
ENG_MENU_STATS fps10=300 ram_kib=2940 dropped=0
ENG_MENU end difficulty=1 ticks=439 shown=439
ENG_SEGMENT start=opening ram=4194304
ENG_MENU_TIME opening 14.7
ENG_STATS fps10=296 ram_kib=2962 dropped=0
"""


class MenuTests(unittest.TestCase):
    def test_sdl_clock_ignores_the_emulator_shutdown_tail(self):
        from n64_linux import capture_rate
        samples=[(14.8002,655360),(24.87,1101824),(45.2458,2004992),(69.7815,3092480)]
        self.assertLess(abs(capture_rate(samples,44100)-44327),20)
        with self.assertRaises(RuntimeError):
            capture_rate([],44100)

    def test_controller_requires_a_live_move_and_release(self):
        log = """ENG_GAMEPLAY ready tick=1643 stage=3 live=1
ENG_PAD keys=0 tick=1 lx=0 ly=0 x=0 z=-22528
ENG_PAD keys=1 tick=2 lx=0 ly=127 x=0 z=-22528
ENG_PAD keys=0 tick=15 lx=0 ly=0 x=0 z=-22312
"""
        self.assertEqual(n64.check_pad(log)['releaseTick'],15)
        for old,new in [('live=1','live=0'),('ly=127','ly=0'),('z=-22312','z=-22528')]:
            with self.assertRaises(ValueError):
                n64.check_pad(log.replace(old,new))

    def test_texture_format_and_cutout(self):
        image = Image.new('RGBA', (4,1))
        image.putdata([(255,0,0,255),(0,255,0,255),(0,0,255,255),(0,0,0,0)])
        self.assertEqual(menu.rgba16(image), bytes.fromhex('f801 07c1 003f 0000'))
        self.assertEqual(menu.rgba16(Image.new('RGBA',(1,1),(255,255,255,128))),bytes.fromhex('8421'))

    def test_live_input_has_no_commands(self):
        self.assertFalse(any(menu.input_track(False)))
        self.assertEqual(len(menu.input_track(True)), menu.HEADER-16)

    def test_replay_clock_and_memory(self):
        info = menu.check_menu(LOG, True)
        self.assertEqual(info['difficulty'], 1)
        self.assertEqual(info['buttons'][4], [11.93,'DOWN'])
        self.assertEqual(info['presented'],439)
        self.assertNotIn('times',menu.check_menu(LOG))
        memory = n64.campaign_memory(LOG,False,4194304)
        self.assertEqual(tuple(memory['phases']),('studios','menu','opening'))
        self.assertEqual(memory['phases']['menu']['ram'],2943*1024)

    def test_audio_tracks_the_dac_even_with_frame_loss(self):
        log = 'ENG_AV elapsed_us=54761644 played_us=54784669'
        self.assertEqual(n64.opening_clock(log,1643,30)['playedUs'],54784669)
        for wrong in ('',log+'\n'+log,log.replace('54761644','56800000'),
                      log.replace('54784669','52000000')):
            with self.assertRaises(ValueError):
                n64.opening_clock(wrong,1643,30)

    def test_black_transition_does_not_slow_the_opening(self):
        stamps = ''.join(f'ENG_SHOT_TIME {tick} {14.74+tick/30} {tick*1470}\n'
                         for tick in range(0,1643,30))
        info = menu.check_menu(LOG+stamps,True)
        clock = opening_points(info,69.51,1643,30)
        self.assertEqual(clock[0],[1575/60,14.74])
        self.assertEqual(clock[38],[1575/60+38,52.74])
        self.assertAlmostEqual(clock[-1][0],4861/60)
        self.assertLess(clock[-1][0],4985/60-2)
        info['shots'].pop()
        with self.assertRaises(ValueError):
            opening_points(info,69.51,1643,30)

    def test_reject_wrong_order_missing_command_or_difficulty(self):
        for old, new in [('page=2 ','page=11 '),(' key=DOWN',' key=A'),
                         ('difficulty=1','difficulty=0'),('opening 14.7','opening 3.0'),
                         ('ENG_BUTTON_TIME 5.93',''),('ENG_STUDIOS end',''),
                         ('shown=439','shown=440')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                menu.check_menu(LOG.replace(old,new), True)


if __name__=='__main__':
    unittest.main()
