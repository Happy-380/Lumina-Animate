import json, sys, numpy as np
sys.path.insert(0, 'tools')
import build_site as B
d = json.load(open('data/girl.json', encoding='utf-8'))
rows = d['rows']; pal = d['palette']; W, H = d['width'], d['height']
rgb, lum, sat = B.palette_arrays(pal)
g = np.asarray(rows)
behind = np.load('_scratch/behind.npy'); hole = np.load('_scratch/hole.npy')
masks, arm_grids, strand, underlays = B.arm_layers('girl', rows, lum, sat)
for y in (176, 190, 205, 220, 240, 255):
    line = ''
    for x in range(0, W):
        if hole[y, x]:
            v = behind[y, x]
            line += ('%X' % (v % 16)) if v >= 0 else '?'
        elif g[y, x] >= 0:
            line += pal[g[y, x]][1].upper()  # R hex digit as rough colour
        else:
            line += ' '
    print('%3d %s' % (y, line))
print('    ' + ''.join(str(x // 10 % 10) for x in range(W)))
print('    ' + ''.join(str(x % 10) for x in range(W)))
print()
print('legend: hex of R channel; hole cells = behind palette index % 16 (>=10 -> ?)')
