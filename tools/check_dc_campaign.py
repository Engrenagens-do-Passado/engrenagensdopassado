"""Check one isolated Flycast run and link its immutable MP4 to the PC clock."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'native'), 'C:/dev/helworks/builds/helengine-ps1/engrenagens/ue3-audit/deps']
from campaign_replay import verify_actions
from campaign_memory import MemoryProfile
from review_host import ssh_host

CAMERA = {
    # tick -> input, simulation, yaw, pitch sine/cosine, lens, impacts, blend
    1096: (64,4138070236,28104,9,1023,234,0,1),
    1171: (64,1157501416,14185,-934,419,335,3,12),
    1208: (0,1139940868,17180,-693,755,315,0,11),
    1219: (0,2750211412,30580,89,1019,206,0,0),
}
PHASES = ('epic','microsoft','menu','opening','gameplay')


def read_log(path):
    raw = Path(path).read_bytes()
    return raw.decode('utf16' if raw.startswith(b'\xff\xfe') else 'utf-8-sig')


def verify(log):
    verify_actions(log)
    for mark in ('ENG_LOCKED dc','ENG_BUILD flycast CPU 100% RAM 16 MiB VRAM 8 MiB AICA 2 MiB',
                 'DC_RESULT ticks=2064 controls=3346998816 state=4244293899 seen=31 door=74 route=1 steps=103 difficulty=1 code=1'):
        if log.count(mark)!=1:
            raise ValueError('Missing or repeated '+mark)
    def events(kind):
        return [{k:float(v) if k=='capture' else int(v) for k,v in re.findall(r'(\w+)=(-?[\d.]+)',line)}
                for line in log.splitlines() if line.startswith('DC_'+kind+' ')]
    camera = events('CAMERA')
    if len(camera)!=len(CAMERA) or {r['tick']:tuple(r[k] for k in
            ('keys','state','yaw','sin','cos','lens','mask','look')) for r in camera}!=CAMERA:
        raise ValueError('Interest camera or handoff changed')
    buttons = events('BUTTON')
    if [r['command'] for r in buttons]!=[601,1381,1781,2381,3582,4081]:
        raise ValueError('Incorrect menu command sequence')
    frames = events('FRAME')
    if (list(dict.fromkeys(r['p'] for r in frames))!=[1,2,3,4,5] or
            any((a['p'],a['t'])>=(b['p'],b['t']) for a,b in zip(frames,frames[1:]))):
        raise ValueError('Incomplete continuous run')
    phases = [[r for r in frames if r['p']==p] for p in range(1,6)]
    stats = {}
    for rows,name,count in zip(phases,PHASES,(90,132,439,1643,2064)):
        last = rows[-1]
        if (rows[0]['t']!=0 or last['t'] not in (count-1,count) or last['shown']+last['lost']!=count
                or last['ms']<=0 or last['shown']==0):
            raise ValueError('Incomplete '+name)
        stats[name] = dict(ticks=count,presented=last['shown'],lost=last['lost'],ms=last['ms'],
                           fps=round(last['shown']*1000/last['ms'],2),triangles=last['tris'])
    stats['peakBytes'] = peak = {k:max(r[k] for r in frames) for k in ('ram','vram','aica')}
    stats['memory'] = MemoryProfile(16<<20,16<<20).summarize(
        ((PHASES[r['p']-1],{k:r[k] for k in peak}) for r in frames),PHASES)
    if any(not 0<peak[k]<=mib*1048576 for k,mib in dict(ram=16,vram=8,aica=2).items()):
        raise ValueError('Invalid Dreamcast memory profile')
    if phases[3][-1]['captions']!=2047 or phases[4][-1]['t']!=2064:
        raise ValueError('Incomplete captions or gameplay')
    return phases, buttons, stats


def audio_offsets(video,phases,work):
    """Correlate the decoded AAC with independent PCM from the original game."""
    import numpy as np
    from scipy.signal import correlate
    import campaign_video, dc_campaign
    rate = 22050
    actual = np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',video,
                           '-vn','-ac','1','-ar',str(rate),'-f','f32le','-']),'<f4').astype(float)
    tracks = []
    for film in campaign_video.prepare('dreamcast',work/'hvid/dreamcast'):
        pcm = np.ndarray((film.info['frame_count'],1470),'<i2',film.data,
                         film.info['alignment']+32,(film.info['max_packet_bytes'],2))
        tracks.append(pcm.flatten().astype(float))
    sounds = dc_campaign.audio_tracks()
    tracks.extend(np.frombuffer(next(sounds),'i1').astype(float) for _ in range(2))
    result = []
    for i,(track,times) in enumerate(zip(tracks,((2,4),(2,5),(2,10),(2,12,24,38,51,57,67,83,91,102,115,121)))):
        origin = phases[i][0]['capture']
        for t in times:
            part = track[t*rate:(t+1)*rate]
            part = part-part.mean()
            start = round((origin+t-.5)*rate)
            window = actual[start:start+2*rate]
            norm = np.cumsum(np.r_[0,window**2])
            energy = norm[len(part):]-norm[:-len(part)]
            match = correlate(window,part,mode='valid',method='fft')/np.sqrt(
                np.maximum(energy*(part@part),1e-12))
            k = int(match.argmax())
            offset = round(((start+k)/rate-origin-t)*1000,2)
            result.append([PHASES[i],t,offset,round(float(match[k]),3)])
    return result


def picture_times(video,phases):
    import numpy as np
    meta = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_name,start_time,width,height,r_frame_rate,duration,sample_rate','-of','json',video]))
    v,a = meta['streams']
    if (v['codec_name'],v['width'],v['height'],v['r_frame_rate'],a['codec_name'],a['sample_rate'])!=(
            'h264',640,480,'30/1','aac','48000'):
        raise ValueError('Expected the isolated 640x480 Flycast window and AAC monitor')
    gray = subprocess.check_output(['ffmpeg','-v','error','-i',video,'-an','-vf','scale=160:120',
                                    '-pix_fmt','gray','-fps_mode','passthrough','-f','rawvideo','-'])
    frames = np.frombuffer(gray,np.uint8).reshape(-1,120,160)[:,16:104,10:-10].astype('f')
    packets = json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v',
        '-show_entries','packet=pts_time','-of','json',video]))['packets']
    pts = sorted(float(r['pts_time']) for r in packets)
    duration = float(v['duration'])
    if len(pts)!=len(frames) or abs(duration-len(frames)/30)>.1 or abs(duration-phases[-1][-1]['capture'])>.25:
        raise ValueError('Missing video frames')
    changes = np.abs(frames[1:]-frames[:-1]).mean((1,2))
    def cut(at):
        n = np.searchsorted(pts,at)
        peak = max(range(n-5,n+6),key=lambda j:changes[j-1])
        if changes[peak-1]<1:
            raise ValueError('Missing scene transition')
        return pts[peak]
    menu = {r['page']:r['capture'] for r in reversed(phases[2])}
    marks = {page:cut(menu[page]) for page in (0,1,2,11,12,13)}
    marks.update(videoStart=pts[0],microsoft=cut(phases[1][0]['capture']),opening=cut(phases[3][0]['capture']),
                 gameplay=cut(phases[4][0]['capture']))
    for t in (4,9,12,17):
        frame = frames[np.searchsorted(pts,marks['gameplay']+t)]
        if frame.mean()<15 or frame.std()<12:
            raise ValueError('Opaque passage during gameplay')
    return marks, duration, float(a['start_time'])


def measure(video,phases,work):
    from statistics import median
    marks,duration,audio_start = picture_times(video,phases)
    offsets = audio_offsets(video,phases,work)
    # Measure the uninterrupted prison/room bed from both visible hard cuts.
    delays = []
    for phase,t,offset,score in offsets:
        if phase!='opening' or score<.35:
            continue
        audio = phases[3][0]['capture']+offset/1000+audio_start
        origin = marks['opening'] if t<1643/30 else marks['gameplay']-1643/30
        delays.append(round((audio-origin)*1000,2))
    if len(delays)<8 or max(delays)-min(delays)>80:
        raise ValueError('Missing or drifting AICA track')
    if any(max(r[3] for r in offsets if r[0]==name)<.7 for name in PHASES[:3]):
        raise ValueError('Missing studio or menu audio')
    target = round((audio_start-median(delays)/1000-marks['videoStart'])*48000)
    return marks,duration,target,delays,offsets


def archived(name):
    if not re.fullmatch(r'campaign-\d{19}(?:-sync\d+)?\.mp4',name):
        raise ValueError('Unexpected capture name')
    video, = (ROOT/'footage/dc').glob('*Z-dc-'+Path(name).stem+'-????????????.mp4')
    digest = sha256(video.read_bytes()).hexdigest()
    if not video.stem.endswith(digest[:12]):
        raise ValueError('Local archive checksum mismatch')
    return video,digest


def remote(script,*args):
    command = shlex.join(['python3','-B','-',*args])
    subprocess.run(['ssh','-T','-o','BatchMode=yes','--',ssh_host(),command],
                   input=(ROOT/'tools'/script).read_bytes(),check=True)


def timeline(marks,phases,buttons,duration,*,edit=False):
    # Align OBS chapters with visible cuts. Within gameplay use the measured
    # presentation times, including the four forced camera samples.
    first = marks['microsoft']-(phases[1][0]['capture']-phases[0][0]['capture'])
    clock = [[-737/60,first],[-384/60,marks['microsoft']],[300/60,marks[0]],
             [463/60,marks[1]],[630/60,marks[2]],[710/60,marks[11]],[830/60,marks[12]]]
    if edit:
        # OBS f4b3c5228738 starts the prison score at 1575. Keep the short
        # Dreamcast loading screen and the PC blackout in their own intervals.
        # A video edit can hold a frame far below browser playback rates.
        first_shot,last_shot=phases[3][0],phases[3][-1]
        if first_shot['t']!=0 or last_shot['t']!=1642:
            raise ValueError('Missing Dreamcast cutscene endpoints')
        end=marks['opening']+last_shot['capture']-first_shot['capture']
        clock.extend([[1158/60,marks[13]],[1575/60,marks['opening']],[4859/60,round(end,6)]])
    else:
        # Published browser reviews are immutable, including their clock.
        clock.append([1567/60,marks['opening']])
    menu_offset = marks[1]-buttons[0]['capture']
    choices = [[round(b['capture']+menu_offset,6),'A' if b['command']%10==1 else 'DOWN']
               for b in buttons]
    start = phases[4][0]['capture']
    for row in phases[4]:
        t = row['t']
        if t%120==0 or t in CAMERA or t in (514,522,524,2064):
            media = marks['gameplay']+row['capture']-start
            clock.append([(4985+2*t)/60,round(min(duration,media+1/60),6)])
    if any(x>=xx or y>=yy for (x,y),(xx,yy) in zip(clock,clock[1:])):
        raise ValueError('Out of order replay clock')
    return clock,choices


def recording(log,phases):
    report, = [json.loads(r[10:]) for r in log.splitlines() if r.startswith('ENG_MOVIE ')]
    # Compare every recorder sample, including the forced camera frames.
    expected = [[row['p'],row['t'],row['capture']] for phase in phases for row in phase
                if row['t']%60==0 or row['p']==5 and (row['t'] in CAMERA or row['t']==2064)]
    if report['port']!='dc' or report['clock']!=expected:
        raise ValueError('Recording and replay log differ')
    return report


def edit_clock(path):
    """Return OBS seconds and zero-based decoded Flycast seconds without changing a review."""
    log=read_log(path)
    phases,buttons,_=verify(log)
    raw,_=archived(recording(log,phases)['file'])
    marks,duration,_=picture_times(raw,phases)
    # dc_sync.py keeps each encoded frame and moves the first one to zero.
    # Use integer frame indices to avoid rounding the MP4 B-frame delay twice.
    normalized={key:round(round((stamp-marks['videoStart'])*30)/30,6) for key,stamp in marks.items()}
    return timeline(normalized,phases,buttons,duration,edit=True)[0]


def check(path,work,prepare=False,publish=False):
    log = read_log(path)
    phases,buttons,stats = verify(log)
    print(json.dumps(stats),flush=True)
    if 'ENG_MOVIE ' not in log and not (prepare or publish):
        return
    report = recording(log,phases)
    raw,digest = archived(report['file'])
    marks,duration,samples,delays,offsets = measure(raw,phases,work)
    print('DC_AUDIO first sample',samples,'relative to video frame zero',flush=True)
    if prepare:
        remote('dc_sync.py',json.dumps(report),digest,str(samples))
        return
    report = dict(report,file=Path(report['file']).stem+f'-sync{samples}.mp4',
                  rawSha256=digest,audioStartSamples=samples)
    video,review_sha = archived(report['file'])
    marks,duration,_,delays,offsets = measure(video,phases,work)
    if max(map(abs,delays))>45:
        raise ValueError('Flycast audio exceeds one frame plus capture jitter')
    clock,choices = timeline(marks,phases,buttons,duration)
    stats['menu']['buttons'] = choices
    metrics = dict(**stats,sha256=review_sha,rawSha256=digest,duration=duration,
        clock=clock,studios='obs/20261216-145049Z-obs-pc-fd6bc7fb1dd6.mp4',audio=True,
        audioOffsetMs=delays,referenceTake='09d4b41306a9',vram=8,aica=2,
        presented=stats['gameplay']['presented'])
    print('DC_REVIEW',review_sha,'prison sync (ms)',delays,'camera',
          [point for point in clock if round(point[0]*60) in (7177,7327,7423)],flush=True)
    if publish:
        remote('publish_replay.py','--publish','dc',json.dumps(report),json.dumps(metrics))
    return metrics


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('log',type=Path)
    cli.add_argument('--work',type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--prepare',action='store_true')
    mode.add_argument('--publish',action='store_true')
    mode.add_argument('--edit-clock',action='store_true',help='Print JSON pairs of OBS and Flycast seconds for offline edits')
    args = cli.parse_args()
    if args.edit_clock:
        print(json.dumps(edit_clock(args.log)))
    elif args.work is None:
        cli.error('--work is required for audio verification')
    else:
        check(args.log,args.work,args.prepare,args.publish)
