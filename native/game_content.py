"""Load the game importer's in-memory HELE set through Helengine ContentManager."""
from dataclasses import replace
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

from helengine_assets import Model, Submesh, material_asset, texture_asset, text_asset


def _loader():
    root = Path(os.environ.get('HELWORKS', 'C:/dev/helworks'))
    project = Path(__file__).resolve().parents[1]/'tools/GameContent.csproj'
    build = root/'builds/helengine/engrenagens/content'
    dll = build/'bin/GameContent/release/GameContent.dll'
    if not dll.is_file() or any(p.stat().st_mtime_ns > dll.stat().st_mtime_ns
                                for p in (project,project.with_suffix('.cs'))):
        subprocess.run(['dotnet','build',project,'-c','Release','-m:1','--disable-build-servers',
                        '--artifacts-path',build,'-v:q','-p:Helworks='+str(root)],
                       check=True,stdout=sys.stderr)
    return dll


def load(assets):
    """Only the loader's typed output is visible to the platform adapter."""
    packet = BytesIO()
    packet.write(bytes(4))
    keys = []
    for key,data in assets:
        keys.append(key)
        for value in (key.encode('utf8'),data):
            packet.write(struct.pack('<i',len(value)))
            packet.write(value)
    packet.seek(0)
    packet.write(struct.pack('<i',len(keys)))
    result = subprocess.run(['dotnet',_loader()],input=packet.getvalue(),capture_output=True)
    if result.returncode:
        raise ValueError('Helengine content import failed: '+result.stderr.decode(errors='replace')[:1200])
    raw = BytesIO(result.stdout)

    def count():
        return struct.unpack('<I',raw.read(4))[0]

    def string():
        return raw.read(count()).decode('utf8')

    def values(dtype,*shape):
        n = int(np.prod(shape))*np.dtype(dtype).itemsize
        return np.frombuffer(raw.read(n),dtype).reshape(shape)

    out = {}
    for key in keys:
        if key.endswith('.model'):
            size = count()
            pos,normal,uv = (values('<f4',size,n) for n in (3,3,2))
            indices = values('<u4',count())
            # Keep compact indices for the consumer when possible.
            if indices.max() <= 65535:
                indices = indices.astype(np.uint16)
            parts = tuple(Submesh(string(),count(),count()) for _ in range(count()))
            out[key] = Model(pos,normal,uv,indices,parts)
        elif key.endswith('.texture'):
            out[key] = values('u1',count(),count(),4)
        elif key.endswith('.material'):
            out[key] = count(),count()
        elif key.endswith('.json'):
            out[key] = json.loads(string())
        elif key.endswith('.hanimclip'):
            joints,frames = count(),count()
            duration, = struct.unpack('<d',raw.read(8))
            paths,tracks = zip(*[(string(),values('<f4',frames,7)) for _ in range(joints)])
            out[key] = paths,np.stack(tracks,axis=1),duration
        else:
            raise ValueError('Unexpected game content '+key)
    if raw.read(1):
        raise ValueError('Unexpected content after the last asset')
    if os.environ.get('ENG_TRACE_CONTENT') == '1':
        print(f'HELE ContentManager loaded {len(out)} assets from {keys[0]}',flush=True)
    return out


def room(lod):
    """Grid dimensions are authoring metadata. Resolve corners from the loaded mesh."""
    from prison_lods import Grid
    catalog = load(lod.assets())
    name, = [k for k in catalog if k.endswith('.model')]
    model = catalog[name]
    grids = []
    for part,src in zip(model.submeshes,lod.model.submeshes,strict=True):
        if part.material != src.material or part.count != src.cols*src.rows*6:
            raise ValueError('Invalid room submesh')
        indices = model.indices[part.start:part.start+part.count]
        first = int(indices.min())
        stride = src.cols+1
        corners = (first,first+src.cols,first+stride*src.rows)
        if int(indices.max()) != first+stride*(src.rows+1)-1:
            raise ValueError('Invalid room patch')
        grids.append(Grid(part.material,part.start,part.count,src.cols,src.rows,corners))
    tiles = {key:catalog[name[:-6]+'/'+key.lower()+'.texture'] for key in lod.textures}
    return replace(lod,model=replace(model,submeshes=tuple(grids)),textures=tiles)


def geometry(name,model,rgb,attributes=None):
    """A single diffuse slot plus optional per-vertex rig or scenery attributes."""
    slot, = model.submeshes
    path = name+'/'+slot.material.lower()
    rgba = np.empty((*rgb.shape[:2],4),np.uint8)
    rgba[:,:,:3],rgba[:,:,3] = rgb,255
    entries = [(name+'.model',model.serialize(name+'.model')),
               (path+'.texture',texture_asset(path+'.texture',rgba)),
               (path+'.material',material_asset(path+'.material',False,False))]
    meta = name+'/binding.json'
    if attributes is not None:
        entries.append((meta,text_asset(meta,json.dumps(dict(attributes,model=name+'.model'),
                                                        separators=(',',':'),allow_nan=False))))
    loaded = load(entries)
    binding = loaded.get(meta)
    if binding is not None and binding['model'] != name+'.model':
        raise ValueError('Wrong geometry binding')
    return loaded[name+'.model'],loaded[path+'.texture'][:,:,:3],binding
