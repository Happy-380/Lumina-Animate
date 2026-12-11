#!/usr/bin/env python3
"""Zoomed grid preview with cell coordinates, for hand-tuning ARM_SPANS.

    python grid_preview.py girl 15 130 100 262 8
    python grid_preview.py boy  0 130 52 262 10

Coords are in *cell* units, half-open [x0,x1) x [y0,y1).
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "_preview")


def load(name):
    with open(os.path.join(DATA, f"{name}.json"), encoding="utf-8") as f:
        d = json.load(f)
    rows = np.asarray(d["rows"])
    pal = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in d["palette"]], np.uint8)
    return rows, pal


def main():
    name = sys.argv[1]
    x0, y0, x1, y1, z = map(int, sys.argv[2:7])
    rows, pal = load(name)
    H, W = rows.shape
    x1, y1 = min(x1, W), min(y1, H)
    sub = rows[y0:y1, x0:x1]
    img = np.zeros(sub.shape + (3,), np.uint8)
    img[:] = (255, 255, 255)
    img[sub >= 0] = pal[sub[sub >= 0]]
    big = Image.fromarray(img).resize(((x1 - x0) * z, (y1 - y0) * z), Image.NEAREST)
    d = ImageDraw.Draw(big, "RGBA")
    for x in range(x0, x1 + 1):
        px = (x - x0) * z
        col = (0, 170, 255, 160) if x % 10 else (0, 90, 255, 235)
        d.line([(px, 0), (px, big.height)], fill=col)
        if x % 10 == 0:
            d.text((px + 2, 2), str(x), fill=(0, 0, 0, 255))
    for y in range(y0, y1 + 1):
        py = (y - y0) * z
        col = (0, 170, 255, 160) if y % 10 else (0, 90, 255, 235)
        d.line([(0, py), (big.width, py)], fill=col)
        if y % 10 == 0:
            d.text((2, py + 1), str(y), fill=(0, 0, 0, 255))
    p = os.path.join(OUT, f"_grid-{name}-{x0}_{y0}-{x1}_{y1}.png")
    big.save(p)
    print(p, big.size)


if __name__ == "__main__":
    main()
