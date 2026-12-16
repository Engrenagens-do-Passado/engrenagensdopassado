"""Build the campaign session only from the local PC installation."""
import argparse
from pathlib import Path
import struct
import subprocess as sp

import gears

from campaign_video import prepare, sources


def encode(work):
    folder = Path(work)/'hvid/ps1'
    return prepare('ps1', folder if folder.is_dir() else work)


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
    movies = [movie.data for movie in encode(work)]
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
