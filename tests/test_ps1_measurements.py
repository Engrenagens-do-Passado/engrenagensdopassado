"""Regression checks for the measurement evidence, without a disc or emulator."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests/ps1_memory'))
from compare import compare, read_log
import report
from tools import footage


def sample():
    rows = [f'ENG_CHECK tick={i} fnv={i:08x}' for i in range(1, 601)]
    rows.append('ENG_TOUR end hud=1 peak=1450 dropped=0')
    rows.append('HALL_DONE frames=1300 first_cycle=100 cycles=10 pcm_fnv=15138afe samples=450560 dropped=0')
    return ('\n'.join(rows)+'\n').encode()


class MeasurementTests(unittest.TestCase):
    def test_no_missing_or_duplicate_camera_steps(self):
        for damaged in (sample().replace(b'tick=2 ', b'tick=1 '),
                        sample().replace(b'tick=60 ', b'missing=60 '),
                        sample().replace(b'dropped=0', b'dropped=1'),
                        sample().replace(b'samples=450560', b'samples=450559')):
            with patch.object(Path, 'read_bytes', return_value=damaged), self.assertRaises(ValueError):
                read_log('broken')

    def test_camera_and_stereo_are_compared_independently(self):
        for before, after, expected in ((b'fnv=000000ff', b'fnv=12345678', 'position 255'),
                                        (b'pcm_fnv=15138afe', b'pcm_fnv=12345678', 'PCM mismatch')):
            with patch.object(Path, 'read_bytes', side_effect=[sample(), sample().replace(before, after)]), \
                    self.assertRaisesRegex(ValueError, expected):
                compare('a', 'b')

    def test_probe_fails_on_wrong_content_even_when_size_matches(self):
        results = ('MEM_STREAM id=0 bytes=124 output=256 ring=16384 sum=312 total=700 worst=1\n'
                   'MEM_END cases=1\nBENCH_DONE cycles=3000 dropped=0\n')
        manifest = '[{"size":124,"output":256,"ring":16384,"sum":313}]'
        with patch.object(Path, 'glob', return_value=[Path('probe.json')]), \
                patch.object(report, 'read', side_effect=[results, manifest]), \
                self.assertRaisesRegex(ValueError, 'Failed probe verification'):
            report.probe(Path('probe'))

    def test_footage_inventory_checks_the_stream_profile(self):
        # No real recording, filesystem access or sync.
        with patch.object(Path, 'home', return_value=ROOT), \
                patch.object(Path, 'glob', return_value=[]), \
                patch.object(Path, 'is_dir', autospec=True, return_value=False) as seen, \
                patch.object(Path, 'mkdir'), patch('builtins.print'):
            footage.inventory()
            seen.assert_any_call(ROOT/footage.BUILD/'oxide32-stream')


if __name__ == '__main__':
    unittest.main()
