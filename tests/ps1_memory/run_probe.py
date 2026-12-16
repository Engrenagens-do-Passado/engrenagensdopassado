"""Run only the memory diagnostic in its private Linux directory."""
import os
from pathlib import Path
import subprocess
import sys

if __name__ == '__main__':
    exe = Path('helengine_ps1.ps-exe').read_bytes()
    if not exe.startswith(b'PS-X EXE') or b'MEM_BEGIN' not in exe:
        raise ValueError('Invalid diagnostic')
    with os.fdopen(os.memfd_create('stream-probe'), 'w+b') as disc:
        while chunk := sys.stdin.buffer.read(65536):
            disc.write(chunk)
        if not disc.tell() or disc.tell() % 2352:
            raise ValueError('Incomplete disc')
        disc.seek(0)
        fd = disc.fileno()
        env = dict(os.environ, ENG_CLOCK='1', ENG_BENCH='1', ENG_DISC=f'/proc/self/fd/{fd}')
        result = subprocess.run(['../oxide32'], input=exe, env=env, pass_fds=(fd,),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=360)
    text = result.stdout.decode(errors='replace')
    print(text, flush=True)
    result.check_returncode()
    if not all(x in text for x in ('ENG_CLOCK multiplier=1','MEM_END cases=', 'BENCH_DONE')) or \
            'dropped=0' not in text or 'MEM_FAIL' in text:
        raise RuntimeError('Incomplete diagnostic or missed sectors')
