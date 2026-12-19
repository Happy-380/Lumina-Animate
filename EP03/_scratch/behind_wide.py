import json, sys, numpy as np
sys.path.insert(0, 'tools')
import build_site as B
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

def sym(v):
    c = pal[v]
    return {'#e087a0': 'M', '#b55e76': 'D', '#f1a2b7': 'm', '#f5b2c2': 'l', '#fcc7d1': 'L',
            '#d2a6b0': 'k', '#aa7f88': 'g', '#e7c5cb': 'w', '#f4d7db': 'W', '#ffe8e9': 'v',
            '#fedfe2': 'v', '#fdf5f4': 'x', '#ffffff': 'X', '#fedae0': 'v', '#fefcfa': 'x',
            '#6a3f48': '#', '#b56e76': 'D'}.get(c, '?')

for y in range(160, 232, 4):
    xs = np.where(hole[y])[0]
    if not xs.size: continue
    runs = []
    start = prev = xs[0]
    for x in list(xs[1:]) + [None]:
        if x is not None and x == prev + 1:
            prev = x; continue
        runs.append((start, prev)); start = prev = x if x is not None else start
    parts_s = []
    for a, b in runs:
        L = ''.join(sym(body_grid[y, x]) if body_grid[y, x] >= 0 else ' ' for x in range(max(0, a - 22), a))
        R = ''.join(sym(body_grid[y, x]) if body_grid[y, x] >= 0 else ' ' for x in range(b + 1, min(W, b + 23)))
        parts_s.append('[%3d-%3d] Lout<%s| Rin>%s' % (a, b, L[::-1], R))
    print(y)
    for s in parts_s: print('   ', s)
