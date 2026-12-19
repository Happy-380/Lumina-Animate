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
import deform_mesh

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


def behind_fill(grid, holes, palette, rgb, lum, W, H, cx=None, src=None,
                hair_tone=None, reach=14):
    """肢体下面那层像素（task-6）。

    手臂/腿是从 base 里挖出来的，转到别处以后原位置就是空的 —— 抬手会露出页面
    背景。这里铺一层“背景板”，只有肢体挪开时才看得见，静止时被肢体完全盖住。

    做法：每行取洞左右两侧最近的一格非描边颜色，左半铺左、右半铺右，
    再做 11 行竖直中值压掉逐行跳色，最后就近量化回调色板。

    2026-12-14 反馈：少女袖子后面是头发，但靠外那一侧正好是深一档的发色
    `#b55e76`（亮度 123 < 150，被当成“描边”剔掉了）—— 6 格里一格都不合格，
    只能退回另一侧（白色连衣裙），于是补出来的头发比旁边的头发浅一截。
    现在 `side_colour()` 先在 6 格内找非描边色；找不到就再往外看 `reach` 格，
    允许收 `hair_tone`（= 头发色：够艳、偏红、亮度 100~175）里的深发色。
    少年是蓝发（R < G），`hair_tone` 里一个都没有，他的补板一像素不变。

    试过但更差的方案（放大都看得出来，别再走）：
      * 按行镜面填充（把边界外侧折进洞里）：头发纹理对了，但会把袖子的轮廓线
        反复折进去，变成万花筒；中心对称镜像同理（另一侧正好也是洞）；
      * 横向拉普拉斯扩散：描边参与平均 → 灰紫脏斑；
      * 以身体中线为轴取“远侧”同部位：每列取到的东西不一样 → 横条纹。
    这套画里“手后面到底是什么”本来就没画，平滑铺色是唯一不抢戏的答案。
    """
    hole = np.zeros((H, W), bool)
    for m in holes:
        hole |= m
    if not hole.any():
        return np.full((H, W), -1, np.int32)

    # 补板往里收一格：洞的最外圈贴在肢体轮廓上，填到那儿会在待机时从肢体边缘
    # 漏出 1px（实测 84 个像素）。收进来以后静止画面和 task-5 完全一致（0 差）。
    inner = hole.copy()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        shifted = np.zeros_like(hole)
        shifted[max(0, dy):H + min(0, dy), max(0, dx):W + min(0, dx)] =             hole[max(0, -dy):H + min(0, -dy), max(0, -dx):W + min(0, -dx)]
        inner &= shifted
    hole = inner

    dark = np.array([l < 150 for l in lum], bool)
    field = np.full((H, W, 3), np.nan, np.float32)
    ok = (grid >= 0) & ~dark[np.where(grid >= 0, grid, 0)]
    srcg = grid if src is None else src

    def side_colour(y, x0, step):
        for x in range(x0, x0 + 6 * step, step):
            if 0 <= x < W and ok[y, x]:
                return rgb[grid[y, x]].astype(np.float32)
        if hair_tone is not None:
            # 靠外那一侧是深一档的头发：往外多看几格，收头发色
            for x in range(x0, x0 + reach * step, step):
                if 0 <= x < W:
                    v = srcg[y, x]
                    if v >= 0 and hair_tone[v] and not hole[y, x]:
                        return rgb[v].astype(np.float32)
        return np.full(3, np.nan, np.float32)

    for y in range(H):
        xs = np.where(hole[y])[0]
        if not xs.size:
            continue
        a, b = int(xs.min()), int(xs.max())
        left = side_colour(y, max(0, a - 1), -1)
        right = side_colour(y, min(W - 1, b + 1), 1)
        mid = (a + b) // 2
        for x in range(a, b + 1):
            pick = left if x <= mid else right
            if np.isnan(pick).any():
                pick = right if np.isnan(left).any() else left
            field[y, x] = pick

    win = 11
    half = win // 2
    pad = np.pad(field, ((half, half), (0, 0), (0, 0)), mode="edge")
    med = np.nanmedian(np.stack([pad[i:i + H] for i in range(win)]), axis=0)
    field[hole] = med[hole]

    idx = np.where(hole & ~np.isnan(field[:, :, 0]))
    target = field[idx]
    d = ((rgb[None, :, :] - target[:, None, :]) ** 2).sum(2)
    out = np.full((H, W), -1, np.int32)
    out[idx] = d.argmin(1)
    return out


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


def eye_mask(rows, lum, sat, box):
    """眼睛的**轮廓**（不是长方形盒子）：睫毛线 + 虹膜 + 眼白。

    盒子里还有刘海 —— 那部分是头发，不能跟着眼睛转/眨眼，所以要按轮廓切。

    2026-12-14 反馈①：旧的种子阈值是 `lum < 168`，暗粉 / 暗蓝的刘海（少女的
    #b55e76 亮度 123、少年的 #557fa7 亮度 121）也算种子，闭运算 + 膨胀 2 格以后
    整缕头发都被卷进眼睛组 —— 一眨眼就把头发压扁，“眼睛动画带走了周边像素”。
    现在按颜色把眼睛和头发彻底分开：
        ① 种子只收睫毛线 + 虹膜：`lum < 110`（两只角色的头发都在 120 以上）；
        ② 只留最大的那一块（头发是细线，会被拆成小块丢掉）；
        ③ 补洞（眼白 / 高光 / 粉色虹膜），只向外长 1 格；
        ④ 向外长出来的那一圈里不收「亮且带色」的像素（= 头发）。
    眼睛组从此只有眼睛，头发留给 base —— 眨眼 / 眯眼 / 视线怎么动都不碰头发。
    """
    g = np.asarray(rows)
    H, W = g.shape
    x0, y0, x1, y1 = box
    sub = g[y0:y1, x0:x1]
    idx = np.maximum(sub, 0)
    l = np.where(sub >= 0, lum[idx], 999.0)
    s_ = np.where(sub >= 0, sat[idx], 0.0)
    hair = (l > 110) & (s_ > 0.33)          # 头发比睫毛亮且更艳（皮肤几乎不带色）
    seed = (sub >= 0) & (l < 110) & ~hair
    if not seed.any():
        return np.zeros((H, W), bool)
    lab, n = ndimage.label(seed, np.ones((3, 3)))
    if n > 1:
        sizes = ndimage.sum(seed, lab, np.arange(1, n + 1))
        seed = lab == (1 + int(np.argmax(sizes)))
    m = ndimage.binary_fill_holes(seed)
    m = ndimage.binary_dilation(m, np.ones((3, 3)), iterations=1) & (~hair | m)
    out = np.zeros((H, W), bool)
    out[y0:y1, x0:x1] = m
    return out


def cut_mask(rect, mask):
    """一个矩形按逐像素掩码切成 (mask 内, mask 外) 两组矩形（按行扫）。"""
    x, y, w, h, v = rect
    inside, outside = [], []
    for yy in range(y, y + h):
        row = mask[yy, x:x + w]
        if not row.any():
            outside.append((x, yy, w, 1, v))
            continue
        cx = 0
        xs = np.where(row)[0]
        start = prev = int(xs[0])
        for xx in list(xs[1:]) + [None]:
            if xx is not None and int(xx) == prev + 1:
                prev = int(xx)
                continue
            if start > cx:
                outside.append((x + cx, yy, start - cx, 1, v))
            inside.append((x + start, yy, prev - start + 1, 1, v))
            cx = prev + 1
            if xx is not None:
                start = prev = int(xx)
        if cx < w:
            outside.append((x + cx, yy, w - cx, 1, v))
    return [r for r in inside if r[2] > 0], [r for r in outside if r[2] > 0]


def eye_patch(rows, palette, rgb, box, mask=None, skin=None):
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
            if g[yy, x] < 0:
                continue
            if skin is not None and not skin[yy, x]:
                continue          # only skin colours; hair pink must not leak in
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

    # task-6: 纯白(#ffffff)只属于眼白/高光，出现在笑容眯眼时露出的垫片上
    # 会变成一块刺眼的白斑。换成本行里最常见的那个非纯白颜色。
    white = [i for i, c in enumerate(palette)
             if tuple(int(c[j:j + 2], 16) for j in (1, 3, 5)) == (255, 255, 255)]
    for yy in range(y0, y1):
        row = [v for v in grid[yy][x0:x1] if v >= 0 and v not in white]
        if not row:
            continue
        keep = int(np.bincount(row).argmax())
        for x in range(x0, x1):
            if grid[yy][x] in white:
                grid[yy][x] = keep
    # 只保留眼睛轮廓里面的格子（盒子里剩下的刘海/脸颊不进垫片）
    if mask is not None:
        for yy in range(H):
            for x in range(W):
                if grid[yy][x] >= 0 and not mask[yy, x]:
                    grid[yy][x] = -1
    return grid


def lid_frames(palette, box, mask, pad, ink, skin_i, H, W, notskin=None):
    """Three eyelid frames for one eye: rects of palette indices, absolute coords.

    2026-12-14 feedback (1): action blinks no longer squash the eye
    (`scale: 1 .07` squeezed the whole group into a line -- it "jumped" and the
    edge exposed the pad).  Instead we draw the lid pixel by pixel:
        half   -- top 3 rows of the eye become skin, a 1px lash line on the edge;
        closed -- the whole eye becomes skin + one closed-eye line;
        doze   -- the sleepy version: line lower, one gentle sag.

    Skin comes from the eye pad (same colours as the face); the line uses the
    darkest swatch in the drawing (the original lash colour: #6a3f48 girl,
    #364e68 boy).

    Three contours are used on purpose:
      * `fbot_raw` (the mask itself) decides where the line sits -- the lash
        line's own height, so the lid reads like a lid;
      * `fbot` (grown over `notskin` pixels, max 3 rows) decides how much skin
        is painted -- the boy's lighter lower iris is not in the mask, and a
        closed lid must cover it too;
      * `body` (the tall, contiguous columns) decides how wide the line is --
        the lash tips stick out 2-5px beyond the eye and a line through them
        looks like a stray brow.
    """
    x0, y0, x1, y1 = box
    cols = np.where(mask.any(0))[0]
    if not cols.size:
        return {}
    cols = np.arange(cols.min(), cols.max() + 1)
    top = np.full(len(cols), -1)
    bot = np.full(len(cols), -1)
    for i, x in enumerate(cols):
        ys = np.where(mask[:, x])[0]
        if ys.size:
            top[i], bot[i] = int(ys.min()), int(ys.max())

    def flat(a):
        out = a.copy()
        for i in range(len(a)):
            w = [int(v) for v in a[max(0, i - 2):i + 3] if v >= 0]
            if w:
                out[i] = int(np.median(w))
        return out

    ftop, fbot_raw = flat(top), flat(bot)
    height = np.where(top >= 0, bot - top, 0)
    # tallest contiguous run of columns = the eye itself (lash tips are short)
    thr = max(3, int(round(0.55 * float(height.max()))))
    sel = height >= thr
    body = np.zeros_like(sel)
    run_start = None
    best = (0, 0)
    for i, v in enumerate(sel):
        if v and run_start is None:
            run_start = i
        if run_start is not None and (not v or i == len(sel) - 1):
            end = i if (v and i == len(sel) - 1) else i - 1
            if end - run_start > best[1] - best[0]:
                best = (run_start, end)
            run_start = None
    body[best[0]:best[1] + 1] = sel[best[0]:best[1] + 1]
    if not body.any():
        body = top >= 0

    # grow the *painted* area (never the eye group) over the non-skin pixels
    if notskin is not None:
        for i, x in enumerate(cols):
            if bot[i] < 0:
                continue
            y = int(bot[i]) + 1
            while y <= min(y1 - 1, int(bot[i]) + 3) and notskin[y, x]:
                bot[i] = y
                y += 1
    fbot = flat(bot)

    def skin(x, y):
        v = pad[y][x] if 0 <= y < H and 0 <= x < len(pad[y]) else -1
        return int(v) if v >= 0 else int(skin_i)

    def blank():
        return np.full((H, W), -1, int)

    # one smooth line height for the whole eye: the median contour of the mask,
    # so a single stray pixel cannot tilt it.
    cx = (float(cols.min()) + float(cols.max())) * 0.5
    hw = max(1.0, (float(cols.max()) - float(cols.min())) * 0.5)
    t_med = int(round(float(np.median(ftop[body]))))
    b_med = int(round(float(np.median(fbot_raw[body]))))
    span = max(1, b_med - t_med)

    frames = {}

    # ---- half: upper lid comes down 3px
    g = blank()
    for i, x in enumerate(cols):
        t, b = int(ftop[i]), int(fbot[i])
        if t < 0 or b < t:
            continue
        cut = min(b, t + 3)
        for y in range(t, cut):
            g[y, x] = skin(x, y)
        g[cut, x] = ink
    frames['half'] = to_rects(g.tolist())

    # ---- closed / doze: whole eye -> skin, plus one closed-eye line
    for name, frac, extra, sag_amp in (('closed', 0.5, 0, 0.0), ('doze', 0.62, 0, 1.0)):
        g = blank()
        for i, x in enumerate(cols):
            t, b = int(ftop[i]), int(fbot[i])
            if t < 0 or b < t:
                continue
            for y in range(t, b + 1):
                g[y, x] = skin(x, y)
            if not body[i]:
                continue
            u = (float(x) - cx) / hw
            y = t_med + int(round(frac * span)) + extra
            y += int(round(sag_amp * (1.0 - u * u)))
            y = max(int(ftop[i]), min(y, int(fbot[i]) - 1))
            for k in range(2):          # 2 rows all the way: 1 row breaks on every step
                if y + k < H:
                    g[y + k, x] = ink
        frames[name] = to_rects(g.tolist())
    return frames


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


# ---------------------------------------------------------------- task-5
# 每条肢体再沿一个水平面切一刀：上臂/下臂、大腿/小腿。
# 下半段**嵌套**在上半段里：上半段绕肩/髋转时会把下半段一起带走（骨骼链），
# 下半段自己再绕肘/膝转。SEG_SPLIT 是缝在肢体长度上的位置，SEG_OVERLAP 是
# 下半段向上多吃几行，弯十几度也不会露出缝。
SEG_SPLIT = {"arm": 0.55, "leg": 0.45}
SEG_OVERLAP = 2


def seg_row(mask, frac):
    """肢体掩码里的分割行：top + frac * (bottom - top)"""
    ys = np.where(mask.any(1))[0]
    top, bot = int(ys.min()), int(ys.max())
    return int(round(top + frac * (bot - top)))


def rows_slice(grid, lo, hi):
    """只保留 [lo, hi) 行，其余置 -1"""
    out = np.full_like(grid, -1)
    out[max(lo, 0):max(hi, 0)] = grid[max(lo, 0):max(hi, 0)]
    return out


def seam_pivot(mask, row):
    """关节坐标 = 缝那一行上掩码的中点"""
    for y in (row, row - 1, row + 1):
        if 0 <= y < mask.shape[0]:
            xs = np.where(mask[y])[0]
            if xs.size:
                return int(round((xs.min() + xs.max()) / 2)), int(row)
    return 0, int(row)


def foot_split(mask, grid, rgb, lum, min_rows=5, max_rows=24, search=18):
    """task-6: 自动认鞋 —— 返回 (鞋口行, 轴点, 鞋底角, 鞋掩码)。

    为什么之前几版都不行，记在这儿免得重走：
      * 按“整行主色”走 —— 这套画每行有 7~11 种颜色（抖动 + 抗锯齿），主色一直在跳；
      * 按饱和度走 —— 少女的袜子本身就是淡粉，跟粉鞋区分不开；
      * 按颜色跳变最大的一行 —— 最大的跳变永远是**鞋底那道深色边**，不是鞋口。
    现在用的是**分段判别（Fisher）**：把“候选鞋口 c 以下（不含鞋底 4 行）”
    和“c 以上 6 行”当成两段，算

        score = 两段均值差 / (两段内部离散度 + 8)

    取分数最大的 c。鞋底那 4 行永远不参与，所以深色鞋底不会把边界拉到底部；
    两段的内部离散度一进分母，混着袜子和鞋的候选行自然被压低。
    少女 → 345（白袜/粉鞋），少年 → 333（蓝裤/白鞋），左右腿一致，不需要按角色调参。

    轴点放**鞋口**（踝）：绕鞋口转，鞋永远长在腿上不会错开；配合 js/feet.js
    把鞋的世界角度归零，鞋面就一直是水平的。鞋底角只做诊断（素材歪没歪）。
    """
    ys = np.where(mask.any(1))[0]
    if not ys.size:
        return None
    bottom, top = int(ys.max()), int(ys.min())

    def row_colour(y):
        vals = grid[y][mask[y]]
        vals = vals[vals >= 0]
        return rgb[vals].mean(0) if vals.size else None

    best = None
    for c in range(bottom - search, bottom - 5):
        if c - 6 < top:
            continue
        below = [row_colour(y) for y in range(c, bottom - 3)]
        above = [row_colour(y) for y in range(c - 6, c)]
        below = np.array([v for v in below if v is not None])
        above = np.array([v for v in above if v is not None])
        if len(below) < 3 or len(above) < 3:
            continue
        between = float(np.abs(below.mean(0) - above.mean(0)).max())
        within = float(below.std(0).mean() + above.std(0).mean())
        score = between / (within + 8.0)
        if best is None or score > best[1]:
            best = (c, score)
    if best is None:
        return None

    ankle = best[0]
    ankle = min(ankle, bottom - min_rows + 1)
    ankle = max(ankle, bottom - max_rows + 1, top)

    foot = np.zeros_like(mask)
    foot[ankle:bottom + 1] = mask[ankle:bottom + 1]
    xs = np.where(mask[ankle])[0]
    if not xs.size:
        xs = np.where(foot.any(0))[0]
    pivot = (int(round((xs.min() + xs.max()) / 2.0)), int(ankle))

    pts = []
    for x in np.where(foot.any(0))[0]:
        yy = np.where(foot[:, x])[0]
        if yy.size:
            pts.append((float(x), float(yy.max())))
    angle = 0.0
    if len(pts) >= 6:
        px = np.array([p[0] for p in pts])
        py = np.array([p[1] for p in pts])
        px = px - px.mean()
        denom = (px * px).sum()
        if denom > 1e-6:
            angle = float(np.degrees(np.arctan2((px * (py - py.mean())).sum(), denom)))
    return ankle, pivot, angle, foot


def limb_group(name_up, name_lo, up_rects, lo_rects, palette, up_cls, lo_cls, lo_style="", seam="",
               foot=""):
    """上半段 <g> 里嵌下半段：DOM 顺序 = 绘制顺序 = 变换继承。

    lo_style 里写死下半段的轴（view-box 的格子坐标 = 肘 / 膝）。
    用 fill-box 在这里不可靠：嵌套组的 fill-box 在某些浏览器里按 view-box 算，
    结果绕 viewBox 的中心转，整条小臂飞出去（见 NOTES §4.2）。
    seam 是这条接缝的网格：镶在上段里、下段之前，所以它跟着肩/髖一起转，
    再按自己的权重跟下段走。
    """
    up = "".join(f'<path fill="{c}" d="{d}"/>' for c, d in paths(up_rects, palette))
    lo = "".join(f'<path fill="{c}" d="{d}"/>' for c, d in paths(lo_rects, palette))
    style = f' style="{lo_style}"' if lo_style else ""
    return (f'<g data-part="{name_up}" class="{up_cls}">{up}{seam or ""}'
            f'<g data-part="{name_lo}" class="{lo_cls}"{style}>{lo}{foot}</g></g>')

def split_parts(rects, eyes, hip, width, masks=None):
    """assign every rectangle to base / leg--l|r / eye--l|r

    `masks`（可选）是两只眼睛的逐像素轮廓：有就按轮廓切，没有就退回旧的矩形盒子。
    按轮廓切的好处：盒子里那部分刘海留在 base，眨眼 / 转头时它不会跟着眼睛一起
    缩放、也不会露出底下的皮肤垫片。
    """
    parts = {"base": [], "leg--l": [], "leg--r": [], "eye--l": [], "eye--r": []}
    eyes = [("eye--l", eyes[0]), ("eye--r", eyes[1])]
    half = width / 2.0
    queue = list(rects)
    while queue:
        r = queue.pop()
        for i, (part, box) in enumerate(eyes):
            if masks:
                inside_list, rest = cut_mask(r, masks[i])
            else:
                inside, rest = cut(r, box)
                inside_list = [inside] if inside else []
            if inside_list:
                parts[part].extend(inside_list)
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


def group(name, rects, palette, cls, extra=""):
    body = "".join(f'<path fill="{c}" d="{d}"/>' for c, d in paths(rects, palette))
    return (f'<g data-part="{name}" class="{cls}">{body}{extra}</g>')


def detect_mouth(rows, lum, sat, eyes, chin, face_cx, skin_i):
    """原画里嘴的位置：返回 ((x, y), 逐像素掩码)。

    2026-12-14 反馈：表情的嘴原来钉在 `eyes[0][3] + 2`（眼睛下面 2 格），
    少女的嘴其实在 118~119 行 —— 高了 6 格；选表情时原画的嘴还留在底图上，
    看起来是**两张嘴**。

    找法：脸的中线附近（face_cx ± 11）、眼睛下沿到下巴之间（上 45% 那一段，
    再往下会碰到领子/脖子），比皮肤更暗或更艳的像素 → 最大连通块 = 嘴。
    锚点取这块的包围盒：x 取中心，y 取顶边（表情的偏移都是 dy >= 0 往下画）。
    """
    g = np.asarray(rows)
    H, W = g.shape
    y0 = int(eyes[0][3]) + 1
    y1 = int(eyes[0][3] + 0.45 * (chin - eyes[0][3]))
    x0, x1 = max(0, int(face_cx) - 11), min(W, int(face_cx) + 12)
    out = np.zeros((H, W), bool)
    if y1 <= y0 or x1 <= x0:
        return (int(round(face_cx)), int(eyes[0][3]) + 2), out
    sub = g[y0:y1, x0:x1]
    idx = np.maximum(sub, 0)
    l = np.where(sub >= 0, lum[idx], 999.0)
    s = np.where(sub >= 0, sat[idx], 0.0)
    sl, ss = float(lum[skin_i]), float(sat[skin_i])
    cand = (sub >= 0) & ((l < sl - 6) | (s > ss + 0.03))
    lab, n = ndimage.label(cand, np.ones((3, 3)))
    if not n:
        return (int(round(face_cx)), int(eyes[0][3]) + 2), out
    sizes = ndimage.sum(cand, lab, np.arange(1, n + 1))
    best = 1 + int(np.argmax(sizes))
    ys, xs = np.where(lab == best)
    out[y0:y1, x0:x1] = (lab == best)
    ax = int(round((xs.min() + xs.max()) / 2.0)) + x0
    ay = int(ys.min()) + y0
    return (ax, ay), out


def mouth_cover(rows, palette, lum, skin_i, mask, H, W):
    """表情嘴的皮肤补丁：盖住底图里的原嘴（不然原嘴和表情嘴同时出现）。"""
    g = np.asarray(rows)
    grid = np.full((H, W), -1, int)
    if not mask.any():
        return []
    ring = ndimage.binary_dilation(mask, np.ones((3, 3)), iterations=2) & ~mask
    vals = g[ring & (g >= 0)]
    if vals.size:
        vals = vals[lum[vals] >= 200]
    fill = int(np.bincount(vals).argmax()) if vals.size else int(skin_i)
    grid[mask] = fill
    return to_rects(grid.tolist())


def face_exprs(eyes, face_cx, palette, rows, lum, ink, mouth_index, W, H, painted=None,
               mouth_at=None, mouth_pad=""):
    """task-6: expression art -- the mouth.  (Eyes are shaped in CSS.)

    2026-12-14：嘴的锚点不再是「眼睛下面 2 格」，而是 detect_mouth() 在原画里
    找到的嘴的位置（mouth_at）；`mouth_pad` 是盖住原嘴的皮肤补丁（放在
    mouth 组最前面，只在选表情时由 css/face.css 显示）。
    """
    def rect(x, y, w, h, colour):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{colour}"/>'

    mouths = {
        "natural":  [(0, 0)],
        "joy":      [(-3, 0), (-2, 1), (-1, 1), (0, 1), (1, 1), (2, 1), (3, 0)],
        "sad":      [(-2, 0), (-1, 0), (0, -1), (1, 0), (2, 0)],
        "surprise": [(0, 0), (1, 0), (0, 1), (1, 1), (0, 2), (1, 2)],
        "angry":    [(x, y) for x in range(-2, 3) for y in (0, 1)],
        "shy":      [(-2, 0), (-1, -1), (0, 0), (1, -1), (2, 0)],
    }

    if mouth_at is None:
        mx, my = int(round(face_cx)), eyes[0][3] + 2
    else:
        mx, my = mouth_at
    mouth_svg = []
    painted = painted or {}
    for expr, dots in mouths.items():
        lst = painted.get(expr)
        if lst:
            # 手绘画板：给的就是绝对坐标的 rect，直接用（空的就退回自动嘴型）
            body = "".join(
                f'<rect x="{int(r[0])}" y="{int(r[1])}" width="{max(1, int(r[2]))}" '
                f'height="{max(1, int(r[3]))}" fill="{r[4]}"/>'
                for r in lst if len(r) >= 5)
        else:
            body = "".join(rect(mx + dx, my + dy, 1, 1, palette[mouth_index]) for dx, dy in dots)
        mouth_svg.append(f'<g class="expr" data-expr="{expr}">{body}</g>')
    return "", "", mouth_pad + "".join(mouth_svg)


def build(name, label):
    with open(os.path.join(DATA, f"{name}.json"), encoding="utf-8") as f:
        data = json.load(f)
    rows, palette = data["rows"], data["palette"]
    W, H = data["width"], data["height"]
    rgb, lum, sat = palette_arrays(palette)
    ink = int(np.argmin(lum))          # eyelash colour: the darkest swatch
    # 少女的“深一档发色”（#b55e76 / #e087a0）：偏红、够艳、亮度 100~175。
    # 少年是蓝发（R < G），一个都命中不了 —— 他的补板不受影响。
    _pink = np.array([int(c[1:3], 16) > int(c[3:5], 16) for c in palette], bool)
    hair_tone = (lum >= 100) & (lum < 175) & (sat >= 0.30) & _pink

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
    # task-4: the side lock is its own layer drawn after the arms; the base does
    # not need a duplicate of it (removing it also keeps hair out of the arm seam mesh).
    body_grid[strand] = -1
    arm_parts = {k: to_rects(v.tolist()) for k, v in arm_grids.items()}
    strand_parts = to_rects(np.where(strand, g, -1).tolist()) if strand.any() else []
    # task-7（眼睛）：按眼睛的真实轮廓切，而不是按长方形盒子（盒子里有刘海）。
    # 再给轮廓外镀一圈**皮肤**（skin halo，8 格）：眼睛跟着头骨 / 视线动几像素时，
    # 这圈皮肤会把轮廓的尾巴盖住，所以眼睛永远是完整的；露出来的只是
    # “皮肤盖皮肤”，看不出缝。刘海不在圈里，眨眼不会再把它一起压扁。
    eye_masks = [eye_mask(rows, lum, sat, box) for box in eyes]
    skin_px = (g >= 0) & (lum[np.maximum(g, 0)] > 196) & (sat[np.maximum(g, 0)] < 0.24)
    skin_i = skin_color(rows, lum, sat, eyes[0])
    # Eye pad (skin): what shows through when the eye closes / squints.
    # Sample only skin colours -- the old version took the cell right above the
    # eye, which for the girl is a bang, so the patch came out pink.
    def make_pad(box, mask):
        pad = eye_patch(rows, palette, rgb, box, mask=mask, skin=skin_px)
        if not np.any(np.asarray(pad) >= 0):
            pad = eye_patch(rows, palette, rgb, box, mask=mask)
        return pad

    eye_pads = [make_pad(b, m) for b, m in zip(eyes, eye_masks)]
    halos = []
    for m in eye_masks:
        ring = ndimage.binary_dilation(m, np.ones((3, 3)), iterations=8) & skin_px & ~m
        halos.append(ring)
    parts = split_parts(to_rects(body_grid.tolist()), eyes, hip, W, masks=eye_masks)
    # 皮肤圈**不从 base 里挖走**（它是一层叠加）：挪开时底下还是同一块皮肤。
    # 2026-12-14：它也不再塞进眼睛组 —— 眨眼是给整只眼做 scale，
    # 皮肤圈跟着一起压扁的话就会在眼睛上方糊出一条浅色带（把刘海盖掉）。
    # 现在它是一层单独的 .part--eyehalo：跟着视线 translate，但永远不 scale。
    eye_halos = [to_rects(np.where(h, g, -1).tolist()) for h in halos]

    # ---- 2026-12-13: 编辑器手绘的嘴型 / 眼睛（editor/ + tools/serve.py 写的）
    # data/mouths/<name>.json : {box, exprs:{joy:[[x,y,w,h,"#hex"],...], ...}}
    # data/eyes/<name>.json   : {eyes:[{box, frames:{open,half,closed:[[...]]}}]}
    def painted_rects(lst):
        out = []
        for r in lst or []:
            try:
                x, y, w, h, c = int(r[0]), int(r[1]), int(r[2]), int(r[3]), str(r[4])
            except (TypeError, ValueError, IndexError):
                continue
            out.append((x, y, max(1, w), max(1, h), c))
        return out

    painted_mouths = None
    mpath = os.path.join(DATA, 'mouths', f'{name}.json')
    if os.path.exists(mpath):
        try:
            with open(mpath, encoding='utf-8') as f:
                painted_mouths = json.load(f).get('exprs') or {}
        except (OSError, ValueError):
            painted_mouths = None
    if painted_mouths and any(painted_rects(v) for v in painted_mouths.values()):
        print(f"{name}: 嘴型来自画板（{sum(1 for v in painted_mouths.values() if painted_rects(v))} 个表情）")

    painted_eyes = None
    epath = os.path.join(DATA, 'eyes', f'{name}.json')
    if os.path.exists(epath):
        try:
            with open(epath, encoding='utf-8') as f:
                painted_eyes = json.load(f).get('eyes')
        except (OSError, ValueError):
            painted_eyes = None
    paint_any = False
    for _e in painted_eyes or []:
        _fr = (_e or {}).get('frames') or {}
        if any(painted_rects(_fr.get(_f)) for _f in ('open', 'half', 'closed')):
            paint_any = True
            break

    # 2026-12-14: auto eyelids (only when the editor has no painted eyes)
    auto_lids = {}
    if not paint_any:
        for i, (box, m) in enumerate(zip(eyes, eye_masks)):
            auto_lids[('eye-l', 'eye-r')[i]] = lid_frames(
                palette, box, m, eye_pads[i], ink, skin_i, H, W,
                notskin=(g >= 0) & ~skin_px)

    # task-6: expressions -- mouth art (see face_exprs)
    mouth_i = int(np.argsort(lum)[1])
    mouth_at, mouth_mask = detect_mouth(rows, lum, sat, eyes, chin, face_cx, skin_i)
    mouth_pad = "".join(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{palette[v]}"/>'
        for x, y, w, h, v in mouth_cover(rows, palette, lum, skin_i, mouth_mask, H, W))
    mouth_pad = f'<g class="mouth-pad">{mouth_pad}</g>' if mouth_pad else ""
    lid_l, lid_r, mouth_exprs = face_exprs(eyes, face_cx, palette, rows, lum,
                                          ink, mouth_i, W, H, painted=painted_mouths,
                                          mouth_at=mouth_at, mouth_pad=mouth_pad)

    # ---- task-5: 上臂/下臂、大腿/小腿（下半段嵌在上半段里）
    arm_segs = {}
    for side in ("arm-l", "arm-r"):
        m = masks[side]
        ys = np.where(m.any(1))[0]
        top, bot = int(ys.min()), int(ys.max())
        seam = seg_row(m, SEG_SPLIT["arm"])
        arm_segs[side] = dict(
            seam=seam,
            pivot=seam_pivot(m, seam),
            upper=to_rects(rows_slice(arm_grids[side], top, seam).tolist()),
            lower=to_rects(rows_slice(arm_grids[side], seam - SEG_OVERLAP, bot + 1).tolist()),
        )
    leg_segs = {}
    leg_masks = {}
    for side, key in (("l", "leg--l"), ("r", "leg--r")):
        m = deform_mesh.mask_from_rects(parts[key], W, H)
        seam = seg_row(m, SEG_SPLIT["leg"])
        upper, lower = [], []
        for r in parts[key]:
            a, _rest = cut(r, (0, 0, W, seam))
            if a:
                upper.append(a)
            b, _rest = cut(r, (0, seam - SEG_OVERLAP, W, H))
            if b:
                lower.append(b)

        leg_segs[side] = dict(seam=seam, pivot=seam_pivot(m, seam),
                              upper=upper, lower=lower, foot=[],
                              ankle=None, foot_pivot=None, sole_angle=None)
        leg_masks[side] = m

    # ---- task-6：鞋单独成一根骨头（自动从小腿底下认出来）----
    # 同一个人两条腿画法一样，鞋口高度取两次检测里更大的那只，免得左右不对称。
    found = {}
    for side in ("l", "r"):
        m = leg_masks[side]
        ys = np.where(m.any(1))[0]
        bottom = int(ys.max())
        info = foot_split(m, g, rgb, lum)
        found[side] = (m, bottom, info)
    offsets = [b - i[0] for (_m, b, i) in found.values() if i]
    if offsets:
        # 同一个人两条腿画法一样：取两次检测的中间值，顺便挡住偶发的误判
        shared = int(round(float(np.median(offsets))))
        for side in ("l", "r"):
            m, bottom, info = found[side]
            if not info:
                continue
            ankle = bottom - shared + 1
            ankle = max(int(np.where(m.any(1))[0].min()) + 1, ankle)
            shoe_mask = np.zeros_like(m)
            shoe_mask[ankle:bottom + 1] = m[ankle:bottom + 1]
            calf, shoe = [], []
            for r in leg_segs[side]["lower"]:
                above, rest = cut(r, (0, 0, W, ankle))
                if above:
                    calf.append(above)
                if rest:
                    shoe.extend(rest)
            if not shoe or not calf:
                continue
            xs = np.where(m[ankle])[0]
            xs = xs if xs.size else np.where(shoe_mask.any(0))[0]
            pivot = (int(round((xs.min() + xs.max()) / 2.0)), int(ankle))
            leg_segs[side].update(lower=calf, foot=shoe, ankle=ankle,
                                  foot_pivot=pivot,
                                  sole_angle=round(info[2], 2))

    # ---- deformer meshes: task-4 v2 did shoulder/hip, task-5 adds elbow/knee ----
    # 每条接缝一块网格：host 决定“这块带子长在谁身上”，mask 决定“内缘贴哪一段”。
    #    肩 / 髋 : host = base，mask = 上段肢体（手臂只取最顶 5 行）
    #    肘 / 膝 : host = 上段的像素网格，mask = 下段（同样只取最顶 5 行）
    # 权重仍是“内缘 1 / 外缘 0 / 逐角点距离羽化”，JS 每帧读对应关节的 rotate。
    def make_mesh(tag, host_grid, masks_, radii_, caps_=None, min_angle=None, hide=None, coarse=1):
        names_ = list(masks_.keys())
        hg, mk, cp, MW, MH = host_grid, masks_, caps_, W, H
        if coarse > 1:
            # N×N 一格的粗网格：颜色取块内最多的那个（-1 = 空），掩码取“沾到就算”。
            def down_grid(g):
                Hc, Wc = H // coarse, W // coarse
                blk = g[:Hc * coarse, :Wc * coarse].reshape(Hc, coarse, Wc, coarse)
                out = blk[:, 0, :, 0].copy()
                for dy in range(coarse):
                    for dx in range(coarse):
                        take = (out < 0) & (blk[:, dy, :, dx] >= 0)
                        out[take] = blk[:, dy, :, dx][take]
                return out
            def down_mask(m):
                Hc, Wc = H // coarse, W // coarse
                return m[:Hc * coarse, :Wc * coarse].reshape(Hc, coarse, Wc, coarse).any(axis=(1, 3))
            hg = down_grid(host_grid)
            mk = {k: down_mask(v) for k, v in masks_.items()}
            cp = {k: down_mask(v) for k, v in caps_.items()} if caps_ else None
            MW, MH = W // coarse, H // coarse
        mpatch, mverts, mpolys, mruns, mnames, mweights = deform_mesh.build(
            hg, mk, radii_, MW, MH, caps=cp)
        if coarse > 1:
            mverts = [[v[0] * coarse, v[1] * coarse] + list(v[2:]) for v in mverts]
        msvg, mscript, mdata = deform_mesh.svg(
            tag, mruns, hg, palette, mverts, mpolys, mnames,
            hide_when_parked=(tag != name) if hide is None else hide, min_angle=min_angle)
        return dict(patch=mpatch, svg=msvg, script=mscript, data=mdata,
                    verts=mverts, polys=mpolys, runs=mruns, names=mnames, weights=mweights)

    def top_band(mask, rows=5):
        """掩码最上面的 rows 行；没有像素就返回 None"""
        ys = np.where(mask.any(1))[0]
        if not ys.size:
            return None
        top = int(ys.min())
        cap = np.zeros_like(mask)
        cap[top:top + rows] = mask[top:top + rows]
        return cap

    base_grid = deform_mesh.rects_to_grid(parts["base"], W, H)
    # 肩/髋：宽一点没关系（那里是有结构的布料）
    seam_band = 5
    paint_radius = 3
    # 肘/膝：带子要窄（2 行 / 半径 2）。腿是平涂的白，带子一宽就把阴影抹成脏点
    limb_band = 2
    limb_radius = 2

    # --- 肩 / 髋：host = base
    base_masks = {
        "arm-up-l": deform_mesh.mask_from_rects(arm_segs["arm-l"]["upper"], W, H),
        "arm-up-r": deform_mesh.mask_from_rects(arm_segs["arm-r"]["upper"], W, H),
        "leg-up-l": deform_mesh.mask_from_rects(parts["leg--l"], W, H),
        "leg-up-r": deform_mesh.mask_from_rects(parts["leg--r"], W, H),
    }
    base_radii = {k: paint_radius for k in base_masks}
    base_caps = {}
    for nm in ("arm-up-l", "arm-up-r"):
        band = top_band(base_masks[nm], seam_band)
        if band is not None:
            base_caps[nm] = band
    # 少女右侧袖子被长侧发压着：base 上贴着它的像素是头发，接网格只会拖头发，关掉。
    if name == "girl":
        base_masks["arm-up-r"] = np.zeros((H, W), bool)
        base_caps.pop("arm-up-r", None)
    base_mesh = make_mesh(name, base_grid, base_masks, base_radii, base_caps)

    # 手臂格保留静态像素（叠加层，永不出洞）；腿格照旧挖掉（裙摆盖住髖边）
    corner_arm = np.zeros((H + 1, W + 1), bool)
    for nm in ("arm-up-l", "arm-up-r"):
        if nm in base_mesh["weights"]:
            corner_arm |= base_mesh["weights"][nm] > 1e-6
    cell_arm = (corner_arm[:-1, :-1] | corner_arm[1:, :-1] |
                corner_arm[:-1, 1:] | corner_arm[1:, 1:])
    base_final = base_grid.copy()
    base_final[base_mesh["patch"] & ~cell_arm] = -1

    # --- task-7（眼睛）: 五官的位移不能靠“挪一块脸皮”
    # 曾经把脸皮也切一份放进 .part--head —— 它在 base 之上，挪动时会把
    # base 里的发丝/阴影盖掉，反而出现浅色斑。现在的做法全在眼睛自身：
    #   ① 眼睛按轮廓切（不再是长方形盒子）
    #   ② 轮廓外镀一圈皮肤（skin halo，8 格）做缓冲
    # 于是头骨转 / 视线移几像素时，眼睛永远是完整的，露出来的只是同样的皮肤。
    base_rects = to_rects(base_final.tolist())

    # 手臂格保留静态像素（叠加层，永不出洞）；腿格照旧挖掉（裙摆盖住髖边）
    corner_arm = np.zeros((H + 1, W + 1), bool)
    for nm in ("arm-up-l", "arm-up-r"):
        if nm in base_mesh["weights"]:
            corner_arm |= base_mesh["weights"][nm] > 1e-6
    cell_arm = (corner_arm[:-1, :-1] | corner_arm[1:, :-1] |
                corner_arm[:-1, 1:] | corner_arm[1:, 1:])
    base_final = base_grid.copy()
    base_final[base_mesh["patch"] & ~cell_arm] = -1

    # --- task-7（眼睛）: 五官的位移不能靠“挪一块脸皮”
    # 曾经把脸皮也切一份放进 .part--head —— 它在 base 之上，挪动时会把
    # base 里的发丝/阴影盖掉，反而出现浅色斑。现在的做法全在眼睛自身：
    #   ① 眼睛按轮廓切（不再是长方形盒子）
    #   ② 轮廓外镀一圈皮肤（skin halo，8 格）做缓冲
    # 于是头骨转 / 视线移几像素时，眼睛永远是完整的，露出来的只是同样的皮肤。
    base_rects = to_rects(base_final.tolist())

    # --- 2026-12-13 反馈②③：两块“大”形变
    # ② 髋：扭腰时裙摆跟着腰转、腿留在原地 → 裙边和大腿之间会裂。
    #    在**大腿最上面几行**做一块按腰角度转的网格（轴 = 腰轴），往下 12 格羽化到 0，
    #    于是髋部始终粘在裙摆上，腿的下半截照旧站得稳。
    # ③ 头：五官（.part--head）本来就跟着头骨转，可脸和头发是 base 里的像素，
    #    头骨一转就成了“只有眼睛在脸上滑”。这块网格把 base 里的头部像素按同一个
    #    头骨角度、绕同一个颈轴拧，脖子处羽化 —— 脸/头发/眼睛从此一起动。
    head_mask = np.zeros((H, W), bool)
    head_cut = int(chin) + 10
    head_mask[:head_cut] = base_final[:head_cut] >= 0
    head_mesh = make_mesh(name + '-head', base_final, {'head': head_mask}, {'head': 4},
                          None, min_angle=0.2, coarse=4)

    hip_meshes = {}
    for side in ('l', 'r'):
        thigh_grid = deform_mesh.rects_to_grid(leg_segs[side]["upper"], W, H)
        thigh_mask = deform_mesh.mask_from_rects(leg_segs[side]["upper"], W, H)
        band = top_band(thigh_mask, 3)
        hip_meshes[side] = make_mesh(
            name + '-hip-' + side, thigh_grid, {'torso': thigh_mask}, {'torso': 12},
            {'torso': band} if band is not None else None, min_angle=0.2)


    # --- 肘 / 膝：host = 上段的像素网格，网格镶在上段 <g> 里（跟着肩/髖一起转）
    limb_meshes = {}
    for side in ("l", "r"):
        arm_key = "arm-" + side
        upper_grid = deform_mesh.rects_to_grid(arm_segs[arm_key]["upper"], W, H)
        low_mask = deform_mesh.mask_from_rects(arm_segs[arm_key]["lower"], W, H)
        low_name = "arm-lo-" + side
        band = top_band(low_mask, limb_band)
        limb_meshes["elbow-" + side] = make_mesh(
            name + "-elbow-" + side, upper_grid, {low_name: low_mask},
            {low_name: limb_radius}, {low_name: band} if band is not None else None)

        thigh_grid = deform_mesh.rects_to_grid(leg_segs[side]["upper"], W, H)
        calf_mask = deform_mesh.mask_from_rects(leg_segs[side]["lower"], W, H)
        calf_name = "leg-lo-" + side
        band = top_band(calf_mask, limb_band)
        limb_meshes["knee-" + side] = make_mesh(
            name + "-knee-" + side, thigh_grid, {calf_name: calf_mask},
            {calf_name: limb_radius}, {calf_name: band} if band is not None else None)

    # --- task-6: 肢体后面那层“补板”（抬手/抬腿时不再露出页面背景）
    hole = np.zeros((H, W), bool)
    for nm in ("arm-l", "arm-r"):
        hole |= masks[nm]
    for nm in ("leg--l", "leg--r"):
        hole |= deform_mesh.mask_from_rects(parts[nm], W, H)
    # 头芯不从 base 里挖走：它是叠加层，底下留一份静态像素（转头时不露背景）。
    # 外面那圈羽化带（g.deform[data-joints=head]）把它的边缝回身体。
    behind_grid = behind_fill(base_final, [hole], palette, rgb, lum, W, H, cx=face_cx,
                              src=g, hair_tone=hair_tone)
    behind_parts = to_rects(behind_grid.tolist())

    deform_svg = base_mesh["svg"]
    deform_scripts = "".join(m["script"] for m in [base_mesh] + list(limb_meshes.values()) if m["svg"])

    # 眼皮垫片 = 眼睛轮廓里那层皮肤（眨眼时露出来）。两份：
    #   ① base 里一份（静止那份：眼睛挪开时底下不是空的）
    #   ② .part--head 里一份（跟着头骨走，眨眼时闭上的是它）
    face_patch = ""
    for i, box in enumerate(eyes):
        for x, y, w, h, v in to_rects(eye_pads[i]):
            face_patch += f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{palette[v]}"/>'

    base = (face_patch
            + "".join(f'<path fill="{c}" d="{d}"/>' for c, d in paths(base_rects, palette))
            + deform_svg)

    # 脸红：不参与走路/眨眼，只在被点击时淡入
    blush_colour = "#ff6f9e" if name == "girl" else "#ff8a8a"
    blush = ('<g data-part="blush" class="part part--blush">'
             + "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{blush_colour}"/>'
                       for x, y, w, h in blush_rects(eyes))
             + '</g>')

    # ---- 眼睛：有手绘就用三帧（睁/半闭/闭），运行时用淡入淡出切换
    paint_flag = [False]

    def lid_markup(key):
        """auto eyelids: three hidden layers, switched by opacity (css/anim.css)"""
        frames = auto_lids.get(key) or {}
        out = []
        for nm in ("half", "closed", "doze"):
            rs = frames.get(nm)
            if not rs:
                continue
            body = "".join(f'<path fill="{c}" d="{d}"/>' for c, d in paths(rs, palette))
            out.append(f'<g class="lidframe lidframe--{nm}" data-lidframe="{nm}">{body}</g>')
        return "".join(out)

    def halo_group(name, rects, side):
        """皮肤缓冲圈：跟着视线走，不跟着眨眼压扁（见上面 eye_halos 的注释）"""
        if not rects:
            return ""
        return group(name, rects, palette,
                     f"part part--eyehalo eyehalo eyehalo--{side}")

    def eye_group(part, rects, idx, lid):
        side = "l" if idx == 0 else "r"
        base = group(part, rects, palette, f"part part--eye eye eye--{side}",
                     lid + lid_markup(part))
        if not painted_eyes or idx >= len(painted_eyes):
            return base
        frames = (painted_eyes[idx] or {}).get("frames") or {}
        out = []
        for f in ("open", "half", "closed"):
            rs = painted_rects(frames.get(f))
            if not rs:
                continue
            body = "".join(
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>'
                for x, y, w, h, c in rs)
            out.append(f'<g data-part="{part}" data-frame="{f}" '
                       f'class="part part--eye eye eye--{side} eyelid lid--{f}">{body}</g>')
        if out:
            paint_flag[0] = True
            return "".join(out)
        return base

    # task-5：两段式肢体（下半段嵌在上半段里，变换被继承）
    def _pivot_style(p):
        # transform-box 也写在行内：类选择器和 .part--leg 的 fill-box 打架过一次，
        # 结果膝盖的轴按 bbox 偏移算了，小腿整条飞出去（NOTES §4.2）
        return (f"transform-box: view-box; transform-origin: {p[0]}px {p[1]}px")

    arm_l = limb_group("arm-up-l", "arm-lo-l", arm_segs["arm-l"]["upper"], arm_segs["arm-l"]["lower"],
                       palette, "part part--arm arm arm--up arm--up-l arm--l",
                       "part part--arm arm arm--lo arm--lo-l", _pivot_style(arm_segs["arm-l"]["pivot"]),
                       limb_meshes["elbow-l"]["svg"])
    arm_r = limb_group("arm-up-r", "arm-lo-r", arm_segs["arm-r"]["upper"], arm_segs["arm-r"]["lower"],
                       palette, "part part--arm arm arm--up arm--up-r arm--r",
                       "part part--arm arm arm--lo arm--lo-r", _pivot_style(arm_segs["arm-r"]["pivot"]),
                       limb_meshes["elbow-r"]["svg"])
    def foot_group(side):
        """鞋：单独一根骨头，轴在自动认出来的脚踝上（js/feet.js 每帧把世界角度归零）"""
        seg = leg_segs[side]
        if not seg["foot"] or seg["ankle"] is None:
            return ""
        body = "".join(f'<path fill="{c}" d="{d}"/>' for c, d in paths(seg["foot"], palette))
        style = _pivot_style(seg["foot_pivot"])
        return (f'<g data-part="foot-{side}" class="part part--foot foot foot--{side}"'
                f' style="{style}">{body}</g>')

    leg_l_up = limb_group("leg-up-l", "leg-lo-l", leg_segs["l"]["upper"], leg_segs["l"]["lower"],
                          palette, "part part--leg leg leg--up leg--up-l leg--l",
                          "part part--leg leg leg--lo leg--lo-l", _pivot_style(leg_segs["l"]["pivot"]),
                          limb_meshes["knee-l"]["svg"], foot_group("l"))
    leg_r_up = limb_group("leg-up-r", "leg-lo-r", leg_segs["r"]["upper"], leg_segs["r"]["lower"],
                          palette, "part part--leg leg leg--up leg--up-r leg--r",
                          "part part--leg leg leg--lo leg--lo-r", _pivot_style(leg_segs["r"]["pivot"]),
                          limb_meshes["knee-r"]["svg"], foot_group("r"))
    # task-6 bone pivots: waist just above the hip line, neck just under the chin
    waist_pivot = (int(round(face_cx)), int(hip) - 16)
    neck_pivot = (int(round(face_cx)), int(chin) + 4)
    svg = "\n      ".join([
        f'<svg class="sprite" viewBox="0 0 {W} {H}" shape-rendering="crispEdges"',
        f'         role="img" aria-label="{label}像素立绘"',
        f'         data-char="{name}" data-width="{W}" data-height="{H}" data-hip="{hip}" data-chin="{chin}"',
        f'         data-face="{face_cx},{face_cy}"',
        f'         data-eye-l="{",".join(map(str, eyes[0]))}" data-eye-r="{",".join(map(str, eyes[1]))}"'
        + (' data-eyepaint="1"' if paint_any else '') + '>',
        # 补板最先：在腿和 base 底下，只有肢体挪开时露出来
        f'      {group("behind", behind_parts, palette, "part part--behind")}',
        # legs FIRST: when they swing, the skirt (in base) covers the hip edge
        f'      {leg_l_up}',
        f'      {leg_r_up}',
        # ---- task-6 bones: torso (waist pivot) carries base + arms + side lock,
        #      so leaning the waist moves the upper body and leaves the legs planted
        f'      <g data-part="torso" class="part part--torso" style="{_pivot_style(waist_pivot)}">',
        f'      <g data-part="base" class="part part--base">{base}</g>',
        f'      {arm_l}',
        f'      {arm_r}',
        # 压在袖子前面的一缕侧发：必须画在手臂之后，否则抬手时会被袖子盖住
        f'      {group("strand", strand_parts, palette, "part part--strand strand") if strand_parts else ""}',
        # ---- task-6 bones: head (neck pivot) carries the face features.
        #      task-7: 头骨现在嵌在躯干里（FK）—— 腰一歪，整个脑袋跟着歪；
        #      眼睛/嘴/脸红/眼皮垫片带着一圈皮肤缓冲，不会再露出垫片。
        f'      <g data-part="head" class="part part--head" style="{_pivot_style(neck_pivot)}">',
        f'      <g data-part="eyepad" class="part part--eyepad">{face_patch}</g>',
        f'      {halo_group("eyehalo-l", eye_halos[0], "l")}',
        f'      {halo_group("eyehalo-r", eye_halos[1], "r")}',
        f'      {eye_group("eye-l", parts["eye--l"], 0, lid_l)}',
        f'      {eye_group("eye-r", parts["eye--r"], 1, lid_r)}',
        blush,
        f'      <g data-part="mouth" class="part part--mouth">{mouth_exprs}</g>',
        '      </g>',
        '      </g>',
        "    </svg>",
    ])

    meta = dict(name=name, width=W, height=H, hip=hip, chin=chin, eyes=eyes, skin=skin,
                joints={
                    "arm-l": {"seam": arm_segs["arm-l"]["seam"], "pivot": arm_segs["arm-l"]["pivot"]},
                    "arm-r": {"seam": arm_segs["arm-r"]["seam"], "pivot": arm_segs["arm-r"]["pivot"]},
                    "leg-l": {"seam": leg_segs["l"]["seam"], "pivot": leg_segs["l"]["pivot"],
                              "ankle": leg_segs["l"]["ankle"],
                              "foot_pivot": leg_segs["l"]["foot_pivot"],
                              "sole_angle": leg_segs["l"]["sole_angle"]},
                    "leg-r": {"seam": leg_segs["r"]["seam"], "pivot": leg_segs["r"]["pivot"],
                              "ankle": leg_segs["r"]["ankle"],
                              "foot_pivot": leg_segs["r"]["foot_pivot"],
                              "sole_angle": leg_segs["r"]["sole_angle"]},
                },
                rects={k: len(v) for k, v in parts.items()},
                arm_rects={k: len(v) for k, v in arm_parts.items()},
                strand_rects=len(strand_parts),
                eyepaint=bool(paint_any),
                lids=sorted(auto_lids.get('eye-l', {}).keys()),
                mouth=list(mouth_at),
                deform=dict(
                    cells=int(base_mesh["patch"].sum()),
                    verts=len(base_mesh["verts"]), polys=len(base_mesh["polys"]),
                    runs=len(base_mesh["runs"]), bytes=len(base_mesh["data"]),
                    seams={k: dict(cells=int(m["patch"].sum()), polys=len(m["polys"]))
                           for k, m in limb_meshes.items()}))
    meta["rects"]["base"] = len(base_rects)
    print(f"{name}: {W}x{H} hip={hip} chin={chin} eyes={eyes} skin={skin} "
          f"rects={{base:{meta['rects']['base']}, leg:{len(parts['leg--l'])}/{len(parts['leg--r'])}, "
          f"arm:{len(arm_parts['arm-l'])}/{len(arm_parts['arm-r'])}, strand:{len(strand_parts)}, "
          f"eye:{len(parts['eye--l'])}/{len(parts['eye--r'])}}} "
          f"deform={{cells:{meta['deform']['cells']}, verts:{meta['deform']['verts']}, "
          f"polys:{meta['deform']['polys']}, bytes:{meta['deform']['bytes']}}}")
    return svg + "\n      " + deform_scripts, meta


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
