# 28 Dec 2026: player bodies from Philip's ChatGPT reference sheets (front, back, both sides,
# plain white kit) turned into 3D by Higgsfield (Hunyuan 3D v3.1 multiview), then rigged here on
# the Elevens skeleton with finger bones:
#   1. build the MakeHuman body for the same key (make_bodies.build) as a donor of skeleton + weights,
#   2. import the scan, face it down -y, scale it to 1.80 m, decimate it for the game,
#   3. pull the donor's surface onto the scan (nearest points, heavily smoothed, a dozen rounds),
#   4. move every joint by the displacement of the donor surface around it,
#   5. copy the weights onto the scan (nearest face, interpolated), smooth and limit them to 4,
#   6. turn the arms into the Elevens A-pose and make that the rest pose,
#   7. the white kit in the scan's own texture becomes the kit mask (R shirt, G sleeves, B shorts,
#      A socks) so the game multiplies the club colours over the real folds and seams.
#
# Run:  /home/user/bpyenv/bin/python tools/players/rig_scans.py --scan s.glb --key b --out /tmp/scans
#           [--hems waist,shorts,socks,boots]  (metres at 1.80 m, read off the sheet)
# Then: node tools/players/finish_bodies.mjs /tmp/scans b
import os, sys
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_bodies as mb   # noqa: E402

def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

SCAN = arg('--scan'); KEY = arg('--key', 'a'); OUT = arg('--out', '/tmp/scans')
WAIST, SHORTS_HEM, SOCK_TOP, BOOT_TOP = [float(v) for v in arg('--hems', '0.91,0.63,0.49,0.12').split(',')]
TRIS = int(arg('--tris', '22000'))
SLEEVE_END = float(arg('--sleeve', '0.62'))   # sleeve hem as a fraction of the upper arm, shoulder -> elbow
TEX = int(arg('--tex', '2048'))
MASK = 1024
HEIGHT = 1.80


def mesh_np(ob):
    return np.array([v.co[:] for v in ob.data.vertices])


def set_np(ob, P):
    for v, p in zip(ob.data.vertices, P): v.co = Vector(p)
    ob.data.update()


def import_scan():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=SCAN)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    for o in meshes:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    for o in new:
        if o.type != 'MESH': bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1: bpy.ops.object.join()
    sc = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    sc.name = 'scan'
    # glTF splits vertices along UV seams: weld them so the surface is one piece again
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.object.mode_set(mode='OBJECT')
    drop_crumbs(sc)
    P = mesh_np(sc)
    ext = P.max(0) - P.min(0)
    if ext[1] > ext[2] * 1.2:    # y up: lay it the Blender way (z up)
        P = np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1)
    ext = P.max(0) - P.min(0)
    if ext[1] > ext[0]:          # arms spread along y (Tripo faces +-x): turn it a quarter round
        P = np.stack([P[:, 1], -P[:, 0], P[:, 2]], 1)
    H = P[:, 2].max() - P[:, 2].min()
    P = (P - [0, 0, P[:, 2].min()]) * (HEIGHT / H)
    # toes point forward: the feet's centre lies in front of the ankles. Forward must be -y.
    feet = P[P[:, 2] < 0.03]; ank = P[(P[:, 2] > 0.09) & (P[:, 2] < 0.13)]
    if feet[:, 1].mean() - ank[:, 1].mean() > 0:
        P[:, 0] *= -1; P[:, 1] *= -1
    P[:, 0] -= (P[:, 0].max() + P[:, 0].min()) / 2
    set_np(sc, P)
    return sc


def drop_crumbs(sc):
    """Stray floating bits (a tuft of hair hovering behind the head): parts under 5% of the mesh."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(sc.data); bm.verts.ensure_lookup_table()
    seen = np.zeros(len(bm.verts), bool); parts = []
    for v in bm.verts:
        if seen[v.index]: continue
        stack = [v]; seen[v.index] = True; part = []
        while stack:
            u = stack.pop(); part.append(u)
            for e in u.link_edges:
                w = e.other_vert(u)
                if not seen[w.index]: seen[w.index] = True; stack.append(w)
        parts.append(part)
    small = [u for p in parts if len(p) < 0.05 * len(bm.verts) for u in p]
    if small: bmesh.ops.delete(bm, geom=small, context='VERTS')
    bm.to_mesh(sc.data); bm.free()
    print('parts', len(parts), 'dropped verts', len(small), flush=True)


def decimate(sc):
    n = len(sc.data.polygons)
    tris = sum(len(p.vertices) - 2 for p in sc.data.polygons)
    vg = sc.vertex_groups.new(name='_dec')
    for v in sc.data.vertices:
        x, y, z = v.co
        protect = z > 1.5 or (abs(x) > 0.2 and z < 1.08 and z > 0.7)
        vg.add([v.index], 0.12 if protect else 1.0, 'REPLACE')
    md = sc.modifiers.new('dec', 'DECIMATE'); md.ratio = min(1.0, TRIS / tris); md.vertex_group = '_dec'; md.vertex_group_factor = 1.0
    bpy.context.view_layer.objects.active = sc
    bpy.ops.object.modifier_apply(modifier='dec')
    sc.vertex_groups.remove(sc.vertex_groups['_dec'])
    print('scan', n, 'faces ->', len(sc.data.polygons), flush=True)


def unwrap(sc):
    """Fresh UVs for the game mesh (decimating tears the scan's own charts). The head and hands
    get four times their share of the texture, for the face, hair and fingers."""
    import bmesh
    bpy.context.view_layer.objects.active = sc
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.002, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bm = bmesh.from_edit_mesh(sc.data); uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:
        c = f.calc_center_median()
        if c.z > 1.5 or (abs(c.x) > 0.2 and 0.7 < c.z < 1.08):
            for l in f.loops: l[uvl].uv *= 2.0
    bmesh.update_edit_mesh(sc.data)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, margin=0.003)
    bpy.ops.object.mode_set(mode='OBJECT')


def bake(hi, lo):
    """Colour and tangent-space normals from the full scan onto the game mesh."""
    scn = bpy.context.scene
    scn.render.engine = 'CYCLES'; scn.cycles.device = 'CPU'; scn.cycles.samples = 1
    imgs = {}
    for kind in ('albedo', 'normal'):
        im = bpy.data.images.new(f'bake-{kind}', TEX, TEX, alpha=False, float_buffer=False)
        if kind == 'normal': im.colorspace_settings.name = 'Non-Color'
        imgs[kind] = im
    mt = bpy.data.materials.new('bake'); mt.use_nodes = True
    tn = mt.node_tree.nodes.new('ShaderNodeTexImage'); mt.node_tree.nodes.active = tn
    lo.data.materials.clear(); lo.data.materials.append(mt)
    bpy.ops.object.select_all(action='DESELECT'); hi.select_set(True); lo.select_set(True)
    bpy.context.view_layer.objects.active = lo
    bk = scn.render.bake
    bk.use_selected_to_active = True; bk.cage_extrusion = 0.012; bk.max_ray_distance = 0.04; bk.margin = 8
    tn.image = imgs['albedo']
    bk.use_pass_direct = False; bk.use_pass_indirect = False; bk.use_pass_color = True
    bpy.ops.object.bake(type='DIFFUSE')
    tn.image = imgs['normal']
    bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT')
    for kind, im in imgs.items():
        im.filepath_raw = f'{OUT}/body-{KEY}-{kind}.png'; im.file_format = 'PNG'; im.save()
    print('baked', flush=True)


def adjacency(ob):
    import scipy.sparse as sp
    e = np.array([ed.vertices[:] for ed in ob.data.edges])
    n = len(ob.data.vertices)
    A = sp.coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    deg = np.asarray(A.sum(1)).ravel(); deg[deg == 0] = 1
    return sp.diags(1 / deg) @ A


def fit(ref, sc):
    """Pull the donor surface onto the scan; returns the donor's original and fitted positions."""
    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(sc, deps)
    A = adjacency(ref)
    P0 = mesh_np(ref); P = P0.copy()
    # match the torso depth first (the scan's centre front-to-back is arbitrary)
    band = lambda Q: Q[(Q[:, 2] > 1.0) & (Q[:, 2] < 1.3) & (np.abs(Q[:, 0]) < 0.12)]
    S = mesh_np(sc)
    dy = band(S)[:, 1].mean() - band(P0)[:, 1].mean()
    S[:, 1] -= dy; set_np(sc, S)
    bvh = BVHTree.FromObject(sc, bpy.context.evaluated_depsgraph_get())
    for it, (iters, step) in enumerate([(60, 0.5)] * 4 + [(25, 0.5)] * 4 + [(8, 0.6)] * 4 + [(3, 0.7)] * 2):
        D = np.zeros_like(P)
        for i, p in enumerate(P):
            hit = bvh.find_nearest(Vector(p))
            if hit[0] is not None: D[i] = np.array(hit[0]) - p
        ln = np.linalg.norm(D, axis=1, keepdims=True)
        D *= np.minimum(1, 0.06 / np.maximum(ln, 1e-9))      # no long jumps onto other limbs
        for _ in range(iters): D = 0.5 * D + 0.5 * (A @ D)
        P += step * D
        print('fit', it, 'mean gap %.4f' % float(ln.mean()), flush=True)
    return P0, P


def move_joints(arm, ref, P0, P):
    D = P - P0
    kd = KDTree(len(P0))
    for i, p in enumerate(P0): kd.insert(Vector(p), i)
    kd.balance()
    names = [g.name for g in ref.vertex_groups]
    W = np.zeros((len(P0), len(names)), np.float32)
    for v in ref.data.vertices:
        for g in v.groups: W[v.index, g.group] = g.weight
    col = {n: i for i, n in enumerate(names)}
    def shift(J, bones):
        ids = [col[b] for b in bones if b in col]
        hits = kd.find_range(Vector(J), 0.10)
        acc = np.zeros(3); wsum = 0.0
        for _, i, d in hits:
            w = np.exp(-(d / 0.045) ** 2) * (W[i, ids].sum() if ids else 1.0)
            acc += w * D[i]; wsum += w
        if wsum < 1e-6:
            _, i, _ = kd.find(Vector(J)); return np.array(J) + D[i]
        return np.array(J) + acc / wsum
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    owner = lambda b: b if b.use_deform else (b.parent or b)
    heads, tails = {}, {}
    for b in eb:
        o = owner(b)
        heads[b.name] = shift(b.head[:], [o.name] + ([o.parent.name] if o.parent else []))
        kids = [c.name for c in o.children if c.use_deform]
        tails[b.name] = shift(b.tail[:], [o.name] + kids)
    for b in eb:
        b.head = Vector(heads[b.name]); b.tail = Vector(tails[b.name])
    for b in eb:   # keep joints shared: a child that started at its parent's tail stays there
        if b.parent and b.use_connect: b.parent.tail = b.head
    bpy.ops.object.mode_set(mode='OBJECT')


def transfer_weights(ref, sc, arm):
    for g in ref.vertex_groups: sc.vertex_groups.new(name=g.name)
    md = sc.modifiers.new('dt', 'DATA_TRANSFER'); md.object = ref
    md.use_vert_data = True; md.data_types_verts = {'VGROUP_WEIGHTS'}; md.vert_mapping = 'POLYINTERP_NEAREST'
    md.layers_vgroup_select_src = 'ALL'; md.layers_vgroup_select_dst = 'NAME'
    bpy.context.view_layer.objects.active = sc
    bpy.ops.object.modifier_apply(modifier='dt')
    # The scan's fingers are modelled relaxed and sit closer together than the donor's, so the
    # finger bones would shear them: fold every finger's weight into its hand (the scan keeps its
    # own natural hand shape; the finger bones stay in the skeleton for the game's hand poses).
    fingers = [g for g in sc.vertex_groups if any(f in g.name for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky'))]
    hand = {s_: sc.vertex_groups[f'{s_}Hand'] for s_ in ('Left', 'Right')}
    fidx = {g.index: hand['Left' if g.name.startswith('Left') else 'Right'] for g in fingers}
    for v in sc.data.vertices:
        add = {}
        for e in v.groups:
            if e.group in fidx: add[fidx[e.group].name] = add.get(fidx[e.group].name, 0) + e.weight
        for nm, w in add.items():
            g = sc.vertex_groups[nm]
            try: cur = g.weight(v.index)
            except RuntimeError: cur = 0.0
            g.add([v.index], cur + w, 'REPLACE')
    for g in fingers: g.remove([v.index for v in sc.data.vertices])
    bpy.ops.object.select_all(action='DESELECT'); sc.select_set(True)
    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    bpy.ops.object.vertex_group_smooth(group_select_mode='ALL', factor=0.5, repeat=2)
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    sc.parent = arm
    mo = sc.modifiers.new('arm', 'ARMATURE'); mo.object = arm


def a_pose(arm, sc):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE')
    def aim(bn, d):
        pb = arm.pose.bones[bn]; bpy.context.view_layer.update()
        M = pb.matrix.copy(); cur = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
        q = cur.rotation_difference(d.normalized()); loc = M.translation.copy()
        N = q.to_matrix().to_4x4() @ M; N.translation = loc; pb.matrix = N
    for S_, sx in (('Left', 1), ('Right', -1)):
        aim(f'{S_}Arm', mb.g2b((mb.ARM_DIR[0] * sx, mb.ARM_DIR[1], mb.ARM_DIR[2])))
        aim(f'{S_}ForeArm', mb.g2b((mb.FORE_DIR[0] * sx, mb.FORE_DIR[1], mb.FORE_DIR[2])))
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.objects.active = sc
    bpy.ops.object.modifier_apply(modifier='arm')
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE'); bpy.ops.pose.armature_apply(selected=False); bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    top = mesh_np(sc)[:, 2].max()
    he = eb['head_end']; he.head = Vector((eb['Head'].head.x, eb['Head'].head.y, top)); he.tail = he.head + Vector((0, 0, 0.05))
    bpy.ops.object.mode_set(mode='OBJECT')
    mo = sc.modifiers.new('arm', 'ARMATURE'); mo.object = arm


def scan_image(sc):
    for m in sc.data.materials:
        if m and m.use_nodes:
            for n in m.node_tree.nodes:
                if n.type == 'TEX_IMAGE' and n.image: return n.image
    raise RuntimeError('scan has no texture')


def raster_pos(ob, R):
    me = ob.data; me.calc_loop_triangles()
    co = mesh_np(ob); uv = me.uv_layers.active.data
    pos = np.zeros((R, R, 3), np.float32); fill = np.zeros((R, R), bool)
    for t in me.loop_triangles:
        vi = list(t.vertices)
        U = np.array([uv[l].uv[:] for l in t.loops]) * R
        U[:, 1] = R - U[:, 1]
        x0, y0 = np.floor(U.min(0)).astype(int); x1, y1 = np.ceil(U.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, R - 1), min(y1, R - 1)
        if x1 < x0 or y1 < y0: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = U
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12: continue
        w0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / den
        w1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / den
        w2 = 1 - w0 - w1
        m = (w0 >= -0.01) & (w1 >= -0.01) & (w2 >= -0.01)
        if not m.any(): continue
        Wt = np.stack([w0[m], w1[m], w2[m]], 1)
        yy, xx = (ys[m] - 0.5).astype(int), (xs[m] - 0.5).astype(int)
        pos[yy, xx] = Wt @ co[vi]; fill[yy, xx] = True
    return pos, fill


def kit_mask(sc, arm, alb):
    """R shirt, G sleeves, B shorts, A socks. Decided per face of the game mesh (the scan's white
    cloth by colour, split by where it sits), smoothed over neighbouring faces, then drawn into
    the texture face by face so every chart is clean, with no speckles or cracks."""
    import bmesh
    from PIL import Image, ImageDraw
    from scipy import ndimage
    me = sc.data; uvl = me.uv_layers.active.data
    H_, W_ = alb.shape[:2]
    a = alb.astype(np.float32) / 255
    bones = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in arm.data.bones}
    neck_z = bones['neck'][0][2]
    hands = []
    for S_ in ('Left', 'Right'):
        w, e = bones[f'{S_}Hand'][0], bones[f'{S_}ForeArm'][0]
        hands.append((w, (w - e) / np.linalg.norm(w - e)))
    def seg_d(p, a_, b_):
        ab = b_ - a_; t = np.clip(((p - a_) @ ab) / (ab @ ab), 0, 1)
        return np.linalg.norm(p - (a_ + t * ab)), t
    nf = len(me.polygons)
    cat = np.zeros(nf, np.int8)
    co = np.array([v.co[:] for v in me.vertices])
    rng = np.random.default_rng(1)
    for f in me.polygons:
        c = co[list(f.vertices)].mean(0)
        x, y, z = c
        if z < BOOT_TOP or z > neck_z + 0.08: continue
        # above the neck joint only the shoulder tops are shirt; the neck itself is skin
        nk = bones['neck'][0]
        if z > neck_z + 0.01 and np.hypot(x - nk[0], y - nk[1]) < 0.085: continue
        if any(((c - w) @ d) > -0.06 and np.linalg.norm(c - w) < 0.3 for w, d in hands): continue
        U = np.array([uvl[l].uv[:] for l in f.loop_indices])
        ws = rng.dirichlet(np.ones(len(U)), 6); ws = np.vstack([ws, np.full(len(U), 1 / len(U))])
        pts = ws @ U
        px = a[np.clip(((1 - pts[:, 1]) * H_).astype(int), 0, H_ - 1), np.clip((pts[:, 0] * W_).astype(int), 0, W_ - 1)]
        mx, mn = px.max(1), px.min(1); sat = (mx - mn) / np.maximum(mx, 1e-3); lum = px @ np.array([0.299, 0.587, 0.114])
        if np.median(sat) > 0.2 or np.median(lum) < 0.12: continue
        arm_d, arm_t = min(seg_d(c, bones[f'{S_}Arm'][0], bones[f'{S_}ForeArm'][0]) for S_ in ('Left', 'Right'))
        spine_d = seg_d(c, np.array([0, bones['Hips'][0][1], 0.9]), np.array([0, bones['neck'][0][1], neck_z]))[0]
        if arm_d < spine_d * 0.8 and abs(x) > 0.14 and z > WAIST:
            # short sleeves end part way down the upper arm: below that pale skin is still skin
            if arm_t < SLEEVE_END: cat[f.index] = 2
        elif z >= WAIST: cat[f.index] = 1
        elif z >= SHORTS_HEM - 0.04: cat[f.index] = 3
        elif z < SOCK_TOP + 0.04: cat[f.index] = 4
    # majority vote among edge neighbours, twice: no lone faces of the wrong colour
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    nb = [[g.index for e in f.edges for g in e.link_faces if g.index != f.index] for f in bm.faces]
    bm.free()
    for _ in range(3):
        new = cat.copy()
        for i, ns in enumerate(nb):
            if not ns: continue
            vals = np.bincount(cat[ns], minlength=5)
            best = int(vals.argmax())
            if vals[best] > len(ns) / 2 and best != cat[i]: new[i] = best
        cat = new
    out = np.zeros((MASK, MASK, 4), np.uint8)
    layers = [Image.new('L', (MASK, MASK), 0) for _ in range(4)]
    draws = [ImageDraw.Draw(l) for l in layers]
    for f in me.polygons:
        k = cat[f.index]
        if not k: continue
        U = [(uvl[l].uv[0] * MASK, (1 - uvl[l].uv[1]) * MASK) for l in f.loop_indices]
        draws[k - 1].polygon(U, fill=255, outline=255)
    for c in range(4): out[..., c] = np.asarray(layers[c])
    used = out.max(2) > 0
    # bleed into the gutters so filtering at chart edges keeps the colour
    for c in range(4):
        grown = ndimage.binary_dilation(out[..., c] > 0, iterations=3) & ~used
        out[..., c][grown] = 255
    print('kit faces', np.bincount(cat, minlength=5).tolist(), flush=True)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    from PIL import Image
    arm, ref, lm = mb.build(KEY, mb.BODIES[KEY])
    # the donor's eyeballs sit inside its head; they must not hand weights to the scan's face
    catv = np.array([a.value for a in ref.data.attributes['cat'].data])
    import bmesh
    bm = bmesh.new(); bm.from_mesh(ref.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(catv == 7)[0]], context='VERTS')
    bm.to_mesh(ref.data); bm.free()
    ref.modifiers.remove(ref.modifiers['arm']); ref.parent = None
    hi = import_scan()
    sc = hi.copy(); sc.data = hi.data.copy(); bpy.context.scene.collection.objects.link(sc); sc.name = 'scan-lo'
    decimate(sc)
    # (the welded scan keeps its own UV charts through decimation)
    bake(hi, sc)
    bpy.data.objects.remove(hi)
    P0, P = fit(ref, sc)
    move_joints(arm, ref, P0, P)
    set_np(ref, P)
    transfer_weights(ref, sc, arm)
    bpy.data.objects.remove(ref)
    a_pose(arm, sc)
    alb = np.asarray(Image.open(f'{OUT}/body-{KEY}-albedo.png').convert('RGB'))
    Image.fromarray(kit_mask(sc, arm, alb), 'RGBA').save(f'{OUT}/body-{KEY}-kit.png')
    tex = bpy.data.images.load(f'{OUT}/body-{KEY}-albedo.png')
    nim = bpy.data.images.load(f'{OUT}/body-{KEY}-normal.png'); nim.colorspace_settings.name = 'Non-Color'
    mt = bpy.data.materials.new('Material_0'); mt.use_nodes = True
    bs = mt.node_tree.nodes['Principled BSDF']; tn = mt.node_tree.nodes.new('ShaderNodeTexImage'); tn.image = tex
    mt.node_tree.links.new(tn.outputs['Color'], bs.inputs['Base Color'])
    nt = mt.node_tree.nodes.new('ShaderNodeTexImage'); nt.image = nim
    nm = mt.node_tree.nodes.new('ShaderNodeNormalMap')
    mt.node_tree.links.new(nt.outputs['Color'], nm.inputs['Color']); mt.node_tree.links.new(nm.outputs['Normal'], bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value = 0.8; bs.inputs['Metallic'].default_value = 0.0
    sc.data.materials.clear(); sc.data.materials.append(mt)
    sc.name = 'char1'
    for p in sc.data.polygons: p.use_smooth = True
    print(KEY, 'tris', sum(len(p.vertices) - 2 for p in sc.data.polygons), flush=True)
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); sc.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/body-{KEY}-raw.glb', export_format='GLB', use_selection=True, export_yup=True,
                              export_materials='EXPORT', export_image_format='JPEG', export_jpeg_quality=88, export_normals=True,
                              export_skins=True, export_animations=False, export_def_bones=False, export_tangents=False)
    bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/body-{KEY}.blend')
    print('built', KEY, flush=True)


if __name__ == '__main__':
    main()
