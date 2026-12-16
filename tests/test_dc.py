"""Dreamcast launch boundary without console access or PC game files."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'native'))
import dc
import dc_linux
import gears


def empty_elf():
    header = bytearray(84)
    header[:7] = dc.ELF_IDENT
    struct.pack_into('<HH', header, 16, 2, 42)
    struct.pack_into('<I', header, 28, 52)
    struct.pack_into('<HH', header, 42, 32, 1)
    bundle = (bytes(76*16) + gears.blank_slot(False) + dc.ATLAS_HEADER +
              bytes(128*128*2 + 10*7168*2))
    struct.pack_into('<5I', header, 52, 1, len(header), 0, 0, len(bundle))
    return bytes(header) + bundle


class DreamcastLaunch(unittest.TestCase):
    def test_flycast_frames_keep_order_and_separate_the_log(self):
        first = bytes(range(256)) * 2400
        last = first[::-1]
        def packet(pixels):
            return b'DC_RGB565_BEGIN' + pixels + b'DC_RGB565_END'
        log = b'boot' + packet(first) + b'wait' + packet(last) + b'pass'
        frames, messages = dc_linux.split_frames(log, 2)
        self.assertEqual(frames, [first, last])
        self.assertEqual(messages, b'bootwaitpass')
        self.assertEqual(dc_linux.split_frames(packet(first), 1), ([first], b''))
        for invalid in (log, packet(first[:-1]), packet(bytes(len(first))), b''):
            with self.assertRaises(RuntimeError):
                dc_linux.split_frames(invalid, 1)

    def test_game_required_before_any_action(self):
        for action in ('pack', 'check', 'play', 'test', 'still', 'video', 'locked'):
            with self.subTest(action=action), patch.object(sys, 'argv', ['dc', action, 'unused']), \
                    patch.object(gears, 'require_game', side_effect=SystemExit('PC required')), \
                    patch.object(dc, 'prepare') as pack, patch.object(dc.subprocess, 'run') as ssh:
                with self.assertRaisesRegex(SystemExit, 'PC required'):
                    dc.main()
                pack.assert_not_called()
                ssh.assert_not_called()

    def test_only_an_empty_loadable_superh_bundle_is_accepted(self):
        elf = empty_elf()
        self.assertEqual(dc.template(Mock(read_bytes=lambda: elf)), elf)
        for invalid in (elf[:18]+b'\x08'+elf[19:], elf[:-1], elf+elf,
                        elf[:52]+bytes(4)+elf[56:], elf.replace(b'DCTX', b'XXXX'),
                        gears.session_image(elf, bytes([1])*2048, False)):
            with self.assertRaises(ValueError):
                dc.template(Mock(read_bytes=lambda: invalid))
        with self.assertRaisesRegex(ValueError, 'test counters'):
            dc.probe_address(elf)

    def test_launcher_keeps_the_original_elf_and_revalidates_each_session(self):
        elf = empty_elf()
        path = Mock(read_bytes=lambda: elf)
        tile = struct.pack('<1024H', *([1057]*1024))
        with patch.object(gears, 'require_game') as check, \
                patch('menu_assets.cover_tile', return_value=tile), \
                patch.object(dc.subprocess, 'run', return_value=Mock(returncode=0)) as ssh:
            for _ in range(2):
                dc.launch(path, 'linux', 'play')
                self.assertEqual(ssh.call_args.kwargs['input'], gears.session_image(elf, tile, False))
            self.assertEqual(check.call_count, 2)
            path.write_bytes.assert_not_called()
            self.assertNotIn(tile.hex(), ssh.call_args.args[0][-1])


if __name__ == '__main__':
    unittest.main()
