"""Validate the guest verdict and publish an archived Dreamcast or GameCube campaign."""
import json
from pathlib import Path
import subprocess
import sys


def publish(key,report,scanout=None):
    import hashlib
    import re
    port,group,emulator,ram={'n64':('n64','n64','gopher64',4),'gc':('gc','gamecube','dolphin',24),'dc':('dc','dc','flycast',16)}[key]
    pattern = r'campaign-\d{19}-sync\d+\.mp4' if key=='dc' and scanout is not None else r'campaign-\d{19}\.mp4'
    if report['port']!=port or not re.fullmatch(pattern,report['file']):
        raise ValueError('Unexpected campaign capture')
    root=Path.home()/'dev/helprojs/engrenagens/footage'
    source=Path.home()/f'dev/helworks/builds/helengine-{port}/engrenagens'/report['file']
    if json.loads(source.with_suffix('.json').read_text())!=report:
        raise ValueError('Capture markers changed')
    video,=(root/group).glob('*Z-'+group+'-'+source.stem+'-????????????.mp4')
    digest=hashlib.sha256(video.read_bytes()).hexdigest()
    if not video.stem.endswith(digest[:12]) or digest!=hashlib.sha256(source.read_bytes()).hexdigest():
        raise ValueError('Invalid campaign archive')
    probe=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','stream=codec_name,width,height,duration','-of','json',str(video)])
    track,=json.loads(probe)['streams']
    duration=float(track['duration'])
    if (track['codec_name'],track['width'],track['height'])!=('h264',640,480):
        raise ValueError('Unexpected campaign format')
    marks=report['clock']
    expected=[463,630,710,830]+[1567+3418*i//1643 for i in range(0,1643,120)]
    expected+=[4985+2*i for i in range(0,2064,120)]+[9113]
    if scanout is not None and key=='dc':
        if digest!=scanout['sha256'] or duration!=scanout['duration'] or not scanout['audio']:
            raise ValueError('Flycast measurements do not match the archived capture')
        if marks[-1][:2]!=[5,2064] or abs(duration-marks[-1][2])>.25:
            raise ValueError('Incomplete Flycast capture')
        marks=[[round(x*60),y] for x,y in scanout['clock']]
        expected=[x for x,_ in marks]
        if expected[:3]!=[-737,-384,300] or expected[-1]!=9113 or not {7177,7327,7401,7423}.issubset(expected):
            raise ValueError('Incomplete Dreamcast campaign')
        if any(a>=b for a,b in zip(expected,expected[1:])):
            raise ValueError('Out-of-order Dreamcast markers')
    elif scanout is not None:
        if key!='gc' or digest!=scanout['sha256'] or duration!=scanout['duration']:
            raise ValueError('Scanout measurements do not match the archived Dolphin capture')
        expected=[round(x*60) for x,_ in scanout['clock']]
        if expected[:3]!=[-737,-384,300] or expected[-1]!=9113 or not scanout['audio']:
            raise ValueError('Incomplete GameCube campaign')
    elif marks[0][1]!=0:
        raise ValueError('Unexpected replay origin')
    if [x for x,y in marks]!=expected:
        raise ValueError('Missing or unexpected timing marker')
    if key=='gc' and scanout is not None:
        # Use the last visible frame for the post-roll check, not SSH log arrival.
        tail_ok=0<=duration-scanout['clock'][-1][1]<1.25
        if not scanout.get('audioOffsetsMs') or max(map(abs,scanout['audioOffsetsMs']))>100:
            raise ValueError('Missing or invalid GameCube audio measurements')
    else:
        tail_ok=abs(duration-marks[-1][1])<=.75
    if any(t>=u for (_,t),(_,u) in zip(marks,marks[1:])) or not tail_ok:
        raise ValueError(f'Unexpected video timing {duration} vs {marks[-1]}')
    clock=[[x/60,round(y*duration/marks[-1][1],5)] for x,y in marks]
    data=Path.home()/'dev/helworks/builds/helengine-ps1/engrenagens/comparador/data'
    ref=json.loads((data/'door.json').read_text())['video']
    if not ref.endswith('-f4b3c5228738.mp4'):
        raise ValueError('Campaign reference changed')
    metrics=dict(kind='campaign',key=video.relative_to(root).as_posix(),emulator=emulator,
                 cpu=100,ram=ram,reference=ref,clock=clock,until='a porta emperrada',
                 ticks=2064,presented=2064,preview=True,audio=False)
    if scanout is not None:
        metrics.update(scanout,preview=False)
        clock=metrics['clock']
    dst=data/f'metrics-{digest[:12]}.json'
    if dst.exists():
        if json.loads(dst.read_text())!=metrics:raise ValueError('Conflicting campaign metadata')
    else:
        with dst.open('x',encoding='ascii') as output:json.dump(metrics,output)
    print('ENG_PUBLISHED',metrics['key'],duration,len(clock))


def from_log(platform,path):
    import shlex
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
    from campaign_replay import verify
    from review_host import ssh_host
    raw=Path(path).read_bytes()
    text=raw.decode('utf16' if raw.startswith(b'\xff\xfe') else 'utf-8-sig')
    verify(text)
    report,=[json.loads(line[10:]) for line in text.splitlines() if line.startswith('ENG_MOVIE ')]
    command=shlex.join(['python3','-B','-','--publish',platform,json.dumps(report)])
    subprocess.run(['ssh','-T','-o','BatchMode=yes','--',ssh_host(),command],
                   input=Path(__file__).read_bytes(),check=True)


if __name__=='__main__':
    if sys.argv[1]=='--publish':publish(sys.argv[2],json.loads(sys.argv[3]),json.loads(sys.argv[4]) if len(sys.argv)>4 else None)
    else:from_log(sys.argv[1],sys.argv[2])
