import json, sys, numpy as np
sys.path.insert(0, 'tools')
import build_site as B
name = 'girl'
d = json.load(open('data/%s.json' % name, encoding='utf-8'))
rows = d['rows']; pal = d['palette']; W, H = d['width'], d['height']
rgb, lum, sat = B.palette_arrays(pal)
g = np.asarray(rows)
masks, arm_grids, strand, underlays = B.arm_layers(name, rows, lum, sat)
body_grid = g.copy()
for m in masks.values():
    body_grid = np.where(m, -1, body_grid)
for spans in underlays.values():
    for y, a, b, c in spans:
        body_grid[int(y), int(a):int(b)] = int(c)
body_grid[strand] = -1
eyes = B.detect_eyes(rows, lum, sat)
hip = B.detect_hip(rows)
face_cx = (eyes[0][0] + eyes[1][2]) // 2
parts = B.split_parts(B.to_rects(body_grid.tolist()), eyes, hip, W, masks=None)
hole = np.zeros((H, W), bool)
for nm in ('arm-l', 'arm-r'):
    hole |= masks[nm]
for nm in ('leg--l', 'leg--r'):
    hole |= B.deform_mesh.mask_from_rects(parts[nm], W, H)
print('hole px', int(hole.sum()))
behind = B.behind_fill(body_grid, [hole], pal, rgb, lum, W, H, cx=face_cx)
np.save('_scratch/behind.npy', behind); np.save('_scratch/hole.npy', hole)
# what colour did it pick, by band
from collections import Counter
cnt = Counter()
for y in range(H):
    xs = np.where(behind[y] >= 0)[0]
    if not xs.size: continue
    cnt[(y // 40, pal[behind[y, xs[len(xs)//2]]])] += 1
print(sorted(cnt.items())[:40])
# print rows: hole x-range and colours just outside
dark = np.array([l < 150 for l in lum], bool)
ok = (body_grid >= 0) & ~dark[np.where(body_grid >= 0, body_grid, 0)]
for y in range(150, 300, 6):
    xs = np.where(hole[y])[0]
    if not xs.size: continue
    a, b = xs.min(), xs.max()
    L = [(x, pal[body_grid[y, x]]) for x in range(max(0, a - 1), max(0, a - 12), -1) if ok[y, x]]
    R = [(x, pal[body_grid[y, x]]) for x in range(min(W - 1, b + 1), min(W - 1, b + 12)) if ok[y, x]]
    print(y, 'hole', a, b, 'fill', pal[behind[y, (a + b) // 2]] if behind[y, (a + b) // 2] >= 0 else None,
          '| L', L[:4], '| R', R[:4])
