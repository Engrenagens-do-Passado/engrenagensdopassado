"""Check that the empty EXE and a corrupt sector cannot enter the tour."""
from pathlib import Path
import os
import subprocess
import sys
import gears
import hall_stream


def blocked(exe, sectors=None):
    env = dict(os.environ, ENG_LOCKED='1', ENG_CLOCK='1')
    env.pop('ENG_DISC', None)
    disc = None
    fds = ()
    if sectors is not None:
        disc = hall_stream.mount(sectors)
        fds = (disc.fileno(),)
        env['ENG_DISC'] = f'/proc/self/fd/{disc.fileno()}'
    try:
        result = subprocess.run(['./oxide32'], input=exe, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, pass_fds=fds, timeout=120, env=env)
    finally:
        if disc:
            disc.close()
    text = result.stdout.decode(errors='replace')
    print(text, flush=True)
    result.check_returncode()
    expected = 'ENG_STREAM blocked=1' if sectors is not None else 'ENG_GEARS ready=0'
    if expected not in text or 'LOCKED_OK' not in text or 'ENG_HALL' in text or \
            'ENG_STATS' in text or 'Abort at' in text or 'invalid frame' in text:
        raise RuntimeError('The blocked state was not stable')


if __name__ == '__main__':
    tour = Path('hall.exe').read_bytes()
    template = Path('stream.exe').read_bytes()
    gears.check_template(tour, **dict(hall_stream.FLAGS, stream=False))
    gears.check_template(template, **hall_stream.FLAGS)
    blocked(tour)
    blocked(template)
    data = sys.stdin.buffer.read(gears.payload_size(**dict(hall_stream.FLAGS, stream=False))+1)
    exe, disc = hall_stream.build(template, data)
    # Corrupt a checksum before the first upload, then damage the last audio page.
    for index in (hall_stream.LBA*2352+24+4, (len(disc)//2352-9)*2352+24):
        damaged = bytearray(disc)
        damaged[index] ^= 1
        blocked(exe, damaged)
    print('MEM_GATES templates=2 corrupt=2 stable=1')
