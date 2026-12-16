"""Check a single interactive PS1 campaign run against its actual disc layout."""
import json
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))


def check_loading(log, extent):
    return loading_report(log,extent,require_hall=True)[0]


def round_sector(size):
    return (size+2047)//2048*2048


def retail_front(log, select, start, end, opening, menu_lba, transferred):
    from gears import MENU_BYTES, MENU_EFFECT_BYTES, MENU_MUSIC_BYTES
    art=round_sector(MENU_BYTES+MENU_EFFECT_BYTES)
    total=art+round_sector(MENU_MUSIC_BYTES)
    if (not art+32768<=transferred<=total or transferred%2048 or
            int(start[3])!=menu_lba+total//2048):
        raise ValueError('Front end must end before the retail opening extent')
    # The original CAM5 logger did not have parity or controller fields.
    # Accept those takes, but never silently discard an incomplete pair.
    end_line=r'(?=[ \t]*(?:\r?\n|\x1b|$))'
    proof=[r'ENG_FREEZE frame=(\d+) width=320 height=240(?: parity=([01]))?'+end_line,
           r'ENG_MENU_MUSIC handoff .* underruns=0\b',
           r'ENG_MENU_RELEASE ram=0 vram=0 spu=0 dma=0 scene=0\b',
           r'ENG_PROGRESS a=132 b=132 read=(\d+)\b']
    groups=[list(re.finditer(p,log)) for p in proof]
    if (any(len(g)!=1 for g in groups) or
            any(log.count(marker)!=1 for marker in ('ENG_FREEZE ', 'ENG_MENU_MUSIC handoff ',
                                                   'ENG_MENU_RELEASE ', 'ENG_PROGRESS '))):
        raise ValueError('Missing retail freeze, release or progress evidence')
    frozen, silent, released, bar=(g[0] for g in groups)
    if not (select.start()<frozen.start()<silent.start()<released.start()<start.start()
            <end.start()<bar.start()<opening.start() and bar[1]==end[1]):
        raise ValueError('Loading must follow the display fence and menu release')
    pad=re.search(r'ENG_PAD opening analog=([01])(?: frame=(\d+) parity=([01]))?'+end_line,log)
    if log.count('ENG_PAD opening ')!=int(pad is not None) or (
            pad and not bar.start()<pad.start()<opening.start()):
        raise ValueError('Invalid opening controller sample')
    if frozen[2] is None and (not pad or pad[2] is None):
        return None
    if frozen[2] is None or not pad or pad[2] is None:
        raise ValueError('Incomplete display parity evidence')
    # ENG_FREEZE records seq before the bar-only frame. ENG_PAD reports the
    # next sequence (seq+1), on the parity already selected for the opening.
    flips=int(pad[2])-int(frozen[1])-1
    if flips<2 or int(frozen[2])^(flips&1)!=int(pad[3]):
        raise ValueError('Loading frame sequence disagrees with GPU parity')
    return flips


def retail_stream(log, one, request, ready, movie, released, handoff, size, require_hall):
    import campaign_retail as retail
    import gears
    blocks=one(r'ENG_MOTION blocks=(\d+) returned=(\d+) holds=(\d+)')
    when,before,lba,play=map(int,request.groups())
    done,total,physical,safe,wait=map(int,ready.groups())
    if (not request.start()<movie.start()<ready.start()<released.start()<handoff.start()<blocks.start()
            or (when,before,total,play,safe)!=(0,0,retail.PLAY,retail.PLAY,retail.PLAY)
            or not 0<done<gears.HANDOFF_TICK or int(handoff[1])!=gears.HANDOFF_TICK
            or int(released[1])!=272*1024 or (int(blocks[1]),int(blocks[2]))!=(gears.MOTION_BLOCKS,2*gears.MOTION_BYTES)
            or wait or int(blocks[3]) or physical%2048 or physical<play
            or not retail.MOVIE+retail.SCORE+104<size<=retail.MOVIE+retail.SCORE+104+0x64000+gears.MOTION_BYTES):
        raise ValueError('Invalid CAM5 handoff')
    if not require_hall and 'ENG_TIMELINE ' not in log:
        return None
    timeline=one(r'ENG_TIMELINE bytes=(\d+) transferred=(\d+) replies=(\d+) score=(\d+) holds=(\d+)')
    length,sent,replies,score,holds=map(int,timeline.groups())
    if (timeline.start()<=blocks.start() or not replies or score<retail.SCORE+(gears.MOTION_BLOCKS-1)*retail.SCORE_STEP
            or not 0<length-play-replies-score+retail.SCORE<=(gears.MOTION_BLOCKS-1)*gears.MOTION_BYTES
            or physical>sent or sent!=round_sector(length) or holds):
        raise ValueError('Incomplete interleaved stream')
    if require_hall:
        one(r'ENG_AUDIO drained samples=\d+ underruns=0\b')
    return lba+sent//2048


def retail_memory(log, memory, require_hall):
    """Cross-check live bytes with the allocator, which includes low RAM and stack."""
    capacity=memory['capacity']
    samples=re.findall(r'ENG_RETAIL_HEAP used=(\d+) free=(\d+) stack=(\d+) workspace=(\d+)\b',log)
    if len(samples)!=log.count('ENG_RETAIL_HEAP '):
        raise ValueError('Malformed retail heap measurement')
    previous=0
    for sample in samples:
        used,free,stack,workspace=map(int,sample)
        if (used<=previous or not free or used+free!=capacity or
                used<0x10000+stack+workspace):
            raise ValueError('Invalid retail heap measurement')
        previous=used
    if require_hall or 'ENG_RETAIL_PEAK ' in log:
        peak=re.search(r'ENG_RETAIL_PEAK used=(\d+) free=(\d+)\b',log)
        if not peak or log.count('ENG_RETAIL_PEAK ')!=1:
            raise ValueError('Missing or repeated retail peak')
        used,free=map(int,peak.groups())
        # ENG_RESIDENCY excludes the bottom 64 KiB. The physical peak must
        # also cover all earlier heap readings, including unused workspace.
        if not free or used+free!=capacity or used<max(previous,memory['peak']+0x10000):
            raise ValueError('Retail RAM ceiling')
        memory.update(highWater=used,remaining=free)


def loading_report(log, extent, require_hall):
    markers = [
        r'ENG_MENU loading difficulty=(\d+) ',
        r'ENG_CAMPAIGN read_start difficulty=(\d+) bytes=(\d+) lba=(\d+) size=(\d+)',
        r'ENG_CAMPAIGN read_end bytes=(\d+) transferred=(\d+)',
        r'ENG_CAMPAIGN opening bytes=(\d+) difficulty=(\d+)',
    ]
    events = [list(re.finditer(pattern, log)) for pattern in markers]
    if any(len(group)!=1 for group in events) or 'prefetched=' in log:
        raise ValueError('Expected one campaign CD read after the selection')
    select, start, end, opening = (group[0] for group in events)
    front = re.search(r'ENG_CAMPAIGN menu_end lba=(\d+) transferred=(\d+) scene=(\d+)', log)
    if (not front or log.count('ENG_CAMPAIGN menu_end ')!=1 or front.start()>=select.start() or
            not select.start()<start.start()<end.start()<opening.start()):
        raise ValueError('Scene read outside loading')
    menu_lba, menu_bytes, before = map(int, front.groups())
    difficulty, buffered, lba, size = map(int, start.groups())
    retail='ENG_RETAIL ram_bytes=2097152 ' in log
    flips=retail_front(log,select,start,end,opening,menu_lba,menu_bytes) if retail else None
    if (difficulty!=int(select[1]) or difficulty!=int(opening[2]) or buffered or before
            or menu_lba!=extent['firstSector']+1 or (not retail and menu_lba*2048+menu_bytes!=lba*2048)
            or (lba-extent['firstSector'])*2048+size>extent['byteLength']
            or size!=int(end[1]) or size!=int(opening[1]) or int(end[2])!=(size+2047)//2048*2048):
        raise ValueError('Campaign data or physical CD ranges do not match')
    streaming = None
    if (lba-extent['firstSector'])*2048+size!=extent['byteLength']:
        streaming = check_streaming(log,extent,size,require_hall)
        if flips is not None:
            streaming['loadingFlips']=flips
    elif retail or 'ENG_CAMPAIGN play_' in log or 'ENG_RESIDENCY ' in log:
        raise ValueError('Missing gameplay extent')
    return size,streaming


def check_streaming(log,extent,size,require_hall=True):
    """PS1-specific proof for the campaign CD. Other ports own their own transport."""
    from campaign_memory import MemoryProfile
    def one(pattern):
        events = list(re.finditer(pattern,log))
        if len(events)!=1:
            raise ValueError('Expected one '+pattern.split(' ')[1])
        return events[0]

    start = one(r'ENG_CAMPAIGN read_start difficulty=\d+ bytes=0 lba=(\d+) size=\d+')
    movie = one(r'ENG_STEPS start\b')
    request = one(r'ENG_CAMPAIGN play_start tick=(\d+) bytes=(\d+) lba=(\d+) size=(\d+)')
    ready = one(r'ENG_CAMPAIGN play_ready tick=(\d+) bytes=(\d+) transferred=(\d+) safe=(\d+) wait=(\d+)')
    released = one(r'ENG_INTRO closed available=(\d+) captions=2047')
    handoff = one(r'ENG_STEPS handoff tick=(\d+) ')
    retail='ENG_RETAIL ram_bytes=2097152 ' in log
    if not retail and not movie.start()<request.start()<ready.start()<released.start()<handoff.start():
        raise ValueError('Playable data arrived outside the opening')
    when,before,lba,play = map(int,request.groups())
    done,total,physical,safe,wait = map(int,ready.groups())
    if lba!=int(start[1])+(size+2047)//2048:
        raise ValueError('Timeline must follow the initial read')
    if retail:
        end_sector=retail_stream(log,one,request,ready,movie,released,handoff,size,require_hall)
    else:
        if (not 0<when<=done<int(handoff[1]) or before or total!=play or safe<play or
                size!=3284*1024 or int(released[1])!=1700*1024 or physical!=round_sector(play)):
            raise ValueError('Invalid playable range or unreleased opening')
        end_sector=lba+physical//2048
    hall = None
    if (retail or play==1306768) and not require_hall and 'ENG_CAMPAIGN hall_' not in log:
        # A short manual probe stops in the cell, before a route is selected.
        if (re.search(r'ENG_PATH selected=\d+ route=1\b',log)
                or (end_sector is not None and (end_sector-extent['firstSector'])*2048+163840!=extent['byteLength'])):
            raise ValueError('Missing combat hall')
    elif retail or play==1306768:
        turn = one(r'ENG_PATH selected=(\d+) route=1\b')
        hall_start = one(r'ENG_CAMPAIGN hall_start tick=(\d+) bytes=(\d+) lba=(\d+) size=(\d+)')
        hall_end = one(r'ENG_CAMPAIGN hall_ready tick=(\d+) bytes=(\d+) transferred=(\d+)')
        entered = one(r'ENG_CAMPAIGN hall_enter tick=(\d+)')
        # The path selection and the room swap are logged inside walk::tick.
        # The CD pump runs after steps::tick restores the campaign clock.
        choice_tick = int(handoff[1])+int(turn[1])
        enter_tick = int(handoff[1])+int(entered[1])
        ask,prior,sector,n = map(int,hall_start.groups())
        complete,received,sent = map(int,hall_end.groups())
        if (not handoff.start()<turn.start()<hall_start.start()<hall_end.start()<entered.start()
                or not choice_tick<=ask<=complete<=enter_tick
                or prior or sector!=end_sector or (n,received,sent)!=(163840,)*3
                or (sector-extent['firstSector'])*2048+n!=extent['byteLength']):
            raise ValueError('Hall requested before Combat or outside its extent')
        hall=dict(requestTick=ask,readyTick=complete,entryTick=enter_tick,bytes=received)
    elif (play!=1470608 or (lba-extent['firstSector'])*2048+play!=extent['byteLength']
          or 'ENG_CAMPAIGN hall_' in log):
        raise ValueError('Invalid playable extent')
    memory = MemoryProfile(2*1024**2,(2 if retail else 8)*1024**2).measure(log,('menu','loading','opening','gameplay'))
    if retail:
        retail_memory(log,memory,require_hall)
    return dict(openingBytes=size,gameplayBytes=play,requestTick=when,readyTick=done,
                waitFields=wait,memory=memory,hall=hall)


def check(log, receipt, require_hall=False, *, digital=False):
    files = {entry['name']: entry for entry in receipt['files']}
    if any(error in log for error in ('ENG_CAMPAIGN error=', 'HVID_ERROR', 'ENG_MENU_MUSIC restart', 'Abort at ')):
        raise ValueError('CD or audio failure')
    if digital and (require_hall or 'ENG_OBS end' in log or 'ENG_RETAIL ram_bytes=2097152 ' not in log
                    or not re.search(r'ENG_PAD opening analog=0\b',log)):
        raise ValueError('Expected a manual retail digital controller probe')
    events = iter(log.splitlines())

    def step(pattern):
        for line in events:
            found = re.search(pattern, line)
            if found:
                return float(line.split(']', 1)[0].lstrip('[ ')), found
        raise ValueError('Missing or out of order: '+pattern)

    def extent(name):
        row = files[name]
        return f"lba={row['firstSector']} bytes={row['byteLength']}"+r'\b'

    step('ENG_GEARS ready=1')
    if 'ENG_RETAIL ' in log:
        step('ENG_RETAIL ram_bytes=2097152 ')
        if any(text in log for text in ('ENG_DEV8 ', '8MB RAM is enabled','CPU clock speed is set to')):
            raise ValueError('Expanded hardware used in the retail session')
    else:
        step('ENG_DEV8 ram_banks=4 bank_mib=2')
    for i, (name, frames) in enumerate((('EPIC.HVD', 90), ('MGS.HVD', 132))):
        step('HVID_OPEN '+re.escape(name)+';1 '+extent(name))
        step('HVID_PLAY 320x240 fps=15/1 frame=0 ')
        step(f'ENG_CAMPAIGN film={i} .* displayed={frames} dropped=0 underruns=0')
    step('ENG_CAMPAIGN assets '+extent('ASSETS.BIN'))
    size,streaming = loading_report(log,files['ASSETS.BIN'],require_hall or 'ENG_OBS end' in log)
    step('ENG_MENU_MUSIC start .* underruns=0')
    step('ENG_MENU ready=1')
    for page in [1, 2, 11, 12, 13]:
        step(f'ENG_MENU page={page} ')
    loading, selection = step(r'ENG_MENU loading difficulty=(\d+) ')
    step('ENG_MENU_MUSIC handoff .* underruns=0')
    step('ENG_INTRO ready=1')
    step('ENG_AUDIO ready=1')
    step('ENG_CAMPAIGN opening .* difficulty='+selection[1])
    opening, _ = step('ENG_STEPS start')
    for i in range(11):
        step(f'ENG_AUDIO line={i} ')
    playing, _ = step('ENG_STEPS handoff tick=1643 .* dropped=0')
    step('ENG_AUDIO handoff lines=11 ')
    # Check live motion, not just the arrival of the handoff marker.
    poses = [tuple(map(int, m.groups())) for line in events
             if (m := re.search(r'ENG_WALK seq=\d+ x=(-?\d+) z=(-?\d+) .* yaw=(-?\d+) ', line))]
    # An explicit digital probe tests the cinematic clock with neutral
    # sticks. It must still yield gameplay frames after the handoff.
    if not poses or (not digital and (len({p[:2] for p in poses}) < 2 or len({p[2] for p in poses}) < 2)):
        raise ValueError('Missing walking or camera input')
    report = dict(disc=receipt['discSha256'], difficulty=int(selection[1]), scene_bytes=size,
                loading_s=round(opening-loading, 3), opening_s=round(playing-opening, 3),
                poses=len(poses))
    if streaming is not None:
        report['streaming'] = streaming
    return report


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    report=check((folder/'emulator.log').read_text(errors='replace'),
                 json.loads((folder/'disc.json').read_text()),require_hall='--streaming' in sys.argv,
                 digital='--digital' in sys.argv)
    if '--streaming' in sys.argv:
        if not report.get('streaming'):
            raise ValueError('Missing phased campaign proof')
        (folder/'streaming.json').write_text(json.dumps(report,indent=2),encoding='ascii')
    print(json.dumps(report,indent=2))
