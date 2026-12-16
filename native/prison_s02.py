"""First enclosed room of SP_Prison_S02, in the same UE3 frame as S01."""
from functools import cached_property

import numpy as np

from gears import require_game
from prison_ue3 import Level
from prison_lods import LODS, RoomLod, _mesh_lod, _static_surfaces, projected_lod, _size_limit
from prison_room import Room, sample

MAP = 'Maps/SP_Prison/SP_Prison_S02.war'
MESHES = 'Maps/SP_Prison/SP_Prison_S02_Meshes.war'
MAP_HASH = 'dddef9c64eafc60c0641b21144598d6280c6e40678010b74a138d27d2c92596c'
MESH_HASH = 'd5b1f8fee4acccd7377cbbd93cc2edde15a142ac1cde5e1f08a39d39e74dd814'

# Material and texture IDs occupy disjoint ranges in these two verified files.
WALLS = {1438:4196, 1439:4208, 1440:4212, 1442:4222, 1443:4213, 1444:4226,
         1454:4257, 1457:4264, 1458:4266, 1466:4218, 1467:4218, 1468:4218,
         1470:4218, 1472:4260, 1473:4282, 1474:4282, 1475:4181, 1476:4248}
FITTINGS = {403:5903, 416:5927, 418:5932, 419:5934, 427:5966, 433:5980,
            434:5982, 441:6000, 465:6012, 467:6072, 470:6083, 474:6091, 482:6112}
DISTANT = {400:5950,405:5906,408:5916,409:5919,412:5922,422:5945,438:5989,
           442:6003,444:6012,449:6027,450:6030,451:6034,456:6043,459:6049,
           488:6125,490:6130,491:6133,493:6063}
DIFFUSE = {**WALLS, **FITTINGS, **DISTANT}
NODES = {903,904,905,906,907,908,909,910,946,995,998,999,1000,
         *range(920,943), *range(947,964)}
ACTORS = {
    3330,4166,4087,4415,4416,4417,                # grille, power box, pipes
    3423,3426,3428,3436,4291,4293,4296,4352,      # lights and window recesses
    3626,4334,3653,                               # door frames and rubble
    3818,4344,4355,4356,4357,4358,4359,4360,      # eight corner pieces
    4287,4346,4351,4353,                          # cornices
}


class Passage:
    def __init__(self, root=None):
        self.map = Level(root, MAP, MAP_HASH)
        self.props = Level(root, MESHES, MESH_HASH)
        self.objects = {m:self.owner(m).objects[m] for m in DIFFUSE}

    def owner(self, material):
        return self.map if material in WALLS else self.props

    def properties(self, material):
        return self.owner(material).properties(material)

    def texture(self, index):
        return (self.map if index in WALLS.values() else self.props).texture(index)

    @cached_property
    def polygons(self):
        return list(self.map.bsp(2402,794536,7440,32128,1587,133704))

    def bsp(self):
        return (row for row in self.polygons if row[0] in NODES)

    def actors(self):
        return (row for row in self.props.actors() if row[0] in ACTORS)

    def surfaces(self):
        for _,m,v,uv in self.bsp():
            normal = np.cross(v[1]-v[0], v[2]-v[0])
            yield m, v[None], uv[None], np.broadcast_to(normal, (1,3,3))
        yield from _static_surfaces(self.props, FITTINGS, ACTORS)

    def beyond(self):
        """Bake only the view through the far opening, with no S03 dependency."""
        import open3d as o3
        xyz,uv,mat = [],[],[]
        for _,m,v,t in self.polygons:
            if m in WALLS and v[:,0].min() < -805 and v[:,0].max()>-3640:
                xyz.append(v[None])
                uv.append(t[None])
                mat.append([m])
        for _,_,v,t,m in self.props.actors():
            x,y,z = (v.min((0,1))+v.max((0,1)))/2
            if -3640<x<-800 and 575<y<1890 and 20<z<1100:
                keep = np.isin(m,list(DIFFUSE))
                xyz.append(v[keep])
                uv.append(t[keep])
                mat.append(m[keep])
        points = np.concatenate(xyz)
        coords,materials = np.concatenate(uv),np.concatenate(mat)
        scene = o3.t.geometry.RaycastingScene()
        scene.add_triangles(o3.core.Tensor(points.reshape(-1,3).astype('f')),
                            o3.core.Tensor(np.arange(points.size//3,dtype=np.uint32).reshape(-1,3)))
        y,x = np.mgrid[:128,:128]
        # Perspective from the passage, looking along UE3 -X into the light.
        rays = np.empty((128,128,6),'f')
        rays[:,:,:3] = [-803,1152,254]
        rays[:,:,3:] = np.stack((np.full_like(x,-128),64-x,73-y),axis=-1)
        hit = scene.cast_rays(o3.core.Tensor(rays))
        depth = hit['t_hit'].numpy()
        valid = np.isfinite(depth)
        ids = hit['primitive_ids'].numpy()[valid]
        st = hit['primitive_uvs'].numpy()[valid]
        src = coords[ids]
        tc = src[:,0]+np.einsum('ijk,ij->ik',src[:,1:]-src[:,0:1],st)
        tile = np.full((128,128,4),255,'B')
        tile[:,:,:3] = [147,151,133]
        light = np.clip(.72+hit['primitive_normals'].numpy()[valid,2]*.45,.5,1.25)
        rgb = np.zeros((len(ids),3))
        for m in np.unique(materials[ids]):
            sel = materials[ids]==m
            rgb[sel] = sample(self.texture(DIFFUSE[m]),tc[sel])
        haze = np.clip(depth[valid]/55,.04,.56)
        rgb = rgb*light[:,None]*(1-haze[:,None])+haze[:,None]*[136,142,126]
        tile[valid,:3] = np.clip(rgb,0,248)
        return tile


class PassageBake(Room):
    diffuse = DIFFUSE
    bsp_id = 2402

    def bake(self):
        # From the two room sides, project the real recesses, lights and trim.
        left = self.project('s02glass',(256,192),(-768,1090,448),(384,0,0),(0,0,-320),
                            (0,-262,0),actors=(3423,3426,3428,3436,4291,4293,4296,4352,4351,4353),
                            nodes=(*range(920,931),*range(946,964)),gain=1.54)
        right = self.project('s02grid',(256,192),(-768,1220,448),(384,0,0),(0,0,-320),
                             (0,110,0),actors=(3330,4166,4087,4415,4416,4417,4287,4346),
                             nodes=(*range(932,937),*range(938,943)),gain=1.65)
        floor = self.project('s02floor',(128,128),(-768,1280,165),(384,0,0),(0,-256,0),
                             (0,0,-65),actors=(3653,),nodes=(931,),gain=1.6)
        self.project('s02roof',(128,128),(-768,1024,388),(384,0,0),(0,256,0),
                            (0,0,90),nodes=(937,),gain=1.6)
        self.project('s02post',(64,128),(-688,1057,384),(0,-36,0),(0,0,-256),(-88,0,0),
                     actors=(3818,4355),gain=1.85)
        self.project('s02out',(128,128),(-716,1024,448),(0,256,0),(0,0,-320),(-105,0,0),
                     actors=(3626,),nodes=(903,905,906,907,908,909,910),gain=1.8)
        self.project('s02in',(128,128),(-452,1024,448),(0,256,0),(0,0,-320),(114,0,0),
                     actors=(4334,),gain=1.55)
        self.tiles['s02view'] = self.level.beyond()
        for name in ('s02glass','s02grid','s02roof','s02floor','s02post','s02out','s02in'):
            tile = self.tiles[name]
            h,w = tile.shape[:2]
            yy,xx = np.mgrid[:h,:w]
            fill = tile[:,:,3]<108
            if name in ('s02in','s02out'):
                opening = (xx>=16)&(xx<112)&(yy>=13)
                fill &= ~opening
                tile[opening & (tile[:,:,3]<108)] = 0
            tile[fill] = [33,34,31,255]
        # Two fluorescent strips, plus the pool of daylight from the next bay.
        yy,xx = np.mgrid[:192,:256]
        glow = np.zeros_like(xx,dtype=float)
        for center in (64,192):
            glow += np.exp(-((xx-center)/41)**4-((yy-53)/3.3)**2)
        # Preserve the lamps but darken the two recessed bays as in the PC take.
        recess = (yy>57)&(yy<159)&((abs(xx-64)<39)|(abs(xx-192)<39))
        panels = .40+.19*np.exp(-((yy-54)/45)**2)-.18*recess
        left[:,:,:3] = np.clip(left[:,:,:3]*panels[:,:,None]+glow[:,:,None]*[56,95,92],0,244)
        right[:,:,:3] = (right[:,:,:3]*.73).astype('B')
        yy,xx = np.mgrid[:128,:128]
        light = .42+.40*np.exp(-xx/51)+.18*np.exp(-(128-yy)/32)
        floor[:,:,:3] = np.clip(floor[:,:,:3]*light[:,:,None],0,235)

    def model(self):
        self.patch('s02glass',(-768,1024,448),(384,0,0),(0,0,-320),8,6)
        self.patch('s02grid',(-768,1280,448),(384,0,0),(0,0,-320),8,6)
        self.patch('s02floor',(-768,1280,128),(384,0,0),(0,-256,0),8,6)
        self.patch('s02roof',(-768,1024,448),(384,0,0),(0,256,0),6,4,104)
        self.patch('s02in',(-384,1024,448),(0,256,0),(0,0,-320),5,5,132,236)
        self.patch('s02out',(-768,1024,448),(0,256,0),(0,0,-320),5,5,132,236)
        for x in (-768,-416):
            for y in (1024,1248):
                self.patch('s02post',(x,y+32,384),(0,-32,0),(0,0,-256),1,4,124,228)
                self.patch('s02post',(x+32,y+32,384),(0,-32,0),(0,0,-256),1,4,124,228)
                self.patch('s02post',(x,y if y==1248 else y+32,384),(32,0,0),(0,0,-256),1,4,142,228)
        # Small return beyond the exit keeps the view framed while turning.
        self.patch('s02view',(-945,954,500),(0,396,0),(0,0,-392),3,3,129,254)
        self.patch('s02floor',(-945,1248,128),(177,0,0),(0,-192,0),3,3,118,252)
        for y in (1056,1248):
            self.patch('s02grid',(-945,y,416),(177,0,0),(0,0,-288),2,4,90,252)
        self.patch('s02roof',(-945,1056,416),(177,0,0),(0,192,0),2,2,100,252)


def passage_lods(root=None, details=LODS):
    require_game()
    level = Passage(root)
    for detail in details:
        if detail.cluster_size is not None:
            yield _mesh_lod(level,detail,level.surfaces(),DIFFUSE,'s02')
        else:
            room = PassageBake(level)
            room.bake()
            room.model()
            tiles = {k:_size_limit(v,detail.texture_limit) for k,v in room.tiles.items()}
            yield RoomLod(detail,projected_lod(room.patches),tiles,sum(room.source.values()),
                          tuple(room.draw_settings),frozenset(tiles),'s02')
