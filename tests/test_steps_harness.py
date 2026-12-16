from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import check_steps_take
import gears
import review_profile
import steps_harness as case
import steps_material


class StepsHarness(unittest.TestCase):
    def test_profiles(self):
        for emulator, cpu, ram in [('duckstation',100,2),('duckstation',100,8),('duckstation',800,8),
                                   ('psoxide',800,32),('psoxide',100,32),('gopher64',100,4),
                                   ('flycast',100,16),('dolphin',100,24)]:
            hw=review_profile.profile(emulator,cpu,ram)
            vf=hw.filter('setsar=1')
            self.assertIn(f'CPU {cpu}% RAM {ram} MiB',vf)
            self.assertTrue(vf.startswith('setsar=1,drawtext='))
            self.assertIn('x=w-text_w-5:y=4',vf)
        self.assertIn('compartilhada',review_profile.profile('gopher64').label)
        for args in [('gopher64',800),('gopher64',100,8),('duckstation',800,2),('psoxide',100,8),('other',100)]:
            with self.assertRaises(ValueError):
                review_profile.profile(*args)

    def test_half_open_frame_mapping(self):
        for frame,source,tick in [(3286,6562,0),(3287,6563,0),(4728,8004,721),(4965,8241,839)]:
            self.assertEqual(case.at_frame(frame),dict(frame=frame,sourceFrame=source,tick=tick))
        for frame in (3285,4966):
            with self.assertRaises(ValueError):
                case.at_frame(frame)

    def test_wrong_scene_with_right_inputs_is_rejected(self):
        player=struct.pack('<4s5H',b'MRC1',426,767,59,7,348).ljust(gears.MARCUS_BYTES,b'\0')
        room=struct.pack('<4s3IB',b'S01A',116,1986,100872,6).ljust(gears.ROOM_BYTES,b'\0')
        hall=struct.pack('<4s3IB',b'S01A',96,2088,461346,8).ljust(gears.ROOM_BYTES,b'\0')
        dom=struct.pack('<4s4H3h',b'DOM1',266,480,41,10,723,0,105).ljust(gears.DOM_BYTES,b'\0')
        with patch.object(case,'inputs',return_value=bytes(6720)):
            def verify(p=player,r=room,h=hall,d=dom):
                return steps_material.StepsMaterial(p,r,h,d,bytes(6720)).check()
            self.assertEqual(verify(),case.SCENE)
            for invalid in [dict(p=bytes(len(player))),dict(r=hall),dict(h=room),dict(d=dom[:-1])]:
                with self.assertRaises(ValueError):
                    verify(**invalid)

    def test_state_hash_and_route_checkpoints_are_required(self):
        lines=[f'ENG_PROBE tick={i} x={x} z={z} yaw={yaw} pitch={p} camera={camera} state={digest}'
               for i,(x,z,yaw,p,camera,digest) in case.CHECKS.items()]
        lines.append(f'ENG_PROBE end ticks=840 controls={case.TRACK} state={case.STATE} ok=1')
        log='\n'.join(lines)
        case.verify_probe(log)
        for bad in (log.replace('camera=17904','camera=14400'), log.replace('tick=721','tick=722'),
                    log.replace('ok=1','ok=0'), log+'\n'+lines[0], lines[-1]):
            with self.assertRaises(ValueError):
                case.verify_probe(bad)

    def test_publication_needs_a_rendered_scene_and_the_actual_build_profile(self):
        video=dict(codec_name='h264', avg_frame_rate='30/1', nb_read_frames='840',duration='28')
        for folder,emulator in check_steps_take.GROUPS.items():
            key=f'{folder}/20261216-181854Z-{folder}-steps-1234-123456789abc.mp4'
            log=f'ENG_BUILD {emulator} {review_profile.profile(emulator).label}\n'
            rendered=log+f'ENG_SCENE {case.SCENE} presented=840 dropped=0'
            with patch.object(case,'verify_probe'):
                info=check_steps_take.metadata(key,rendered,video)
                self.assertEqual((info['key'],info['emulator']),(key,emulator))
                for bad in (log, rendered.replace('100%','800%'),rendered.replace('dropped=0','dropped=2')):
                    with self.assertRaises(ValueError):
                        check_steps_take.metadata(key,bad,video)
                with self.assertRaises(ValueError):
                    check_steps_take.metadata(key,rendered,dict(video,nb_read_frames='839'))
                with self.assertRaises(ValueError):
                    check_steps_take.metadata(key.replace('-steps-', '-steps-raw-'),rendered,video)

    def test_reference_and_video_are_different_checks(self):
        log=Path(__file__).with_name('steps_duckstation.txt').read_text()
        self.assertIn('ENG_PATH selected=542 route=1',log)
        with self.assertRaisesRegex(ValueError,'ENG_ROOM'):
            case.verify_ps1(log.replace('patches=116','patches=1'),[])
        with self.assertRaisesRegex(ValueError,'controller stream'):
            with patch.object(case.obs, 'steps_track', return_value=(bytes(6720),[])):
                case.inputs()


if __name__=='__main__':
    unittest.main()
