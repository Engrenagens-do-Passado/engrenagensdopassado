"""PS1 CAM5 validation uses synthetic events and no emulator or game assets."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import check_campaign


RECEIPT = dict(discSha256='c'*64, files=[
    dict(name='ASSETS.BIN', firstSector=21, byteLength=6830080),
    dict(name='EPIC.HVD', firstSector=3476, byteLength=991328),
    dict(name='MGS.HVD', firstSector=3961, byteLength=1536144),
])


def recording(*, replay=True, digital=False, flips=214, parity=0):
    # A minimal CAM5 layout. The menu does not have to consume its entire song.
    events = [
        'ENG_GEARS ready=1',
        'ENG_RETAIL ram_bytes=2097152 heap_start=2147816156',
        'ENG_RESIDENCY phase=menu tick=0 ram=738088 live=0 opening=0 gameplay=0',
        'ENG_RETAIL_HEAP used=803624 free=1293528 stack=640 workspace=0',
        'HVID_OPEN EPIC.HVD;1 lba=3476 bytes=991328',
        'HVID_PLAY 320x240 fps=15/1 frame=0 base=0',
        'ENG_CAMPAIGN film=0 last_frame=89 displayed=90 dropped=0 underruns=0',
        'HVID_OPEN MGS.HVD;1 lba=3961 bytes=1536144',
        'HVID_PLAY 320x240 fps=15/1 frame=0 base=0',
        'ENG_CAMPAIGN film=1 last_frame=131 displayed=132 dropped=0 underruns=0',
        'ENG_CAMPAIGN assets lba=21 bytes=6830080',
        'ENG_MENU_MUSIC start samples=0 buffered=32256 underruns=0',
        'ENG_CAMPAIGN menu_end lba=22 transferred=815104 scene=0',
        'ENG_MENU ready=1',
        *(f'ENG_MENU page={i} row=0' for i in (1,2,11,12,13)),
        'ENG_MENU loading difficulty=1 seq=747',
        f'ENG_FREEZE frame=749 width=320 height=240 parity={parity}',
        'ENG_MENU_MUSIC handoff samples=234304 buffered=30976 underruns=0',
        'ENG_MENU_RELEASE ram=0 vram=0 spu=0 dma=0 scene=0',
        'ENG_CAMPAIGN read_start difficulty=1 bytes=0 lba=1269 size=1182696',
        'ENG_RETAIL_HEAP used=1846720 free=250432 stack=640 workspace=1427736',
        'ENG_RESIDENCY phase=loading tick=0 ram=1536144 live=1182696 opening=1182696 gameplay=0',
        'ENG_CAMPAIGN read_end bytes=1182696 transferred=1183744',
        'ENG_PROGRESS a=132 b=132 read=1182696',
        'ENG_INTRO ready=1',
        'ENG_AUDIO ready=1',
        f'ENG_PAD opening analog={int(not digital)} frame={750+flips} parity={parity^(flips&1)}',
        'ENG_CAMPAIGN opening bytes=1182696 difficulty=1',
        'ENG_CAMPAIGN play_start tick=0 bytes=0 lba=1847 size=831632',
        'ENG_STEPS start',
        'ENG_RESIDENCY phase=opening tick=981 ram=1713788 live=1360340 opening=357452 gameplay=819200',
        'ENG_CAMPAIGN play_ready tick=980 bytes=831632 transferred=1931264 safe=831632 wait=0',
        *(f'ENG_AUDIO line={i} tick={i}' for i in range(11)),
        'ENG_INTRO closed available=278528 captions=2047',
        'ENG_STEPS handoff tick=1643 available=416980 dropped=0',
        'ENG_AUDIO handoff lines=11 queued=721408',
        'ENG_RESIDENCY phase=gameplay tick=1646 ram=1019156 live=662348 opening=0 gameplay=513884',
        'ENG_MOTION blocks=21 returned=131072 holds=0',
        'ENG_RETAIL_HEAP used=1868560 free=228592 stack=640 workspace=1427736',
        'ENG_WALK seq=1656 x=12 z=321 blend=0 yaw=8 pitch=0',
        'ENG_WALK seq=1668 x=12 z=321 blend=0 yaw=8 pitch=0' if digital else
        'ENG_WALK seq=1668 x=14 z=365 blend=1 yaw=9 pitch=0',
    ]
    if replay:
        events += [
            'ENG_TIMELINE bytes=2924796 transferred=2926592 replies=192160 score=1043776 holds=0',
            'ENG_PATH selected=522 route=1',
            'ENG_CAMPAIGN hall_start tick=2167 bytes=0 lba=3276 size=163840',
            'ENG_CAMPAIGN hall_ready tick=2197 bytes=163840 transferred=163840',
            'ENG_CAMPAIGN hall_enter tick=815',
            'ENG_AUDIO drained samples=1826608 underruns=0',
            'ENG_OBS end hud=1 ticks=2064 hash=3346998816 dropped=0',
            'ENG_RETAIL_PEAK used=1871744 free=225408',
        ]
    return '\n'.join(f'[{i:7.2f}] I/TTY: {event}\x1b[0m' for i,event in enumerate(events))


class CampaignRetail(unittest.TestCase):
    def reject_changes(self, changes):
        log = recording()
        for old, new in changes:
            with self.subTest(old=old, new=new):
                self.assertIn(old,log)
                with self.assertRaises(ValueError):
                    check_campaign.check(log.replace(old,new,1), RECEIPT)

    def test_release_precedes_cd_read_and_both_buffers_complete(self):
        self.reject_changes([
            ('ram=0 vram=0', 'ram=1024 vram=0'),
            ('spu=0 dma=0', 'spu=0 dma=32'),
            ('vram=0 spu=0', 'vram=64 spu=0'),
            ('vram=0 spu=0', 'vram=0 spu=16'),
            ('dma=0 scene=0', 'dma=0 scene=2048'),
            ('transferred=815104 scene=0', 'transferred=815104 scene=2048'),
            ('bytes=0 lba=1269','bytes=2048 lba=1269'),
            ('a=132 b=132', 'a=131 b=132'),
            ('a=132 b=132', 'a=132 b=131'),
            ('read=1182696', 'read=1182695'),
            ('ENG_FREEZE', 'ENG_FREEZE broken\nENG_FREEZE'),
        ])
        for a,b in [('ENG_FREEZE','ENG_MENU loading'),('ENG_MENU_RELEASE','read_start'),
                    ('ENG_PROGRESS','read_end'),('ENG_PAD','ENG_CAMPAIGN opening')]:
            lines=recording().splitlines()
            i,j=(next(k for k,line in enumerate(lines) if field in line) for field in (a,b))
            lines[i],lines[j]=lines[j],lines[i]
            with self.subTest(a=a,b=b), self.assertRaises(ValueError):
                check_campaign.check('\n'.join(lines),RECEIPT)

    def test_display_swap_count_covers_odd_and_even_both_directions(self):
        for flips in (213,214):
            for parity in (0,1):
                log=recording(flips=flips,parity=parity)
                report=check_campaign.check(log,RECEIPT)
                self.assertEqual(report['streaming']['loadingFlips'],flips)
                phase=f'frame={750+flips} parity='
                for bad in [log.replace(phase,f'frame={749+flips} parity='),
                            log.replace(phase, 'frame=750 parity='),
                            log.replace(phase, 'frame=740 parity=')]:
                    with self.assertRaises(ValueError):
                        check_campaign.check(bad,RECEIPT)
        self.reject_changes([('height=240 parity=0','height=240 parity=2'),
                             ('height=240 parity=0','height=240'),
                             ('frame=964 parity=0','frame=964'),
                             ('analog=1 frame=964 parity=0','analog=1')])

    def test_legacy_cam5_before_parity_logging(self):
        log=recording().replace('height=240 parity=0','height=240').replace(' frame=964 parity=0','')
        for old in (log,log.replace('ENG_PAD opening analog=1','')):
            report=check_campaign.check(old,RECEIPT)
            self.assertNotIn('loadingFlips',report['streaming'])
            self.assertEqual(report['streaming']['hall']['entryTick'],2458)

    def test_digital_probe_reaches_gameplay_without_analog_motion(self):
        log=recording(replay=False,digital=True)
        report=check_campaign.check(log,RECEIPT,digital=True)
        self.assertEqual(report['poses'],2)
        with self.assertRaises(ValueError):
            check_campaign.check(log,RECEIPT)
        for bad in (log.replace('analog=0','analog=1'),log.replace('ENG_WALK','HIDDEN'),
                    recording(digital=True),log.replace('tick=1643','tick=1642')):
            with self.assertRaises(ValueError):
                check_campaign.check(bad,RECEIPT,digital=True)

    def test_peak_accounts_for_reserved_and_active_memory(self):
        peak=check_campaign.check(recording(),RECEIPT)['streaming']['memory']
        self.assertEqual((peak['peak'],peak['highWater'],peak['remaining']),(1713788,1871744,225408))
        self.reject_changes([
            ('used=1871744 free=225408','used=1871744 free=225409'),
            ('used=1871744 free=225408','used=1860000 free=237152'),
            ('used=1871744 free=225408','used=1 free=2097151'),
            ('used=1871744 free=225408','used=2097152 free=0'),
            ('free=250432','free=250433'),
            ('workspace=1427736','workspace=2000000'),
            ('ram=1713788','ram=2097153'),
            ('ram=1713788','ram=1871745'),
            ('opening=0 gameplay=513884','opening=1 gameplay=513884'),
        ])

    def test_invalid_extents_and_audio_or_motion_loss(self):
        self.reject_changes([
            ('lba=1269','lba=1268'), ('lba=1847','lba=1846'),
            ('lba=3276','lba=3275'), ('transferred=1183744','transferred=1183743'),
            ('blocks=21','blocks=20'), ('returned=131072','returned=65536'),
            ('wait=0','wait=1'), ('score=1043776 holds=0','score=1043776 holds=1'),
            ('samples=1826608 underruns=0','samples=1826608 underruns=1'),
            ('route=1','route=2'), ('ENG_RETAIL ram_bytes','ENG_DEV8 enabled\nENG_RETAIL ram_bytes'),
        ])


if __name__=='__main__':
    unittest.main()
