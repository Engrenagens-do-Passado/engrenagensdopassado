"""Big-endian N64 adapter. All converted game content lives only in the launch stream."""
import struct
import subprocess
import sys
from pathlib import Path
import numpy as np

from campaign_harness import OPENING, CAPTIONS, opening, soundtrack, gameplay_sounds
import n64_menu
import campaign_replay

# The launcher puts its selected backend first. Direct tests use the sibling checkout.
sys.path.append(str(Path(__file__).resolve().parents[3]/'helworks/helengine-n64/tools/harness'))

SIZES = {'stage.bin': 896*1024, 'poses.bin': 43*1024*1024, 'opening.wav64': 2432*1024}
SIZES.update({'EPIC.HVD': 896*1024, 'MGS.HVD': 896*1024})
SIZES.update(n64_menu.SLOTS)
SIZES.update({'play.bin': campaign_replay.LIMIT, 'hud.bin': 64*1024})
# PC score tail, ambience, four footfalls, route prompt and five voice clips.
PLAY_KIB = (1408,176,32,32,32,32,200,416,192,80,160,128)
SIZES.update({f'play{i}.wav64': n*1024 for i,n in enumerate(PLAY_KIB)})


def blank(name):
    return ('ENG:N64:CAMPAIGN:'+name).encode().ljust(SIZES[name], b'\0')


def swap(data):
    return np.frombuffer(data, '<u2').byteswap().tobytes()


def tiles(texture, raw):
    """Group whole triangles into TMEM windows. Retain source indices for phase-out."""
    faces = list(struct.iter_unpack('<3H6B', raw))
    image = np.frombuffer(texture, np.uint8, offset=512).reshape(240, 256)
    groups = {}
    for i, face in enumerate(faces):
        u, v = face[3::2], face[4::2]
        # Wide surfaces sharing a material should not lower the resolution of small ones.
        size = max((max(u)-min(u))//64, (max(v)-min(v))//32)
        key = ((min(u)+max(u))//96, (min(v)+max(v))//56, size)
        groups.setdefault(key, []).append(i)
    for group in groups.values():
        if len(group) > 1024:
            raise ValueError('Split the N64 draw batch')
        uv = np.array([faces[i][3:] for i in group]).reshape(-1, 3, 2)
        x, y = uv.min(axis=(0, 1))
        w, h = uv.max(axis=(0, 1))-[x, y]+1
        if y+h > 240:
            raise ValueError('Cinematic UV outside the source page')
        # CI8 leaves 2048 bytes for texels next to the TLUT. Match the crop aspect.
        width = min(256, ((int(w)+7)//8)*8)
        if width*h > 2048:
            width = min(width, max(8, round((2048*w/h)**.5/8)*8))
        height = min(int(h), 2048//width)
        sx = np.rint(np.linspace(x, x+w-1, width)).astype(int)
        sy = np.rint(np.linspace(y, y+h-1, height)).astype(int)
        tile = image[np.ix_(sy, sx)]
        uv = np.rint((uv-[x, y])*[width-1, height-1]/np.maximum(1, [w-1, h-1])).astype(int)
        data = bytearray(struct.pack('>4H', width, height, len(group), 0))
        data += tile.tobytes()
        for i, coords in zip(group, uv):
            data += struct.pack('>3H6BH2x', *faces[i][:3], *coords.flat, i)
        yield data


def convert(source):
    stage = bytearray(struct.pack('>4s3I', b'ENG1', OPENING.ticks, len(source.actors), CAPTIONS))
    stage += swap(source.cameras)
    for line in range(CAPTIONS):
        p = line*260
        stage += swap(source.captions[p:p+4])
        for glyph in struct.iter_unpack('<HBB', source.captions[p+4:p+260]):
            stage += struct.pack('>HBB', *glyph)
    stage += bytes(-len(stage)%8)
    stage += ((np.frombuffer(source.font, '<u2') & 31)*255//31).astype('u1').tobytes()
    motion = bytearray()
    for actor in source.actors:
        blocks = list(tiles(actor.texture, actor.faces))
        skin = np.frombuffer(actor.vertices, np.uint8).reshape(-1, 20).copy()
        skin[:, :12] = skin[:, :12].reshape(-1, 6, 2)[:, :, ::-1].copy().reshape(-1, 12)
        # PS1 multiplies at 128, Tiny3D at 255. Split the gain between palette and shade.
        words = np.frombuffer(actor.texture[:512], '<u2')
        r, g, b = (np.minimum(31, ((words >> shift) & 31)*3//2) for shift in (0, 5, 10))
        palette = ((r<<11) | (g<<6) | (b<<1) | 1).astype('>u2').tobytes()
        body = palette+skin.tobytes()+bytes(-skin.nbytes%8)+b''.join(blocks)
        stage += struct.pack('>I6H4B3I', 32+len(body), *actor.header[1:], len(motion), len(blocks), 0)
        stage += body
        motion += swap(actor.poses)
    return bytes(stage), bytes(motion)


def wave64(rate, samples):
    from n64_movie import pcm16
    return pcm16(rate, (np.clip(samples, -1, 1)*32767).astype('>i2').tobytes())


def frames(source, stage, compiler):
    """Run the shared skinning and visibility code once, entirely through pipes."""
    material = bytearray(source.cameras)
    offset = (16 + len(source.cameras) + len(source.captions) + 16384 + 7) & ~7
    for actor in source.actors:
        size, groups = struct.unpack_from('>I20xI', stage, offset)
        material += struct.pack('<I6H4B', *actor.header) + actor.vertices + actor.poses
        material += struct.pack('<I', groups)
        pos = offset + 544 + ((len(actor.vertices)+7)&~7)
        for _ in range(groups):
            w, h, count = struct.unpack_from('>3H', stage, pos)
            material += struct.pack('<2I', pos, count)
            pos += 8+w*h
            for _ in range(count):
                material += struct.pack('<3H6BH', *struct.unpack_from('>3H6BH', stage, pos))
                pos += 16
        offset += size
        if pos != offset:
            raise ValueError('Inconsistent N64 material layout')
    result = subprocess.run([str(compiler)], input=material, stdout=subprocess.PIPE, check=True).stdout
    offsets = np.frombuffer(result, '>u4', OPENING.ticks+1)
    sizes = np.diff(offsets.astype(np.int64))
    if (offsets[0] != offsets.nbytes or offsets[-1] != len(result) or
            np.any(offsets % 8) or sizes.min() < 0 or sizes.max() > 64*1024):
        raise ValueError('Invalid N64 opening frame boundaries')
    print(f'ENG_FRAMES bytes={len(result)} peak={sizes.max()} ticks={len(sizes)}', flush=True)
    return result


def gameplay(replay):
    from campaign_mesh import Detail, actor, architecture
    from n64_materials import Materials
    profile = Detail(624,384,144,1,96)
    materials = Materials()
    player = actor(profile,False,'>',materials=materials)
    companion = actor(profile,True,'>',materials=materials)
    rooms = architecture(profile,'>',materials=materials)
    data = campaign_replay.payload('n64',play=not replay,geometry=(player,companion,rooms))
    return materials.attach(data)


def session(rom, movie_folder=None, helworks=None, *, studios_only=False, replay_menu=False,
            campaign=False, full_campaign=False):
    from campaign_video import prepare
    movies = prepare('n64', movie_folder, helworks)
    if studios_only:
        report = {}
        payload = {'menu.bin': b'HVID'}
    else:
        scene = opening()
        stage, _ = convert(scene)
        compiler = Path(__file__).resolve().parents[1]/'output/n64'/(
            'n64_frames-2064.exe' if full_campaign else 'n64_frames.exe')
        motion = frames(scene, stage, compiler)
        report = scene.manifest()
        payload = {'stage.bin': stage, 'poses.bin': motion, 'opening.wav64': wave64(*soundtrack())}
        payload.update(n64_menu.payload(wave64, replay_menu))
        payload['play.bin'] = gameplay(campaign)
        payload['hud.bin'] = n64_menu.game_hud()
        for i,(rate,samples) in enumerate(gameplay_sounds(62 if campaign else 0)):
            payload[f'play{i}.wav64'] = wave64(rate,samples)
    report['bytes'] = {}
    report['movies'] = [movie.receipt() for movie in movies]
    payload.update((movie.name, movie.data) for movie in movies)
    unused = set(SIZES)-{'menu.bin','EPIC.HVD','MGS.HVD'} if studios_only else set()
    if payload.keys() != SIZES.keys()-unused:
        raise ValueError('Incomplete cartridge payload')
    for name, data in payload.items():
        slot = blank(name)
        if len(data) > len(slot) or rom.count(slot) != 1:
            raise ValueError(f'{name} requires {len(data)} bytes in a unique {len(slot)}-byte slot')
        report['bytes'][name] = len(data)
        rom = rom.replace(slot, data.ljust(len(slot), b'\0'), 1)
    return rom, report
