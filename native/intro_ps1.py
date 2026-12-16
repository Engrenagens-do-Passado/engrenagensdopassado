"""Build a lifetime-ordered, launch-only PS1 prison cinematic from the PC data."""
import struct

import numpy as np
from PIL import Image

import dom
import gears
import intro
import intro_captions as captions
import marcus
import wretch
from dom_lods import _atlas, simplify_body
from prison_room import Room

END = intro.FRAMES
TEXTURE = 512+256*240
HEADER = struct.Struct('<I6H4B')
FACE = struct.Struct('<3H6B')


def pose_bytes(xyz,rotation):
    basis = marcus.quantize(rotation,4096).reshape(-1,9)
    return np.column_stack((basis,marcus.quantize(xyz,16).reshape(-1,3))).astype('<i2').tobytes()


def texture(pixels):
    canvas = Image.new('RGB',(256,240))
    canvas.paste(Image.fromarray(pixels),(0,0))
    image = canvas.quantize(colors=256)
    r,g,b = np.array(image.getpalette(),dtype=np.uint16).reshape(-1,3).T>>3
    palette = np.maximum(1,r+(g<<5)+(b<<10)).astype('<u2')
    return palette.tobytes().ljust(512,b'\0')+image.tobytes()


def block(kind,page,first,last,verts,faces,poses,joints,image=b'',step=2):
    n,m = len(verts)//20,len(faces)//12
    frames = len(poses)//(24*joints)
    if (n>768 or joints>128 or len(image) not in (0,TEXTURE) or
            frames!=((last-first-1)//step+1 if step else 1)):
        raise ValueError(f'Invalid intro actor {kind}, {n} vertices, {frames} frames')
    size = HEADER.size+len(image)+len(verts)+len(faces)+len(poses)
    print(f'Intro actor {kind}: {m} triangles, {joints} joints, {size} bytes')
    return HEADER.pack(size,first,last,n,m,joints,frames,page,kind,bool(image),step)+image+verts+faces+poses


def remap(rig):
    # The two hand attachments are at the end of the gameplay track set.
    channels = [*range(39),*range(40,62),*range(63,75),39,62]
    return rig[0],[channels[j] if j is not None else None for j in rig[1]],rig[2],rig[3]


def camera_path(scene,times):
    xyz,basis = intro.transform(scene,42,1688,times)
    # The baked Camera03 path crosses Dom's shoulder on the reduced set.
    # Ease the lens back through the doorway for the last reverse shot.
    keys = np.array([[33,0,0,0],[36,-14,0,6],[38,-32,13,13],[40,-35,16,9],
                     [42,-38,23,3],[43,-29,19,2],[44,-20,23,1],[46,-10,26,1],
                     [48,-10,32,0],[52,-14,36,1],[53,-14,40,1],[54,-18,40,3],
                     [55,-12,51,3],[57,-8,90,2]])
    for i in range(3):
        xyz[:,i] += np.interp(times,keys[:,0],keys[:,i+1])
    return xyz,basis


def material(p,f,s,body,pixels,prop):
    count = prop[0] if prop else len(f)
    image,uv = _atlas(p,f[:count],s,body[1],body[2],pixels,240)
    uv = (uv*240).astype(int).reshape(-1,3,2)
    if prop:
        # Pack the attached visual into unused texels beside the body.
        # Both share a single CLUT and a single VRAM lifetime.
        _,geo,polys,coords,tex = prop
        material,extra = _atlas(p,f[count:],geo,polys,coords,tex,80)
        uv2 = (extra*80).astype(int).reshape(-1,3,2)
        if count>784 or len(uv2)>100:
            raise ValueError('Actor texture budget exceeded')
        image = np.pad(image,((0,0),(0,16),(0,0)))
        for k,tri in enumerate(uv2):
            u,v = tri[0]//8*8
            x,y = 224+8*(k%4),8*(k//4)
            image[y:y+8,x:x+8] = material[v:v+8,u:u+8]
            tri += [x-u,y-v]
        uv = np.concatenate((uv,uv2))
    return image,uv.reshape(-1,6)


def jack_motion(scene,rig,times):
    xyz,rotation = intro.transform(scene,2667,1683,times)
    # Keep the retreating drone in front of the simplified hall pillar.
    # The weld is behind the closed door. After it, Jack rises past Dom.
    u = np.clip((times-23.35)/1.1,0,1)
    u = (u*u*(3-2*u))[:,None]
    xyz += u*np.column_stack((-23+3*(times-25),-124-21*(times-25),15+3*(times-25)))
    # Skin positions are in the root's local coordinates. Include the rest
    # matrix even for a rigid body, or Jack tips onto his back.
    placement = xyz,rotation*.71
    bind = marcus.compose(rig[0],rig[2][None].copy(),rig[3][None].copy())
    return intro.world(placement,bind)


def jack_lights(scene,rig,vertices,faces,atlas):
    # Each pair of lenses uses the same island in COG_BOT_CP_Emissive.
    # The coarse LOD loses the lens faces. Restore them in mesh space so
    # the depth table still occludes them behind the door and the actors.
    source = scene.texture(3254)[206:222,70:86,2].astype(float)
    glow = np.clip((source-12)/max(1.,source.max()-12),0,1)
    colors = np.array([10,25,110])+glow[:,:,None]*[159,172,145]
    atlas = np.pad(atlas,((0,0),(0,16),(0,0)))
    atlas[:,240:] = np.tile(colors.astype('B'),(15,1,1))
    for x in (-11,11):
        for y,z in ((20,4),(21,14)):
            base = len(vertices)//20
            points = np.array([[x+dx,y,z+dz] for dz in (4,-4) for dx in (-4,4)])
            local = (points-rig[2][0]) @ rig[3][0]
            for p in marcus.quantize(local,64):
                vertices += struct.pack('<3h12xBx',*p,1)
            faces += FACE.pack(base,base+1,base+2,241,1,254,1,241,14)
            faces += FACE.pack(base+2,base+1,base+3,241,14,254,1,254,14)
    return vertices,faces,atlas


def cast(scene):
    from character_content import animation_set, character
    names = ('','dom','marcus','bag','marcus_cell','jack','wretch','wretch')
    cue = {k:int(np.ceil(t*intro.FPS)) for k,t in intro.events(scene).items()}
    parts = []
    def actor(kind,page,first,last,body,rig,pixels,budget,motion,focus=(0,8,149)):
        name = names[kind]
        body,rig,pixels = character(name,body,rig,pixels)
        p,f = simplify_body(*body[:2],budget,focus,closeup=kind in (1,2))
        p,f,pal,v,s,prop = marcus.bind_character(body,rig,p,f,100 if kind in (1,2) else 0)
        atlas,uv = material(p,f,s,body,pixels,prop)
        faces = b''.join(FACE.pack(*a,*b) for a,b in zip(f,uv,strict=True))
        if kind==5:
            v,faces,atlas = jack_lights(scene,rig,v,faces,atlas)
        ticks = np.arange(first,last,2)
        motion_id = 'opening_'+str(kind)
        keys = motion(rig,ticks/intro.FPS)
        t,r = animation_set(name,rig,{motion_id:keys},hz=intro.FPS/2,loop=False,
                            scale=.71 if kind==5 else 1.)[motion_id]
        if kind==2:
            # Align the armored take with the preceding shadow in the cell.
            t += [-79,-12,0]
            # Bring the two-shot out from behind Dom's foreground shoulder.
            weight = np.clip((ticks-1430)/145,0,1)
            t += (weight*weight*(3-2*weight))[:,None,None]*[-27,21,0]
            # The socket has no body weights. Collapse only its attached
            # geometry until Matinee's reveal, keeping the body pose intact.
            if np.any(body[3]==marcus.HAND_ATTACHMENT):
                raise ValueError('Attachment unexpectedly influences the body')
            r[ticks<cue['TurnOnMarcusAR'],marcus.HAND_ATTACHMENT] = 0
        poses = pose_bytes(t[:,pal],r[:,pal])
        parts.append(block(kind,page,first,last,v,faces,poses,len(pal),texture(atlas) if kind!=7 else b''))

    def motion(actor,track,clip,clock,yaw=-90):
        def animate(rig,times):
            keys = intro.evaluate(scene,rig,clip,intro.clip_clock(scene,clock,times))
            return intro.world(intro.transform(scene,actor,track,times),keys,yaw)
        return animate

    *body,rig,pixels = dom.source()
    rig = remap(rig)
    actor(1,0,470,END,body,rig,pixels,736,motion(2662,1679,24,1654))
    data = marcus.package()
    rig = remap(marcus.skeleton(data))
    pixels = np.asarray(gears.decode_texture(data,24389387,2048,2048,True,'Marcus'))[:,:,:3]
    actor(2,1,cue['TurnOnMarcus'],END,marcus.mesh(data),rig,pixels,768,motion(2663,1678,23,1653))
    body,rig,pixels = intro.cinematic_mesh(scene,2661)
    actor(3,8,cue['Unhide_Bag'],END,body,rig,pixels,154,motion(2666,1689,25,1658,0))
    body,rig,pixels = intro.cinematic_mesh(scene,2659)
    actor(4,1,390,cue['TurnoffShadowMarcus'],body,rig,pixels,512,motion(2665,1687,23,1657))
    body,rig,pixels = intro.cinematic_mesh(scene,2658)
    # Jack_FadeOUT begins a delay before the hide/destroy action.
    delay = scene.properties(2606)[0]['FloatValue']
    actor(5,2,465,cue['Jack_FadeOUT']+round(delay*intro.FPS),body,rig,pixels,490,
          lambda rig,t:jack_motion(scene,rig,t))
    body,rig,pixels,clips,keys,_ = wretch.source()
    for kind,group,key in ((6,(2664,1686),'Wretch02'),(7,(2668,1684),'Wretch04')):
        actor(kind,3,30,cue['TurnOffWretches'],body,rig,pixels,448,
              lambda rig,t:intro.wretch_motion(scene,t,group,clips,keys[key]),wretch.head(rig))
    return parts


def scenery_model(name,vertices,faces,atlas):
    """Import the indexed set before quantizing it for the PS1."""
    from character_content import AXES, surface
    from game_content import geometry
    xyz,uv,joints,shade = zip(*vertices)
    size = np.array(atlas.shape[1::-1])
    mesh = surface(np.asarray(xyz),np.asarray(faces),np.asarray(uv)/size,'surface')
    model,image,meta = geometry('rooms/sp_prison_opening/'+name,mesh,atlas,
                               dict(joints=joints,shade=shade))
    points = marcus.quantize(model.positions @ AXES,16)
    coords = np.rint(model.texcoords*size).astype(int)
    verts = b''.join(struct.pack('<3h6xBB6x',*p,joint,light)
                     for p,joint,light in zip(points,meta['joints'],meta['shade'],strict=True))
    polygons = b''.join(FACE.pack(*tri,*coords[tri].ravel()) for tri in model.indices.reshape(-1,3))
    return verts,polygons,texture(image)


def scenery(scene):
    room = Room(intro.Level())
    room.bake()
    parts = []
    for page,names in enumerate((('side','back','rubble','metal'),
                                 ('floor','windows','pillar','roof'),('arch','front','exit','end')),5):
        atlas = np.zeros((240,256,3),np.uint8)
        v,f = [],[]
        for i,key in enumerate(names):
            x,y = (i%2)*128,(i//2)*120
            image = Image.fromarray(room.tiles[key][:,:,:3])
            if key=='pillar':
                # Preserve the opaque width. The rectangular bake also
                # contains empty margins which otherwise become black bars.
                image = image.crop((10,0,38,128))
            atlas[y:y+120,x:x+128] = np.asarray(image.resize((128,120)))
        def grid(key,origin,across,down,cols,rows,shade,uv=(0,0,1,1),bone=0):
            pos = len(v)
            x,y = (names.index(key)%2)*128,(names.index(key)//2)*120
            def tex(i,j):
                a,b,c,d = uv
                return (round(x+1+125*(a+(c-a)*i/cols)),round(y+1+117*(b+(d-b)*j/rows)))
            for j in range(rows+1):
                for i in range(cols+1):
                    p = np.array(origin)+np.array(across)*(i/cols)+np.array(down)*(j/rows)
                    v.append((p,tex(i,j),bone,shade))
                    if i==cols or j==rows:continue
                    a = pos+(cols+1)*j+i
                    b = a+cols+1
                    f.append((a,a+1,b))
                    f.append((b,a+1,b+1))
        if page==5:
            for x in (0,256):
                grid('side',(x,432,400),(0,336,0),(0,0,-288),6,5,134)
            grid('back',(0,432,400),(256,0,0),(0,0,-288),5,5,125)
            grid('rubble',(0,768,112),(256,0,0),(0,-336,0),5,6,128)
            for x in range(5,256,25):
                grid('metal',(x,432,390),(6,0,0),(0,336,0),1,5,80)
            for y in range(441,768,28):
                grid('metal',(0,y,392),(256,0,0),(0,5,0),4,1,98)
            grid('back',(-150,250,615),(590,0,0),(0,680,0),5,5,180)
        if page==6:
            grid('floor',(-352,1408,128),(992,0,0),(0,-640,0),10,7,140)
            grid('windows',(-352,1408,640),(992,0,0),(0,0,-512),9,4,189)
            grid('roof',(-352,768,628),(992,0,0),(0,640,0),8,4,144)
            for x in (-256,0,256,512):
                grid('pillar',(x-28,895,528),(56,0,0),(0,0,-400),2,4,128)
        if page==7:
            for x,w,z,h in ((0,36,400,288),(216,40,400,288),(36,180,400,80)):
                grid('arch',(x,764,z),(w,0,0),(0,0,-h),max(1,w//34),max(1,h//36),166,
                     (x/256,(400-z)/288,(x+w)/256,(400-z+h)/288))
            for x,w in ((-352,352),(256,384)):
                grid('front',(x,768,640),(w,0,0),(0,0,-512),4,5,155)
            for key,x in (('exit',-352),('end',640)):
                grid(key,(x,768,640),(0,640,0),(0,0,-512),5,5,126)
        verts,faces,image = scenery_model(names[0],v,f,atlas)
        parts.append(block(0,page,0,END,verts,faces,bytes(24),1,image,0))

    # Bake the moving door separately from the fixed arch. Leave its hatch open.
    p,uv,faces,mats = scene.mesh(3240)
    room.level = scene
    room.actors = {9000:(3240,p[faces],uv[faces],mats)}
    room.diffuse = {1700:3263,1701:3265}
    image = room.project('gate',(128,120),(-179,25,202),(179,0,0),(0,0,-202),
                         (0,-50,0),actors=(9000,),gain=1.34)
    names = ['gate']
    v,f = [],[]
    for x,w,z,h in ((-178,178,201,51),(-178,178,131,131),(-178,66,150,19),
                    (-68,68,150,19),(-112,44,150,19)):
        hatch = x==-112
        grid('gate',(x,-4 if hatch else 4,z),(w,0,0),(0,0,-h),max(1,w//32),max(1,h//34),
             146,(.15,.5,.45,.62) if hatch else ((x+178)/178,(201-z)/201,(x+w+178)/178,(201-z+h)/201),int(hatch))
    times = np.arange(0,END,2)/intro.FPS
    xyz,r = intro.transform(scene,1621,1680,times)
    r = r @ np.diag([1.03,1.,1.04])
    shift = intro.curve(scene,1681,0,times)
    hatch = xyz-np.einsum('fij,fj->fi',r,shift)
    poses = pose_bytes(np.stack([xyz,hatch],axis=1),np.stack([r,r],axis=1))
    verts,faces,tex = scenery_model('gate',v,f,image[:,:,:3])
    parts.append(block(8,4,0,END,verts,faces,poses,2,tex))
    return parts


def packet(steps=False, *, compact=False, packed=False):
    if packed and not compact:
        raise ValueError('Packed player requires a compact opening')
    limit = gears.opening_bytes(compact, packed)
    if compact and not steps:
        raise ValueError('Compact tracks end at the campaign handoff')
    intro.verify()
    scene = intro.Level(package=wretch.SCENE,checksum=wretch.SCENE_HASH)
    xyz,basis = camera_path(scene,np.arange(END)/intro.FPS)
    camera = pose_bytes(xyz,basis.transpose(0,2,1))
    parts = scenery(scene)+cast(scene)
    if [HEADER.unpack_from(p)[2] for p in parts]!=sorted(
            (HEADER.unpack_from(p)[2] for p in parts),reverse=True):
        raise ValueError('Scene blocks must be stacked in lifetime order')
    cues = captions.dialogue(scene)
    if steps:
        from steps_audio import timed
        cues = timed(cues)
    lines,font = captions.typeset(cues,intro.FPS)
    if compact:
        from intro_compact import SCRATCH_BYTES, compact_actors, group_uploads, work_bytes
        from stream_pages import PAGE
        parts = compact_actors(parts, linked=packed)
        tracks, uploads = group_uploads(parts)
        # Font DMA completes before the per-actor cache and upload scratch.
        # Larger transform scratch is only created after all tiles return.
        work = work_bytes(parts)
        if (work-SCRATCH_BYTES+PAGE > captions.FONT_BYTES or
                12+len(camera)+len(lines)+len(tracks)+work > limit):
            raise ValueError('CIN3 scratch overlaps a live actor or texture')
        data = camera+lines+tracks+uploads
    else:
        data = camera+lines+b''.join(parts)
    raw = struct.pack('<4sIHH',b'CIN3' if compact else b'CIN2',12+len(data),END,len(parts))+data
    print('Opening data:',len(raw))
    if compact:
        return gears.seal_opening(raw, font, packed=packed)
    if len(raw)+captions.FONT_BYTES>limit:
        raise ValueError('Not enough space for the scene and its scratch buffer')
    return raw.ljust(limit-captions.FONT_BYTES,b'\0')+font
