# Gives the scanned players clean modelled hands.
#
#   /home/user/bpyenv/bin/python tools/players/graft_hands.py --key b --dir /tmp/scans
#
# The scans' hands came out of Hunyuan relaxed and curled, with fingers fused together, so no
# skinning makes them open or bend cleanly (finger_rig.py tried: fists and points worked, open and
# resting hands looked lumpy). Here each scanned hand is cut off at the wrist and replaced by the
# MakeHuman donor's hand: fitted to the scanned hand's size and angle (finger_rig's fit), its wrist
# reshaped to the scan's wrist ring and bridged to it, its own finger weights and bones (straight
# fingers in the bind pose, which the game's hand shapes and Handcraft expect), painted in the skin
# tone of the scan's forearm with baked ambient occlusion. The texture atlas gives up its bottom
# eighth for the two hands (the scan's charts are squeezed into the top seven eighths, and the kit
# mask with them).
# Input: <dir>/body-K.blend from rig_scans.py (rigid fingers) plus its albedo, normal and kit
# images. Rewrites them and body-K-raw.glb; then run finish_bodies.mjs as before.
import os
import sys

import bpy
import bmesh  # noqa: E402  (after bpy)
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import finger_rig as fr   # noqa: E402  (shares --key/--dir)

KEY, DIR = fr.KEY, fr.DIR
SIDES = fr.SIDES
CUT = 0.012          # metres past the wrist joint where the scan's forearm ends
GAP = 0.008          # the donor's hand starts this much further on; a band of faces bridges them
STRIP = 0.125        # bottom part of the atlas given to the hands
TMP = f'/tmp/donorhands-{KEY}.blend'


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def make_donor_file():
    """Build the donor, keep only its hands (a little of the forearm too), save them to TMP."""
    donors = fr.donor_hands()
    arm = bpy.data.objects['Armature'] if 'Armature' in bpy.data.objects else next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    ref = next(o for o in bpy.data.objects if o.type == 'MESH' and 'cat' in o.data.attributes)
    AM = np.array(arm.matrix_world)
    for side in SIDES:
        hb = arm.data.bones[f'{side}Hand']
        w = AM[:3, :3] @ np.array(hb.head_local) + AM[:3, 3]
        d = fr.unit(AM[:3, :3] @ (np.array(hb.tail_local) - np.array(hb.head_local)))
        ob = ref.copy(); ob.data = ref.data.copy(); bpy.context.scene.collection.objects.link(ob)
        ob.name = f'donor{side}'
        for m in list(ob.modifiers): ob.modifiers.remove(m)
        mw = ob.matrix_world.copy(); ob.parent = None; ob.matrix_world = mw
        P = fr.world_verts(ob)
        names = fr.bone_names(side)
        W = fr.weights(ob, names).sum(1)
        keep = ((P - w) @ d > -0.03) & (np.linalg.norm(P - w, axis=1) < 0.3) & (W + fr.weights(ob, [f'{side}ForeArm'])[:, 0] > 0.5)
        bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(~keep)[0]], context='VERTS')
        bm.to_mesh(ob.data); bm.free()
        # world coordinates baked in
        M = ob.matrix_world.copy()
        for v in ob.data.vertices: v.co = M @ v.co
        ob.matrix_world = M.Identity(4)
        print(side, 'donor hand faces', len(ob.data.polygons), flush=True)
    for o in list(bpy.data.objects):
        if not o.name.startswith('donor'): bpy.data.objects.remove(o)
    bpy.ops.wm.save_as_mainfile(filepath=TMP)
    return donors


def ring(P, idx, c, e1, e2):
    """Polar profile (angle -> radius) of the ring of points idx around centre c."""
    Q = P[idx] - c
    ang = np.arctan2(Q @ e2, Q @ e1); rad = np.hypot(Q @ e1, Q @ e2)
    o = np.argsort(ang)
    return ang[o], rad[o]


def interp_ring(prof, a):
    ang, rad = prof
    return np.interp(a, np.r_[ang - 2 * np.pi, ang, ang + 2 * np.pi], np.r_[rad, rad, rad])


def main():
    donors = make_donor_file()
    bpy.ops.wm.open_mainfile(filepath=f'{DIR}/body-{KEY}.blend')
    with bpy.data.libraries.load(TMP) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith('donor')]
    for o in dst.objects: bpy.context.scene.collection.objects.link(o)
    sc = bpy.data.objects['char1']; arm = bpy.data.objects['Armature']
    AM = np.array(arm.matrix_world); AMi = np.linalg.inv(AM)
    from PIL import Image, ImageFilter
    alb_path = f'{DIR}/body-{KEY}-albedo.png'; nrm_path = f'{DIR}/body-{KEY}-normal.png'; kit_path = f'{DIR}/body-{KEY}-kit.png'
    alb = np.asarray(Image.open(alb_path).convert('RGB'))
    TEX = alb.shape[0]
    SP = fr.world_verts(sc)
    uvl = sc.data.uv_layers.active
    UVNAME = uvl.name
    info = {}
    for side in SIDES:
        d = donors[side]; d['side'] = side
        hb = arm.data.bones[f'{side}Hand']
        wrist = AM[:3, :3] @ np.array(hb.head_local) + AM[:3, 3]
        M3s = AM[:3, :3] @ np.array(hb.matrix_local)[:3, :3]
        U, _, Vt = np.linalg.svd(M3s @ d['M3'].T); d['R0'] = U @ Vt
        d['wrist_s'] = wrist
        Wh = fr.weights(sc, [f'{side}Hand'])[:, 0]
        x = fr.fit_hand(d, SP[Wh > 0.35])
        sim = fr.similarity(x, d, wrist)
        _, js = fr.pose_hand(d, np.zeros((5, 4)))
        dw = sim(d['J'][f'{side}Hand'][0][None])[0]
        dt = sim(d['J'][f'{side}Hand'][1][None])[0]
        axis = fr.unit(dt - dw)
        e1 = fr.unit(np.cross(axis, [0, 0, 1.0]) if abs(axis[2]) < 0.9 else np.cross(axis, [1.0, 0, 0])); e2 = np.cross(axis, e1)
        info[side] = dict(sim=sim, js={k: sim(v[None])[0] for k, v in js.items()}, w=dw, tail=dt, axis=axis, e1=e1, e2=e2)
        # the hand's skin tone: the scan's forearm just above the wrist
        Wf = fr.weights(sc, [f'{side}ForeArm'])[:, 0]
        tt = (SP - dw) @ axis
        cols = []; best = (9, None)
        for p in sc.data.polygons:
            vs = list(p.vertices)
            if not (-0.05 < tt[vs].mean() < -0.005 and Wf[vs].mean() + Wh[vs].mean() > 0.6): continue
            if abs(tt[vs].mean() + 0.03) < best[0]:
                best = (abs(tt[vs].mean() + 0.03), np.mean([uvl.data[li].uv[:] for li in p.loop_indices], 0))
            for li in p.loop_indices:
                u, v = uvl.data[li].uv
                cols.append(alb[min(TEX - 1, int((1 - v) * TEX)), min(TEX - 1, int(u * TEX))])
        cols = np.array(cols, np.float32) / 255
        mx, mn = cols.max(1), cols.min(1)
        skin = cols[(mx - mn) / np.maximum(mx, 1e-6) > 0.15]
        info[side]['wrist_uv'] = best[1]
        info[side]['skin'] = np.median(skin if len(skin) > 20 else cols, 0)
        print(side, 'skin', np.round(info[side]['skin'] * 255).tolist(), flush=True)

    # ---- cut the scan's hands off at the wrist
    bm = bmesh.new(); bm.from_mesh(sc.data)
    M = sc.matrix_world; Mi = M.inverted()
    dl = bm.verts.layers.deform.active
    gi = {g.name: g.index for g in sc.vertex_groups}
    for side in SIDES:
        I = info[side]; c = I['w'] + I['axis'] * CUT
        arms = [gi[n] for n in (f'{side}Hand', f'{side}ForeArm') + tuple(fr.bone_names(side)[1:]) if n in gi]
        def armish(v):
            return sum(v[dl].get(g, 0.0) for g in arms) > 0.5 and np.linalg.norm(np.array((M @ v.co)[:]) - I['w']) < 0.3
        geom_f = [f for f in bm.faces if all(armish(v) for v in f.verts)]
        geom = list({v for f in geom_f for v in f.verts}) + list({e for f in geom_f for e in f.edges}) + geom_f
        pc = Mi @ Vector(c.tolist()); pn = (Mi.to_3x3() @ Vector(I['axis'].tolist())).normalized()
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=pc, plane_no=pn, clear_outer=True, dist=1e-5)
        # fingertips past the selection
        gone = [v for v in bm.verts if (np.array((M @ v.co)[:]) - c) @ I['axis'] > 1e-4 and armish(v)]
        bmesh.ops.delete(bm, geom=gone, context='VERTS')
    bm.to_mesh(sc.data); bm.free()
    SP = fr.world_verts(sc)

    # ---- donor hands: fit, cut, reshape the wrist to the scan's ring, re-UV
    for side in SIDES:
        I = info[side]; ob = bpy.data.objects[f'donor{side}']
        P = fr.world_verts(ob)
        P = I['sim'](P)
        for v, p in zip(ob.data.vertices, P): v.co = Vector(p.tolist())
        bm = bmesh.new(); bm.from_mesh(ob.data)
        c = I['w'] + I['axis'] * CUT
        cg = c + I['axis'] * GAP
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(cg.tolist()), plane_no=Vector((-I['axis']).tolist()), clear_outer=True, dist=1e-5)
        bm.to_mesh(ob.data); bm.free()
        P = fr.world_verts(ob)
        t = (P - c) @ I['axis']
        # rings at the cut: the scan's open edge and the donor's
        bs = bmesh.new(); bs.from_mesh(sc.data); bs.verts.ensure_lookup_table()
        ts = (SP - c) @ I['axis']
        sidx = [v.index for v in bs.verts if v.is_boundary and abs(ts[v.index]) < 2e-4 and np.linalg.norm(SP[v.index] - c) < 0.1]
        bs.free()
        bd = bmesh.new(); bd.from_mesh(ob.data); bd.verts.ensure_lookup_table()
        didx = [v.index for v in bd.verts if v.is_boundary and abs(t[v.index] - GAP) < 2e-4]
        bd.free()
        cs = SP[sidx].mean(0); cd = P[didx].mean(0)
        rs = ring(SP, sidx, cs, I['e1'], I['e2']); rd = ring(P, didx, cd, I['e1'], I['e2'])
        f = 1 - sstep(GAP, 0.05, t)                     # 1 at the donor's cut, 0 from 5 cm into the hand
        Q = P - cd - np.outer(P @ I['axis'] - cd @ I['axis'], I['axis'])
        a = np.arctan2(Q @ I['e2'], Q @ I['e1'])
        k = interp_ring(rs, a) / np.maximum(interp_ring(rd, a), 1e-4)
        cs_ = cs + I['axis'] * GAP   # the scan ring's centre carried along to the donor's ring
        P = P + (Q * (k - 1)[:, None] + (cs_ - cd)) * f[:, None]
        for v, p in zip(ob.data.vertices, P): v.co = Vector(p.tolist())
        print(side, 'scan ring', len(sidx), 'donor ring', len(didx), 'radius scale %.2f..%.2f' % (k[f > 0.99].min() if (f > 0.99).any() else 1, k[f > 0.99].max() if (f > 0.99).any() else 1), flush=True)
        # UVs: the donor's own MakeHuman chart for the hand, scaled into its square in the bottom strip
        while len(ob.data.uv_layers) > 1: ob.data.uv_layers.remove(ob.data.uv_layers[-1])
        UV = np.array([l.uv[:] for l in ob.data.uv_layers[0].data])
        lo, hi = UV.min(0), UV.max(0); sz = (hi - lo).max() * 1.04
        UV = (UV - lo - ((hi - lo) - sz) / 2) / sz
        off = 0.0 if side == 'Left' else STRIP
        for l, uv in zip(ob.data.uv_layers[0].data, UV): l.uv = (off + uv[0] * STRIP, uv[1] * STRIP)
        ob.data.uv_layers.active = ob.data.uv_layers[0]
        ob.data.uv_layers.active.name = UVNAME
        ob.data.materials.clear()
        for p in ob.data.polygons: p.use_smooth = True

    # ---- AO for the donor hands, baked in a fresh Blender (bake refuses objects appended into
    # the scan's file here)
    hp = f'/tmp/handsuv-{KEY}.blend'; aop = f'/tmp/handsao-{KEY}.npy'
    bpy.data.libraries.write(hp, {bpy.data.objects[f'donor{s_}'] for s_ in SIDES})
    import subprocess
    subprocess.run([sys.executable, os.path.abspath(__file__), '--bake-ao', hp, aop, str(TEX)], check=True)
    A = np.load(aop)
    A[..., 3] = (A[..., :3].max(-1) > 1e-4).astype(np.float32)
    print('ao texels', int((A[..., 3] > 0.5).sum()), flush=True)

    # ---- atlas: scan charts into the top 7/8, hands painted into the bottom strip
    top = int(round(TEX * (1 - STRIP)))
    def squeeze(path, mode, flat, resample):
        im = Image.open(path).convert(mode); w_, h_ = im.size
        t_ = int(round(h_ * (1 - STRIP)))
        out = Image.new(mode, (w_, h_), flat)
        out.paste(im.resize((w_, t_), resample), (0, 0))
        return out
    nalb = np.asarray(squeeze(alb_path, 'RGB', (0, 0, 0), Image.LANCZOS)).copy()
    nrm = squeeze(nrm_path, 'RGB', (128, 128, 255), Image.LANCZOS)
    kit = squeeze(kit_path, 'RGBA', (0, 0, 0, 0), Image.NEAREST)
    rng = np.random.default_rng(7)
    for side in SIDES:
        x0 = 0 if side == 'Left' else int(TEX * STRIP)
        blk = (slice(top, TEX), slice(x0, x0 + int(TEX * STRIP)))
        occ = A[blk][..., 0]; cov = A[blk][..., 3] > 0.5
        n = rng.normal(0, 1, occ.shape).astype(np.float32)
        n = np.asarray(Image.fromarray(((n * 0.5 + 0.5).clip(0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), np.float32) / 255 - 0.5
        col = info[side]['skin'][None, None] * (0.62 + 0.38 * occ[..., None] ** 0.8) * (1 + 0.06 * n[..., None])
        px = np.clip(col * 255, 0, 255).astype(np.uint8)
        region = nalb[blk]
        region[cov] = px[cov]
        region[~cov] = np.clip(info[side]['skin'] * 255, 0, 255).astype(np.uint8)
        nalb[blk] = region
    for i_, side in enumerate(SIDES):   # a patch of the plain skin tone for the wrist band
        x0 = int(TEX * (2 * STRIP + 0.01 + 0.02 * i_)); y0 = TEX - int(TEX * 0.06)
        nalb[y0:y0 + 24, x0:x0 + 24] = np.clip(info[side]['skin'] * 255, 0, 255).astype(np.uint8)
        info[side]['band_uv'] = ((x0 + 12) / TEX, 1 - (y0 + 12) / TEX)
    Image.fromarray(nalb).save(alb_path); nrm.save(nrm_path); kit.save(kit_path)
    for img in bpy.data.images:
        if img.filepath and os.path.basename(bpy.path.abspath(img.filepath)) in (os.path.basename(alb_path), os.path.basename(nrm_path)): img.reload()
    for l in sc.data.uv_layers[UVNAME].data: l.uv = (l.uv[0], STRIP + l.uv[1] * (1 - STRIP))

    # ---- join, bridge the wrists, bones onto the donor joints
    for side in SIDES:
        ob = bpy.data.objects[f'donor{side}']; ob.data.materials.clear()
    bpy.ops.object.select_all(action='DESELECT')
    for side in SIDES: bpy.data.objects[f'donor{side}'].select_set(True)
    sc.select_set(True); bpy.context.view_layer.objects.active = sc
    for side in SIDES:   # the donor's weights keep only groups the scan has
        ob = bpy.data.objects[f'donor{side}']
        for g in list(ob.vertex_groups):
            if g.name not in sc.vertex_groups: ob.vertex_groups.remove(g)
    bpy.ops.object.join()
    for p in sc.data.polygons: p.material_index = 0
    while len(sc.data.materials) > 1: sc.data.materials.pop(index=len(sc.data.materials) - 1)
    bm = bmesh.new(); bm.from_mesh(sc.data)
    M = sc.matrix_world
    for side in SIDES:
        I = info[side]; c = I['w'] + I['axis'] * CUT
        def near(v, off):
            p_ = np.array((M @ v.co)[:]) - c
            return abs(p_ @ I['axis'] - off) < 3e-4 and np.linalg.norm(p_) < 0.1
        es = [e for e in bm.edges if e.is_boundary and (all(near(v, 0) for v in e.verts) or all(near(v, GAP) for v in e.verts))]
        try:
            r = bmesh.ops.bridge_loops(bm, edges=es)
            # one skin texel of the scan's wrist for the whole thin band (UVs across it would
            # otherwise stretch from the forearm's chart to the hands' strip)
            uvb = bm.loops.layers.uv[UVNAME]
            src = Vector(I['band_uv'])
            for f_ in r['faces']:
                f_.smooth = True
                for l in f_.loops: l[uvb].uv = src
            print(side, 'bridged', len(r['faces']), 'faces', flush=True)
        except Exception as ex:   # rings already coincide; a seam is better than a failed build
            print(side, 'bridge failed:', ex, flush=True)
    bm.to_mesh(sc.data); bm.free()
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    loc = lambda p: Vector((AMi[:3, :3] @ p + AMi[:3, 3]).tolist())
    for side in SIDES:
        I = info[side]
        for F in fr.FING:
            for k in range(3):
                b = eb[f'{side}Hand{F}{k + 1}']; b.use_connect = False
                b.head = loc(I['js'][(F, k)]); b.tail = loc(I['js'][(F, k + 1)])
        h = eb[f'{side}Hand']; h.head = loc(I['w']); h.tail = loc(I['tail'])
        if h.parent and h.use_connect: h.parent.tail = h.head
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT'); sc.select_set(True); bpy.context.view_layer.objects.active = sc
    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    print(KEY, 'tris', sum(len(p.vertices) - 2 for p in sc.data.polygons), flush=True)

    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); sc.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f'{DIR}/body-{KEY}-raw.glb', export_format='GLB', use_selection=True, export_yup=True,
                              export_materials='EXPORT', export_image_format='JPEG', export_jpeg_quality=88, export_normals=True,
                              export_skins=True, export_animations=False, export_def_bones=False, export_tangents=False)
    bpy.ops.wm.save_as_mainfile(filepath=f'{DIR}/body-{KEY}.blend')
    print('hands grafted', KEY, flush=True)


def bake_ao_file(hp, out, tex):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(hp) as (src, dst):
        dst.objects = list(src.objects)
    img = bpy.data.images.new('ao', tex, tex, float_buffer=True)
    mt = bpy.data.materials.new('bake'); mt.use_nodes = True
    tn = mt.node_tree.nodes.new('ShaderNodeTexImage'); tn.image = img; mt.node_tree.nodes.active = tn
    scn = bpy.context.scene; scn.render.engine = 'CYCLES'; scn.cycles.samples = 64; scn.cycles.device = 'CPU'
    scn.render.bake.margin = 6; scn.render.bake.use_clear = False
    for o in dst.objects:
        scn.collection.objects.link(o)
        o.data.materials.clear(); o.data.materials.append(mt)
    for o in dst.objects:
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
        print(o.name, 'AO bake', bpy.ops.object.bake(type='AO'), flush=True)
    A = np.array(img.pixels[:], np.float32).reshape(tex, tex, 4)[::-1]
    np.save(out, A)


if __name__ == '__main__':
    if '--bake-ao' in sys.argv:
        i = sys.argv.index('--bake-ao')
        bake_ao_file(sys.argv[i + 1], sys.argv[i + 2], int(sys.argv[i + 3]))
    else:
        main()
