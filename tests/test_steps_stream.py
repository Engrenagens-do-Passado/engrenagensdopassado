"""Exercise the private Steps CD with synthetic data and no installation."""
from binascii import crc32
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'native'), str(ROOT/'tests'), str(ROOT/'tests/ps1_memory')]
import gears
import campaign_report
import intro_compact
import steps_stream as scene
from stream_pages import checksum
from test_ps1_player import synthetic_player, synthetic_rooms


def opening(start=0, damage=None):
    body = bytearray(12+1724*24+11*260)
    for i in range(11):
        # One animated root keeps every interval nonempty. A second starting
        # on an odd tick needs its right sample on the interval boundary.
        step = 2 if i < 2 else 0
        first = (start if i == 0 else 79) if step else 0
        frames = (gears.HANDOFF_TICK-first)//2+1 if step else 1
        data = bytes([i+1])*24+bytes(2*(frames-1))
        data += bytes(-len(data) % 4)
        body.extend(struct.pack('<I6H4B', len(data)+20, first, 1724, 0, 0, 1, frames,
                                0, 0, 0, step)+data)
    struct.pack_into('<4sIHH', body, 0, b'CIN3', len(body), 1724, 11)
    if damage:
        damage(body, 12+1724*24+11*260)
    return gears.seal_opening(bytes(body), bytes([75])*gears.COMPACT_FONT_BYTES, packed=True)


class StepsDiscTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rooms = bytearray(synthetic_rooms())
        rooms[gears.ROOM_BYTES+16] = 8
        cls.audio = b'SPU3'+(b'music-in-ram-only'+bytes(33)).ljust(gears.STEPS_AUDIO_BYTES-4, b'\0')
        cls.tile = b'\x01\x80'*(gears.TILE_BYTES//2)
        cls.player = intro_compact.compact_player(synthetic_player())
        cls.scenes = intro_compact.compact_rooms(bytes(rooms))
        cls.packet = opening()
        cls.payload = cls.tile+cls.player+cls.scenes+bytes(gears.OBS_BYTES)+cls.audio+cls.packet
        cls.template = gears.blank_slot(**scene.FLAGS, stream=True)
        cls.image, cls.disc = scene.build(cls.template, cls.payload)
        start = 16+gears.TILE_BYTES
        cls.directory = cls.image[start:start+gears.STEPS_CD_BYTES]

    def test_score_stays_in_ram_and_the_unpatched_executable_is_locked(self):
        self.assertEqual(self.template[:12], gears.SLOT)
        self.assertNotIn(b'music-in-ram-only', self.disc)
        self.assertNotIn(b'music-in-ram-only', self.template)
        self.assertEqual(self.image[:4], b'GOW2')
        self.assertEqual(self.image[16+len(self.tile)+len(self.directory):-gears.STREAM_INTRO_BYTES], self.audio)
        with self.assertRaises(ValueError):
            gears.check_template(self.image, **scene.FLAGS, stream=True)
        with self.assertRaises(ValueError):
            scene.build(gears.blank_slot(**scene.FLAGS), self.payload)
        for pos in (len(self.tile)+40, len(self.tile)+len(self.player)+40,
                    -gears.PACKED_INTRO_BYTES-len(self.audio), -1):
            broken = bytearray(self.payload)
            broken[pos] ^= 8
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                scene.build(self.template, broken)

    def test_physical_order_sector_alignment_and_exact_direct_dma(self):
        gears.validate_steps_cd(self.directory)
        self.assertEqual(sorted(gears.STEPS_CD_ORDER), list(range(25)))
        self.assertEqual([p for p in gears.STEPS_CD_ORDER if p < 4], [0, 1, 2, 3])
        sectors = b''.join(self.disc[p+24:p+2072] for p in range(0, len(self.disc), 2352))
        at = 32*2048
        unused, blocks = scene.split_motion(self.packet)
        for index, part in enumerate(gears.STEPS_CD_ORDER):
            size, raw, expected = struct.unpack_from('<III', self.directory, 8+index*12)
            data = sectors[at:at+size]
            pad = -size % 2048
            self.assertEqual(sectors[at+size:at+size+pad], bytes(pad))
            if part >= 4:
                self.assertEqual(size, raw)
                self.assertEqual(data, blocks[part-4])
                self.assertEqual(checksum(data, 1), expected)
            else:
                self.assertLess(size, raw)
            at += size+pad
        self.assertEqual(at+8*2048, len(sectors))
        image, raw = scene.build(self.template, self.payload, compress=False)
        image32, short_runs = scene.build(self.template, self.payload, limit=32)
        self.assertLessEqual(len(self.disc), len(short_runs))
        self.assertLess(len(short_runs), len(raw))
        self.assertEqual(image[-gears.STREAM_INTRO_BYTES:], image32[-gears.STREAM_INTRO_BYTES:])
        with self.assertRaises(ValueError):
            scene.extent(bytes(8192), limit=16)
        self.assertGreater(len(raw), len(self.disc))
        self.assertEqual(self.image[-gears.STREAM_INTRO_BYTES:], image[-gears.STREAM_INTRO_BYTES:])

    def test_motion_interpolation_and_odd_start_cross_block_boundary(self):
        reduced, windows = scene.split_motion(self.packet)
        self.assertEqual(len(windows), 21)
        self.assertEqual(len(reduced), gears.STREAM_INTRO_BYTES)
        gears.validate_opening(reduced, stream=True, packed=True)
        self.assertEqual(reduced[-32768:], self.packet[-32768:])
        self.assertEqual(struct.unpack_from('<2I', windows[0]), (24+40*2, 24))
        self.assertEqual(struct.unpack_from('<2I', windows[1]), (80, 80))
        self.assertEqual(windows[0][44:68], bytes([1])*24)
        self.assertEqual(windows[0][-24:], bytes([2])*24)
        for block in windows:
            self.assertEqual(len(block), 44+sum(struct.unpack_from('<11I', block)))
            self.assertLessEqual(len(block), gears.MOTION_BYTES)
        with self.assertRaises(ValueError):
            scene.split_motion(opening(damage=lambda data, p: struct.pack_into('<H', data, p+44, 0x8000)))
        with self.assertRaises(ValueError):
            scene.split_motion(opening(damage=lambda data, p: struct.pack_into('<H', data, p+44, 0x3fff)))
        with self.assertRaises(ValueError):
            scene.split_motion(opening(damage=lambda data, p: struct.pack_into('<I', data, p, 999992)))

    def test_wrong_destinations_sizes_and_lbas_fail_even_with_fresh_crc(self):
        for pos, value in ((0, 0), (4, 33), (8, 1), (12, gears.MOTION_BYTES+4),
                           (8+2*12, 0), (12+2*12, 100), (len(self.directory)-8, 1)):
            broken = bytearray(self.directory)
            struct.pack_into('<I', broken, pos, value)
            struct.pack_into('<I', broken, len(broken)-4, crc32(broken[:-4]))
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                gears.validate_steps_cd(broken)
        with self.assertRaises(ValueError):
            gears.validate_steps_cd(self.directory[:-1])
        with self.assertRaises(ValueError):
            gears.validate_steps_cd(self.directory[:-1]+bytes([self.directory[-1]^1]))

    def test_direct_aggregate_includes_every_page_and_short_tail(self):
        source = bytes(range(256))*32+bytes(8192)+bytes([0, 12, 13, 14])
        wire, digest = scene.extent(source, direct=True)
        self.assertEqual(wire, source)
        n = 0
        for i in range(3):
            n = (n*33+checksum(source[i*8192:(i+1)*8192], i+1)) & 0xffffffff
        self.assertEqual(digest, n)
        with self.assertRaises(ValueError):
            scene.extent(source[:-1])


class StreamTelemetryTests(unittest.TestCase):
    def scene(self):
        rows = [
            'ENG_SCENE_DISC sectors=0 anchor=216944 span=700560 tail=16384 ring=65536 ram_audio=1052192 windows=131072',
            'ENG_MOTION blocks=21 returned=131072 boot=5 holds=0',
            'ENG_CD dropped=0',
            'ENG_ARENA intro=120968 upload_free=245056',
            'ENG_ARENA room=93424 staging_used=93424 opening_free=216944',
            'ENG_FACE_BUDGET phase=intro peak=1372 base=1408 capacity=2250 list_bytes=120968 extra_a=0 extra_b=0 held=0 dropped=0',
            'ENG_FACE_BUDGET phase=room peak=1337 base=1408 capacity=2000 list_bytes=93424 extra_a=0 extra_b=0 held=0 dropped=0',
            'ENG_PRELOAD tick=1562',
            'ENG_INTRO closed available=933888',
            'ENG_STEPS handoff tick=1643 dropped=0'
        ]
        lba, last = 32, -10
        for i, part in enumerate(gears.STEPS_CD_ORDER):
            if part >= 4:
                n = part-4
                dst = n % 2*65536
                raw = length = 2048
                tick = max(last+1, (n-1)*80)
            else:
                dst = (823152, 216944, 659312, 659312)[part]
                raw = (94352, 573440, 163840, 163840)[part]
                tick = (80, 1120, 1600, 1703)[part]
                length = raw//2+8*((raw+8191)//8192)
            sectors = (length+2047)//2048
            last = tick+2
            rows.append(f'ENG_SCENE_BEGIN part={part} tick={tick} lba={lba} bytes={length} live_end=207116 '
                        f'dst={dst} queued={20000+1024*i}')
            rows.append(f'ENG_SCENE_READY part={part} tick={last} fields={2+sectors} output={raw} '
                        f'pages={(raw+8191)//8192} packed=0 dma=42 peak=2048 stops=0 gap=105 '
                        f'transferred={sectors*2048} holds=0 queued={20512+1024*i}')
            lba += sectors
        return '\n'.join(rows).replace('sectors=0 ', f'sectors={lba-32} ')

    def test_late_motion_music_skipped_sectors_and_early_reuse_are_detected(self):
        text = self.scene()
        self.assertEqual(campaign_report.check_disc(text)['extents'], 25)
        for src, bad in (('ram_audio=1052192', 'ram_audio=0'), ('lba=32 ', 'lba=33 '),
                         ('dst=65536', 'dst=0'), ('READY part=5 tick=2 ', 'READY part=5 tick=80 '),
                         ('live_end=207116 dst=216944', 'live_end=216945 dst=216944'),
                         ('part=2 tick=1600', 'part=2 tick=1599'), ('queued=20512', 'queued=19200'),
                         ('holds=0', 'holds=1'), ('transferred=2048', 'transferred=0'),
                         ('returned=131072', 'returned=65536'), ('ENG_CD dropped=0', 'ENG_CD dropped=1')):
            with self.subTest(src=src), self.assertRaises(ValueError):
                campaign_report.check_disc(text.replace(src, bad, 1))

    def test_list_growth_and_fenced_reclamation(self):
        text = self.scene()
        self.assertEqual(campaign_report.check_faces(text)['room']['held'], 0)
        grew = text.replace('peak=1372 base=1408', 'peak=1372 base=1024').replace('120968', '90272')
        grew = grew.replace('extra_a=0 extra_b=0', 'extra_a=15408 extra_b=15408', 1)
        self.assertEqual(campaign_report.check_faces(grew)['intro']['extra_a'], 15408)
        for src, bad in (('15408', '1'), ('held=0', 'held=35952'), ('capacity=2250', 'capacity=1370'),
                         ('list_bytes=90272', 'list_bytes=120968'), ('phase=room', 'phase=intro'),
                         ('peak=1372', 'peak=1500'), ('held=0 dropped=0', 'held=0 dropped=1')):
            with self.subTest(src=src), self.assertRaises(ValueError):
                campaign_report.check_faces(grew.replace(src, bad, 1))

    def test_overclock_uses_the_same_payload_and_handle_checks(self):
        normal = dict(bytes=5242880, pages=640, digest=100, witness=200, returned=75344)
        campaign_report.compare_loads(normal, dict(normal, fields=1016))
        for key in normal:
            with self.subTest(key=key), self.assertRaises(ValueError):
                campaign_report.compare_loads(normal, {**normal, key: normal[key]+1})

    def test_simultaneous_load_requires_every_record_and_a_live_score(self):
        text = '\n'.join([
            'ENG_CD dropped=0',
            'CAMPAIGN_LOAD bytes=5242880 digest=100 witness=200',
            'ENG_SCENE_DISC sectors=905',
            'ENG_SCENE_READY part=3 tick=1718 queued=761600',
            'ENG_LOAD_BEGIN tick=1719 lba=937 ring=65536 reserved=75344 queued=762112',
            'ENG_LOAD_END tick=2227 fields=1017 bytes=5242880 pages=640 digest=100 witness=200 '
            'queued=978176 returned=75344 dma=41401 peak=45056 stops=0 gap=106',
            'ENG_LOAD_RECORDS batch=128 created=81920 released=81920 build_us=685632 release_us=247040 '
            'worst_build=2304 worst_release=1664 worst_batch=3776 live=0'
        ])
        self.assertLess(campaign_report.check_load(text)['kib_per_second'], 301)
        for src, bad in (('released=81920', 'released=81919'), ('live=0', 'live=1'),
                         ('fields=1017', 'fields=920'), ('tick=1719', 'tick=1718'),
                         ('lba=937', 'lba=936'), ('queued=978176', 'queued=762112'),
                         ('digest=100', 'digest=1'), ('witness=200', 'witness=2'),
                         ('returned=75344', 'returned=75340'), ('worst_batch=3776', 'worst_batch=0')):
            with self.subTest(src=src), self.assertRaises(ValueError):
                campaign_report.check_load(text.replace(src, bad, 1))


if __name__ == '__main__':
    unittest.main()
