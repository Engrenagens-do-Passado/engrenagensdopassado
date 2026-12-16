"""Build CI8 windows in the free tail of the playable scene. No image files."""
import struct

import numpy as np
from PIL import Image


class Materials:
    def __init__(self):
        self.tiles = []
        self.faces = []
        self.patches = bytearray()
        self.return_range = (0,0)

    def actor(self, companion, pages, uv):
        # Both PS1 island layouts reserve a border around each triangle.
        # Repack them in priority order so one upload serves 8 or 32 faces.
        if companion:
            images = pages
        else:
            words = np.frombuffer(pages,'<u2').reshape(-1,256,256)
            images = np.stack([((words>>shift)&31)*255//31 for shift in (0,5,10)],-1).astype('u1')
        order = np.lexsort((uv[:,0],uv[:,1],uv[:,6]))
        faces = bytearray()
        last_side = 0
        for index in order:
            u,v,x,_,_,_,page = map(int,uv[index])
            span = x-u+3
            side = 16 if span in (20,32) else 8
            if side!=last_side:
                cell = 0
                last_side = side
            if not cell:
                self.tiles.append(np.zeros((32,64,4),dtype='u1'))
            image = images[page,v-1:v+span-1,u-1:u+span-1]
            if image.shape!=(span,span,3):
                raise ValueError('Character texture crosses page boundary')
            x,y = cell*side%64,cell*side//64*side
            tile = self.tiles[-1][y:y+side,x:x+side]
            tile[:,:,:3] = Image.fromarray(image).resize((side,side),Image.Resampling.BOX)
            tile[:,:,3] = 255
            faces.extend((len(self.tiles)-1,x,y,side))
            cell = (cell+1)%(2048//(side*side))
        self.faces.append(faces)
        return order

    def sector(self, room):
        # One UV square per HELE submesh. Several walls reuse the same tile.
        allocated = {}
        back = [i for i,part in enumerate(room.model.submeshes)
                if part.material in ('return','ground','lintel')]
        if back:
            self.return_range = (min(back),max(back)+1)
        for part,(light,_) in zip(room.model.submeshes,room.draw_settings,strict=True):
            name = part.material
            if name not in allocated:
                rgba = room.textures[name]
                h,w = rgba.shape[:2]
                cols,rows = (w+127)//128,(h+63)//64
                if name in ('vault','s02roof','ceiling','cellDoor'):
                    cols,rows = min(4,(w+63)//64),min(4,(h+31)//32)
                allocated[name] = (len(self.tiles),cols,rows)
                image = Image.fromarray(rgba).resize((64*cols,32*rows),Image.Resampling.LANCZOS)
                grid = np.asarray(image).reshape(rows,32,cols,64,4).transpose(0,2,1,3,4)
                self.tiles.extend(grid.reshape(-1,32,64,4))
            self.patches.extend((*allocated[name],light))

    def attach(self, data):
        start = (struct.unpack_from('>I',data,4)[0]+7)&~7
        count = len(self.tiles)
        header = struct.pack('>4s6H',b'TEX1',count,*(len(t)//4 for t in self.faces),
                             len(self.patches)//4,*self.return_range)
        table = header+b''.join(self.faces)+self.patches
        table += bytes(-len(table)%8)
        end = start+len(table)+512+count*2048
        if end>len(data) or any(data[start:]):
            raise ValueError(f'N64 material overflow: {start} geometry, {count} tiles, {end} total')
        # A single TLUT for every draw. Reserve index 0 for UE cutouts.
        atlas = np.concatenate(self.tiles)
        mask = atlas[:,:,3]>=108
        rgb = np.where(mask[:,:,None],atlas[:,:,:3],0)
        quant = Image.fromarray(rgb).quantize(colors=255,dither=Image.Dither.NONE)
        colors = np.asarray(quant.getpalette()[:765],dtype='u2').reshape(-1,3)
        r,g,b = np.minimum(31,(colors+4)//8).T
        palette = (b'\0\0'+((r<<11)|(g<<6)|(b<<1)|1).astype('>u2').tobytes()).ljust(512,b'\0')
        texels = np.where(mask,np.asarray(quant)+1,0).astype('u1').tobytes()
        print(f'ENG_MATERIALS faces={[len(t)//4 for t in self.faces]} tiles={count} bytes={end}',flush=True)
        return (data[:start]+table+palette+texels).ljust(len(data),b'\0')
