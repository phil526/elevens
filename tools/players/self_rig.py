# 28 Dec 2026: free rigging for the HD player bodies (Philip 16:05 chose to rig in Blender rather than
# top up Higgsfield for its auto-rigger). Produces the same thing the auto-rigger returns, so
# hd_bodies.py rig takes it unchanged:
#   1. data/template-rig.glb is a footballer scan rigged by Higgsfield's auto-rigger (Elevens joint
#      names, no finger bones), slimmed to ~8k vertices;
#   2. its surface is pulled onto the new body (rig_scans.fit) and every joint moves with the surface
#      around it (rig_scans.move_joints), so knees, elbows and wrists land inside the new limbs;
#   3. the new body gets Blender's heat (automatic) weights from that skeleton, which follow its
#      own surface; any vertex heat weighting leaves bare takes the fitted template's weights.
# Usage: /home/user/bpyenv/bin/python tools/players/self_rig.py --lo D/body-a-lo.glb --out D/body-a-rigged.glb
import os, sys
import numpy as np
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_scans as rs   # noqa: E402

LO = rs.arg('--lo'); OUTF = rs.arg('--out')
VOXEL = float(rs.arg('--voxel', '0.008'))
TEMPLATE = rs.arg('--template', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'template-rig.glb'))


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


FINGERS = ('Index', 'Middle', 'Ring', 'Pinky')


def add_fingers(arm, sc):
    """Finger bones for the game's hand poses (render/hands.ts: a loose fist when running, fists in a
    fist pump, a pointing finger), found in the body's own hand: the scans' fingers are drawn together
    and gently curved, palms to the thighs, so the hand beyond the knuckles is split into four lanes
    across its width (index at the front) and three segments along it; the thumb is the front edge
    of the palm. Weights move from the Hand bone onto the finger bones with soft edges, so fingers that
    touch bend together without tearing."""
    from mathutils import Vector
    co = np.array([v.co[:] for v in sc.data.vertices])
    gi = {g.name: g.index for g in sc.vertex_groups}
    def wcol(name):
        w = np.zeros(len(co))
        if name not in gi: return w
        k = gi[name]
        for v in sc.data.vertices:
            for g in v.groups:
                if g.group == k: w[v.index] = g.weight
        return w
    bones = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in arm.data.bones}
    plan = {}
    for S_ in ('Left', 'Right'):
        H = bones[f'{S_}Hand'][0]
        E = bones[f'{S_}Hand_End'][0] if f'{S_}Hand_End' in bones else bones[f'{S_}Hand'][1]
        d = (E - H) / np.linalg.norm(E - H)
        wH = wcol(f'{S_}Hand')
        t = (co - H) @ d
        ids = np.where((wH > 0.3) & (t > -0.01) & (np.linalg.norm(co - H, axis=1) < 0.3))[0]
        if len(ids) < 50: print('fingers: no hand found', S_); continue
        Q = co[ids] - H; tt = t[ids]
        L = np.percentile(tt, 99.5)
        R = Q - np.outer(tt, d)
        C = np.cov(R.T); ev, evec = np.linalg.eigh(C)
        wax = evec[:, 2]                       # across the palm
        if wax[1] > 0: wax = -wax              # index / thumb side towards the front (-y)
        nax = np.cross(d, wax)
        u = R @ wax                            # + front (thumb, index) .. - back (pinky)
        hv = R @ nax
        knuck = 0.5 * L
        fin = tt > knuck
        lo_, hi_ = np.percentile(u[fin], 3), np.percentile(u[fin], 97)
        # thumb: the front edge of the palm, ahead of the index lane
        thumb = (tt < knuck + 0.08 * L) & (tt > 0.1 * L) & (u > hi_ - 0.05 * (hi_ - lo_))
        lanes = np.linspace(hi_, lo_, 5)       # boundaries, front to back
        plan[S_] = dict(H=H, d=d, wax=wax, nax=nax, ids=ids, tt=tt, u=u, hv=hv, L=L, knuck=knuck, lanes=lanes, thumb=thumb, wH=wH[ids])
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    made = {}
    for S_, P in plan.items():
        H, d, wax, nax, L, kn = P['H'], P['d'], P['wax'], P['nax'], P['L'], P['knuck']
        hv_mid = float(np.median(P['hv']))
        def pt(tq, uq):
            return H + d * tq + wax * uq + nax * hv_mid
        chains = {}
        for f, F in enumerate(FINGERS):
            uc = (P['lanes'][f] + P['lanes'][f + 1]) / 2
            ln = L - kn
            tj = [kn, kn + 0.42 * ln, kn + 0.72 * ln, L]
            chains[F] = [pt(a_, uc) for a_ in tj]
        th = P['thumb']
        ut = float(np.median(P['u'][th])) if th.any() else P['lanes'][0]
        t_tip = float(np.percentile(P['tt'][th], 97)) if th.any() else kn
        chains['Thumb'] = [pt(0.14 * L, ut * 0.7), pt(0.3 * L, ut), pt(0.3 * L + 0.55 * (t_tip - 0.3 * L), ut), pt(t_tip, ut)]
        for F, J in chains.items():
            parent = eb[f'{S_}Hand']
            for k in range(3):
                b = eb.new(f'{S_}Hand{F}{k + 1}')
                b.head = Vector(J[k]); b.tail = Vector(J[k + 1]); b.parent = parent
                b.use_connect = k > 0; b.use_deform = True
                parent = b
        made[S_] = chains
    bpy.ops.object.mode_set(mode='OBJECT')
    # weights: a share of the Hand weight moves to the finger segment the vertex sits in
    def ramp(x, a_, b_): return np.clip((x - a_) / (b_ - a_), 0, 1)
    for S_, P in plan.items():
        ids, tt, u, L, kn, lanes, wH = P['ids'], P['tt'], P['u'], P['L'], P['knuck'], P['lanes'], P['wH']
        lw = (lanes[0] - lanes[-1]) / 4
        W = {}
        fshare = ramp(tt, kn - 0.06 * L, kn + 0.04 * L)
        ln = L - kn
        segb = [kn, kn + 0.42 * ln, kn + 0.72 * ln]
        for f, F in enumerate(FINGERS):
            uc = (lanes[f] + lanes[f + 1]) / 2
            lane = np.clip(1.25 - np.abs(u - uc) / lw, 0, 1)   # soft lanes, overlapping a quarter lane
            if f == 0: lane = np.where(u > uc, 1.0, lane)          # the outer edges belong to index and pinky
            if f == 3: lane = np.where(u < uc, 1.0, lane)
            for k in range(3):
                a_ = segb[k]; b_ = segb[k + 1] if k < 2 else L * 2
                s_in = ramp(tt, a_ - 0.04 * L, a_ + 0.04 * L) if k > 0 else np.ones_like(tt)
                s_out = 1 - ramp(tt, b_ - 0.04 * L, b_ + 0.04 * L) if k < 2 else np.ones_like(tt)
                W[(F, k)] = lane * s_in * s_out * fshare
        th = P['thumb'].astype(float)
        # thumb: soft region around the thumb vertices
        t_lo = 0.14 * L
        for k, (a_, b_) in enumerate([(t_lo, 0.3 * L), (0.3 * L, 0.42 * L), (0.42 * L, 2 * L)]):
            s_in = ramp(tt, a_ - 0.04 * L, a_ + 0.04 * L); s_out = 1 - ramp(tt, b_ - 0.04 * L, b_ + 0.04 * L) if k < 2 else np.ones_like(tt)
            W[('Thumb', k)] = th * s_in * s_out
        tot = np.zeros(len(ids))
        for w in W.values(): tot += w
        scale = np.where(tot > 1, 1 / np.maximum(tot, 1e-9), 1.0)
        handg = sc.vertex_groups[f'{S_}Hand']
        moved = np.zeros(len(ids))
        for (F, k), w in W.items():
            w = w * scale
            g = sc.vertex_groups.new(name=f'{S_}Hand{F}{k + 1}')
            for i, vi in enumerate(ids):
                if w[i] > 1e-3:
                    g.add([int(vi)], float(w[i] * wH[i]), 'REPLACE'); moved[i] += w[i]
        for i, vi in enumerate(ids):
            if moved[i] > 1e-3: handg.add([int(vi)], float(wH[i] * (1 - min(moved[i], 1))), 'REPLACE')
        print('fingers', S_, 'hand verts', len(ids), 'thumb verts', int(th.sum()), flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    new = load(TEMPLATE)
    arm = next(o for o in new if o.type == 'ARMATURE')
    ref = next(o for o in new if o.type == 'MESH' and o.parent == arm)
    for o in new:
        if o not in (arm, ref): bpy.data.objects.remove(o)   # the auto-rigger's bone-shape sphere
    for pb in arm.pose.bones: pb.custom_shape = None
    mw = ref.matrix_world.copy(); ref.modifiers.clear(); ref.parent = None; ref.matrix_world = mw
    new = load(LO)
    sc = next(o for o in new if o.type == 'MESH')
    for o in new:
        if o is not sc: bpy.data.objects.remove(o)
    mw = sc.matrix_world.copy(); sc.parent = None; sc.matrix_world = mw
    bpy.ops.object.select_all(action='DESELECT'); sc.select_set(True); bpy.context.view_layer.objects.active = sc
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    sc.name = 'char1'
    # glTF splits vertices along UV seams: weld them, or the halves of a seam get different weights and part
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.object.mode_set(mode='OBJECT')
    P0, P = rs.fit(ref, sc)
    rs.move_joints(arm, ref, P0, P)
    rs.set_np(ref, P)
    # Heat weights. Blender's heat solver fails on scan surfaces (open seams, specks), so it runs on a
    # watertight voxel copy of the body and the weights are copied back onto the real surface.
    vox = sc.copy(); vox.data = sc.data.copy(); bpy.context.scene.collection.objects.link(vox)
    vox.modifiers.clear(); vox.vertex_groups.clear()
    rm = vox.modifiers.new('vox', 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = VOXEL; rm.use_smooth_shade = True
    bpy.ops.object.select_all(action='DESELECT'); vox.select_set(True); bpy.context.view_layer.objects.active = vox
    bpy.ops.object.modifier_apply(modifier='vox')
    print('voxel copy verts', len(vox.data.vertices), flush=True)
    bpy.ops.object.select_all(action='DESELECT'); vox.select_set(True); arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    vox.modifiers.clear(); vox.parent = None
    def copy_weights(src, dst, ids=None):
        tmp = dst.copy(); tmp.data = dst.data.copy(); bpy.context.scene.collection.objects.link(tmp)
        tmp.modifiers.clear(); tmp.vertex_groups.clear()
        for g in src.vertex_groups: tmp.vertex_groups.new(name=g.name)
        md = tmp.modifiers.new('dt', 'DATA_TRANSFER'); md.object = src
        md.use_vert_data = True; md.data_types_verts = {'VGROUP_WEIGHTS'}; md.vert_mapping = 'POLYINTERP_NEAREST'
        md.layers_vgroup_select_src = 'ALL'; md.layers_vgroup_select_dst = 'NAME'
        bpy.context.view_layer.objects.active = tmp
        bpy.ops.object.modifier_apply(modifier='dt')
        names = {g.index: g.name for g in tmp.vertex_groups}
        for i in (range(len(dst.data.vertices)) if ids is None else ids):
            i = int(i)
            for g in list(dst.data.vertices[i].groups): dst.vertex_groups[g.group].remove([i])
            for g in tmp.data.vertices[i].groups:
                nm = names[g.group]
                if nm not in dst.vertex_groups: dst.vertex_groups.new(name=nm)
                dst.vertex_groups[nm].add([i], g.weight, 'REPLACE')
        bpy.data.objects.remove(tmp)
    copy_weights(vox, sc)
    bpy.data.objects.remove(vox)
    sc.parent = arm
    if not any(m.type == 'ARMATURE' for m in sc.modifiers):
        mo = sc.modifiers.new('arm', 'ARMATURE'); mo.object = arm
    W = np.zeros(len(sc.data.vertices))
    for v in sc.data.vertices: W[v.index] = sum(g.weight for g in v.groups)
    bare = np.where(W < 0.05)[0]
    print('heat weights: bare verts', len(bare), 'of', len(W), flush=True)
    if len(bare): copy_weights(ref, sc, bare)
    bpy.ops.object.select_all(action='DESELECT'); sc.select_set(True); bpy.context.view_layer.objects.active = sc
    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    bpy.ops.object.vertex_group_smooth(group_select_mode='ALL', factor=0.5, repeat=1)
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    if '--no-fingers' not in sys.argv:
        add_fingers(arm, sc)
        bpy.ops.object.select_all(action='DESELECT'); sc.select_set(True); bpy.context.view_layer.objects.active = sc
        bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
        bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.objects.remove(ref)
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); sc.select_set(True)
    bpy.ops.export_scene.gltf(filepath=OUTF, export_format='GLB', use_selection=True, export_skins=True,
                              export_animations=False, export_image_format='JPEG', export_jpeg_quality=92)
    print('rigged', OUTF, flush=True)


if __name__ == '__main__':
    main()
