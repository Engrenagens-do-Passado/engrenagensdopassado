"""Read the supported local PC menu resources in memory. No texture cache."""
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
import struct

SLOT = b'ENG:GEARS:EMPTY!'
MENU_BYTES = 2*(2*320*240 + 2*256*256 + 128*240)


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
    root = install()
    exe = root / 'Binaries/WarGame-G4WLive.exe'
    if not exe.is_file() or exe.stat().st_size == 0:
        raise SystemExit('Gears of War PC required. Set GEARS_HOME to the installation folder.')
    for name in PACKAGES:
        package(root, name)


def art(path):
    from PIL import Image
    import lzokay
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
    require_game()
