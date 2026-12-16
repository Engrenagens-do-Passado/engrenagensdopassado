"""The GC launcher accepts only empty templates and freshly validated local data."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'native'))
import gamecube


class GameCubeTests(unittest.TestCase):
    def setUp(self):
        self.disc = bytes(28) + bytes.fromhex('c2339f3d') + gamecube.BLANK + b'next asset'
        self.tile = struct.pack('<1024H', *(1057 * (i % 32) for i in range(1024)))

    def test_session_keeps_offsets_and_cannot_be_reused(self):
        data = gamecube.session_image(self.disc, self.tile)
        self.assertEqual(len(self.disc), len(data))
        self.assertEqual(data[:32], self.disc[:32])
        self.assertEqual(data[-10:], b'next asset')
        self.assertEqual(data[32:37], b'GCS1:')
        self.assertEqual(data[46:46 + 1024], bytes(range(65, 97)) * 32)
        self.assertEqual(int(data[37:46]), sum(i * value for i, value in enumerate(data[46:1070], 1)))
        with self.assertRaises(ValueError):
            gamecube.session_image(data, self.tile)

    def test_rejects_invalid_disc_and_tile(self):
        for image in (b'', gamecube.BLANK, self.disc + gamecube.BLANK, self.disc[:400],
                      self.disc.replace(b'...', b'x..', 1)):
            with self.assertRaises(ValueError):
                gamecube.check_disc(image)
        for tile in (bytes(2048), self.tile[2:], b'\xff\xff' + self.tile[2:]):
            with self.assertRaises(ValueError):
                gamecube.session_image(self.disc, tile)

    def test_no_ssh_without_local_installation(self):
        with patch.object(gamecube.gears, 'require_game', side_effect=SystemExit) as check, \
                patch.object(gamecube.subprocess, 'run') as ssh:
            for smoke, video in ((False, False), (True, False), (False, True)):
                with self.assertRaises(SystemExit):
                    gamecube.launch(None, 'unused', smoke, video)
            self.assertEqual(check.call_count, 3)
            ssh.assert_not_called()


if __name__ == '__main__':
    unittest.main()
