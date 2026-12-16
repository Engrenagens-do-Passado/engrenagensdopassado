"""No emulator, user settings or network connection required."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'native'))
import review_host


@patch.dict(os.environ, {}, clear=True)
@patch.object(review_host, 'CONFIG')
class ReviewHost(unittest.TestCase):
    def test_no_network_default(self, config):
        config.is_file.return_value = False
        with self.assertRaisesRegex(SystemExit, 'ENGRENAGENS_SSH'):
            review_host.ssh_host()

    def test_precedence(self, config):
        config.read_text.return_value = '{"ssh":"tester@review.example"}'
        self.assertEqual(review_host.ssh_host(), 'tester@review.example')
        os.environ['ENGRENAGENS_SSH'] = 'linux-lab'
        self.assertEqual(review_host.ssh_host(), 'linux-lab')
        self.assertEqual(review_host.ssh_host('other'), 'other')

    def test_rejects_ssh_options_and_paths(self, config):
        for value in ('-v', 'name@-v', 'ssh host', 'host/path', 'user@host:folder'):
            with self.subTest(value=value), self.assertRaises(SystemExit):
                review_host.ssh_host(value)


if __name__ == '__main__':
    unittest.main()
