#!/usr/bin/env python3
"""Debug helper: render the arm masks over the pixel grid, plus a posed composite.

Not part of the build pipeline.  Output goes to ../_preview/_dbg-*.png

    python debug_arm.py            # both characters
"""
import json, os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(T, "data")
OUTDIR = os.path.join(T, "_preview")
sys.path.insert(0, HERE)
import build_site as B

ZOOM = 6
BG = (245, 238, 242)


def load(name):
    with open(os.path.join(DATA, f"{name}.json"), encoding="utf-8") as f:
        d = json.load(f)
    rows = np.asarray(d["rows"])
    pal = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in d["palette"]], np.uint8)
    return d, rows, pal


def rgb_image(rows, pal):
    img = np.zeros(rows.shape + (3,), np.uint8)
    img[:] = BG
    m = rows >= 0
    img[m] = pal[rows[m]]
    return img


def up(img, zoom=ZOOM):
    return Image.fromarray(img).resize((img.shape[1] * zoom, img.shape[0] * zoom), Image.NEAREST)


def shoulder(mask, side):
    ys, xs = np.where(mask)
    y0, y1 = ys.min(), ys.max()
    if side == "l":
        return (xs.max() + 1, y0 + 0.03 * (y1 - y0))
    return (xs.min(), y0 + 0.03 * (y1 - y0))


def rotate_into(dst, src_rows, src_pal, mask, origin, angle):
    """forward-map every masked cell, rotate around origin (cell coords, y down)"""
    H, W = src_rows.shape
    th = np.deg2rad(angle)
    c, s = np.cos(th), np.sin(th)
    ox, oy = origin
    ys, xs = np.where(mask)
    px = xs + 0.5 - ox
    py = ys + 0.5 - oy
    # CSS rotate(+deg) is clockwise on screen (y down): x' = x c - y s ; y' = x s + y c
    nx = np.round(px * c - py * s + ox - 0.5).astype(int)
    ny = np.round(px * s + py * c + oy - 0.5).astype(int)
    ok = (nx >= 0) & (nx < W) & (ny >= 0) & (ny < H)
    for x, y, v in zip(nx[ok], ny[ok], src_rows[ys[ok], xs[ok]]):
        dst[y, x] = src_pal[v]
    return dst


def boundary(mask):
    er = mask & ~(np.roll(mask, 1, 0) & np.roll(mask, -1, 0) & np.roll(mask, 1, 1) & np.roll(mask, -1, 1))
    return er


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for name in ("girl", "boy"):
        if only and name != only:
            continue
        d, rows, pal = load(name)
        rgb, lum, sat = B.palette_arrays(d["palette"])
        masks = B.arm_masks(name, rows, lum)

        # ---- 1. mask overlay (mask = solid red / blue, boundary = green)
        img = rgb_image(rows, pal).astype(np.float32)
        img = img * 0.25 + np.array(BG, np.float32) * 0.75      # ghost the sprite
        for k, col in (("arm-l", (220, 40, 40)), ("arm-r", (40, 90, 220))):
            m = masks[k]
            img[m] = np.array(col, np.float32)
        img = img.astype(np.uint8)
        for k in masks:
            img[boundary(masks[k])] = (0, 220, 60)
        up(img).save(os.path.join(OUTDIR, f"_dbg-mask-{name}.png"))

        # ---- 2. base with the arm cut out (this is what stays behind)
        body = rows.copy()
        for m in masks.values():
            body = np.where(m, -1, body)
        comp = rgb_image(body, pal)
        up(comp).save(os.path.join(OUTDIR, f"_dbg-base-{name}.png"))

        # ---- 3. posed composite at a few angles (what the page shows)
        tiles = []
        for ang in (-6, 20, 40, 52, 70):
            img = rgb_image(body, pal)
            for side, k, sgn in (("l", "arm-l", +1), ("r", "arm-r", -1)):
                o = shoulder(masks[k], side)
                rotate_into(img, rows, pal, masks[k], o, sgn * ang)
            tiles.append(up(img))
        w = sum(t.width for t in tiles)
        sheet = Image.new("RGB", (w, tiles[0].height), BG)
        x = 0
        for t in tiles:
            sheet.paste(t, (x, 0))
            x += t.width
        sheet.save(os.path.join(OUTDIR, f"_dbg-pose-{name}.png"))

        # ---- 4. report what colours ended up in the mask
        print(f"--- {name}")
        for k, m in masks.items():
            vals, cnt = np.unique(rows[m], return_counts=True)
            top = sorted(zip(cnt, vals), reverse=True)[:8]
            print(f"  {k}: {int(m.sum())} cells", [(d['palette'][v], int(c)) for c, v in top if v >= 0])
            o = shoulder(m, "l" if k == "arm-l" else "r")
            print(f"     bbox x[{np.where(m)[1].min()},{np.where(m)[1].max()}] "
                  f"y[{np.where(m)[0].min()},{np.where(m)[0].max()}] shoulder={o}")


if __name__ == "__main__":
    main()
