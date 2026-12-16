"""Import supplied character meshes and motion into the shared Y-up HELE space."""
import numpy as np
from scipy.spatial.transform import Rotation

from dom_lods import AXES, _skeleton
import game_content
from game_content import geometry
from helengine_assets import Model, Submesh


def surface(pos,faces,uv,slot):
    # Preserve source vertex order, including UV seams and unreferenced skin vertices.
    points = pos @ AXES.T
    a,b,c = points[faces].transpose(1,0,2)
    normal = np.zeros_like(points,dtype=float)
    cross = np.cross(b-a,c-a)
    for idx in faces.T:
        np.add.at(normal,idx,cross)
    length = np.linalg.norm(normal,axis=1)
    normal[length < 1e-9] = (0,1,0)
    normal /= np.linalg.norm(normal,axis=1,keepdims=True)
    return Model(points,normal,uv,faces.ravel().astype(np.uint32),
                 (Submesh(slot,0,faces.size),))


def character(name,body,rig,rgb):
    """Load the complete model before the target reduces topology and skin influences."""
    pos,faces,uv,joints,weights = body
    bind = _skeleton(rig,(rig[2][None],rig[3][None]))
    meta = dict(paths=bind.paths,parents=bind.parents,channels=rig[1],
                inverseBind=bind.inverse_bind.tolist(),joints=joints.tolist(),
                weights=(weights.astype(float)/255).tolist())
    model,image,skin = geometry('characters/'+name+'/lod0',surface(pos,faces,uv,'body'),rgb,meta)
    ids = np.asarray(skin['joints'],np.uint16)
    weights = np.rint(np.asarray(skin['weights'])*255)
    parents = skin['parents']
    inv = np.asarray(skin['inverseBind'])
    if (ids.shape != (len(model.positions),4) or weights.shape != ids.shape or
            ids.max() >= len(parents) or np.any(weights<0) or not np.all(weights.sum(1)==255)
            or len(skin['paths']) != len(parents) or inv.shape != (len(parents),3,4)):
        raise ValueError('Invalid HELE skin for '+name)
    # The target skinning code works in Z-up, with parent-local bind transforms.
    rotations = AXES.T @ inv[:,:,:3].transpose(0,2,1) @ AXES
    origins = -np.einsum('nij,nj->ni',rotations,inv[:,:,3] @ AXES)
    for joint in range(len(parents)-1,0,-1):
        parent = parents[joint]
        if not 0 <= parent < joint:
            raise ValueError('Invalid skeleton hierarchy')
        origins[joint] = rotations[parent].T @ (origins[joint]-origins[parent])
        rotations[joint] = rotations[parent].T @ rotations[joint]
    runtime = (model.positions @ AXES,model.indices.reshape(-1,3),model.texcoords,ids,weights.astype('u1'))
    return runtime,(parents,skin['channels'],origins,rotations),image


def accessory(source):
    pos,faces,uv,rgb = source
    model,image,_ = geometry('characters/cog/accessory/lod0',surface(pos,faces,uv,'surface'),rgb)
    return model.positions @ AXES,model.indices.reshape(-1,3),model.texcoords,image


def animation_set(name,rig,clips,hz=30,loop=True,scale=1.):
    """Use the native hierarchy reader. Compose only its parent-local keys for the target."""
    from marcus import compose
    origin = 'characters/'+name+'/'
    parents = rig[0]
    paths = _skeleton(rig,(rig[2][None],rig[3][None])).paths

    def assets():
        for key,(xyz,basis) in clips.items():
            track = _skeleton(rig,(xyz,basis/scale))
            yield origin+key+'.hanimclip',track.clip(loop=loop,hz=hz)

    loaded = game_content.load(assets())
    result = {}
    for key,(xyz,_) in clips.items():
        names,values,duration = loaded[origin+key+'.hanimclip']
        if tuple(paths)!=names or abs(duration*hz-len(xyz))>1.e-5:
            raise ValueError('Wrong clip binding or sample count: '+name+'/'+key)
        t = values[:,:,:3].astype(float) @ AXES
        q = values[:,:,3:].reshape(-1,4)
        r = Rotation.from_quat(q).as_matrix().reshape(*t.shape[:2],3,3)
        t,r = compose(parents,t,AXES.T @ r @ AXES)
        result[key] = t,r*scale
    return result
