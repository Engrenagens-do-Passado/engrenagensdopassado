"""Read the static room in the 1.0.3340.131 PC map. No asset files are emitted."""
from hashlib import sha256
import struct

import lzokay
import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

from gears import decode_texture, install

LEVEL = 'Maps/SP_Prison/SP_Prison_S01.war'
LEVEL_HASH = '8ee40f0ef77223c91e030fd425d0d76faa27639d79321a59b1c5775379a7621a'
MAGIC = 0x9e2a83c1


def word(data, offset):
    return struct.unpack_from('<i', data, offset)[0]


def unpack(data):
    """The compressed ranges cover the name table through the end of the package."""
    # Uncompressed CookedPC sound packages already contain their export tables.
    if word(data, 97) == 0 and word(data, 29) == 105:
        return data
    out = bytearray(data[:105])
    for index in range(word(data, 97)):
        dest, size, pos, compressed = struct.unpack_from('<4I', data, 101+index*16)
        magic, step, _, raw = struct.unpack_from('<4I', data, pos)
        if dest != len(out) or magic != MAGIC or step != 131072 or size != raw:
            raise ValueError('Unexpected prison package chunk')
        count = (size+step-1)//step
        cursor = pos+16+count*8
        for j in range(count):
            packed, length = struct.unpack_from('<II', data, pos+16+j*8)
            out.extend(lzokay.decompress(data[cursor:cursor+packed], length))
            cursor += packed
        if cursor != pos+compressed or len(out) != dest+size:
            raise ValueError('Incomplete prison package chunk')
    return bytes(out)


class Level:
    def __init__(self, root=None, package=LEVEL, checksum=LEVEL_HASH):
        self.root = root or install()/'Wargame/CookedPC'
        data = (self.root/package).read_bytes()
        if sha256(data).hexdigest() != checksum:
            raise ValueError('Unsupported map package '+package)
        data = unpack(data)
        count, p, exports, e, imports, t, end = struct.unpack_from('<7I', data, 25)
        self.names = []
        for _ in range(count):
            n = word(data, p)
            self.names.append(data[p+4:p+3+n].decode('latin1'))
            p += n+12
        classes = {-i-1: self.names[word(data,t+i*28+20)] for i in range(imports)}
        self.objects = {}
        for i in range(1, exports+1):
            cls, _, parent, name, _, _, _, _, length, offset, children = struct.unpack_from('<11i', data, e)
            self.objects[i] = (classes.get(cls), self.names[name], parent, data[offset:offset+length])
            e += 72+12*children+4*word(data,e+48+12*children)
        if p != t or e != end:
            raise ValueError('Invalid prison package tables')
        self.parts = {}
        self.normals = {}
        self.textures = {}

    def properties(self, index, *, start=None):
        kind, _, _, data = self.objects[index]
        pos = {'StaticMeshActor':32, 'InterpActor':32, 'WarPointOfInterest':32,
               'StaticMeshComponent':8}.get(kind, 4)
        if start is not None:
            pos = start
        result = {}
        while True:
            name = self.names[word(data,pos)]
            pos += 8
            if name == 'None':
                return result, data[pos:]
            key = self.names[word(data,pos)]
            size = word(data,pos+8)
            pos += 16
            if key == 'StructProperty':
                key = self.names[word(data,pos)]
                pos += 8
            elif key == 'BoolProperty':
                size = 4
            if key in ('Vector','Rotator'):
                result[name] = struct.unpack_from('<3f' if key=='Vector' else '<3i', data, pos)
            elif key == 'FloatProperty':
                result[name] = struct.unpack_from('<f',data,pos)[0]
            elif size >= 4:
                result[name] = word(data,pos)
            pos += size

    def bsp(self, model=1945, vertex_offset=119436, vertex_count=1106,
            nodes=4816, node_count=236, materials=19928):
        """Cooked model vertices are ordered by BSP node, including UV seams."""
        _, data = self.properties(model)
        if (struct.unpack_from('<II',data,vertex_offset) != (36,vertex_count) or
                struct.unpack_from('<II',data,nodes-8) != (64,node_count) or word(data,materials-8)!=model):
            raise ValueError('Prison BSP layout changed')
        vertices = np.frombuffer(data,'<f4',vertex_count*9,vertex_offset+8).reshape(-1,9)
        for j in range(node_count):
            pos = nodes+64*j
            surface, start = struct.unpack_from('<ii',data,pos+20)
            count = data[pos+54]
            mat = word(data,materials+56*surface)
            v = vertices[start:start+count]
            for k in range(1,count-1):
                tri = v[[0,k,k+1]]
                yield j, mat, tri[:,:3], tri[:,5:7]

    def mesh(self, index):
        if index not in self.parts:
            _, data = self.properties(index)
            # Skip the collision kd-tree, then decode the first render LOD.
            pos = 40+32*word(data,36)
            pos += 8+8*word(data,pos+4)
            sections = np.frombuffer(data,'<i4',word(data,pos+24)*8,pos+28).reshape(-1,8)
            pos += 28+len(sections)*32
            count = word(data,pos+4)
            vertices = np.frombuffer(data,'<f4',count*3,pos+16).reshape(-1,3)
            pos += 16+count*12
            stride = word(data,pos+4)
            # TangentZ is packed as unsigned XYZ, followed by the basis sign.
            packed = np.ndarray((count,3),dtype='uint8',buffer=data,offset=pos+28,strides=(stride,1))
            self.normals[index] = packed.astype(np.float32)/127.5-1.
            uv = np.ndarray((count,2),dtype='<f2',buffer=data,offset=pos+36,strides=(stride,2))
            pos += 24+count*stride+16+4*count
            if word(data,pos+4)!=2:
                raise ValueError('Expected 16-bit prison mesh indices')
            faces = np.frombuffer(data,'<u2',word(data,pos+8),pos+12).reshape(-1,3)
            materials = np.zeros(len(faces),np.int32)
            for group in sections:
                start = group[4]//3
                materials[start:start+group[5]] = group[0]
            self.parts[index] = vertices, uv.astype(np.float32), faces, materials
        return self.parts[index]

    def actors(self):
        for i,(kind,_,_,_) in self.objects.items():
            if kind == 'StaticMeshActor':
                yield self.mesh_actor(i)

    def mesh_actor(self,i):
        actor, _ = self.properties(i)
        component, _ = self.properties(actor['StaticMeshComponent'])
        mesh = component['StaticMesh']
        xyz, uv, faces, materials = self.mesh(mesh)
        pitch,yaw,roll = actor.get('Rotation',(0,0,0))
        rot = Rotation.from_euler('xyz',np.array([-roll,-pitch,yaw])*np.pi/32768)
        scale = actor.get('DrawScale',1)*np.asarray(actor.get('DrawScale3D',1))
        world = rot.apply((xyz-actor.get('PrePivot',0))*scale)+actor['Location']
        return i, mesh, world[faces].astype(np.float32), uv[faces], materials

    def texture(self, index):
        if index not in self.textures:
            self.textures[index] = self._mip(index)
        return self.textures[index]

    def _mip(self, index):
        """Read one diffuse mip, inline or in its external package."""
        props, data = self.properties(index)
        fmt = self.names[props['Format']]
        if fmt not in ('PF_DXT1','PF_DXT5'):
            raise ValueError('Unknown prison diffuse format')
        pos = 20
        for _ in range(word(data,16)):
            flags, size, packed, offset = struct.unpack_from('<4i',data,pos)
            pos += 16
            if flags&1:
                width,height = struct.unpack_from('<2i',data,pos)
                # Stripped external bulk data still has a mip descriptor.
                if flags&32:
                    pos += 8
                    continue
                if max(width,height)<=512:
                    root = index
                    while self.objects[root][2]:
                        root = self.objects[root][2]
                    file = next(self.root.rglob(self.objects[root][1]+'.upk'))
                    with file.open('rb') as stream:
                        stream.seek(offset)
                        raw = stream.read(packed)
                    img = decode_texture(raw,0,width,height,fmt=='PF_DXT1',self.objects[index][1])
                    return np.asarray(img)
            else:
                width,height = struct.unpack_from('<2i',data,pos+packed)
                if max(width,height)<=512:
                    raw = data[pos:pos+packed]
                    if size!=packed:
                        img = decode_texture(raw,0,width,height,fmt=='PF_DXT1',self.objects[index][1])
                    else:
                        img = Image.frombytes('RGBA',(width,height),raw,'bcn',(1 if fmt=='PF_DXT1' else 3,))
                    return np.asarray(img)
                pos += packed
            pos += 8
        raise ValueError('Prison diffuse mip missing')
