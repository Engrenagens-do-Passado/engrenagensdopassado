"""Reduce a supplied GLB or FBX in a fresh, background Blender session."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile

import bmesh
import bpy


def triangles(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def join_seams(obj):
    # GLB can split each triangle at hard normals or UV seams. Blender stores
    # UVs per face corner, so reconnect matching positions with identical skin.
    mesh = bmesh.new()
    try:
        mesh.from_mesh(obj.data)
        groups = mesh.verts.layers.deform.active
        first, merge = {}, {}
        for v in mesh.verts:
            if not v.is_boundary:
                continue
            weights = tuple(sorted(v[groups].items())) if groups else ()
            key = (tuple(v.co), weights)
            other = first.setdefault(key, v)
            if other != v:
                merge[v] = other
        if merge:
            bmesh.ops.weld_verts(mesh, targetmap=merge)
            mesh.to_mesh(obj.data)
            obj.data.update()
    finally:
        mesh.free()


def limit_weights(obj):
    rig = obj.find_armature()
    if not rig:
        return 0
    bones = {group.index for group in obj.vertex_groups if group.name in rig.data.bones}
    changed = 0
    for vertex in obj.data.vertices:
        weights = sorted(((w.weight, w.group) for w in vertex.groups
                          if w.group in bones and w.weight > 0), reverse=True)
        if not weights:
            raise ValueError(f'{obj.name}: vértice {vertex.index} sem peso no esqueleto')
        if len(weights) > 2:
            changed += 1
        indices = [vertex.index]
        total = sum(w for w, _ in weights[:2])
        for weight, group in weights[:2]:
            obj.vertex_groups[group].add(indices, weight / total, 'REPLACE')
        for _, group in weights[2:]:
            obj.vertex_groups[group].remove(indices)
    return changed


def reduce_mesh(obj, ratio):
    # Collapse in bind space, before the Armature modifier can deform vertices.
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    if obj.data.shape_keys:
        raise ValueError(f'{obj.name}: morph targets exigem tratamento separado')
    if ratio < 1 and triangles(obj) > 4:
        join_seams(obj)
        bpy.context.view_layer.objects.active = obj
        mod = obj.modifiers.new('LOD', 'DECIMATE')
        mod.ratio = max(ratio, 4 / triangles(obj))
        mod.use_collapse_triangulate = True
        if len(obj.modifiers) > 1:
            bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
        if 'FINISHED' not in bpy.ops.object.modifier_apply(modifier=mod.name):
            raise ValueError(f'{obj.name}: falha ao simplificar a malha')
    if not triangles(obj):
        raise ValueError(f'{obj.name}: a simplificação eliminou a malha')
    return limit_weights(obj)


def inspect_glb(path):
    with path.open('rb') as f:
        magic, version, _, size, kind = struct.unpack('<4sIII4s', f.read(20))
        if (magic, version, kind) != (b'glTF', 2, b'JSON'):
            raise ValueError('GLB inválido')
        doc = json.loads(f.read(size))
    faces = vertices = 0
    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        for part in doc['meshes'][node['mesh']]['primitives']:
            if part.get('mode', 4) != 4:
                continue
            pos = part['attributes']['POSITION']
            vertices += doc['accessors'][pos]['count']
            faces += doc['accessors'][part.get('indices', pos)]['count'] // 3
    return dict(triangles=faces, vertices=vertices, skins=len(doc.get('skins', [])),
                clips=len(doc.get('animations', [])), bytes=path.stat().st_size)


def convert(source, target, budget, smooth=False):
    if not bpy.app.background:
        raise RuntimeError('Use Blender em modo background com --factory-startup')
    if budget < 4 or target.suffix.lower() != '.glb':
        raise ValueError('Use saída GLB e pelo menos quatro triângulos')
    if target.exists():
        raise FileExistsError(f'Saída já existe: {target}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if source.suffix.lower() == '.glb':
        bpy.ops.import_scene.gltf(filepath=str(source), merge_vertices=True,
                                  disable_bone_shape=True,
                                  import_shading='SMOOTH' if smooth else 'NORMALS')
    elif source.suffix.lower() == '.fbx':
        bpy.ops.import_scene.fbx(filepath=str(source), use_custom_normals=not smooth)
    else:
        raise ValueError('A entrada deve ser GLB ou FBX')
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.data.polygons]
    before = sum(map(triangles, meshes))
    if not before:
        raise ValueError('Nenhuma malha com faces')
    skinned = any(o.find_armature() for o in meshes)
    trimmed = sum(reduce_mesh(obj, budget / before) for obj in meshes)
    if smooth:
        for obj in meshes:
            for face in obj.data.polygons:
                face.use_smooth = True
            for edge in obj.data.edges:
                edge.use_edge_sharp = False
    target.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        tmp = Path(folder) / 'lod.glb'
        bpy.ops.export_scene.gltf(filepath=str(tmp), export_format='GLB',
                                  export_skins=True, export_animations=True,
                                  export_apply=False)
        report = inspect_glb(tmp)
        if not report['triangles'] or (skinned and not report['skins']):
            raise ValueError('Malha ou skin ausente após a exportação')
        if report['triangles'] > budget:
            raise ValueError(f"Malha com {report['triangles']} triângulos excede o orçamento {budget}")
        with target.open('xb') as out:
            out.write(tmp.read_bytes())
    report.update(source_triangles=before, budget=budget, trimmed_vertices=trimmed)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    parser.add_argument('--triangles', required=True, type=int)
    parser.add_argument('--smooth', action='store_true',
                        help='Recompute smooth normals to reduce split vertices')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    result = convert(args.source.resolve(), args.target.resolve(), args.triangles, args.smooth)
    print('LOD', json.dumps(result))
