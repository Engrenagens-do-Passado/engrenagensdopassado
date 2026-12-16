"""Check the Steps cartridge boundary without running Gopher64 or requiring assets."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'native'))
import gears
import n64


class Cartridge(unittest.TestCase):
    def test_panel_labels_and_numeric_atlas_fit_existing_ui_storage(self):
        names, cells = n64.stats_atlas()
        self.assertEqual((len(names), len(cells)), (5120, 5120))
        for i in range(5):
            self.assertTrue(any(names[320*i:320*i+7*32]))
        for char in '0123456789.-KIBMS':
            pos = (ord(char)-32)*64
            self.assertTrue(any(cells[pos:pos+64]))
        self.assertFalse(any(cells[:64]))

    def setUp(self):
        self.blank = n64.ROM_MAGIC + bytes(28) + b'Engrenagens Steps' + bytes(15) + gears.blank_slot(False) + n64.TRACK_SLOT

    def test_only_one_empty_steps_cartridge_is_valid(self):
        with patch.object(Path,'read_bytes',return_value=self.blank):
            self.assertEqual(n64.template(Path('cart.z64')), self.blank)
        for data in (b'\0'+self.blank[1:], self.blank.replace(b'Steps',b'Other'),
                     self.blank[:-1], self.blank*2, gears.session_image(self.blank, b'X'*2048, False)):
            with patch.object(Path, 'read_bytes', return_value=data):
                with self.assertRaises(ValueError):
                    n64.template(Path('cart.z64'))

    def test_missing_game_stops_all_entry_points(self):
        for action in ('pack', 'check', 'test'):
            with self.subTest(action=action), patch.object(sys, 'argv', ['n64', action, 'not-used']), \
                 patch.object(gears, 'require_game', side_effect=SystemExit('PC required')), \
                 patch.object(n64, 'prepare') as prepare, patch.object(n64.subprocess, 'run') as ssh:
                with self.assertRaisesRegex(SystemExit, 'PC required'):
                    n64.main()
                ssh.assert_not_called()
                prepare.assert_not_called()

    def test_steps_requires_one_empty_track_and_840_inputs(self):
        track = bytes(range(8))*840
        with patch('steps_harness.inputs', return_value=track):
            self.assertEqual(n64.steps_image(self.blank),self.blank[:-len(n64.TRACK_SLOT)]+b'STP2'+track)
            for invalid in (self.blank[:-1], self.blank*2, n64.steps_image(self.blank)):
                with self.assertRaises(ValueError):
                    n64.steps_image(invalid)
        with patch('steps_harness.inputs', return_value=track[:-8]):
            with self.assertRaises(ValueError):
                n64.steps_image(self.blank)

    def test_launcher_does_not_persist_the_patched_rom(self):
        with patch('builtins.print'), patch.object(Path, 'write_bytes') as write, \
             patch('steps_harness.inputs',return_value=bytes(6720)), \
             patch('menu_assets.cover_tile', return_value=b'X'*2048), \
             patch.object(n64, 'run_remote', side_effect=['ENG_N64 blocked','wrong scene']) as remote:
            with self.assertRaisesRegex(ValueError,'evidence'):
                n64.launch(self.blank,'linux')
            self.assertEqual(remote.call_args_list[0].args, ('linux', self.blank, 'locked'))
            session=remote.call_args_list[1].args[1]
            self.assertEqual(session[64:68],b'GOW2')
            self.assertEqual(session[-6724:-6720],b'STP2')
            self.assertEqual(len(self.blank),len(session))
            write.assert_not_called()


if __name__ == '__main__':
    unittest.main()
