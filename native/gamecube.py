"""Check the GameCube disc and supply Bastião's local tile only to a live Dolphin session."""
import argparse
from pathlib import Path
import shlex
import struct
import subprocess

import gears
from review_host import ssh_host

MARKER = b'ENG:GC:TILE:1:'
BLANK = MARKER + b'.' * 1024


def write_sounds(folder):
    import io
    import wave
    from bastiao_assets import make_atlas, sound_blocks
    folder.mkdir(parents=True, exist_ok=True)
    _, rng = make_atlas()
    for cue in range(1, 11):
        buffer = io.BytesIO()
        with wave.open(buffer, 'wb') as output:
            output.setparams((1, 2, 11025, 0, 'NONE', 'not compressed'))
            for block in sound_blocks(cue, rng):
                output.writeframesraw(struct.pack('<28h', *(max(-32768, min(32767, v)) for v in block)))
        path = folder / f'{cue}.wav'
        if not path.exists() or path.read_bytes() != buffer.getvalue():
            path.write_bytes(buffer.getvalue())


def check_disc(image):
    if image[28:32] != b'\xc2\x33\x9f\x3d':
        raise ValueError('Expected a GameCube disc')
    if image.count(MARKER) != 1 or BLANK not in image:
        raise ValueError('Expected one empty GameCube session. Rebuild with gamecube.ps1.')


def session_image(image, tile):
    check_disc(image)
    if len(tile) != gears.TILE_BYTES:
        raise ValueError('Wrong tile size')
    samples = struct.unpack('<1024H', tile)
    if any(pixel != (pixel & 31) * 1057 for pixel in samples) or not any(samples):
        raise ValueError('Invalid grayscale tile')
    # The scene string keeps its exact serialized byte count. Each sample holds five bits.
    pixels = bytes(65 + (pixel & 31) for pixel in samples)
    checksum = sum(i * pixel for i, pixel in enumerate(pixels, 1))
    return image.replace(BLANK, b'GCS1:%09d' % checksum + pixels, 1)


def launch(path, server, smoke, video=False):
    gears.require_game()
    server = ssh_host(server)
    from menu_assets import cover_tile
    template = path.read_bytes()
    image = session_image(template, cover_tile())
    return send(image, server, 'video' if video else 'smoke' if smoke else 'play')


def send(image, server, mode):
    """Pipe an ephemeral image to the private Linux launcher, preserving its verdict."""
    script = (Path(__file__).resolve().parents[1] / 'tools' / 'dolphin.py').read_bytes()
    bootstrap = f'import sys;exec(sys.stdin.buffer.read({len(script)}))'
    video = mode == 'video'
    command = ['python3', '-B', '-c', bootstrap, mode, str(len(image))]
    if video:
        from review_profile import profile
        hardware = profile('dolphin')
        print('ENG_BUILD', hardware.emulator, hardware.label, flush=True)
        command.append(hardware.filter('setsar=1'))
    if mode not in ('play','campaign-play'):
        command = ['xvfb-run', '-a', '-s', '-screen 0 800x600x24', *command]
    result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', '--', server, shlex.join(command)],
                            input=script + image, stdout=subprocess.PIPE)
    log = result.stdout.decode(errors='replace')
    print(log,flush=True)
    result.check_returncode()
    return log


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--sounds', action='store_true')
    mode.add_argument('--play', action='store_true')
    mode.add_argument('--video', action='store_true')
    mode.add_argument('--smoke', action='store_true')
    parser.add_argument('image', type=Path)
    parser.add_argument('--server')
    args = parser.parse_args()
    if args.sounds:
        write_sounds(args.image)
    elif args.check:
        check_disc(args.image.read_bytes())
    else:
        launch(args.image, args.server, args.smoke, args.video)
