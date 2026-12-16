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

    def test_blank_template_and_single_session(self):
        for menu in (False, True):
            with self.subTest(menu=menu):
                size = gears.payload_size(menu)
                template = b'PS-X EXE' + gears.blank_slot(menu) + b'end'
                self.assertEqual(template[24:-3], bytes(size))
                payload = b'X'*size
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


if __name__ == '__main__':
    unittest.main()
