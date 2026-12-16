"""Build the campaign session only from the local PC installation."""
import argparse
from hashlib import sha256
from pathlib import Path
import struct
import subprocess as sp
import sys

import gears

LOGOS = (
    ('EpicLogo', 'EPIC.HVD', 'fe9589139999949d1a2b1f8ce4fdd1c33c6652400d711ff2f5211406074e691b'),
    ('MGSLogo', 'MGS.HVD', '839fa0d985317f766554f282610ff77807ef2b52e3dd42a8d2fb1bcb6f2f6b53'),
)
LOGO_MIX = (''.join(f'[0:a:{i}]' for i in range(6)) +
            'amix=inputs=6:duration=longest:weights=1 1 0.7 0.3 0.5 0.5,volume=1.5,alimiter=limit=0.96[m]')
ROOT = Path('C:/dev/helworks')
ENCODER = ROOT/'helengine/tools/helvideo/helvideo.py'
PSXAV = ROOT/'builds/helengine-ps1/windows/psxavenc/bin/psxavenc.exe'


def sources():
    gears.require_game()
    movies = gears.install()/'Wargame/Movies'
    for name, dest, expected in LOGOS:
        source = movies/(name+'.bik')
        if sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError('Unsupported PC movie: '+source.name)
        yield source, dest


def encode(work):
    # All six Bink tracks are mono. Mix them before Helvideo selects a:0.
    # The source aspect is preserved inside the 320x240 MDEC canvas.
    for source, name in sources():
        video = work/(source.stem+'.mkv')
        sp.run(['ffmpeg','-nostdin','-loglevel','error','-n','-i',source,
                '-filter_complex',LOGO_MIX,
                '-map','0:v:0','-map','[m]','-c:v','ffv1','-c:a','pcm_s16le',video],check=True)
        sp.run([sys.executable,'-B',ENCODER,'encode',video,work/name,'--size','320x240',
                '--fps','15','--quality','90','--max-sectors','7','--psxavenc',PSXAV],check=True)
        sp.run([sys.executable,'-B',ENCODER,'verify',work/name],check=True)


def campaign_parts():
    from menu_assets import cover_tile, runtime_layers, runtime_effects, runtime_music
    from marcus import viewer_data
    from prison import room_data
    from dom_ps1 import dom_data
    from path_ui import pack
    from steps_audio import packet as sound_bank
    from intro_ps1 import packet
    tile = cover_tile()
    menu = runtime_layers()+runtime_effects()+runtime_music()
    gears.session_image(gears.blank_slot(True),tile+menu,True)
    # Mode 2 gives control to the physical pad after the opening.
    steps = b''.join((viewer_data(True,True),room_data(2),dom_data(),
                      pack(bytes(gears.OBS_BYTES)),sound_bank(),packet(steps=True)))
    flags = dict(menu=False,marcus=True,obs=True,steps=True)
    gears.session_image(gears.blank_slot(**flags),tile+steps,**flags)
    return tile, struct.pack('<4sIII',b'CAM1',len(menu),gears.MENU_MUSIC_BYTES,len(steps))+menu+steps


def launch(work,server,command):
    movies = []
    for _, name in sources():
        sp.run([sys.executable,'-B',ENCODER,'verify',work/name],check=True)
        movies.append((work/name).read_bytes())
    tile, data = campaign_parts()
    parts = [tile,data,*movies]
    packet = struct.pack('<4I',*map(len,parts))+b''.join(parts)
    return sp.run(['ssh','-T','-o','BatchMode=yes',server,command],input=packet).returncode


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('mode',choices=['check','encode','launch'])
    cli.add_argument('--work',type=Path)
    cli.add_argument('--server')
    cli.add_argument('--command')
    args=cli.parse_args()
    if args.mode=='check':
        print([name for _,name in sources()])
    elif args.mode=='encode':
        encode(args.work)
    else:
        raise SystemExit(launch(args.work,args.server,args.command))
