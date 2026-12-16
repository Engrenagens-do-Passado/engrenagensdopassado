"""PS1 upload adapter for the smallest Helengine S01 grid LOD."""
import struct

import numpy as np
from PIL import Image

from gears import ROOM_BYTES
from prison_lods import LODS, room_lod
from game_content import room as load_room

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


def encode(model, tiles, draw_settings, source_count, mode, layout=PLACEMENT, seam=0, vista=None):
    # Six texture pages occupy the free 192 x 384 VRAM words. The upper
    # three pages use only their bottom halves, below the HUD and font.
    atlas = np.zeros((384,768),dtype=np.uint8)
    colors = np.zeros((32,16),dtype='<u2')
    occupied = np.zeros_like(atlas)
    if mode not in range(9) or len(tiles)>32 or not 0<len(model.submeshes)<=128:
        raise ValueError('Invalid PS1 room profile')
    if not 0<=seam<len(model.submeshes) or ((mode in (2,4,5,6))!=bool(seam)):
        raise ValueError('Invalid passage boundary')
    for index,(name,rgba) in enumerate(tiles.items()):
        page,x,y = layout[name]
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
        page,x,y = layout[name]
        if page>=3:
            y += 128
        xyz = np.rint(model.positions[list(part.corners)]).astype(int)
        clut = list(tiles).index(name)
        patches.append(struct.pack('<9h10B',*xyz.ravel(),x,y,x+w-1,y+h-1,
                                   part.cols,part.rows,page,clut,brightness,order))
    # Keep the real hall in the same draw list as the passage. The first
    # hall patch index lives in the spare header byte after the tour marker.
    boundary = 0
    if vista is not None:
        boundary = len(patches)
        for part,(light,order) in zip(vista.model.submeshes,vista.draw_settings,strict=True):
            name=part.material
            if name in ('entry','return','ground','roof','lintel','archway','cellDoor','doorShade'):
                continue
            xyz=np.rint(vista.model.positions[list(part.corners)]).astype(int)
            # Only the front faces of the gallery columns are visible here.
            if name=='pillar' and xyz[0,0]==xyz[1,0]:
                continue
            name={'south':'north','pillar':'north','walkway':'north',
                  'stone':'brick','rubble':'broken'}.get(name,name)
            page,x,y=layout[name]
            h,w=tiles[name].shape[:2]
            if page>=3:
                y+=128
            # Keep the same world corners, but subdivide less at this distance.
            cols,rows=(part.cols+1)//2,(part.rows+1)//2
            patches.append(struct.pack('<9h10B',*xyz.ravel(),x,y,x+w-1,y+h-1,
                                       cols,rows,page,list(tiles).index(name),light,order))
            count+=cols*rows*2
        if not boundary<len(patches)<=128:
            raise ValueError('Invalid hall visibility range')
    if count != sum(p[22]*p[23]*2 for p in patches):
        raise ValueError('Expected a regular room grid')
    data = (struct.pack('<4s3I',b'S01A',len(patches),count,source_count)
            +struct.pack('<BBxB12x',mode,seam,boundary)+colors.tobytes()+packed+b''.join(patches))
    if len(data)>ROOM_BYTES:
        raise ValueError('S01 geometry exceeds the room slot')
    print(('S02 block' if mode>=7 else 'S01+S02' if seam else 'S01')+': %d source triangles -> %d triangles, %d patches, %d bytes' %
          (source_count,count,len(patches),len(data)))
    return data.ljust(ROOM_BYTES,b'\0')


def block_lod(door=False):
    from prison_block import block_lods
    return load_room(next(block_lods(details=LODS[-1:],door=door)))


def block_data(mode=7, block=None):
    block=block or block_lod(door=mode==8)
    layout={
        'north':(0,0,0),'south':(0,0,128),'far':(1,0,0),'archway':(1,0,192),
        'brick':(1,128,192),'paving':(2,0,0),'vault':(2,0,160),
        'entry':(3,0,0),'broken':(3,128,0),'pillar':(4,0,0),
        'rail':(4,32,0),'walkway':(4,32,32),'stone':(4,32,64),
        'cap':(4,160,0),'rubble':(4,160,48),'return':(5,0,0),
        'ground':(5,64,0),'lintel':(5,128,0),'roof':(5,192,0),
        'cellDoor':(5,0,64),'doorShade':(5,64,64),
    }
    return encode(block.model,block.textures,block.draw_settings,block.source_count,mode,layout)


def room_data(mode=0, block=None):
    if mode in (2,4,5,6):
        return connected_data(mode,block)
    lod = load_room(room_lod(LODS[-1]))
    return encode(lod.model,lod.textures,lod.draw_settings,lod.source_count,mode)


def connected_data(mode,block=None):
    """Keep both rooms in the same VRAM bank, including the return view."""
    from dataclasses import replace
    from helengine_assets import Model
    from prison_s02 import passage_lods
    hall = load_room(room_lod(LODS[-1],connected=True))
    passage = load_room(next(passage_lods(details=LODS[-1:])))
    tiles = {}
    layout = {
        's02glass':(1,0,0), 's02grid':(2,0,0),
        's02floor':(3,128,0), 's02roof':(4,0,0),
        's02in':(4,128,0), 's02out':(5,0,0),
        's02post':(3,64,0),
    }
    # Three complete pages and three half pages at half resolution.
    bases = [(0,0,0),(0,128,0),(0,0,128),(0,128,128),(0,128,192),(3,0,0)]
    for name,rgba in hall.textures.items():
        page,x,y = PLACEMENT[name]
        h,w = rgba.shape[:2]
        image = Image.fromarray(rgba).resize((w//2,h//2),Image.Resampling.BOX)
        tiles[name] = np.asarray(image)
        p,dx,dy = bases[page]
        if page==5:
            x,y = y,x
        layout[name] = (p,dx+x//2,dy+y//2)
    tiles.update(passage.textures)
    # Two unused strips and the former backdrop square. No additional VRAM
    # or palette pages are needed for the view through the open door.
    block=block or block_lod()
    for name,page,x,y,w,h in (
            ('far',5,128,0,128,96),('rail',5,128,96,128,32),
            ('paving',1,0,192,128,64),('cap',1,128,192,64,64),('brick',1,192,192,64,64),
            ('vault',2,0,192,128,64),('broken',2,128,192,64,64),('north',2,192,192,64,64)):
        layout[name]=(page,x,y)
        tiles[name]=np.asarray(Image.fromarray(block.textures[name]).resize((w,h),Image.Resampling.BOX))
    a,b = hall.model,passage.model
    offset = len(a.positions)
    parts = tuple(replace(part, start=part.start+a.indices.size,
                          corners=tuple(index+offset for index in part.corners))
                  for part in b.submeshes)
    merged = Model(np.vstack((a.positions,b.positions)),np.vstack((a.normals,b.normals)),
                   np.vstack((a.texcoords,b.texcoords)),np.concatenate((a.indices,b.indices+offset)),
                   a.submeshes+parts)
    return encode(merged,tiles,hall.draw_settings+passage.draw_settings,
                  hall.source_count+passage.source_count,mode,layout,len(a.submeshes),block)
