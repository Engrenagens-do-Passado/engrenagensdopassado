"""Map the compact prison replay onto an in-memory, sequential scene CD.

Only scene data travels through the CD controller. All music, speech and sound
effects stay in the same SPU3 RAM bank used by the resident build.
"""
from binascii import crc32
import struct

import gears
from hall_stream import LBA
from stream_pages import PAGE, SECTOR, checksum, disc_image, encode

FLAGS = dict(menu=False, marcus=True, obs=True, steps=True, compact=True, packed=True)


def split(data):
    """Separate companion, actor, cell and hall without retaining a second audio bank."""
    if len(data) != gears.payload_size(**FLAGS):
        raise ValueError('Wrong compact replay size')
    view = memoryview(data)
    begin = gears.TILE_BYTES
    player = view[begin:begin+gears.COMPACT_MARCUS_BYTES]
    gears.validate_player(player)
    begin += len(player)
    rooms = memoryview(gears.validate_rooms(view[begin:begin+gears.COMPACT_ROOMS_BYTES], collect=True))
    begin += gears.COMPACT_ROOMS_BYTES
    track = view[begin:begin+gears.OBS_BYTES]
    begin += len(track)
    if view[begin:begin+4] != b'SPU3' or view[begin+gears.STEPS_AUDIO_BYTES:begin+gears.STEPS_AUDIO_BYTES+4] != b'CIN3':
        raise ValueError('Missing resident music or opening')
    room = gears.ROOM_BYTES
    if rooms[room+16] != 8:
        raise ValueError('Expected a playable hall')
    spans = (bytes(rooms[2*room:])+bytes(track), player, rooms[:room], rooms[room:2*room])
    if tuple(map(len, spans)) != gears.STEPS_CD_TARGETS:
        raise ValueError('Mismatched scene layout')
    return spans, view[begin:]


def extent(data, compress=True, *, direct=False, limit=128):
    """Use the tour page framing. The final short page excludes sector padding."""
    if not data or len(data) % 4:
        raise ValueError('Expected word-aligned scene data')
    output = bytearray()
    digest = 0
    for number, start in enumerate(range(0, len(data), PAGE), 1):
        raw = data[start:start+PAGE]
        payload = encode(raw, 1, limit) if compress and not direct else raw
        # Tiny savings do not justify spending a full page of CPU time.
        if len(payload)*16 > len(raw)*15:
            payload = raw
        value = checksum(raw, number)
        digest = (digest*33+value) & 0xffffffff
        if not direct:
            output.extend(struct.pack('<HHI', len(payload), len(raw), value))
        output.extend(payload)
    return output, digest


def split_motion(packet):
    """Keep static geometry and uploads. Split delta rows at their first use.

    Row i is required one tick before its key because odd ticks interpolate.
    The decoder carries exactly two rows across blocks, including skipped draws.
    """
    gears.validate_opening(packet, packed=True)
    source = memoryview(packet)
    _, size, ticks, actors = struct.unpack_from('<4sIHH', source)
    at = 12+ticks*24+11*260
    body = bytearray(source[:at])
    pieces = [[bytearray() for _ in range(actors)] for _ in range(gears.MOTION_BLOCKS)]
    for actor in range(actors):
        if at+20 > size:
            raise ValueError('Truncated actor')
        n, first, end, vertices, faces, joints, frames, page, kind, image, step = struct.unpack_from(
            '<I6H4B', source, at)
        prefix = 20+vertices*20+faces*12+(image*61952 if kind == 2 else 0)
        if (n % 4 or at+n > size or not 0 <= first < end <= ticks or page >= 9
                or vertices > 768 or not 0 < joints <= 64 or image > 1 or step not in (0, 2)
                or n < prefix+24*joints):
            raise ValueError('Invalid actor layout')
        if not step:
            if frames != 1 or n != prefix+24*joints:
                raise ValueError('Invalid static pose')
            body.extend(source[at:at+n])
        else:
            if first >= gears.HANDOFF_TICK or frames != min((end-first+1)//2, (gears.HANDOFF_TICK-first)//2+1):
                raise ValueError('Invalid motion duration')
            body.extend(struct.pack('<I', prefix))
            body.extend(source[at+4:at+prefix])
            pos = at+prefix
            for row in range(frames):
                tick = first+max(0, 2*row-1)
                if row == 0:
                    length = 24*joints
                else:
                    if pos+2 > at+n:
                        raise ValueError('Truncated motion header')
                    code, = struct.unpack_from('<H', source, pos)
                    if 0x8000 <= code < 0xc000:
                        raise ValueError('Invalid motion tag')
                    length = 2+(24*joints if code == 65535 else code & 0x3fff)
                if pos+length > at+n:
                    raise ValueError('Truncated motion row')
                pieces[tick//gears.MOTION_TICKS][actor].extend(source[pos:pos+length])
                pos += length
            if at+n-pos > 3 or any(source[pos:at+n]):
                raise ValueError('Invalid motion padding')
        at += n

    # The immediate texture uploads were packed from the end of the body.
    body.extend(source[at:size])
    struct.pack_into('<I', body, 4, len(body))
    opening = gears.seal_opening(bytes(body), bytes(source[-gears.COMPACT_FONT_BYTES:]),
                                 packed=True, stream=True)
    motion = []
    for rows in pieces:
        lengths = [(len(part)+3) & ~3 for part in rows]
        block = struct.pack('<11I', *lengths)+b''.join(
            part.ljust(n, b'\0') for part, n in zip(rows, lengths))
        if not 44 < len(block) <= gears.MOTION_BYTES:
            raise ValueError('Motion does not fit its DMA window')
        motion.append(block)
    return opening, motion


def build(template, data, compress=True, *, extra_sectors=b'', limit=128):
    gears.check_template(template, **FLAGS, stream=True)
    spans, resident = split(data)
    opening, motion = split_motion(resident[gears.STEPS_AUDIO_BYTES:])
    sectors = bytearray(LBA*SECTOR)
    directory = bytearray(struct.pack('<4sI', b'SCD3', LBA))
    for part in gears.STEPS_CD_ORDER:
        raw = spans[part] if part < 4 else motion[part-4]
        # Delta16 is already packed. RLE is only useful on the scene data.
        payload, digest = extent(raw, compress, direct=part >= 4, limit=limit)
        directory.extend(struct.pack('<III', len(payload), len(raw), digest))
        sectors.extend(payload)
        sectors.extend(bytes(-len(payload) % SECTOR))
    directory.extend(struct.pack('<I', len(sectors)//SECTOR-LBA))
    directory.extend(struct.pack('<I', crc32(directory)))
    layers = bytes(data[:gears.TILE_BYTES])+bytes(directory)+bytes(resident[:gears.STEPS_AUDIO_BYTES])+opening
    image = gears.session_image(template, layers, **FLAGS, stream=True)
    if extra_sectors:
        # A diagnostic may put another file after the last authored extent.
        # The normal player stops at the last extent in the checked directory.
        if len(extra_sectors) % SECTOR:
            raise ValueError('Extra scene file is not sector aligned')
        sectors.extend(extra_sectors)
    return image, disc_image(sectors)
