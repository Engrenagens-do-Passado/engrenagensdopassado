"""One locked Dreamcast template. Session bytes travel only through process pipes."""
from hashlib import sha256
from pathlib import Path
import struct

import gears

CAPACITY = 11648*1024
SLOT = b'ENG:DC:CAMPAIGN:1'.ljust(CAPACITY,b'\0')
ROOT = Path(__file__).resolve().parents[1]


def blank():
    return gears.blank_slot(False)+bytes(16)+SLOT


def menu_art():
    from menu_assets import layers
    import numpy as np
    atlas = bytearray()
    for page in layers():
        r,g,b,a = np.asarray(page.convert('RGBA'),dtype=np.uint16).transpose(2,0,1)>>4
        atlas.extend(((a<<12)|(r<<8)|(g<<4)|b).astype('<u2').tobytes())
    if len(atlas)!=gears.MENU_BYTES:
        raise ValueError('Unexpected menu dimensions')
    return bytes(atlas)


def audio_tracks():
    import numpy as np
    import steps_audio as audio
    import menu_assets
    from scipy.signal import resample_poly
    scene = audio.Level(audio.ROOT,audio.wretch.SCENE,audio.wretch.SCENE_HASH)
    room = audio.Level(audio.ROOT,audio.ROOM,audio.ROOM_HASH)
    speech = audio.Level(audio.ROOT,audio.intro_captions.LOCALIZED,audio.intro_captions.CHECKSUM)
    rate = audio.RATE
    frames = (gears.HANDOFF_TICK+gears.DOOR_TICKS)*735
    bed = audio.background(scene,room)
    wind = audio.wave(room,'exterior_wind27')
    air = audio.wave(room,'interior_room01')
    background = .36*np.resize(air,frames)+.18*np.resize(wind,frames)
    background[:len(bed)] += bed
    tracks = [(0,1.,background)]
    for at,_,name,_ in audio.timed(audio.intro_captions.dialogue(scene)):
        tracks.append((at,.9,audio.wave(speech,name)))
    def pcm8(data):
        return np.rint(np.clip(data,-1,1)*127).astype('i1').tobytes()
    # Keep the score uninterrupted at handoff. Branch speech and footsteps
    # remain independent voices triggered by CampaignTimeline on the console.
    yield pcm8(menu_assets.music_samples()[:rate*16]*.65)
    yield pcm8(audio.mix(tracks,rate)[:frames])
    cues = bytearray()
    def sound(samples,hz):
        pcm = np.rint(np.clip(samples,-1,1)*32767).astype('<i2').tobytes()
        pcm += bytes(-len(pcm)%32)
        if not 0<len(pcm)<=65534*2:
            raise ValueError(f'Invalid AICA cue of {len(pcm)//2} samples at {hz} Hz')
        cues.extend(struct.pack('<II',len(pcm)//2,hz)+pcm)
    for _,_,stereo,gain in menu_assets.cue_samples():
        sound(resample_poly(stereo.mean(axis=1)*gain,1,4),11025)
    for i,name in enumerate(audio.path_ui.LINES):
        hz = 6000 if not i else 11025
        sound(audio.wave(speech,name,hz,export=audio.path_ui.EXPORTS.get(name))*.9,hz)
    sound(audio.wave(audio.Level(audio.ROOT,*audio.INTERFACE),'SplittingUp',11025)*.62,11025)
    floor = audio.Level(audio.ROOT,audio.LEVEL,audio.LEVEL_HASH)
    body = audio.Level(audio.ROOT,*audio.BODY)
    for n,(variant,delay,gain) in enumerate(((4,.024,.32),(1,.037,.25),(3,.018,.35),(5,.031,.27)),1):
        step = audio.wave(floor,f'Footsteps_Marcus_Tile0{n}',11025)
        armour = audio.wave(body,f'CogBodyWalk0{variant}',11025)
        sound(audio.mix([(0,1.,step),(delay,gain,armour)],11025),11025)
    yield bytes(cues)


def session(template,work,live=False):
    import campaign_harness, campaign_replay, campaign_video, door, interest, steps_material
    from menu_assets import cover_tile
    from hud_font import glyphs
    from n64_menu import input_track
    gears.require_game()
    if template.count(blank())!=1:
        raise ValueError('Dreamcast campaign requires one empty launch bundle')
    movies = campaign_video.prepare('dreamcast',work/'hvid/dreamcast')
    commands,_ = door.controls(door.recording())
    if len(commands)!=2064*8 or sha256(commands).hexdigest()!=campaign_replay.CONTROL_SHA:
        raise ValueError('Incorrect campaign input recording')
    material = steps_material.prepare(door=True)
    opening = campaign_harness.opening()
    envelope = (struct.pack('<4sI',b'PLY3' if live else b'RPL3',19024)+interest.flyby().packet('<')+
                (bytes(len(commands)) if live else commands))
    font = glyphs(with_percent=True)
    parts = [movies[0].data,movies[1].data,menu_art(),input_track(not live),opening.packet,
             material.player,material.companion,material.prison,material.hall,envelope,
             campaign_replay.hud_labels('dc'),b''.join(font.get(chr(i),bytes(7)) for i in range(128)),*audio_tracks()]
    data = bytearray(128)
    data[:4] = b'DCC1'
    for i,part in enumerate(parts):
        data.extend(bytes(-len(data)%32))
        struct.pack_into('<II',data,8+8*i,len(data),len(part))
        data.extend(part)
    print('ENG_DC bytes',len(data),'slots',*[len(x) for x in parts],flush=True)
    if len(data)>CAPACITY or len(parts)!=15:
        raise ValueError('Dreamcast session exceeds the locked slot')
    struct.pack_into('<I',data,4,len(data))
    return gears.session_image(template,cover_tile(),False).replace(SLOT,data.ljust(CAPACITY,b'\0'),1)


def run(mode,work):
    import subprocess,shlex,dc,sys
    from review_host import ssh_host
    from review_profile import profile
    gears.require_game()
    template = (work/'campaign-dc/Engrenagens.replay.elf').read_bytes()
    gears.check_template(template,False)
    probe = hex(dc.probe_address(template,b'_dc_trace'))
    host = ssh_host()
    files = ['dc_story_linux.py','dc_linux.py']
    if mode=='video':
        files = ['../tools/replay_capture.py','dc_record.py',*files]
    runner = '\n'.join((ROOT/'native'/file).read_text('utf-8') for file in files)
    def launch(target,image,check=False):
        command=shlex.join(['python3','-B','-u','-c',runner,target,probe])
        return subprocess.run(['ssh','-T','-o','BatchMode=yes','--',host,command],input=image,
                              stdout=subprocess.PIPE if check else None,check=True)
    if mode!='play':
        locked=launch('story-locked',template,True).stdout
        if b'DC_RESULT ticks=0 controls=0 state=0 seen=0 door=0 route=0 steps=0 difficulty=0 code=2' not in locked:
            raise RuntimeError('Expected a blocked standalone executable')
        print('ENG_LOCKED dc',flush=True)
    print('ENG_BUILD flycast',profile('flycast').label,flush=True)
    image=session(template,work,mode=='play')
    launch('play' if mode=='play' else 'story-'+mode,image)


if __name__=='__main__':
    import sys
    run(sys.argv[1],Path(sys.argv[2]))
