"""S01 prop recipes for the Steps harness. Keep all HELE payloads in memory."""
from dataclasses import dataclass, replace

import numpy as np
from PIL import Image

import gears
from detail import detail_index
from prison_lods import (Detail, Level, RoomLod, _positions, _size_limit,
                         actor_lods, projected_lod)


@dataclass(frozen=True)
class Prop:
    slot: str
    actor: int
    cuts: tuple[float, ...]
    levels: tuple[Detail, ...]  # cluster_size=None uses the projected tile as a billboard.
    receiver: str | None = None  # optional final band baked into this surface
    margin: float = 8

    def __post_init__(self):
        detail_index(0, self.cuts, margin=self.margin)
        names = [level.name.lower() for level in self.levels]
        if (len(set(names)) != len(names) or {'texture', 'behind'} & set(names)
                or len(self.cuts)+1 != len(names)+bool(self.receiver)):
            raise ValueError(f'Invalid LOD bands for {self.slot}')


# Depth in map units. Each prop can use different cuts, meshes and tile limits.
PROPS = (
    Prop('heater', 3188, (200, 320, 450, 700),
         (Detail('lod0', 256, 0), Detail('lod1', 128, 6), Detail('lod2', 64, 12),
          Detail('billboard', 64, None)), receiver='windows'),
    Prop('door', 3026, (120, 215, 285),
         (Detail('lod0', 256, 0), Detail('lod1', 128, 6), Detail('lod2', 96, 12),
          Detail('billboard', 96, None))),
)


def depth_at(row, centre):
    """Match the two Q10 rotations in steps_camera.inc, with Q6 positions."""
    x, y, z = (round(float(value)*64) for value in centre)
    along = ((x-row['focusX'])*row['viewSin'] + (z-row['focusZ'])*row['viewCos']) >> 10
    tilted = (along*row['tiltCos'] + (row['pivot']-y)*row['tiltSin']) >> 10
    return (row['distance']+tilted)/64


def unique_patch(room, slot):
    matches = [(patch, setting) for patch, setting in zip(room.patches, room.draw_settings)
               if patch[0] == slot]
    if len(matches) != 1:
        raise ValueError(f'Expected one independent S01 surface for {slot}')
    return matches[0]


def overlay(room, prop):
    """Locate a parallel prop in its receiver's UVs. Reuse the receiver resolution."""
    (_, origin, u, v, *_), (light, _) = unique_patch(room, prop.slot)
    (_, base, across, down, *_), (wall_light, _) = unique_patch(room, prop.receiver)
    axes = np.array([across, down], dtype=float)
    uv = np.array([u, v, np.subtract(origin, base)]) @ np.linalg.pinv(axes)
    if (not np.allclose(uv[:2] @ axes, [u, v]) or not np.allclose(uv[:2], np.diag(uv.diagonal()))
            or np.any(uv.diagonal() <= 0)):
        raise ValueError(f'{prop.slot} must be aligned with {prop.receiver}')
    size = room.tiles[prop.receiver].shape[1::-1]
    start = np.rint(uv[2]*size).astype(int)
    end = np.rint((uv[2]+uv.diagonal())*size).astype(int)
    if np.any(start < 0) or np.any(end > size) or np.any(end <= start):
        raise ValueError(f'{prop.slot} lies outside {prop.receiver}')
    image = room.tiles[prop.slot].copy()
    image[:, :, :3] = np.clip(image[:, :, :3]*(light/wall_light), 0, 255)
    tile = Image.fromarray(image).resize(tuple(end-start), Image.Resampling.BOX)
    return tile, tuple(start)


class PropLods:
    def __init__(self, room, prop):
        self.prop = prop
        self.sector = 's01_' + prop.slot
        (_, origin, u, v, *_), self.setting = unique_patch(room, prop.slot)
        self.centre = np.array(origin) + np.add(u, v)*0.5
        self.anchor = _positions(self.centre)
        # Keep the entire prop until even its bounding sphere is behind the camera.
        self.source_count = room.source[prop.actor, 0]
        points = room.actors[prop.actor][1].reshape(-1, 3)
        self.radius = np.linalg.norm(points-self.centre, axis=1).max()
        self.down = np.array(v)
        # Preserve the authored left/right UV order as seen from the room centre.
        direction = u[0]*self.anchor[2] + u[1]*self.anchor[0]
        self.width = np.copysign(np.linalg.norm(u), direction)
        meshes = [d for d in prop.levels if d.cluster_size is not None]
        variants = actor_lods(room.level, prop.actor, meshes, self.sector) if meshes else ()
        self.meshes = {m.detail.name: m for m in variants}
        self.tiles = {d.name: _size_limit(room.tiles[prop.slot], d.texture_limit)
                      for d in prop.levels if d.cluster_size is None}
        self.decal = overlay(room, prop) if prop.receiver else None
        self.names = [d.name for d in prop.levels] + (['texture'] if prop.receiver else [])

    def choose(self, depth, previous=None):
        if depth < -self.radius:
            return 'behind'
        last = None if previous in (None, 'behind') else self.names.index(previous)
        return self.names[detail_index(max(0, depth), self.prop.cuts, last, self.prop.margin)]

    def model(self, name, row):
        if name in self.meshes:
            return self.meshes[name]
        # Vertical billboard, parallel to the camera's horizontal axis.
        slot = self.prop.slot
        across = np.array([row['viewCos'], row['viewSin'], 0.])
        across *= self.width/np.linalg.norm(across)
        corner = self.centre - (across+self.down)*0.5
        facing = [-row['viewSin'], 0, -row['viewCos']]
        model = projected_lod([(slot, corner, across, self.down, 1, 1)], facing=facing)
        return RoomLod(self.prop.levels[self.names.index(name)], model, {slot: self.tiles[name]},
                       self.source_count, (self.setting,), frozenset({slot}), self.sector)


class StepsLods:
    """Compose a snapshot from the same prop choices used in the replay report."""
    def __init__(self, props=PROPS, root=None):
        gears.require_game()
        from prison_room import Room
        room = Room(Level(root))
        room.bake()
        room.model(connected=True)
        slots = {p.slot for p in props}
        actors = {p.actor for p in props}
        if len(slots) != len(props) or len(actors) != len(props) or any(p.receiver in slots for p in props):
            raise ValueError('Props must be distinct from each other and from their receivers')
        self.props = {p.slot: PropLods(room, p) for p in props}
        patches, settings = zip(*((patch, setting) for patch, setting in zip(room.patches, room.draw_settings)
                                  if patch[0] not in self.props))
        tiles = {p[0]: room.tiles[p[0]] for p in patches}
        count = sum(room.source.values()) - sum(item.source_count for item in self.props.values())
        self.base = RoomLod(Detail('base', 256, None), projected_lod(patches), tiles,
                            count, settings, frozenset(tiles), 's01_steps')

    def compose(self, row, choices):
        """Return the room and the separate models for one tick or a forced comparison."""
        parts, walls = [], {}
        count = self.base.source_count
        for slot, item in self.props.items():
            name = choices[slot]
            if name == 'texture' and item.decal:
                target = item.prop.receiver
                if target not in walls:
                    walls[target] = Image.fromarray(self.base.textures[target].copy())
                image, at = item.decal
                walls[target].alpha_composite(image, dest=at)
                count += item.source_count
            elif name != 'behind':
                parts.append(item.model(name, row))
        room = self.base
        if walls:
            room = replace(room, source_count=count,
                           textures={**room.textures, **{k: np.asarray(v) for k, v in walls.items()}})
        return (room, *parts)

    def select(self, row, previous=None):
        """Select each slot independently. Pass the previous tick's result for hysteresis."""
        previous = previous or {}
        return {slot: item.choose(depth_at(row, item.anchor), previous.get(slot))
                for slot, item in self.props.items()}

    def review(self, rows, mark):
        """Record depth transitions and incremental source costs, excluding the shared room."""
        report = {}
        for slot, item in self.props.items():
            levels = {}
            for level in item.prop.levels:
                part = item.model(level.name, rows[mark])
                levels[level.name] = dict(kind='billboard' if level.cluster_size is None else 'mesh',
                                          triangles=part.model.indices.size//3,
                                          rgbaBytes=sum(tile.nbytes for tile in part.textures.values()))
            if item.decal:
                levels['texture'] = dict(kind='texture', receiver=item.prop.receiver,
                                         triangles=0, rgbaBytes=0)
            report[slot] = dict(actor=item.prop.actor, cuts=item.prop.cuts,
                                margin=item.prop.margin, levels=levels, changes=[])

        previous = {}
        for row in rows:
            choices = self.select(row, previous)
            for slot, name in choices.items():
                if name != previous.get(slot) or row['tick'] == mark:
                    depth = depth_at(row, self.props[slot].anchor)
                    if name != previous.get(slot):
                        frame = 2*(gears.HANDOFF_TICK+row['tick'])
                        report[slot]['changes'].append(dict(frame=frame, depth=depth, level=name))
                    if row['tick'] == mark:
                        report[slot]['mark'] = dict(depth=depth, level=name)
            row['lods'] = choices
            previous = choices
        return report
