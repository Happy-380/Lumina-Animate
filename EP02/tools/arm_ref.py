#!/usr/bin/env python3
"""Side-by-side reference: pixel grid | original art, on the same cell grid.

Both panels are drawn at the same scale (one cell = Z screen px) and share the
cell coordinate labels, so the drawn outline in the original can be read off
directly in grid coordinates.  Used to hand-tune the arm mask.

    python arm_ref.py girl 15 125 105 265 7
    python arm_ref.py boy  0 125 55 265 10
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import pixelize

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(ROOT, "task-3", "data")
OUT = os.path.join(ROOT, "task-3", "_preview")
SRC = {"girl": os.path.join(ROOT, "assets", "1.webp"),
       "boy": os.path.join(ROOT, "assets", "2.webp")}


def load_pixels(name):
    with open(os.path.join(DATA, f"{name}.json"), encoding="utf-8") as f:
        d = json.load(f)
    rows = np.asarray(d["rows"])
    pal = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in d["palette"]], np.uint8)
    img = np.zeros(rows.shape + (3,), np.uint8)
    img[:] = 255
    img[rows >= 0] = pal[rows[rows >= 0]]
    return rows, img


def load_source(name, nw, nh):
    im = Image.open(SRC[name]).convert("RGBA")
    im = pixelize.cut_background(im)
    bbox = im.getchannel("A").getbbox()
    im = im.crop(bbox)
    # composite on white, then resample to the grid size (same mapping pixelize uses)
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    flat = Image.alpha_composite(bg, im).convert("RGB")
    return np.asarray(flat.resize((nw, nh), Image.LANCZOS))


def panel(arr, z, x0, y0, x1, y1, labels=True):
    sub = arr[y0:y1, x0:x1]
    im = Image.fromarray(sub).resize(((x1 - x0) * z, (y1 - y0) * z), Image.NEAREST)
    d = ImageDraw.Draw(im, "RGBA")
    for x in range(x0, x1 + 1):
        px = (x - x0) * z
        major = x % 10 == 0
        d.line([(px, 0), (px, im.height)], fill=(0, 110, 255, 235) if major else (0, 170, 255, 90))
        if major and labels:
            d.text((px + 2, 2), str(x), fill=(0, 0, 0, 255))
    for y in range(y0, y1 + 1):
        py = (y - y0) * z
        major = y % 10 == 0
        d.line([(0, py), (im.width, py)], fill=(0, 110, 255, 235) if major else (0, 170, 255, 90))
        if major and labels:
            d.text((2, py + 1), str(y), fill=(0, 0, 0, 255))
    return im


def main():
    name = sys.argv[1]
    x0, y0, x1, y1, z = map(int, sys.argv[2:7])
    rows, pimg = load_pixels(name)
    H, W = rows.shape
    oimg = load_source(name, W, H)
    a = panel(pimg, z, x0, y0, x1, y1)
    b = panel(oimg, z, x0, y0, x1, y1, labels=False)
    sheet = Image.new("RGB", (a.width + b.width + 8, a.height), (255, 255, 255))
    sheet.paste(a, (0, 0))
    sheet.paste(b, (a.width + 8, 0))
    p = os.path.join(OUT, f"_ref-{name}-{x0}_{y0}-{x1}_{y1}.png")
    sheet.save(p)
    print(p, sheet.size)


if __name__ == "__main__":
    main()
