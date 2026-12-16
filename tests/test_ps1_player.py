"""No installation assets or emulator are needed to exercise the replay format."""
from binascii import crc32
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'native'), str(ROOT/'tests/ps1_memory')]
import campaign_report
import gears
import intro_compact


def synthetic_player():
    data = bytearray(gears.MARCUS_BYTES)
    struct.pack_into('<4s5H7HHBB', data, 0, b'MRC1', 1, 1, 2, 7, 348,
                     50, 40, 40, 40, 40, 16, 122, 1, 0, 2)
    # A constant strip, an indexed strip with STP and a raw strip.
    data[32+4096:32+8192] = b'\xff\xff\0\x00'*1024
    struct.pack_into('<2048H', data, 32+8192, *range(2048))
    offset = 32+4*256*256*2+20+14
    for frame in range(348):
        struct.pack_into('<24h', data, offset+frame*48, *([frame-174]*24))
    hud = (offset+348*48+3) & ~3
    data[hud:hud+4] = b'HUD1'
    return bytes(data)


def synthetic_rooms():
    data = bytearray(gears.ROOM_PAGES*gears.ROOM_PAGE_BYTES)
    data[:4] = b'S01A'
    data[16] = 6
    data[gears.ROOM_BYTES:gears.ROOM_BYTES+4] = b'S01A'
    data[2*gears.ROOM_BYTES:2*gears.ROOM_BYTES+4] = b'DOM1'
    data[8192:16384] = bytes(range(256))*32
    return bytes(data)


class PlayerPackingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packed = intro_compact.compact_player(synthetic_player())
        cls.rooms = intro_compact.compact_rooms(synthetic_rooms())

    def test_walk_and_jog_are_kept_in_phase(self):
        data = struct.pack('<348H', *range(348))
        resident, turns = intro_compact.player_tracks(data, 2)
        self.assertEqual(struct.unpack('<128H', resident),
                         (*range(50), *range(210, 246), *range(306, 348)))
        self.assertEqual(struct.unpack('<220H', turns), (*range(50, 210), *range(246, 306)))

    def test_packed_slots_are_disjoint_from_the_cd_campaign_and_reference(self):
        flags = dict(menu=False, marcus=True, steps=True, obs=True)
        cinema = gears.blank_slot(**flags, compact=True)
        raw = gears.blank_slot(**flags)
        direct = gears.blank_slot(**flags, compact=True, packed=True)
        self.assertEqual(len(raw)-len(direct),
                         gears.INTRO_BYTES-gears.PACKED_INTRO_BYTES+
                         gears.MARCUS_BYTES-gears.COMPACT_MARCUS_BYTES+
                         2*gears.ROOM_BYTES+gears.DOM_BYTES-gears.COMPACT_ROOMS_BYTES)
        for other in (cinema, raw, direct+direct):
            with self.assertRaises(ValueError):
                gears.check_template(other, **flags, compact=True, packed=True)
        with self.assertRaises(ValueError):
            gears.blank_slot(**flags, packed=True)
        font = bytes(gears.COMPACT_FONT_BYTES)
        raw_intro = struct.pack('<4sIHH', b'CIN3', 65536, 1724, 11)+bytes(65536-12)
        intro = gears.seal_opening(raw_intro, font, packed=True)
        with self.assertRaises(ValueError):
            gears.validate_opening(intro)
        tile = b'\x01\x80'*(gears.TILE_BYTES//2)
        audio = b'SPU3'+bytes(gears.STEPS_AUDIO_BYTES-4)
        assets = tile+self.packed+self.rooms+bytes(gears.OBS_BYTES)+audio+intro
        image = gears.session_image(direct, assets, **flags, compact=True, packed=True)
        self.assertEqual(image[:4], b'GOW2')
        self.assertEqual(image[16:], assets)
        self.assertEqual(direct[:12], gears.SLOT)
        # An older compact intro paired with the uncompressed actor is still
        # the transport expected by the separate CD campaign.
        cd = tile+synthetic_player()+synthetic_rooms()+bytes(gears.OBS_BYTES)+audio
        cd += gears.seal_opening(raw_intro, font)
        self.assertEqual(gears.session_image(cinema, cd, **flags, compact=True)[16:], cd)

    def test_actor_bounds_checksum_palette_offsets_and_padding(self):
        info = 32+36
        pages, packed, turns = struct.unpack_from('<III', self.packed, info)
        start = info+12+turns
        last_offset = info+12+4*(gears.TURN_POSES//gears.TURN_GROUP)
        self.assertEqual(struct.unpack_from('<H', self.packed, start)[0], 1)
        self.assertEqual(struct.unpack_from('<H', self.packed, start+2052)[0], 2)
        self.assertEqual(struct.unpack_from('<H', self.packed, start+2052+2054)[0], 0)
        for index in (0, 29, 64, start-4, start, -4-gears.PLAYER_UI_BYTES, -55, -1):
            broken = bytearray(self.packed)
            broken[index] ^= 1
            with self.subTest(index=index), self.assertRaises(ValueError):
                gears.validate_player(memoryview(broken))
        # A valid outer CRC cannot excuse corrupt dimensions or descriptors.
        for offset, data in ((info+4, packed-1), (info, pages-2), (info+8, turns+4),
                             (info+12, 0), (info+16, 4), (start, 257), (start+4, 1),
                             (start+pages, 7), (last_offset, turns-4)):
            broken = bytearray(self.packed)
            struct.pack_into('<I', broken, offset, data)
            struct.pack_into('<I', broken, len(broken)-4, crc32(broken[:-4]))
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                gears.validate_player(memoryview(broken))
        with self.assertRaises(ValueError):
            intro_compact.compact_player(synthetic_player()[:-1])
        with self.assertRaises(ValueError):
            intro_compact.compact_player(synthetic_player()[:-1]+b'x')

    def test_rooms_fail_closed_on_bad_lengths_runs_or_mode(self):
        sizes = struct.unpack_from(f'<{gears.ROOM_PAGES}H', self.rooms, 8)
        start = len(self.rooms)-sum(sizes)
        self.assertEqual(sizes[1], 8192)
        for offset, value in ((8, 0), (10, 8193), (start+1, 0), (start-2, 1), (start, 0xff)):
            broken = bytearray(self.rooms)
            struct.pack_into('<H', broken, offset, value)
            struct.pack_into('<I', broken, 4, crc32(broken[8:]))
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                gears.validate_rooms(memoryview(broken))
        with self.assertRaises(ValueError):
            gears.validate_rooms(self.rooms[:-1])
        with self.assertRaises(ValueError):
            gears.validate_rooms(self.rooms[:-1]+b'\x93')
        for offset in (0, 16, gears.ROOM_BYTES, gears.ROOM_BYTES*2):
            broken = bytearray(synthetic_rooms())
            broken[offset] ^= 3
            with self.assertRaises(ValueError):
                intro_compact.compact_rooms(bytes(broken))

    def test_preload_accounting_rejects_early_overwrites_and_missing_pages(self):
        preload = dict(tick=1562, pages=128, poses=128, packed=71512, bytes=181248,
                       queued=695808, turns=174516, cache=19824)
        rooms = dict(tick=1610, pages=48, slot=319488, raw=393216, scratch=15204)
        player = dict(player_slot=573440, player_tail=98004, projected=6816, room_offset=499712)
        handoff = dict(queued=729856)
        records = (player, preload, rooms, handoff)
        campaign_report.check_preload(*records)
        for target, field, value in ((1, 'queued', 524288), (1, 'cache', 0), (1, 'tick', 1600),
                                     (2, 'tick', 1643), (2, 'pages', 47), (2, 'slot', 393216),
                                     (0, 'room_offset', 0), (0, 'player_tail', 98005),
                                     (3, 'queued', 600000)):
            bad = [dict(x) for x in records]
            bad[target][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                campaign_report.check_preload(*bad)

    def test_benchmark_requires_all_pairs_and_the_same_decoded_data(self):
        text = '\n'.join(
            f'ENG_CYCLE_BENCH mode={mode} group=5 count=220 total_us=220000 max_us=2000 hash={digest}'
            for mode, digest in enumerate([823, 335, 823]))
        self.assertEqual(campaign_report.sample_costs(text)['cold']['mean_us'], 1000)
        for old, new in (('count=220', 'count=219'), ('mode=1', 'mode=0'), ('max_us=2000', 'max_us=0'),
                         ('hash=335', 'hash=823'), ('hash=823', 'hash=822')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                campaign_report.sample_costs(text.replace(old, new, 1))


if __name__ == '__main__':
    unittest.main()
