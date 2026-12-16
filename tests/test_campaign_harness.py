"""Conformance of the campaign source, the N64 adapter and the playback receipt."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native'))
import campaign_harness as harness
import n64_opening as adapter


class Timeline(unittest.TestCase):
    def test_n64_reports_shared_ram_without_a_ps1_disc_or_texture_budget(self):
        from n64 import campaign_memory
        log = 'ENG_FMV frame=11 ram_kib=3382\nENG_STATS ram_kib=2870 tick=15'
        report = campaign_memory(log, False, 4194304)
        self.assertEqual(report['peak'], 3382*1024)
        self.assertEqual(report['phases']['opening'], dict(ram=2870*1024,overTarget=0))
        self.assertEqual(tuple(campaign_memory(log, True, 4194304)['phases']), ('studios',))
        for bad in (log.splitlines()[0], log.replace('3382','4097'), log+'\n'+log,
                    log.replace('ram_kib','other')):
            with self.assertRaises(ValueError):
                campaign_memory(bad, False, 4194304)

    def test_studio_pair_requires_complete_audio_paced_cartridge_playback(self):
        movies = [dict(name='epic',frames=143),dict(name='mgs',frames=212)]
        log = ('ENG_STUDIOS start ram=4194304 hz=24\n'
               'ENG_MOVIE start=0 frames=143\nENG_MOVIE end=0 presented=142 dropped=1 us=5942579\n'
               'ENG_MOVIE start=1 frames=212\nENG_MOVIE end=1 presented=211 dropped=1 us=8841759\n'
               'ENG_STUDIOS end\n')
        run = harness.check_studios(log, movies, 4194304)
        self.assertEqual((run['ticks'],run['presented'],run['dropped']), (355,353,2))
        for bad in (log.replace('hz=24','hz=30'), log.replace('211','210'),
                    log.replace('8841759','1800000'),log.replace('start=1','start=0'),
                    log.replace('ENG_STUDIOS end',''), log+'ENG_FAIL\n'):
            self.assertRaises(ValueError, harness.check_studios, bad, movies, 4194304)
        self.assertRaises(ValueError, harness.check_studios, log, movies[::-1], 4194304)

    def test_missing_or_partial_playback_cannot_be_published(self):
        start = 'ENG_SEGMENT start=opening ram=4194304\n'
        end = 'ENG_SEGMENT end=opening ticks=1643 presented=1052 dropped=591 captions=2047\n'
        check = lambda s: harness.OPENING.check(s, 4194304, 11)
        self.assertEqual(check(start+end)['dropped'], 591)
        for invalid in (start, end, start+start+end, start+end.replace('2047','2046'),
                        start+end.replace('591','592'), start+'ENG_FAIL\n'+end):
            self.assertRaises(ValueError, check, invalid)

    def test_installed_game_is_required(self):
        with patch('campaign_harness.gears.require_game', side_effect=SystemExit):
            self.assertRaises(SystemExit, harness.opening)
            self.assertRaises(SystemExit, harness.soundtrack)

    def test_audio_uses_the_native_stream_format(self):
        import numpy as np
        data = adapter.wave64(22050, np.array([-1., 0., 1.]))
        self.assertEqual(data[:8], b'WV64\x0a\0\x01\x10')
        self.assertEqual(struct.unpack_from('>6I', data, 8), (22050, 3, 0, 0, 32, 0))
        self.assertEqual(struct.unpack_from('>3h', data, 32), (-32767, 0, 32767))


class Opening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import game_content
        cls.assets = []
        loader = game_content.load
        def record(entries):
            result = loader(entries)
            cls.assets.extend(result)
            return result
        with patch.object(game_content,'load',side_effect=record):
            cls.source = harness.opening()
        cls.stage, cls.poses = adapter.convert(cls.source)

    def test_hele_assets_supply_every_opening_actor(self):
        names = ('dom','marcus','bag','marcus_cell','jack','wretch','wretch')
        for index,name in enumerate(names,1):
            self.assertIn(f'characters/{name}/lod0.model',self.assets)
            self.assertIn(f'characters/{name}/opening_{index}.hanimclip',self.assets)
        for name in ('side','floor','arch','gate'):
            self.assertIn(f'rooms/sp_prison_opening/{name}.model',self.assets)
        self.assertIn('characters/cog/accessory/lod0.model',self.assets)

    def test_shared_camera_and_captions(self):
        self.assertEqual(self.source.packet[:4], b'CIN2')
        self.assertEqual(struct.unpack_from('>4sIII', self.stage), (b'ENG1', 1643, 11, 11))
        end = 16+len(self.source.cameras)
        self.assertEqual(adapter.swap(self.stage[16:end]), self.source.cameras)
        for i in range(11):
            self.assertEqual(struct.unpack_from('>2H', self.stage, end+i*260),
                             struct.unpack_from('<2H', self.source.captions, i*260))
        self.assertLess(len(self.stage), adapter.SIZES['stage.bin'])
        self.assertLess(len(self.poses), adapter.SIZES['poses.bin'])

    def test_every_source_face_and_sample_survives_n64_packing(self):
        offset = (16+len(self.source.cameras)+len(self.source.captions)+16384+7)&~7
        for actor in self.source.actors:
            size, *fields, track, groups, reserved = struct.unpack_from('>I6H4B3I', self.stage, offset)
            self.assertEqual(tuple(fields), actor.header[1:])
            self.assertEqual(actor.poses, adapter.swap(self.poses[track:track+len(actor.poses)]))
            start = offset+544+((len(actor.vertices)+7)&~7)
            seen = set()
            for _ in range(groups):
                self.assertEqual(start%8, 0)
                w,h,n,_ = struct.unpack_from('>4H', self.stage, start)
                self.assertEqual(w%8, 0)
                self.assertLessEqual(w*h, 2048)
                start += 8+w*h
                for _ in range(n):
                    a,b,c,*uv,face = struct.unpack_from('>3H6BH', self.stage, start)
                    self.assertEqual((a,b,c), struct.unpack_from('<3H', actor.faces, face*12))
                    self.assertLess(max(uv[::2]), w)
                    self.assertLess(max(uv[1::2]), h)
                    self.assertNotIn(face, seen)
                    seen.add(face)
                    start += 16
            self.assertEqual(len(seen), actor.header[4])
            offset += size
            self.assertEqual(start, offset)
        self.assertEqual(offset, len(self.stage))

    def test_truncated_or_wrong_source_is_rejected(self):
        packet = self.source.packet
        self.assertRaises(ValueError, harness.unpack, packet[:-1])
        self.assertRaises(ValueError, harness.unpack, b'CIN3'+packet[4:])


if __name__ == '__main__':
    unittest.main()
