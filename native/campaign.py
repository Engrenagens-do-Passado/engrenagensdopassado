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


def campaign_parts(replay=False, *, retail=False):
    from menu_assets import cover_tile, runtime_layers, runtime_effects, runtime_music
    from marcus import viewer_data
    from prison import room_data, block_lod, block_data
    from dom_ps1 import dom_data
    from path_ui import pack
    from steps_audio import packet as sound_bank
    from intro_ps1 import packet as opening
    tile = cover_tile()
    menu = runtime_layers()+runtime_effects()+runtime_music()
    gears.session_image(gears.blank_slot(True),tile+menu,True)
    block = block_lod(door=True)
    if replay:
        import door
        track,_=door.controls(door.recording())
    else:
        track=bytes(gears.OBS_BYTES)
    play = b''.join((viewer_data(True,True),room_data(6 if replay else 2,block),
                     block_data(8,block),dom_data(),pack(track)))
    audio = sound_bank()
    scene = opening(steps=True,compact=True,packed=retail)
    if retail:
        from intro_compact import compact_player
        from steps_stream import split_motion
        from campaign_retail import retail_disc
        main, motion=split_motion(scene)
        cell=gears.MARCUS_BYTES
        hall=cell+gears.ROOM_BYTES
        walking=(compact_player(play[:cell])+play[cell:hall]+play[hall+gears.ROOM_BYTES:])
        return tile, retail_disc(menu,main,motion,audio,walking,play[hall:hall+gears.ROOM_BYTES])
    flags = dict(menu=False,marcus=True,obs=True,steps=True,compact=True)
    gears.session_image(gears.blank_slot(**flags),tile+play+audio+scene,**flags)
    # The combat hall is only requested after the choice. No hole in the walking set.
    first=gears.MARCUS_BYTES+gears.ROOM_BYTES
    last=first+gears.ROOM_BYTES
    return tile, disc_data(menu,campaign_audio(audio)+scene,play[:first]+play[last:],play[first:last])


def campaign_audio(data):
    # SPU4 moves the later replies behind the streamed bed. After the bank DMA
    # each queued music block extends one contiguous free prefix for gameplay.
    from steps_audio import HEADER
    tag,bank,replies,music,*_ = HEADER.unpack_from(data)
    start = HEADER.size+bank
    end = start+replies+music
    if tag!=b'SPU3' or end>len(data) or not min(bank,replies,music):
        raise ValueError('Invalid campaign sound bank')
    return b'SPU4'+data[4:start]+data[start+replies:end]+data[start:start+replies]+data[end:]


def disc_data(menu, opening, play, hall):
    # No physical sector can contain bytes belonging to two phases.
    header = struct.pack('<4s5I',b'CAM4',len(menu),gears.MENU_MUSIC_BYTES,len(opening),len(play),len(hall))
    pad = lambda data: data+bytes(-len(data)%2048)
    return pad(header)+pad(menu)+pad(opening)+pad(play)+hall


def launch(work,server,command):
    movies = [movie.data for movie in encode(work)]
    flags=command.split()
    tile, data = campaign_parts('--replay' in flags, retail='--retail' in flags)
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
