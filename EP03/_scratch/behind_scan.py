import json, sys, numpy as np
sys.path.insert(0, 'tools')
import build_site as B
from scipy import ndimage
d = json.load(open('data/girl.json', encoding='utf-8'))
rows = d['rows']; pal = d['palette']; W, H = d['width'], d['height']
rgb, lum, sat = B.palette_arrays(pal)
g = np.asarray(rows)
masks, arm_grids, strand, underlays = B.arm_layers('girl', rows, lum, sat)
eyes = B.detect_eyes(rows, lum, sat); hip = B.detect_hip(rows)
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
dark = np.array([l < 150 for l in lum], bool)
ok = (body_grid >= 0) & ~dark[np.where(body_grid >= 0, body_grid, 0)]

def scan(y, x0, step, n=14):
    out = []
    for k in range(n):
        x = x0 + k * step
        if not (0 <= x < W):
            break
        if body_grid[y, x] < 0:
            out.append((k, '  --  '))
        elif dark[body_grid[y, x]]:
            out.append((k, 'D' + pal[body_grid[y, x]][1:4]))
        else:
            out.append((k, pal[body_grid[y, x]]))
    return out

for y in range(170, 268, 8):
    xs = np.where(hole[y])[0]
    if not xs.size:
        continue
    runs = []
    # split into contiguous runs
    start = prev = xs[0]
    for x in list(xs[1:]) + [None]:
        if x is not None and x == prev + 1:
            prev = x; continue
        runs.append((start, prev)); start = prev = x if x is not None else start
    desc = []
    for a, b in runs:
        L = scan(y, a - 1, -1, 10)
        R = scan(y, b + 1, +1, 10)
        desc.append('run %d-%d L:%s | R:%s' % (a, b, ' '.join('%s' % c for _, c in L), ' '.join('%s' % c for _, c in R)))
    print(y, ' ;; '.join(desc))
