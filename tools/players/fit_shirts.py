# Pulls the scanned players' shirts in to an athletic fit.
#
# The scans came out with a loose, boxy shirt: wider and deeper at the waist and hem than across
# the chest (about 33-36 cm wide at the hem against 29-31 cm at the chest). The players in the
# reference clip wear fitted shirts that taper from the chest to the waist. This moves only the
# shirt vertices (and the top of the shorts under the hem, so the two meet without a step) towards
# the middle of the body, most at the waist, fading out to nothing at the chest and armpits and to
# a little at the hem. The belly front comes in more than the back. The bind pose and weights are
# unchanged, so the rig, decals and clips carry on as before.
#
# Usage: blender-python fit_shirts.py -- <dir> <keys>   (e.g. /tmp/fit abc)
#   reads <dir>/body-K.blend and <dir>/body-K-kit.png, writes <dir>/body-K.blend and
#   <dir>/body-K-raw.glb; then run finish_bodies.mjs. Run once per blend (it is not idempotent).
import bpy
import sys

import numpy as np
from PIL import Image

TOP = 1.30         # metres: above this the shirt keeps its shape (chest, shoulders, armpits)
FULL = 1.14        # the full taper is reached here and held down to the waist
SIDE = 0.12        # how far the flanks come in at full taper (share of the distance to the middle)
FRONT = 0.17       # the belly front
BACK = 0.11        # the back
HEM_KEEP = 0.35    # share of the taper left at the bottom of the hem


def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def categories(me, kit):
    """Kit part per vertex from the kit mask: 0 bare, 1 shirt, 2 sleeves, 3 shorts, 4 socks."""
    H, W = kit.shape[:2]
    uvl = me.uv_layers.active.data
    votes = np.zeros((len(me.vertices), 5), int)
    for loop in me.loops:
        u, v = uvl[loop.index].uv
        # glTF images are top-down; Blender's v counts from the bottom.
        px = kit[min(H - 1, max(0, int((1 - v) * H))), min(W - 1, max(0, int(u * W)))]
        c = int(np.argmax(px))
        votes[loop.vertex_index, c + 1 if px[c] > 110 else 0] += 1
    return votes.argmax(1)


def fit(sc, kit):
    me = sc.data
    cat = categories(me, kit)
    mw = np.array(sc.matrix_world)
    co = np.array([v.co for v in me.vertices])
    P = co @ mw[:3, :3].T + mw[:3, 3]          # world: x right, y back (-y front), z up
    shirt = cat == 1
    torso = shirt & (P[:, 2] > 0.7) & (P[:, 2] < 1.5) & (np.abs(P[:, 0]) < 0.25)
    hem = np.percentile(P[torso, 2], 1)
    # Middle of the body front to back, per height (the shirt wraps all the way round).
    zs = np.arange(hem - 0.06, TOP + 0.06, 0.01)
    cy = np.array([np.mean([P[torso & (np.abs(P[:, 2] - z) < 0.03), 1].min(), P[torso & (np.abs(P[:, 2] - z) < 0.03), 1].max()])
                   if (torso & (np.abs(P[:, 2] - z) < 0.03)).sum() > 4 else np.nan for z in zs])
    good = ~np.isnan(cy)
    cy = np.interp(zs, zs[good], cy[good])
    z = P[:, 2]
    amt = sm(TOP, FULL, z) * (HEM_KEEP + (1 - HEM_KEEP) * sm(hem, hem + 0.1, z))
    # The shorts' waistband just under the hem comes in with it, fading over 4 cm.
    shorts_top = (cat == 3) & (z > hem - 0.04) & (z < hem + 0.06)
    w = np.where(torso, amt, 0.0)
    w = np.where(shorts_top, HEM_KEEP * sm(hem - 0.04, hem, z), w)
    c = np.interp(z, zs, cy)
    dy = P[:, 1] - c
    ky = np.where(dy < 0, FRONT, BACK)
    Q = P.copy()
    Q[:, 0] = P[:, 0] * (1 - SIDE * w)
    Q[:, 1] = c + dy * (1 - ky * w)
    inv = np.linalg.inv(mw)
    L = Q @ inv[:3, :3].T + inv[:3, 3]
    moved = 0
    for i in np.nonzero(w > 0)[0]:
        me.vertices[i].co = L[i]
        moved += 1
    me.update()
    return moved, hem


def width_report(sc, kit, label):
    me = sc.data
    cat = categories(me, kit)
    mw = np.array(sc.matrix_world)
    P = np.array([v.co for v in me.vertices]) @ mw[:3, :3].T + mw[:3, 3]
    out = []
    for z in (0.94, 1.02, 1.10, 1.18, 1.26, 1.34):
        m = (cat == 1) & (np.abs(P[:, 2] - z) < 0.02) & (np.abs(P[:, 0]) < 0.25)
        if m.sum() > 4:
            out.append(f'{z:.2f}:{np.ptp(P[m, 0]) * 100:.0f}x{np.ptp(P[m, 1]) * 100:.0f}')
    print(label, ' '.join(out), flush=True)


def main():
    args = sys.argv[sys.argv.index('--') + 1:]
    DIR, KEYS = args[0], args[1]
    for KEY in KEYS:
        bpy.ops.wm.open_mainfile(filepath=f'{DIR}/body-{KEY}.blend')
        arm = bpy.data.objects['Armature']; sc = bpy.data.objects['char1']
        kit = np.asarray(Image.open(f'{DIR}/body-{KEY}-kit.png').convert('RGBA'))
        width_report(sc, kit, f'{KEY} before (cm wide x deep)')
        moved, hem = fit(sc, kit)
        width_report(sc, kit, f'{KEY} after ')
        print(KEY, 'moved', moved, 'hem at', round(float(hem), 3), flush=True)
        bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); sc.select_set(True)
        bpy.ops.export_scene.gltf(filepath=f'{DIR}/body-{KEY}-raw.glb', export_format='GLB', use_selection=True, export_yup=True,
                                  export_materials='EXPORT', export_image_format='JPEG', export_jpeg_quality=88, export_normals=True,
                                  export_skins=True, export_animations=False, export_def_bones=False, export_tangents=False)
        bpy.ops.wm.save_as_mainfile(filepath=f'{DIR}/body-{KEY}.blend')


if __name__ == '__main__':
    main()
