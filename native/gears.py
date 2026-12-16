"""Validate the installed PC game and assemble a single PS1 session in memory."""
from functools import lru_cache
from hashlib import sha256
from binascii import crc32
import os
from pathlib import Path
import struct

GAME_EXE = '968b7fa90f8579fed97d81d9dac7073fbe1cfabe519fb2af1f77fc499c01279e'
SLOT = b'ENG:GEARS:V2'
TILE_BYTES = 32*32*2
MENU_BYTES = 2*(2*320*240 + 2*256*256 + 128*240)
# Music_Menu at 22050 Hz. The last packet contains three 16-byte ADPCM blocks.
MENU_MUSIC_BYTES = ((3127552+27)//28)*16
# DefaultWarSkin.SoundCues in menu::cues::Cue order. Sizes are per channel
# after decoding the supported PC package at 44100 Hz and encoding SPU ADPCM.
MENU_CUES = (('MenuChoose01Cue',23376), ('MenuBack01Cue',5984),
             ('MenuNavigateUpCue',6496), ('MenuNavigateDownCue',6880),
             ('MenuSlideBar01LeftCue',10688), ('MenuSlideBar01RightCue',13760))
MENU_EFFECT_BYTES = 2*sum(size for _,size in MENU_CUES)
INTRO_BYTES = 3*1024*1024
COMPACT_INTRO_BYTES = 1700*1024
PACKED_INTRO_BYTES = 1616*1024
COMPACT_FONT_BYTES = 128*128*2
MARCUS_BYTES = 1024*1024
COMPACT_MARCUS_BYTES = 560*1024
RESIDENT_POSES = 128
TURN_POSES = 220
TURN_GROUP = 5
TURN_CYCLES = 7
SKIN_PIXELS_PER_PAGE = 2048
SKIN_PAGES = 4*256*256//SKIN_PIXELS_PER_PAGE
PLAYER_UI_BYTES = 4+64*54*2
ROOM_BYTES = 160*1024
DOM_BYTES = 64*1024
COMPACT_ROOMS_BYTES = 312*1024
ROOM_PAGE_BYTES = 8192
ROOM_PAGES = (2*ROOM_BYTES+DOM_BYTES)//ROOM_PAGE_BYTES
OBS_TICKS = 3602
HANDOFF_TICK = 1643
STEPS_TICKS = 840
DOOR_TICKS = 2064
STEPS_AUDIO_BYTES = 1584*1024
# Direct tour uses the same room header, GPU pages and up to 128 patch records.
HALL_ROOM_BYTES = 32 + 64*8*2 + 192*384*2 + 128*28
HALL_LOOP_BYTES = 46896
OBS_BYTES = OBS_TICKS*8
STREAM_INTRO_BYTES = 912*1024
MOTION_TICKS = 80
MOTION_BYTES = 64*1024
MOTION_BLOCKS = (HANDOFF_TICK+MOTION_TICKS-1)//MOTION_TICKS
STEPS_CD_TARGETS = (DOM_BYTES+OBS_BYTES, COMPACT_MARCUS_BYTES, ROOM_BYTES, ROOM_BYTES)
# Sequential disc order. Insert the companion after the second motion block
# and the player after the first fourteen intervals of lookahead.
STEPS_CD_ORDER = (4, 5, 0, *range(6, 19), 1, *range(19, 4+MOTION_BLOCKS), 2, 3)
STEPS_CD_BYTES = 16+12*len(STEPS_CD_ORDER)


PACKAGES = {
    'GOWMenus_FrontEnd': '431034edb4459f8a3d812488c1f043a551ad816612eed54c33fc81a153ac8dd0',
    'WarfareFonts': '383508e747cccd9bc77af661ef43aebe76a0331d20e737123d372dfb29a850cc',
    'WarfareUISkin': '7a3649aeec411ccd9b2a502751730859800d370168614adb7a5d9ecbed42136b',
    'WarfareUITransition': '0da8e296d37b1a0a679a3611c36bfc88cd106a126e0eac535050f55a75844fa9',
}

# First mip offsets for the four exact PC packages above. No game data here.
LAYERS = {
    'UI-menu-main-background': (2621383,1024,1024),
    'gears': (2181147,512,256),
    'WarfareFonts_Chrom24__Texture2D_1': (474855,512,256),
    'T_UI_Main_Box': (7157198,512,256),
    'T_UI_Main_GoWLogoSM': (7189792,512,128),
    'T_UI_Main_Hover': (7201164,512,32),
    'T_UI_Main_WhiteLine01': (7215520,512,32),
    'T_UI_Menu_Textural': (7251579,1024,512),
    'T_UI_masterBox': (7242387,256,128),
    'T_UI_masterLI': (7245821,256,32),
    'T_UI_masterTopLine': (7246887,1024,128),
    'T_UI_OptionsArrowL': (7766505,32,32),
    'T_UI_OptionsArrowR': (7767097,32,32),
    'T_UI_OptionsSliderBar': (7767760,256,32),
    'T_UI_OptionsSliderMinus': (7773991,16,16),
    'T_UI_OptionsSliderPlus': (7774482,16,16),
    'T_UI_OptionsSliderTick': (7775006,32,32),
    'T_UI_GameOver_Omen': (6856771,1024,512),
    'UI_Difficulty_Hard': (2114427,512,512),
    'UI_Difficulty_Insane': (2207744,512,512),
    'UI_Difficulty_Normal': (2304263,512,512),
    'UI_Transition_001': (30184,256,64),
    'UI_Transition_002': (33250,256,32),
    'UI_Transition_003': (35143,128,64),
    'UI_Transition_004': (36768,256,32),
    'UI_Transition_005': (38316,256,32),
    'UI_Transition_006': (40156,256,32),
    'UI_Transition_007_stretchy': (42257,256,32),
    'UI_Transition_008': (43689,256,128),
    'UI_Transition_Glow01': (49032,256,64),
}


def install():
    default = Path(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)')) / 'Microsoft Games/Gears of War'
    return Path(os.environ.get('GEARS_HOME', default))


@lru_cache(maxsize=4)
def package(root, name):
    path = root / 'Wargame/CookedPC/Interface' / (name + '.upk')
    if not path.is_file():
        raise SystemExit(f'Gears of War PC required. Missing {path}. Check GEARS_HOME.')
    data = path.read_bytes()
    if sha256(data).hexdigest() != PACKAGES[name]:
        raise SystemExit(f'Unsupported Gears of War PC package: {path.name}')
    return data


def require_game():
    # Never reuse a successful check from an earlier session in this process.
    package.cache_clear()
    root = install()
    exe = root / 'Binaries/WarGame-G4WLive.exe'
    if not exe.is_file():
        raise SystemExit('Gears of War PC required. Set GEARS_HOME to the installation folder.')
    if sha256(exe.read_bytes()).hexdigest() != GAME_EXE:
        raise SystemExit('Unsupported Gears of War PC executable. Expected version 1.0.3340.131.')
    for name in PACKAGES:
        package(root, name)


def payload_size(menu, marcus=False, obs=False, intro=False, steps=False, hall=False, stream=False, compact=False, *, packed=False):
    if packed and not compact:
        raise ValueError('Packed player requires the compact opening')
    if compact and (not steps or hall or menu or intro or (stream and not packed) or not marcus or not obs):
        raise ValueError('Compact tracks require the full campaign')
    if stream and not hall:
        if not (packed and compact):
            raise ValueError('Steps CD requires the packed 32 MiB replay')
        return TILE_BYTES+STEPS_CD_BYTES+STEPS_AUDIO_BYTES+STREAM_INTRO_BYTES
    if hall:
        if menu or intro or not (marcus and obs and steps):
            raise ValueError("The direct tour requires the 32 MiB block profile")
        return TILE_BYTES + (16 if stream else HALL_ROOM_BYTES + HALL_LOOP_BYTES)
    if steps and not obs:
        raise ValueError('First steps requires gameplay data')
    if intro:
        if not marcus or obs or menu:
            raise ValueError('Select the standalone introduction')
        return TILE_BYTES+INTRO_BYTES
    if obs and not marcus:
        raise ValueError('OBS requires the walk profile')
    if menu and marcus:
        raise ValueError('Choose one PS1 profile')
    if menu:
        return TILE_BYTES + MENU_BYTES + MENU_EFFECT_BYTES + MENU_MUSIC_BYTES
    player = COMPACT_MARCUS_BYTES if packed else MARCUS_BYTES
    opening = opening_bytes(compact, packed)
    if packed:
        return TILE_BYTES+player+COMPACT_ROOMS_BYTES+OBS_BYTES+STEPS_AUDIO_BYTES+opening
    return (TILE_BYTES + (player if marcus else 0) + (ROOM_BYTES+DOM_BYTES+OBS_BYTES if obs else 0)
            + (ROOM_BYTES+STEPS_AUDIO_BYTES+opening if steps else 0))


def blank_slot(menu, marcus=False, obs=False, intro=False, steps=False, hall=False, stream=False, compact=False, *, packed=False):
    size = payload_size(menu, marcus, obs, intro, steps, hall, stream, compact, packed=packed)
    return struct.pack('<12sI', SLOT, size) + bytes(size)


def check_template(template, menu, marcus=False, obs=False, intro=False, steps=False, hall=False, stream=False, compact=False, *, packed=False):
    blank = blank_slot(menu, marcus, obs, intro, steps, hall, stream, compact, packed=packed)
    if template.count(SLOT) != 1 or blank not in template:
        raise ValueError('Expected one empty Gears of War slot. Rebuild this profile.')
    return blank


def opening_bytes(compact, packed):
    if not compact:
        return INTRO_BYTES
    return PACKED_INTRO_BYTES if packed else COMPACT_INTRO_BYTES


def seal_opening(raw, font, *, packed=False, stream=False):
    """Cover all live CIN3 data. The checksum occupies upload scratch."""
    capacity = STREAM_INTRO_BYTES if stream else opening_bytes(True, packed)
    if (len(raw) < 12+1724*24+11*260+11*20 or len(raw) % 4 or len(font) != COMPACT_FONT_BYTES
            or len(raw)+4+len(font) > capacity
            or struct.unpack_from('<4sIHH', raw) != (b'CIN3', len(raw), 1724, 11)):
        raise ValueError('Invalid compact opening layout')
    sealed = raw + struct.pack('<I', crc32(font, crc32(raw)))
    return sealed.ljust(capacity-len(font), b'\0') + font


def validate_opening(data, *, packed=False, stream=False):
    if len(data) != (STREAM_INTRO_BYTES if stream else opening_bytes(True, packed)):
        raise ValueError('Wrong compact opening size')
    magic, size, ticks, count = struct.unpack_from('<4sIHH', data)
    if ((magic, ticks, count) != (b'CIN3', 1724, 11) or size % 4
            or size < 12+ticks*24+11*260+count*20
            or size+4 > len(data)-COMPACT_FONT_BYTES):
        raise ValueError('Invalid compact opening header')
    expected, = struct.unpack_from('<I', data, size)
    if (crc32(data[-COMPACT_FONT_BYTES:], crc32(data[:size])) != expected
            or any(data[size+4:-COMPACT_FONT_BYTES])):
        raise ValueError('Damaged compact opening')


def validate_player(data):
    """Check the in-memory MRC2 player before its DMA and in-place expansion."""
    if len(data) != COMPACT_MARCUS_BYTES:
        raise ValueError('Wrong compact player length')
    magic, vertices, faces, joints, clips, poses = struct.unpack_from('<4s5H', data)
    mesh = (20*vertices + 14*faces + 3) & ~3
    info = 32+mesh
    tail = len(data)-4-PLAYER_UI_BYTES
    if info+12 > tail:
        raise ValueError('Compact mesh exceeds the player slot')
    pages, track, turns = struct.unpack_from('<III', data, info)
    groups = TURN_POSES//TURN_GROUP
    start = info+12+turns
    live = (RESIDENT_POSES+2*TURN_CYCLES)*24*joints
    room_offset = len(data)+COMPACT_ROOMS_BYTES-ROOM_PAGE_BYTES*ROOM_PAGES
    scratch = PLAYER_UI_BYTES+2*ROOM_PAGES+ROOM_PAGE_BYTES
    if (magic != b'MRC2' or not 0 < vertices <= 600 or not 0 < faces <= 768
            or not 0 < joints <= 64 or (clips, poses) != (7, 348)
            or not pages or pages%2 or track%4 or track < 24*joints+2*(RESIDENT_POSES-1)
            or turns < 4*(groups+1) or start+pages+track > tail
            or start+live+max(scratch, vertices*16) > room_offset
            or data[-4-PLAYER_UI_BYTES:-PLAYER_UI_BYTES] != b'HUD1'
            or any(data[start+pages:tail-track])
            or crc32(data[:-4]) != struct.unpack_from('<I', data, len(data)-4)[0]):
        raise ValueError('Invalid compact player layout or checksum')
    index = struct.unpack_from(f'<{groups+1}I', data, info+12)
    if (index[0] != 4*(groups+1) or index[-1] != turns
            or any(b%4 or b-a < 24*joints+2*(TURN_GROUP-1) for a, b in zip(index, index[1:]))):
        raise ValueError('Invalid cycle boundaries')
    pos = start
    for _ in range(SKIN_PAGES):
        if pos+2 > start+pages:
            raise ValueError('Truncated texture page')
        count, = struct.unpack_from('<H', data, pos)
        if count > 256:
            raise ValueError('Invalid texture palette')
        pos += 2+2*count
        if count and any(v >= count for v in data[pos:pos+SKIN_PIXELS_PER_PAGE]):
            raise ValueError('Invalid texture index')
        pos += SKIN_PIXELS_PER_PAGE*(1 if count else 2)
    if pos != start+pages:
        raise ValueError('Invalid texture page lengths')


def validate_rooms(data, *, collect=False):
    """The length table stays separate so the pages can expand in place."""
    if len(data) != COMPACT_ROOMS_BYTES:
        raise ValueError('Wrong compact room length')
    magic, digest = struct.unpack_from('<4sI', data)
    sizes = struct.unpack_from(f'<{ROOM_PAGES}H', data, 8)
    start = len(data)-sum(sizes)
    if (magic != b'RMS1' or crc32(data[8:]) != digest
            or not all(0 < count <= ROOM_PAGE_BYTES for count in sizes)
            or start < 8+2*ROOM_PAGES or any(data[8+2*ROOM_PAGES:start])):
        raise ValueError('Invalid room pages or checksum')
    # The resident launcher needs only the signatures. The CD adapter
    # also needs complete pages to issue each room as an independent read.
    result = bytearray() if collect else None
    pos = start
    for i, count in enumerate(sizes):
        end = pos+count
        if count == ROOM_PAGE_BYTES:
            header = data[pos:end if collect else pos+17]
            pos = end
        else:
            header = bytearray()
            decoded = 0
            while pos < end:
                token = data[pos]
                length = (token & 127)+1
                pos += 1
                used = 1 if token & 128 else length
                if pos+used > end or decoded+length > ROOM_PAGE_BYTES:
                    raise ValueError('Invalid room run')
                if collect or len(header) < 17:
                    amount = length if collect else min(length, 17-len(header))
                    header.extend(bytes([data[pos]])*amount if token & 128 else data[pos:pos+amount])
                decoded += length
                pos += used
            if decoded != ROOM_PAGE_BYTES:
                raise ValueError('Incomplete room page')
        if (i in (0, ROOM_BYTES//ROOM_PAGE_BYTES) and header[:4] != b'S01A'
                or i == 0 and header[16] != 6
                or i == 2*ROOM_BYTES//ROOM_PAGE_BYTES and header[:4] != b'DOM1'):
            raise ValueError('Unexpected room or actor in replay')
        if collect:
            result.extend(header)
    return result


def validate_steps_cd(data):
    """Reject a mixed session, malformed extent or unchecked physical address."""
    if len(data) != STEPS_CD_BYTES:
        raise ValueError('Missing Steps disc directory')
    magic, first = struct.unpack_from('<4sI', data)
    extent_sectors, expected = struct.unpack_from('<II', data, len(data)-8)
    if magic != b'SCD3' or first != 32 or crc32(data[:-4]) != expected:
        raise ValueError('Invalid Steps disc directory')
    sectors = 0
    for i, part in enumerate(STEPS_CD_ORDER):
        length, total, _ = struct.unpack_from('<III', data, 8+i*12)
        if part < 4:
            if total != STEPS_CD_TARGETS[part]:
                raise ValueError('Wrong scene destination')
            pages = (total+ROOM_PAGE_BYTES-1)//ROOM_PAGE_BYTES
            if not 8*pages < length <= total+8*pages:
                raise ValueError('Invalid Steps disc extent')
        elif total % 4 or length != total or not 44 < total <= MOTION_BYTES:
            raise ValueError('Invalid motion block length')
        sectors += (length+2047)//2048
    if sectors != extent_sectors:
        raise ValueError('Invalid Steps disc length')


def session_image(template, layers, menu, marcus=False, obs=False, intro=False, steps=False, hall=False, stream=False, compact=False, *, packed=False):
    blank = check_template(template, menu, marcus, obs, intro, steps, hall, stream, compact, packed=packed)
    if len(layers) != payload_size(menu,marcus,obs,intro,steps,hall,stream,compact,packed=packed) or layers[:2] == b'\0\0':
        raise ValueError('Missing or incomplete Gears of War PC data')
    if hall:
        if stream:
            magic, packed, size, _ = struct.unpack_from('<4sIII', layers, TILE_BYTES)
            if (magic != b'HCD1' or size != HALL_ROOM_BYTES+HALL_LOOP_BYTES or
                    not 31*8 < packed <= size+31*8):
                raise ValueError('Invalid hall CD descriptor')
        else:
            validate_hall(layers)
        header = struct.pack('<4sI8x', b'GOW2', len(layers))
        return template.replace(blank, header + layers, 1)
    player = COMPACT_MARCUS_BYTES if packed else MARCUS_BYTES
    if stream:
        validate_steps_cd(memoryview(layers)[TILE_BYTES:TILE_BYTES+STEPS_CD_BYTES])
    elif packed:
        validate_player(memoryview(layers)[TILE_BYTES:TILE_BYTES+player])
        base = TILE_BYTES+player
        validate_rooms(memoryview(layers)[base:base+COMPACT_ROOMS_BYTES])
    elif marcus and layers[TILE_BYTES:TILE_BYTES+4] != (b'CIN2' if intro else b'MRC1'):
        raise ValueError('Missing Marcus viewer data')
    if obs and not packed and not layers.startswith(b'S01A', TILE_BYTES+player):
        raise ValueError('Missing S01 room')
    opening = STREAM_INTRO_BYTES if stream else opening_bytes(compact, packed)
    if steps and not layers.startswith(b'CIN3' if compact else b'CIN2',len(layers)-opening):
        raise ValueError('Missing opening scene')
    if compact:
        validate_opening(memoryview(layers)[-opening:], packed=packed, stream=stream)
    if steps and not layers.startswith(b'SPU3',len(layers)-opening-STEPS_AUDIO_BYTES):
        raise ValueError('Missing opening audio')
    if steps and not packed and not layers.startswith(b'S01A',TILE_BYTES+player+ROOM_BYTES):
        raise ValueError('Missing prison block')
    if obs and not packed and not layers.startswith(b'DOM1',TILE_BYTES+player+ROOM_BYTES*(2 if steps else 1)):
        raise ValueError('Missing Dom data')
    if menu:
        end = TILE_BYTES+MENU_BYTES
        if not any(layers[TILE_BYTES:end]):
            raise ValueError('Missing menu layers')
        for _, size in MENU_CUES:
            for _ in range(2):
                if layers[end+1:end+size:16] != bytes(size//16-1)+b'\x01':
                    raise ValueError('Invalid stereo menu effect')
                end += size
        # HVID rewrites the loop flags. Each 256-byte DMA packet must start
        # without prediction history, including the short final packet.
        music = memoryview(layers)[end:]
        if (not any(music) or any(music[1::16]) or any(h>>4 for h in music[::256])
                or any((h >> 4) > 4 or (h & 15) > 12 for h in music[::16])):
            raise ValueError('Invalid menu music')
    header = struct.pack('<4sI8x', b'GOW2', len(layers))
    return template.replace(blank, header + layers, 1)


def validate_hall(layers):
    if len(layers) != TILE_BYTES+HALL_ROOM_BYTES+HALL_LOOP_BYTES or layers[:2] == b'\0\0':
        raise ValueError('Missing or incomplete direct tour')
    size = TILE_BYTES + HALL_ROOM_BYTES
    count = struct.unpack_from('<I', layers, TILE_BYTES+4)[0]
    if (not layers.startswith(b'S01A', TILE_BYTES) or not 0 < count <= 128 or
            layers[TILE_BYTES+16:TILE_BYTES+20] != bytes((7,0,0,0))):
        raise ValueError('Missing direct tour geometry')
    patches = TILE_BYTES+32+(64*8+192*384)*2
    triangles = 0
    for i in range(count):
        cols, rows, page, palette = struct.unpack_from('<4B', layers, patches+28*i+22)
        if not (0 < cols <= 12 and 0 < rows <= 8 and page < 6 and palette < 32):
            raise ValueError('Invalid direct tour patch')
        triangles += cols*rows*2
    if struct.unpack_from('<I', layers, TILE_BYTES+8)[0] != triangles:
        raise ValueError('Wrong direct tour triangle count')
    if layers[size+1] != 4 or layers[-15] != 3 or any(layers[size+17:-15:16]):
        raise ValueError('Missing or truncated ambient loop')


def art(path):
    name = path.rsplit('/',1)[-1]
    offset,width,height = LAYERS[name]
    if name.startswith('UI_Transition_'):
        key = 'WarfareUITransition'
    elif name.startswith('WarfareFonts_'):
        key = 'WarfareFonts'
    elif name in ('gears','UI-menu-main-background'):
        key = 'GOWMenus_FrontEnd'
    else:
        key = 'WarfareUISkin'
    data = package(install(),key)
    dxt1 = key=='WarfareUITransition' or name=='UI-menu-main-background'
    return decode_texture(data,offset,width,height,dxt1,name)


def decode_texture(data,offset,width,height,dxt1,name):
    from PIL import Image
    import lzokay
    magic,step,packed,size = struct.unpack_from('<4I',data,offset)
    if magic!=0x9e2a83c1 or step!=131072 or size!=width*height//(2 if dxt1 else 1):
        raise ValueError('Invalid texture header for '+name)
    blocks = (size+step-1)//step
    start = offset+16+8*blocks
    pos = start
    pixels = bytearray()
    for i in range(blocks):
        n,out = struct.unpack_from('<II',data,offset+16+8*i)
        pixels.extend(lzokay.decompress(data[pos:pos+n],out))
        pos += n
    if pos!=start+packed or len(pixels)!=size:
        raise ValueError('Invalid texture size for '+name)
    return Image.frombytes('RGBA',(width,height),bytes(pixels),'bcn',(1 if dxt1 else 3,))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-template', type=Path)
    parser.add_argument('--menu', action='store_true')
    parser.add_argument('--marcus', action='store_true')
    parser.add_argument('--intro', action='store_true')
    parser.add_argument('--steps', action='store_true')
    parser.add_argument('--obs', action='store_true')
    parser.add_argument('--hall', action='store_true')
    parser.add_argument('--stream', action='store_true')
    parser.add_argument('--compact', action='store_true')
    parser.add_argument('--detect-hall', action='store_true')
    args = parser.parse_args()
    require_game()
    if args.check_template:
        template = args.check_template.read_bytes()
        if args.detect_hall:
            args.stream = blank_slot(False, True, True, steps=True, hall=True, stream=True) in template
            args.hall = args.stream or blank_slot(False, True, True, steps=True, hall=True) in template
            if args.compact and not args.hall:
                args.stream = blank_slot(False, True, True, steps=True, compact=True, packed=True, stream=True) in template
        check_template(template,args.menu,args.marcus,args.obs,args.intro,args.steps,args.hall,args.stream,args.compact,packed=args.compact)
        if args.detect_hall:
            print('compact-stream' if args.compact and args.stream else 'stream' if args.stream
                  else 'hall' if args.hall else 'compact' if args.compact else 'full')
