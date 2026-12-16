"""Full campaign verdicts must reject partial, divergent and duplicated runs."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
import campaign_replay as replay


class CampaignReplayTests(unittest.TestCase):
    device = ('ENG_FLOW opening=1643 stage=3\n'
              'ENG_ACTIONS mask=31 hud=317213414\n'
              'ENG_PROBE end ticks=2064 controls=3346998816 state=4244293899 '
              'frames=2064 seen=31 tris=1619654 ok=1\n')
    ps1 = ('ENG_MENU loading difficulty=1 seq=44\n'
           'ENG_CAMPAIGN opening bytes=3362816 difficulty=1\n'
           'ENG_FLOW opening=1643 stage=3\n'
           'ENG_STEPS handoff tick=1643 available=1740800 dropped=0\n'
           'ENG_REPLAY ticks=2064 controls=3346998816 state=4244293899\n'
           'ENG_ACTIONS mask=31 hud=317213414\n'
           'ENG_OBS end hud=1 ticks=2064 hash=3346998816 dropped=0\n')

    def test_all_commands_and_all_sectors(self):
        replay.verify(self.device)
        for token in ('opening=1643','ticks=2064','controls=3346998816','state=4244293899',
                      'frames=2064','seen=31','tris=1619654','ok=1'):
            with self.subTest(token=token), self.assertRaises(ValueError):
                replay.verify(self.device.replace(token,token.split('=')[0]+'=0'))
        with self.assertRaises(ValueError):
            replay.verify(self.device*2)

    def test_ps1_uses_simulation_clock_and_checks_flow_order(self):
        replay.verify_ps1(self.ps1)
        lines = self.ps1.splitlines(keepends=True)
        for log in (self.ps1*2,self.ps1.replace('state=4244293899','state=1'),
                    self.ps1.replace('dropped=0','dropped=1'),self.ps1.replace('2064','840'),
                    ''.join([lines[1],lines[0],*lines[2:]])):
            with self.assertRaises(ValueError):
                replay.verify_ps1(log)

    def test_actions_must_match_once_on_each_backend(self):
        for log,check in ((self.ps1,replay.verify_ps1),(self.device,replay.verify)):
            for key in ('mask=31','hud=317213414','stage=3'):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    check(log.replace(key,key[:-1]+'0'))
            with self.assertRaises(ValueError):
                check(log+'ENG_ACTIONS mask=31 hud=317213414\n')

    def test_live_input_requires_menu_and_gameplay_in_order(self):
        log=('ENG_PAD phase=1 actions=0 tick=0\n'
             'ENG_PAD phase=2 actions=0 tick=0\n'
             'ENG_PAD phase=3 actions=0 tick=1643\n'
             'ENG_PAD phase=3 actions=3 tick=1643\n')
        replay.verify_pad(log)
        for bad in (log.replace('actions=3','actions=0'),log.replace('1643','1642'),
                    log.replace('phase=2','phase=1'),self.device):
            with self.assertRaises(ValueError):
                replay.verify_pad(bad)

    def test_live_and_replay_require_local_install_before_launch(self):
        with patch.object(replay.gears,'require_game',side_effect=SystemExit) as check, \
             patch.object(replay.subprocess,'run') as launch:
            for platform in ('dc','gc'):
                for mode in ({},{'play':True},{'pad':True}):
                    with self.assertRaises(SystemExit):
                        replay.run(platform,None,None,**mode)
            self.assertEqual(check.call_count,6)
            launch.assert_not_called()

    def test_slots_are_locked_and_disjoint(self):
        keys = (replay.SLOT,replay.STAGE,replay.MOTION)
        blank = b''.join(keys)
        self.assertEqual([blank.count(k) for k in keys],[1,1,1])
        self.assertNotIn(b'RPL3',blank)
        self.assertNotIn(b'GOW2',blank)


if __name__=='__main__':
    unittest.main()
