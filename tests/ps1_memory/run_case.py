"""Linux side of the non-recording hall verification. Receives only stdin."""
from pathlib import Path
import argparse
import os
import re
import subprocess
import sys

import gears
import hall_stream


def run(kind, passes, clock=1):
    flags = dict(menu=False, marcus=True, obs=True, steps=True, hall=kind != 'full')
    layers = sys.stdin.buffer.read(gears.payload_size(**flags)+1)
    template = Path('helengine_ps1.ps-exe').read_bytes()
    env = dict(os.environ, ENG_CLOCK=str(clock))
    disc = None
    fds = ()
    if kind in ('raw', 'stream'):
        exe, image = hall_stream.build(template, layers, compress=kind == 'stream')
        disc = hall_stream.mount(image)
        fds = (disc.fileno(),)
        env['ENG_DISC'] = f'/proc/self/fd/{disc.fileno()}'
    else:
        exe = gears.session_image(template, layers, **flags)
    if layers[gears.TILE_BYTES+(0 if flags['hall'] else gears.MARCUS_BYTES)+16] != 7:
        raise ValueError('Expected direct entry')
    try:
        for i in range(1, passes+1):
            log = Path(f'{kind}-{clock}-{i}.log')
            with log.open('wb') as output:
                result = subprocess.run(['../oxide32'], input=exe, env=env, pass_fds=fds,
                                        stdout=output, stderr=subprocess.STDOUT, timeout=360)
            text = log.read_text(errors='replace')
            print(text[-320:], flush=True)
            result.check_returncode()
            required = [f'ENG_CLOCK multiplier={clock}', 'ENG_BUS banks=16 dma_mib=8 cpu_only_mib=24 otc=ok',
                        'ENG_DEV32 ram_banks=16', 'HALL_DONE', 'ENG_GEARS ready=1']
            if disc:
                required.append('ENG_STREAM ok=1 pages=31')
            if any(x not in text for x in required) or 'invalid frame' in text or 'Abort at' in text:
                raise RuntimeError('Invalid result or missing initialization')
            if not re.search(r'ENG_TOUR end hud=1 peak=\d+ dropped=0', text) or \
                    not re.search(r'HALL_DONE .* samples=450560 dropped=0', text):
                raise RuntimeError('Dropped geometry, incomplete sound or missed sector')
    finally:
        if disc:
            disc.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=('raw', 'stream', 'hall', 'full'))
    parser.add_argument('passes', type=int, choices=range(1, 6))
    parser.add_argument('clock', type=int, choices=(1, 8), nargs='?', default=1)
    args = parser.parse_args()
    run(args.kind, args.passes, args.clock)
