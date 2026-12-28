# 28 Dec 2026 (Philip 15:39: "do fresh models starting from scratch ... no longer use old skewered
# disfigured models"): player bodies built from new ChatGPT sheets (front, back, both sides) made
# 3D by Tripo through Higgsfield (tripo_h3_1_multiview_to_3d, views FRONT, LEFT, BACK, RIGHT).
# Rigged for free in Blender by tools/players/self_rig.py: the template skeleton
# (data/template-rig.glb, Elevens joint names) is fitted inside the scan, skin weights come from
# heat weighting a voxel remesh of the scan itself (no donor body, no grafted hands), and finger
# bones are added from the scan's own hand shape so hands.ts/handcraft.ts can curl them loosely.
#
#   1. prep: /home/user/bpyenv/bin/python tools/players/hd_bodies.py prep --scan s.glb --key a --out D
#      -> D/body-a-lo.glb (game mesh, baked albedo) + body-a-albedo.png + body-a-normal.png
#   2. /home/user/bpyenv/bin/python tools/players/self_rig.py --lo D/body-a-lo.glb --out D/body-a-rigged.glb
#   3. rig:  /home/user/bpyenv/bin/python tools/players/hd_bodies.py rig --rigged D/body-a-rigged.glb
#            --key a --out D --hems waist,shorts,socks,boots   (metres at 1.8 m, measured per sheet)
#      -> D/body-a-raw.glb + body-a-kit.png (arms in the Elevens A-pose, kit mask)
#   4. node tools/players/finish_bodies.mjs D a
import os, sys
import numpy as np
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_scans as rs   # noqa: E402  (import_scan, decimate, bake, a_pose, kit_mask)

STAGE = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else next(a for a in sys.argv if a in ('prep', 'rig'))
rs.KEY = rs.arg('--key', 'a'); rs.OUT = rs.arg('--out', '/tmp/hd'); rs.SCAN = rs.arg('--scan')
rs.TRIS = int(rs.arg('--tris', '40000')); rs.TEX = int(rs.arg('--tex', '2048'))
KEY, OUT = rs.KEY, rs.OUT


def prep():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    hi = rs.import_scan()
    lo = hi.copy(); lo.data = hi.data.copy(); bpy.context.scene.collection.objects.link(lo); lo.name = 'char1'
    rs.decimate(lo)
    rs.bake(hi, lo)
    bpy.data.objects.remove(hi)
    mt = bpy.data.materials.new('Material_0'); mt.use_nodes = True
    tn = mt.node_tree.nodes.new('ShaderNodeTexImage'); tn.image = bpy.data.images.load(f'{OUT}/body-{KEY}-albedo.png')
    mt.node_tree.links.new(tn.outputs['Color'], mt.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    lo.data.materials.clear(); lo.data.materials.append(mt)
    for p in lo.data.polygons: p.use_smooth = True
    bpy.ops.object.select_all(action='DESELECT'); lo.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/body-{KEY}-lo.glb', export_format='GLB', use_selection=True,
                              export_image_format='JPEG', export_jpeg_quality=90)
    print('prep', KEY, 'tris', sum(len(p.vertices) - 2 for p in lo.data.polygons), flush=True)


def rig():
    from PIL import Image
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=rs.arg('--rigged'))
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    sc = next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent == arm)
    for o in list(bpy.data.objects):
        if o not in (arm, sc): bpy.data.objects.remove(o)
    arm.name = 'Armature'; sc.name = 'char1'
    for m in sc.modifiers:
        if m.type == 'ARMATURE': m.name = 'arm'
    alb_path = f'{OUT}/body-{KEY}-albedo.png'
    if not os.path.exists(alb_path):
        im = rs.scan_image(sc); im.filepath_raw = alb_path; im.file_format = 'PNG'; im.save()
    # the auto-rigger's bones only; the mesh keeps its own skin weights
    rs.a_pose(arm, sc)
    alb = np.asarray(Image.open(alb_path).convert('RGB'))
    Image.fromarray(rs.kit_mask(sc, arm, alb), 'RGBA').save(f'{OUT}/body-{KEY}-kit.png')
    mt = bpy.data.materials.new('Material_0'); mt.use_nodes = True
    bs = mt.node_tree.nodes['Principled BSDF']
    tn = mt.node_tree.nodes.new('ShaderNodeTexImage'); tn.image = bpy.data.images.load(alb_path)
    mt.node_tree.links.new(tn.outputs['Color'], bs.inputs['Base Color'])
    nrm = f'{OUT}/body-{KEY}-normal.png'
    if os.path.exists(nrm):
        nim = bpy.data.images.load(nrm); nim.colorspace_settings.name = 'Non-Color'
        nt = mt.node_tree.nodes.new('ShaderNodeTexImage'); nt.image = nim
        nm = mt.node_tree.nodes.new('ShaderNodeNormalMap')
        mt.node_tree.links.new(nt.outputs['Color'], nm.inputs['Color']); mt.node_tree.links.new(nm.outputs['Normal'], bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value = 0.8; bs.inputs['Metallic'].default_value = 0.0
    sc.data.materials.clear(); sc.data.materials.append(mt)
    for p in sc.data.polygons: p.use_smooth = True
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); sc.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/body-{KEY}-raw.glb', export_format='GLB', use_selection=True, export_yup=True,
                              export_materials='EXPORT', export_image_format='JPEG', export_jpeg_quality=88, export_normals=True,
                              export_skins=True, export_animations=False, export_def_bones=False, export_tangents=False)
    bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/body-{KEY}.blend')
    print('rigged', KEY, flush=True)


prep() if STAGE == 'prep' else rig()
