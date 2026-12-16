"""Read the two Wretches in the supplied PC prison opening, entirely in memory."""
from dataclasses import dataclass, replace
import json
import struct

import numpy as np
from scipy.spatial.transform import Rotation, Slerp

import gears
import marcus
from dom_lods import AXES, Detail, SkinnedLod, _skeleton, body_variants, simplify_body
from helengine_assets import material_asset, text_asset, texture_asset
from prison_ue3 import Level, word

SCENE = 'Maps/SP_Prison/SP_Prison_Cine_Start.war'
SCENE_HASH = '2d57d4ec4410c61557d88f3d1b0826274888c409deac1ff83cb32d5b5259c79f'
PACKAGE = 'Geist/Geist_Characters/Geist_Wretch/Geist_Wretch.upk'
PACKAGE_HASH = 'a5140bb22326f852460eae36af2377f18d66acf2836eedd824e9d1fa4e23ae89'
LODS = (Detail('lod0', None, 1024), Detail('lod1', 1536, 512), Detail('lod2', 512, 256))
CLIPS = ('run_a', 'Swipe', 'Prison_A', 'Prison_B', 'climb_turn180')
# The creature is authored with -Y up. Leave actor yaw for the scene player.
UP = np.array([[1.,0.,0.],[0.,0.,1.],[0.,-1.,0.]])


def cues(scene):
    """The two Matinee groups cut the same five sequences at different times."""
    result = {}
    for index in (1656, 1655):
        _, _, group, data = scene.objects[index]
        name = scene.names[scene.properties(group)[0]['GroupName']]
        keys = []
        for j in range(word(data, 28)):
            at = 32 + 208*j
            clip = scene.names[word(data, at+52)]
            if clip not in CLIPS or word(data, at+168) or word(data, at+196):
                raise ValueError('Unexpected Wretch Matinee segment')
            start, start_offset, end_offset, rate = (struct.unpack_from('<f',data,at+offset)[0]
                                                for offset in (24,84,112,140))
            keys.append(dict(start=start, clip=clip, offset=start_offset, endOffset=end_offset, rate=rate))
        result[name] = keys
    return result


def sequence(scene, index, rig):
    props, stream = scene.properties(index)
    name = scene.names[props['SequenceName']]
    frames = props['NumFrames']
    if (scene.objects[index][2] != 33 or props['CompressedTrackOffsets'] != 260 or
            scene.names[props['RotationCompressionFormat']] != 'ACF_Fixed48NoW' or
            word(stream,0) != len(stream)-4 or abs(props['SequenceLength']*30-frames) > .001):
        raise ValueError('Unexpected Wretch clip format')
    raw = scene.objects[index][3]
    tracks = np.frombuffer(raw,'<i4',260,len(raw)-len(stream)-1048).reshape(65,4)
    parents, _, bind, rotation = rig
    t = np.repeat(bind[None],frames,axis=0)
    r = np.repeat(rotation[None],frames,axis=0)
    for j,(offset,n,angles,m) in enumerate(tracks):
        keys = np.frombuffer(stream,'<f',3*n,4+offset).reshape(n,3)
        for axis in range(3):
            t[:,j,axis] = np.interp(np.linspace(0,n-1,frames), np.arange(n), keys[:,axis])
        q = marcus.rotation_keys(stream,4+angles,m,False)
        if m>1:
            q = Slerp(np.arange(m),q)(np.linspace(0,m-1,frames))
        r[:,j] = q.as_matrix()
    # Preserve the cinematic root displacement. Only the isolated model
    # viewer follows the root to keep a moving creature inside its frame.
    t[:,0] = t[:,0] @ UP.T
    r[:,0] = UP @ r[:,0]
    return name, marcus.compose(parents,t,r)


def source():
    gears.require_game()
    scene = Level(package=SCENE,checksum=SCENE_HASH)
    pack = marcus.package(PACKAGE, PACKAGE_HASH)
    mesh = scene.objects[2660][3]
    if (scene.objects[2660][:2] != ('SkeletalMesh','Locust_Wretch') or
            mesh[632992:891552] != pack[2414043+632992:2414043+891552]):
        raise ValueError('Wretch geometry does not match the opening')
    def field(offset, channels, dtype):
        return np.ndarray((6464,channels),dtype,mesh,632992+offset,(40,np.dtype(dtype).itemsize))
    pos, uv = field(0,3,'<f'),field(24,2,'<f')
    faces = np.frombuffer(mesh,'<u2',30876,8375).reshape(-1,3)[:,::-1].copy()
    bones = np.frombuffer(mesh,'<u2',64,372807)[field(32,4,'B')]
    weights = field(36,4,'B')
    rows = [struct.unpack_from('<iii7f2i',mesh,5033+48*j) for j in range(69)]
    names = tuple(scene.names[b[0]] for b in rows)
    # Four terminal IK helpers have bind transforms but no baked channels.
    if (faces.max() >= len(pos) or not np.all(weights.sum(1)==255) or bones.max()>=65 or
            any(word(scene.objects[33][3],60+8*j)!=rows[j][0] for j in range(65))):
        raise ValueError('Wretch skin or channel order changed')
    rig = ([b[-1] for b in rows],names,np.array([b[7:10] for b in rows]),
           Rotation.from_quat([b[3:7] for b in rows]).as_matrix())
    diffuse = gears.decode_texture(pack,4703457+341,1024,1024,True,'Locust_Wretch_CP_Tex')
    clips = dict(sequence(scene,i,rig) for i in range(26,31))
    if set(clips)!=set(CLIPS):
        raise ValueError('Missing opening animation')
    # Eight seam vertices have no usable face normal. Preserve TangentZ
    # from the packed UE3 skin instead of averaging them away at full detail.
    normals = field(20,3,'B').astype(np.float32)/127.5-1
    normals /= np.linalg.norm(normals,axis=1,keepdims=True)
    return (pos,faces,uv,bones,weights),rig,np.asarray(diffuse)[:,:,:3],clips,cues(scene),normals


@dataclass(frozen=True)
class WretchLod(SkinnedLod):
    clips: dict
    tracks: dict
    bone_names: tuple

    def assets(self):
        root = 'characters/wretch/' + self.detail.name
        model, mat, tex = root+'.model',root+'/body.material',root+'/body.texture'
        yield model, self.model.serialize(model)
        yield mat, material_asset(mat,False,False)
        yield tex, texture_asset(tex,self.texture)
        animations = {}
        for name in CLIPS:
            path = root+'/'+name.lower()+'.hanimclip'
            animations[name] = path
            yield path, self.clips[name].clip(loop=False)
        skin = root+'/skin.json'
        links = dict(model=model,clips=animations,tracks=self.tracks,boneNames=self.bone_names,
                     paths=self.skeleton.paths,parents=self.skeleton.parents,
                     inverseBind=self.skeleton.inverse_bind.tolist(),
                     joints=self.joints.tolist(),weights=self.weights.tolist())
        yield skin, text_asset(skin,json.dumps(links,separators=(',',':'),allow_nan=False))


def wretch_lods(details=LODS):
    body,rig,pixels,clips,tracks,normals = source()
    # Align the bind pose as well as the clips so a static model inspector
    # sees the creature upright. Decimate in the same frame as the PS1 path.
    parents,names,t,r = rig
    t,r = t.copy(),r.copy()
    t[0],r[0] = UP @ t[0], UP @ r[0]
    skeletons = {name:_skeleton((parents,names,t,r),pose) for name,pose in clips.items()}
    rotation = (AXES @ UP @ AXES.T).astype(np.float32)
    for detail,model,*parts in body_variants(body,pixels,skeletons['Prison_A'],details,head(rig),normals):
        model = replace(model,positions=model.positions @ rotation.T,normals=model.normals @ rotation.T)
        yield WretchLod(detail,model,*parts,skeletons,tracks,names)


def head(rig):
    t,_ = marcus.compose(rig[0],rig[2][None].copy(),rig[3][None].copy())
    return t[0,rig[1].index('b_W_Head')]


def viewer_data():
    """Pack half-rate joint transforms for the existing PS1 skinning viewer."""
    from character_content import character, animation_set
    body,rig,pixels,clips,_,_ = source()
    body,rig,pixels = character('wretch',body,rig,pixels)
    clips = animation_set('wretch',rig,clips,loop=False)
    pos,faces,uv,_,_ = body
    points,tri = simplify_body(pos,faces,LODS[-1].triangles,head(rig))
    points,tri,palette,vertices,scene,_ = marcus.bind_character(body,rig,points,tri,0)
    pages,slots = marcus.bake_islands(pixels,scene,faces,uv,points,tri,None)
    polygons = b''.join(struct.pack('<3H7Bx',*face,*tex) for face,tex in zip(tri,slots))
    lengths,poses = [],[]
    # Fixed framing per shot in the viewer only. Keep the full motion in HELE.
    centers = ((12,10,56),(0,10,56),(-31,10,-11),(-41,0,-33),(18,0,36))
    for name,center in zip(CLIPS,centers,strict=True):
        t,r = clips[name]
        lengths.append(len(t))
        xyz = t[::2,palette]-t[::2,:1]-center
        xyz[:,:,2] += 78
        poses.append(np.concatenate((marcus.quantize(r[::2,palette],4096).reshape(len(xyz),len(palette),9),
                                     marcus.quantize(xyz,64)),axis=2))
    pose = np.concatenate(poses).astype('<i2')
    header = struct.pack('<4s5H7HHBB',b'MRC1',len(points),len(tri),len(palette),len(CLIPS),
                         len(pose),*lengths,0,0,0,0,0)
    packet = header+pages+vertices+polygons+pose.tobytes()
    if len(points)>600 or len(tri)>768 or len(packet)>gears.MARCUS_BYTES:
        raise ValueError('Wretch exceeds the PS1 character slot')
    print(f'Wretch: {len(faces)} -> {len(tri)} triangles, {len(points)} vertices, '
          f'{len(palette)} joints, {len(pose)} poses, {len(packet)} bytes')
    return packet.ljust(gears.MARCUS_BYTES,b'\0')
