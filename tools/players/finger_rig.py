# Gives the scanned players (tools/players/rig_scans.py) working fingers. Superseded for the
# shipped bodies by graft_hands.py (clean modelled hands), which reuses this file's hand fit.
#
#   /home/user/bpyenv/bin/python tools/players/finger_rig.py --key b --dir /tmp/scans [--straight 0.5]
#
# rig_scans.py left the scan's fingers rigid (their weights folded into the hand), because the
# donor's straight, spread fingers sheared the scan's relaxed, curled ones. Here the donor's hand is
# posed to match the scan's hand instead: a similarity transform for the whole hand plus a curl at
# each finger joint and a spread at each knuckle, fitted so the two surfaces meet (both ways, so no
# finger can hide inside the palm). The fitted joints become the scan's finger bones, the posed
# donor hands its finger weights to the scan, and then the fingers are straightened half way
# to the donor's open hand and that is applied as the new bind pose: Handcraft clips and the game's
# own hand shapes both expect fingers that are nearly straight at rest.
# Reads and rewrites <dir>/body-K.blend and <dir>/body-K-raw.glb; finish_bodies.mjs then makes the
# game files as before. Needs scipy in the Blender venv.
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from scipy.optimize import minimize
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_bodies as mb   # noqa: E402


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


KEY = arg('--key', 'a'); DIR = arg('--dir', '/tmp/scans')
STRAIGHT = float(arg('--straight', '0.5'))
FING = ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky')
SIDES = ('Left', 'Right')


def world_verts(ob):
    M = np.array(ob.matrix_world)
    P = np.array([v.co[:] for v in ob.data.vertices])
    return P @ M[:3, :3].T + M[:3, 3]


def weights(ob, names):
    col = {g.name: i for i, g in enumerate(ob.vertex_groups)}
    W = np.zeros((len(ob.data.vertices), len(names)), np.float64)
    want = {col[n]: j for j, n in enumerate(names) if n in col}
    for v in ob.data.vertices:
        for g in v.groups:
            if g.group in want: W[v.index, want[g.group]] = g.weight
    return W


def bone_names(side):
    return [f'{side}Hand'] + [f'{side}Hand{F}{k}' for F in FING for k in (1, 2, 3)]


def palm_normal(side, J):
    """Palm-side normal from the knuckles, the same way render/hands.ts finds it."""
    H = J[f'{side}Hand'][0]
    I = J[f'{side}HandIndex1'][0] - H; P = J[f'{side}HandPinky1'][0] - H
    n = np.cross(P, I) if side == 'Left' else np.cross(I, P)
    return n / np.linalg.norm(n)


def rot(axis, ang):
    return Rotation.from_rotvec(axis * ang).as_matrix()


def unit(v):
    return v / max(np.linalg.norm(v), 1e-12)


# ---------------------------------------------------------------- the donor's hands
def donor_hands():
    arm, ref, _ = mb.build(KEY, mb.BODIES[KEY])
    ref.modifiers.remove(ref.modifiers['arm'])
    P = world_verts(ref)
    AM = np.array(arm.matrix_world)
    out = {}
    for side in SIDES:
        names = bone_names(side)
        W = weights(ref, names)
        idx = np.where(W.sum(1) > 0.3)[0]
        J = {}
        for n in names:
            b = arm.data.bones[n]
            J[n] = (AM[:3, :3] @ np.array(b.head_local) + AM[:3, 3], AM[:3, :3] @ np.array(b.tail_local) + AM[:3, 3])
        M3 = AM[:3, :3] @ np.array(arm.data.bones[f'{side}Hand'].matrix_local)[:3, :3]
        out[side] = dict(P=P[idx], W=W[idx], J=J, M3=M3, n=palm_normal(side, J))
        print(side, 'donor hand verts', len(idx), flush=True)
    return out


def pose_hand(d, th):
    """Pose a donor hand (rest space). th: 5 x 4 (curl 1-3, spread). Returns posed verts and joints."""
    J, n = d['J'], d['n']
    P, W = d['P'], d['W']
    out = P.copy()
    joints = {}
    for f, F in enumerate(FING):
        h = [J[f'{d["side"]}Hand{F}{k}'][0] for k in (1, 2, 3)] + [J[f'{d["side"]}Hand{F}3'][1]]
        Ms, ts = [], []
        M = np.eye(3); t = np.zeros(3)
        for k in range(3):
            a = unit(np.cross(h[k + 1] - h[k], n))
            R = rot(a, th[f, k])
            if k == 0: R = rot(n, th[f, 3]) @ R
            # G_k(v) = G_{k-1}(R (v - h_k) + h_k)
            t = M @ (h[k] - R @ h[k]) + t
            M = M @ R
            Ms.append(M.copy()); ts.append(t.copy())
        for k in range(3):
            w = W[:, 1 + f * 3 + k][:, None]
            out += w * (P @ Ms[k].T + ts[k] - P)
            joints[(F, k)] = Ms[k - 1] @ h[k] + ts[k - 1] if k else h[k]
        joints[(F, 3)] = Ms[2] @ h[3] + ts[2]
    return out, joints


def similarity(x, d, wrist_s):
    R = Rotation.from_rotvec(x[:3]).as_matrix() @ d['R0']
    s = np.exp(x[6])
    w0 = d['J'][f'{d["side"]}Hand'][0]
    return lambda Q: (Q - w0) @ (s * R).T + wrist_s + x[3:6]


# ---------------------------------------------------------------- fitting
def fit_hand(d, S):
    """S: the scan's hand vertices (world). Returns the fit parameters."""
    tree = cKDTree(S)
    wrist_s = d['wrist_s']

    def energy(x):
        th = x[7:].reshape(5, 4)
        Q, _ = pose_hand(d, th)
        Q = similarity(x, d, wrist_s)(Q)
        a = tree.query(Q)[0]
        b = cKDTree(Q).query(S)[0]
        pen = np.sum(np.clip(-0.15 - th[:, :3], 0, None) ** 2) * 10 + np.sum(np.clip(th[:, :3] - 1.7, 0, None) ** 2) * 10
        return float(np.mean(a ** 2) + np.mean(b ** 2)) * 1e4 + pen

    x = np.zeros(7 + 20)
    th0 = np.zeros((5, 4)); th0[1:, :3] = 0.3; th0[0, :3] = 0.15
    x[7:] = th0.ravel()
    b_glob = [(-0.5, 0.5)] * 3 + [(-0.04, 0.04)] * 3 + [(np.log(0.8), np.log(1.25))]
    b_fing = []
    for f in range(5):
        b_fing += [(-0.3, 1.8)] * 3 + [(-0.45, 0.45)]
    e0 = energy(x)
    r = minimize(lambda g: energy(np.r_[g, x[7:]]), x[:7], method='Powell', bounds=b_glob, options=dict(maxfev=1500, xtol=1e-3))
    x[:7] = r.x
    for rnd in range(3):
        r = minimize(energy, x, method='Powell', bounds=b_glob + b_fing, options=dict(maxfev=5000, xtol=1e-3))
        x = r.x
    # relaxed scan hands are often curled further than the first fit finds: try each finger more
    # curled and keep whatever fits better
    for c in (0.7, 1.1):
        for f in range(1, 5):
            y = x.copy(); y[7 + f * 4: 7 + f * 4 + 3] = c
            r = minimize(lambda g: energy(np.r_[y[:7 + f * 4], g, y[7 + f * 4 + 4:]]), y[7 + f * 4: 7 + f * 4 + 4],
                         method='Powell', bounds=b_fing[f * 4: f * 4 + 4], options=dict(maxfev=1500, xtol=1e-3))
            y[7 + f * 4: 7 + f * 4 + 4] = r.x
            if energy(y) < energy(x) - 1e-3: x = y
    r = minimize(energy, x, method='Powell', bounds=b_glob + b_fing, options=dict(maxfev=5000, xtol=1e-3))
    x = r.x
    print(d['side'], 'fit energy %.3f -> %.3f' % (e0, energy(x)), 'scale %.3f' % np.exp(x[6]), flush=True)
    print('  curls', np.round(x[7:].reshape(5, 4), 2).tolist(), flush=True)
    return x


def fix_finger_texture(sc):
    """Where the scan's fingers touched each other or the shorts, the bake caught kit white or a dark
    gap; opened up, those show. Repaint such texels on the fingers with the hand's own skin colour."""
    from PIL import Image, ImageDraw, ImageFilter
    path = f'{DIR}/body-{KEY}-albedo.png'
    im = Image.open(path).convert('RGB'); A = np.asarray(im).copy(); Hh, Ww = A.shape[:2]
    names = [f'{s}Hand{F}{k}' for s in SIDES for F in FING for k in (1, 2, 3)]
    Wf = weights(sc, names).sum(1)
    uv = sc.data.uv_layers.active.data
    mask = Image.new('L', (Ww, Hh), 0); dr = ImageDraw.Draw(mask)
    for p in sc.data.polygons:
        if min(Wf[v] for v in p.vertices) < 0.25: continue
        dr.polygon([(uv[li].uv[0] * Ww, (1 - uv[li].uv[1]) * Hh) for li in p.loop_indices], fill=255)
    M = np.asarray(mask.filter(ImageFilter.MaxFilter(3))) > 0
    px = A[M].astype(np.float32) / 255
    mx, mn = px.max(1), px.min(1)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    skin = px[sat > 0.18]
    if len(skin) < 50: return
    med = np.median(skin, 0); vmed = med.max()
    bad = ((sat < 0.2) & (mx > vmed * 1.4)) | (mx < vmed * 0.45)
    print('finger texels', int(M.sum()), 'repainted', int(bad.sum()), 'skin', np.round(med * 255).tolist(), flush=True)
    if not bad.any(): return
    # skin tone with the shading of the surrounding texels
    soft = np.asarray(im.filter(ImageFilter.GaussianBlur(6))).astype(np.float32) / 255
    sv = soft[M][bad]
    gain = np.clip(sv.max(1) / max(vmed, 1e-3), 0.75, 1.1)[:, None]
    out = A[M]; out[bad] = np.clip(med[None] * gain * 255, 0, 255).astype(np.uint8)
    A[M] = out
    Image.fromarray(A).save(path)
    for img in bpy.data.images:
        if img.filepath and os.path.basename(bpy.path.abspath(img.filepath)) == os.path.basename(path): img.reload()


# ---------------------------------------------------------------- main
def main():
    donors = donor_hands()
    bpy.ops.wm.open_mainfile(filepath=f'{DIR}/body-{KEY}.blend')
    sc = bpy.data.objects['char1']; arm = bpy.data.objects['Armature']
    AM = np.array(arm.matrix_world); AMi = np.linalg.inv(AM)
    SP = world_verts(sc)
    fits = {}
    for side in SIDES:
        d = donors[side]; d['side'] = side
        names = bone_names(side)
        Wh = weights(sc, [f'{side}Hand'])[:, 0]
        hb = arm.data.bones[f'{side}Hand']
        wrist = AM[:3, :3] @ np.array(hb.head_local) + AM[:3, 3]
        M3s = AM[:3, :3] @ np.array(hb.matrix_local)[:3, :3]
        # rotation taking the donor's hand frame onto the scan's (scale is fitted)
        U, _, Vt = np.linalg.svd(M3s @ d['M3'].T); d['R0'] = U @ Vt
        d['wrist_s'] = wrist
        sidx = np.where(Wh > 0.35)[0]
        S = SP[sidx]
        print(side, 'scan hand verts', len(sidx), flush=True)
        x = fit_hand(d, S)
        th = x[7:].reshape(5, 4)
        Q, joints = pose_hand(d, th)
        sim = similarity(x, d, wrist)
        Qw = sim(Q)
        jw = {k: sim(v[None])[0] for k, v in joints.items()}
        # the straight (open) hand's directions, in the scan's frame
        Qs, js = pose_hand(d, np.zeros((5, 4)))
        jsw = {k: sim(v[None])[0] for k, v in js.items()}
        fits[side] = dict(Qw=Qw, jw=jw, jsw=jsw, sidx=np.where(Wh > 0.0)[0], Wh=Wh)

    # ---- finger bones onto the fitted joints
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    for side in SIDES:
        jw = fits[side]['jw']
        for F in FING:
            for k in range(3):
                b = eb[f'{side}Hand{F}{k + 1}']
                b.use_connect = False
                b.head = Vector((AMi[:3, :3] @ jw[(F, k)] + AMi[:3, 3]).tolist())
                b.tail = Vector((AMi[:3, :3] @ jw[(F, k + 1)] + AMi[:3, 3]).tolist())
    bpy.ops.object.mode_set(mode='OBJECT')

    # ---- finger weights from the posed donor hand
    for side in SIDES:
        f = fits[side]; d = donors[side]
        names = bone_names(side)
        frac = d['W'] / np.maximum(d['W'].sum(1, keepdims=True), 1e-9)
        tree = cKDTree(f['Qw'])
        idx = f['sidx']
        dist, nn = tree.query(SP[idx], k=4)
        wgt = 1 / np.maximum(dist, 1e-4) ** 2; wgt /= wgt.sum(1, keepdims=True)
        F_ = np.einsum('ik,ikj->ij', wgt, frac[nn])
        groups = [sc.vertex_groups.get(n) or sc.vertex_groups.new(name=n) for n in names]
        for vi, row, wh in zip(idx, F_, f['Wh'][idx]):
            for g, fr in zip(groups, row):
                if fr * wh > 1e-3: g.add([int(vi)], float(fr * wh), 'REPLACE')
                else: g.remove([int(vi)])
    bpy.ops.object.select_all(action='DESELECT'); sc.select_set(True)
    bpy.context.view_layer.objects.active = sc
    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    for side in SIDES:
        for n in bone_names(side)[1:]:
            sc.vertex_groups.active_index = sc.vertex_groups[n].index
            bpy.ops.object.vertex_group_smooth(group_select_mode='ACTIVE', factor=0.4, repeat=1)
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    fix_finger_texture(sc)

    # ---- straighten the fingers most of the way and make that the bind pose
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE')
    def aim(bn, dvec):
        pb = arm.pose.bones[bn]; bpy.context.view_layer.update()
        M = pb.matrix.copy(); cur = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
        q = cur.rotation_difference(Vector(dvec.tolist()).normalized()); loc = M.translation.copy()
        N = q.to_matrix().to_4x4() @ M; N.translation = loc; pb.matrix = N
    for side in SIDES:
        f = fits[side]
        for F in FING:
            for k in range(3):
                bn = f'{side}Hand{F}{k + 1}'
                bpy.context.view_layer.update()
                pb = arm.pose.bones[bn]
                cur = np.array((pb.matrix.to_3x3() @ Vector((0, 1, 0))).normalized())
                cur = AMi[:3, :3] @ (AM[:3, :3] @ cur)
                want = unit(AMi[:3, :3] @ (f['jsw'][(F, k + 1)] - f['jsw'][(F, k)]))
                # slerp the bone's direction towards the open hand's
                ang = np.arccos(np.clip(cur @ want, -1, 1))
                if ang < 1e-4: continue
                ax = unit(np.cross(cur, want))
                aim(bn, rot(ax, ang * STRAIGHT) @ cur)
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.objects.active = sc
    bpy.ops.object.modifier_apply(modifier=sc.modifiers[0].name)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE'); bpy.ops.pose.armature_apply(selected=False); bpy.ops.object.mode_set(mode='OBJECT')
    mo = sc.modifiers.new('arm', 'ARMATURE'); mo.object = arm

    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); sc.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f'{DIR}/body-{KEY}-raw.glb', export_format='GLB', use_selection=True, export_yup=True,
                              export_materials='EXPORT', export_image_format='JPEG', export_jpeg_quality=88, export_normals=True,
                              export_skins=True, export_animations=False, export_def_bones=False, export_tangents=False)
    bpy.ops.wm.save_as_mainfile(filepath=f'{DIR}/body-{KEY}.blend')
    print('fingers rigged', KEY, flush=True)


if __name__ == '__main__':
    main()
