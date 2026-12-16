"""The large cell block past the Combat door is still in SP_Prison_S02."""
from functools import cached_property

import numpy as np
from PIL import Image

from gears import require_game
from prison_lods import LODS, RoomLod, _mesh_lod, _static_surfaces, _size_limit, projected_lod
from prison_room import Room
from prison_ue3 import Level
from prison_s02 import Passage, DIFFUSE, WALLS

# Some of the layered UE3 materials use the same base map with different masks.
MATERIAL = {**DIFFUSE, 401:5950,406:5907,407:5914,415:5924,421:5936,426:5966,
    428:5970,429:5970,430:5970,431:5976,432:5978,435:5932,436:5992,437:5994,
    439:5998,443:5998,446:6017,447:6020,448:6025,452:6032,453:6036,454:6039,
    455:6041,457:6047,460:6051,461:6053,463:6058,464:6056,466:6062,468:6075,
    469:6078,471:6067,472:6069,475:6093,476:6096,477:6099,481:6106,485:6128,
    486:6120,487:6123,489:6127,492:6131,494:6136,500:6148,501:5932,502:6152,
    503:6160,504:5955,508:6017,510:5894,521:5927,1437:4190,1441:4222,1445:4231,
    1446:4233,1447:4235,1455:4260,1464:4196,1465:4186,1469:4218,1471:4282,1479:4288}


class SouthDoor(Level):
    """Only the moving door in the supplied S02 script layer."""
    def __init__(self, root):
        super().__init__(root, 'Maps/SP_Prison/SP_Prison_S02_Scripting.war',
                         'b2d47eec273e1cdf44f2877363aba7ef490d658aa45456e80bd2ae55ccd332eb')

    def actors(self):
        yield self.mesh_actor(3381)

    def bsp(self):
        return ()


class Block(Passage):
    def __init__(self, root=None):
        super().__init__(root)
        self.objects={m:self.owner(m).objects[m] for m in MATERIAL}

    def owner(self, material):
        return self.map if material>=1400 else self.props

    def texture(self,index):
        return (self.map if index<5000 else self.props).texture(index)

    @cached_property
    def pieces(self):
        rows=[]
        for i,mesh,v,uv,materials in self.props.actors():
            x,y,z=(v.min((0,1))+v.max((0,1)))*.5
            if not (-4780<x<-790 and -320<y<2590 and 66<z<1740):
                continue
            # No renderable solids for additive light cones or flat decals.
            if mesh in (3280,3283,3284,3285):
                continue
            keep=np.isin(materials,list(MATERIAL))
            if keep.any():
                rows.append((i,mesh,v[keep],uv[keep],materials[keep]))
        return rows

    def actors(self):
        return iter(self.pieces)

    def bsp(self):
        for i,m,v,t in self.polygons:
            if m in MATERIAL and v[:,0].max()<=-768 and v[:,0].min()>=-4780 and v[:,2].min()>=100:
                yield i,m,v,t

    def surfaces(self):
        for _,m,v,uv in self.bsp():
            n=np.cross(v[1]-v[0],v[2]-v[0])
            yield m,v[None],uv[None],np.broadcast_to(n,(1,3,3))
        yield from _static_surfaces(self.props,MATERIAL,{i for i,*_ in self.pieces})


class BlockBake(Room):
    diffuse=MATERIAL
    bsp_id=2402

    def bake(self):
        # Group coplanar relief at the depth of its facade. Close silhouettes
        # (walkways, rails, cover and columns) keep their own depth and parallax.
        nodes={i for i,m,v,t in self.bsp}
        def cast(name,w,h,origin,u,v,d,*,props=None,opaque=True,gain=1.6):
            tile=self.project(name,(w,h),origin,u,v,d,actors=set(self.actors) if props is None else props,
                              nodes=nodes if props is None else (),gain=gain)
            if opaque:
                tile[tile[:,:,3]<108]=[29,30,27,255]
            return tile
        X=(-3872,0,0)
        for side,sign,y in [('north',-1,300),('south',1,2004)]:
            wall=cast(side,256,128,(-800,y,1408),X,(0,0,-1280),(0,sign*720,0),gain=1.85)
            yy,xx=np.mgrid[:128,:256]
            glow=.52+.6*np.exp(-((yy-22)/28)**2)+.21*np.cos((xx-79)*np.pi/67)**2
            wall[:,:,:3]=np.clip(wall[:,:,:3]*glow[:,:,None],0,218)
        end=cast('far',256,192,(-3810,2368,1664),(0,-2432,0),(0,0,-1536),(-1000,0,0),gain=2.12)
        yy,xx=np.mgrid[:192,:256]
        light=np.exp(-((xx-133)/66)**2-((yy-37)/48)**2)
        end[:,:,:3]=np.clip(end[:,:,:3]*.84+light[:,:,None]*[65,62,49],0,230)
        cast('entry',128,128,(-1100,-64,1664),(0,2432,0),(0,0,-1536),(315,0,0),gain=1.45)
        # Reveal the actual portal, with the approach model retained behind it.
        self.tiles['entry'][104:,59:69]=0
        floor=cast('paving',256,160,(-800,2368,170),X,(0,-2432,0),(0,0,-69),gain=1.7)
        yy,xx=np.mgrid[:160,:256]
        light=.38+.72*np.exp(-((yy-86-.17*(xx-48))/29)**4-((xx-81)/99)**4)
        # Bake contact and skylight shadows in the same floor coordinates as the props.
        ax,ay=800+(xx+.5)*3872/256,2368-(yy+.5)*2432/160
        for x,y,w,h in [(1252,1196,247,282),(1590,989,236,243),(2021,1161,230,308),
                        (2495,270,482,1650),(2360,1700,554,504)]:
            dx=np.maximum(0,np.abs(ax-x-w*.5+23)-w*.5)
            dy=np.maximum(0,np.abs(ay-y-h*.5+45)-h*.5)
            light*=1-.75*np.exp(-(dx*dx+dy*dy)/3200)
        light*=.88+.12*np.cos((xx+yy*.34)*.29)**8
        floor[:,:,:3]=np.clip(floor[:,:,:3]*light[:,:,None],0,232)
        roof=cast('vault',256,96,(-800,2368,1386),X,(0,-2432,0),(0,0,376),gain=1.83)
        # The sloping glass above each gallery is emissive in the PC material.
        yy,xx=np.mgrid[:96,:256]
        panes=(abs(yy-48)>6)&(abs(yy-48)<26)&(xx>4)&(xx<252)
        masks=panes & ((xx%8)>0) & ((yy%6)>0)&((xx%64)>2)
        roof[masks,:3]=np.clip(roof[masks,:3]*.28+[159,164,149],0,228)
        cast('rail',128,32,(-1599,336,530),(-434,0,0),(0,0,-100),(0,-57,0),props={4121},opaque=False,gain=2.6)
        cast('walkway',128,32,(-1920,320,465),(-1024,0,0),(0,-384,0),(0,0,-49),props={3845},gain=2)
        cast('pillar',32,128,(-1976,395,772),(-144,0,0),(0,0,-644),(0,-160,0),props={3597},gain=1.8)
        cast('archway',128,64,(-1552,356,1152),(-256,0,0),(0,0,-166),(0,-104,0),props={4409},opaque=False,gain=2.15)
        cast('broken',128,128,(-2260,2016,435),(0,-1780,0),(0,0,-320),(-776,0,0),opaque=False,gain=1.95)
        cast('stone',128,64,(-1810,1190,233),(-530,0,0),(0,0,-115),(0,327,0),props={3605},opaque=False,gain=2.2)
        cast('cap',96,48,(-2015,1472,260),(-240,0,0),(0,-317,0),(0,0,-145),props={3605},gain=2.1)
        cast('rubble',96,80,(-2206,2356,352),(0,-766,0),(0,0,-230),(-870,0,0),props={3554,4441,4078,3834},opaque=False,gain=1.68)
        cast('brick',128,64,(-1224,1486,230),(0,-302,0),(0,0,-114),(-287,0,0),props={3344},opaque=False,gain=2.3)
        for name,gain in [('pillar',.37),('archway',.61),('rail',.42),('walkway',.49),
                          ('north',.60),('south',.88),('entry',.60),('far',.82),('cap',.77),
                          ('brick',.82),('stone',.83)]:
            tile=self.tiles[name]
            tile[:,:,:3]=np.clip(tile[:,:,:3]*gain,0,205)
        # Close only the body of the barrier. Its broken upper silhouette stays cut out.
        for name in ('stone','brick'):
            tile=self.tiles[name]
            tile[tile[:,:,3]<108]=[60,60,52,255]
        # Extend the dressed concrete into gaps in the top projection.
        top=self.tiles['cap']
        empty=top[:,:,:3].max(2)<=33
        top[empty]=self.tiles['brick'][:48,:96][empty]
        top[:,:,:3]=np.minimum(top[:,:,:3],161)
        # Material for the short stem of the entrance corridor.
        for name,base in [('return',self.tiles['north']),('ground',floor),('lintel',self.tiles['entry']),('roof',roof)]:
            self.tiles[name]=np.asarray(Image.fromarray(base).resize((64,64),Image.Resampling.BOX))
        # Count the actual unique input faces, including trim hidden by the bake.
        self.source_count=sum(len(v) for _,_,v,_,_ in self.level.pieces)+len(self.bsp)

    def south_door(self,root):
        # Project the hinges, handle and metal onto a separate moving grid.
        # Place both layers just in front of the static south wall.
        door=Room(SouthDoor(root))
        door.diffuse={3533:9000,3534:9002}
        across,down=(-216,0,0),(0,0,-252)
        tile=door.project('cellDoor',(64,64),(-1104,2340,380),across,down,
                          (0,92,0),actors=(3381,),gain=2.3)
        tile[tile[:,:,3]<108]=[33,31,27,255]
        self.tiles['cellDoor']=tile
        self.tiles['doorShade']=np.full((8,8,4),[16,17,17,255],dtype=np.uint8)
        self.source_count+=sum(door.source.values())
        self.patch('doorShade',(-1104,2360,380),across,down,2,3,128,246)
        self.patch('cellDoor',(-1104,2352,380),across,down,4,4,128,222)

    def model(self):
        add=self.patch
        # Source space: -X runs away from the threshold. Keep the long floor
        # as one grid. Distant patches are coarsened before clipping at runtime.
        add('paving',(-800,2368,128),(-3872,0,0),(0,-2432,0),12,8,125,246)
        add('vault',(-800,2368,1472),(-3872,0,0),(0,-2432,0),10,6,124,249)
        add('entry',(-800,-64,1664),(0,2432,0),(0,0,-1536),10,6,127,248)
        add('far',(-4672,2368,1664),(0,-2432,0),(0,0,-1536),10,6,136,248)
        for i,(side,y,edge) in enumerate([('north',-64,320),('south',2368,1984)]):
            add(side,(-800,y,1408),(-3872,0,0),(0,0,-1280),12,7,128,247)
            add('vault',(-800,y,1408),(-3872,0,0),(0,edge-y,80),8,1,86,246)
            for floor in (448,768):
                add('walkway',(-800,edge,floor),(-3872,0,0),(0,y-edge,0),12,2,98,241)
                for j in range(4):
                    x=-800-968*j
                    add('rail',(x,edge,floor+81),(-968,0,0),(0,0,-97),4,1,119,232)
            for j in range(7):
                x=-1536-512*j
                add('pillar',(x+70,edge,1152),(-140,0,0),(0,0,-1024),1,4,128,229)
                add('pillar',(x+70,edge,1152),(0,(y-edge)//3,0),(0,0,-1024),1,4,92,230)
                add('archway',(x,edge,1152),(-512,0,0),(0,0,-250),2,1,146,235)
        # Far bridge, centre collapse, and the three freestanding barriers.
        add('rail',(-4020,1984,861),(0,-1664,0),(0,0,-113),6,1,136,234)
        add('walkway',(-4020,1984,768),(0,-1664,0),(0,0,-58),6,1,96,235)
        for x,light in [(-2630,119),(-2910,92)]:
            add('broken',(x,2016,435),(0,-1780,0),(0,0,-320),8,3,light,230)
        add('rubble',(-2400,2356,352),(0,-766,0),(0,0,-224),5,2,110,229)
        add('rubble',(-2570,830,352),(0,-766,0),(0,0,-224),5,2,142,229)
        for x,y,w,d,l in [(1252,1196,247,282,163),(1590,989,236,243,155),(2021,1161,230,308,141)]:
            for xx in (-x,-x-w):
                add('brick',(xx,y+d,224),(0,-d,0),(0,0,-96),4,2,l,224)
            for yy in (y,y+d):
                add('stone',(-x,yy,224),(-w,0,0),(0,0,-96),4,2,l-25,224)
            add('cap',(-x,y+d,224),(-w,0,0),(0,-d,0),3,3,l,223)
        for y in (1024,1280):
            add('return',(-384,y,448),(-416,0,0),(0,0,-320),5,4,90,240)
        add('ground',(-384,1280,128),(-416,0,0),(0,-256,0),6,4,78,242)
        add('roof',(-384,1280,448),(-416,0,0),(0,-256,0),4,2,65,242)
        add('lintel',(-384,1024,448),(0,256,0),(0,0,-320),3,3,70,242)


def block_lods(root=None,details=LODS,door=False):
    require_game()
    level=Block(root)
    for detail in details:
        if detail.cluster_size is not None:
            yield _mesh_lod(level,detail,level.surfaces(),MATERIAL,'s02_block')
        else:
            room=BlockBake(level)
            room.bake()
            room.model()
            if door:
                room.south_door(root)
            tiles={k:_size_limit(v,detail.texture_limit) for k,v in room.tiles.items()}
            yield RoomLod(detail,projected_lod(room.patches),tiles,room.source_count,
                          tuple(room.draw_settings),frozenset(tiles),'s02_block')
