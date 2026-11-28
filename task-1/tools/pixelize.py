#!/usr/bin/env python3
"""
pixelize.py  --  OC -> pixel-art grid data (task-1)

Input : ../../assets/{1,2}.webp  (402x536, white bg, chibi full body)
Output: data/{girl,boy}.json = { palette, rows }  (one palette index per cell,
        -1 = transparent).  The artwork itself is never shipped to the browser,
        only this numeric grid; see NOTES.md.

Why the custom sampler instead of a plain resize?
The source art is *very* light (mean luma 245) pastel line-art.  A LANCZOS
downscale averages the dark outlines into the surrounding pink/white and the
result looks like a washed-out blur.  So every output cell is a blend of

    mean colour of the cell   (keeps soft shading / big colour fields)
    "important" colour        (the darkest + most saturated pixel of the cell,
                               keeps outlines, eyes, eyelashes, buttons)

Steps
  1. background removal   : flood-fill near-white from the border only, so the
                            white dress / socks / shoes stay intact
  2. importance sampler   : per-cell weighted mean + per-cell most-salient pixel
  3. saturation / contrast: small S-curve so the pastels survive quantisation
  4. palette              : median-cut over opaque cells (default 40 colours)
  5. despeckle            : kill single isolated cells
  6. emit JSON + x6 preview PNG
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = {"girl": os.path.join(ROOT, "assets", "1.webp"),
       "boy":  os.path.join(ROOT, "assets", "2.webp")}
OUT_JSON = os.path.join(HERE, "..", "data")
OUT_PNG = os.path.join(HERE, "..", "_preview")

TARGET_H = 352           # pixel-grid height (= 2x the first draft, ~88% of the 402x536 source)
N_COLORS = 20            # deliberately few: flat bands / "跳色" are wanted at this size
ALPHA_CUT = 0.38
SAT = 1.06               # only a touch: the source is already pastel
CONTRAST = 1.14          # around 0.82 pivot
SALIENT = 0.66           # weight of the "important pixel" colour per cell
SMOOTH = 1               # mode-filter passes: flattens sampling noise into bands
BG_THRESH = 232


# --------------------------------------------------------------- background
def cut_background(rgba: Image.Image) -> Image.Image:
    a = np.asarray(rgba).astype(np.int16)
    near_white = (a[..., :3].min(2) > BG_THRESH) & \
                 ((a[..., :3].max(2) - a[..., :3].min(2)) < 14)
    lab, _ = ndimage.label(near_white)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    border = border[border != 0]
    bg = np.isin(lab, border)
    out = a.astype(np.uint8)
    out[..., 3] = np.where(bg, 0, 255)
    return Image.fromarray(out, "RGBA")


# ------------------------------------------------------------------ sampler
def cell_sample(rgba: Image.Image, nw: int, nh: int):
    a = np.asarray(rgba).astype(np.float32)
    H, W = a.shape[:2]
    rgb, al = a[..., :3], a[..., 3] / 255.0

    xs = np.clip((np.arange(W) * nw / W).astype(int), 0, nw - 1)
    ys = np.clip((np.arange(H) * nh / H).astype(int), 0, nh - 1)
    cid = (ys[:, None] * nw + xs[None, :]).ravel()
    n = nw * nh

    flat_rgb = rgb.reshape(-1, 3)
    flat_al = al.ravel()
    wta = flat_al                                   # alpha-weighted mean

    cnt = np.bincount(cid, minlength=n).astype(np.float32)
    asum = np.bincount(cid, weights=flat_al, minlength=n)
    rsum = np.bincount(cid, weights=flat_rgb[:, 0] * wta, minlength=n)
    gsum = np.bincount(cid, weights=flat_rgb[:, 1] * wta, minlength=n)
    bsum = np.bincount(cid, weights=flat_rgb[:, 2] * wta, minlength=n)
    asum_safe = np.maximum(asum, 1e-6)
    mean = np.stack([rsum, gsum, bsum], 1) / asum_safe[:, None]
    mean = mean.reshape(nh, nw, 3)
    alpha = (asum / np.maximum(cnt, 1)).reshape(nh, nw)

    # saliency: dark + saturated + opaque
    mx, mn = flat_rgb.max(1), flat_rgb.min(1)
    sat = (mx - mn) / np.maximum(mx, 1.0)
    lum = (0.299 * flat_rgb[:, 0] + 0.587 * flat_rgb[:, 1] + 0.114 * flat_rgb[:, 2]) / 255.0
    sal = flat_al * (0.62 * (1.0 - lum) + 0.38 * sat)

    order = np.argsort(sal, kind="stable")          # ascending, last wins
    salient = np.zeros((n, 3), np.float32)
    salient[cid[order]] = flat_rgb[order]
    salient = salient.reshape(nh, nw, 3)

    col = mean * (1 - SALIENT) + salient * SALIENT
    return col, alpha


# ---------------------------------------------------------------- colour ops
def grade(rgb: np.ndarray, sat: float = SAT, contrast: float = CONTRAST) -> np.ndarray:
    lum = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2])[..., None]
    rgb = lum + (rgb - lum) * sat
    rgb = (rgb - 209.0) * contrast + 209.0
    return np.clip(rgb, 0, 255)


def median_cut_palette(pixels: np.ndarray, n: int) -> np.ndarray:
    strip = Image.fromarray(pixels.reshape(1, -1, 3), "RGB")
    q = strip.quantize(colors=n, method=Image.MEDIANCUT, dither=Image.NONE)
    return np.array(q.getpalette()[: 3 * n], np.uint8).reshape(-1, 3)


def despeckle(idx: np.ndarray, pal: np.ndarray) -> np.ndarray:
    """Very gentle clean-up on the palette-index grid.

    * drop a cell with <= 1 opaque 4-neighbour  (stray speck of hair fluff)
    * repaint a cell only when ALL FOUR neighbours agree on one other colour
      and that colour is clearly different -> the cell is a lone flipped pixel

    1px line work and wispy hair strands are deliberately preserved.
    """
    out = idx.copy()
    h, w = idx.shape
    near4 = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    for _ in range(2):
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                c = out[y, x]
                if c < 0:
                    continue
                nb4 = [out[y + dy, x + dx] for dy, dx in near4]
                solid4 = [v for v in nb4 if v >= 0]
                if len(solid4) <= 1:
                    out[y, x] = -1
                    continue
                if len(set(solid4)) != 1 or solid4[0] == c:
                    continue
                if np.linalg.norm(pal[c].astype(float) - pal[solid4[0]].astype(float)) < 26:
                    continue
                out[y, x] = solid4[0]
    return out


# ------------------------------------------------------------------- driver
def mode_filter(g: np.ndarray, iters: int = 1) -> np.ndarray:
    """Majority vote over the 8-neighbourhood; turns noisy single cells into
    flat colour bands (which is also what keeps the SVG path data small)."""
    offs = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    g = g.copy()
    h, w = g.shape
    for _ in range(iters):
        new = g.copy()
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                if g[y, x] < 0:
                    continue
                nb = [g[y + dy, x + dx] for dy, dx in offs]
                nb = [v for v in nb if v >= 0]
                if not nb:
                    continue
                vals, cnts = np.unique(nb, return_counts=True)
                if cnts.max() >= 5:
                    new[y, x] = vals[cnts.argmax()]
        g = new
    return g


def process(name: str, path: str, height: int = TARGET_H, ncol: int = N_COLORS,
            sat: float = SAT, contrast: float = CONTRAST, smooth: int = SMOOTH):
    im = Image.open(path).convert("RGBA")
    im = cut_background(im)
    bbox = im.getchannel("A").getbbox()
    im = im.crop(bbox)
    w, h = im.size
    nw = max(1, round(w * height / h))

    col, alpha = cell_sample(im, nw, height)
    solid = alpha > ALPHA_CUT
    col = grade(col, sat, contrast)
    col[~solid] = 0

    pal = median_cut_palette(col[solid].astype(np.uint8), ncol)
    d = ((col[solid][:, None, :] - pal[None, :, :]) ** 2).sum(2)
    idx = np.full((height, nw), -1, np.int32)
    idx[solid] = d.argmin(1)
    idx = despeckle(idx, pal)
    if smooth:
        idx = mode_filter(idx, smooth)

    used, cnts = np.unique(idx[idx >= 0], return_counts=True)
    order = used[np.argsort(-cnts)]
    pal = pal[order]
    remap = np.full(len(pal) + 64, -1, np.int32)
    remap[order] = np.arange(len(order))
    idx = np.where(idx >= 0, remap[np.maximum(idx, 0)], -1)

    return {"name": name, "width": nw, "height": height,
            "palette": ["#%02x%02x%02x" % tuple(int(c) for c in p) for p in pal],
            "rows": idx.tolist()}


def preview(data, scale=3):
    h, w = data["height"], data["width"]
    im = Image.new("RGB", (w, h), (250, 244, 247))
    pal = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in data["palette"]]
    px = im.load()
    for y, row in enumerate(data["rows"]):
        for x, v in enumerate(row):
            if v >= 0:
                px[x, y] = pal[v]
    return im.resize((w * scale, h * scale), Image.NEAREST)


if __name__ == "__main__":
    os.makedirs(OUT_JSON, exist_ok=True)
    os.makedirs(OUT_PNG, exist_ok=True)
    args = {k: v for k, v in (a.split("=") for a in sys.argv[1:])}
    height = int(args.get("h", TARGET_H))
    ncol = int(args.get("colors", N_COLORS))
    sat = float(args.get("sat", SAT))
    contrast = float(args.get("contrast", CONTRAST))
    smooth = int(args.get("smooth", SMOOTH))
    for name, path in SRC.items():
        data = process(name, path, height, ncol, sat, contrast, smooth)
        with open(os.path.join(OUT_JSON, f"{name}.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, separators=(",", ":"))
        preview(data).save(os.path.join(OUT_PNG, f"{name}.png"))
        npx = int(np.count_nonzero(np.array(data["rows"]) >= 0))
        print(f"{name}: {data['width']}x{data['height']} cells, "
              f"{len(data['palette'])} colours, {npx} opaque cells")
