"""Match the actual VI output and ASND track to the log of one archived Dolphin campaign."""
from hashlib import sha256
import json
from pathlib import Path
import re
import shlex
import statistics
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'native'), 'C:/dev/helworks/builds/helengine-ps1/engrenagens/ue3-audit/deps']

PS1 = '09d4b41306a96e5ddf55ee5ac087c4b5f3aebb24873a3b52190b10c7d583f077'
STUDIOS = 'obs/20261216-145049Z-obs-pc-fd6bc7fb1dd6.mp4'


def expected_frames():
    steps = set(range(0,2064,120)) | {1096,1171,1208,1219}
    return ([-737,-384,300,463,630,710,830,1158] +
            [1575+2*n for n in range(0,1643,120)] + [4985+2*n for n in sorted(steps)] + [9113])


def stripe(video):
    """Locate a two-field color transition on the panel edge, ignoring pre-roll."""
    import numpy as np
    data = subprocess.check_output(['ffmpeg','-v','error','-i',str(video),'-an','-vf',
        'crop=4:20:30:6','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
    colors = np.frombuffer(data,'u1').reshape(-1,80,3).mean(axis=1)
    delta = colors[:,2]-colors[:,0]
    transitions = []
    sign = 1
    for i in range(1,len(delta)):
        if delta[i]*sign>35 and delta[i-1]*sign>35:
            transitions.append((i-1)/60)
            sign *= -1
    return transitions


def timing(report, fields):
    marks = report['clock']
    if [f for f,_ in marks]!=expected_frames() or len(fields)!=len(marks):
        raise ValueError(f'Expected {len(expected_frames())} scanout markers, got {len(fields)}')
    delay = [stamp-t for stamp,(_,t) in zip(fields,marks,strict=True)]
    baseline = statistics.median(delay)
    jitter = max(abs(d-baseline) for d in delay)
    if jitter>.25 or any(a>=b for a,b in zip(fields,fields[1:])):
        raise ValueError(f'Log and scanout markers disagree by {jitter:.3f} s')
    return [[f/60,round(stamp,6)] for (f,_),stamp in zip(marks,fields,strict=True)],round(jitter,4)


def check_tracks(video_end, audio_end, last):
    # The X11 and Pulse queues drain independently after the final door marker.
    # Require full coverage on both tracks and retain the recorder's mux bound.
    if abs(video_end-audio_end)>.5 or not all(0<=end-last<1.25 for end in (video_end,audio_end)):
        raise ValueError(f'Invalid recording tail: video={video_end}, audio={audio_end}, marker={last}')


def measure_audio(video, fields):
    """Compare the recorded mix with the PCM supplied to ASND, through the door."""
    import numpy as np
    import check_steps_audio as audio
    from gc_campaign import sound
    track = audio.channel(video)
    source = np.frombuffer(next(sound()),'>i2').astype(float)[::2]/32768
    frames = expected_frames()[8:]
    seconds = [(f-1575)/60 if f<4985 else 1643/30+(f-4985)/60 for f in frames]
    offsets = []
    for t in (3,14,20,29,41,48,52,55,61,67,77,80,94,114,118):
        shown = np.interp(t,seconds,[fields[f] for f in frames])
        at,_ = audio.match(track,source[t*audio.HZ:],shown,np.arange(.996,1.004,.00025))
        offsets.append(round(1000*(at-shown)))
    if max(map(abs,offsets))>100:
        raise ValueError(f'Audio and display differ by over 100 ms: {offsets}')
    return offsets


def review(path):
    import numpy as np
    from gc_campaign import verify
    raw = path.read_bytes()
    log = raw.decode('utf-16' if raw.startswith(b'\xff\xfe') else 'utf-8-sig')
    memory = verify(log)
    report, = [json.loads(s[10:]) for s in log.splitlines() if s.startswith('ENG_MOVIE {')]
    if report['port']!='gc' or not re.fullmatch(r'campaign-\d{19}\.mp4',report['file']):
        raise ValueError('Unexpected recording name')
    if [int(f) for f in re.findall(r'ENG_CLIP frame=(-?\d+)',log)]!=expected_frames():
        raise ValueError('Missing or duplicated game clock marker')
    root = ROOT/'footage'
    video, = (root/'gamecube').glob('*Z-gamecube-'+Path(report['file']).stem+'-????????????.mp4')
    digest = sha256(video.read_bytes()).hexdigest()
    ps1, = (root/'menu').glob('*-'+PS1[:12]+'.mp4')
    if sha256(ps1.read_bytes()).hexdigest()!=PS1 or not video.stem.endswith(digest[:12]):
        raise ValueError('Reference or Dolphin archive hash mismatch')
    tracks = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',video]))['streams']
    v,a = sorted(tracks,key=lambda s:s['codec_type'],reverse=True)
    if (v['codec_name'],v['width'],v['height'],v['avg_frame_rate'],a['codec_name'])!=('h264',640,480,'60/1','aac'):
        raise ValueError('Expected 640x480/60 H.264 and AAC')
    duration = float(v['duration'])
    av = abs(duration-float(a['duration']))
    clock,jitter = timing(report,stripe(video))
    fields = {round(f*60):s for f,s in clock}
    check_tracks(duration,float(a['duration']),fields[9113])
    offsets = measure_audio(video,fields)
    audio = np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',video,'-vn',
                          '-ar','8000','-ac','1','-f','f32le','pipe:1']),'<f4')
    for start,end in [(-737,-384),(-384,300),(300,1158),(1575,4985),(4985,9113)]:
        peak = np.max(np.abs(audio[round(fields[start]*8000):round(fields[end]*8000)]))
        if not .003<=peak<=1.5:
            raise ValueError(f'Invalid audio at frame {start} ({peak})')
    steps = re.findall(r'ENG_MENU_CMD tick=(\d+) key=(\w+)',log)
    if steps!=[('60','A'),('138','A'),('178','A'),('238','A'),('358','DOWN'),('408','A')]:
        raise ValueError('Unexpected menu commands')
    # Convert commands with the measured page anchors. The first A and last A change page immediately.
    times = [fields[463],fields[630]-.2,fields[710]-.2,fields[830]-.2,fields[1158]-50/30,fields[1158]]
    buttons = [[round(t,5),key] for t,(_,key) in zip(times,steps,strict=True)]
    worst, = re.findall(r'ENG_AUDIO worst_ms=(\d+)',log)
    if int(worst)>50:
        raise ValueError('Audio drift exceeds one tick plus one VI interval')
    fps = [int(n)/10 for n in re.findall(r'ENG_STATS phase=4 fps10=(\d+)',log)]
    stats = dict(sha256=digest,ps1=PS1,clock=clock,studios=STUDIOS,menu=dict(buttons=buttons),
                 memory=memory,audio=True,avSeconds=round(av,5),duration=duration,markerJitter=jitter,
                 fps=statistics.median(fps),fpsRange=[min(fps),max(fps)],dropped=0,worstAudioMs=int(worst),
                 audioOffsetsMs=offsets,captureFps=round(2064/(fields[9113]-fields[4985]),3))
    print(video.name, json.dumps({k:v for k,v in stats.items() if k not in ('clock','menu')}))
    print('Anchors',[(f,fields[f]) for f in (-737,-384,300,463,830,1575,4985,7177,7327,7423,9113)])
    return report,stats


if __name__=='__main__':
    from review_host import ssh_host
    report,stats=review(Path(sys.argv[1]))
    if '--publish' in sys.argv:
        command = shlex.join(['python3','-B','-','--publish','gc',json.dumps(report),json.dumps(stats)])
        subprocess.run(['ssh','-T','-o','BatchMode=yes','--',ssh_host(),command],
                       input=(ROOT/'tools/publish_replay.py').read_bytes(),check=True)
