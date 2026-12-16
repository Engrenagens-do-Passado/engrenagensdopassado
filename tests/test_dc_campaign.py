"""Flycast session boundary and synchronized replay invariants, without a console."""
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import check_dc_campaign as review
import dc_campaign


def log():
    lines = ['ENG_LOCKED dc','ENG_BUILD flycast CPU 100% RAM 16 MiB VRAM 8 MiB AICA 2 MiB',
             'ENG_FLOW opening=1643 stage=3','ENG_ACTIONS mask=31 hud=317213414',
             'DC_RESULT ticks=2064 controls=3346998816 state=4244293899 seen=31 door=74 route=1 steps=103 difficulty=1 code=1']
    for p,count in enumerate((90,132,439,1643,2064),1):
        for t in (0,count-int(p in (3,4))):
            lost = 15 if p==5 and t else 0
            lines.append(f'DC_FRAME p={p} t={t} shown={count-lost if t else 1} lost={lost} ms=10000 '
                         'ram=14274560 vram=7307480 aica=816800 tris=123 captions=2047')
    for command in (601,1381,1781,2381,3582,4081):
        lines.append(f'DC_BUTTON command={command}')
    for t,sample in review.CAMERA.items():
        data = ' '.join(f'{key}={n}' for key,n in zip('keys state yaw sin cos lens mask look'.split(),sample))
        lines.append(f'DC_CAMERA tick={t} '+data)
    return '\n'.join(lines)


class DreamcastCampaign(unittest.TestCase):
    def test_session_always_requires_pc_game(self):
        with patch.object(dc_campaign.gears,'require_game',side_effect=SystemExit):
            for action in ('play','video','test'):
                self.assertRaises(SystemExit,dc_campaign.run,action,Path())

    def test_presentation_losses_do_not_change_commands(self):
        _,_,summary = review.verify(log())
        self.assertEqual((summary['gameplay']['presented'],summary['gameplay']['ticks']),(2049,2064))
        self.assertEqual(summary['memory']['peak'],14274560)

    def test_unpublishable_logs(self):
        for old,new in [('ENG_LOCKED','SKIP'),('route=1','route=2'),('door=74','door=73'),
                        ('tick=1096','tick=1097'),('mask=3 look=12','mask=0 look=12'),
                        ('look=0','look=9'),('captions=2047','captions=511'),('hud=317213414','hud=0'),
                        ('command=3582','command=3581'),('lost=15','lost=14'),('ticks=2064','ticks=2063'),
                        ('ram=14274560','ram=16777217'),('aica=816800','aica=2097153'),
                        ('vram=7307480','vram=8388609'),('CPU 100%','CPU 800%')]:
            with self.subTest(change=old):
                self.assertRaises(ValueError,review.verify,log().replace(old,new))

    def test_clock_tracks_both_studios_and_camera_samples(self):
        marks = {0:17,1:19,2:22,11:23.4,12:25.4,13:31,'microsoft':8,'opening':32,'gameplay':87}
        phases = [[dict(capture=s)] for s in (2,8,17,32)]
        phases.append([dict(t=t,capture=87+t/30) for t in (0,522,1096,1171,1208,1219,2064)])
        clock,presses = review.timeline(marks,phases,[dict(command=601,capture=19)],156)
        self.assertEqual([round(n*60) for n,t in clock],
                         [-737,-384,300,463,630,710,830,1567,4985,6029,7177,7327,7401,7423,9113])
        self.assertEqual(presses,[[19,'A']])

    def test_edit_clock_preserves_loading_and_blackout_without_stretching_the_scene(self):
        marks = {0:17,1:19,2:22,11:23.4,12:25.4,13:31,'microsoft':8,'opening':32,'gameplay':86.8}
        phases = [[dict(capture=s)] for s in (2,8,17)]
        phases.append([dict(t=t,capture=32+t/30) for t in (0,1642)])
        phases.append([dict(t=t,capture=86.8+t/30) for t in (0,1096,1171,1208,1219,2064)])
        buttons = [dict(command=601,capture=19)]
        clock,_ = review.timeline(marks,phases,buttons,156,edit=True)
        lookup = {round(60*x):y for x,y in clock}
        self.assertEqual([lookup[i] for i in (1158,1575)], [31,32])
        self.assertAlmostEqual(lookup[4859]-lookup[1575],1642/30,places=5)
        self.assertLess(lookup[4985]-lookup[4859],.1)
        self.assertAlmostEqual(lookup[7327],86.8+1171/30+1/60,places=5)
        phases[3][-1]['t']=1600
        with self.assertRaisesRegex(ValueError,'cutscene endpoints'):
            review.timeline(marks,phases,buttons,156,edit=True)

    def test_all_recorder_samples_belong_to_the_same_log(self):
        phases=[[dict(p=5,t=t,capture=t/30) for t in (0,1,120,1096,2064)]]
        report=dict(port='dc',clock=[[5,t,t/30] for t in (0,120,1096,2064)])
        self.assertEqual(review.recording('ENG_MOVIE '+json.dumps(report),phases),report)
        report['clock'][1][2]+=1
        with self.assertRaisesRegex(ValueError,'Recording and replay'):
            review.recording('ENG_MOVIE '+json.dumps(report),phases)

    def test_discontinuous_phase_or_duplicate_frame_cannot_publish(self):
        first = next(line for line in log().splitlines() if line.startswith('DC_FRAME '))
        for bad in (log()+'\n'+first,log().replace(first,first+'\n'+first)):
            with self.assertRaisesRegex(ValueError,'continuous run'):
                review.verify(bad)


if __name__=='__main__':
    unittest.main()
