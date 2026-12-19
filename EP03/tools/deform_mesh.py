#!/usr/bin/env python3
"""deform_mesh.py -- Live2D-style local deformer mesh for task-4.

Reference design: chieri-live2d-main/js/rig.js + js/app.js (Mesh).
Instead of rotating whole cut-out groups, this builds a 1-cell mesh strip over
the *base* pixels around every joint (arm holes / hip line).  Each mesh corner
has soft weights for the four rotation deformers; the inner edge of the strip
(the edge that touches the arm/leg mask) has w=1, the outer edge w=0.  The
runtime (js/deform.js) reads the limb's current CSS rotate/translate and warps
the strip every frame, so the hole edge travels with the limb and the
surrounding cloth stretches instead of opening a gap.

Where the strip may grow is controlled by `caps` (see `build()`): the arms are
capped to the top rows of the sleeve, so the seam sits between the arm TOP and
the shoulder.  The arm side against the clothes is deliberately *not* meshed --
rotating it about the shoulder pivot flung those cells into long streaks.

Data contract (embedded as JSON, one per character):

    { "verts": [[x, y, wArmL, wArmR, wLegL, wLegR], ...],
      "polys": [[vertex index, ...], ...] }

One polygon per same-colour horizontal run, with the top/bottom edges sampled
at every cell boundary.  The static SVG points are the rest positions, so the
page is pixel-identical at 0° even before JS runs.
"""
import numpy as np
from scipy import ndimage


def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def rects_to_grid(rects, w, h, fill=-1):
    g = np.full((h, w), fill, np.int16)
    for x, y, rw, rh, v in rects:
        g[y:y + rh, x:x + rw] = v
    return g


def mask_from_rects(rects, w, h):
    m = np.zeros((h, w), bool)
    for x, y, rw, rh, _v in rects:
        m[y:y + rh, x:x + rw] = True
    return m


def _corner_weights(mask, w, h, radius):
    """w at every cell corner (h+1, w+1), zero inside a cell's area, 1 on its edge."""
    # high-res grid: one mask cell paints its full 2x2 block (so its corners are 0)
    hi = np.zeros((2 * h + 1, 2 * w + 1), bool)
    ys, xs = np.where(mask)
    for y, x in zip(ys, xs):
        hi[2 * y:2 * y + 2, 2 * x:2 * x + 2] = True
    dist = ndimage.distance_transform_edt(~hi) / 2.0
    d = dist[0::2, 0::2]                       # (h+1, w+1), cell units
    return 1.0 - smoothstep(d / float(radius)), d


def build(base_grid, joint_masks, radii, w, h, regions=None, caps=None):
    """Return (patch_mask, verts, polys, runs, names, corner_weights).

    base_grid : int16 (h,w), palette index or -1 (base only; arms/legs excluded)
    joint_masks: dict name -> bool (h,w)
    radii      : dict name -> cells
    caps       : dict name -> bool (h,w), optional.  Only these cells of the
                 joint mask seed the seam (w=1) and the falloff.  Used to keep
                 the arm mesh on the arm-TOP <-> shoulder seam instead of
                 running down the arm side against the clothes: the cap is the
                 top band of the arm, so the side seam only keeps a short
                 feathered fade and never a full-weight strip.
    """
    names = list(joint_masks.keys())
    weights = {}
    for name, mask in joint_masks.items():
        src = mask if not caps or name not in caps else (mask & caps[name])
        weights[name], _d = _corner_weights(src, w, h, radii[name])

    # corners touched by any (capped) mask (the inner seam => exactly 1)
    touch_any = np.zeros((h + 1, w + 1), bool)
    touches = {}
    for name, mask in joint_masks.items():
        if caps and name in caps:
            mask = mask & caps[name]
        mp = np.pad(mask, 1, constant_values=False)
        t = (mp[0:h + 1, 0:w + 1] | mp[0:h + 1, 1:w + 2] |
             mp[1:h + 2, 0:w + 1] | mp[1:h + 2, 1:w + 2])
        touches[name] = t
        touch_any |= t

    # patch cells: opaque base cell with any corner weight > 0
    corner_any = np.zeros((h + 1, w + 1), bool)
    for name in names:
        corner_any |= weights[name] > 1e-6
    cell_any = (corner_any[:-1, :-1] | corner_any[1:, :-1] |
                corner_any[:-1, 1:] | corner_any[1:, 1:])
    patch = cell_any & (base_grid >= 0)

    # boundary of the patch union (any of the four cells around a corner missing)
    pp = np.pad(patch, 1, constant_values=False)
    all4 = (pp[0:h + 1, 0:w + 1] & pp[0:h + 1, 1:w + 2] &
            pp[1:h + 2, 0:w + 1] & pp[1:h + 2, 1:w + 2])
    boundary = ~all4

    # inner seam (touching a mask) = 1; outer boundary = 0
    for name in names:
        weights[name] = np.where(touches[name], 1.0, weights[name])
        weights[name] = np.where(boundary & ~touches[name], 0.0, weights[name])
        weights[name] = np.clip(weights[name], 0.0, 1.0)
        if regions and name in regions:
            weights[name] = np.where(regions[name], weights[name], 0.0)

    # same-colour horizontal runs
    runs = []
    for y in range(h):
        x = 0
        while x < w:
            if not patch[y, x]:
                x += 1
                continue
            v = int(base_grid[y, x])
            x0 = x
            while x < w and patch[y, x] and int(base_grid[y, x]) == v:
                x += 1
            runs.append((y, x0, x, v))

    # unique corners used by the runs
    vid = {}
    verts = []
    def vert(x, y):
        key = (y, x)
        i = vid.get(key)
        if i is None:
            i = len(verts)
            vid[key] = i
            verts.append([x, y] + [round(float(weights[n][y, x]), 3) for n in names])
        return i

    polys = []
    for y, x0, x1, v in runs:
        top = [vert(x, y) for x in range(x0, x1 + 1)]
        bot = [vert(x, y + 1) for x in range(x0, x1 + 1)]
        polys.append(top + bot[::-1])

    return patch, verts, polys, runs, names, weights


def svg(char, runs, base_grid, palette, verts, polys, joints=(), hide_when_parked=False,
        min_angle=None):
    """Static SVG (rest positions) + the JSON data script.

    `joints` names the limbs this mesh listens to (in vertex-weight order), e.g.
    arm-up-l,arm-up-r,leg-up-l,leg-up-r for the shoulder/hip mesh, or a single
    arm-lo-l for the elbow band.  js/deform.js maps the names to selectors.
    `min_angle` (degrees) overrides the "is this joint actually moving" gate of
    js/deform.js -- the head band must answer small angles too.
    """
    if not runs:
        return "", "", ""
    jattr = ' data-joints="%s"' % ",".join(joints) if joints else ''
    if min_angle is not None:
        jattr += ' data-min-angle="%g"' % min_angle
    if hide_when_parked:
        jattr += ' data-hide-when-parked="true"'
    out = ['<g class="deform" data-mesh="%s"%s>' % (char, jattr)]
    for (y, x0, x1, v), idx in zip(runs, polys):
        pts = " ".join(f"{verts[i][0]},{verts[i][1]}" for i in idx)
        out.append(f'<polygon class="deform-cell" fill="{palette[v]}" points="{pts}"/>')
    out.append("</g>")
    import json
    data = json.dumps({"verts": verts, "polys": polys}, separators=(",", ":"))
    script = (f'<script type="application/json" class="deform-data" '
              f'id="deform-{char}">{data}</script>')
    return "".join(out), script, data

