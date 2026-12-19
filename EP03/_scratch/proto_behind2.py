import json, sys, numpy as np, warnings
sys.path.insert(0, 'tools')
import build_site as B
from PIL import Image

def behind_fill2(grid, holes, palette, rgb, lum, W, H, cx=None, src=None,
                 dark_lum=150, scan=6, win=11):
    hole = np.zeros((H, W), bool)
    for m in holes:
        hole |= m
    if not hole.any():
        return np.full((H, W), -1, np.int32)
    inner = hole.copy()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        shifted = np.zeros_like(hole)
        shifted[max(0, dy):H + min(0, dy), max(0, dx):W + min(0, dx)] = \
            hole[max(0, -dy):H + min(0, -dy), max(0, -dx):W + min(0, -dx)]
        inner &= shifted
    hole = inner
    dark = np.array([l < dark_lum for l in lum], bool)
    gsrc = grid if src is None else src
    ok = (gsrc >= 0) & ~dark[np.where(gsrc >= 0, gsrc, 0)]
    field = np.full((H, W, 3), np.nan, np.float32)

    def side_colour(y, x0, step):
        for x in range(x0, x0 + scan * step, step):
            if 0 <= x < W and ok[y, x]:
                return rgb[gsrc[y, x]].astype(np.float32)
        return np.full(3, np.nan, np.float32)

    for y in range(H):
        xs = np.where(hole[y])[0]
        if not xs.size:
            continue
        a, b = int(xs.min()), int(xs.max())
        left = side_colour(y, max(0, a - 1), -1)
        right = side_colour(y, min(W - 1, b + 1), 1)
        mid = (a + b) // 2
        for x in range(a, b + 1):
            pick = left if x <= mid else right
            if np.isnan(pick).any():
                pick = right if np.isnan(left).any() else left
            field[y, x] = pick
    half = win // 2
    pad = np.pad(field, ((half, half), (0, 0), (0, 0)), mode='edge')
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        med = np.nanmedian(np.stack([pad[i:i + H] for i in range(win)]), axis=0)
    field[hole] = med[hole]
    idx = np.where(hole & ~np.isnan(field[:, :, 0]))
    target = field[idx]
    d = ((rgb[None, :, :] - target[:, None, :]) ** 2).sum(2)
    out = np.full((H, W), -1, np.int32)
    out[idx] = d.argmin(1)
    return out

for name in ('girl', 'boy'):
    d = json.load(open('data/%s.json' % name, encoding='utf-8'))
    rows = d['rows']; pal = d['palette']; W, H = d['width'], d['height']
    rgb, lum, sat = B.palette_arrays(pal)
    g = np.asarray(rows)
    masks, arm_grids, strand, underlays = B.arm_layers(name, rows, lum, sat)
    eyes = B.detect_eyes(rows, lum, sat); hip = B.detect_hip(rows)
    face_cx = (eyes[0][0] + eyes[1][2]) // 2
    body_grid = g.copy()
    for m in masks.values():
        body_grid = np.where(m, -1, body_grid)
    for spans in underlays.values():
        for y, a, b, c in spans:
            body_grid[int(y), int(a):int(b)] = int(c)
    body_grid[strand] = -1
    parts = B.split_parts(B.to_rects(body_grid.tolist()), eyes, hip, W, masks=None)
    hole = np.zeros((H, W), bool)
    for nm in ('arm-l', 'arm-r'):
        hole |= masks[nm]
    for nm in ('leg--l', 'leg--r'):
        hole |= B.deform_mesh.mask_from_rects(parts[nm], W, H)
    old = B.behind_fill(body_grid, [hole], pal, rgb, lum, W, H, cx=face_cx)
    new = behind_fill2(body_grid, [hole], pal, rgb, lum, W, H, cx=face_cx,
                       src=g, dark_lum=110, scan=12)
    diff = int((old != new).sum())
    print(name, 'changed cells', diff, 'of', int((hole).sum()))

    def render(bg, path):
        img = np.full((H, W, 3), 255, np.uint8)
        for y in range(H):
            for x in range(W):
                v = g[y, x]
                if v >= 0:
                    c = pal[v]; img[y, x] = (int(c[1:3],16), int(c[3:5],16), int(c[5:7],16))
        comp = img.copy()
        for y in range(H):
            for x in range(W):
                if hole[y, x]:
                    v = bg[y, x]
                    if v >= 0:
                        c = pal[v]; comp[y, x] = (int(c[1:3],16), int(c[3:5],16), int(c[5:7],16))
                    else:
                        comp[y, x] = (0, 255, 0)
        im = Image.fromarray(comp)
        im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(path)
    render(old, '_scratch/beh2-old-%s.png' % name)
    render(new, '_scratch/beh2-new-%s.png' % name)
    print(name, 'new colours', sorted(set(pal[v] for v in new[new >= 0])))
