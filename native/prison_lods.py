"""Platform-independent, in-memory SP_Prison_S01 models for Helengine."""
from dataclasses import dataclass

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

from gears import require_game
from helengine_assets import Model, Submesh, material_asset, texture_asset
from prison_ue3 import Level


# Diffuse input per cooked material export in S01.
DIFFUSE = {
    901:3410, 903:3427, 905:3420, 906:3422, 907:3425, 908:3427, 909:3429,
    910:3442, 914:3456, 915:3486, 916:3460, 917:3460, 918:3464, 919:3466, 920:3469,
    921:3471, 922:3473, 923:3475, 924:3477, 925:3480, 926:3450, 927:3488,
    928:3495, 929:3497, 930:3499, 931:3492, 933:3504, 934:3507, 935:3516,
    936:3519, 937:3522, 941:3427, 945:3450, 946:3450, 947:3450, 948:3541, 949:3486
}

# The source meshes use individual diffuse maps, including the rail, switch
# box and wood returns that share approximate surfaces in the projected bake.
MESH_DIFFUSE = {
    **DIFFUSE, 900:3408, 902:3411, 903:3416, 904:3418, 911:3446, 912:3447,
    915:3458, 917:3462, 926:3482, 932:3501, 940:3530,
}

# Hall, starting cell, exit reveal, windows and recessed skylight in UE3 units.
# Test the whole BSP triangle, but the centre of a prop so that embedded door
# frames, vents and pipes retain their original silhouette through the walls.
VOLUMES = (
    ((-352, 768, 112), (640, 1408, 640)),
    ((0, 432, 112), (256, 768, 400)),
    ((-384, 1056, 128), (-352, 1248, 416)),
    *(((x-40, 1408, 343), (x+40, 1440, 424)) for x in (-128, 128, 384)),
    ((-128, 1024, 640), (128, 1280, 768)),
)


def _inside(xyz):
    return any(np.all(xyz >= np.subtract(lo, .1)) and np.all(xyz <= np.add(hi, .1))
               for lo, hi in VOLUMES)


def _room_surfaces(level, connected=False):
    for node, material, points, uv in level.bsp():
        if _inside(points):
            # S01's BSP ends at the stream seam. Carry just the four reveal
            # planes past the wait marker, with the original texel density.
            # Use the same end plane as the projected LOD, without loading S02.
            if not connected and node in (63, 64, 65, 66):
                edge = points[:, 0] < -380
                points, uv = points.copy(), uv.copy()
                points[edge, 0] = -712
                if node == 64:
                    uv[edge, 1] -= 328/256
                else:
                    uv[edge, 0] += (1 if node == 66 else -1)*328/128
            normal = np.cross(points[1]-points[0], points[2]-points[0])
            yield material, points[None], uv[None], np.broadcast_to(normal, (1, 3, 3))

    yield from _static_surfaces(level, MESH_DIFFUSE)


def _static_surfaces(level, diffuse, selection=None):
    for actor, mesh, points, uv, materials in level.actors():
        # Ignore volumetric lighting and fog planes. These are shader effects.
        if mesh in (3016, 3017, 3018):
            continue
        centre = (points.min((0, 1)) + points.max((0, 1))) * .5
        if selection is not None:
            if actor not in selection:
                continue
        elif not _inside(centre) and mesh not in (3021, 3022):
            continue
        props, _ = level.properties(actor)
        scale = props.get('DrawScale', 1) * np.asarray(props.get('DrawScale3D', (1, 1, 1)))
        # Apply the inverse transpose of the same actor transform used for
        # positions. The packed TangentZ stream contains authored smooth normals.
        pitch, yaw, roll = props.get('Rotation', (0, 0, 0))
        rotation = Rotation.from_euler('xyz', np.array([-roll, -pitch, yaw])*np.pi/32768)
        faces = level.mesh(mesh)[2]
        normals = rotation.apply(level.normals[mesh]/scale).astype(np.float32)[faces]
        # The cooked static mesh buffer winds opposite to the BSP. A mirrored
        # actor already reverses that winding in Level.actors().
        if np.prod(scale) > 0:
            points, uv, normals = points[:, ::-1], uv[:, ::-1], normals[:, ::-1]
        for material in np.unique(materials):
            if material in diffuse:
                mask = materials == material
                yield int(material), points[mask], uv[mask], normals[mask]


def _cross(points):
    return np.cross(points[:, 1]-points[:, 0], points[:, 2]-points[:, 0])


def _cluster(points, size):
    """Collapse connected edges inside a cell, never across props or materials.

    UVs stay per triangle corner. UV seams share geometric positions so neither
    side cracks when an edge collapses. Keep the original clusters wherever
    their replacement would reverse a surviving triangle's orientation.
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    vertices, inverse = np.unique(points.reshape(-1, 3), axis=0, return_inverse=True)
    faces = inverse.reshape(-1, 3)
    cells = np.floor((vertices-vertices.min(0))/size)
    a = faces.ravel()
    b = faces[:, [1, 2, 0]].ravel()
    together = np.all(cells[a] == cells[b], axis=1)
    edges = coo_matrix((np.ones(together.sum(), bool), (a[together], b[together])),
                       shape=(len(vertices), len(vertices)))
    _, group = connected_components(edges, directed=False)
    means = np.column_stack([np.bincount(group, weights=v) for v in vertices.T])
    means /= np.bincount(group)[:, None]
    reduced = means[group].astype(np.float32)
    original = _cross(points)
    while True:
        trial = reduced[faces]
        flipped = np.einsum('ij,ij->i', _cross(trial), original) < 0
        if not flipped.any():
            return trial
        restore = np.isin(group, group[faces[flipped]])
        reduced[restore] = vertices[restore]


def _mesh_lod(level, detail, surfaces=None, diffuse=MESH_DIFFUSE, sector='s01'):
    by_material = {}
    source_count = 0
    for material, points, uv, normals in (_room_surfaces(level) if surfaces is None else surfaces):
        source_count += len(points)
        if detail.cluster_size and len(points) > 32:
            points = _cluster(points, detail.cluster_size)
        by_material.setdefault(material, []).append((points, uv, normals))

    vertices, indices, parts, textures, two_sided = [], [], [], {}, set()
    first = start = 0
    for material, pieces in sorted(by_material.items()):
        points, uv, normals = map(np.concatenate, zip(*pieces))
        points = _positions(points)
        # BSP fans include collinear points, and collapsed edges have no area.
        valid = np.linalg.norm(_cross(points), axis=1) > 1e-5
        if not valid.any():
            continue
        normals = _axes(normals[valid])
        normals /= np.linalg.norm(normals, axis=2, keepdims=True)
        corners = np.concatenate((points[valid], normals, uv[valid]), axis=2).reshape(-1, 8)
        unique, refs = np.unique(corners, axis=0, return_inverse=True)
        vertices.append(unique)
        indices.append(refs.ravel() + first)
        name = level.objects[material][1]
        parts.append(Submesh(name, start, refs.size))
        first += len(unique)
        start += refs.size
        rgba = level.texture(diffuse[material])
        properties, _ = level.properties(material)
        if properties.get('TwoSided'):
            two_sided.add(name)
        # The PC materials also store non-opacity data in the alpha channel.
        if sector=='s01' and material == 900:
            mask = Image.fromarray(level.texture(3406)[:, :, 0])
            rgba = rgba.copy()
            rgba[:, :, 3] = mask.resize(rgba.shape[1::-1], Image.Resampling.BILINEAR)
        elif not properties.get('bIsMasked'):
            rgba = rgba.copy()
            rgba[:, :, 3] = 255
        textures[name] = _size_limit(rgba, detail.texture_limit)
    data = np.vstack(vertices)
    model = Model(data[:, :3], data[:, 3:6], data[:, 6:],
                  np.concatenate(indices).astype(np.uint16 if first <= 65536 else np.uint32),
                  tuple(parts))
    return RoomLod(detail, model, textures, source_count, two_sided=frozenset(two_sided), sector=sector)


def _positions(xyz):
    """Y-up, relative to the centre bay floor. Keep the source units."""
    local = np.asarray(xyz, dtype=np.float32) - np.array([128, 1040, 128], np.float32)
    return _axes(local)


def _axes(xyz):
    return xyz[..., [0, 2, 1]] * np.array([-1, 1, 1], np.float32)


@dataclass(frozen=True)
class Grid(Submesh):
    """Optional regular layout retained for compact target-specific encoders."""
    cols: int
    rows: int
    corners: tuple[int, int, int]


def projected_lod(patches, *, facing=None):
    """Convert planar bakes into a regular, indexed model with UVs per tile."""
    positions, normals, texcoords, indices, parts = [], [], [], [], []
    first = start = 0
    for name, corner, u, v, cols, rows in patches:
        if cols < 1 or rows < 1:
            raise ValueError('Invalid projected grid size')
        y, x = np.mgrid[:rows+1, :cols+1]
        uv = np.column_stack((x.ravel()/cols, y.ravel()/rows))
        points = _positions(corner + uv[:, :1]*u + uv[:, 1:]*v)
        stride = cols+1
        corners = (first, first+cols, first+rows*stride)
        quads = (first + x[:-1, :-1] + y[:-1, :-1]*stride).reshape(-1, 1)
        faces = (quads + [0, 1, stride, stride, 1, stride+1]).reshape(-1, 3)
        normal = np.cross(points[cols]-points[0], points[-stride]-points[0])
        length = np.linalg.norm(normal)
        if length == 0:
            raise ValueError('Degenerate projected patch ' + name)
        normal /= length
        # Face the room centre or a supplied billboard direction, preserving UVs.
        towards = [0, 128, 0] - points[0] if facing is None else facing
        if normal @ towards < 0:
            normal = -normal
            faces = faces[:, ::-1]
        positions.append(points)
        normals.append(np.broadcast_to(normal, points.shape))
        texcoords.append(uv.astype(np.float32))
        indices.append(faces.ravel())
        parts.append(Grid(name, start, faces.size, cols, rows, corners))
        first += len(points)
        start += faces.size
    return Model(np.vstack(positions), np.vstack(normals), np.vstack(texcoords),
                 np.concatenate(indices).astype(np.uint16 if first <= 65536 else np.uint32),
                 tuple(parts))


@dataclass(frozen=True)
class Detail:
    """Zero keeps the source geometry. None requests the projected room."""
    name: str
    texture_limit: int
    cluster_size: float | None

    def __post_init__(self):
        if not self.name.isidentifier() or not 1 <= self.texture_limit <= 512:
            raise ValueError('Invalid S01 detail name or texture limit')
        size = self.cluster_size
        if size is not None and (not np.isfinite(size) or size < 0):
            raise ValueError('Cluster size must be finite and nonnegative')


LODS = (Detail('lod0', 512, 0), Detail('lod1', 256, 6), Detail('lod2', 256, None))


@dataclass(frozen=True)
class RoomLod:
    """One independently loadable model and its material-slot bindings."""
    detail: Detail
    model: Model
    textures: dict[str, np.ndarray]
    source_count: int
    draw_settings: tuple = ()
    two_sided: frozenset[str] = frozenset()
    sector: str = 's01'

    def assets(self):
        """Yield (canonical asset ID, HELE bytes) without creating asset files."""
        prefix = 'rooms/sp_prison_' + self.sector + '/' + self.detail.name.lower()
        model_id = prefix + '.model'
        yield model_id, self.model.serialize(model_id)
        for slot, rgba in self.textures.items():
            key = prefix + '/' + slot.lower()
            alpha = bool((rgba[:, :, 3] != 255).any())
            material_id, texture_id = key + '.material', key + '.texture'
            yield material_id, material_asset(material_id, alpha, slot in self.two_sided)
            yield texture_id, texture_asset(texture_id, rgba)


def _size_limit(rgba, limit):
    if max(rgba.shape[:2]) <= limit:
        return rgba
    image = Image.fromarray(rgba)
    image.thumbnail((limit, limit), Image.Resampling.BOX)
    return np.asarray(image)


def actor_lods(level, actor, details, sector):
    """Share the source surfaces across mesh variants of one placed prop."""
    surfaces = list(_static_surfaces(level, MESH_DIFFUSE, {actor}))
    if not surfaces:
        raise ValueError(f'No supported S01 surfaces for actor {actor}')
    for detail in details:
        yield _mesh_lod(level, detail, surfaces, sector=sector)


def room_lods(root=None, details=LODS, connected=False):
    """Convert only the requested variants. Share the verified map for one call."""
    require_game()
    level = Level(root)
    for detail in details:
        if detail.cluster_size is None:
            from prison_room import Room
            room = Room(level)
            room.bake()
            room.model(connected=connected)
            if connected:
                del room.tiles['outside']
            tiles = {k: _size_limit(v, detail.texture_limit) for k, v in room.tiles.items()}
            yield RoomLod(detail, projected_lod(room.patches), tiles,
                          sum(room.source.values()), tuple(room.draw_settings), frozenset(tiles))
        else:
            yield _mesh_lod(level, detail, _room_surfaces(level, connected))


def room_lod(detail, root=None, connected=False):
    """Load one variant without constructing any more expensive levels."""
    return next(room_lods(root, (detail,), connected))
