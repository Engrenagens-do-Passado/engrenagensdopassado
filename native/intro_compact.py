"""Prepare forward-only opening tracks in memory for the PS1 replay."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import os

import gears

# Kept in sync with the CIN3 scratch layout in the native opening renderer.
MAX_JOINTS = 64
SCRATCH_BYTES = 2*768*16 + MAX_JOINTS*24


def work_bytes(parts):
    from intro_ps1 import HEADER
    # Every animated track has a current row and a next row. Static actors
    # stay in place. The glyph upload finishes before these writes begin.
    headers = (HEADER.unpack_from(part) for part in parts)
    return SCRATCH_BYTES + sum(2*24*h[5] for h in headers if h[-1])


def _codec(name='ps1_delta16'):
    platform = Path(os.environ.get('HELENGINE_PS1_ROOT', 'C:/dev/helworks/helengine-ps1'))
    spec = spec_from_file_location(name, platform/'scripts'/(name+'.py'))
    codec = module_from_spec(spec)
    spec.loader.exec_module(codec)
    return codec


def player_tracks(data, stride):
    """Keep idle, roadie, forward jog and aim together."""
    def frames(a, b):
        return data[a*stride:b*stride]

    resident = frames(0, 50)+frames(210, 246)+frames(306, 348)
    turns = frames(50, 210)+frames(246, 306)
    return resident, turns


def encode_player_tracks(data, joints):
    import struct
    stride = joints*24
    encode = _codec().encode

    def padded(part):
        packed = encode(part, joints*12, linked=True)
        return packed+bytes(-len(packed)%4)

    resident, turns = player_tracks(data, stride)
    if len(resident) != gears.RESIDENT_POSES*stride or len(turns) != gears.TURN_POSES*stride:
        raise ValueError('Unexpected player track layout')
    block = gears.TURN_GROUP*stride
    offsets = [(len(turns)//block+1)*4]
    groups = bytearray()
    for pos in range(0, len(turns), block):
        groups.extend(padded(turns[pos:pos+block]))
        offsets.append(offsets[0]+len(groups))
    return padded(resident), struct.pack(f'<{len(offsets)}I', *offsets)+groups


def compact_player(source):
    """Keep the mesh and HUD intact. Rebuild motion over consumed texture pages."""
    from binascii import crc32
    import struct
    if len(source) != gears.MARCUS_BYTES:
        raise ValueError('Missing player slot')
    magic, vertices, faces, joints, clips, poses = struct.unpack_from('<4s5H', source)
    if (magic != b'MRC1' or not 0 < vertices <= 600 or not 0 < faces <= 768
            or not 0 < joints <= MAX_JOINTS or (clips, poses) != (7, 348)):
        raise ValueError('Unexpected walking rig')
    stride = gears.SKIN_PIXELS_PER_PAGE*2
    mesh = 32+stride*gears.SKIN_PAGES
    motion = mesh+vertices*20+faces*14
    end = motion+poses*joints*24
    hud = (end+3) & ~3
    if (source[hud:hud+4] != b'HUD1' or any(source[end:hud])
            or any(source[hud+gears.PLAYER_UI_BYTES:])):
        raise ValueError('Unexpected UI or replay in player slot')
    encode = _codec('ps1_indexed16').encode
    pages = b''.join(encode(source[pos:pos+stride]) for pos in range(32, mesh, stride))
    track, turns = encode_player_tracks(source[motion:end], joints)
    # Keep all permanent data together so the consumed tail can extend the
    # first room's arena after the last blocking upload, including HUD texels.
    body = b'MRC2'+source[4:32]+source[mesh:motion]+source[end:hud]
    body += struct.pack('<III', len(pages), len(track), len(turns))+turns
    prefix = body+pages
    suffix = track+source[hud:hud+gears.PLAYER_UI_BYTES]
    boundary = gears.COMPACT_MARCUS_BYTES-len(suffix)-4
    live = (gears.RESIDENT_POSES+2*gears.TURN_CYCLES)*joints*24
    if boundary < len(prefix) or len(body)+live > boundary+len(track):
        raise ValueError('Compact player exceeds the slot')
    data = prefix.ljust(boundary, b'\0')+suffix
    data += struct.pack('<I', crc32(data))
    gears.validate_player(memoryview(data))
    return data


def compact_rooms(data):
    """Rebuild the two rooms and the companion before handing over control."""
    from binascii import crc32
    import struct
    from stream_pages import PAGE, encode
    if (PAGE != gears.ROOM_PAGE_BYTES or len(data) != gears.ROOM_PAGES*PAGE
            or data[:4] != b'S01A' or data[16] != 6
            or not data.startswith(b'S01A', gears.ROOM_BYTES)
            or not data.startswith(b'DOM1', 2*gears.ROOM_BYTES)):
        raise ValueError('Expected the complete campaign rooms')
    pages = [encode(data[i:i+PAGE], 1, 128) for i in range(0, len(data), PAGE)]
    index = struct.pack(f'<{len(pages)}H', *map(len, pages))
    stored = b''.join(pages)
    space = gears.COMPACT_ROOMS_BYTES-8-len(stored)
    if space < len(index):
        raise ValueError('Compact rooms exceed their slot')
    body = index.ljust(space, b'\0')+stored
    packet = struct.pack('<4sI', b'RMS1', crc32(body))+body
    gears.validate_rooms(memoryview(packet))
    return packet


def compact_actors(parts, *, linked=False):
    from intro_ps1 import HEADER, TEXTURE, FACE
    encoder = _codec().encode
    compact = []
    for part in parts:
        size, start, end, vertices, faces, joints, frames, page, kind, image, step = HEADER.unpack_from(part)
        if (size != len(part) or not frames or not 0 < joints <= MAX_JOINTS
                or not start < min(end, gears.HANDOFF_TICK) or not vertices or vertices > 768
                or page >= 9 or image > 1 or
                HEADER.size+vertices*20+faces*FACE.size+image*TEXTURE+frames*24*joints != size):
            raise ValueError('Invalid opening track')
        if not step:
            if frames != 1:
                raise ValueError('Invalid static pose count')
            compact.append(part)
            continue
        if step != 2 or frames != (end-start+1)//2:
            raise ValueError('Unexpected pose interval')
        # A last odd tick still interpolates towards the following pose.
        needed = min(frames, (gears.HANDOFF_TICK-start)//2+1)
        offset = size - frames*joints*24
        if offset < HEADER.size or offset % 4:
            raise ValueError('Invalid track offset')
        encoded = encoder(part[offset:offset+needed*joints*24], joints*12, linked=linked)
        encoded += bytes(-len(encoded) % 4)
        head = HEADER.pack(offset+len(encoded), start, end, vertices, faces, joints, needed,
                           page, kind, image, step)
        compact.append(head+part[HEADER.size:offset]+encoded)
    return compact


def group_uploads(parts):
    """Put the synchronous texture uploads at the tail, in pop order.

    The texture on page 1 for actor kind 2 is deferred until a previous
    actor releases its page. Its source must stay with that actor.
    """
    from intro_ps1 import HEADER, TEXTURE
    tracks, uploads = [], []
    for part in parts:
        fields = list(HEADER.unpack_from(part))
        kind, image = fields[8:10]
        if image and kind != 2:
            if len(part) < HEADER.size+TEXTURE:
                raise ValueError('Truncated opening texture')
            uploads.append(encode_texture(part[HEADER.size:HEADER.size+TEXTURE]))
            fields[0] -= TEXTURE
            part = HEADER.pack(*fields)+part[HEADER.size+TEXTURE:]
        tracks.append(part)
    return b''.join(tracks), b''.join(reversed(uploads))


def encode_texture(data):
    """A raw 256-entry palette followed by eight checked 32-row tiles.

    Each tile is a raw or RLE byte page. The final tile has only 16 rows.
    The trailing length includes itself and the zero padding before it.
    """
    import struct
    from stream_pages import PAGE, encode
    if len(data) != 512+256*240:
        raise ValueError('Invalid 8-bit opening texture')
    output = bytearray(data[:512])
    for pos in range(512, len(data), PAGE):
        tile = encode(data[pos:pos+PAGE], 1, 128)
        output.extend(struct.pack('<H', len(tile)))
        output.extend(tile)
    output.extend(bytes(-len(output) % 4))
    output.extend(struct.pack('<I', len(output)+4))
    return bytes(output)
