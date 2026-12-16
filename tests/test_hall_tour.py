"""The small tour slot must never accept a campaign, or vice versa."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'native'))
import gears
import launch
import hall_stream
import stream_pages


def expand(data, width, limit=128):
    out = bytearray()
    cursor = 0
    while cursor < len(data):
        token = data[cursor]
        cursor += 1
        count = (token & 127)+1
        length = width if token & 128 else count*width
        if count > limit or cursor+length > len(data):
            raise ValueError('Bad token')
        out.extend(data[cursor:cursor+length]*(count if token & 128 else 1))
        cursor += length
    return bytes(out)


class HallTourTest(unittest.TestCase):
    flags = dict(menu=False, marcus=True, obs=True, steps=True, hall=True)

    def setUp(self):
        self.blank = gears.blank_slot(**self.flags)
        self.layers = bytearray(gears.payload_size(**self.flags))
        self.layers[:2] = b'\x01\x00'
        struct.pack_into('<4sII', self.layers, gears.TILE_BYTES, b'S01A', 1, 8)
        patch_at = gears.TILE_BYTES+gears.HALL_ROOM_BYTES-128*28
        struct.pack_into('<4B', self.layers, patch_at+22, 2, 2, 0, 0)
        self.layers[gears.TILE_BYTES + 16] = 7
        self.layers[-gears.HALL_LOOP_BYTES + 1] = 4
        self.layers[-15] = 3

    def test_bounded_template_and_one_shot_session(self):
        self.assertLess(len(self.blank), 200*1024)
        self.assertNotIn(b'GOW2', self.blank)
        session = gears.session_image(self.blank, self.layers, **self.flags)
        self.assertEqual(session[:4], b'GOW2')
        self.assertEqual(session[16:], self.layers)
        self.assertEqual(len(session), len(self.blank))
        full = dict(self.flags, hall=False)
        for candidate in (session, self.blank*2, gears.blank_slot(**full)):
            with self.assertRaises(ValueError):
                gears.check_template(candidate, **self.flags)
        with self.assertRaises(ValueError):
            gears.check_template(self.blank, **full)
        for change in (dict(steps=False), dict(marcus=False), dict(obs=False), dict(menu=True), dict(intro=True)):
            with self.assertRaises(ValueError):
                gears.payload_size(**dict(self.flags, **change))

    def test_invalid_geometry_length_and_loop_flags_are_rejected_before_boot(self):
        tile = gears.TILE_BYTES
        begin = -gears.HALL_LOOP_BYTES
        for index, value in ((0, 0), (tile, 0), (tile+4, 0), (tile+4, 129),
                             (tile+16, 8), (tile+17, 1), (tile+18, 1), (tile+19, 1),
                             (begin+1, 0), (begin+17, 1), (-15, 0), (-15, 7)):
            data = self.layers.copy()
            data[index] = value
            with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                gears.session_image(self.blank, data, **self.flags)
        for data in (self.layers[:-1], self.layers+b'\0'):
            with self.assertRaises(ValueError):
                gears.session_image(self.blank, data, **self.flags)

    def test_bad_patch_and_spill_are_rejected(self):
        tile = gears.TILE_BYTES
        size = gears.HALL_ROOM_BYTES
        room = self.layers[tile:tile+size]
        sound = self.layers[-gears.HALL_LOOP_BYTES:]
        for part in (room[:-1], room+b'\x01'):
            with self.assertRaises(ValueError):
                launch.hall_layers(self.layers[:tile], part, sound)
        self.assertEqual(launch.hall_layers(self.layers[:tile], room+bytes(32), sound), self.layers)
        bad = self.layers.copy()
        bad[tile+8] = 42
        with self.assertRaisesRegex(ValueError, 'triangle'):
            gears.validate_hall(bad)
        for field, invalid in ((0, 0), (0, 13), (1, 9), (2, 6), (3, 32)):
            bad = self.layers.copy()
            bad[tile+size-128*28+22+field] = invalid
            with self.assertRaisesRegex(ValueError, 'patch'):
                gears.validate_hall(bad)

    def test_cd_template_only_contains_a_descriptor_and_tile(self):
        slot = gears.blank_slot(**hall_stream.FLAGS)
        self.assertEqual(len(slot), 16+gears.TILE_BYTES+16)
        for flags in (self.flags, dict(self.flags, hall=False)):
            with self.assertRaisesRegex(ValueError, 'empty'):
                gears.check_template(slot, **flags)
        with self.assertRaises(ValueError):
            gears.payload_size(False, stream=True)
        for signature, size, raw in ((b'BAD!', 1000, 198992), (b'HCD1', 0, 198992),
                                     (b'HCD1', 199241, 198992), (b'HCD1', 1000, 42)):
            descriptor = struct.pack('<4sIII', signature, size, raw, 9)
            with self.assertRaises(ValueError):
                gears.session_image(slot, self.layers[:gears.TILE_BYTES]+descriptor, **hall_stream.FLAGS)

    def test_cd_stripes_reconstruct_original_room_and_sound(self):
        slot = gears.blank_slot(**hall_stream.FLAGS)
        # Include nonuniform bytes across stripe and sector boundaries.
        start = gears.TILE_BYTES+hall_stream.PREFIX
        self.layers[start:start+19776] = bytes(range(103))*192
        self.layers[-2048:-1024:16] = bytes(range(64))
        for compressed in (False, True):
            image, disc = hall_stream.build(slot, self.layers, compressed)
            self.assertEqual(len(image), len(slot))
            self.assertEqual(len(disc)%2352, 0)
            self.assertTrue(image.startswith(b'GOW2'))
            magic, size, raw, expected = struct.unpack_from('<4sIII', image, 16+gears.TILE_BYTES)
            self.assertEqual(magic, b'HCD1')
            self.assertEqual(raw, gears.HALL_ROOM_BYTES+gears.HALL_LOOP_BYTES)
            data = b''.join(disc[off+24:off+2072] for off in range(hall_stream.LBA*2352, len(disc), 2352))
            pos = checksum = 0
            chunks = []
            while pos < size:
                packed, length, digest = struct.unpack_from('<HHI', data, pos)
                self.assertTrue(0 < packed <= length <= stream_pages.PAGE)
                pos += 8
                buf = data[pos:pos+packed]
                pos += packed
                out = expand(buf, 1) if packed < length else buf
                self.assertEqual(len(out), length)
                self.assertEqual(stream_pages.checksum(out, len(chunks)+1), digest)
                checksum = (checksum*33+digest) & 0xffffffff
                chunks.append(out)
            self.assertEqual(pos, size)
            self.assertEqual(len(chunks), 31)
            self.assertEqual(expected, checksum)
            self.assertEqual([len(b) for b in chunks[1:25]], [192*16*2]*24)
            self.assertTrue(all(len(b)%16 == 0 for b in chunks[25:]))
            split = hall_stream.PREFIX
            room = chunks[0][:split]+b''.join(chunks[1:25])+chunks[0][split:]
            self.assertEqual(room+b''.join(chunks[25:]), self.layers[gears.TILE_BYTES:])
            self.assertEqual(size < raw, compressed)

    def test_rle_limits_and_raw_fallback(self):
        for width in (1, 2):
            for limit in (32, 128):
                for n in (1, 2, 3, 31, 32, 33, 127, 128, 129, 600):
                    page = bytes(range(64))+b'\xab\xcd'[:width]*n+bytes(48)
                    encoded = stream_pages.encode(page, width, limit)
                    self.assertLess(len(encoded), len(page))
                    self.assertEqual(expand(encoded, width, limit), page)
                raw = bytes(range(252))
                self.assertEqual(stream_pages.encode(raw, width, limit), raw)
        for data, width, limit in ((b'1', 2, 32), (b'', 1, 32), (b'abcd', 4, 32),
                                    (b'a', 1, 256), (bytes(8193), 1, 32)):
            with self.assertRaises(ValueError):
                stream_pages.encode(data, width, limit)

    def test_launcher_checks_install_before_assembling_or_sending(self):
        with patch.object(sys, 'argv', ['launch.py', 'unused', 'unused', '--hall']), \
             patch.object(launch, 'require_game', side_effect=SystemExit('PC required')), \
             patch.object(launch.subprocess, 'run') as ssh:
            with self.assertRaisesRegex(SystemExit, 'PC required'):
                launch.main()
            ssh.assert_not_called()


if __name__ == '__main__':
    unittest.main()
