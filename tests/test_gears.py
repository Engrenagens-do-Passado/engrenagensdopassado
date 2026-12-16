"""Exercise the launch boundary without copying or modifying any game files."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'native'))
import gears
import launch
import obs
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import obs_metrics


class InstallTest(unittest.TestCase):
    def test_absent_or_substituted_executable_stops_before_ssh(self):
        with patch.object(launch.subprocess, 'run') as ssh:
            with patch.object(Path, 'is_file', return_value=False):
                with self.assertRaisesRegex(SystemExit, 'PC required'):
                    launch.main()
            with patch.object(Path, 'is_file', return_value=True), \
                 patch.object(Path, 'read_bytes', return_value=b'placeholder'):
                with self.assertRaisesRegex(SystemExit, 'executable'):
                    launch.main()
            ssh.assert_not_called()

    def test_package_cache_cannot_authorize_another_run(self):
        self.addCleanup(gears.package.cache_clear)
        files = {name+'.upk': name.encode() for name in gears.PACKAGES}
        files['WarGame-G4WLive.exe'] = b'test executable'
        expected = {name: sha256(name.encode()).hexdigest() for name in gears.PACKAGES}
        with patch.object(gears, 'GAME_EXE', sha256(b'test executable').hexdigest()), \
             patch.object(gears, 'PACKAGES', expected), \
             patch.object(Path, 'is_file', lambda p: p.name in files), \
             patch.object(Path, 'read_bytes', lambda p: files[p.name]):
            gears.require_game()
            files['WarfareUISkin.upk'] = b'changed'
            with self.assertRaisesRegex(SystemExit, 'Unsupported.*package'):
                gears.require_game()
            del files['WarfareUISkin.upk']
            with self.assertRaisesRegex(SystemExit, 'Missing'):
                gears.require_game()


class SessionTest(unittest.TestCase):
    def test_capture_metrics_follow_simulation_not_host_speed(self):
        log = """ENG_CAPTURE unlimited
ENG_ROOM source=123 triangles=123 patches=8 mode=6
[   1.0] ENG_OBS tick=0 yaw=0
[   1.1] ENG_STATS fps10=581 ram_kib=1700 update_us=44 draw_us=1234 replay_tick=90
[   2.7] ENG_STATS fps10=560 ram_kib=1700 update_us=51 draw_us=1345 replay_tick=600
[   3.0] ENG_OBS end hud=1 ticks=900 hash=565 dropped=0
"""
        self.assertEqual(obs_metrics.windows(log)['1']['samples'],
                         [[3000,581,1700,44,1234],[20000,560,1700,51,1345]])
        legacy = log.replace(' replay_tick=90','').replace(' replay_tick=600','')
        with self.assertRaises(ValueError):
            obs_metrics.windows(legacy)
        self.assertEqual(obs_metrics.windows(legacy.split('\n',1)[1])['1']['samples'][0][0],1500)

    def test_obs_gameplay_clock_and_mouse(self):
        def sample(ms, x=0, y=0, dx=0, dy=0, **keys):
            return dict(ms=ms,move_x=x,move_y=y,mouse_dx=dx,mouse_dy=dy,
                        **{name:keys.get(name,0) for name in obs.BUTTONS})
        data,events=obs.timeline([
            sample(0,dx=20),sample(72047,-1,1,11,-3,right_mouse=1),
            sample(72051,-1,1,12,-4),sample(72120),sample(115299)])
        self.assertEqual(len(data),3602*8)
        self.assertEqual(gears.payload_size(False,True,True)-gears.payload_size(False,True),
                         gears.ROOM_BYTES+gears.DOM_BYTES+len(data))
        self.assertEqual(data[:2235*8],bytes(2235*8))
        tick=(72047+obs.OFFSET_MS)*30//1000
        # The two mouse reports straddle the start of a new simulation tick.
        self.assertEqual(struct.unpack_from('<4bB',data,tick*8),(-127,127,*obs.sticks(11,-3),32))
        self.assertEqual(struct.unpack_from('<4bB',data,(tick+1)*8),(-127,127,*obs.sticks(12,-4),0))
        self.assertEqual(data[3504*8:],bytes((3602-3504)*8))
        self.assertEqual(events[0][0],0)
        self.assertTrue(all(abs(n)<=127 for n in obs.sticks(9000,-9000)))
        self.assertRaises(ValueError,obs.timeline,[sample(500),sample(10)])
        self.assertRaises(ValueError,gears.payload_size,False,False,True)

    def test_obs_direction_and_button_taps(self):
        idle={k:0 for k in ('move_x','move_y','mouse_dx','mouse_dy',*obs.BUTTONS)}
        data,events=obs.timeline([dict(idle,ms=72055,mouse_dx=-9,mouse_dy=8,left_mouse=1),
                                  dict(idle,ms=72065,mouse_dx=-10,mouse_dy=4)])
        sample=next(v for v in events if v[0]==2286)
        self.assertEqual(sample[3:5],list(obs.sticks(-19,12)))
        self.assertEqual(sample[5:], [16,-19,12])
        self.assertLess(sample[3],0)
        self.assertLess(sample[4],0)
        self.assertEqual(data[2287*8:],bytes((3602-2287)*8))

    def test_passage_aligns_mouse_and_ignores_route_menu(self):
        idle=dict.fromkeys(('move_x','move_y','mouse_dx','mouse_dy',*obs.BUTTONS),0)
        start=obs.PASSAGE_START*1000-obs.PASSAGE_MS
        data,events=obs.timeline([
            dict(idle,ms=0,mouse_dx=500),
            dict(idle,ms=start+100,mouse_dx=11),
            dict(idle,ms=start+14000,mouse_dx=30,left_mouse=1),
            dict(idle,ms=start+14005),
            dict(idle,ms=start+29000,mouse_dx=20),
            dict(idle,ms=start+30000,move_y=1)],passage=True)
        self.assertEqual(len(data),900*8)
        self.assertEqual(data[:3*8],bytes(3*8))
        self.assertEqual(struct.unpack_from('<4bB',data,3*8),(0,0,*obs.sticks(11*1.32,0),0))
        self.assertEqual(data[420*8:421*8],bytes(8))
        self.assertEqual(next(e[6:] for e in events if e[0]==420),[30,0])
        self.assertGreater(data[870*8+2],0)
        self.assertEqual(data[-8:],bytes(8))

    def test_analog_replay(self):
        replay = launch.replay_bytes()
        self.assertEqual(replay[:4], b'PAD1')
        self.assertEqual(len(replay), 4+2*621*4)
        for i in range(2):
            block = replay[4+i*621*4:4+(i+1)*621*4]
            samples = list(struct.iter_unpack('4b',block))
            self.assertTrue(all(any(s[axis] for s in samples) for axis in range(4)))
            self.assertTrue(any(abs(s[2])>90 for s in samples))

    def test_character_profile_requires_the_mesh_at_launch(self):
        blank = gears.blank_slot(False, True)
        size = gears.payload_size(False, True)
        payload = b'X'*gears.TILE_BYTES + b'MRC1' + bytes(gears.MARCUS_BYTES-4)
        self.assertEqual(len(payload), size)
        image = gears.session_image(blank, payload, False, True)
        self.assertEqual(image[16:],payload)
        with self.assertRaises(ValueError):
            gears.session_image(blank, b'X'*size, False, True)
        with self.assertRaises(ValueError):
            gears.check_template(blank, False)
        with self.assertRaises(ValueError):
            gears.payload_size(True, True)

    def test_room_slot_is_empty_on_disk_and_precedes_inputs(self):
        blank=gears.blank_slot(False,True,True)
        self.assertNotIn(b'S01A',blank)
        self.assertEqual(blank[16:],bytes(len(blank)-16))
        actor=b'X'*gears.TILE_BYTES+b'MRC1'+bytes(gears.MARCUS_BYTES-4)
        replay=b'P'*gears.OBS_BYTES
        with self.assertRaisesRegex(ValueError,'Missing S01'):
            gears.session_image(blank,actor+bytes(gears.ROOM_BYTES+gears.DOM_BYTES)+replay,False,True,True)
        room=b'S01A'+bytes(gears.ROOM_BYTES-4)
        with self.assertRaisesRegex(ValueError,'Missing Dom'):
            gears.session_image(blank,actor+room+bytes(gears.DOM_BYTES)+replay,False,True,True)
        dom=b'DOM1'+bytes(gears.DOM_BYTES-4)
        image=gears.session_image(blank,actor+room+dom+replay,False,True,True)
        self.assertEqual(image[-gears.OBS_BYTES:],replay)
        self.assertEqual(len(blank),len(image))
        with self.assertRaises(ValueError):
            gears.check_template(image,False,True,True)

    def test_steps_require_both_scenes_and_an_empty_template(self):
        flags=dict(menu=False,marcus=True,obs=True,steps=True)
        with self.assertRaises(ValueError):
            gears.blank_slot(False,True,steps=True)
        blank=gears.blank_slot(**flags)
        self.assertEqual(blank[16:],bytes(gears.payload_size(**flags)))
        play=(b'X'*gears.TILE_BYTES+b'MRC1'.ljust(gears.MARCUS_BYTES,b'\0')+
              b'S01A'.ljust(gears.ROOM_BYTES,b'\0')*2+b'DOM1'.ljust(gears.DOM_BYTES,b'\0')+
              b'P'*gears.OBS_BYTES+b'SPU3'.ljust(gears.STEPS_AUDIO_BYTES,b'\0'))
        with self.assertRaisesRegex(ValueError,'opening'):
            gears.session_image(blank,play+bytes(gears.INTRO_BYTES),**flags)
        full=play+b'CIN2'.ljust(gears.INTRO_BYTES,b'\0')
        with self.assertRaisesRegex(ValueError,'audio'):
            gears.session_image(blank,full.replace(b'SPU3',b'SPU2'),**flags)
        with self.assertRaisesRegex(ValueError,'Dom'):
            gears.session_image(blank,full.replace(b'DOM1',b'XXXX'),**flags)
        image=gears.session_image(blank,full,**flags)
        self.assertEqual(image[16:],full)
        with self.assertRaises(ValueError):
            gears.check_template(image,**flags)

    def test_new_recording_keeps_its_own_clock_and_late_buttons(self):
        idle=dict.fromkeys(('move_x','move_y','mouse_dx','mouse_dy',*obs.BUTTONS),0)
        rows=[dict(idle,ms=0),dict(idle,ms=116603,q=1,mouse_dx=12),
              dict(idle,ms=116650),dict(idle,ms=139871,g=1),
              dict(idle,ms=140000),dict(idle,ms=146405,e=1),dict(idle,ms=146500)]
        data,pad=obs.timeline(iter(rows),steps=True,uncut=True)
        self.assertEqual(len(data),(146500*30//1000+1)*8)
        for ms,flag in [(116603,64),(139871,128),(146405,2),(146500,0)]:
            self.assertEqual(data[(ms*30//1000)*8+4],flag)
        self.assertEqual(pad[1][3:5],list(obs.sticks(12*1.35,0)))
        rest,_=obs.timeline(iter(rows),steps=True,uncut=True,start_tick=3500)
        self.assertEqual(data[3500*8:],rest)

    def test_steps_focus_objectives_and_interaction_across_windows(self):
        # The first 12 CSV fields remain valid without Q, G or Ctrl.
        idle=dict.fromkeys(('move_x','move_y','mouse_dx','mouse_dy',*obs.BUTTONS[:6]),0)
        start=obs.STEPS_PLAY_MS-obs.STEPS_MS
        rows=[dict(idle,ms=start+18060,q=1,g=1,e=1),
              dict(idle,ms=start+18100),
              dict(idle,ms=start+27990,q=1),
              dict(idle,ms=start+28035,g=1,e=1),
              dict(idle,ms=start+28040,g=1),
              dict(idle,ms=start+28100,ctrl=1),
              dict(idle,ms=start+28140)]
        data,_=obs.timeline(rows,steps=True)
        self.assertEqual(data[541*8+4],0)
        self.assertEqual(data[-4],64)
        rest,pad=obs.timeline(rows,steps=True,start_tick=840)
        self.assertEqual(list(rest[4:40:8]),[64,130,128,8,0])
        self.assertEqual([row[5] for row in pad],[64,130,128,8,0])
        self.assertRaises(ValueError,obs.timeline,rows,steps=True,start_tick=-1)

    def test_steps_accept_only_the_route_choice_click(self):
        idle=dict.fromkeys(('move_x','move_y','mouse_dx','mouse_dy',*obs.BUTTONS),0)
        start=obs.STEPS_PLAY_MS-obs.STEPS_MS
        data,_=obs.timeline([
            dict(idle,ms=start+11000,left_mouse=1),
            dict(idle,ms=start+11050),
            dict(idle,ms=start+18070,mouse_dx=55,left_mouse=1),
            dict(idle,ms=start+18170),
            dict(idle,ms=start+19000,right_mouse=1),
        ],steps=True)
        self.assertEqual(data[330*8+4],0)
        self.assertEqual(struct.unpack_from('<4bB',data,542*8),(0,0,0,0,16))
        self.assertEqual(data[570*8+4],0)

    def test_steps_ignore_early_clicks_and_preserve_the_simulation_clock(self):
        idle=dict.fromkeys(('move_x','move_y','mouse_dx','mouse_dy',*obs.BUTTONS),0)
        start=obs.STEPS_PLAY_MS-obs.STEPS_MS
        data,pad=obs.timeline([
            dict(idle,ms=start-1,move_y=-1),
            dict(idle,ms=start+2000,move_y=1),
            dict(idle,ms=start+8000,left_mouse=1,mouse_dx=32),
            dict(idle,ms=start+8005),
            dict(idle,ms=start+25000,move_y=1)
        ],steps=True)
        self.assertEqual(len(data),840*8)
        self.assertEqual(data[:60*8],bytes(60*8))
        self.assertEqual(data[60*8+1],127)
        self.assertEqual(data[240*8:241*8],bytes(8))
        self.assertIn([240,0,0,0,0,0,32,0],pad)
        self.assertEqual(data[750*8+1],127)
        log="""ENG_CAPTURE unlimited
[ 1.0] ENG_STEPS start
[ 1.2] ENG_STATS fps10=596 ram_kib=4800 update_us=0 draw_us=1000 replay_tick=30
[ 1.5] ENG_ROOM source=100872 triangles=1520 patches=55 mode=6
[ 1.6] ENG_STEPS handoff tick=1643 available=3145728 dropped=0
[ 1.7] ENG_OBS tick=0 yaw=0
[ 1.8] ENG_STATS fps10=579 ram_kib=1858 update_us=70 draw_us=6000 replay_tick=1650
[ 2.0] ENG_OBS end hud=1 ticks=840 hash=123 dropped=0
"""
        result=obs_metrics.windows(log)['1']
        self.assertTrue(result['scene'].startswith('steps-'))
        self.assertEqual([p[0] for p in result['samples']],[1000,55000])

    @staticmethod
    def menu_effects():
        return b''.join((bytes(size-16)+b'\x08\x01'+bytes(14))*2
                        for _,size in gears.MENU_CUES)

    def test_blank_template_and_single_session(self):
        for menu in (False, True):
            with self.subTest(menu=menu):
                size = gears.payload_size(menu)
                template = b'PS-X EXE' + gears.blank_slot(menu) + b'end'
                self.assertEqual(template[24:-3], bytes(size))
                payload = b'X'*size
                if menu:
                    payload = payload[:gears.TILE_BYTES+gears.MENU_BYTES] + self.menu_effects() + (
                        b'\x08\x00'+b'X'*14)*(gears.MENU_MUSIC_BYTES//16)
                image = gears.session_image(template, payload, menu)
                self.assertEqual(len(image), len(template))
                self.assertEqual(struct.unpack_from('<4sI', image, 8), (b'GOW2', size))
                self.assertEqual(image[24:-3], payload)
                filled = template[:24] + payload + template[-3:]
                for bad in (image, filled, template*2, gears.blank_slot(not menu), b''):
                    with self.assertRaises(ValueError):
                        gears.session_image(bad, payload, menu)
                for bad in (b'', payload[:-1], payload+b'x', bytes(size),
                            b'x'*gears.TILE_BYTES+bytes(gears.MENU_BYTES)):
                    with self.assertRaises(ValueError):
                        gears.session_image(template, bad, menu)

    def test_menu_rejects_incomplete_images_and_bad_music_packets(self):
        template = gears.blank_slot(True)
        tile = b'X'*gears.TILE_BYTES
        art = b'Y'*gears.MENU_BYTES
        effects = self.menu_effects()
        audio = (b'\x08\x00'+b'X'*14)*(gears.MENU_MUSIC_BYTES//16)
        with self.assertRaisesRegex(ValueError, 'menu layers'):
            gears.session_image(template, tile+bytes(len(art))+effects+audio, True)
        for bad in (bytes(len(effects)),effects[:-15]+b'\x03'+effects[-14:]):
            with self.assertRaisesRegex(ValueError, 'stereo menu effect'):
                gears.session_image(template, tile+art+bad+audio, True)
        for bad in (bytes(len(audio)), audio[:256]+b'\x18'+audio[257:],
                    audio[:-16]+b'\x08\x03'+audio[-14:], b'\x0f'+audio[1:]):
            with self.assertRaisesRegex(ValueError, 'menu music'):
                gears.session_image(template, tile+art+effects+bad, True)


if __name__ == '__main__':
    unittest.main()
