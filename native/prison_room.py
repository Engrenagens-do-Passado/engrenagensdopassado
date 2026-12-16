"""Project the supplied S01 room onto a small static mesh at launch, in memory."""

import numpy as np
from PIL import Image
import open3d as o3
from scipy.ndimage import maximum_filter

from prison_lods import DIFFUSE


def sample(tex, uv):
    h,w = tex.shape[:2]
    x,y = np.floor(uv*np.array([w,h])).astype(int).T
    return tex[y%h,x%w,:3].astype(float)


class Room:
    diffuse = DIFFUSE
    bsp_id = 1945
    def __init__(self, level):
        self.level = level
        self.actors = {i:(mi,p,uv,m) for i,mi,p,uv,m in level.actors()}
        self.bsp = list(level.bsp())
        self.source = {}
        self.tiles = {}
        self.patches = []
        self.draw_settings = []

    def project(self, name, size, origin, across, down, depth, meshes=(), nodes=(), actors=(), gain=1.0):
        # Orthographic rays hit only the layer assigned to this patch. For
        # example the bent door stays separate from the cell behind it.
        width,height = size
        xyz, uv, mat, source = [], [], [], []
        for i,(mi,v,t,m) in self.actors.items():
            if mi in meshes or i in actors:
                xyz.append(v)
                uv.append(t)
                mat.append(m)
                source.append(np.column_stack((np.full(len(v),i),np.arange(len(v)))))
        for j,m,v,t in self.bsp:
            if j in nodes:
                xyz.append(v[None])
                uv.append(t[None])
                mat.append([m])
                source.append([[self.bsp_id,j]])
        xyz = np.concatenate(xyz)
        uv,mat,source = np.concatenate(uv),np.concatenate(mat),np.vstack(source)
        base = np.array(origin,dtype=float)
        a,b,d = map(np.asarray,(across,down,depth))
        corners = np.array([base,base+a,base+b,base+a+b])
        lo,hi = np.minimum(corners,corners+d).min(0),np.maximum(corners,corners+d).max(0)
        keep = ((xyz.max(1)>=lo-.05)&(xyz.min(1)<=hi+.05)).all(1)
        xyz,uv,mat,source = (v[keep] for v in (xyz,uv,mat,source))
        for i,k in source:
            if i==self.bsp_id:
                self.source[i,k] = sum(1 for j,*_ in self.bsp if j==k)
            else:
                self.source[i,0] = len(self.actors[i][1])
        scene = o3.t.geometry.RaycastingScene()
        scene.add_triangles(o3.core.Tensor(xyz.reshape(-1,3),dtype=o3.core.Dtype.Float32),
                            o3.core.Tensor(np.arange(xyz.size//3,dtype=np.uint32).reshape(-1,3)))
        # Supersample the bake, never the in-game framebuffer.
        yy,xx = np.mgrid[:height*2,:width*2]
        pos = base+(xx[...,None]+.5)*a/(2*width)+(yy[...,None]+.5)*b/(2*height)
        ray = np.broadcast_to(d,pos.shape)
        cast = scene.cast_rays(o3.core.Tensor(np.concatenate([pos,ray],axis=2).astype('f')))
        z = cast['t_hit'].numpy()
        valid = z<=1.0001
        face = cast['primitive_ids'].numpy()[valid]
        bary = cast['primitive_uvs'].numpy()[valid]
        coord = uv[face]
        tc = coord[:,0]+np.einsum('ijk,ij->ik',coord[:,1:]-coord[:,0:1],bary)
        color = np.zeros((len(face),3))
        for m in np.unique(mat[face]):
            sel = mat[face]==m
            color[sel] = sample(self.level.texture(self.diffuse[m]),tc[sel])
        # Broad skylight from the barred windows. Small cavities, seams and
        # trim are retained from depth discontinuities in the original mesh.
        normal = cast['primitive_normals'].numpy()[valid]
        sign = np.where(normal@d>0,-1.,1.)
        light = np.clip(.78+(normal@[-.24,.27,.48])*sign,.42,1.24)
        surface = (pos[valid]+z[valid,None]*d)
        x,y,h = surface.T
        proximity = np.maximum(0.,h-128)
        light *= .65+.35*np.minimum(proximity/65,1)
        light *= .87+.13*np.cos((x-128)*np.pi/128)
        depthmap = np.where(valid,1-z,0)*np.linalg.norm(d)
        cavity = maximum_filter(depthmap,5)-depthmap
        light *= np.clip(1-.019*cavity[valid],.60,1)
        value = color.mean(1)
        shade = np.maximum(0, (value-68)*1.25+75)*light*gain
        pixels = np.zeros((*z.shape,3))
        pixels[valid] = np.clip((shade[:,None]+(color-value[:,None])*.24)*[1.,1.015,.96],9,238)
        rgba = np.dstack((pixels,255*valid)).astype('uint8')
        tile = np.array(Image.fromarray(rgba).resize((width,height),Image.Resampling.BOX))
        self.tiles[name] = tile
        return tile

    def bake(self):
        # The hall runs from X -352 to 640. Cell entrances are on Y 768,
        # windows on Y 1408. Coordinates below are in the cooked map frame.
        def nodes(axis, at):
            return {i for i,m,v,t in self.bsp if m in DIFFUSE and np.abs(v[:,axis]-at).max()<.1}

        w = self.project('windows',(256,128),(-352,1300,640),(992,0,0),(0,0,-512),(0,140,0),
                         (2982,2993,2992,2984,3014,2991),nodes(1,1408),gain=1.90)
        # Preserve the backlighting of the openings after palette reduction.
        y,x = np.mgrid[:128,:256]
        x = -352+(x+.5)*992/256
        z = 640-(y+.5)*4
        for cx in (-128,128,384):
            inside = (abs(x-cx)<38)&(abs(z-384)<38)
            bar = (np.abs((x-cx+12)%24-12)<3.2)
            w[inside,:3] = [228,225,191]
            w[inside&bar,:3] = [40,40,34]
            w[inside,3] = 255
            glow = np.exp(-((x-cx)/90)**2-((z-374)/81)**2)*23
            w[:,:,:3] = np.minimum(255,w[:,:,:3]+glow[:,:,None])
        moss = self.level.texture(3540)
        stain = sample(moss,np.column_stack((x.ravel()/390,1-(z.ravel()-166)/182))).reshape(128,256,3)
        band = np.clip((300-z)/80,0,1)*np.clip((z-178)/36,0,1)
        w[:,:,:3] = w[:,:,:3]*(1-.62*band[:,:,None]*(1-stain/255))

        self.project('front',(256,128),(-352,896,640),(992,0,0),(0,0,-512),(0,-156,0),
                     (2985,2990,2996,2998,3001,3004,3021,3022),nodes(1,768),gain=1.3)
        wall = self.tiles['front']
        closed = (wall[:,:,3]<108)&((z>364)|(x<-245)|(x>510))
        wall[closed] = [27,27,25,255]
        self.project('exit',(128,128),(-214,768,640),(0,640,0),(0,0,-512),(-145,0,0),
                     (2984,2992,3003,3000),nodes(0,-352),gain=1.45)
        self.project('end',(128,128),(550,768,640),(0,640,0),(0,0,-512),(100,0,0),
                     (2984,2992,2994,2995,2996,3000,3003,3004,3015),nodes(0,640),gain=1.35)
        self.project('pillar',(48,128),(-64,920,528),(128,0,0),(0,0,-400),(0,-149,0),
                     (2985,2997,2998,2999,3002,3004),gain=1.6)
        # Fit the detached door to its own local horizontal axis, preserving
        # the angle and depth of the original actor instead of flattening it.
        door = self.actors[3026][1].reshape(-1,3)
        _,axes = np.linalg.eigh(np.cov(door[:,:2].T))
        right = np.r_[axes[:,1],0]
        forward = np.r_[axes[:,0],0]
        lower,upper = (door@right).min(),(door@right).max()
        self.door = right*lower+forward*np.median(door@forward)+[0,0,door[:,2].max()]
        self.door_width = right*(upper-lower)
        self.door_height = np.array([0,0,door[:,2].min()-door[:,2].max()])
        self.project('door',(112,128),self.door-64*forward,self.door_width,self.door_height,
                     128*forward,actors=(3026,),gain=1.85)
        self.project('heater',(96,64),(215,1360,207),(114,0,0),(0,0,-80),(0,46,0),
                     actors=(3188,),gain=2.)

        floor = self.project('floor',(256,192),(-352,1408,146),(992,0,0),(0,-640,0),(0,0,-40),
                     (3019,),nodes(2,128)|nodes(2,124)|nodes(2,112),gain=1.55)
        y,x = np.mgrid[:192,:256]
        x = -352+(x+.5)*992/256
        depth = 1408-(y+.5)*640/192
        # Sunlight falls towards the cell doors from the three openings.
        illumination = np.ones_like(x)*.55
        for cx in (-128,128,384):
            illumination += .76*np.exp(-((x-cx-48)/85)**2-((depth-1032)/217)**2)
        illumination += .6*np.exp(-((x+345)/155)**2-((depth-1150)/96)**2)
        floor[:,:,:3] = np.clip(floor[:,:,:3]*illumination[:,:,None],6,210)
        self.project('roof',(256,64),(-352,768,430),(992,0,0),(0,640,0),(0,0,220),
                     (2992,3003,3008,2998,3004),nodes(2,640)|nodes(2,608),gain=1.35)
        self.project('side',(128,128),(154,432,400),(0,336,0),(0,0,-288),(112,0,0),
                     nodes=nodes(0,256),gain=1.4)
        self.project('back',(128,128),(16,590,400),(224,0,0),(0,0,-288),(0,-161,0),
                     (3010,),nodes(1,432),gain=1.5)
        self.project('rubble',(128,128),(16,828,168),(224,0,0),(0,-380,0),(0,0,-80),
                     (3006,3000),nodes(2,112),gain=1.6)
        self.project('ceiling',(128,128),(16,448,302),(224,0,0),(0,320,0),(0,0,126),
                     (2989,),nodes(2,400),gain=1.3)
        self.project('arch',(128,128),(0,688,400),(256,0,0),(0,0,-288),(0,88,0),
                     (2990,),nodes(1,768),gain=1.25)
        self.project('metal',(128,128),(-42,885,385),(84,0,0),(0,0,-257),(0,-160,0),
                     (2985,2997,2999,3002),gain=1.55)

        # Fill edges shared with the next streaming sector. Do not import S02.
        for name in ('windows','roof','side','floor','back','end','ceiling','rubble'):
            pixels = self.tiles[name]
            missing = pixels[:,:,3]<112
            if name=='ceiling':
                pixels[missing,:3] = [22,22,19]
            elif name=='floor':
                pixels[missing,:3] = [44,43,38]
            else:
                pixels[missing,:3] = [32,32,28]
            pixels[missing,3] = 255
        # Project two static detail layers from the map. Decal placement is
        # estimated from the supplied PC recording in the central bay.
        for tex,cx,cy,w,h in ((3557,134,991,132,183),(3550,86,904,136,122)):
            mask = (abs(x-cx)<w/2)&(abs(depth-cy)<h/2)
            image = self.level.texture(tex)
            uv = np.stack(((x[mask]-cx)/w+.5,(depth[mask]-cy)/h+.5),1)
            ink = sample(image,uv)
            alpha = sample(image[:,:, [3,3,3]],uv)/255
            floor[mask,:3] = floor[mask,:3]*(1+alpha*(np.clip(ink/255,.14,1)-1))
        # The exit is cut at the streaming boundary. Give its reveal some
        # depth using a sunlit fragment from the S01 exterior.
        outside = self.level.texture(3425)
        tile = np.array(Image.fromarray(outside).resize((96,60)))
        tile[:,:,:3] = np.clip(tile[:,:,:3].astype(float)*1.2+87,0,250)
        tile[:,:,3] = 255
        self.tiles['outside'] = tile

    def patch(self, name, corner, u, v, cols=1, rows=1, brightness=128, order=248):
        """The three corners define one regular tessellation in world space."""
        self.patches.append((name,corner,u,v,cols,rows))
        self.draw_settings.append((brightness,order))

    def model(self, connected=False):
        # Retain the envelope and the cell opening. Additional splits keep
        # texture distortion manageable with the PS1 affine interpolator.
        self.patch('windows',(-352,1408,640),(992,0,0),(0,0,-512),10,5)
        self.patch('end',(640,768,640),(0,640,0),(0,0,-512),6,4)
        self.patch('exit',(-352,768,640),(0,640,0),(0,0,-512),6,5)
        self.patch('front',(-352,768,640),(992,0,0),(0,0,-512),12,5,128,244)
        self.patch('floor',(-352,1408,128),(992,0,0),(0,-640,0),12,8)
        self.patch('roof',(-352,768,634),(992,0,0),(0,640,0),6,4,110,250)
        # Cover the S01 time2Go destination (PathNode 62) and stop there.
        edge = -384 if connected else -712
        span = (-352-edge,0,0)
        if not connected:
            self.patch('outside',(-712,1020,452),(0,260,0),(0,0,-326),2,2,135,254)
        self.patch('rubble',(edge,1248,128),span,(0,-192,0),2,2,184,251)
        for y in (1056,1248):
            self.patch('side',(edge,y,416),span,(0,0,-288),2,3,115,251)
        self.patch('side',(edge,1056,416),span,(0,192,0),2,2,90,251)
        # Central cell, with a view through the frame on both sides.
        for x in (0,256):
            self.patch('side',(x,432,400),(0,336,0),(0,0,-272),4,3,96)
        self.patch('back',(0,432,400),(256,0,0),(0,0,-272),3,3,100)
        self.patch('rubble',(0,832,128),(256,0,0),(0,-400,0),3,5,93,246)
        self.patch('ceiling',(0,432,400),(256,0,0),(0,336,0),2,3,99)
        self.patch('arch',(0,746,400),(256,0,0),(0,0,-272),4,4,127,243)
        # The other cell stays sealed at this LOD. Its original door is
        # propped up at an angle in the hall.
        self.patch('back',(257,688,420),(270,0,0),(0,0,-304),3,3,59,250)
        self.patch('rubble',(256,832,128),(264,0,0),(0,-144,0),3,2,95,247)
        # Columns retain their silhouette and their side faces. The smaller
        # tubes, bolts, castings and vent holes live on the texture page.
        for x in (-256,0,256,512):
            self.patch('pillar',(x-57,861,528),(114,0,0),(0,0,-400),2,4,134,232)
            for s in (-1,1):
                self.patch('metal',(x+s*34,768,410),(0,93,0),(0,0,-282),1,3,87,234)
        self.patch('heater',(215,1378,207),(114,0,0),(0,0,-80),2,1,114,236)
        self.patch('door',self.door,self.door_width,self.door_height,3,3,136,229)
