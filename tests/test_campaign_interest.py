"""Source and device checks for the campaign timeline."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'native'), str(ROOT/'tools')]
import campaign
import check_campaign
import campaign_review
import footage
import interest
import interest_review
from prison_ue3 import Level
import scene_shakes
import numpy as np


class Campaign(unittest.TestCase):
    def test_studio_panel_includes_frame_zero_and_the_transition(self):
        frame=bytearray(106*16)
        for y in range(2,14):
            frame[y*106+1]=185
        frame[6*106+9]=157
        frame[7*106+70:7*106+92]=bytes([206])*22
        self.assertEqual(campaign_review.panel_frames(frame*3),3)
        empty=bytes(len(frame))
        for i in (0,1,2):
            with self.assertRaisesRegex(ValueError,f'frame {i}'):
                campaign_review.panel_frames(frame*i+empty+frame*(2-i))
        with self.assertRaises(ValueError):
            campaign_review.panel_frames(frame[:-1])

    def test_studio_clock_uses_the_profile_recording(self):
        log="""[ 12.0] MediaCapture: Starting encoder thread.
[ 12.2] HVID_PLAY 320x240 fps=15/1 frame=0 base=0
[ 18.2] ENG_CAMPAIGN film=0 last_frame=89 displayed=90 dropped=0 underruns=0
[ 18.2] ENG_FILM_PANEL film=0 fps10=150
[ 18.4] HVID_PLAY 320x240 fps=15/1 frame=0 base=0
[ 27.2] ENG_CAMPAIGN film=1 last_frame=131 displayed=132 dropped=0 underruns=0
[ 27.2] ENG_FILM_PANEL film=1 fps10=149
[ 32.1] ENG_MENU page=1 row=0"""
        self.assertEqual(campaign_review.studio_anchors(log,20.5),
                         [[612/60,.2],[965/60,6.4],[1812/60,20.1]])
        for field in ('fps10=150','displayed=132','underruns=0','dropped=0','frame=0'):
            with self.assertRaises(ValueError):
                campaign_review.studio_anchors(log.replace(field,'missing'),20.5)

    def test_scene_begins_in_a_fresh_sector(self):
        for size in (2047,2048,2049):
            data = campaign.disc_data(b'm'*size,b's'*2701,b'g'*301,b'h'*42)
            tag,front,_,scene,play,hall = struct.unpack_from('<4s5I',data)
            self.assertEqual((tag,front,scene,play,hall),(b'CAM4',size,2701,301,42))
            offset = 2048 + ((size+2047)//2048)*2048
            self.assertEqual(data[2048:offset], b'm'*size+bytes(-size%2048))
            self.assertEqual(data[offset:offset+4096], b's'*2701+bytes(-2701%2048))
            self.assertEqual(data[offset+4096:offset+6144],b'g'*301+bytes(2048-301))
            self.assertEqual(data[offset+6144:],b'h'*42)

    def test_shared_memory_targets_are_soft_and_capacities_are_hard(self):
        from campaign_memory import MemoryProfile
        profile=MemoryProfile(2000,8000)
        line='ENG_RESIDENCY phase=opening tick=1 ram=2700 live=1200 opening=1100 gameplay=0'
        peak=profile.measure(line,('opening',))['phases']['opening']
        self.assertEqual(peak['overTarget'],700)
        for bad in (line.replace('ram=2700','ram=9000'),line.replace('live=1200','live=1'),''):
            with self.assertRaises(ValueError):
                profile.measure(bad,('opening',))

    def test_cannot_claim_release_before_gameplay_or_overlap_pending_sound(self):
        extent=dict(firstSector=10,byteLength=3*2048+3362816+1470608)
        log='\n'.join([
            'ENG_RESIDENCY phase=menu tick=0 ram=3100000 live=1700000 opening=0 gameplay=0',
            'ENG_CAMPAIGN menu_end lba=11 transferred=4096 scene=0',
            'ENG_MENU loading difficulty=1 seq=4',
            'ENG_CAMPAIGN read_start difficulty=1 bytes=0 lba=13 size=3362816',
            'ENG_RESIDENCY phase=loading tick=0 ram=4100000 live=3500000 opening=3362816 gameplay=0',
            'ENG_CAMPAIGN read_end bytes=3362816 transferred=3362816',
            'ENG_CAMPAIGN opening bytes=3362816 difficulty=1',
            'ENG_STEPS start',
            'ENG_RESIDENCY phase=opening tick=1 ram=3400000 live=2200000 opening=1250000 gameplay=0',
            'ENG_CAMPAIGN play_start tick=1437 bytes=0 lba=1655 size=1470608',
            'ENG_CAMPAIGN play_ready tick=1602 bytes=1470608 transferred=1472512 safe=1500000 wait=0',
            'ENG_INTRO closed available=1740800 captions=2047',
            'ENG_STEPS handoff tick=1643 available=1740800 dropped=0',
            'ENG_RESIDENCY phase=gameplay tick=1644 ram=3000000 live=1700000 opening=0 gameplay=1470608'])
        self.assertEqual(check_campaign.check_loading(log,extent),3362816)
        for key,bad in [('safe=1500000','safe=1400000'),('lba=1655','lba=1654'),
                        ('opening=0 gameplay=1470608','opening=10 gameplay=1470608'),
                        ('tick=1437 bytes=0','tick=1437 bytes=4096'),('ENG_INTRO closed','missing')]:
            with self.assertRaises(ValueError):
                check_campaign.check_loading(log.replace(key,bad),extent)

        hall_sector = 1655+(1306768+2047)//2048
        extent['byteLength'] = (hall_sector-10)*2048+163840
        log=log.replace('1470608','1306768').replace('1472512',str((1306768+2047)//2048*2048))
        self.assertIsNone(check_campaign.loading_report(log,extent,False)[1]['hall'])
        with self.assertRaises(ValueError):
            check_campaign.check_loading(log,extent)
        with self.assertRaises(ValueError):
            check_campaign.loading_report(log+'\nENG_PATH selected=522 route=1',extent,False)
        log+='\n'+'\n'.join(['ENG_PATH selected=522 route=1',
            f'ENG_CAMPAIGN hall_start tick=2165 bytes=0 lba={hall_sector} size=163840',
            'ENG_CAMPAIGN hall_ready tick=2188 bytes=163840 transferred=163840',
            'ENG_CAMPAIGN hall_enter tick=815'])
        report=check_campaign.check_streaming(log,extent,3362816)
        self.assertEqual(report['hall']['entryTick'],2458)
        self.assertEqual(check_campaign.check_loading(log,extent),3362816)
        for bad in (log.replace('route=1','route=2'),log.replace('bytes=0 lba='+str(hall_sector),'bytes=8 lba='+str(hall_sector)),
                    log.replace('tick=2165','tick=2164'),log.replace('tick=2188','tick=2459'),
                    log.replace('transferred=163840','transferred=163839')):
            with self.assertRaises(ValueError):
                check_campaign.check_loading(bad,extent)

    def test_physical_and_logical_ranges_gate_the_transition(self):
        log = '\n'.join(['ENG_CAMPAIGN menu_end lba=11 transferred=4096 scene=0',
                         'ENG_MENU loading difficulty=1 seq=4',
                         'ENG_CAMPAIGN read_start difficulty=1 bytes=0 lba=13 size=4097',
                         'ENG_CAMPAIGN read_end bytes=4097 transferred=6144',
                         'ENG_CAMPAIGN opening bytes=4097 difficulty=1'])
        extent = dict(firstSector=10, byteLength=3*2048+4097)
        self.assertEqual(check_campaign.check_loading(log, extent), 4097)
        for bad in (log.replace('scene=0','scene=12'),log.replace('lba=13','lba=12'),
                    log.replace('bytes=0','bytes=1'),log.replace('6144','4096'),
                    log.replace('loading difficulty=1','loading difficulty=0'),
                    '\n'.join(log.splitlines()[::-1])):
            with self.assertRaises(ValueError):
                check_campaign.check_loading(bad, extent)

    def test_attachment_and_actor_separate_after_first_pass(self):
        scene = interest.flyby()
        self.assertEqual((len(scene.target),len(scene.positions),scene.fox), (55,884,35))
        self.assertEqual((scene.fov,scene.window), (50,240))
        self.assertEqual(scene.motion_hash(), interest_review.FLIGHT_SHA)
        self.assertIsNone(scene.at(-1))
        self.assertIsNone(scene.at(884))
        self.assertIsNone(scene.at(239)['event'])
        self.assertIsNone(scene.at(240)['focus'])
        self.assertEqual(scene.at(35)['event'], 'ceilingCollapseRocketHit')
        self.assertLess(np.linalg.norm(scene.target[30]-scene.positions[30]), 100)
        self.assertGreater(np.linalg.norm(scene.target[-1]-scene.positions[80]), 2500)
        self.assertTrue(np.allclose(np.linalg.det(scene.rotations), 1))
        for order in ('<','>'):
            channel = scene.packet(order)
            self.assertEqual(len(channel), 2504)
            self.assertEqual(struct.unpack_from(order+'4s5H',channel),
                             (b'POI2',254,240,55,343,27))
            self.assertEqual(struct.unpack_from(order+'3h',channel,14),
                             tuple(np.rint(scene.target[0])))

            self.assertEqual(struct.unpack_from(order+'8h', channel,344+75*16), tuple(scene.shakes[75]))
        self.assertEqual([(c.node,c.start,c.ticks) for c in scene.impacts],
                         [(7215,54,30),(6973,75,21),(7214,102,9)])
        self.assertEqual(scene.shakes[[53,54,74,75,83,84,95,96,102,110,111],7].tolist(),
                         [0,1,1,3,3,2,2,0,4,4,0])
        self.assertEqual(scene.motors[[54,69,75,83,102,117]].tolist(),
                         [[153,153],[0,0],[245,163],[0,0],[255,255],[0,0]])

    def test_kismet_timing_depends_on_links_and_delay_variables(self):
        level = Level(package=interest.PACKAGE, checksum=interest.CHECKSUM)
        original = level.properties

        def delayed(index):
            return ({'FloatValue':2.0}, None) if index == 7417 else original(index)

        with patch.object(level, 'properties', side_effect=delayed):
            self.assertEqual(scene_shakes.timing(level,30), {7215:60,6973:75,7214:108})
        with patch.dict(level.objects, {7031:(None,None,None,b'')}):
            with self.assertRaisesRegex(ValueError, 'Missing S02 sequence link'):
                scene_shakes.timing(level,30)

    def test_drawn_views_are_distinct_from_updates_at_stock_speed(self):
        log = 'ENG_INTEREST tick=1151 rendered=0\nENG_INTEREST tick=1152 rendered=1'
        self.assertEqual(interest_review.drawn_samples(log,2),1)
        self.assertEqual(interest_review.drawn_samples('ENG_INTEREST tick=1151',1),1)
        for bad in (log.replace(' rendered=0',''), log.replace('rendered=0','rendered=2')):
            with self.assertRaises(ValueError):
                interest_review.drawn_samples(bad,2)

    def test_recording_clock_and_incomplete_devices(self):
        self.assertEqual(interest_review.at_frame(7177), 1096)
        self.assertEqual(interest_review.at_frame(7178), 1096)
        self.assertEqual(interest_review.at_frame(7241), 1128)
        self.assertEqual(interest_review.at_frame(7401), 1208)
        for frame in (4984,9113):
            with self.assertRaises(ValueError):
                interest_review.at_frame(frame)
        with self.assertRaises(ValueError):
            interest_review.device('ENG_OBS end hud=1 ticks=2064 hash=3346998816 dropped=0', [])

    def test_unmounted_media_never_writes_to_the_system_disk(self):
        with patch('os.path.ismount', return_value=False), patch.object(footage,'preserve') as write:
            self.assertIsNone(footage.historical_copy(Path('library'),{'digest':'menu/test.mp4'}))
            write.assert_not_called()

    def test_media_fallback_preserves_the_filename(self):
        with patch('os.path.ismount', side_effect=[False,True]), \
                patch.object(Path,'is_dir',return_value=True), patch.object(footage,'preserve') as write:
            name = 'menu/attempt.mp4'
            self.assertEqual(footage.historical_copy(Path('archive'), {'abc':name}), 'T')
            write.assert_called_once_with(Path('archive')/name,footage.MEDIA[1][1]/'videos'/'Engrenagens'/'footage'/name,'abc')


if __name__ == '__main__':
    unittest.main()
