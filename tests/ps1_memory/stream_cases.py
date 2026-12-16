"""Generate bounded PS1 streaming experiments. Images only exist in memory."""
from pathlib import Path
import argparse
import json
import random
import re
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'native'))
from review_host import ssh_host
from stream_pages import PAGE, SECTOR, checksum, disc_image, encode


def pose_spans(raw):
    """Return the offset range and 16-bit channel count of each animated track."""
    from intro_ps1 import HEADER, TEXTURE, FACE
    from intro_captions import CAPTION
    magic, size, ticks, count = struct.unpack_from('<4sIHH', raw)
    if magic != b'CIN2' or size > len(raw):
        raise ValueError('Expected a complete opening')
    offset = 12+ticks*24+11*CAPTION.size
    for _ in range(count):
        span, _, _, vertices, faces, joints, frames, _, _, images, _ = HEADER.unpack_from(raw, offset)
        start = offset+HEADER.size+images*TEXTURE+vertices*20+faces*FACE.size
        offset += span
        if start+joints*24*frames != offset or offset > size:
            raise ValueError('Invalid pose span')
        if frames > 1:
            yield start, offset, joints*12
    if offset != size:
        raise ValueError('Missing opening data')


def fold(page, stride):
    """Per-page 16-bit differences. Decoding never needs the previous page."""
    import numpy as np
    values = np.frombuffer(page, dtype='<i2')
    diff = values.copy()
    diff[stride:] -= values[:-stride]
    codes = (diff.view('<u2') << 1) ^ (diff >> 15).view('<u2')
    return codes.astype('<u2').view('u1').reshape(-1, 2).T.tobytes()


def pages(raw, width, limit, poses=False):
    if len(raw) % 4 or not 0 < len(raw) <= 36*1024*1024:
        raise ValueError('Invalid payload length')
    output = bytearray()
    total = 0
    spans = list(pose_spans(raw)) if poses else []
    for index, start in enumerate(range(0, len(raw), PAGE), 1):
        plain = raw[start:start+PAGE]
        compressed = encode(plain, 1 if width == 3 else width, limit) if width else plain
        flags = 0
        if width == 3:
            # Pick the dominant stride even across a track boundary. Folding
            # remains reversible regardless of the predictor's accuracy.
            covered, stride = max(((min(end, start+len(plain))-max(begin, start), stride)
                                   for begin, end, stride in spans), default=(0, 0))
            if covered > len(plain)//2 and 0 < stride < len(plain)//2:
                candidate = struct.pack('<H', stride)+encode(fold(plain, stride), 1, limit)
                if len(candidate) < len(compressed):
                    compressed = candidate
                    flags = 0x8000
        check = checksum(plain, index)
        total = (total*33+check) & 0xffffffff
        output.extend(struct.pack('<HHI', flags | len(compressed), len(plain), check))
        output.extend(compressed)
    return output, total


def image(cases):
    """Mode 2 user-data sectors for the emulator. Not a mastering tool."""
    sectors = bytearray(32*SECTOR)
    rows = []
    for name, data, width, limit, ring in cases:
        packed, value = pages(data, width, limit, poses=width == 3)
        lba = len(sectors)//SECTOR
        rows.append(dict(name=name, lba=lba, size=len(packed), output=len(data),
                         width=width, limit=limit, ring=ring, sum=value))
        sectors.extend(packed)
        sectors.extend(bytes(-len(sectors) % SECTOR))
    if not 1 <= len(rows) <= 32:
        raise ValueError('Invalid case count')
    struct.pack_into('<4sI', sectors, 24*SECTOR, b'MEM1', len(rows))
    for i, row in enumerate(rows):
        struct.pack_into('<7I', sectors, 24*SECTOR+8+i*28, row['lba'], row['size'], row['output'],
                         row['width'] or 1, row['limit'], row['ring'], row['sum'])
    return disc_image(sectors), rows


def long_stream():
    # The source exceeds every guest bank combined. Random pages are deliberately
    # incompressible, so every physical sector must cross the CD controller.
    yield 'large', random.Random(752045).randbytes(36*1024*1024), 0, 32, 16384


def synthetic():
    rng = random.Random(23052)
    # Equal thirds of 32-byte repetitions, literals and long fill runs.
    repeats = b''.join(bytes([i & 255])*32 for i in range(128))
    mixed = b''.join(repeats+rng.randbytes(4096)+bytes(4096) for _ in range(32))
    for width, limit in ((0, 32), (1, 32), (1, 128), (2, 32)):
        yield 'mixed', mixed, width, limit, 16384
    yield 'mixed', mixed, 1, 128, 32768


def animation():
    from intro_ps1 import packet
    data = packet(steps=True)
    for width, limit, ring in ((0, 32, 16384), (1, 128, 16384), (3, 32, 16384),
                               (3, 128, 16384), (3, 128, 32768)):
        yield 'pose', data, width, limit, ring
    # Preserve the CIN3 comparison for the separate disc campaign.
    data = packet(steps=True, compact=True)
    for width, limit in ((0, 32), (1, 32), (1, 128)):
        yield 'compact', data, width, limit, 16384
    # Encoding and input validation are the same as the 32 MiB replay.
    # These are transport measurements only. The playable profile keeps
    # the music in RAM and never leases the CD drive to the experiment.
    from intro_compact import compact_player, compact_rooms
    from steps_material import prepare
    material = prepare(door=True)
    for name, data in (
        ('opening', packet(steps=True, compact=True, packed=True)),
        ('player', compact_player(material.player)),
        ('rooms', compact_rooms(material.prison+material.hall+material.companion)),
    ):
        for width, limit in ((0, 32), (1, 32), (1, 128)):
            yield name, data, width, limit, 16384


def installed():
    """Use only the installed PC game's approved cooker and the launcher's loop."""
    import gears
    import steps_audio
    from prison import block_data
    from intro_ps1 import packet
    from menu_assets import cover_tile
    from launch import hall_layers
    loop = steps_audio.hall_loop()
    bank = steps_audio.packet()
    start = steps_audio.HEADER.size
    if bank[start:start+len(loop)] != loop:
        raise ValueError('The compact loop differs from the campaign')
    room = block_data(7)
    direct = hall_layers(cover_tile(), room, loop)
    if len(direct) != gears.payload_size(False, True, True, steps=True, hall=True):
        raise ValueError('Bad tour size')
    for name, data in [('tour', direct), ('room', room[:gears.HALL_ROOM_BYTES]),
                       ('audio', bank), ('opening', packet(steps=True))]:
        for width, limit in ((0, 32), (1, 32), (1, 128), (2, 32), (2, 128)):
            yield name, data, width, limit, 16384


def send(disc, folder):
    if not re.fullmatch(r'dev/helworks/builds/helengine-ps1/engrenagens/memory-[a-zA-Z0-9]{8}', folder):
        raise ValueError('Expected a private memory measurement directory')
    command = f'cd {folder}/probe && ulimit -c 0 && nice -n 10 python3 -B run_probe.py'
    subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', ssh_host(), command],
                   input=disc, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory')
    parser.add_argument('report', type=Path)
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--installed', action='store_true')
    options.add_argument('--poses', action='store_true')
    options.add_argument('--long', action='store_true')
    args = parser.parse_args()
    import gears
    gears.require_game()
    cases = long_stream if args.long else animation if args.poses else installed if args.installed else synthetic
    disc, rows = image(cases())
    args.report.write_text(json.dumps(rows, indent=2)+'\n', encoding='utf-8')
    send(disc, args.directory)
