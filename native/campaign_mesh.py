"""HELE scene preparation for the full Steps replay. Never persist session data."""
from dataclasses import dataclass
import struct

import numpy as np
from PIL import Image

from character_content import character, animation_set
import dom
from dom_lods import simplify_body
from game_content import room
import marcus
from prison_lods import LODS, room_lod
from prison_block import block_lods
from prison_s02 import passage_lods


@dataclass(frozen=True)
class Detail:
    body: int
    companion: int
    accessory: int
    cells: int
    companion_accessory: int | None = None


# Triangle budgets before the bind and before sampling animation palettes.
PROFILES = {'n64': Detail(480, 280, 80, 2),
            'dc': Detail(768, 384, 120, 3),
            'gc': Detail(1200, 640, 180, 4)}


def colors(points, indices, body, pixels, surface, prop):
    # One diffuse sample at the face centre for the untextured diagnostic LOD.
    result = np.empty((len(indices), 3), dtype='u1')
    for region, mesh, source, coords, image in (
            (slice(None,prop[0]), surface, body[1], body[2], pixels),
            (slice(prop[0],None), *prop[1:])):
        hit, weights = marcus.nearest(mesh, source, points[indices[region]].mean(axis=1))
        uv = np.einsum('ij,ijk->ik', weights, coords[hit])
        x,y = ((uv%1)*image.shape[1::-1]).astype(int).T
        result[region] = np.rint(255*np.power(image[y,x,:3]/255., .82))
    return result


def actor(profile, companion, order, *, materials=None):
    if companion:
        *raw,rig,pixels = dom.source()
        body,rig,pixels = character('dom',raw,rig,pixels)
        points,indices = simplify_body(*body[:2],profile.companion)
    else:
        raw = marcus.package()
        pixels = np.asarray(marcus.decode_texture(raw,24389387,2048,2048,True,'Marcus diffuse'))[:,:,:3]
        body,rig,pixels = character('marcus',marcus.mesh(raw),marcus.skeleton(raw),pixels)
        points,indices = marcus.simplify(*body[:2],profile.body,vertex_limit=1400)
    accessory = profile.companion_accessory if companion else None
    points,indices,palette,skin,surface,prop = marcus.bind_character(
        body,rig,points,indices,profile.accessory if accessory is None else accessory)
    if materials is None:
        rgb = colors(points,indices,body,pixels,surface,prop)
    else:
        pages,uv = marcus.bake_islands(pixels,surface,body[1],body[2],points,indices,prop,small=companion)
        # Let the platform group faces by texture without changing bones or poses.
        indices = indices[materials.actor(companion,pages,uv)]
        rgb = np.zeros((len(indices),3),dtype='u1')
    if companion:
        t,r = animation_set('dom',rig,{'idle':dom.idle(rig)})['idle']
        poses = np.concatenate((marcus.quantize(r[::5,palette],4096).reshape(10,len(palette),9),
                                marcus.quantize(t[::5,palette],64)),axis=2).astype('<i2').tobytes()
        start = end = 0
        origin = tuple(map(round,dom.marker()))
    else:
        lengths,start,end,poses = marcus.player_motion(raw,rig,palette,True)
        if sum(lengths)!=348:
            raise ValueError('Unexpected motion bank')
        origin = (0,0,0)
    if len(points)>1400 or len(palette)>108 or len(indices)>2000:
        raise ValueError('LOD exceeds the scene vertex or palette capacity')
    vertices = b''.join(struct.pack(order+'6h8s',*row) for row in struct.iter_unpack('<6h8s',skin))
    faces = b''.join(struct.pack(order+'3H3Bx',*f,*color) for f,color in zip(indices,rgb,strict=True))
    return (struct.pack(order+'3H2B3h2x',len(points),len(indices),len(palette),start,end,*origin)
            +vertices+faces+np.frombuffer(poses,'<i2').astype(order+'i2').tobytes())


def architecture(profile, order, *, materials=None):
    # Use the loaded HELE grid topology. Keep the three sectors independent so
    # the backend can request them at different times.
    detail = LODS[-1]
    sectors = (room(room_lod(detail,connected=True)),
               room(next(passage_lods(details=(detail,)))),
               room(next(block_lods(details=(detail,),door=True))))
    result = bytearray()
    for index,sector in enumerate(sectors):
        if materials is not None:
            materials.sector(sector)
        model = sector.model
        result.extend(struct.pack(order+'H',len(model.submeshes)))
        for part,(light,layer) in zip(model.submeshes,sector.draw_settings,strict=True):
            cols,rows = min(part.cols,profile.cells),min(part.rows,profile.cells)
            corners = np.rint(model.positions[list(part.corners)]).astype(int).ravel()
            image = Image.fromarray(sector.textures[part.material]).convert('RGB')
            tile = np.asarray(image.resize((cols,rows),Image.Resampling.BOX))
            tint = np.minimum(255,tile.astype('i4')*light//128).astype('u1')
            result.extend(struct.pack(order+'9h4B',*corners,cols,rows,index==2 and layer==222,0))
            result.extend(tint.tobytes()+bytes(tint.size%2))
    return result
