"""Build the Marcus viewer from the verified PC package, entirely in memory."""
from hashlib import sha256
import struct

import numpy as np
from scipy.spatial.transform import Rotation, Slerp

from gears import install, decode_texture, MARCUS_BYTES

PACKAGE = 'COG/COG_Soldiers/COG_MarcusFenix.upk'
HASH = 'c18d7770be894b696a308788cbcb78c8a590b868059e25d37d371b9120b8a4a5'
PROP_PACKAGE = 'COG/COG_Weapons/COG_AssaultRifle/COG_AssaultRifle.upk'
PROP_HASH = '4b95aa043671e32436ca20b098315ea12c932a6c13c00c94d530461a08a8d854'
HUD_PACKAGE = 'Interface/Warfare_HUD.upk'
HUD_HASH = 'cace8fc73513c758420b71a6b10037a948dd2e5290ada184e6f2ee2498da4d99'
# Sequence name, track table, nominal frames. Intervals are 1/30 s.
CLIPS = (
    ('IDLE', 882170, 50), ('WALK', 475430, 40), ('RUN', 2583042, 20),
    ('ROADIE RUN', 2672394, 16), ('KICK', 582994, 43), ('GET UP', 2374722, 49),
    ('HEADSET', 844594, 50),
)
# Direction order for AR_Walk and AR_Run is forward, back, left, right.
WALK_CLIPS = (CLIPS[0], CLIPS[1], ('BACK', 357806, 40),
              ('LEFT', 622342, 40), ('RIGHT', 743254, 40), CLIPS[3],
              CLIPS[2], ('RUN BACK', 1959278, 20),
              ('RUN LEFT', 2973934, 20), ('RUN RIGHT', 3255926, 20),
              ('AIM IDLE', 1848610, 50), ('AIM FORWARD', 1314550, 40),
              ('AIM BACK', 1191830, 40), ('AIM LEFT', 1603782, 40), ('AIM RIGHT', 1049690, 40))
FACES = 768
BONES = 108
HAND_ATTACHMENT = 52
PROP_BASIS = np.array([[0,-1,0],[1,0,0],[0,0,1]])
PAGES = 4
PAGE_BYTES = 256*256*2


def package(name=PACKAGE,checksum=HASH):
    path = install()/'Wargame/CookedPC'/name
    if not path.is_file():
        raise SystemExit('Missing Marcus PC package. Check GEARS_HOME.')
    data = path.read_bytes()
    if sha256(data).hexdigest() != checksum:
        raise SystemExit('Unsupported PC package: '+name)
    return data


def aim_hud():
    """Pack the five original HUD layers into spare VRAM below the 64x64 backdrop."""
    from PIL import Image
    data=package(HUD_PACKAGE,HUD_HASH)
    def texture(name,offset,w,h):
        return decode_texture(data,offset,w,h,False,name)
    atlas=np.zeros((54,64),dtype='<u2')
    def place(x,y,src,w,h,mask=False):
        pixels=np.array(src.resize((w,h),Image.Resampling.LANCZOS),dtype=np.uint16)
        r,g,b,a=pixels.transpose(2,0,1)
        if mask:
            # The plate darkens the scene using the PS1 half-blend bit.
            color=np.where(a>=92,0x0421,np.where(a>=24,0x8000,0))
        else:
            rgb=(r>>3)|((g>>3)<<5)|((b>>3)<<10)
            color=np.where(a>=48,np.maximum(1,rgb)|np.where(a<112,0x8000,0),0)
        atlas[y:y+h,x:x+w]=color
    place(0,0,texture('HUD_Xhair_COG_Assault',279686,128,128),32,32)
    icon=texture('WarfareHUD_main',744794,512,512).crop((197,10,295,53))
    place(32,0,icon,30,13)
    font=texture('Warfare_HUD_Fonts_Euro36',88231,256,128)
    for digit,(left,right) in enumerate(((69,89),(94,111),(121,141),(147,167),(171,193),
                                         (199,219),(225,245),(1,21),(28,48),(53,73))):
        top=7 if digit<7 else 51
        place(32+6*(digit%5),14+7*(digit//5),font.crop((left,top,right,top+26)),5,7)
    tick=texture('HUD_Weapon_T_Ammo',455276,16,16).crop((1,1,3,8))
    place(0,32,tick,1,3)
    atlas[32:35,2:52:2]=atlas[32:35,:1]
    plate=texture('COG_HUD_ammo_weapon',85564,256,128).crop((1,11,164,57))
    place(0,36,plate,64,18,mask=True)
    return b'HUD1'+atlas.tobytes()


def prop_mesh():
    # Rigid visual accessory. The supplied animation already drives RightHand.
    data = package(PROP_PACKAGE,PROP_HASH)
    start = 1587614
    pos = np.ndarray((1465,3),'<f',data,start+117274,(40,4))
    uv = np.ndarray((1465,2),'<f',data,start+117274+24,(40,4))
    faces = np.frombuffer(data,'<u2',1530*3,start+786).reshape(-1,3)[:,::-1].copy()
    # The SP material instance selects the PH diffuse, not the older generic map.
    tex = decode_texture(data,5575569+363,1024,1024,True,'Lancer diffuse')
    return pos,faces,uv,np.asarray(tex)[:,:,:3]


def mesh(data):
    # Base body section of the CamSkel mesh. Do not enumerate or attach socket assets.
    base = 10496257
    def field(offset, count, dtype):
        dt = np.dtype(dtype)
        return np.ndarray((6232, count), dt, data, base+739785+offset, (40, dt.itemsize))
    pos = field(0,3,'<f')
    uv = field(24,2,'<f')
    palette = np.frombuffer(data,'<u2',75,base+395113)
    bones = palette[field(32,4,'B')]
    weights = field(36,4,'B')
    if not np.all(weights.sum(axis=1)==255):
        raise ValueError('Invalid skinning weights')
    # UE3 triangle winding faces inward for a right-handed cross product.
    faces = np.frombuffer(data,'<u2',3*10240,base+13168).reshape(-1,3)[:,::-1].copy()
    return pos, faces, uv, bones, weights


def simplify(pos, faces, target=FACES, *, vertex_limit=600):
    import open3d as o3
    # Merge UV seam duplicates before collapse, otherwise long cracks open at joints.
    points, inverse = np.unique(np.round(pos,3), axis=0, return_inverse=True)
    base = o3.geometry.TriangleMesh(o3.utility.Vector3dVector(points),
                                    o3.utility.Vector3iVector(inverse[faces]))
    base.remove_degenerate_triangles().remove_duplicated_triangles()
    reduced = base.simplify_quadric_decimation(target)
    reduced.remove_degenerate_triangles().remove_unreferenced_vertices()
    points, tri = np.asarray(reduced.vertices), np.asarray(reduced.triangles)
    if not (0 < len(points) <= vertex_limit and 0 < len(tri) <= target):
        raise ValueError(f'Unexpected simplification: {len(points)} vertices, {len(tri)} faces')
    return points.copy(), tri.copy()


def skeleton(data):
    bones = [struct.unpack_from('<iii7f2i',data,10496257+7876+68+48*i) for i in range(BONES)]
    tracks = {name:i for i,(name,_) in enumerate(struct.iter_unpack('<ii',data[7801722:7801722+75*8]))}
    parents = [b[-1] for b in bones]
    bind_pos = np.array([b[7:10] for b in bones])
    bind_rot = Rotation.from_quat([b[3:7] for b in bones]).as_matrix()
    return parents, [tracks.get(b[0]) for b in bones], bind_pos, bind_rot


def compose(parents, t, r):
    for k,parent in enumerate(parents):
        if k:
            t[:,k] = (r[:,parent]@t[:,k,:,None])[:,:,0] + t[:,parent]
            r[:,k] = r[:,parent]@r[:,k]
    return t,r


def rotation_keys(data, start, n, interval):
    if n==1:
        xyz = np.frombuffer(data,'<f',3,start)[None,:].astype(float)
    elif interval:
        bounds = np.frombuffer(data,'<f',6,start)
        v = np.frombuffer(data,'<u4',n,start+24)
        parts = np.column_stack((v>>21,(v>>10)&2047,v&1023))
        xyz = bounds[:3]+bounds[3:]*(parts/[1023.,1023.,511.]-1)
    else:
        xyz = np.frombuffer(data,'<u2',3*n,start+24).reshape(n,3)/32767.-1
    # The animated child rotation uses the opposite convention to the bind rotation.
    w = np.sqrt(np.maximum(0,1-(xyz*xyz).sum(1)))
    return Rotation.from_quat(np.column_stack((-xyz,w)))


def animate(data, rig, clip):
    parents, tracks, pos, rot = rig
    name, table, frames = clip
    t = np.repeat(pos[None],frames,axis=0)
    r = np.repeat(rot[None],frames,axis=0)
    stream = table+75*16+12
    # Keep root translation in place in the isolated viewer.
    for k,track in enumerate(tracks):
        if not k or track is None:
            continue
        a,n,b,m = struct.unpack_from('<4i',data,table+16*track)
        keys = np.frombuffer(data,'<f',3*n,stream+a).reshape(n,3)
        if n==1 or n==frames:
            t[:,k] = keys
        else:
            for j in range(3):
                t[:,k,j] = np.interp(np.linspace(0,n-1,frames),np.arange(n),keys[:,j])
        q = rotation_keys(data,stream+b,m,name in ('IDLE','HEADSET','AIM IDLE'))
        if m!=1 and m!=frames:
            q = Slerp(np.arange(m),q)(np.linspace(0,m-1,frames))
        r[:,k] = q.as_matrix()
    return compose(parents,t,r)


def surface_scene(pos,faces):
    import open3d as o3
    scene = o3.t.geometry.RaycastingScene()
    scene.add_triangles(o3.core.Tensor(pos.copy(),dtype=o3.core.Dtype.Float32),
                        o3.core.Tensor(faces.copy(),dtype=o3.core.Dtype.UInt32))
    return scene


def nearest(scene,faces,points):
    hit = scene.compute_closest_points(np.ascontiguousarray(points,dtype=np.float32))
    coords = hit['primitive_uvs'].numpy()
    face = faces[hit['primitive_ids'].numpy()]
    return face,np.column_stack((1-coords.sum(1),coords))


def influences(points, scene, faces, bones, weights):
    # Transfer the high-detail surface weights, consolidate equal joint IDs,
    # then keep the two largest contributions so the PS1 does two transforms.
    face, factor = nearest(scene,faces,points)
    mix = np.zeros((len(points),BONES))
    np.add.at(mix,(np.arange(len(points))[:,None,None],bones[face]),factor[:,:,None]*weights[face])
    ids = np.argsort(-mix,axis=1)[:,:2]
    w = np.take_along_axis(mix,ids,1)
    ids[w[:,1]<1,1] = ids[w[:,1]<1,0]
    return ids, np.rint(256*w[:,1]/w.sum(1)).astype('B')



def bake_islands(pixels,scene,faces,uv,points,tri,prop,small=False):
    surface = points[tri]
    areas = np.linalg.norm(np.cross(surface[:,1]-surface[:,0],surface[:,2]-surface[:,0]),axis=1)
    priority = areas*np.where(surface.mean(axis=1)[:,2]>138,2.6,1.)
    if small:
        centers = surface.mean(axis=1)
        priority += 1e5*((centers[:,2]>141)&(centers[:,1]>4))
    # Eighty 32-pixel tiles occupy the first 320 cells, all others are 16x16.
    order = np.argsort(-priority)
    slots = np.zeros((len(tri),7),dtype='B')
    pages = np.zeros((PAGES,256,256),dtype='<u2')
    groups = ((order[:80],32,0),(order[80:],16,320))
    if small:
        # Two 4-bit pages share the remaining 128 words above the room.
        # Put 24 large islands in the top 40 scanlines of the first page.
        pages = np.zeros((2,120,256,3),dtype='B')
        groups = ((order[:24],20,0),(order[24:],10,100))
    for indexes,side,base in groups:
        cells = np.arange(len(indexes))+base
        rows = (120 if small else 256)//side
        page = cells//((256//side)*rows)
        x = cells%(256//side)*side
        y = cells//(256//side)%rows*side
        slots[indexes] = np.column_stack((x+1,y+1,x+side-2,y+1,x+1,y+side-2,page))
        dy,dx = np.indices((side,side))
        out = np.zeros((len(indexes),side,side,3))
        for u,v in ((-.25,-.25),(.25,-.25),(.25,.25),(-.25,.25)):
            a = np.maximum(0,(dx-1+u)/(side-3))
            b = np.maximum(0,(dy-1+v)/(side-3))
            total = np.maximum(1,a+b)
            coeff = np.stack((1-(a+b)/total,a/total,b/total),axis=-1)
            sample = np.einsum('hwk,nkj->nhwj',coeff,surface[indexes])
            sources = [(indexes<len(tri) if prop is None else indexes<prop[0],scene,faces,uv,pixels)]
            if prop is not None:
                sources.append((indexes>=prop[0],*prop[1:]))
            for mask,geo,original,coords,image in sources:
                if not mask.any():
                    continue
                orig,weights = nearest(geo,original,sample[mask].reshape(-1,3))
                texcoord = np.einsum('ik,ikj->ij',weights,coords[orig])
                px,py = ((texcoord%1)*image.shape[0]).astype(int).T
                out[mask] += image[py,px].reshape(-1,side,side,3)
        if small:
            pages[page[:,None,None],y[:,None,None]+dy,x[:,None,None]+dx] = np.rint(255*np.power(out/(4*255),.82))
            continue
        # Lift shadow detail in the unlit diffuse before quantizing to PS1 BGR555.
        rgb = np.rint(31*np.power(out/(4*255),0.87)).astype('<u2')
        packed = rgb[:,:,:,0] | rgb[:,:,:,1]<<5 | rgb[:,:,:,2]<<10
        pages[page[:,None,None],y[:,None,None]+dy,x[:,None,None]+dx] = np.where(packed,packed,0x8000)
    return (pages if small else pages.tobytes()), slots


def quantize(values,scale):
    q = np.rint(values*scale)
    if not np.isfinite(q).all() or np.max(np.abs(q))>32767:
        raise ValueError('Skeletal transform out of signed 16-bit range')
    return q.astype('<i2')


def bind_character(body,rig,points,tri,accessory_budget):
    pos,faces,uv,bones,weights = body
    scene = surface_scene(pos,faces)
    ids,w = influences(points,scene,faces,bones,weights)
    prop = None
    body_count = len(points)
    if accessory_budget:
        from character_content import accessory
        src,original,texcoords,image = accessory(prop_mesh())
        extra,polys = simplify(src,original,accessory_budget)
        prop = (len(tri),surface_scene(src,original),original,texcoords,image)
        print(f'Body {len(tri)}, Lancer {len(polys)} triangles')
        tri = np.vstack((tri,polys+body_count))
        points = np.vstack((points,extra))
        ids = np.vstack((ids,np.full((len(extra),2),HAND_ATTACHMENT)))
        w = np.concatenate((w,np.zeros(len(extra),dtype='B')))
    palette, mapping = np.unique(ids,return_inverse=True)
    mapping = mapping.reshape(ids.shape)
    bt,br = compose(rig[0],rig[2][None].copy(),rig[3][None].copy())
    local = np.einsum('ijba,ijb->ija',br[0,ids],points[:,None]-bt[0,ids])
    # Smooth normals in the strongest joint's local space.
    a,b,c = points[tri].transpose(1,0,2)
    normals = np.zeros_like(points)
    cross = np.cross(b-a,c-a)
    for k in range(3):
        np.add.at(normals,tri[:,k],cross)
    normals /= np.maximum(1.e-8,np.linalg.norm(normals,axis=1,keepdims=True))
    normals[:body_count] = np.einsum('iba,ib->ia',br[0,ids[:body_count,0]],normals[:body_count])
    if accessory_budget:
        # UE3 mesh RotOrigin, -90 degrees around local Z. No gameplay behavior.
        local[body_count:] = (extra@PROP_BASIS)[:,None,:]
        normals[body_count:] = normals[body_count:]@PROP_BASIS
    vert = b''.join(struct.pack('<6h3B3b2x',*xyz.flatten(),*indices,weight,*normal)
                    for xyz,indices,weight,normal in zip(quantize(local,64),mapping,w,quantize(normals,126)))
    return points,tri,palette,vert,scene,prop


def player_motion(data,rig,palette,walk):
    from character_content import animation_set
    motion = bytearray()
    lengths = []
    # In this rig the contiguous Spine_02 subtree includes both arms and
    # the head. The pelvis and legs stay in the directional walk cycle.
    torso = slice(4,91)
    upper_begin,upper_end = np.searchsorted(palette,[torso.start,torso.stop]) if walk else (0,0)
    clips = WALK_CLIPS if walk else CLIPS
    names = [clip[0].lower().replace(' ','_') for clip in clips]
    loaded = animation_set('marcus',rig,{key:animate(data,rig,clip)
                                         for key,clip in zip(names,clips,strict=True)})
    for key,clip in zip(names,clips,strict=True):
        t,r = loaded[key]
        # Sample the aim cycles every five ticks after decoding the full tracks.
        # The PS1 interpolates between keys at the same phase as the base walk.
        if clip[0].startswith('AIM '):
            t,r = t[::5],r[::5]
            if clip[0]=='AIM IDLE':
                upper_pos=t[:,torso]-t[:,3:4]
                upper_rot=r[:,torso]
            else:
                # Carry the raised pose through the step, anchored at Spine_01.
                key=np.arange(len(t))*len(upper_pos)//len(t)
                t[:,torso]=t[:,3:4]+upper_pos[key]
                r[:,torso]=upper_rot[key]
        frames = len(t)
        lengths.append(frames)
        matrices = np.concatenate((quantize(r[:,palette],4096).reshape(frames,len(palette),9),
                                   quantize(t[:,palette],64)),axis=2)
        motion.extend(matrices.astype('<i2').tobytes())
    # The last bank of the fixed MRC1 header holds the run and aim cycles.
    if walk:
        if lengths[6:]!=[20]*4+[10]+[8]*4:
            raise ValueError('Unexpected run or aim cycle lengths')
        lengths[6:]=[sum(lengths[6:])]
    return lengths,upper_begin,upper_end,motion


def viewer_data(lancer=False, walk=False):
    data = package()
    from character_content import character
    pixels = np.asarray(decode_texture(data,24389387,2048,2048,True,'Marcus diffuse'))[:,:,:3]
    body,rig,pixels = character('marcus',mesh(data),skeleton(data),pixels)
    pos,faces,uv,_,_ = body
    points,tri = simplify(pos,faces,624 if lancer else FACES)
    points,tri,palette,vert,scene,prop = bind_character(
        body,rig,points,tri,FACES-len(tri) if lancer else 0)
    pages,slots = bake_islands(pixels,scene,faces,uv,points,tri,prop)
    polygons = b''.join(struct.pack('<3H7Bx',*face,*tex) for face,tex in zip(tri,slots))
    lengths,upper_begin,upper_end,motion = player_motion(data,rig,palette,walk)
    header = struct.pack('<4s5H7HHBB',b'MRC1',len(points),len(tri),len(palette),len(lengths),sum(lengths),
                         *lengths,lancer,upper_begin,upper_end)
    result = header + pages + vert + polygons + motion
    if walk:
        result += bytes(-len(result)%4) + aim_hud()
        if len(result)>MARCUS_BYTES-(4+2*621*4):
            raise ValueError('HUD would overlap the two replay tracks')
    if len(result)>MARCUS_BYTES:
        raise ValueError(f'Viewer overflow: {len(result)} bytes')
    print(f'Marcus: {len(faces)+(1530 if lancer else 0)} -> {len(tri)} triangles, {len(points)} vertices, '
          f'{len(palette)} joints, {sum(lengths)} frames, {len(result)} bytes')
    return result.ljust(MARCUS_BYTES,b'\0')
