# 28 Dec 2026: new player bodies built from the free MakeHuman base mesh (CC0 assets from
# makehumancommunity/mpfb2: base.obj, macro targets, the game_engine rig and weights), so every
# player has real five-finger hands with finger bones and athletic proportions (broader shoulders,
# shorter-looking arms than the old scans). Each body gets:
#   - an athletic shape from the macro targets (race mix, muscle and weight blends, ideal proportions,
#     a V-shaped torso and wider shoulders),
#   - the football kit modelled into the surface (shirt with short sleeves, loose shorts, socks, boots)
#     and a hair cap, painted in a 1024 px albedo with baked ambient occlusion,
#   - eyes, brows and lips painted from the face's own landmarks,
#   - the kit mask the game tints per club (R shirt, G sleeves, B shorts, A socks),
#   - the Elevens skeleton (same bone names as before, in the same A-pose) plus 30 finger bones.
#
# Run:  /home/user/bpyenv/bin/python tools/players/make_bodies.py --out /tmp/bodies [--only a]
# Then: node tools/players/finish_bodies.mjs /tmp/bodies    (cm skeleton, writes public/models/)
# Needs a sparse clone of makehumancommunity/mpfb2 at /tmp/ext/mpfb2 (see NOTES.md).
import sys, os, gzip, json, math
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

MH = os.environ.get('MPFB_DATA', '/tmp/ext/mpfb2/src/mpfb/data')
OUT = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else '/tmp/bodies'
ONLY = sys.argv[sys.argv.index('--only') + 1] if '--only' in sys.argv else None
TEX = 1024
HEIGHT = 1.80

# Elevens bind pose (from the old bodies and every clip's rig): game coords x left, y up, z forward.
ARM_DIR = (0.101, -0.217, -0.015)   # shoulder -> elbow
FORE_DIR = (0.160, -0.195, 0.086)   # elbow -> wrist
def g2b(v): return Vector((v[0], -v[2], v[1]))   # game (y up, +z front) -> Blender (z up, -y front)

# MakeHuman game_engine bone -> Elevens bone
NAMES = {'pelvis': 'Hips', 'spine_01': 'Spine02', 'spine_02': 'Spine01', 'spine_03': 'Spine', 'neck_01': 'neck', 'head': 'Head'}
for s, S_ in (('l', 'Left'), ('r', 'Right')):
    NAMES.update({f'clavicle_{s}': f'{S_}Shoulder', f'upperarm_{s}': f'{S_}Arm', f'lowerarm_{s}': f'{S_}ForeArm', f'hand_{s}': f'{S_}Hand',
                  f'thigh_{s}': f'{S_}UpLeg', f'calf_{s}': f'{S_}Leg', f'foot_{s}': f'{S_}Foot', f'ball_{s}': f'{S_}ToeBase'})
    for f, F in (('thumb', 'Thumb'), ('index', 'Index'), ('middle', 'Middle'), ('ring', 'Ring'), ('pinky', 'Pinky')):
        for k in (1, 2, 3): NAMES[f'{f}_0{k}_{s}'] = f'{S_}Hand{F}{k}'

BODIES = {
    # Light skin, all-round athlete.
    'a': dict(race={'caucasian': 0.85, 'african': 0.05, 'asian': 0.1}, muscle={'average': 0.7, 'max': 0.3}, weight={'average': 0.5, 'min': 0.5},
              extra={'torso/measure-waist-circ-decr': 0.6, 'torso/torso-scale-horiz-decr': 0.55, 'torso/torso-scale-depth-decr': 0.3, 'torso/measure-bust-circ-decr': 0.35, 'torso/measure-shoulder-dist-decr': 0.45, 'head/head-scale-horiz-incr': 0.32, 'head/head-scale-vert-incr': 0.32, 'head/head-scale-depth-incr': 0.32},
              skin=(0.902, 0.706, 0.557), hair=(0.16, 0.10, 0.06), lips=(0.72, 0.42, 0.38)),
    # Dark skin, powerful build.
    'b': dict(race={'african': 0.9, 'caucasian': 0.1}, muscle={'average': 0.55, 'max': 0.45}, weight={'average': 0.6, 'min': 0.4},
              extra={'torso/measure-waist-circ-decr': 0.55, 'torso/torso-scale-horiz-decr': 0.45, 'torso/torso-scale-depth-decr': 0.25, 'torso/measure-bust-circ-decr': 0.25, 'torso/measure-shoulder-dist-decr': 0.35, 'head/head-scale-horiz-incr': 0.3, 'head/head-scale-vert-incr': 0.3, 'head/head-scale-depth-incr': 0.3},
              skin=(0.361, 0.239, 0.165), hair=(0.035, 0.03, 0.028), lips=(0.30, 0.17, 0.14)),
    # Medium skin, lean and quick.
    'c': dict(race={'caucasian': 0.45, 'asian': 0.3, 'african': 0.25}, muscle={'average': 0.7, 'max': 0.3}, weight={'average': 0.35, 'min': 0.65},
              extra={'torso/measure-waist-circ-decr': 0.65, 'torso/torso-scale-horiz-decr': 0.6, 'torso/torso-scale-depth-decr': 0.35, 'torso/measure-bust-circ-decr': 0.35, 'torso/measure-shoulder-dist-decr': 0.5, 'head/head-scale-horiz-incr': 0.32, 'head/head-scale-vert-incr': 0.32, 'head/head-scale-depth-incr': 0.32},
              skin=(0.725, 0.510, 0.345), hair=(0.06, 0.045, 0.035), lips=(0.56, 0.33, 0.28)),
}

# Kit heights in the game's metres (the kit shader in realplayer.ts is tuned to these).
WAIST, SHORTS_HEM, SOCK_TOP, BOOT_TOP = 0.955, 0.615, 0.50, 0.13
SLEEVE_END = 0.52   # fraction of the way from shoulder to elbow
# categories: 0 skin, 1 shirt, 2 sleeve, 3 shorts, 4 socks, 5 boot, 6 hair, 7 eye
CAT_MASK = {1: 0, 2: 1, 3: 2, 4: 3}


def load_obj():
    vs, vt, groups, cur = [], [], {}, None
    for ln in open(MH + '/3dobjs/base.obj'):
        if ln.startswith('v '): vs.append([float(t) for t in ln.split()[1:4]])
        elif ln.startswith('vt '): vt.append([float(t) for t in ln.split()[1:3]])
        elif ln.startswith('g '): cur = ln.split()[1]
        elif ln.startswith('f '):
            p = ln.split()[1:]
            groups.setdefault(cur, []).append(([int(t.split('/')[0]) - 1 for t in p], [int(t.split('/')[1]) - 1 for t in p]))
    return np.array(vs), np.array(vt), groups


def target(vs, path, w):
    if abs(w) < 1e-4: return
    fn = f'{MH}/targets/{path}.target.gz'
    assert os.path.exists(fn), fn
    idx, d = [], []
    with gzip.open(fn, 'rt') as f:
        for ln in f:
            if not ln.strip() or ln[0] == '#': continue
            p = ln.split(); idx.append(int(p[0])); d.append([float(p[1]), float(p[2]), float(p[3])])
    if idx: vs[np.array(idx)] += np.array(d) * w


def morph(spec):
    vs, vt, groups = load_obj()
    for race, rw in spec['race'].items(): target(vs, f'macrodetails/{race}-male-young', rw)
    for m, mw in spec['muscle'].items():
        for wt, ww in spec['weight'].items():
            target(vs, f'macrodetails/universal-male-young-{m}muscle-{wt}weight', mw * ww)
            target(vs, f'macrodetails/proportions/male-young-{m}muscle-{wt}weight-idealproportions', mw * ww)
    for p, w in spec.get('extra', {}).items(): target(vs, p, w)
    return vs, vt, groups


RIG = json.load(open(MH + '/rigs/standard/rig.game_engine.json'))
WTS = json.load(open(MH + '/rigs/standard/weights.game_engine.json'))['weights']


def dominant():
    best = {}
    for b, lst in WTS.items():
        for i, w in lst:
            if w > best.get(i, ('', 0))[1]: best[i] = (b, w)
    return {i: b for i, (b, _) in best.items()}


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def build(key, spec):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vs, vt, groups = morph(spec)
    P = np.stack([vs[:, 0] * 0.1, -vs[:, 2] * 0.1, vs[:, 1] * 0.1], 1)     # Blender metres, facing -y
    body_idx = sorted({i for f, _ in groups['body'] for i in f})
    zb = P[body_idx, 2]
    k = HEIGHT / (zb.max() - zb.min())
    P[:, 2] -= zb.min(); P *= k
    def cube(n):
        idx = sorted({i for f, _ in groups[n] for i in f})
        return P[idx].mean(0)
    P[:, 1] += 0.03 - cube('joint-pelvis')[1]
    P[:, 0] -= P[body_idx, 0].mean()
    dom = dominant()

    # ---- per-vertex category and offset (football kit modelled into the surface)
    n = len(P)
    cat = np.zeros(n, np.int8)
    off = np.zeros(n)
    z = P[:, 2]
    sh = {s: cube(f'joint-{s}-shoulder') for s in 'lr'}; el = {s: cube(f'joint-{s}-elbow') for s in 'lr'}
    eye = {s: cube(f'joint-{s}-eye') for s in 'lr'}
    head_c = cube('joint-head')
    ez = (eye['l'][2] + eye['r'][2]) / 2
    for i in body_idx:
        b = dom.get(i, 'spine_02'); s = b[-1] if b[-2:] in ('_l', '_r') else None
        if b in ('head', 'neck_01'): cat[i] = 0; continue
        if any(b.startswith(h) for h in ('hand_', 'thumb', 'index', 'middle', 'ring', 'pinky', 'lowerarm')): cat[i] = 0; continue
        if b.startswith('upperarm') or b.startswith('clavicle'):
            if b.startswith('clavicle'): cat[i] = 1; continue
            a, e = sh[s], el[s]; t = np.dot(P[i] - a, e - a) / np.dot(e - a, e - a)
            if t < SLEEVE_END: cat[i] = 2; off[i] = 0.005 + 0.008 * max(0, t) / SLEEVE_END
            continue
        if b.startswith('spine') or b == 'pelvis' or b.startswith('thigh'):
            if z[i] >= WAIST and not b.startswith('thigh'):
                cat[i] = 1; off[i] = 0.005 + 0.011 * float(sstep(1.2, WAIST, z[i]))
            elif z[i] >= SHORTS_HEM:
                cat[i] = 3; off[i] = 0.008 + 0.016 * float(sstep(0.86, SHORTS_HEM, z[i]))
            continue
        if b.startswith('calf') or b.startswith('foot') or b.startswith('ball'):
            if z[i] < BOOT_TOP: cat[i] = 5; off[i] = 0.007
            elif z[i] < SOCK_TOP: cat[i] = 4; off[i] = 0.003
            continue
    # Hair cap: the scalp above a hairline that runs from the forehead, over the ears, to the nape.
    hair = np.zeros(n)
    for i in body_idx:
        if dom.get(i) not in ('head', 'neck_01'): continue
        x, y, zz = P[i]
        front = (head_c[1] - y) / 0.09                 # +1 at the forehead, -1 at the back of the head
        hl = ez - 0.075 + 0.142 * float(np.clip((front + 0.7) / 1.25, 0, 1))
        if abs(x) > 0.062 and front > -0.2: hl = max(hl, ez + 0.012)   # above the ears
        w = float(sstep(hl - 0.004, hl + 0.006, zz))
        if w > 0: hair[i] = w; off[i] = 0.007 * w * float(sstep(ez - 0.05, ez + 0.06, zz)) + 0.002 * w
    cat[(hair > 0.5)] = 6
    # A clean crew neck instead of the ragged weight boundary: shirt below a smooth neckline.
    nj = cube('joint-neck')
    for i in body_idx:
        if cat[i] not in (0, 1) or dom.get(i) not in ('neck_01', 'spine_03', 'head', 'clavicle_l', 'clavicle_r'): continue
        x, y, zz = P[i]
        if abs(x) > 0.13 or zz < nj[2] - 0.12 or zz > nj[2] + 0.08: continue
        front = float(np.clip((nj[1] - y) / 0.05, -1, 1))
        line = nj[2] - 0.035 - 0.028 * max(0.0, front) + 0.01 * max(0.0, -front) + 1.6 * x * x
        if zz < line: cat[i] = 1; off[i] = 0.009
        else: cat[i] = 0; off[i] = 0.0
    # Boots: smooth the toes away and keep a flat sole.
    adj = {}
    for f, _ in groups['body']:
        for a_, b_ in zip(f, f[1:] + f[:1]): adj.setdefault(a_, set()).add(b_); adj.setdefault(b_, set()).add(a_)
    bootv = [i for i in body_idx if cat[i] == 5]
    sole = P[bootv, 2].min()
    for _ in range(45):
        newp = {i: P[list(adj[i])].mean(0) for i in bootv if P[i, 2] < 0.09}
        for i, p_ in newp.items(): P[i] = P[i] * 0.3 + p_ * 0.7
    for i in bootv: P[i, 2] = max(P[i, 2], sole)

    # vertex normals of the body surface (for the offsets)
    nrm = np.zeros((n, 3))
    for f, _ in groups['body']:
        a, b_, c = P[f[0]], P[f[1]], P[f[2]]
        fn = np.cross(b_ - a, c - a)
        for i in f: nrm[i] += fn
    ln = np.linalg.norm(nrm, axis=1); ln[ln == 0] = 1; nrm /= ln[:, None]
    Q = P + nrm * off[:, None]

    # ---- mesh: body plus both eyeballs (front-planar UVs in a free corner of the texture)
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    vmap = {}; created = []
    def V(i):
        if i not in vmap: vmap[i] = bm.verts.new(Vector(Q[i])); created.append(i)
        return vmap[i]
    for f, t in groups['body']:
        try: face = bm.faces.new([V(i) for i in f])
        except ValueError: continue
        for l, ti in zip(face.loops, t): l[uvl].uv = vt[ti]
    EYE_BOX = {'l': (0.80, 0.90), 'r': (0.88, 0.90)}
    eye_r = {}
    for s in 'lr':
        idx = sorted({i for f, _ in groups[f'helper-{s}-eye'] for i in f})
        c = P[idx].mean(0); R = float(np.abs(P[idx, 0] - c[0]).max()); eye_r[s] = (c, R)
        cat[idx] = 7; hair[idx] = 0
        u0, v0 = EYE_BOX[s]
        for f, _ in groups[f'helper-{s}-eye']:
            try: face = bm.faces.new([V(i) for i in f])
            except ValueError: continue
            fc = sum((l.vert.co for l in face.loops), Vector()) / len(face.loops)
            for j, l in enumerate(face.loops):
                p = l.vert.co
                if fc.y < c[1] - R * 0.2: l[uvl].uv = (u0 + 0.03 + (p.x - c[0]) / R * 0.028, v0 + 0.03 + (p.z - c[2]) / R * 0.028)
                else: l[uvl].uv = (0.975 + 0.004 * (j == 1), 0.985 + 0.004 * (j == 2))   # back of the eyeball: a dark corner
    bm.normal_update()
    me = bpy.data.meshes.new(f'body-{key}'); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('char1', me); bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons: p.use_smooth = True
    # bmesh indices follow creation order
    vidx = np.array(created, np.int64)
    # per-vertex data kept as attributes for painting after posing
    a_cat = me.attributes.new('cat', 'INT', 'POINT'); a_cat.data.foreach_set('value', cat[vidx].astype(np.int32))
    a_hair = me.attributes.new('hair', 'FLOAT', 'POINT'); a_hair.data.foreach_set('value', hair[vidx].astype(np.float32))
    a_src = me.attributes.new('src', 'INT', 'POINT'); a_src.data.foreach_set('value', vidx.astype(np.int32))

    # ---- skeleton: the game_engine rig from the joint cubes, renamed to the Elevens bones
    rev = {int(i): j for j, i in enumerate(vidx)}
    for bn, lst in WTS.items():
        if bn == 'Root': continue
        vg = ob.vertex_groups.new(name=NAMES[bn])
        for i, w in lst:
            if i in rev: vg.add([rev[i]], w, 'REPLACE')
    ad = bpy.data.armatures.new('Armature'); arm = bpy.data.objects.new('Armature', ad); bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT')
    for bn, d in RIG.items():
        if bn == 'Root': continue
        eb = ad.edit_bones.new(NAMES[bn]); eb.head = Vector(cube(d['head']['cube_name'])); eb.tail = Vector(cube(d['tail']['cube_name'])) if d['tail']['strategy'] == 'CUBE' else eb.head + Vector((0, 0, 0.05))
        if (eb.tail - eb.head).length < 1e-3: eb.tail = eb.head + Vector((0, 0, 0.05))
        eb.roll = d.get('roll', 0.0)
    for bn, d in RIG.items():
        if bn == 'Root' or not d.get('parent') or d['parent'] == 'Root': continue
        ad.edit_bones[NAMES[bn]].parent = ad.edit_bones[NAMES[d['parent']]]
    bpy.ops.object.mode_set(mode='OBJECT')
    ob.parent = arm; mo = ob.modifiers.new('arm', 'ARMATURE'); mo.object = arm

    # ---- pose the arms into the Elevens A-pose and make that the rest pose
    bpy.ops.object.mode_set(mode='POSE')
    def aim(bn, d):
        pb = arm.pose.bones[bn]; bpy.context.view_layer.update()
        M = pb.matrix.copy(); cur = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
        q = cur.rotation_difference(d.normalized()); loc = M.translation.copy()
        N = q.to_matrix().to_4x4() @ M; N.translation = loc; pb.matrix = N
    for S_, sx in (('Left', 1), ('Right', -1)):
        aim(f'{S_}Arm', g2b((ARM_DIR[0] * sx, ARM_DIR[1], ARM_DIR[2])))
        aim(f'{S_}ForeArm', g2b((FORE_DIR[0] * sx, FORE_DIR[1], FORE_DIR[2])))
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier='arm')
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE'); bpy.ops.pose.armature_apply(selected=False); bpy.ops.object.mode_set(mode='EDIT')
    # head_end on the crown and headfront a little in front of the head joint (the game reads both)
    hb = ad.edit_bones['Head']
    top = max((ob.data.vertices[j].co.z for j in range(len(ob.data.vertices))))
    he = ad.edit_bones.new('head_end'); he.head = Vector((hb.head.x, hb.head.y, top)); he.tail = he.head + Vector((0, 0, 0.05)); he.parent = hb; he.use_deform = False
    hf = ad.edit_bones.new('headfront'); hf.head = hb.head + Vector((0, -0.034, 0)); hf.tail = hf.head + Vector((0, -0.05, 0)); hf.parent = hb; hf.use_deform = False
    bpy.ops.object.mode_set(mode='OBJECT')
    mo = ob.modifiers.new('arm', 'ARMATURE'); mo.object = arm
    arms = {s_: (np.array(arm.matrix_world @ ad.bones[f'{S_}Arm'].head_local), np.array(arm.matrix_world @ ad.bones[f'{S_}ForeArm'].head_local)) for s_, S_ in (('l', 'Left'), ('r', 'Right'))}
    landmarks = dict(ez=float(ez), eye=eye_r, head=head_c, neck=nj, arms=arms)
    return arm, ob, landmarks


# ---------------------------------------------------------------- painting
def raster(ob):
    """Position map: per texel the bind-pose position, normal, category and hair weight."""
    me = ob.data
    me.calc_loop_triangles()
    co = np.array([v.co[:] for v in me.vertices])
    vn = np.array([v.normal[:] for v in me.vertices])
    catv = np.array([a.value for a in me.attributes['cat'].data])
    hairv = np.array([a.value for a in me.attributes['hair'].data])
    uv = me.uv_layers['UVMap'].data
    pos = np.zeros((TEX, TEX, 3), np.float32); nor = np.zeros((TEX, TEX, 3), np.float32)
    catw = np.zeros((TEX, TEX, 8), np.float32); hw = np.zeros((TEX, TEX), np.float32); fill = np.zeros((TEX, TEX), bool)
    onehot = np.eye(8, dtype=np.float32)[catv]
    for t in me.loop_triangles:
        vi = list(t.vertices)
        U = np.array([uv[l].uv[:] for l in t.loops]) * TEX
        U[:, 1] = TEX - U[:, 1]
        x0, y0 = np.floor(U.min(0)).astype(int); x1, y1 = np.ceil(U.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, TEX - 1), min(y1, TEX - 1)
        if x1 < x0 or y1 < y0: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = U
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-9: continue
        w0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / den
        w1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / den
        w2 = 1 - w0 - w1
        m = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not m.any(): continue
        W = np.stack([w0[m], w1[m], w2[m]], 1)
        yy, xx = (ys[m] - 0.5).astype(int), (xs[m] - 0.5).astype(int)
        pos[yy, xx] = W @ co[vi]; nor[yy, xx] = W @ vn[vi]
        catw[yy, xx] = W @ onehot[vi]; hw[yy, xx] = W @ hairv[vi]; fill[yy, xx] = True
    return pos, nor, catw, hw, fill


def noise3(p, scale, seed=0):
    """cheap value noise from a few sines (smooth enough for skin and cloth variation)"""
    rng = np.random.default_rng(seed)
    out = np.zeros(p.shape[:-1], np.float32)
    for _ in range(4):
        d = rng.normal(size=3); d /= np.linalg.norm(d)
        out += np.sin((p @ d) * scale * rng.uniform(0.7, 1.4) + rng.uniform(0, 6.28))
    return out / 4


def paint(key, spec, ob, lm):
    pos, nor, catw, hw, fill = raster(ob)
    cat = catw.argmax(-1)
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    skin = np.array(spec['skin'], np.float32); hairc = np.array(spec['hair'], np.float32); lips = np.array(spec['lips'], np.float32)
    col = np.ones((TEX, TEX, 3), np.float32) * skin
    # skin: a little warmth on cheeks, nose, ears, knuckles and knees; gentle mottling
    nz = noise3(pos, 90, 1) * 0.5 + noise3(pos, 23, 2) * 0.5
    col *= (1 + 0.05 * nz)[..., None]
    ez = lm['ez']
    face_front = (z > ez - 0.12) & (z < ez + 0.06) & (y < lm['head'][1] - 0.03)
    cheek = face_front & (np.abs(x) > 0.025) & (np.abs(x) < 0.06) & (z < ez - 0.02) & (z > ez - 0.065)
    col[cheek] = col[cheek] * np.array([1.03, 0.95, 0.93])
    # brows: two soft arcs above the eyes; lids and sockets a touch darker; lips
    head = (z > ez - 0.16) & (y < lm['head'][1] + 0.12) & (z < 1.85)
    for s, sx in (('l', 1), ('r', -1)):
        c, R = lm['eye'][s]
        dx = (x - c[0]) * sx
        arc = c[2] + R * 1.25 + 0.006 - 0.22 * (dx / 0.03) ** 2 * 0.03
        brow = head & (y < c[1]) & (dx > -0.018) & (dx < 0.03) & (np.abs(z - arc) < 0.0045 - 0.002 * np.clip(dx / 0.03, 0, 1))
        col[brow] = col[brow] * 0.25 + hairc * 0.75
        d = np.sqrt((x - c[0]) ** 2 + (z - c[2]) ** 2)
        sock = head & (y < c[1] + 0.01) & (d < R * 1.9)
        col[sock] *= (0.86 + 0.14 * np.clip((d[sock] - R * 1.1) / (R * 0.8), 0, 1))[..., None]
    # nose tip and mouth line from the mesh
    me = ob.data
    vco = np.array([v.co[:] for v in me.vertices])
    mid = vco[(np.abs(vco[:, 0]) < 0.01) & (vco[:, 2] > 1.55) & (vco[:, 2] < 1.72)]
    nose = mid[mid[:, 1].argmin()]
    mouth = nose[2] - 0.042
    lipm = head & (y < nose[1] + 0.05) & (np.abs(x) < 0.026 - 600 * (z - mouth) ** 2) & (np.abs(z - mouth) < 0.0095)
    col[lipm] = col[lipm] * 0.45 + lips * 0.55
    line = lipm & (np.abs(z - mouth) < 0.0012) & (np.abs(x) < 0.022)
    col[line] *= 0.55
    # hair: dark, with strands
    hairw = np.clip(hw, 0, 1)
    strands = 0.85 + 0.15 * np.sin(z * 900 + noise3(pos, 40, 3) * 5)
    col = col * (1 - hairw[..., None]) + (hairc * strands[..., None]) * hairw[..., None]
    # kit: near-white cloth the shader tints; boots near-black
    # Clean hems: decide shirt/shorts/skin/socks/boot per texel from its height (the per-vertex
    # categories alone follow the triangles and leave ragged edges).
    legs = np.abs(x) < 0.28
    sb = (catw[..., 1] + catw[..., 3] > 0.5) & legs & (z < 1.2) & (z > 0.75)
    cat = np.where(sb, np.where(z >= WAIST, 1, 3), cat)
    lg = legs & (z > 0.45) & (z < 0.8) & (catw[..., 3] + catw[..., 0] + catw[..., 4] > 0.95)
    cat = np.where(lg, np.where(z >= SHORTS_HEM, 3, np.where(z >= SOCK_TOP, 0, 4)), cat)
    ft = (catw[..., 4] + catw[..., 5] > 0.5) & (z < 0.25)
    cat = np.where(ft, np.where(z < BOOT_TOP, 5, 4), cat)
    for s_ in 'lr':
        a_, e_ = lm['arms'][s_]
        t = ((pos - a_) @ (e_ - a_)) / np.dot(e_ - a_, e_ - a_)
        side = (x > 0.12) if s_ == 'l' else (x < -0.12)
        sl = side & (catw[..., 2] + catw[..., 0] > 0.9) & (t > 0.25) & (t < 0.9) & (z > 1.0)
        cat = np.where(sl, np.where(t < SLEEVE_END, 2, 0), cat)
    nj = lm['neck']
    front = np.clip((nj[1] - y) / 0.05, -1, 1)
    line = nj[2] - 0.035 - 0.028 * np.maximum(0, front) + 0.01 * np.maximum(0, -front) + 1.6 * x * x
    zone = (np.abs(x) < 0.13) & (z > nj[2] - 0.12) & (z < nj[2] + 0.03) & ((cat == 0) | (cat == 1))
    cat = np.where(zone & (z < line), 1, np.where(zone & (z >= line) & (cat == 1), 0, cat))
    col[zone & (cat == 0)] = (np.ones(3) * skin * (1 + 0.05 * nz[..., None]))[zone & (cat == 0)]
    kit = (cat >= 1) & (cat <= 4)
    cloth = 0.88 * (1 + 0.025 * noise3(pos, 60, 4))
    col[kit] = cloth[kit][..., None]
    boot = cat == 5
    col[boot] = np.array([0.06, 0.06, 0.065]) * (1 + 0.3 * (z[boot] < 0.02))[..., None]
    # eyes: sclera, iris, pupil (front-planar UV squares)
    eyecat = cat == 7
    for s in 'lr':
        c, R = lm['eye'][s]
        m = eyecat & (np.abs(x - c[0]) < R * 1.2)
        d = np.sqrt((x - c[0]) ** 2 + (z - c[2]) ** 2) / R
        sc = np.array([0.74, 0.70, 0.66]); ir = np.array([0.16, 0.09, 0.05]) if key != 'a' else np.array([0.20, 0.24, 0.28])
        cc = np.where((d < 0.22)[..., None], np.array([0.02, 0.02, 0.02]), np.where((d < 0.52)[..., None], ir * (0.8 + 0.4 * d / 0.52)[..., None], sc))
        col[m] = cc[m]
    # baked ambient occlusion
    ao = bake_ao(ob)
    if ao is not None:
        col *= (0.55 + 0.45 * ao ** 0.8)[..., None]
    col[~fill] = 0
    # kit mask
    mask = np.zeros((TEX, TEX, 4), np.uint8)
    for c_, ch in CAT_MASK.items(): mask[..., ch][cat == c_] = 255
    mask[~fill] = 0
    col, mask = dilate(col, mask, fill)
    return col, mask


def dilate(col, mask, fill, steps=6):
    col = col.copy(); mask = mask.copy(); f = fill.copy()
    for _ in range(steps):
        acc = np.zeros_like(col); macc = np.zeros(mask.shape, np.float32); cnt = np.zeros(f.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sf = np.roll(f, (dy, dx), (0, 1))
            acc += np.roll(col, (dy, dx), (0, 1)) * sf[..., None]; macc += np.roll(mask, (dy, dx), (0, 1)) * sf[..., None]; cnt += sf
        new = (~f) & (cnt > 0)
        col[new] = acc[new] / cnt[new][..., None]; mask[new] = (macc[new] / cnt[new][..., None]).round().astype(np.uint8); f |= new
    return col, mask


def bake_ao(ob):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.device = 'CPU'
    img = bpy.data.images.new('ao', TEX, TEX, float_buffer=True)
    mt = bpy.data.materials.new('bake'); mt.use_nodes = True
    tn = mt.node_tree.nodes.new('ShaderNodeTexImage'); tn.image = img; mt.node_tree.nodes.active = tn
    ob.data.materials.clear(); ob.data.materials.append(mt)
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    sc.render.bake.margin = 4
    bpy.ops.object.bake(type='AO')
    a = np.array(img.pixels[:], np.float32).reshape(TEX, TEX, 4)[::-1, :, 0]
    return np.clip(a, 0, 1)


def save_png(arr, path, mode):
    from PIL import Image
    Image.fromarray(arr, mode).save(path)


def finish(key, arm, ob, col):
    from PIL import Image
    srgb = np.clip(col, 0, 1)
    Image.fromarray((srgb * 255).round().astype(np.uint8), 'RGB').save(f'{OUT}/body-{key}-albedo.png')
    img = bpy.data.images.load(f'{OUT}/body-{key}-albedo.png')
    mt = bpy.data.materials.new('Material_0'); mt.use_nodes = True
    bs = mt.node_tree.nodes['Principled BSDF']; tn = mt.node_tree.nodes.new('ShaderNodeTexImage'); tn.image = img
    mt.node_tree.links.new(tn.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = 0.8; bs.inputs['Metallic'].default_value = 0.0
    ob.data.materials.clear(); ob.data.materials.append(mt)
    for nm in ('cat', 'hair', 'src'): ob.data.attributes.remove(ob.data.attributes[nm])
    # lighter mesh for 22 players on an Xbox: decimate the body, keep the hands and face denser
    vg = ob.vertex_groups.new(name='_dec')
    hd = {g.index for g in ob.vertex_groups if g.name.startswith(('LeftHand', 'RightHand', 'Head', 'neck'))}
    for v in ob.data.vertices:
        keep = sum(e.weight for e in v.groups if e.group in hd)
        vg.add([v.index], float(np.clip(1 - keep, 0.05, 1)), 'REPLACE')
    md = ob.modifiers.new('dec', 'DECIMATE'); md.ratio = 0.58; md.vertex_group = '_dec'; md.vertex_group_factor = 1.0
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_move_to_index(modifier='dec', index=0)
    bpy.ops.object.modifier_apply(modifier='dec')
    ob.vertex_groups.remove(ob.vertex_groups['_dec'])
    print(key, 'tris', sum(len(p.vertices) - 2 for p in ob.data.polygons), flush=True)
    bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/body-{key}-raw.glb', export_format='GLB', use_selection=True, export_yup=True,
                              export_materials='EXPORT', export_image_format='JPEG', export_jpeg_quality=92, export_normals=True,
                              export_skins=True, export_animations=False, export_def_bones=False, export_tangents=False)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    from PIL import Image
    for key, spec in BODIES.items():
        if ONLY and key not in ONLY: continue
        arm, ob, lm = build(key, spec)
        col, mask = paint(key, spec, ob, lm)
        Image.fromarray(mask, 'RGBA').save(f'{OUT}/body-{key}-kit.png')
        finish(key, arm, ob, col)
        print('built', key, flush=True)
