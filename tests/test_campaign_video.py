"""Regression tests for the original movies, cache and in-memory N64 session."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native'))
import campaign
import campaign_harness
import campaign_video as films
import n64_opening


def probe(ticks, base):
    return json.dumps({'streams': [dict(duration_ts=ticks, time_base=base)]}).encode()


class Movies(unittest.TestCase):
    def test_source_clock_at_each_rate(self):
        for timing, ps1, n64 in ((probe(179, '333667/10000000'), 90, 143),
                                 (probe(265, '333333/10000000'), 132, 212)):
            with patch.object(films.subprocess, 'check_output', return_value=timing):
                for rate, count in ((15, ps1), (24, n64)):
                    info = dict(fps_num=rate, fps_den=1, frame_count=count)
                    films.check_duration(Path('movie.bik'), info)
                    info['frame_count'] -= 1
                    self.assertRaisesRegex(ValueError, 'duration', films.check_duration, Path('movie.bik'), info)

    def test_cached_movies_still_require_local_originals(self):
        with patch.object(films.gears, 'require_game', side_effect=SystemExit), \
                patch.object(Path, 'read_bytes') as read:
            for platform in ('ps1', 'n64', 'dreamcast'):
                self.assertRaises(SystemExit, films.prepare, platform, Path('cache'))
            read.assert_not_called()
        with patch.object(films.gears, 'require_game'), patch.object(films.gears, 'install', return_value=Path()), \
                patch.object(Path, 'read_bytes', return_value=b'unrecognized movie'):
            self.assertRaisesRegex(ValueError, 'EpicLogo', films.prepare, 'n64')

    def test_cached_containers_still_pass_the_selected_verifier(self):
        hvid, profile = Mock(), Mock()
        hvid.verify.side_effect = ValueError('invalid CRC')
        with patch.dict(sys.modules, hvid_format=hvid, n64_movie=profile, dc_movie=profile), \
                patch.object(films, 'sources', return_value=[(Path('EpicLogo.bik'), 'EPIC.HVD')]), \
                patch.object(Path, 'exists', return_value=True), patch.object(Path, 'read_bytes', return_value=b'bad'):
            for platform, expected in (('n64', profile), ('ps1', None), ('dreamcast', profile)):
                self.assertRaisesRegex(ValueError, 'CRC', films.prepare, platform, Path('cache'))
                self.assertIs(hvid.verify.call_args.args[1], expected)
                self.assertEqual(hvid.verify.call_args.args[0].getvalue(), b'bad')
            profile.encode.assert_not_called()

    def test_ps1_can_reuse_both_session_layouts(self):
        work = Path('work')
        with patch.object(campaign, 'prepare') as prepare:
            for exists, folder in ((True, work/'hvid/ps1'), (False, work)):
                with patch.object(Path, 'is_dir', return_value=exists):
                    campaign.encode(work)
                    prepare.assert_called_with('ps1', folder)

    def test_video_only_session_leaves_prison_slots_locked(self):
        movies = [films.Movie(file, b'HVID'+bytes([i]), dict(frame_count=count, fps_num=24,
                              video_codec='MPG1', audio_codec='S16B'))
                  for i, (file, count) in enumerate((('EPIC.HVD', 143), ('MGS.HVD', 212)))]
        with patch.object(films, 'prepare', return_value=movies), \
                patch.object(n64_opening, 'opening') as scene, patch.object(n64_opening, 'soundtrack') as track:
            rom = b''.join(n64_opening.blank(name) for name in n64_opening.SIZES)
            image, report = n64_opening.session(rom, studios_only=True)
            self.assertEqual(len(rom), len(image))
            self.assertEqual(set(report['bytes']), {'menu.bin','EPIC.HVD','MGS.HVD'})
            for name in ('stage.bin','poses.bin','opening.wav64','score.wav64'):
                self.assertIn(n64_opening.blank(name), image)
            for item in movies:
                self.assertIn(item.data, image)
            scene.assert_not_called()
            track.assert_not_called()
        log = ('ENG_STUDIOS start ram=4194304 hz=24\n'
               'ENG_HVID file=EPIC.HVD frames=143\nENG_MOVIE start=0 frames=143\n'
               'ENG_MOVIE end=0 presented=141 dropped=2 us=6003028\n'
               'ENG_HVID file=MGS.HVD frames=212\nENG_MOVIE start=1 frames=212\n'
               'ENG_MOVIE end=1 presented=210 dropped=2 us=8915497\nENG_STUDIOS end\n')
        check = campaign_harness.check_studios
        self.assertEqual(check(log, report['movies'], 4194304)['presented'], 351)
        for bad in (log.replace('EPIC.HVD', 'MGS.HVD'), log.replace('ENG_HVID', 'OTHER')):
            self.assertRaisesRegex(ValueError, 'HVID', check, bad, report['movies'], 4194304)


if __name__ == '__main__':
    unittest.main()
