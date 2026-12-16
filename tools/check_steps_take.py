"""Check an archived 28-second Steps take before linking it to a platform tab."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'native'))
import review_profile
import steps_harness as case

GROUPS = {'n64':'gopher64', 'dc':'flycast', 'gamecube':'dolphin'}


def metadata(key, log, video):
    group, name = key.split('/')
    hardware = review_profile.profile(GROUPS[group])
    if not re.fullmatch(r'\d{8}-\d{6}Z-'+group+r'-steps-[0-9]+-[0-9a-f]{12}\.mp4', name):
        raise ValueError('Expected the archived steps-<session>.mp4 review copy')
    case.verify_probe(log)
    if (f'ENG_BUILD {hardware.emulator} {hardware.label}' not in log or
            f'ENG_SCENE {case.SCENE} presented=840 dropped=0' not in log):
        raise ValueError('Missing hardware or scene presentation record')
    if (video['codec_name']!='h264' or int(video['nb_read_frames'])!=840 or
            video['avg_frame_rate']!='30/1' or abs(float(video['duration'])-28)>.001):
        raise ValueError('Expected 840 H.264 frames at 30 fps')
    return dict(key=key, scene=case.SCENE, ticks=840, state=str(case.STATE), track=str(case.TRACK),
                emulator=hardware.emulator, cpu=hardware.cpu_percent, ram=hardware.ram_mib,
                label=hardware.label)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('take', type=Path)
    parser.add_argument('--log', type=Path, required=True)
    parser.add_argument('--data', type=Path, required=True, help='Comparator data directory')
    args=parser.parse_args()
    source=args.take
    h=sha256()
    with source.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
    digest=h.hexdigest()[:12]
    if not source.stem.endswith('-'+digest):
        raise ValueError('Archive SHA-256 mismatch')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-count_frames',
        '-show_entries','stream=codec_name,nb_read_frames,avg_frame_rate,duration','-of','json',str(source)]))
    report=metadata(source.parent.name+'/'+source.name,args.log.read_text(errors='replace'),info['streams'][0])
    output=args.data/f'metrics-{digest}.json'
    if output.exists():
        if json.loads(output.read_text(encoding='ascii'))!=report:
            raise ValueError('Conflicting review record')
    else:
        with output.open('x',encoding='ascii') as f:
            json.dump(report,f,separators=(',',':'))
    print(output)


if __name__=='__main__':
    main()
