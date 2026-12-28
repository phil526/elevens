# Re-weights the chest, shoulders and upper arms of a rigged scan player so the back and sleeves
# keep their shape when the arms move.
#
# rig_scans.py copies skin weights from the MakeHuman donor by nearest surface. On the loose scanned
# shirts that leaves the middle of the upper back carrying up to a third of its weight on the
# upper-arm bones and the sleeves a third of theirs on the chest bone. In celebrations (arms down or
# forward, elbows bent) the back bunches and the sleeves stay out like wings; with arms up the
# sleeves hang off the shoulders.
#
# Blender's heat (automatic) weights follow the scan's real surface, so this script computes them
# on a copy of the mesh and uses them, in place of the copied weights, wherever the old weights sat
# mostly on the chest, shoulder and arm bones above the waist. Hands, fingers, head, hips and legs
# keep their weights. Then it limits to 4 bones per vertex and normalises.
#
# Usage: blender-python fix_shoulders.py -- <dir> <keys>   (e.g. /tmp/graft abc)
#   reads and writes <dir>/body-K.blend and <dir>/body-K-raw.glb; then run finish_bodies.mjs.
import bpy
import sys

UP = {'Spine', 'Spine01', 'LeftShoulder', 'RightShoulder', 'LeftArm', 'RightArm', 'LeftForeArm', 'RightForeArm'}
KEEP_ALSO = ('neck', 'Spine02', 'Hips')
WAIST = 1.05   # metres: below this the old weights stay


def heat_weights(sc, arm):
    cp = sc.copy(); cp.data = sc.data.copy(); bpy.context.scene.collection.objects.link(cp)
    cp.vertex_groups.clear(); cp.modifiers.clear(); cp.parent = None
    cp.matrix_world = sc.matrix_world.copy()
    bpy.ops.object.select_all(action='DESELECT'); cp.select_set(True); arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    cn = {g.index: g.name for g in cp.vertex_groups}
    sn = {g.index: g.name for g in sc.vertex_groups}
    mw = sc.matrix_world; n = 0
    for v, cv in zip(sc.data.vertices, cp.data.vertices):
        if (mw @ v.co).z < WAIST: continue
        w = {sn[g.group]: g.weight for g in v.groups}
        tot = sum(w.values()) or 1.0
        share = sum(x for k, x in w.items() if k in UP) / tot
        if share < 0.5: continue
        aw = {cn[g.group]: g.weight for g in cv.groups if cn[g.group] in UP or cn[g.group] in KEEP_ALSO}
        at = sum(aw.values())
        if at < 0.2: continue
        for k in w:
            if k in UP: sc.vertex_groups[k].remove([v.index])
        for k, x in aw.items():
            if k not in sc.vertex_groups: sc.vertex_groups.new(name=k)
            prev = 0.0 if k in UP else w.get(k, 0.0)
            sc.vertex_groups[k].add([v.index], prev + share * x / at * tot, 'REPLACE')
        n += 1
    bpy.data.objects.remove(cp)
    return n


def main():
    args = sys.argv[sys.argv.index('--') + 1:]
    DIR, KEYS = args[0], args[1]
    for KEY in KEYS:
        bpy.ops.wm.open_mainfile(filepath=f'{DIR}/body-{KEY}.blend')
        arm = bpy.data.objects['Armature']; sc = bpy.data.objects['char1']
        print(KEY, 'heat-weighted verts', heat_weights(sc, arm), flush=True)
        bpy.ops.object.select_all(action='DESELECT'); sc.select_set(True); bpy.context.view_layer.objects.active = sc
        bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
        bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); sc.select_set(True)
        bpy.ops.export_scene.gltf(filepath=f'{DIR}/body-{KEY}-raw.glb', export_format='GLB', use_selection=True, export_yup=True,
                                  export_materials='EXPORT', export_image_format='JPEG', export_jpeg_quality=88, export_normals=True,
                                  export_skins=True, export_animations=False, export_def_bones=False, export_tangents=False)
        bpy.ops.wm.save_as_mainfile(filepath=f'{DIR}/body-{KEY}.blend')
        print('shoulders fixed', KEY, flush=True)


if __name__ == '__main__':
    main()
