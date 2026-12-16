"""Convert the supplied Dom body and idle to portable in-memory Helengine assets."""
from dataclasses import dataclass
import json

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

from helengine_assets import Model, Submesh, hierarchy_clip, material_asset, text_asset, texture_asset
from marcus import HAND_ATTACHMENT, PROP_BASIS


# UE3 Z-up to Helengine Y-up, in the same units and orientation as the room.
AXES = np.array([[-1, 0, 0], [0, 0, 1], [0, 1, 0]], dtype=np.float32)


@dataclass(frozen=True)
class Detail:
    name: str
    triangles: int | None
    texture_size: int

    def __post_init__(self):
        if not self.name.isidentifier() or not 1 <= self.texture_size <= 65535:
            raise ValueError('Invalid body detail name or texture size')
        if self.triangles is not None and self.triangles < 1:
            raise ValueError('Triangle budget must be positive')


LODS = (Detail('lod0', None, 2048), Detail('lod1', 1536, 1024), Detail('lod2', 384, 256))


def detail_for_distance(distance, medium=400, far=800):
    """Choose a variant using configurable camera distances in UE3 units."""
    if not np.isfinite([distance, medium, far]).all() or distance < 0 or not 0 < medium < far:
        raise ValueError('Invalid distance or LOD thresholds')
    return LODS[int(distance >= medium) + int(distance >= far)]


def simplify_body(pos, faces, target=384, focus=(0., 8., 149.), *, closeup=False):
    """Return welded positions and triangles in the source coordinate system."""
    import open3d as o3

    if target < 1:
        raise ValueError('Triangle budget must be positive')
    # Weight quadric error towards the face in the coarsest variants.
    # The radial map is monotonic. Undo it before sampling UVs or skin weights.
    anchor = np.asarray(focus)
    def scale(radius):
        return 1 + 1.2/(1+(radius/15)**2)
    if target <= 512 or closeup:
        offset = pos-anchor
        pos = anchor+offset*scale(np.linalg.norm(offset, axis=1, keepdims=True))
    # Collapse across duplicated UV seams to keep the joints watertight.
    points, inverse = np.unique(np.round(pos, 3), axis=0, return_inverse=True)
    base = o3.geometry.TriangleMesh(o3.utility.Vector3dVector(points),
                                   o3.utility.Vector3iVector(inverse.ravel()[faces]))
    base.remove_degenerate_triangles().remove_duplicated_triangles()

    def collapse(budget):
        reduced = base.simplify_quadric_decimation(budget)
        reduced.remove_degenerate_triangles()
        faces = np.asarray(reduced.triangles)
        # At small budgets a closed detail can collapse to two coincident
        # opposite faces. Remove only these isolated zero-volume remnants.
        _, inverse, counts = np.unique(np.sort(faces, axis=1), axis=0,
                                       return_inverse=True, return_counts=True)
        isolated = (np.bincount(faces.ravel())[faces] == 2).all(axis=1)
        remove = isolated & (counts[inverse.ravel()] == 2)
        reduced.remove_triangles_by_mask(remove)
        reduced.remove_unreferenced_vertices()
        return np.asarray(reduced.vertices).copy(), np.asarray(reduced.triangles).copy(), remove.sum()

    points, tri, removed = collapse(target)
    if removed:
        # Reinvest the saved faces in the surviving silhouette when possible.
        extra, more, _ = collapse(target + int(removed))
        if len(tri) < len(more) <= target:
            points, tri = extra, more
    if target <= 512 or closeup:
        direction = points-anchor
        size = np.linalg.norm(direction, axis=1, keepdims=True)
        radii = np.linspace(0, 240, 8192)
        points = anchor+direction*np.interp(size, radii*scale(radii), radii)/np.maximum(size, 1e-6)
    if not 0 < len(tri) <= target or not np.isfinite(points).all():
        raise ValueError(f'Unable to reduce body to {target} triangles')
    return points, tri


@dataclass(frozen=True)
class Skeleton:
    parents: list[int]
    paths: list[str]
    inverse_bind: np.ndarray
    translations: np.ndarray
    rotations: np.ndarray

    def clip(self, loop=True):
        """The runtime hierarchy player expects parent-local keys in XYZW order."""
        t, r = self.translations.copy(), self.rotations.copy()
        for joint, parent in enumerate(self.parents[1:], 1):
            inv = self.rotations[:, parent].transpose(0, 2, 1)
            t[:, joint] = np.einsum('fij,fj->fi', inv, t[:, joint]-self.translations[:, parent])
            r[:, joint] = inv @ r[:, joint]
        q = Rotation.from_matrix(r.reshape(-1, 3, 3)).as_quat().reshape(*t.shape[:2], 4)
        return hierarchy_clip(self.paths, t, q, 30, loop=loop)

    def idle_clip(self):
        return self.clip()


def _skeleton(rig, idle):
    parents, _, local_t, local_r = rig
    parents = [-1] + [int(i) for i in parents[1:]]
    paths = ['joint_0']
    t, r = local_t.copy(), local_r.copy()
    for joint, parent in enumerate(parents[1:], 1):
        if not 0 <= parent < joint:
            raise ValueError('Expected joints in parent-first order')
        paths.append(f'{paths[parent]}/joint_{joint}')
        t[joint] = r[parent] @ t[joint] + t[parent]
        r[joint] = r[parent] @ r[joint]
    bind = np.zeros((len(parents), 3, 4), np.float32)
    bind[:, :, :3] = AXES @ r.transpose(0, 2, 1) @ AXES.T
    bind[:, :, 3] = -np.einsum('nij,nj->ni', bind[:, :, :3], t @ AXES.T)
    idle_t, idle_r = idle
    return Skeleton(parents, paths, bind, idle_t @ AXES.T, AXES @ idle_r @ AXES.T)


@dataclass(frozen=True)
class SkinnedLod:
    detail: Detail
    model: Model
    texture: np.ndarray
    skeleton: Skeleton
    joints: np.ndarray
    weights: np.ndarray

    def posed_positions(self, frame, skeleton=None):
        """Reference linear blend skinning at a single tick."""
        rig = skeleton or self.skeleton
        inverse = rig.inverse_bind[self.joints]
        local = np.einsum('nkij,nj->nki', inverse[:, :, :, :3], self.model.positions)
        local += inverse[:, :, :, 3]
        world = np.einsum('nkij,nkj->nki', rig.rotations[frame, self.joints], local)
        world += rig.translations[frame, self.joints]
        return np.einsum('nk,nki->ni', self.weights, world)


@dataclass(frozen=True)
class BodyLod(SkinnedLod):
    accessory: Model
    accessory_texture: np.ndarray

    def posed_accessory(self, frame):
        rig = self.skeleton
        return (self.accessory.positions @ rig.rotations[frame,HAND_ATTACHMENT].T
                + rig.translations[frame,HAND_ATTACHMENT])

    def assets(self):
        """Yield one standalone variant and its bindings using HELE containers.

        ModelAsset has no joint streams. The project TextAsset links the model's
        vertex indices to the clip's hierarchy in row-major affine 3x4 form.
        """
        prefix = 'characters/dom/' + self.detail.name
        model = prefix + '.model'
        mat, tex = prefix + '/body.material', prefix + '/body.texture'
        clip, skin = prefix + '/idle.hanimclip', prefix + '/skin.json'
        prop = prefix + '/accessory'
        yield model, self.model.serialize(model)
        yield mat, material_asset(mat, False, False)
        yield tex, texture_asset(tex, self.texture)
        yield clip, self.skeleton.idle_clip()
        binding = {
            'model': model, 'clip': clip, 'parents': self.skeleton.parents,
            'paths': self.skeleton.paths, 'inverseBind': self.skeleton.inverse_bind.tolist(),
            'joints': self.joints.tolist(), 'weights': self.weights.tolist(),
            'attachment': {'model': prop+'.model', 'joint': self.skeleton.paths[HAND_ATTACHMENT]},
        }
        yield skin, text_asset(skin, json.dumps(binding, separators=(',', ':'), allow_nan=False))
        yield prop+'.model', self.accessory.serialize(prop+'.model')
        yield prop+'/surface.material', material_asset(prop+'/surface.material', False, False)
        yield prop+'/surface.texture', texture_asset(prop+'/surface.texture', self.accessory_texture)


def _skin(points, scene, faces, bones, weights, count):
    """Barycentrically transfer up to four influences to each welded vertex."""
    from marcus import nearest

    refs, bary = nearest(scene, faces, points)
    mix = np.zeros((len(points), count), np.float32)
    np.add.at(mix, (np.arange(len(points))[:, None, None], bones[refs]),
              np.maximum(0, bary[:, :, None])*weights[refs])
    joints = np.argsort(-mix, axis=1, kind='stable')[:, :4]
    values = np.take_along_axis(mix, joints, axis=1)
    return joints, values/values.sum(1, keepdims=True)


def _atlas(points, triangles, scene, faces, uv, pixels, size):
    """Reproject the diffuse across old UV seams onto padded triangle islands."""
    from marcus import nearest

    grid = int(np.ceil(np.sqrt(len(triangles))))
    side = size//grid
    if side < 4:
        raise ValueError('Texture too small for the requested triangle count')
    atlas = np.zeros((size, size, 3), dtype=np.uint8)
    ids = np.arange(len(triangles))
    origins = np.column_stack((ids % grid, ids // grid))*side
    y, x = np.mgrid[:side, :side]
    ab = np.maximum(0, np.stack((x, y), axis=-1)-1)/(side-3)
    ab /= np.maximum(1, ab.sum(2, keepdims=True))
    bary = np.concatenate((1-ab.sum(2, keepdims=True), ab), axis=2)
    h, w = pixels.shape[:2]
    for start in range(0, len(triangles), 128):
        batch = slice(start, start+128)
        sample = np.einsum('hwk,nkj->nhwj', bary, points[triangles[batch]])
        refs, coeff = nearest(scene, faces, sample.reshape(-1, 3))
        source = np.einsum('nk,nkj->nj', coeff, uv[refs])
        px, py = ((source % 1)*[w, h]).astype(int).T
        left, top = origins[batch].T
        atlas[top[:, None, None]+y, left[:, None, None]+x] = pixels[py, px].reshape(sample.shape)
    corners = np.array([[1, 1], [side-2, 1], [1, side-2]])
    return atlas, (origins[:, None]+corners+.5).reshape(-1, 2)/size


def _normals(points, triangles):
    a, b, c = points[triangles].transpose(1, 0, 2)
    cross = np.cross(b-a, c-a)
    normals = np.zeros_like(points, dtype=np.float64)
    for indices in triangles.T:
        np.add.at(normals, indices, cross)
    length = np.linalg.norm(normals, axis=1, keepdims=True)
    if (length < 1e-9).any():
        raise ValueError('Body contains an unused or degenerate vertex')
    return normals/length


def _accessory(source, detail):
    """Rigid model in the animated socket frame, with its own material."""
    from marcus import simplify, surface_scene
    pos, faces, uv, rgb = source
    limit = min(detail.texture_size, 1024)
    if detail.triangles is None or detail.triangles >= 4*len(faces):
        points, triangles, coords = pos, faces, uv
        image = Image.fromarray(rgb)
        image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
        rgb = np.asarray(image)
    else:
        points, triangles = simplify(pos, faces, max(1, detail.triangles//4))
        rgb, coords = _atlas(points, triangles, surface_scene(pos, faces), faces, uv, rgb, limit)
        # The small double-sided surfaces need a separate normal on each side.
        points = points[triangles.ravel()]
        triangles = np.arange(len(points)).reshape(-1,3)
    axes = PROP_BASIS.astype(np.float32) @ AXES.T
    indices = triangles.ravel().astype(np.uint16)
    model = Model(points.astype(np.float32) @ axes, _normals(points, triangles).astype(np.float32) @ axes,
                  coords.astype(np.float32), indices, (Submesh('surface', 0, indices.size),))
    return model, np.dstack((rgb, np.full(rgb.shape[:2], 255, np.uint8)))


def dom_lods(details=LODS):
    """Load the PC package once per request and convert only selected levels."""
    from dom import source, idle
    from marcus import prop_mesh

    # source() validates the local installation and both PC package hashes.
    pos, faces, uv, bones, weights, rig, pixels = source()
    skeleton = _skeleton(rig, idle(rig))
    prop = prop_mesh()
    for parts in body_variants((pos, faces, uv, bones, weights), pixels, skeleton, details):
        yield BodyLod(*parts, *_accessory(prop, parts[0]))


def body_variants(body, pixels, skeleton, details, focus=(0., 8., 149.), source_normals=None):
    from marcus import surface_scene
    pos, faces, uv, bones, weights = body
    if (bones.shape != (len(pos), 4) or bones.shape != weights.shape or
            bones.max() >= len(skeleton.parents) or not np.all(weights.sum(axis=1) == 255)):
        raise ValueError('Invalid vertex influences')
    scene = None
    for detail in details:
        if detail.triangles is None:
            actual, refs = np.unique(faces, return_inverse=True)
            points, triangles = pos[actual], refs.reshape(-1, 3)
            normals = _normals(points, triangles) if source_normals is None else source_normals[actual]
            coords, joints, values = uv[actual], bones[actual], weights[actual].astype(np.float32)/255
            image = Image.fromarray(pixels)
            image.thumbnail((detail.texture_size, detail.texture_size), Image.Resampling.LANCZOS)
            rgb = np.asarray(image)
        else:
            if scene is None:
                scene = surface_scene(pos, faces)
            points, triangles = simplify_body(pos, faces, detail.triangles, focus)
            normals = _normals(points, triangles)
            joints, values = _skin(points, scene, faces, bones, weights, len(skeleton.parents))
            rgb, coords = _atlas(points, triangles, scene, faces, uv, pixels, detail.texture_size)
            # UV islands split vertices only after skinning data and normals
            # have been transferred to the welded surface.
            take = triangles.ravel()
            points, normals, joints, values = (v[take] for v in (points, normals, joints, values))
            triangles = np.arange(len(take)).reshape(-1, 3)
        rgba = np.dstack((rgb, np.full(rgb.shape[:2], 255, np.uint8)))
        indices = triangles.ravel().astype(np.uint16 if len(points) <= 65536 else np.uint32)
        model = Model(points.astype(np.float32) @ AXES.T, normals.astype(np.float32) @ AXES.T,
                      coords.astype(np.float32), indices, (Submesh('body', 0, indices.size),))
        yield detail, model, rgba, skeleton, joints, values
