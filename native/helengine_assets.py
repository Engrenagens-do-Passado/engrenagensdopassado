"""HELE v26 editor assets, held entirely in memory.

Layout from helengine.files EditorAssetBinarySerializer, *AssetPayloadSerializer
and RuntimeAssetIdGenerator. Use the default authoring policy (IEEE32). Target
precision, texture packing and draw commands belong to the downstream cook.
"""
from dataclasses import dataclass
from hashlib import sha256
from struct import pack

import numpy as np


def _string(value):
    encoded = value.encode('utf-8')
    return pack('<i', len(encoded)) + encoded


def _prefix(kind):
    # Little endian, editor format 1, record Asset, numeric policy v1.
    return pack('<4sBBHHHBBB', b'HELE', 1, 26, 1, 1, kind, 1, 32, 32)


def _header(asset_id, kind):
    canonical = asset_id.replace('\\', '/').lower().encode('utf-8')
    runtime_id = int.from_bytes(sha256(canonical).digest()[:8], 'little') or 1
    return _prefix(kind) + _string(asset_id) + pack('<Qii', runtime_id, 0, 0)


def text_asset(asset_id, text):
    return _header(asset_id, 4) + _string(text)


def hierarchy_clip(paths, translations, quaternions, hz, loop=True):
    """HierarchyAnimationClipReader layout v1. Hold the last key for one-shots.

    The animation extension begins directly with its layout byte. It has no
    asset identity in the payload. Times are doubles, transforms are float32.
    """
    frames = len(translations)
    if (frames == 0 or not paths or not np.isfinite(hz) or hz <= 0
            or translations.shape != (frames, len(paths), 3)
            or quaternions.shape != (frames, len(paths), 4)
            or not np.isfinite(translations).all()
            or not np.allclose(np.linalg.norm(quaternions, axis=2), 1, atol=1e-5)):
        raise ValueError('Invalid hierarchy clip channels')
    data = bytearray(_prefix(16) + pack('<Bdi', 1, frames/hz, len(paths)))
    times = pack('<i', frames+1) + (np.arange(frames+1, dtype='<f8')/hz).tobytes()
    for joint, path in enumerate(paths):
        data.extend(_string(path) + b'\x01')  # Linear, with spherical rotations.
        for channel in (translations, quaternions):
            values = channel[:, joint].astype('<f4', copy=False)
            data.extend(times)
            data.extend(values.tobytes())
            data.extend(values[0 if loop else -1].tobytes())
        data.extend(pack('<i', 0))  # No scale keys.
    return bytes(data)


@dataclass(frozen=True)
class Submesh:
    material: str
    start: int
    count: int


@dataclass(frozen=True)
class Model:
    positions: np.ndarray
    normals: np.ndarray
    texcoords: np.ndarray
    indices: np.ndarray
    submeshes: tuple[Submesh, ...]

    def __post_init__(self):
        n = len(self.positions)
        for stream, width in ((self.positions, 3), (self.normals, 3), (self.texcoords, 2)):
            if stream.shape != (n, width) or not np.isfinite(stream).all():
                raise ValueError('Invalid ModelAsset vertex stream')
        if (self.indices.ndim != 1 or self.indices.dtype.kind != 'u' or not self.indices.size
                or self.indices.max() >= n):
            raise ValueError('Invalid ModelAsset indices')
        offset = 0
        for part in self.submeshes:
            if not part.material or part.start != offset or part.count <= 0 or part.count % 3:
                raise ValueError('Invalid material or draw range')
            offset += part.count
        if offset != self.indices.size:
            raise ValueError('Submeshes must cover the whole ModelAsset')

    def serialize(self, asset_id):
        """Emit one ModelAsset with exactly one active index buffer."""
        data = bytearray(_header(asset_id, 2))
        for stream in (self.positions, self.normals, self.texcoords):
            data.extend(pack('<i', len(stream)))
            data.extend(stream.astype('<f4', copy=False).tobytes())
        use32 = self.indices.max() > 65535
        for width in ('<u2', '<u4'):
            if use32 == (width == '<u4'):
                data.extend(pack('<i', self.indices.size))
                data.extend(self.indices.astype(width, copy=False).tobytes())
            else:
                data.extend(pack('<i', -1))
        data.extend(pack('<i', len(self.submeshes)))
        for part in self.submeshes:
            data.extend(_string(part.material))
            data.extend(pack('<ii', part.start, part.count))
        return bytes(data)


def texture_asset(asset_id, rgba):
    """TextureAsset in Rgba32 with A8 precision and no palette."""
    h, w, channels = rgba.shape
    if channels != 4 or rgba.dtype != np.uint8 or not (0 < w <= 65535 and 0 < h <= 65535):
        raise ValueError('Expected an RGBA8 texture')
    return (_header(asset_id, 1) + pack('<HHBBii', w, h, 0, 3, -1, rgba.nbytes)
            + rgba.tobytes())


def material_asset(asset_id, alpha, two_sided):
    """MaterialAsset stores shadow and render state. Texture bindings use slots."""
    return _header(asset_id, 5) + pack('<BBiiBB', 1, 1, int(alpha), 0 if two_sided else 2, 1, 1)
