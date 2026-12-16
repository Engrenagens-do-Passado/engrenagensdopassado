"""Build the empty Dreamcast data bundle and launch a validated ELF in RAM."""
import argparse
from pathlib import Path
import shlex
import struct
import subprocess

import gears
from review_host import ssh_host
from bastiao_assets import make_atlas, sound_blocks

PARTS = 76
ELF_IDENT = b'\x7fELF\x01\x01\x01'
ATLAS_HEADER = struct.pack('<4s6H', b'DCTX', 2, 2 | 32, 128, 128, 128, 0)
CUE_SAMPLES = 7168


def prepare(work):
    stage = (work / 'stage.bin').read_bytes()
    if len(stage) != 4 + PARTS * 16 or struct.unpack_from('<I', stage)[0] != PARTS:
        raise ValueError('Rebuild the 76-part Bastiao scene')
    atlas, rng = make_atlas()
    # DCTX v2, linear ARGB4444. The engine validates and uploads this layout.
    pixels = [0xf000 | min(15, p & 31) * 0x111 if p else 0 for p in atlas[:64*128]]
    # Leave a transparent row between the metal and the first line of glyphs.
    # Transparent white keeps the stencil's edges bright under bilinear filtering.
    pixels.extend([0x0fff]*128)
    pixels.extend(0xffff if p else 0x0fff for p in atlas[64*128:-128])
    with (work / 'bastiao.bin').open('wb') as out:
        out.write(stage[4:])
        out.write(gears.blank_slot(False))
        out.write(ATLAS_HEADER)
        out.write(struct.pack('<16384H', *pixels))
        for cue in range(1, 11):
            for block in sound_blocks(cue, rng):
                out.write(struct.pack('<28h', *(max(-32768, min(v, 32767)) for v in block)))


def template(path):
    data = path.read_bytes()
    if (len(data) < 52 or not data.startswith(ELF_IDENT)
            or struct.unpack_from('<HH', data, 16) != (2, 42)):  # ET_EXEC, EM_SH
        raise ValueError('Expected a little-endian SuperH ELF executable')
    blank = gears.check_template(data, False)
    slot = data.index(blank)
    atlas = slot + len(blank)
    if not data.startswith(ATLAS_HEADER, atlas):
        raise ValueError('Missing Dreamcast atlas')
    # An appended slot cannot unlock the game. Check that KOS actually loads
    # the whole scene, texture and PCM bank together from one PT_LOAD segment.
    end = atlas + len(ATLAS_HEADER) + 128*128*2 + 10*CUE_SAMPLES*2
    offset = struct.unpack_from('<I', data, 28)[0]
    stride, count = struct.unpack_from('<HH', data, 42)
    if stride != 32 or offset + stride*count > len(data):
        raise ValueError('Invalid Dreamcast program table')
    for i in range(count):
        kind, start, _, _, size = struct.unpack_from('<5I', data, offset + stride*i)
        if kind == 1 and start <= slot - 16*PARTS and end <= start + size <= len(data):
            return data
    raise ValueError('Incomplete Dreamcast data segment')


def probe_address(data, symbol=b'_bastiao_dc'):
    """Locate the game counters in the current ELF32 symbol table."""
    offset = struct.unpack_from('<I', data, 32)[0]
    stride, count = struct.unpack_from('<HH', data, 46)
    for index in range(count):
        section = struct.unpack_from('<10I', data, offset + index * stride)
        if section[1] != 2:  # SHT_SYMTAB
            continue
        names = struct.unpack_from('<I', data, offset + section[6] * stride + 16)[0]
        for pos in range(section[4], section[4] + section[5], section[9]):
            name, address, size = struct.unpack_from('<III', data, pos)
            expected = {b'_campaign_dc':52,b'_dc_trace':192}.get(symbol,48)
            if size == expected and data.startswith(symbol+b'\0', names + name):
                return address
    raise ValueError('Missing Dreamcast test counters')


def launch(path, host, mode):
    gears.require_game()
    host = ssh_host(host)
    data = template(path)
    if mode != 'locked':
        from menu_assets import cover_tile
        data = gears.session_image(data, cover_tile(), False)
    runner = Path(__file__).with_name('dc_linux.py').read_text(encoding='utf-8')
    args = [mode] if mode == 'play' else [mode, hex(probe_address(data))]
    if mode in ('video','still'):
        from review_profile import profile
        hardware = profile('flycast')
        print('ENG_BUILD', hardware.emulator, hardware.label, flush=True)
        args.append(hardware.filter())
    command = shlex.join(['python3', '-B', '-c', runner, *args])
    result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', '--', host, command], input=data)
    if result.returncode:
        raise SystemExit(f'Flycast session exited with code {result.returncode}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('pack', 'check', 'play', 'test', 'locked', 'still', 'video'))
    parser.add_argument('path', type=Path)
    parser.add_argument('--host')
    args = parser.parse_args()
    if args.action in ('play', 'test', 'locked', 'still', 'video'):
        launch(args.path, args.host, args.action)
    else:
        gears.require_game()
        if args.action == 'pack':
            prepare(args.path)
        else:
            template(args.path)


if __name__ == '__main__':
    main()
