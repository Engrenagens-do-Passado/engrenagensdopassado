"""Assemble the direct CD tour in RAM only. No disc or unlocked EXE is persisted."""
import os
import struct

import gears
from stream_pages import PAGE, SECTOR, encode, checksum, disc_image

FLAGS = dict(menu=False, marcus=True, obs=True, steps=True, hall=True, stream=True)
LBA = 32
PREFIX = 32+64*8*2
PATCHES = PREFIX+192*384*2
STRIPE = 192*16*2


def blocks(data):
    """Descriptors first, then 16-row GPU stripes and complete SPU blocks."""
    room = data[gears.TILE_BYTES:-gears.HALL_LOOP_BYTES]
    sound = data[-gears.HALL_LOOP_BYTES:]
    yield room[:PREFIX]+room[PATCHES:]
    for start in range(PREFIX, PATCHES, STRIPE):
        yield room[start:start+STRIPE]
    for start in range(0, len(sound), PAGE):
        yield sound[start:start+PAGE]


def build(template, data, compress=True):
    gears.validate_hall(data)
    gears.check_template(template, **FLAGS)
    sectors = bytearray(LBA*SECTOR)
    total = 0
    for index, page in enumerate(blocks(data), 1):
        # Avoid running the decoder for tiny savings, especially on ADPCM.
        packed = encode(page, 1, 128) if compress else page
        if len(packed)*16 > len(page)*15:
            packed = page
        digest = checksum(page, index)
        total = (total*33+digest) & 0xffffffff
        sectors.extend(struct.pack('<HHI', len(packed), len(page), digest))
        sectors.extend(packed)
    length = len(sectors)-LBA*SECTOR
    sectors.extend(bytes(-len(sectors) % SECTOR))
    descriptor = struct.pack('<4sIII', b'HCD1', length, len(data)-gears.TILE_BYTES, total)
    image = gears.session_image(template, data[:gears.TILE_BYTES]+descriptor, **FLAGS)
    return image, disc_image(sectors)


def mount(disc):
    """The caller owns this Linux file and must keep it open until emulation ends."""
    f = os.fdopen(os.memfd_create('engrenagens-hall'), 'w+b')
    try:
        f.write(disc)
        f.seek(0)
        return f
    except BaseException:
        f.close()
        raise
