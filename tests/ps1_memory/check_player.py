"""Exercise the normal scanout runner with video and PCM discarded, never recorded."""
from contextlib import ExitStack
import os
from pathlib import Path
import re
import subprocess
import sys

import gears
import hall_stream

if __name__ == '__main__':
    kind = sys.argv[1]
    if kind not in ('stream', 'hall', 'campaign'):
        raise ValueError('Invalid game profile')
    flags = dict(menu=False, marcus=True, obs=True, steps=True, hall=kind != 'campaign')
    layers = sys.stdin.buffer.read(gears.payload_size(**flags)+1)
    template = Path(kind+'.exe').read_bytes()
    ticks = 600 if kind != 'campaign' else gears.HANDOFF_TICK+gears.STEPS_TICKS
    with ExitStack() as stack:
        env = dict(os.environ, ENG_CLOCK='1', ENG_TICKS=str(ticks))
        env.pop('ENG_DISC_FD', None)
        fds = []
        for key in ('ENG_FRAME_FD', 'ENG_PCM_FD'):
            handle = stack.enter_context(open(os.devnull, 'wb'))
            fds.append(handle.fileno())
            env[key] = str(handle.fileno())
        if kind == 'stream':
            image, disc = hall_stream.build(template, layers)
            handle = stack.enter_context(hall_stream.mount(disc))
            env['ENG_DISC_FD'] = str(handle.fileno())
            fds.append(handle.fileno())
        else:
            image = gears.session_image(template, layers, **flags)
        result = subprocess.run(['./oxide32'], input=image, env=env, pass_fds=tuple(fds),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=500)
    text = result.stdout.decode(errors='replace')
    print(text, flush=True)
    result.check_returncode()
    if 'ENG_GEARS ready=1' not in text or 'ENG_DEV32 ram_banks=16' not in text or 'ENG_VIDEO frames=' not in text:
        raise RuntimeError('Did not complete the run')
    if kind == 'campaign':
        if not all(x in text for x in ('ENG_AUDIO drained', 'underruns=0', 'mode=6', 'ENG_OBS end hud=1 ticks=840')):
            raise RuntimeError('Incomplete campaign')
    elif not re.search(r'ENG_TOUR end hud=1 peak=\d+ dropped=0', text):
        raise RuntimeError('Incomplete tour')
    if kind == 'stream' and ('ENG_STREAM ok=1 pages=31' not in text or 'ENG_CD dropped=0' not in text):
        raise RuntimeError('CD error')
