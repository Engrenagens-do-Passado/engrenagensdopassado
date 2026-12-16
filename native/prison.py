"""PS1 upload adapter for the smallest Helengine S01 grid LOD."""
import struct

import numpy as np
from PIL import Image

from gears import ROOM_BYTES
from prison_lods import LODS, room_lod

# Placement on the PS1 texture pages is independent of the model.
PLACEMENT = {
    'windows': (0,0,0),
    'front': (0,0,128),
    'exit': (1,0,0),
    'end': (1,128,0),
    'pillar': (1,0,128),
    'door': (1,48,128),
    'heater': (1,160,128),
    'floor': (2,0,0),
    'roof': (2,0,192),
    'side': (3,0,0),
    'back': (3,128,0),
    'rubble': (4,0,0),
    'ceiling': (4,128,0),
    'arch': (5,0,0),
    'metal': (5,128,0),
    'outside': (1,160,192),
}


def encode(model, tiles, draw_settings, source_count, mode):
    # Six texture pages occupy the free 192 x 384 VRAM words. The upper
    # three pages use only their bottom halves, below the HUD and font.
    atlas = np.zeros((384,768),dtype=np.uint8)
    colors = np.zeros((32,16),dtype='<u2')
    occupied = np.zeros_like(atlas)
    if mode not in (0,1,2,3) or len(tiles)>32 or not 0<len(model.submeshes)<=128:
        raise ValueError('Invalid PS1 room profile')
    for index,(name,rgba) in enumerate(tiles.items()):
        page,x,y = PLACEMENT[name]
        h,w = rgba.shape[:2]
        if x+w>256 or y+h>(128 if page>=3 else 256):
            raise ValueError('S01 tile crosses its page boundary: '+name)
        x += (page%3)*256
        if page<3:
            y += 128
        if occupied[y:y+h,x:x+w].any() or x+w>768 or y+h>384:
            raise ValueError('Overlapping S01 atlas tile '+name)
        occupied[y:y+h,x:x+w] = 1
        rgb = rgba[:,:,:3].copy()
        mask = rgba[:,:,3]>=108
        rgb[~mask] = [18,18,17]
        q = Image.fromarray(rgb).quantize(colors=15)
        col = np.asarray(q.getpalette()[:45],dtype=np.uint16).reshape(-1,3)
        col = np.clip((col+4)//8,1,31)
        colors[index,1:len(col)+1] = col[:,0]+(col[:,1]<<5)+(col[:,2]<<10)
        atlas[y:y+h,x:x+w] = np.where(mask,np.asarray(q)+1,0)
    packed = (atlas[:,::2] | (atlas[:,1::2]<<4)).tobytes()
    count = model.indices.size//3
    patches = []
    for part,(brightness,order) in zip(model.submeshes,draw_settings,strict=True):
        name = part.material
        if not (0<part.cols<=12 and 0<part.rows<=8 and part.count==6*part.cols*part.rows):
            raise ValueError('Unsupported S01 surface grid')
        h,w = tiles[name].shape[:2]
        page,x,y = PLACEMENT[name]
        if page>=3:
            y += 128
        xyz = np.rint(model.positions[list(part.corners)]).astype(int)
        clut = list(tiles).index(name)
        patches.append(struct.pack('<9h10B',*xyz.ravel(),x,y,x+w-1,y+h-1,
                                   part.cols,part.rows,page,clut,brightness,order))
    if count != sum(p[22]*p[23]*2 for p in patches):
        raise ValueError('Expected a regular room grid')
    data = (struct.pack('<4s3I',b'S01A',len(patches),count,source_count)
            +struct.pack('<B15x',mode)+colors.tobytes()+packed+b''.join(patches))
    if len(data)>ROOM_BYTES:
        raise ValueError('S01 geometry exceeds the room slot')
    print('S01: %d source triangles -> %d triangles, %d patches, %d bytes' %
          (source_count,count,len(patches),len(data)))
    return data.ljust(ROOM_BYTES,b'\0')


def room_data(mode=0):
    lod = room_lod(LODS[-1])
    return encode(lod.model,lod.textures,lod.draw_settings,lod.source_count,mode)
