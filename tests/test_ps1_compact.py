"""Compact PS1 opening, transport and benchmark invariants without game data."""
from pathlib import Path
import io
import random
import struct
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'native'), str(ROOT/'tests/ps1_memory')]
import campaign_report as metrics
from campaign_player import audio_stats
import gears
import intro_ps1 as opening
import intro_compact as compact
import launch
import report
from verify_tracks import decode_texture, verify_uploads


def actor(*, first=1640, end=1654, step=2, kind=1, joints=1, texture=b''):
    n = (end-first+1)//2 if step else 1
    # One vertex, no triangles. Force non-constant rows with signed values.
    poses = b''.join(struct.pack('<12h', *([i-4]*12))*joints for i in range(n))
    body = texture+bytes(20)+poses
    return opening.HEADER.pack(len(body)+20, first, end, 1, 0, joints, n, 1, kind,
                               int(bool(texture)), step)+body


class CompactOpeningTests(unittest.TestCase):
    def test_opening_checksum_covers_size_data_font_and_padding(self):
        raw = struct.pack('<4sIHH', b'CIN3', 65536, 1724, 11)+bytes(65536-12)
        packet = gears.seal_opening(raw, bytes(gears.COMPACT_FONT_BYTES))
        gears.validate_opening(packet)
        for index in (0, 4, 10, 126, 65535, 65536, 65544, -1):
            damaged = bytearray(packet)
            damaged[index] ^= 1
            with self.subTest(index=index), self.assertRaises(ValueError):
                gears.validate_opening(damaged)
        with self.assertRaises(ValueError):
            gears.validate_opening(packet[:-1])

    def test_slot_is_unique_and_incompatible_layouts_are_rejected(self):
        flags = dict(menu=False, marcus=True, obs=True, steps=True)
        packed = gears.blank_slot(**flags, compact=True)
        self.assertEqual(len(gears.blank_slot(**flags))-len(packed),
                         gears.INTRO_BYTES-gears.COMPACT_INTRO_BYTES)
        gears.check_template(packed, **flags, compact=True)
        with self.assertRaises(ValueError):
            gears.check_template(packed, **flags)
        for option in ('menu', 'hall', 'stream', 'intro', 'obs', 'marcus', 'steps'):
            with self.subTest(option=option), self.assertRaises(ValueError):
                gears.payload_size(**{**flags, option: not flags.get(option, False)}, compact=True)
        with self.assertRaises(ValueError):
            opening.packet(compact=True)

    def test_installation_gate_precedes_assembly_or_transfer(self):
        with patch.object(sys, 'argv', ['launch.py', 'host', 'command', '--compact', '--steps', '--oxide']), \
                patch.object(launch, 'require_game', side_effect=SystemExit('Missing PC installation')), \
                patch.object(launch.subprocess, 'run') as ssh:
            with self.assertRaises(SystemExit):
                launch.main()
            ssh.assert_not_called()

    def test_odd_last_tick_keeps_the_next_sample_for_interpolation(self):
        for first, expected in ((1642, 1), (1641, 2), (1640, 2), (1639, 3)):
            with self.subTest(first=first):
                saved, = compact.compact_actors([actor(first=first)])
                fields = opening.HEADER.unpack_from(saved)
                self.assertEqual((fields[0], fields[6]), (len(saved), expected))
                self.assertEqual(len(saved) % 4, 0)
        static = actor(step=0)
        self.assertEqual(compact.compact_actors([static]), [static])
        self.assertEqual(compact.work_bytes([static]), compact.SCRATCH_BYTES)
        self.assertEqual(compact.work_bytes([static, actor(joints=64)]), compact.SCRATCH_BYTES+3072)

    def test_invalid_tracks_fail_at_pack_time(self):
        for data in (actor(first=1643), actor(step=3), actor(joints=65),
                     actor(texture=b'x'), actor()[:-1], actor()+bytes(4)):
            with self.assertRaises(ValueError):
                compact.compact_actors([data])

    def test_literal_run_and_deferred_texture(self):
        raw = random.Random(720).randbytes(opening.TEXTURE)
        solid = bytes([147])*opening.TEXTURE
        for data in (raw, solid, raw[:1024]+solid[1024:]):
            with self.subTest(prefix=data[:4]):
                blob = compact.encode_texture(data)
                self.assertEqual(decode_texture(blob), data)
                for bad in (blob[:-1], blob[:-4]+bytes(4), blob[:512]+bytes(2)+blob[514:]):
                    with self.assertRaises(ValueError):
                        decode_texture(bad)
        actors = compact.compact_actors([actor(texture=raw), actor(kind=2, texture=solid),
                                         actor(texture=solid), actor(step=0)])
        tracks, uploads = compact.group_uploads(actors)
        self.assertEqual(verify_uploads(actors, tracks, uploads), 2*opening.TEXTURE)
        self.assertIn(actors[1], tracks)
        with self.assertRaises(ValueError):
            verify_uploads(actors, tracks, bytes([uploads[0]^1])+uploads[1:])


def diagnostic():
    return '\n'.join([
        'ENG_BUS banks=16 dma_mib=8 cpu_only_mib=24 otc=ok',
        'ENG_CLOCK multiplier=1', 'ENG_DEV32 ram_banks=16', 'ENG_GEARS ready=1',
        'ENG_STEPS handoff tick=1643 available=1456 dropped=0',
        'ENG_OBS end hud=1 ticks=840 hash=2216468728 dropped=0',
        *(f'ENG_CHECK tick={i} fnv={i:08x}' for i in range(1, metrics.TICKS+1)),
        'CAMPAIGN_DONE frames=2483 fields=10900 dropped=0',
    ])


class CompactEvidenceTests(unittest.TestCase):
    def test_active_audio_tracks_bus_cycles_instead_of_nominal_fields(self):
        cycles = 4969*2172*263+22524
        video = dict(frames=4969, cycles=cycles, pairs=cycles//768)
        audio = dict(samples=video['pairs'], active=3692751, peak=28699)
        metrics.validate_pcm(audio, video)
        for change in (dict(pairs=video['pairs']-1), dict(cycles=cycles+1536),
                       dict(frames=5100), dict(cycles=cycles-571236)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                metrics.validate_pcm(audio, {**video, **change})
        for change in (dict(samples=audio['samples']-1), dict(active=0), dict(peak=0)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                metrics.validate_pcm({**audio, **change}, video)

    def test_compact_keeps_the_original_effect_and_title_glyphs(self):
        bank = b''.join(bytes([i])*4096 for i in range(1, 11))
        effect = bytes([3])*4096
        atlas = bytes(16384) + (b'\x10\xc2'+bytes(12)+b'\x10\xc2')*512 + bytes(8192)
        mask = bytes([129])*512
        self.assertEqual(metrics.compare_assets(bank, effect, atlas, mask),
                         dict(effect_saved=36864, atlas_saved=32256))
        for cue, font, bits in ((bytes([4])*4096, atlas, mask), (effect, atlas, mask[:-1]),
                                (effect, atlas, bytes(512)), (effect, atlas[:-1]+b'x', mask)):
            with self.assertRaises(ValueError):
                metrics.compare_assets(bank, cue, font, bits)

    def test_stereo_counts_and_partial_reads_without_recording(self):
        class Fragments(io.BytesIO):
            def read(self, size):
                return super().read(min(size, 3))
        raw = struct.pack('<10h', 0, 0, 0, -32768, 0, 0, 0, 0, 13, 2)
        self.assertEqual(audio_stats(Fragments(raw)), dict(samples=5, active=2, peak=32768, gap=2))
        for missing in (bytes(44), raw[:-1], b''):
            with self.assertRaises(ValueError):
                audio_stats(Fragments(missing))

    def test_fast_clock_requires_an_explicit_check_and_never_changes_the_reference(self):
        normal = diagnostic()
        fast = normal.replace('ENG_CLOCK multiplier=1', 'ENG_CLOCK multiplier=8')
        metrics.check_session(fast, clock=8)
        for text, clock in [(fast, 1), (normal, 8), (fast.replace('multiplier=8', 'multiplier=2'), 2)]:
            with self.subTest(clock=clock), self.assertRaises(ValueError):
                metrics.check_session(text, clock=clock)
        with self.assertRaises(ValueError):
            metrics.compare_frames(normal, fast)

    def test_memory_savings_separate_code_heap_and_active_bytes(self):
        phase = dict(hud_peak_kib=3, last_hud_kib=2, resident_peak_bytes=3000, last_resident_bytes=1800)
        before = dict(static_bytes=5300, text_bytes=1100, opening_bytes=2500, low_heap_capacity_bytes=700,
                      intro=phase, gameplay=phase)
        smaller = dict(phase, resident_peak_bytes=2900, last_resident_bytes=1700)
        after = dict(before, static_bytes=5100, text_bytes=1150, opening_bytes=2250,
                     low_heap_capacity_bytes=896, intro=smaller, gameplay=smaller)
        result = metrics.memory_savings(before, after)
        self.assertEqual((result['static_bytes'], result['text_bytes'], result['low_heap_gain_bytes']),
                         (200, -50, 196))
        self.assertEqual((result['gameplay_peak_kib'], result['gameplay_peak_bytes']), (0, 100))
        for key in ('static_bytes', 'low_heap_capacity_bytes', 'opening_bytes', 'intro', 'gameplay'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                metrics.memory_savings(before, dict(after, **{key: before[key]}))

    def test_frame_loss_clock_handoff_and_pixel_mismatch_fail(self):
        source = diagnostic()
        self.assertEqual(metrics.compare_frames(source, source)['matching_ticks'], 2483)
        for old, new in (('tick=2 ', 'tick=1 '), ('tick=3 ', 'missing=3 '),
                         ('multiplier=1', 'multiplier=8'), ('fnv=000000ff', 'fnv=00000eff'),
                         ('dropped=0', 'dropped=2'), ('handoff tick=1643', 'handoff tick=1642')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                metrics.compare_frames(source, source.replace(old, new))

    def test_reject_silent_gaps_or_unreturned_spu_voices(self):
        text = '\n'.join([
            *(f'ENG_AUDIO line={i}' for i in range(11)),
            *(f'ENG_AUDIO free={i}' for i in range(17)),
            'ENG_AUDIO handoff lines=11 queued=729856 music_left=322336',
            'ENG_AUDIO drained samples=1841336 underruns=0',
            'ENG_AUDIO end contacts=21 spu_live=125952 permanent=125952',
        ])
        self.assertEqual(metrics.sound(text)['contacts'], 21)
        for old, new in (('line=7', 'line=8'), ('free=0', 'free=1'),
                         ('underruns=0', 'underruns=1'), ('samples=1841336', 'samples=45'),
                         ('spu_live=125952', 'spu_live=125953'), ('queued=729856', 'queued=729855')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                metrics.sound(text.replace(old, new))

    def test_report_rejects_incomplete_page_return(self):
        text = '\n'.join(
            f'MEM_PAGE slots={n} updates=1000 replaced=50 kept=150 create=2000 free=2000 '
            f'one={68*n+12} high={(68*n+12)*((199+n)//n)} shrunk={68*n+12} '
            f'final=0 metadata={16+1024//n} cold=9 trim=1' for n in (8, 16, 32, 64, 128))
        self.assertEqual(len(report.page_costs(text)), 5)
        with self.assertRaises(ValueError):
            report.page_costs(text.replace('final=0', 'final=8'))


if __name__ == '__main__':
    unittest.main()
