"""Adapt the smallest Dom mesh and the original COG idle to the PS1 packet."""
import struct

import numpy as np
from PIL import Image

import dom
import marcus
from dom_lods import simplify_body
from gears import DOM_BYTES


def textures(pages):
    palettes = []
    packed = []
    for page in pages:
        reduced = Image.fromarray(page).quantize(colors=16)
        rgb = np.array(reduced.getpalette()[:48],dtype='<u2').reshape(16,3)
        r,g,b = np.clip((rgb+4)//8,1,31).T
        palettes.append((r|(g<<5)|(b<<10)).astype('<u2').tobytes())
        pixels = np.asarray(reduced)
        packed.append((pixels[:,::2]|(pixels[:,1::2]<<4)).tobytes())
    return b''.join(palettes+packed)


def dom_data():
    from character_content import character, animation_set
    *raw,rig,pixels = dom.source()
    body,rig,pixels = character('dom',raw,rig,pixels)
    pos,faces,uv,bones,weights = body
    points,tri = simplify_body(pos,faces,384)
    points,tri,palette,vertices,scene,prop = marcus.bind_character(
        (pos,faces,uv,bones,weights),rig,points,tri,96)
    if len(points)>320 or len(tri)>480 or len(palette)>80:
        raise ValueError('Dom exceeds the PS1 character buffer')
    pages,slots = marcus.bake_islands(pixels,scene,faces,uv,points,tri,prop,small=True)
    polygons = b''.join(struct.pack('<3H7Bx',*face,*tex) for face,tex in zip(tri,slots))
    t,r = animation_set('dom',rig,{'idle':dom.idle(rig)})['idle']
    # Ten samples of the 50-tick cycle. Runtime interpolates and skins both
    # the body and the hand attachment, using a clock independent of Marcus.
    poses = np.concatenate((marcus.quantize(r[::5,palette],4096).reshape(10,len(palette),9),
                            marcus.quantize(t[::5,palette],64)),axis=2)
    x,y,z = map(round,dom.marker())
    header = struct.pack('<4s4H3h2x',b'DOM1',len(points),len(tri),len(palette),len(poses),x,y,z)
    data = header+textures(pages)+vertices+polygons+poses.astype('<i2').tobytes()
    if len(data)>DOM_BYTES:
        raise ValueError('Dom exceeds the PS1 launcher slot')
    print(f'Dom: {len(points)} vertices, {len(tri)} triangles, {len(palette)} joints, {len(data)} bytes')
    return data.ljust(DOM_BYTES,b'\0')
