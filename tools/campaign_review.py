"""Index a DuckStation studio intro or uninterrupted menu-to-door recording after archiving."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys


def anchors(log, duration):
    def time(marker):
        found=re.findall(r'\[ *([\d.]+)\][^\n]*?'+re.escape(marker),log)
        if len(found)!=1:
            raise ValueError('Expected one '+marker)
        return float(found[0])
    # Use one session only. The PC and console keep their own menu/loading times.
    start=time('MediaCapture: Starting encoder thread.')
    if time('ENG_MENU page=1 ')>start or time('ENG_OBS end hud=')<=start:
        raise ValueError('Capture did not start at the main menu')
    if ('ticks=2064 hash=3346998816 dropped=0' not in log or
        'task=1 open=1' not in log or 'ENG_CAMPAIGN error=' in log):
        raise ValueError('Campaign verification failed')
    points=[[463/60,0]]
    for frame,marker in [(630,'ENG_MENU page=2 '),(710,'ENG_MENU page=11 '),
                         (830,'ENG_MENU page=12 '),(1158,'ENG_MENU page=13 '),
                         (1567,'ENG_STEPS start'),(4985,'ENG_STEPS handoff tick=1643')]:
        points.append([frame/60,round(time(marker)-start,4)])
    # The encoder flush and the post-replay marker remain in the archive.
    finish=round(time('ENG_OBS end hud=')-start,4)
    points.append([9113/60,finish])
    if duration<finish-.1:
        raise ValueError('Capture ends before gameplay')
    if any(a>=b or x>=y for (a,x),(b,y) in zip(points,points[1:])):
        raise ValueError('Campaign timeline must increase continuously')
    return points


def panel_frames(data):
    """Check the cyan stripe, label, dark gap and FPS digits in each 320x240 scanout."""
    size = 106*16
    if not data or len(data)%size:
        raise ValueError('Missing or truncated studio frames')
    for k in range(0,len(data),size):
        stripe = data[k+106*2+1:k+106*14+1:106]
        gap = data[k+106*8+34:k+106*8+60]
        label = data[k+106*6+8:k+106*6+26]
        digits = sum(v>110 for y in range(5,14)
                     for v in data[k+106*y+68:k+106*y+100])
        if min(stripe)<95 or max(gap)>74 or max(label)<105 or digits<21:
            raise ValueError(f'Missing FPS panel at studio frame {k//size}')
    return len(data)//size


def check_panel(video):
    data=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(video),'-an',
        '-vf','scale=320:240:flags=area,format=gray,crop=106:16:12:8',
        '-f','rawvideo','-'])
    return panel_frames(data)


def studio_anchors(log, duration):
    def events(pattern):
        return [float(v) for v in re.findall(r'\[ *([\d.]+)\][^\n]*?'+pattern,log)]
    start, = events(r'MediaCapture: Starting encoder thread\.')
    epic, microsoft = events(r'HVID_PLAY 320x240 fps=15/1 frame=0 ')
    menu, = events(r'ENG_MENU page=1 ')
    if not start<=epic<microsoft<menu<=start+duration+.05:
        raise ValueError('Studio capture does not cover frame zero through the title')
    for i, count in enumerate((90,132)):
        match = events(fr'ENG_CAMPAIGN film={i} .* displayed={count} dropped=0 underruns=0')
        if len(match)!=1 or not (epic,microsoft)[i]<match[0]<(microsoft,menu)[i]:
            raise ValueError('Incomplete film or audio')
        if len(events(fr'ENG_FILM_PANEL film={i} fps10=[1-9]\d*'))!=1:
            raise ValueError('Missing PS1 frame metrics during studio playback')
    return [[f/60,round(t-start,4)] for f,t in ((612,epic),(965,microsoft),(1812,menu))]


def publish(session, studios=False):
    build=Path.home()/'dev/helworks/builds/helengine-ps1/engrenagens'
    archive=Path.home()/'dev/helprojs/engrenagens/footage'
    prefix = '' if studios else 'continuous-'
    if not re.fullmatch(prefix+r'(?:retail-)?campaign-\d{8}-\d{6}-\d{3}',session):
        raise ValueError('Unexpected session')
    base=build/'menu'/session
    log=(base/'emulator.log').read_text(errors='replace')
    video=base/'review.mp4'
    digest=sha256(video.read_bytes()).hexdigest()
    match=list((archive/'menu').glob('*Z-menu-'+session+'-*-review-'+digest[:12]+'.mp4'))
    if len(match)!=1 or sha256(match[0].read_bytes()).hexdigest()!=digest:
        raise ValueError('Archive the original take before publishing')
    info=subprocess.check_output(['ffprobe','-v','error','-show_entries',
        'stream=duration,codec_type','-of','json',str(video)])
    tracks={s['codec_type']:float(s['duration']) for s in json.loads(info)['streams']}
    if abs(tracks['video']-tracks['audio'])>.15 or tracks['video']<(19 if studios else 120):
        raise ValueError('Incomplete audio or video')
    key=match[0].relative_to(archive).as_posix()
    data=build/'comparador/data'
    reference=json.loads((data/'door.json').read_text())['video']
    if not reference.endswith('-f4b3c5228738.mp4'):
        raise ValueError('Different reference recording')
    retail='ENG_RETAIL ram_bytes=2097152 ' in log
    if retail!=('retail-campaign-' in session) or (retail and
            any(flag in log for flag in ('8MB RAM is enabled', 'CPU clock speed is set to'))):
        raise ValueError('Mismatched hardware profile')
    item=dict(kind='campaign',key=key,emulator='duckstation',ram=2 if retail else 8,
              cpu=800 if 'CPU clock speed is set to 800%' in log else 100)
    if studios:
        item.update(clock=studio_anchors(log,tracks['video']),segment='studios',
                    reference='obs/20261216-145049Z-obs-pc-fd6bc7fb1dd6.mp4',
                    presented=222,ticks=222,preview=True,until='o menu',panelFrames=check_panel(video))
    else:
        item.update(clock=anchors(log,tracks['video']),reference=reference,until='a porta emperrada')
    if re.search(r'ENG_INTEREST [^\r\n]* rendered=0\b',log):
        item['cameraTrace']=True
    proof=base/'streaming.json'
    if proof.is_file():
        report=json.loads(proof.read_text())
        if report['disc']!=json.loads((base/'disc.json').read_text())['discSha256']:
            raise ValueError('Memory report belongs to another session')
        item['streaming']=report['streaming']
    sidecar=data/('metrics-'+digest[:12]+'.json')
    if sidecar.exists():
        previous=json.loads(sidecar.read_text())
        if previous.get('key')!=key or previous.get('kind')!='campaign':
            raise ValueError('Existing campaign metadata differs')
    sidecar.write_text(json.dumps(item),encoding='ascii')
    print(json.dumps(item))


if __name__=='__main__':
    publish(sys.argv[1], '--studios' in sys.argv[2:])
