"""probe: find eye boxes + hip line for both sprites, draw overlay for QA."""
import json, os, sys
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
T2 = os.path.abspath(os.path.join(HERE, '..'))
DATA = os.path.join(T2, 'data')

def hex2rgb(h): return [int(h[i:i+2], 16) for i in (1, 3, 5)]

def pal_stats(palette):
    rgb = np.array([hex2rgb(c) for c in palette], float)
    lum = rgb @ np.array([0.299, 0.587, 0.114])
    mx, mn = rgb.max(1), rgb.min(1)
    sat = (mx - mn) / np.maximum(mx, 1)
    return rgb, lum, sat

def detect_eyes(rows, lum, sat, W, H):
    g = np.array(rows)
    l = np.where(g >= 0, lum[np.maximum(g, 0)], 999)
    s = np.where(g >= 0, sat[np.maximum(g, 0)], 0)
    cand = (g >= 0) & (l < 120) & (s > 0.35)
    cand[:int(H * 0.10)] = False
    cand[int(H * 0.52):] = False
    lab, n = ndimage.label(cand)
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None: continue
        area = int((lab[sl] == i).sum())
        y0, y1 = sl[0].start, sl[0].stop
        x0, x1 = sl[1].start, sl[1].stop
        out.append(dict(i=i, area=area, x0=x0, y0=y0, x1=x1, y1=y1,
                        w=x1 - x0, h=y1 - y0))
    out = [o for o in out if o['area'] >= 25 and o['w'] >= 0.05 * W and o['h'] >= 0.018 * H]
    out.sort(key=lambda o: -o['area'])
    return out[:6]

def detect_hip(rows, W, H):
    """first row of the (mostly) continuous gap between the two legs."""
    g = np.array(rows)
    band = g[:, int(W * 0.44):int(W * 0.56)]
    gap = (band < 0).sum(axis=1) >= 2
    for y in range(int(H * 0.5), H - 24):
        if gap[y] and gap[y:y + 24].mean() >= 0.6:
            return max(0, y - 2)
    return int(H * 0.68)


def pick_eye_pair(cands, W):
    """choose the two candidates that mirror each other around the sprite axis."""
    best = None
    for i in range(len(cands)):
        for j in range(i + 1, len(cands)):
            a, b = cands[i], cands[j]
            if abs(a['w'] - b['w']) > 0.35 * max(a['w'], b['w']):
                continue
            if abs(a['area'] - b['area']) > 0.6 * max(a['area'], b['area']):
                continue
            sym = abs((a['x0'] + a['x1']) / 2 + (b['x0'] + b['x1']) / 2 - W)
            sym += abs(a['x0'] - (W - b['x1'])) + abs(a['x1'] - (W - b['x0']))
            dy = abs(a['y0'] - b['y0']) + abs(a['y1'] - b['y1'])
            if sym > 12 or dy > 10:
                continue
            score = sym * 2 + dy + abs(a['area'] - b['area']) / 20
            if best is None or score < best[0]:
                best = (score, a, b)
    return None if best is None else [best[1], best[2]]

if __name__ == '__main__':
    for name in ('girl', 'boy'):
        d = json.load(open(os.path.join(DATA, f'{name}.json')))
        W, H = d['width'], d['height']
        rgb, lum, sat = pal_stats(d['palette'])
        cands = detect_eyes(d['rows'], lum, sat, W, H)
        eyes = pick_eye_pair(cands, W) or []
        hip = detect_hip(d['rows'], W, H)
        print(f'== {name} {W}x{H}  hip={hip} ({hip/H:.2%})')
        for e in cands:
            print('   eye cand', {k: e[k] for k in ('area', 'x0', 'y0', 'x1', 'y1', 'w', 'h')})
        # overlay
        im = Image.new('RGB', (W, H), (252, 247, 250))
        px = im.load()
        cols = [tuple(int(c) for c in rgbv) for rgbv in rgb]
        for y in range(H):
            for x in range(W):
                v = d['rows'][y][x]
                if v >= 0: px[x, y] = cols[v]
        dr = ImageDraw.Draw(im)
        for e in eyes:
            dr.rectangle([e['x0'], e['y0'], e['x1'] - 1, e['y1'] - 1], outline=(0, 190, 0))
        dr.line([0, hip, W, hip], fill=(255, 0, 0))
        im.resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(T2, '_preview', f'probe-{name}.png'))
