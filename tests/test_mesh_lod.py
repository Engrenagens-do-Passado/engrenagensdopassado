"""Run in Blender background mode. Generate and reimport a synthetic rig."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def make_sample(path):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48)
    obj = bpy.context.object
    bpy.ops.object.armature_add(enter_editmode=True)
    rig = bpy.context.object
    bones = rig.data.edit_bones
    bones.remove(bones[0])
    parent = None
    for i in range(3):
        bone = bones.new('joint' + str(i))
        bone.head = (0, 0, -1 + i * 2/3)
        bone.tail = (0, 0, -1 + (i+1) * 2/3)
        bone.parent = parent
        parent = bone
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.parent = rig
    obj.modifiers.new('Skin', 'ARMATURE').object = rig
    groups = [obj.vertex_groups.new(name=b.name) for b in rig.data.bones]
    for vertex in obj.data.vertices:
        z = vertex.co.z
        for g, w in zip(groups, (.3-.25*z, .4, .3+.25*z)):
            g.add([vertex.index], w, 'REPLACE')
    joint = rig.pose.bones['joint1']
    joint.rotation_mode = 'XYZ'
    for frame, angle in [(1, 0), (12, .6), (24, 0)]:
        joint.rotation_euler.x = angle
        joint.keyframe_insert('rotation_euler', frame=frame)
    bpy.context.scene.frame_end = 24
    if path.suffix == '.glb':
        bpy.ops.export_scene.gltf(filepath=str(path))
    else:
        bpy.ops.export_scene.fbx(filepath=str(path), add_leaf_bones=False)


def check(path, budget, smooth):
    import bpy
    from mesh_lod import convert
    make_sample(path)
    dest = path.with_name(path.name + ('.smooth.glb' if smooth else '.low.glb'))
    report = convert(path, dest, budget, smooth=smooth)
    print('LOD', path.suffix, report, flush=True)
    assert report['source_triangles'] > budget >= report['triangles']
    assert report['source_triangles'] == 6016
    if smooth:
        assert report['vertices'] < budget
    assert report['trimmed_vertices'] and report['clips']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(dest))
    obj = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
    rig = obj.find_armature()
    assert rig and len(rig.data.bones) == 3 and obj.data.uv_layers
    # Count geometric edges rather than GLB indices, which split at UV seams.
    from collections import Counter
    edges = Counter()
    for face in obj.data.polygons:
        for a, b in face.edge_keys:
            pair = sorted(tuple(obj.data.vertices[i].co) for i in (a, b))
            edges[tuple(pair)] += 1
    assert set(edges.values()) == {2}, Counter(edges.values())
    for v in obj.data.vertices:
        weights = [w.weight for w in v.groups if w.weight > 0]
        assert 1 <= len(weights) <= 2 and abs(sum(weights)-1) < .0001
    def pose(frame):
        bpy.context.scene.frame_set(frame)
        mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        return [v.co.copy() for v in mesh.vertices]
    rest, bent = pose(1), pose(12)
    assert max((a-b).length for a,b in zip(rest,bent)) > .05
    print('OK: UVs, three bones, normalized weights and deformation', flush=True)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
    with TemporaryDirectory() as folder:
        for suffix in ['.glb', '.fbx']:
            for smooth in (False, True):
                check(Path(folder) / ('sample' + suffix), 600, smooth)
