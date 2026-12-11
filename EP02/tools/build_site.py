#!/usr/bin/env python3
"""
build_site.py  --  pixel grid -> layered inline SVG -> index.html   (task-2)

task-1 emitted one <g> with 20 paths per sprite.  task-2 needs moving parts, so
the same rectangles are now split into these groups per character:

    <g data-part="base">    body + hair + clothes (+ a flat "skin patch" that
                            sits behind the eyes so a blink has something to
                            close onto; the arms are cut out of it)
    <g data-part="leg-l/r"> left / right leg (pivot = top centre of its bbox)
    <g data-part="arm-l/r"> left / right sleeve + fist (pivot = shoulder seam;
                            the shoulder cap above the seam stays in base)
    <g data-part="arm-back"> static inner 16px strip behind each arm; fills the
                            walk-swing gap, hidden during big gestures
    <g data-part="strand">  the side lock that lies in FRONT of the girl's
                            right sleeve, drawn after the arms so it does not
                            rotate with the arm (girl only)
    <g data-part="eye-l/r"> left / right eye (scaled on the Y axis to blink)

Geometry is *detected* from the grid, not hand-typed:
    eyes  : dark + saturated blobs in the upper half, paired by mirror symmetry
    hip   : first row of the continuous background gap between the two legs

Arm / strand boundaries are the one hand-traced part (SLEEVE / STRAND below):
the sleeve and the hoodie body share the same palette, so there is no colour
threshold that can tell them apart.  The polygons follow the visible armhole /
side seams; see review/2026-11-04-arms-split/README.md for the measurements.

Everything else (rect merge, per-colour paths) is unchanged from task-1.
"""
import json, os, re
import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(T, "data")
TEMPLATE = os.path.join(T, "page", "template.html")
OUT = os.path.join(T, "index.html")

CHARS = (("girl", "粉发猫耳少女"), ("boy", "蓝发猫耳少年"))


# ------------------------------------------------------------------ palette
def palette_arrays(palette):
    rgb = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in palette], float)
    lum = rgb @ np.array([0.299, 0.587, 0.114])
    sat = (rgb.max(1) - rgb.min(1)) / np.maximum(rgb.max(1), 1)
    return rgb, lum, sat


# --------------------------------------------------------------- detection
def detect_eyes(rows, lum, sat):
    g = np.asarray(rows)
    H, W = g.shape
    l = np.where(g >= 0, lum[np.maximum(g, 0)], 999)
    s = np.where(g >= 0, sat[np.maximum(g, 0)], 0)
    cand = (g >= 0) & (l < 120) & (s > 0.35)
    cand[:int(H * 0.10)] = False
    cand[int(H * 0.52):] = False
    lab, _ = ndimage.label(cand)

    boxes = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        if sl is None:
            continue
        area = int((lab[sl] == i).sum())
        y0, y1 = sl[0].start, sl[0].stop
        x0, x1 = sl[1].start, sl[1].stop
        if area >= 25 and (x1 - x0) >= 0.05 * W and (y1 - y0) >= 0.018 * H:
            boxes.append(dict(area=area, x0=x0, y0=y0, x1=x1, y1=y1))

    best = None
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if abs(a["area"] - b["area"]) > 0.6 * max(a["area"], b["area"]):
                continue
            sym = abs((a["x0"] + a["x1"]) / 2 + (b["x0"] + b["x1"]) / 2 - W)
            sym += abs(a["x0"] - (W - b["x1"])) + abs(a["x1"] - (W - b["x0"]))
            dy = abs(a["y0"] - b["y0"]) + abs(a["y1"] - b["y1"])
            if sym > 12 or dy > 10:
                continue
            score = sym * 2 + dy + abs(a["area"] - b["area"]) / 20
            if best is None or score < best[0]:
                best = (score, a, b)
    if best is None:
        raise RuntimeError("could not pair the eyes")
    a, b = best[1], best[2]
    if a["x0"] > b["x0"]:
        a, b = b, a

    # both eyes share one y-range: they must collapse onto the same line
    y0 = max(0, min(a["y0"], b["y0"]) - 2)
    y1 = min(H, max(a["y1"], b["y1"]) + 2)
    # ... and are mirrored around the sprite axis so the blink stays symmetric
    xl0 = max(0, a["x0"] - 2)
    xl1 = min(W // 2, a["x1"] + 2)
    xr0 = max(W // 2, b["x0"] - 2)
    xr1 = min(W, b["x1"] + 2)
    return (xl0, y0, xl1, y1), (xr0, y0, xr1, y1)


def detect_hip(rows):
    g = np.asarray(rows)
    H, W = g.shape
    band = g[:, int(W * 0.44):int(W * 0.56)]
    gap = (band < 0).sum(axis=1) >= 2
    for y in range(int(H * 0.5), H - 24):
        if gap[y] and gap[y:y + 24].mean() >= 0.6:
            return max(0, y - 2)
    return int(H * 0.68)


# 袖子 / 拳头的硬边界（手调；单位=格，顺序绕一圈）。
# 和旧版（v2）最大的区别：v2 先找"亮色连通域"再整块取走，连通域会绕过多边形，
# 把肩上的衣服、以及少女右侧盖在袖子上的那缕头发一起卷进手臂组 —— 抬手时
# 衣服/头发跟着走，看起来就是"手臂和衣服粘在一起"。
# 现在多边形本身是硬边界：只取多边形内的不透明像素，再膨胀 1 格带上袖口描边。
# 上沿就是袖子/肩片的缝线；缝线以上留在 base 里，抬手时正好当肩片盖住关节。
def _spans_to_mask(h, w, spans):
    m = np.zeros((h, w), bool)
    for y, x0, x1 in spans:
        m[int(y), int(x0):int(x1)] = True
    return m


def arm_layers(name, rows, lum, sat):
    """读取 data/arms.json 的逐格手工掩码，返回 (masks, grids, strand, underlays)。

    masks    : 只含袖身/袖山/袖口/拳头/袖口蝴蝶结；前襟和它的蝴蝶结不在里面。
    grids    : 手臂组自己的像素；少女右侧被头发压住的带子用袖色填平。
    strand   : 画在手臂之上的侧发。
    underlays: 手臂后面、被袖子遮住的那条衣服侧边；按格补在 base 上，
               抬手时露出来的是衣服，不是背景/洞。
    """
    g = np.asarray(rows)
    H, W = g.shape
    cfg = json.load(open(os.path.join(DATA, "arms.json"), encoding="utf-8"))[name]
    masks, grids, underlays = {}, {}, {}
    for side in ("arm-l", "arm-r"):
        c = cfg["arms"][side]
        m = _spans_to_mask(H, W, c["spans"])
        grid = np.where(m, g, -1).astype(np.int32)
        fill = _spans_to_mask(H, W, c.get("fill", []))
        fc = int(c.get("fill_color", -1))
        if fc >= 0 and fill.any():
            grid[fill] = fc
        masks[side] = m
        grids[side] = grid
        underlays[side] = c.get("underlay", [])
    strand = _spans_to_mask(H, W, cfg["strand"]["spans"])
    return masks, grids, strand, underlays


def detect_chin(eyes, hip):
    """Approximate jaw line: just below the eyes, before the neck.
    Region classification only needs a stable head/torso split."""
    eye_h = eyes[0][3] - eyes[0][1]
    return int(min(hip * 0.62, eyes[0][3] + 1.5 * eye_h))


def blush_rects(eyes):
    """Two little blush patches on the cheeks (shown on reactions only).
    Anchored to the eye boxes, not to the chin: half an eye-height below."""
    out = []
    for x0, y0, x1, y1 in eyes:
        cx = (x0 + x1) // 2
        w = max(6, int((x1 - x0) * 0.5))
        top = y1 + int((y1 - y0) * 0.55)
        for dy in range(3):
            inset = (0, 1, 0)[dy]
            out.append((cx - w // 2 + inset, top + dy, w - inset * 2, 1))
    return out


def nearest_palette(palette, rgb_all, rgb):
    d = ((rgb_all - np.asarray(rgb, float)) ** 2).sum(1)
    return int(d.argmin())


def eye_patch(rows, palette, rgb, box):
    """Skin to sit *behind* an eye, so blinking closes onto skin.

    For every column of the eye box we find the real cell just above the eye
    (colour shaded by the bangs) and just below (cheek), smooth both endpoint
    sequences horizontally (mode over +/- 4 columns, so individual hair strands
    don't turn into stripes), then interpolate vertically and snap the result to
    the palette.  The lid therefore keeps the face's own vertical shading.
    """
    g = np.asarray(rows)
    H, W = g.shape
    x0, y0, x1, y1 = box
    n = x1 - x0

    def nearest(x, y, step):
        for yy in range(y, y + step * 24, step):
            if not (0 <= yy < H):
                break
            if g[yy, x] >= 0:
                return int(g[yy, x])
        return None

    tops = [nearest(x, y0 - 1, -1) for x in range(x0, x1)]
    bots = [nearest(x, y1, +1) for x in range(x0, x1)]

    def smooth(seq):
        out = []
        for i in range(n):
            window = [v for v in seq[max(0, i - 4):i + 5] if v is not None]
            if window:
                vals, cnts = np.unique(window, return_counts=True)
                out.append(int(vals[cnts.argmax()]))
            else:
                out.append(None)
        return out

    tops, bots = smooth(tops), smooth(bots)
    fill = next((v for v in bots if v is not None),
                next((v for v in tops if v is not None), None))
    if fill is None:
        return [[-1] * W for _ in range(H)]

    grid = [[-1] * W for _ in range(H)]
    for i in range(n):
        top = tops[i] if tops[i] is not None else (bots[i] if bots[i] is not None else fill)
        bot = bots[i] if bots[i] is not None else top
        x = x0 + i
        for yy in range(y0, y1):
            t = (yy - y0 + 0.5) / (y1 - y0)
            c = rgb[top] * (1 - t) + rgb[bot] * t
            grid[yy][x] = int(((rgb - c) ** 2).sum(1).argmin())
    return grid


def skin_color(rows, lum, sat, box):
    """Skin colour just *above* the eye box (forehead / nose bridge).
    Sampling left/right would pick up the hair, sampling below picks up blush."""
    g = np.asarray(rows)
    x0, y0, x1, y1 = box
    band = g[max(0, y0 - 8):y1 + 6, max(0, x0 - 4):x1 + 4]
    vals = band[band >= 0]
    vals = vals[(lum[vals] > 205) & (sat[vals] < 0.16)]
    if vals.size == 0:
        vals = band[band >= 0]
    if vals.size == 0:
        return int(np.bincount(g[g >= 0].ravel()).argmax())
    return int(np.bincount(vals).argmax())


# ------------------------------------------------------------- rectangles
def to_rects(rows):
    h, w = len(rows), len(rows[0])
    covered = [[False] * w for _ in range(h)]
    rects = []
    for y in range(h):
        x = 0
        while x < w:
            v = rows[y][x]
            if v < 0 or covered[y][x]:
                x += 1
                continue
            x2 = x
            while x2 + 1 < w and rows[y][x2 + 1] == v and not covered[y][x2 + 1]:
                x2 += 1
            y2 = y
            while y2 + 1 < h:
                if any(rows[y2 + 1][xx] != v or covered[y2 + 1][xx] for xx in range(x, x2 + 1)):
                    break
                y2 += 1
            for yy in range(y, y2 + 1):
                for xx in range(x, x2 + 1):
                    covered[yy][xx] = True
            rects.append([x, y, x2 - x + 1, y2 - y + 1, v])
            x = x2 + 1
    return rects


def cut(rect, box):
    """split rect (x,y,w,h,v) into (inside, [outside pieces]).
       `box` is (x0, y0, x1, y1) in cell coordinates, half-open."""
    x, y, w, h, v = rect
    x1, y1 = x + w, y + h
    bx0, by0, bx1, by1 = box
    ix0, iy0 = max(x, bx0), max(y, by0)
    ix1, iy1 = min(x1, bx1), min(y1, by1)
    if ix0 >= ix1 or iy0 >= iy1:
        return None, [rect]
    inside = [ix0, iy0, ix1 - ix0, iy1 - iy0, v]
    rest = []
    if iy0 > y:
        rest.append([x, y, w, iy0 - y, v])
    if iy1 < y1:
        rest.append([x, iy1, w, y1 - iy1, v])
    if ix0 > x:
        rest.append([x, iy0, ix0 - x, iy1 - iy0, v])
    if ix1 < x1:
        rest.append([ix1, iy0, x1 - ix1, iy1 - iy0, v])
    return inside, rest


def split_parts(rects, eyes, hip, width):
    """assign every rectangle to base / leg--l|r / eye--l|r"""
    parts = {"base": [], "leg--l": [], "leg--r": [], "eye--l": [], "eye--r": []}
    eyes = [("eye--l", eyes[0]), ("eye--r", eyes[1])]
    half = width / 2.0
    queue = list(rects)
    while queue:
        r = queue.pop()
        for part, box in eyes:
            inside, rest = cut(r, box)
            if inside:
                parts[part].append(inside)
                queue.extend(rest)
                break
        else:
            if r[1] + r[3] <= hip:                 # fully above the hip
                parts["base"].append(r)
                continue
            above, below = cut(r, (0, 0, width, hip)) if r[1] < hip else (None, [r])
            if above:
                parts["base"].append(above)
            for piece in below:
                left, rest = cut(piece, (0, 0, int(np.ceil(half)), 10 ** 6))
                if left:
                    parts["leg--l"].append(left)
                for rr in rest:                     # right half
                    if rr[2] > 0:
                        parts["leg--r"].append(rr)
    return parts


def paths(rects, palette):
    buckets = {}
    for x, y, w, h, v in rects:
        buckets.setdefault(v, []).append(f"M{x} {y}h{w}v{h}h-{w}z")
    return [(palette[v], "".join(d)) for v, d in sorted(buckets.items())]


def group(name, rects, palette, cls):
    body = "".join(f'<path fill="{c}" d="{d}"/>' for c, d in paths(rects, palette))
    return (f'<g data-part="{name}" class="{cls}">{body}</g>')


def build(name, label):
    with open(os.path.join(DATA, f"{name}.json"), encoding="utf-8") as f:
        data = json.load(f)
    rows, palette = data["rows"], data["palette"]
    W, H = data["width"], data["height"]
    rgb, lum, sat = palette_arrays(palette)

    eyes = detect_eyes(rows, lum, sat)
    hip = detect_hip(rows)
    chin = detect_chin(eyes, hip)
    face_cx = (eyes[0][0] + eyes[1][2]) // 2
    face_cy = (eyes[0][1] + eyes[0][3]) // 2
    skin = palette[skin_color(rows, lum, sat, eyes[0])]

    rects = to_rects(rows)

    # 手臂：先按袖子边界从网格里切出来，再用切完的网格算 base/腿/眼
    masks, arm_grids, strand, underlays = arm_layers(name, rows, lum, sat)
    g = np.asarray(rows)
    body_grid = g.copy()
    for m in masks.values():
        body_grid = np.where(m, -1, body_grid)
    # 补全被袖子遮住的衣服侧边：只补在手臂掩码里面，待机时被手臂盖住
    for spans in underlays.values():
        for y, a, b, c in spans:
            body_grid[int(y), int(a):int(b)] = int(c)
    arm_parts = {k: to_rects(v.tolist()) for k, v in arm_grids.items()}
    strand_parts = to_rects(np.where(strand, g, -1).tolist()) if strand.any() else []
    parts = split_parts(to_rects(body_grid.tolist()), eyes, hip, W)

    # base: skin strip under each eye first (so a blink closes onto skin),
    # then everything else
    patch = ""
    for box in eyes:
        grid = eye_patch(rows, palette, rgb, box)
        for x, y, w, h, v in to_rects(grid):
            patch += f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{palette[v]}"/>'

    base = patch + "".join(f'<path fill="{c}" d="{d}"/>' for c, d in paths(parts["base"], palette))

    # 脸红：不参与走路/眨眼，只在被点击时淡入
    blush_colour = "#ff6f9e" if name == "girl" else "#ff8a8a"
    blush = ('<g data-part="blush" class="part part--blush">'
             + "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{blush_colour}"/>'
                       for x, y, w, h in blush_rects(eyes))
             + '</g>')

    svg = "\n      ".join([
        f'<svg class="sprite" viewBox="0 0 {W} {H}" shape-rendering="crispEdges"',
        f'         role="img" aria-label="{label}像素立绘"',
        f'         data-char="{name}" data-width="{W}" data-height="{H}" data-hip="{hip}" data-chin="{chin}"',
        f'         data-face="{face_cx},{face_cy}"',
        f'         data-eye-l="{",".join(map(str, eyes[0]))}" data-eye-r="{",".join(map(str, eyes[1]))}">',
        # legs FIRST: when they swing, the skirt (in base) covers the hip edge
        f'      {group("leg-l", parts["leg--l"], palette, "part part--leg leg leg--l")}',
        f'      {group("leg-r", parts["leg--r"], palette, "part part--leg leg leg--r")}',
        f'      <g data-part="base" class="part part--base">{base}</g>',
        f'      {group("arm-l", arm_parts["arm-l"], palette, "part part--arm arm arm--l")}',
        f'      {group("arm-r", arm_parts["arm-r"], palette, "part part--arm arm arm--r")}',
        # 压在袖子前面的一缕侧发：必须画在手臂之后，否则抬手时会被袖子盖住
        f'      {group("strand", strand_parts, palette, "part part--strand strand") if strand_parts else ""}',
        f'      {group("eye-l", parts["eye--l"], palette, "part part--eye eye eye--l")}',
        f'      {group("eye-r", parts["eye--r"], palette, "part part--eye eye eye--r")}',
        blush,
        "    </svg>",
    ])

    meta = dict(name=name, width=W, height=H, hip=hip, chin=chin, eyes=eyes, skin=skin,
                rects={k: len(v) for k, v in parts.items()},
                arm_rects={k: len(v) for k, v in arm_parts.items()},
                strand_rects=len(strand_parts))
    print(f"{name}: {W}x{H} hip={hip} chin={chin} eyes={eyes} skin={skin} "
          f"rects={{base:{meta['rects']['base']}, leg:{len(parts['leg--l'])}/{len(parts['leg--r'])}, "
          f"arm:{len(arm_parts['arm-l'])}/{len(arm_parts['arm-r'])}, strand:{len(strand_parts)}, "
          f"eye:{len(parts['eye--l'])}/{len(parts['eye--r'])}}}")
    return svg, meta


def main():
    sprites, metas = {}, {}
    for name, label in CHARS:
        sprites[name], metas[name] = build(name, label)
    with open(TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    page = re.sub(r"<!--\s*\{\{GIRL\}\}\s*-->", lambda m: sprites["girl"], page)
    page = re.sub(r"<!--\s*\{\{BOY\}\}\s*-->", lambda m: sprites["boy"], page)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page)
    with open(os.path.join(DATA, "parts.json"), "w", encoding="utf-8") as f:
        json.dump(metas, f, indent=1)
    print(f"index.html -> {len(page) // 1024} KB")


if __name__ == "__main__":
    main()
