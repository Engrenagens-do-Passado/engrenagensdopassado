"""Build the locked campaign and fill only the live, in-memory Dolphin image."""
import argparse
from pathlib import Path
import struct
import re

import gears
import campaign_replay as replay
from review_host import ssh_host

SLOTS = {'films': 16, 'menu': 3, 'opening': 6, 'walk': 13}
MIB = 1024**2


def blank(name):
    return (b'ENG:GC:CAMPAIGN:1:' + name.encode()).ljust(SLOTS[name]*MIB, b'\0')


def check(image):
    if image[28:32] != b'\xc2\x33\x9f\x3d' or any(image.count(blank(key)) != 1 for key in SLOTS):
        raise ValueError('Missing or populated GameCube campaign slot')


def bank(tag, chunks, limit):
    data = bytearray(32+8*len(chunks))
    for i, chunk in enumerate(chunks):
        if not chunk:
            raise ValueError('Empty campaign span')
        data.extend(bytes(-len(data)%32))
        struct.pack_into('>II', data, 32+8*i, len(data), len(chunk))
        data.extend(chunk)
    data.extend(bytes(-len(data)%2048))
    if len(data) > limit*MIB:
        raise ValueError(f'{tag} exceeds {limit} MiB ({len(data)} bytes)')
    struct.pack_into('>4sII', data, 0, tag, len(data), len(chunks))
    print('ENG_BANK', tag.decode(), len(chunks), len(data), flush=True)
    return data


def pcm(samples):
    import numpy as np
    raw = np.rint(np.clip(samples, -1, 1)*32767).astype('>i2').tobytes()
    return raw+bytes(-len(raw)%32)


def menu_data():
    from menu_assets import layers, music_samples, cue_samples
    from gc_movie import texture
    from scipy.signal import resample_poly
    yield from map(texture, layers())
    yield pcm(music_samples()[:22050*40])
    for _, _, stereo, gain in cue_samples():
        yield pcm(resample_poly(stereo.mean(axis=1), 1, 2)*gain)


def color(words):
    import numpy as np
    from gc_movie import tiled
    w = np.asarray(words, dtype=np.uint16)
    return tiled(0x8000 | (w&31)<<10 | (w&992) | (w>>10)&31)


def intro_data():
    import numpy as np
    import campaign_harness
    from gc_movie import tiled
    scene = campaign_harness.opening()
    yield from replay.opening('>', scene)
    captions = bytearray()
    for first, end, *glyphs in struct.iter_unpack('<HH64I', scene.captions):
        captions.extend(struct.pack('>HH',first,end))
        for g in glyphs:
            captions.extend(struct.pack('>HBB', g&65535, g>>16&255, g>>24))
    yield captions
    atlas = np.frombuffer(scene.font, '<u2').reshape(128,128)
    yield tiled(np.where(atlas, atlas|0x8000, 0))
    for a in scene.actors:
        words = np.frombuffer(a.texture, '<u2', 256)
        pixels = np.frombuffer(a.texture, 'u1', offset=512).reshape(240,256)
        yield color(words[pixels])
        yield b''.join(bytes(f[3:]) for f in struct.iter_unpack('<3H6B', a.faces))


def unpack4(data, shape):
    import numpy as np
    raw = np.frombuffer(data,'u1')
    return np.column_stack((raw&15,raw>>4)).reshape(shape)


def rig(packet, companion):
    """Keep the exact PS1 vertex order, island UVs, palettes and samples."""
    import numpy as np
    if companion:
        magic,n,m,bones,keys,*origin = struct.unpack_from('<4s4H3h',packet)
        if magic!=b'DOM1' or keys!=10:
            raise ValueError('Invalid companion')
        start = end = 0
        offset = 20+64+2*120*128
        table = np.frombuffer(packet,'<u2',32,20).reshape(2,16)
        indices = unpack4(packet[84:offset],(2,120,256))
        pages = b''.join(color(p[ix]) for p,ix in zip(table,indices,strict=True))
    else:
        magic,n,m,bones,_,keys = struct.unpack_from('<4s5H',packet)
        if magic!=b'MRC1' or keys!=348:
            raise ValueError('Invalid walk clip bank')
        start,end = packet[30:32]
        origin = [0,0,0]
        offset = 32+4*256*256*2
        pages = b''.join(color(page) for page in np.frombuffer(packet[32:offset],'<u2').reshape(4,256,256))
    result = bytearray(struct.pack('>3H2B3h2x',n,m,bones,start,end,*origin))
    for v in struct.iter_unpack('<6h8s',packet[offset:offset+20*n]):
        result.extend(struct.pack('>6h8s',*v))
    offset += 20*n
    uv = bytearray()
    # Stable material grouping reduces GX state changes without changing any face.
    triangles = struct.iter_unpack('<3H7sx',packet[offset:offset+14*m])
    for a,b,c,coords in sorted(triangles,key=lambda face:face[3][-1]):
        result.extend(struct.pack('>3H4x',a,b,c))
        uv.extend(coords)
    result.extend(np.frombuffer(packet,'<i2',12*keys*bones,offset+14*m).astype('>i2').tobytes())
    return result,uv,pages


def sectors(prison,hall):
    """Read the projected PS1 materials, including their cutouts and seam."""
    import numpy as np
    from gc_movie import tiled
    geometry = bytearray()
    textures = []
    # The last two ranges share sector 2. Keep the projected PS1 vista
    # until Walk has crossed the hall threshold.
    vista = struct.unpack_from('<I',prison,4)[0]-prison[19]
    full = struct.unpack_from('<I',hall,4)[0]
    if not 0<prison[17]<prison[19] or not 0<vista<256-full:
        raise ValueError('Invalid sector boundaries')
    for bank in (prison,hall):
        magic,count = struct.unpack_from('<4sI',bank)
        if magic!=b'S01A':
            raise ValueError('Unexpected room')
        palette = np.frombuffer(bank,'<u2',512,32).reshape(32,16)
        at = 32+1024+384*384
        pixels = unpack4(bank[1056:at],(384,768))
        ranges = [(0,bank[17]),(bank[17],bank[19]),(bank[19],count)] if bank is prison else [(0,count)]
        for first,end in ranges:
            if bank is prison:
                n = vista+full if first==bank[19] else end-first
                geometry.extend(struct.pack('>H',n))
                textures.append(struct.pack('>II',n,vista if first==bank[19] else 0))
            for i in range(first,end):
                *corners,x,y,u,v,cols,rows,page,clut,light,order = struct.unpack_from('<9h10B',bank,at+28*i)
                geometry.extend(struct.pack('>9h4B4x',*corners,1,1,int(bank is hall and order==222),0))
                w,h = u-x+1,v-y+1
                x += page%3*256
                y += 128 if page<3 else -128
                words = palette[clut,pixels[y:y+h,x:x+w]]
                words = np.pad(words,((0,-h%4),(0,-w%4)),mode='edge')
                rgb = 0x8000 | (words&31)<<10 | (words&992) | (words>>10)&31
                textures.append(struct.pack('>3I20x',w,h,light)+tiled(np.where(words,rgb,0)))
    return geometry,textures


def sound():
    import numpy as np
    import steps_audio as a
    scene = a.Level(a.ROOT,a.wretch.SCENE,a.wretch.SCENE_HASH)
    room = a.Level(a.ROOT,a.ROOM,a.ROOM_HASH)
    speech = a.Level(a.ROOT,a.intro_captions.LOCALIZED,a.intro_captions.CHECKSUM)
    floor = a.Level(a.ROOT,a.LEVEL,a.LEVEL_HASH)
    body = a.Level(a.ROOT,*a.BODY)
    tracks = [(0,1.,a.background(scene,room))]
    for at, _, name, _ in a.timed(a.intro_captions.dialogue(scene)):
        tracks.append((at,.9,a.wave(speech,name)))
    # Continue the room tone through the longer S02 path, beyond the 840-tick bed.
    wind = a.wave(room,'exterior_wind27')
    tracks.append((a.END-1,.23,np.resize(wind,round((125-a.END)*a.RATE))))
    yield pcm(a.mix(tracks,a.RATE))
    yield pcm(a.wave(a.Level(a.ROOT,*a.INTERFACE),'SplittingUp')*.62)
    for name in a.path_ui.LINES:
        yield pcm(a.wave(speech,name,export=a.path_ui.EXPORTS.get(name))*.9)
    for i in range(1,5):
        foot = a.wave(floor,f'Footsteps_Marcus_Tile0{i}')
        armour = a.wave(body,f'CogBodyWalk0{(4,1,3,5)[i-1]}')
        yield pcm(a.mix([(0,1.,foot),(.025,.3,armour)],a.RATE))


def walk_data(live):
    from steps_material import prepare
    scene = prepare(door=True)
    player,uv,skin = rig(scene.player,False)
    dom,other,jacket = rig(scene.companion,True)
    rooms,textures = sectors(scene.prison,scene.hall)
    yield replay.payload('gc',play=live,geometry=(player,dom,rooms))
    yield from sound()
    yield from (uv,skin,other,jacket)
    yield from textures


def session(image,live):
    import campaign_video
    from hud_font import glyphs
    from review_profile import profile
    gears.require_game()
    check(image)
    hw = profile('dolphin')
    print('ENG_BUILD',hw.emulator,hw.label,flush=True)
    font = glyphs(with_percent=True)
    common = [b''.join(font.get(chr(i),bytes(7)) for i in range(128)),hw.label.upper().encode()+b'\0']
    films = [m.data for m in campaign_video.prepare('gc')]
    from n64_menu import input_track
    sources = dict(films=(b'FIL1',common+films+[bytes([live])]),menu=(b'MNU1',[*menu_data(),input_track(not live)]),
                   opening=(b'OPN1',list(intro_data())),walk=(b'PLY1' if live else b'RPL1',list(walk_data(live))))
    result = bytearray(image)
    for name, (tag,chunks) in sources.items():
        at = image.index(blank(name))
        data = bank(tag,chunks,SLOTS[name])
        result[at:at+len(data)] = data
    return result


def launch(args):
    from gamecube import send
    gears.require_game()
    template = args.path.read_bytes()
    check(template)
    if args.mode=='check':
        return
    if args.mode=='locked':
        image = template
    else:
        image = session(template,args.mode in ('play','pad'))
    log = send(image,ssh_host(args.server),'campaign-'+args.mode)
    if args.mode=='locked':
        if 'ENG_LOCKED' not in log or 'ENG_CLIP' in log:
            raise ValueError('GameCube image started without a session')
    elif args.mode=='pad':
        replay.verify_pad(log)
    elif args.mode!='play':
        verify(log)


def verify(log):
    from review_profile import profile
    hardware = profile('dolphin')
    if re.findall(r'^ENG_BUILD ([^\r\n]+)',log,re.M)!=[f'{hardware.emulator} {hardware.label}']:
        raise ValueError('Unexpected Dolphin hardware profile')
    replay.verify(log)
    if 'ENG_FAIL' in log or 'ENG_LOCKED' in log:
        raise ValueError('GameCube campaign aborted')
    markers = ('ENG_HVID file=EPIC.HVD frames=143','ENG_MOVIE end=0 presented=143 dropped=0',
               'ENG_HVID file=MGS.HVD frames=212','ENG_MOVIE end=1 presented=212 dropped=0',
               'ENG_MENU page=1 ','ENG_MENU page=2 ','ENG_MENU page=11 ','ENG_MENU page=12 ',
               'ENG_MENU page=13 ','ENG_MENU end difficulty=1','ENG_OPENING end=1643 captions=2047',
               'ENG_SCENE ticks=2064 presented=2064 dropped=0 door=74')
    at = -1
    for marker in markers:
        if log.count(marker)!=1 or log.index(marker)<=at:
            raise ValueError('Missing or out-of-order marker '+marker)
        at = log.index(marker)
    cameras = re.findall(r'ENG_POI tick=(\d+) yaw=(\d+) tilt=(-?\d+) mask=(\d+) look=(\d+)', log)
    if [tuple(map(int,row)) for row in cameras] != [(1096,28104,9,0,1),(1171,14185,-934,3,12),
                                                    (1208,17180,-693,0,11),(1219,30580,89,0,0)]:
        raise ValueError('S02 camera differs from the verified interest trace')
    from campaign_memory import MemoryProfile
    samples = [(int(phase),dict(ram=int(ram),fps10=int(fps))) for phase,fps,ram in
               re.findall(r'ENG_STATS phase=(\d+) fps10=(\d+) ram=(\d+)',log)]
    return MemoryProfile(24*MIB,24*MIB).summarize(samples,(1,2,3,4))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('pack','check','locked','play','pad','test','video'))
    parser.add_argument('path',type=Path)
    parser.add_argument('--server')
    args = parser.parse_args()
    if args.mode=='pack':
        gears.require_game()
        args.path.mkdir(parents=True,exist_ok=True)
        for name in SLOTS:
            (args.path/(name+'.bin')).write_bytes(blank(name))
    else:
        launch(args)
