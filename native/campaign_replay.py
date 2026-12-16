"""Full Steps diagnostics. Build templates without game data, populate only in RAM."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shlex
import struct
import subprocess

import gears
from review_host import ssh_host

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 896*1024
SLOT = b'ENG:CAMPAIGN:REPLAY:3'.ljust(LIMIT,b'\0')
STAGE_LIMIT = 384*1024
MOTION_LIMIT = 2560*1024
STAGE = b'ENG:CAMPAIGN:STAGE:3'.ljust(STAGE_LIMIT,b'\0')
MOTION = b'ENG:CAMPAIGN:MOTION:3'.ljust(MOTION_LIMIT,b'\0')
CONTROL_SHA = 'b7a9679d23e640a85e37083e7cfa3125dd372aafde10e5f74f3df134df66aaae'
RESULT = re.compile(r'ENG_PROBE end ticks=(\d+) controls=(\d+) state=(\d+) frames=(\d+) seen=(\d+) tris=(\d+) ok=(\d+)')


def hud_font_bytes():
    from hud_font import glyphs
    glyph = glyphs()
    return b''.join(glyph.get(chr(i),bytes(7)) for i in range(128))


def prepare(work, platform):
    gears.require_game()
    work.mkdir(parents=True,exist_ok=True)
    cover = gears.blank_slot(False)
    font = hud_font_bytes()
    if platform=='n64':
        fs = work/'filesystem'
        fs.mkdir(exist_ok=True)
        (fs/'gears.bin').write_bytes(cover)
        (fs/'replay.bin').write_bytes(SLOT)
        (fs/'stage.bin').write_bytes(STAGE)
        (fs/'motion.bin').write_bytes(MOTION)
        (fs/'font.bin').write_bytes(font)
    else:
        (work/'replay.bin').write_bytes(cover+font+STAGE+MOTION+SLOT)


def hud_labels(platform):
    from path_ui import labels_for
    from unicodedata import normalize
    triggers,buttons={
        'n64':(('Z','R'),('D DOWN','D UP','B')),
        'gc':(('L','R'),('Y','Z','X')),
        'dc':(('L','R'),('Y','B','X')),
    }[platform]
    rows=labels_for(triggers=triggers,buttons=buttons)
    if len(rows)!=19:
        raise ValueError('Expected 19 campaign labels')
    result=bytearray()
    for label,_,_ in rows:
        value=normalize('NFKD',label.upper()).encode('ascii','ignore')
        if not value or len(value)>=96:
            raise ValueError('Invalid HUD label size')
        result.extend(value.ljust(96,b'\0'))
    return bytes(result)


def payload(platform,play=False,movie=False,*,geometry=None):
    import door
    import interest
    from campaign_mesh import PROFILES, actor, architecture
    profile = PROFILES[platform]
    order = '<' if platform=='dc' else '>'
    if play:
        inputs=bytes(2064*8)
    else:
        inputs,_ = door.controls(door.recording())
        if len(inputs)!=2064*8 or sha256(inputs).hexdigest()!=CONTROL_SHA:
            raise ValueError('Unexpected OBS controls')
    track = interest.flyby().packet(order)
    if geometry is None:
        player = actor(profile,False,order)
        dom = actor(profile,True,order)
        rooms = architecture(profile,order)
    else:
        player,dom,rooms = geometry
    labels = hud_labels(platform)
    size = 8+len(track)+len(inputs)+len(player)+len(dom)+len(rooms)+len(labels)
    if size>LIMIT or len(track)!=2504:
        raise ValueError('Full scene exceeds the device slot or wrong camera track')
    print(f'ENG_LOD {platform} player={len(player)} companion={len(dom)} rooms={len(rooms)} bytes={size}',flush=True)
    return (struct.pack(order+'4sI',b'VID3' if movie else b'PLY3' if play else b'RPL3',size)+track+inputs+player+dom+rooms+labels).ljust(LIMIT,b'\0')


def opening(order, source=None):
    """Keep both frames of every interpolation pair addressable in native order."""
    import numpy as np
    from campaign_harness import opening as scene
    source = source or scene()
    def native16(data):
        return np.frombuffer(data,'<i2').astype(order+'i2').tobytes()
    stage = bytearray(native16(source.cameras))
    motion = bytearray()
    for actor in source.actors:
        skin = b''.join(struct.pack(order+'6h8s',*v) for v in struct.iter_unpack('<6h8s',actor.vertices))
        palette = np.frombuffer(actor.texture,'<u2',count=256)
        pixels = np.frombuffer(actor.texture,'u1',offset=512).reshape(240,256)
        facets = bytearray()
        for i,j,k,u,v,s,t,h,q in struct.iter_unpack('<3H6B',actor.faces):
            texel = palette[pixels[(v+t+q)//3,(u+s+h)//3]]
            rgb = [int((texel>>shift)&31)*8 for shift in (0,5,10)]
            facets.extend(struct.pack(order+'3H3Bx',i,j,k,*rgb))
        stage.extend(struct.pack(order+'I6H4BI',24+len(skin)+len(facets),*actor.header[1:],len(motion)))
        stage.extend(skin+facets)
        stage.extend(bytes(-len(stage)%4))
        motion.extend(native16(actor.poses))
    if len(stage)>STAGE_LIMIT or len(motion)>MOTION_LIMIT:
        raise ValueError(f'Opening overflow: {len(stage)} + {len(motion)}')
    print(f'ENG_OPENING stage={len(stage)} motion={len(motion)}',flush=True)
    return bytes(stage).ljust(STAGE_LIMIT,b'\0'),bytes(motion).ljust(MOTION_LIMIT,b'\0')


def session(template,platform,play=False,movie=False):
    from menu_assets import cover_tile
    if any(template.count(tag)!=1 for tag in (SLOT,STAGE,MOTION)):
        raise ValueError('Expected one blank diagnostic slot')
    data = gears.session_image(template,cover_tile(),False)
    stage,motion = opening('<' if platform=='dc' else '>')
    return data.replace(STAGE,stage,1).replace(MOTION,motion,1).replace(SLOT,payload(platform,play,movie),1)


def verify_actions(log):
    if re.findall(r'ENG_FLOW opening=(\d+) stage=(\d+)\b',log)!=[('1643','3')]:
        raise ValueError('Expected one gameplay handoff at tick 1643')
    if re.findall(r'ENG_ACTIONS mask=(\d+) hud=(\d+)\b',log)!=[('31','317213414')]:
        raise ValueError('Action checks or HUD state differ from the 2064-tick reference')


def verify_ps1(log):
    verify_actions(log)
    # The PS1 may render fewer pictures at 100% CPU. Compare simulation ticks.
    markers = ('ENG_MENU loading difficulty=', 'ENG_CAMPAIGN opening ',
               'ENG_FLOW opening=1643 stage=3',
               'ENG_STEPS handoff tick=1643 ', 'ENG_REPLAY ticks=2064 controls=3346998816 state=4244293899',
               'ENG_ACTIONS mask=31 hud=317213414',
               'ENG_OBS end hud=1 ticks=2064 hash=3346998816 dropped=0')
    offset = 0
    for marker in markers:
        pos = log.find(marker,offset)
        if pos<0 or log.count(marker)!=1:
            raise ValueError('Missing, duplicated or out-of-order DuckStation marker: '+marker)
        offset = pos+len(marker)


def verify(log):
    verify_actions(log)
    matches = RESULT.findall(log)
    if len(matches)!=1:
        raise ValueError('Missing or duplicate diagnostic result')
    ticks,controls,state,frames,seen,tris,ok = map(int,matches[0])
    if (ticks,controls,state,frames,seen,ok)!=(2064,3346998816,4244293899,2064,31,1) or tris<frames:
        raise ValueError('Invalid controls, simulation state or scene coverage')


def verify_pad(log):
    phases=re.findall(r'ENG_PAD phase=(\d+) actions=(\d+) tick=(\d+)\b',log)
    if phases[:2]!=[('1','0','0'),('2','0','0')] or ('3','3','1643') not in phases[2:]:
        raise ValueError('Live controller did not reach the game through the menu')


def run(platform,path,host,play=False,pad=False,movie=False):
    play=play or pad
    if (play and platform not in ('dc','gc')) or (movie and platform not in ('n64','dc','gc')):
        raise ValueError('Live input is available here for Dreamcast and GameCube')
    gears.require_game()
    if platform=='ps1':
        verify_ps1(path.read_text(errors='replace'))
        print('DuckStation: 2064 controls=3346998816 state=4244293899 actions=31 hud=317213414')
        return
    if platform=='host':
        data = session((path.parent/'replay.bin').read_bytes(),'dc')
        result = subprocess.run([path],input=data,stdout=subprocess.PIPE,check=True)
        log = result.stdout.decode()
    else:
        template = path.read_bytes()
        gears.check_template(template,False)
        image = session(template,platform,play,movie)
        host = ssh_host(host)
        if platform=='n64':
            import n64
            if not template.startswith(n64.ROM_MAGIC) or 'ENG_N64 blocked' not in n64.run_remote(host,template,'locked'):
                raise ValueError('Invalid or unlocked diagnostic cartridge')
            if movie:
                from review_profile import profile
                runner=(ROOT/'tools/replay_capture.py').read_text('utf-8')+'\n'+Path(n64.__file__).with_name('n64_linux.py').read_text('utf-8')
                command=shlex.join(['python3','-B','-c',runner,'replay',profile('gopher64').filter('scale=640:480,setsar=1')])
                result=subprocess.run(['ssh','-T','-o','BatchMode=yes','--',host,command],input=image,stdout=subprocess.PIPE)
                log=result.stdout.decode(errors='replace')
                if result.returncode:raise RuntimeError(log[-1000:])
            else:
                log = n64.run_remote(host,image,'replay')
        else:
            prefix = []
            if platform=='dc':
                from dc import probe_address
                script = Path(__file__).with_name('dc_linux.py').read_bytes()
                args = ['play'] if play and not pad else [
                    'pad' if pad else 'replay',hex(probe_address(image,b'_campaign_dc'))]
            else:
                script = (ROOT/'tools/dolphin.py').read_bytes()
                prefix = [] if play and not pad else ['xvfb-run','-a','-s','-screen 0 800x600x24']
                args = ['pad' if pad else 'play-dol' if play else 'replay',str(len(image))]
            if movie:
                from review_profile import profile
                script=(ROOT/'tools/replay_capture.py').read_bytes()+b'\n'+script
                args[0]='movie'
                args.append(profile('flycast' if platform=='dc' else 'dolphin').filter('scale=640:480,setsar=1'))
            # Flycast binds stdin itself. Python buffered reads of a script
            # prefix can consume the first bytes of the ELF before bwrap runs.
            command = shlex.join([*prefix,'python3','-B','-c',script.decode('utf-8'),*args])
            result = subprocess.run(['ssh','-T','-o','BatchMode=yes','--',host,command],
                                    input=image,stdout=subprocess.PIPE)
            log = result.stdout.decode(errors='replace')
            if result.returncode:
                raise RuntimeError(f'{platform} replay failed: {log[-1500:]}')
    print(log,flush=True)
    if pad:
        verify_pad(log)
    elif not play:
        verify(log)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('pack','run','play','pad','movie'))
    parser.add_argument('platform',choices=('host','ps1','n64','dc','gc'))
    parser.add_argument('path',type=Path)
    parser.add_argument('--host')
    args = parser.parse_args()
    if args.action=='pack':
        prepare(args.path,args.platform)
    else:
        run(args.platform,args.path,args.host,args.action in ('play','pad'),args.action=='pad',args.action=='movie')
