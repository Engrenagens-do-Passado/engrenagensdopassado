"""Linux only. Retimestamp the two captured streams, keeping every packet intact."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def synchronize(report, digest, samples):
    if report['port']!='dc' or not re.fullmatch(r'campaign-\d{19}\.mp4',report['file']) or abs(samples)>24000:
        raise ValueError('Invalid Flycast recording or clock correction')
    root = Path.home()/'dev/helworks/builds/helengine-dc/engrenagens'
    lock = os.open(root,os.O_RDONLY)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX)
        src = root/report['file']
        if (hashlib.sha256(src.read_bytes()).hexdigest()!=digest or
                json.loads(src.with_suffix('.json').read_text())!=report):
            raise ValueError('Flycast source or markers changed')
        dst = root/(src.stem+f'-sync{samples}.mp4')
        manifest = dst.with_suffix('.json')
        synced = dict(report,file=dst.name,rawSha256=digest,audioStartSamples=samples)
        if manifest.exists():
            if json.loads(manifest.read_text())!=synced:
                raise ValueError('Conflicting Flycast review')
        else:
            # Fragmented MP4 has a long first AAC packet and initial H.264 B-frame delay.
            # Restore 1024-sample AAC packet spacing, preserve H.264 decode order.
            subprocess.run(['ffmpeg','-nostdin','-v','error','-n','-i',src,'-map','0:v:0','-map','0:a:0',
                '-c','copy','-bsf:v','setts=pts=PTS-STARTPTS:dts=DTS-STARTPTS',
                '-bsf:a',f'setts=pts=N*1024+{samples}:dts=N*1024+{samples}:duration=1024',
                '-movflags','+faststart',dst],check=True)
        def packets(path):
            return subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',path,
                '-map','0','-c','copy','-f','streamhash','-hash','sha256','-'])
        before = packets(src)
        if len(before.splitlines())!=2 or packets(dst)!=before:
            raise ValueError('Review changed the encoded media')
        if not manifest.exists():
            with manifest.open('x') as output:
                json.dump(synced,output)
        print('ENG_DC_SYNC',dst.name,hashlib.sha256(dst.read_bytes()).hexdigest(),samples)
    finally:
        os.close(lock)


if __name__=='__main__':
    synchronize(json.loads(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
