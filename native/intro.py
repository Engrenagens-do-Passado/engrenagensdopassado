"""UE3 Matinee and skeletal tracks for the supplied prison opening."""
import struct

import numpy as np
from scipy.spatial.transform import Rotation, Slerp

import gears
import intro_captions
import dom
import marcus
import wretch
from prison_ue3 import Level, word

BOT = 'COG/COG_Characters/COG_BOT/COG_BOT.upk'
BOT_HASH = '864fc25b8d2597f5fc8f9104ffb46fa555ddbd68786023c764c83532f8a61321'
BAG = 'CinematicMotions/PrisonOpening004.upk'
BAG_HASH = '1ffcee623d315de02d51196debffaf5672bc2b1a77859080c94eba196391be53'
FRAMES = 1724
FPS = 30


def verify():
    gears.require_game()
    for name,digest in ((wretch.SCENE,wretch.SCENE_HASH),(wretch.PACKAGE,wretch.PACKAGE_HASH),
                        (BOT,BOT_HASH),(BAG,BAG_HASH),(dom.PACKAGE,dom.HASH)):
        marcus.package(name,digest)
    marcus.package()
    marcus.package(marcus.PROP_PACKAGE,marcus.PROP_HASH)
    marcus.package(intro_captions.LOCALIZED,intro_captions.CHECKSUM)


def axes(roll,pitch,yaw):
    """UE3 roll, pitch, yaw in degrees. Columns point forward, right and up."""
    angles = np.stack(np.broadcast_arrays(-np.asarray(roll),-np.asarray(pitch),yaw),axis=-1)
    return Rotation.from_euler('xyz',angles,degrees=True).as_matrix()


def curve(scene,track,channel,times):
    # These pre-UE4 vector curves store tangents per interval, not per second.
    raw = scene.objects[track][3]
    p = 36
    if channel:
        p += word(raw,20)+32
    count = word(raw,p+24)
    if word(raw,p-16)!=68+200*count:
        raise ValueError('Unknown Matinee vector curve')
    knots = np.ndarray((count,),'<f',raw,p+52,(200,))
    a = np.ndarray((count,3,3),'<f',raw,p+88,(200,44,4)).astype(float)
    modes = [scene.names[word(raw,p+212+i*200)] for i in range(count)]
    t = np.clip(times,knots[0],knots[-1])
    i = np.clip(np.searchsorted(knots,t,side='right')-1,0,count-2)
    u = ((t-knots[i])/(knots[i+1]-knots[i]))[:,None]
    left,right = a[i,0],a[i+1,0]
    result = left+(right-left)*(3-2*u)*u*u+u*(1-u)*((1-u)*a[i,2]-u*a[i+1,1])
    mode = np.asarray(modes)[i,None]
    result = np.where(mode=='CIM_Linear',left+(right-left)*u,result)
    result = np.where(mode=='CIM_Constant',left,result)
    return np.where(t[:,None]>=knots[-1],a[-1,0],result)


def transform(scene,actor,track,times):
    data = scene.objects[actor][3]
    def vector(name,fmt):
        pos = data.find(struct.pack('<ii',scene.names.index(name),0),32)
        return np.array(struct.unpack_from(fmt,data,pos+32)) if pos>=0 else np.zeros(3)
    origin = vector('Location','<3f')
    pitch,yaw,roll = vector('Rotation','<3i')*(360/65536)
    basis = axes(roll,pitch,yaw)
    xyz = origin+curve(scene,track,0,times) @ basis.T
    rotation = basis @ axes(*curve(scene,track,1,times).T)
    return xyz,rotation


def events(scene):
    result = {}
    key = struct.pack('<ii',scene.names.index('EventName'),0)
    for i in range(1660,1668):
        raw = scene.objects[i][3]
        pos = raw.find(key)
        while pos>=0:
            result[scene.names[word(raw,pos+24)]] = struct.unpack_from('<f',raw,pos-4)[0]
            pos = raw.find(key,pos+1)
    return result


def clip_clock(scene,track,times):
    data = scene.objects[track][3]
    starts = np.ndarray((word(data,28),),'<f',data,56,(208,))
    i = np.maximum(0,np.searchsorted(starts,times,side='right')-1)
    def values(at):
        return np.ndarray(starts.shape,'<f',data,32+at,(208,))[i]
    return values(84)+np.maximum(0,times-starts[i])*values(140)


def evaluate(scene,rig,clip,seconds):
    """Decode the 15 Hz compressed keys at the requested presentation times."""
    props,data = scene.properties(clip)
    count = props['CompressedTrackOffsets']//4
    raw = scene.objects[clip][3]
    offsets = np.frombuffer(raw,'<i4',count*4,len(raw)-len(data)-8-count*16).reshape(count,4)
    ratio = np.clip(seconds/props['SequenceLength'],0,1)
    parents,channels,bind,rot = rig
    t = np.repeat(bind[None],len(seconds),axis=0)
    r = np.repeat(rot[None],len(seconds),axis=0)
    for j,channel in enumerate(channels):
        if channel is None:continue
        p,n,b,m = offsets[channel]
        values = np.frombuffer(data,'<f',n*3,p+4).reshape(n,3)
        for k in range(3):
            t[:,j,k] = np.interp(ratio*(n-1),np.arange(n),values[:,k])
        if clip==25 and m>1:
            xyzw = np.frombuffer(data,'<f',m*4,b+28).reshape(m,4).copy()
            xyzw[:,:3] *= -1
            q = Rotation.from_quat(xyzw)
        else:
            q = marcus.rotation_keys(data,b+4,m,False)
        if m>1:q = Slerp(np.arange(m),q)(ratio*(m-1))
        r[:,j] = q.as_matrix()
    return marcus.compose(parents,t,r)


def world(placement,animation,yaw=-90):
    xyz,orientation = placement
    t,r = animation
    basis = orientation @ axes(0,0,yaw)
    return xyz[:,None]+np.einsum('fij,fkj->fki',basis,t),basis[:,None] @ r


def cinematic_mesh(scene,index):
    # Verified export layouts. Each has a single section and a 40-byte skin stream.
    attrs = {2659:(389653,4239,223381,3268,31),2661:(76921,879,44969,3276,32),
             2658:(456345,399,None,3257,None)}
    base,indices,palette,texture,track_set = attrs[index]
    mesh = scene.objects[index][3]
    def field(o,c,d):
        return np.ndarray((word(mesh,base-4),c),d,mesh,base+o,(40,np.dtype(d).itemsize))
    pos,uv,weights = field(0,3,'<f'),field(24,2,'<f'),field(36,4,'B')
    faces = np.frombuffer(mesh,'<u2',word(mesh,indices-4),indices).reshape(-1,3)[:,::-1].copy()
    ids = field(32,4,'B')
    bones = np.frombuffer(mesh,'<u2',word(mesh,palette-4),palette)[ids] if palette else ids
    rows = [struct.unpack_from('<iii7f2i',mesh,273+48*j) for j in range(word(mesh,269))]
    tracks = {}
    if track_set:
        table = scene.objects[track_set][3]
        tracks = {word(table,60+8*j):j for j in range(word(table,56))}
    rig = ([b[-1] for b in rows],[tracks.get(b[0]) for b in rows],np.array([b[7:10] for b in rows]),
           Rotation.from_quat([b[3:7] for b in rows]).as_matrix())
    if faces.max()>=len(pos) or bones.max()>=len(rows) or not np.all(weights.sum(1)==255):
        raise ValueError('Invalid opening mesh')
    return (pos,faces,uv,bones,weights),rig,scene.texture(texture)[:,:,:3]


def wretch_motion(scene,times,group,clips,keys):
    start = np.array([v['start'] for v in keys])
    index = np.maximum(0,np.searchsorted(start,times,side='right')-1)
    t,r = (np.empty((len(times),)+a.shape[1:]) for a in clips['run_a'])
    for j,key in enumerate(keys):
        mask = index==j
        if not mask.any(): continue
        x,y = clips[key['clip']]
        at = key['offset']+key['rate']*np.maximum(0,times[mask]-key['start'])
        f = np.clip(np.rint(at*FPS).astype(int),0,len(x)-1)
        t[mask],r[mask] = x[f],y[f]
    xyz,rotation = transform(scene,*group,times)
    # The second pawn is relocated during the cut. Its Matinee curve alone
    # would leave it outside S01. Anchor its hanging pass to the right grille.
    if group[0]==2668:
        xyz[times>=5.2167] += [-510,430,0]
    return world((xyz,rotation),(t,r))
