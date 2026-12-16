"""Validate the installed PC game and assemble a single PS1 session in memory."""
from functools import lru_cache
from hashlib import sha256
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
MARCUS_BYTES = 1024*1024
ROOM_BYTES = 160*1024
DOM_BYTES = 64*1024
OBS_TICKS = 3602
HANDOFF_TICK = 1643
STEPS_TICKS = 840
DOOR_TICKS = 2064
STEPS_AUDIO_BYTES = 1600*1024
# Direct tour uses the same room header, GPU pages and up to 128 patch records.
HALL_ROOM_BYTES = 32 + 64*8*2 + 192*384*2 + 128*28
HALL_LOOP_BYTES = 46896
OBS_BYTES = OBS_TICKS*8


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


def payload_size(menu, marcus=False, obs=False, intro=False, steps=False, hall=False, stream=False):
    if stream and not hall:
        raise ValueError('The CD profile only supports the direct tour')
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
    return TILE_BYTES + (MARCUS_BYTES if marcus else 0) + (ROOM_BYTES+DOM_BYTES+OBS_BYTES if obs else 0) + (STEPS_AUDIO_BYTES+INTRO_BYTES if steps else 0)


def blank_slot(menu, marcus=False, obs=False, intro=False, steps=False, hall=False, stream=False):
    size = payload_size(menu, marcus, obs, intro, steps, hall, stream)
    return struct.pack('<12sI', SLOT, size) + bytes(size)


def check_template(template, menu, marcus=False, obs=False, intro=False, steps=False, hall=False, stream=False):
    blank = blank_slot(menu, marcus, obs, intro, steps, hall, stream)
    if template.count(SLOT) != 1 or blank not in template:
        raise ValueError('Expected one empty Gears of War slot. Rebuild this profile.')
    return blank


def session_image(template, layers, menu, marcus=False, obs=False, intro=False, steps=False, hall=False, stream=False):
    blank = check_template(template, menu, marcus, obs, intro, steps, hall, stream)
    if len(layers) != payload_size(menu,marcus,obs,intro,steps,hall,stream) or layers[:2] == b'\0\0':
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
    if marcus and layers[TILE_BYTES:TILE_BYTES+4] != (b'CIN2' if intro else b'MRC1'):
        raise ValueError('Missing Marcus viewer data')
    if obs and layers[TILE_BYTES+MARCUS_BYTES:TILE_BYTES+MARCUS_BYTES+4] != b'S01A':
        raise ValueError('Missing S01 room')
    if steps and not layers.startswith(b'CIN2',len(layers)-INTRO_BYTES):
        raise ValueError('Missing opening scene')
    if steps and not layers.startswith(b'SPU2',len(layers)-INTRO_BYTES-STEPS_AUDIO_BYTES):
        raise ValueError('Missing opening audio')
    if obs and not layers.startswith(b'DOM1',TILE_BYTES+MARCUS_BYTES+ROOM_BYTES):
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
    parser.add_argument('--detect-hall', action='store_true')
    args = parser.parse_args()
    require_game()
    if args.check_template:
        template = args.check_template.read_bytes()
        if args.detect_hall:
            args.stream = blank_slot(False, True, True, steps=True, hall=True, stream=True) in template
            args.hall = args.stream or blank_slot(False, True, True, steps=True, hall=True) in template
        check_template(template,args.menu,args.marcus,args.obs,args.intro,args.steps,args.hall,args.stream)
        if args.detect_hall:
            print('stream' if args.stream else 'hall' if args.hall else 'full')
