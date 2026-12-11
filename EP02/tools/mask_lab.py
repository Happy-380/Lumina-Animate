#!/usr/bin/env python3
"""mask_lab.py -- hand-tune the ARM_SPANS table with a fast visual loop.

The arm mask is described as a per-row span (x0, x1) in *cell* units, given at
a handful of anchor rows and linearly interpolated in between.  This is the
part of the sprite that belongs to the sleeve + hand; everything else (hair,
cardigan body/hem, dress) stays on the body layer.

    python mask_lab.py            # writes _preview/_lab-*.png
    python mask_lab.py girl       # one character

Output per character
    _lab-mask-<name>.png   mask in red over the pixel art (+grid)
    _lab-omask-<name>.png  mask in red over the original art (+grid)
    _lab-pose-<name>.png   5 angles: body-with-arm-cut-out + arm rotated
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import pixelize

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
ASSETS = os.path.abspath(os.path.join(HERE, "..", "..", "assets"))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "_preview")
SRC = {"girl": os.path.join(ASSETS, "1.webp"), "boy": os.path.join(ASSETS, "2.webp")}

# ---------------------------------------------------------------- spans table
# key: (character, arm) -> list of (y, x0, x1) anchors, cell units.
# x0/x1 are the *outer* / *inner* edges of the visible sleeve (half-open),
# followed down the arm.  Values are interpolated per row.
SPANS = {
    ("girl", "arm-l"): [
        (152, 68, 82),
        (156, 63, 83),
        (160, 58, 84),
        (165, 55, 85),
        (170, 53, 86),
        (175, 51, 86),
        (180, 49, 87),
        (185, 47, 87),
        (190, 45, 87),
        (195, 43, 87),
        (200, 41, 86),
        (205, 39, 86),
        (210, 38, 85),
        (215, 38, 84),
        (219, 36, 83),
        (222, 30, 82),
        (226, 28, 81),
        (230, 27, 80),
        (235, 28, 79),
        (240, 30, 78),
        (243, 34, 77),
    ],
    ("girl", "arm-r"): [
        (152, 130, 144),
        (156, 129, 150),
        (160, 128, 156),
        (165, 127, 162),
        (170, 126, 167),
        (175, 125, 170),
        (180, 125, 173),
        (185, 126, 175),
        (190, 127, 177),
        (195, 129, 179),
        (200, 131, 180),
        (205, 133, 180),
        (210, 135, 180),
        (215, 137, 179),
        (220, 139, 182),
        (226, 141, 184),
        (230, 143, 184),
        (235, 145, 183),
        (240, 148, 180),
        (243, 152, 176),
    ],
    ("boy", "arm-l"): [
        (140, 20, 29),
        (145, 17, 30),
        (150, 15, 31),
        (160, 12, 32),
        (170, 11, 33),
        (180, 10, 34),
        (190, 8, 34),
        (200, 7, 35),
        (208, 6, 34),
        (214, 7, 33),
        (218, 9, 31),
        (222, 10, 26),
        (228, 11, 24),
        (233, 13, 22),
        (236, 15, 21),
    ],
    ("boy", "arm-r"): [
        (133, 104, 112),
        (140, 101, 113),
        (150, 99, 115),
        (160, 100, 116),
        (170, 101, 118),
        (180, 102, 119),
        (190, 103, 120),
        (200, 104, 121),
        (208, 105, 122),
        (214, 105, 121),
        (218, 106, 119),
        (222, 106, 118),
        (228, 107, 117),
        (233, 108, 114),
    ],
}
WIDTHS = {"girl": 212, "boy": 130}


def mirror(spans, W):
    """mirror (y, x0, x1) about the sprite axis"""
    return [(y, W - x1, W - x0) for (y, x0, x1) in spans]





def span_mask(name, key, H, W):
    sp = sorted(SPANS[(name, key)])
    ys = [s[0] for s in sp]
    x0s = [s[1] for s in sp]
    x1s = [s[2] for s in sp]
    m = np.zeros((H, W), bool)
    for y in range(int(ys[0]), int(ys[-1]) + 1):
        x0 = np.interp(y, ys, x0s)
        x1 = np.interp(y, ys, x1s)
        a, b = int(round(x0)), int(round(x1))
        m[y, max(0, a):min(W, b)] = True
    return m


# ---------------------------------------------------------------- rendering
def load_grid(name):
    with open(os.path.join(DATA, f"{name}.json"), encoding="utf-8") as f:
        d = json.load(f)
    rows = np.asarray(d["rows"])
    pal = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in d["palette"]], np.uint8)
    return rows, pal, d


def load_orig(name, W, H):
    im = Image.open(SRC[name]).convert("RGBA")
    im = pixelize.cut_background(im)
    im = im.crop(im.getchannel("A").getbbox())
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    return np.asarray(Image.alpha_composite(bg, im).convert("RGB").resize((W, H), Image.LANCZOS))


def up(img, z):
    return Image.fromarray(img).resize((img.shape[1] * z, img.shape[0] * z), Image.NEAREST)


def grid(im, x0, y0, z, step=10):
    d = ImageDraw.Draw(im, "RGBA")
    cw = im.width // 1
    for x in range(0, cw):
        pass
    return im


def shoulder(mask, side):
    ys, xs = np.where(mask)
    y0, y1 = ys.min(), ys.max()
    return (xs.max() + 1, y0 + 0.03 * (y1 - y0)) if side == "l" else (xs.min(), y0 + 0.03 * (y1 - y0))


def rotate_layer(dst, layer, valid, origin, angle):
    """backward-map a layer (HxWx3 + bool mask) into dst around origin (cell coords)"""
    H, W = valid.shape
    th = np.deg2rad(angle)
    c, s = np.cos(th), np.sin(th)
    yy, xx = np.mgrid[0:H, 0:W]
    px = xx + 0.5 - origin[0]
    py = yy + 0.5 - origin[1]
    sx = np.round(px * c + py * s + origin[0] - 0.5).astype(int)
    sy = np.round(-px * s + py * c + origin[1] - 0.5).astype(int)
    ok = (sx >= 0) & (sx < W) & (sy >= 0) & (sy < H)
    hit = np.zeros((H, W), bool)
    hit[ok] = valid[sy[ok], sx[ok]]
    dst[hit] = layer[sy[hit], sx[hit]]
    return dst


def main():
    names = sys.argv[1:] or ["girl", "boy"]
    for name in names:
        rows, pal, d = load_grid(name)
        H, W = rows.shape
        arms = {k: span_mask(name, k, H, W) & (rows >= 0) for k in ("arm-l", "arm-r")}

        # 1. mask over pixel art, zoomed to the arm area
        base = np.zeros(rows.shape + (3,), np.uint8)
        base[:] = (255, 255, 255)
        base[rows >= 0] = pal[rows[rows >= 0]]
        ov = base.astype(np.float32)
        for k, col in (("arm-l", (235, 40, 60)), ("arm-r", (30, 90, 235))):
            ov[arms[k]] = ov[arms[k]] * 0.25 + np.array(col, np.float32) * 0.75
        ov = ov.astype(np.uint8)
        x0, x1 = max(0, min(np.where(m)[1].min() for m in arms.values()) - 6), min(W, max(np.where(m)[1].max() for m in arms.values()) + 8)
        y0, y1 = max(0, min(np.where(m)[0].min() for m in arms.values()) - 6), min(H, max(np.where(m)[0].max() for m in arms.values()) + 12)
        z = 8 if (x1 - x0) < 110 else 6
        ov_orig = load_orig(name, W, H).astype(np.float32)
        for k, col in (("arm-l", (235, 40, 60)), ("arm-r", (30, 90, 235))):
            ov_orig[arms[k]] = ov_orig[arms[k]] * 0.45 + np.array(col, np.float32) * 0.55
        ov_orig = ov_orig.astype(np.uint8)
        for src, tag in ((ov, "mask"), (ov_orig, "omask")):
            im = up(src[y0:y1, x0:x1], z)
            dr = ImageDraw.Draw(im, "RGBA")
            for x in range(x0, x1):
                px = (x - x0) * z
                if x % 10 == 0:
                    dr.line([(px, 0), (px, im.height)], fill=(0, 100, 255, 220))
                    dr.text((px + 2, 2), str(x), fill=(0, 0, 0, 255))
            for y in range(y0, y1):
                py = (y - y0) * z
                if y % 10 == 0:
                    dr.line([(0, py), (im.width, py)], fill=(0, 100, 255, 220))
                    dr.text((2, py + 1), str(y), fill=(0, 0, 0, 255))
            im.save(os.path.join(OUT, f"_lab-{tag}-{name}.png"))

        # 2. pose sheet: cut the arms out of the body, rotate them back in
        body = rows.copy()
        for m in arms.values():
            body = np.where(m, -1, body)
        body_img = np.zeros(rows.shape + (3,), np.uint8)
        body_img[:] = (247, 240, 244)
        body_img[body >= 0] = pal[body[body >= 0]]
        arm_img = np.zeros(rows.shape + (3,), np.uint8)
        for m in arms.values():
            arm_img[m] = pal[rows[m]]
        tiles = []
        for ang in (-6, 15, 30, 45, 60):
            img = body_img.copy()
            for side, k, sgn in (("l", "arm-l", 1), ("r", "arm-r", -1)):
                o = shoulder(arms[k], side)
                rotate_layer(img, arm_img, arms[k], o, sgn * ang)
            tiles.append(up(img, 4))
        sheet = Image.new("RGB", (sum(t.width for t in tiles), tiles[0].height), (247, 240, 244))
        x = 0
        for t in tiles:
            sheet.paste(t, (x, 0))
            x += t.width
        sheet.save(os.path.join(OUT, f"_lab-pose-{name}.png"))
        print(name, "arms", {k: int(v.sum()) for k, v in arms.items()},
              "body", int((body >= 0).sum()))


if __name__ == "__main__":
    main()
