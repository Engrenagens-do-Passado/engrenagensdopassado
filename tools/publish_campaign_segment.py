"""Index a verified, archived port preview on the continuous campaign timeline."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys


def opening_points(menu, duration, ticks, rate):
    # In the PC capture f4b3c5228738 the soundtrack begins at 26.25 s
    # (matched against the original PC music and voices). The image fades
    # to black around frame 4861. Control starts later, at frame 4985.
    # Do not stretch the whole movie to cover the black transition.
    shots = menu.get('shots')
    if shots is None:
        return [[4985/60,duration]]  # earlier takes have no per-shot telemetry
    if (ticks, rate) != (1643, 30) or len(shots) != (ticks+rate-1)//rate:
        raise ValueError('Missing N64 opening timing samples')
    origin = 1575/60
    points = []
    previous = menu['times'][-1]
    for i,(tick, seconds) in enumerate(shots):
        if not i*rate <= tick < i*rate+3 or not previous < seconds < duration:
            raise ValueError('Invalid N64 opening clock')
        points.append([origin+tick/rate,seconds])
        previous = seconds
    if abs((duration-previous)-(ticks-shots[-1][0])/rate) > .35:
        raise ValueError('Unexpected end of N64 opening')
    return points + [[origin+ticks/rate,duration]]


def gameplay_points(game, duration):
    """Anchor the actual N64 frames to the control log and omit the encoder tail."""
    shots = game['shots']
    ticks = game['ticks']
    # The 2064-tick recording has a final interval of 24 ticks. Preserve
    # the original camera checkpoint and its 1260-tick clock as well.
    if (ticks not in (1260,2064) or game['presented']+game['dropped']!=ticks or
            len(shots)!=(ticks+29)//30+1 or shots[-1][0]!=ticks or
            any(not 0<=t-30*i<=3 for i,(t,_) in enumerate(shots[:-1])) or
            abs(shots[0][1]-game['transition']-124/60)>.45 or
            not -.06 <= duration-shots[-1][1] <= .5):
        raise ValueError('Missing N64 gameplay recording boundaries')
    points = []
    for tick,stamp in shots:
        x = (4985+tick*2)/60
        if points and (stamp<=points[-1][1] or abs((stamp-points[-1][1])-(x-points[-1][0]))>.35):
            raise ValueError('Unexpected gameplay clock jump')
        points.append([x, min(duration,stamp)])
    return points


def publish(group, report):
    if not re.fullmatch('[a-z0-9]+', group):
        raise ValueError('Invalid archive group')
    root = Path.home()/'dev/helprojs/engrenagens/footage'
    data = Path.home()/'dev/helworks/builds/helengine-ps1/engrenagens/comparador/data'
    segment = report['segment']
    run = report['run']
    if run['presented']+run['dropped'] != report['ticks'] or run['segment'] != segment:
        raise ValueError('Incomplete segment')
    if not re.fullmatch(r'[a-z0-9]+-\d{19}\.mp4', report['video']):
        raise ValueError('Unknown capture')
    key, = (root/group).glob('*Z-'+group+'-'+Path(report['video']).stem+'-????????????.mp4')
    digest = sha256(key.read_bytes()).hexdigest()
    if not key.stem.endswith(digest[:12]):
        raise ValueError('Capture digest mismatch')
    streams = json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json',
        '-show_entries','stream=duration,codec_type,codec_name,width,height',str(key)]))['streams']
    by_type = {s['codec_type']:s for s in streams}
    duration = float(by_type['video']['duration'])
    if (by_type['video']['codec_name'] != 'h264' or by_type['video']['width'] < 320
            or abs(duration-float(by_type['audio']['duration'])) > .25
            or duration < .90*report['ticks']/report['hz']):
        raise ValueError('Incomplete stream')
    reference = json.loads((data/'door.json').read_text())['video']
    if not reference.endswith('-f4b3c5228738.mp4'):
        raise ValueError('Unexpected campaign reference')
    first, end = report['referenceFrames']
    clock = [[first/60,0],[end/60,duration]]
    if 'menu' in report:
        times = report['menu']['times']
        if (group!='n64' or segment!='opening' or (first,end)!=(1567,4985)
                or len(times)!=6 or times[0]<=0 or times[-1]>=duration
                or any(a>=b for a,b in zip(times,times[1:]))):
            raise ValueError('Incomplete N64 menu recording')
        # Original PC title, campaign, single player, difficulty, loading, prison.
        clock = [[463/60,0]] + [[frame/60,seconds] for frame,seconds in
                 zip((630,710,830,1158,1567),times[1:])]
        game = report.get('gameplay')
        points = opening_points(report['menu'], game['transition'] if game else duration,
                                report['ticks'], report['hz'])
        if 'shots' in report['menu']:
            # The first measured pose follows loading. Keep the eight PC
            # frames between the loading edge and the first sound at 1x.
            clock[-1][1] = points[0][1] - 8/60
            if clock[-1][1] <= clock[-2][1]:
                raise ValueError('N64 loading transition out of order')
        clock += points
        if game:
            clock += gameplay_points(game,duration)
    if segment == 'studios':
        if (not report['video'].startswith('studios-') or (first,end)!=(612,1500)
                or not 0 < report['second'] < duration or run['ticks']!=355):
            raise ValueError('Missing studio transition')
        reference = 'obs/20261216-145049Z-obs-pc-fd6bc7fb1dd6.mp4'
        if not (root/reference).is_file():
            raise ValueError('Missing studio reference')
        # Gopher64 may show a black window while it compiles the first video
        # shaders. Align the first hardware label without trimming the archive.
        probe = subprocess.run(['ffmpeg','-nostdin','-nostats','-i',str(key),'-t','3','-an',
            '-vf','crop=iw:ih/12:0:0,blackdetect=d=0.03:pix_th=0.08:pic_th=0.99',
            '-f','null','-'],stderr=subprocess.PIPE,text=True,check=True)
        black = re.search(r'black_start:0 black_end:([\d.]+)',probe.stderr)
        if black:
            clock[0][1] = float(black[1])
        if not 0 <= clock[0][1] < report['second'] or report['second']-clock[0][1] < 5:
            raise ValueError('Missing Epic Games footage')
        clock.insert(1,[965/60,report['second']])
    item = dict(kind='campaign', key=key.relative_to(root).as_posix(), emulator=report['emulator'],
                ram=run['ramBytes']//1048576, cpu=report['cpu'], clock=clock,
                reference=reference, until=segment, segment=segment, preview=True, ticks=run['ticks'],
                presented=run['presented'], dropped=run['dropped'], sha256=digest)
    if 'memory' in run:
        item['streaming'] = dict(memory=run['memory'])
    if 'menu' in report:
        item['menu'] = report['menu']
    if 'gameplay' in report:
        game = report['gameplay']
        item.update(until='o retorno da câmera', segment='campaign', preview=False,
                    gameplay={k:v for k,v in game.items() if k!='shots'})
    path = data/('metrics-'+digest[:12]+'.json')
    if path.exists():
        if json.loads(path.read_text()) != item:
            raise ValueError('Campaign recording already indexed with different metadata')
    else:
        with path.open('x',encoding='ascii') as f:
            json.dump(item, f)
    print(json.dumps(item))


if __name__=='__main__':
    if sys.argv[1]=='--remote':
        import shlex
        _, _, host, group, manifest = sys.argv
        report = json.loads(Path(manifest).read_text(encoding='utf8'))
        # Only send publishing metadata. The archive keeps the complete log locally.
        report = {k:report[k] for k in ('segment','run','ticks','hz','video','referenceFrames','menu',
                  'emulator','cpu','second','gameplay') if k in report}
        command = shlex.join(['python3','-B','-',group,json.dumps(report)])
        subprocess.run(['ssh','-T','-o','BatchMode=yes','--',host,command],
                       input=Path(__file__).read_bytes(),check=True)
    else:
        publish(sys.argv[1], json.loads(sys.argv[2]))
