"""Compare CIN3 and optionally MRC2 with their exact uncompressed sources.

Input passes through stdin to the platform's native host test. Nothing from
the PC installation or launcher is written to the fixture directory.
"""
from pathlib import Path
import struct
import sys
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'native'))
import gears
import intro_ps1 as opening
from intro_compact import compact_actors, group_uploads, work_bytes
from stream_pages import PAGE


def decode_texture(blob):
    """Independent byte-level check for raw, run and literal DMA tiles."""
    if (len(blob) < 532 or len(blob) % 4 or
            struct.unpack_from('<I', blob, len(blob)-4)[0] != len(blob)):
        raise ValueError('Invalid upload descriptor')
    pos = 512
    result = bytearray(blob[:pos])
    for i in range(8):
        if pos+2 > len(blob)-4:
            raise ValueError('Missing page length')
        length, = struct.unpack_from('<H', blob, pos)
        pos += 2
        expected = PAGE if i < 7 else PAGE//2
        end = pos+length
        if not 0 < length <= expected or end > len(blob)-4:
            raise ValueError('Invalid upload page')
        page = bytearray()
        if length == expected:
            page.extend(blob[pos:end])
            pos = end
        while pos < end:
            token = blob[pos]
            pos += 1
            count = (token & 127)+1
            size = 1 if token & 128 else count
            if pos+size > end or len(page)+count > expected:
                raise ValueError('Invalid texture run')
            page.extend(blob[pos:pos+size]*(count if token & 128 else 1))
            pos += size
        if len(page) != expected:
            raise ValueError('Short upload page')
        result.extend(page)
    if len(blob)-4-pos > 3 or any(blob[pos:-4]):
        raise ValueError('Invalid upload padding')
    return bytes(result)


def verify_uploads(compact, tracks, uploads):
    pos, top, decoded = 0, len(uploads), 0
    header = opening.HEADER
    for actor in compact:
        fields = list(header.unpack_from(actor))
        if fields[9] and fields[8] != 2:
            length, = struct.unpack_from('<I', uploads, top-4)
            if not 0 < length <= top:
                raise ValueError('Missing texture block')
            data = decode_texture(uploads[top-length:top])
            top -= length
            if data != actor[header.size:header.size+opening.TEXTURE]:
                raise ValueError('Changed texture or palette')
            decoded += len(data)
            fields[0] -= len(data)
            actor = header.pack(*fields)+actor[header.size+len(data):]
        if actor != tracks[pos:pos+len(actor)]:
            raise ValueError('Corrupt actor layout')
        pos += len(actor)
    if pos != len(tracks) or top:
        raise ValueError('Unused track or texture data')
    return decoded


def compare():
    gears.require_game()
    raw = opening.packet(steps=True)
    magic, end, ticks, count = struct.unpack_from('<4sIHH',raw)
    if magic != b'CIN2' or ticks != 1724 or count != 11:
        raise ValueError('Bad opening')
    start = 12 + ticks*24 + 11*260
    at = start
    actors = []
    for _ in range(count):
        size = opening.HEADER.unpack_from(raw,at)[0]
        actors.append(raw[at:at+size])
        at += size
    if at != end:
        raise ValueError('CIN2 length')
    compact = compact_actors(actors, linked=True)
    fixtures, caches, total = [], 0, 0
    for source, stored in zip(actors, compact, strict=True):
        old = opening.HEADER.unpack_from(source)
        new = opening.HEADER.unpack_from(stored)
        if old[1:6]+old[7:] != new[1:6]+new[7:] or new[0] != len(stored):
            raise ValueError('Changed opening metadata')
        if not old[-1]:
            if stored != source:
                raise ValueError('Static track changed')
            continue
        words = old[5]*12
        first = old[1]
        needed = 1 + min(old[6]-1,(gears.HANDOFF_TICK-first)//2)
        if new[6] != needed:
            raise ValueError('Invalid handoff boundary')
        offset = len(source)-2*words*old[6]
        if source[opening.HEADER.size:offset] != stored[opening.HEADER.size:offset]:
            raise ValueError('Geometry or texture changed')
        expected = source[offset:offset+2*needed*words]
        encoded = stored[offset:]
        fixtures.append(struct.pack('<III',words,needed,len(encoded))+expected+encoded)
        caches += words*4
        total += len(expected)
    tracks, uploads = group_uploads(compact)
    decoded = verify_uploads(compact, tracks, uploads)
    size = start+len(tracks)+len(uploads)
    if work_bytes(compact) != 26112+caches:
        raise ValueError('Decoder workspace mismatch')
    if (size+4+32768 > gears.PACKED_INTRO_BYTES or PAGE+caches > 32768 or
            start+len(tracks)+work_bytes(compact) > gears.PACKED_INTRO_BYTES):
        raise ValueError('CIN3 overlaps the working area')
    print(f'CAMPAIGN_UPLOADS raw={decoded} packed={len(uploads)}')
    print(f'CAMPAIGN_TRACKS source={end} packed={size} exact_bytes={total} cache={caches}')
    return fixtures


def player_fixture():
    from steps_material import prepare
    from intro_compact import compact_player, compact_rooms
    gears.require_game()
    material = prepare(door=True)
    raw = material.player
    rooms = material.prison+material.hall+material.companion
    return raw+rooms+compact_player(raw)+compact_rooms(rooms)


def compare_player(executable):
    result = subprocess.run([executable], input=player_fixture(), stdout=subprocess.PIPE, check=True)
    if not result.stdout.startswith(b'PLAYER_OK pixels=262144 poses=348 pairs=660 blends='):
        raise RuntimeError('Native player verification failed')
    print(result.stdout.decode().strip())


if __name__=='__main__':
    if len(sys.argv) not in (2, 3):
        raise SystemExit('Expected Ps1Delta16Tests and optionally the player_check executable')
    cases = compare()
    result = subprocess.run([sys.argv[1],'--check'],input=b''.join(cases),stdout=subprocess.PIPE,check=True)
    if result.stdout != f'DELTA16_OK cases={len(cases)}\n'.encode():
        raise RuntimeError('Native track check failed')
    print(result.stdout.decode().strip())
    if len(sys.argv) == 3:
        compare_player(sys.argv[2])
