"""2026-12-14 feedback (1)(2): tighter eye mask + pixel eyelid frames.

One-shot patch for tools/build_site.py.  Kept here so the change is auditable.
No backslash escapes (the console mangles them); use NL = chr(10).
"""
import sys

P = 'tools/build_site.py'
NL = chr(10)

raw = open(P, 'rb').read().decode('utf-8')
crlf = '\r\n' in raw
t = raw.replace('\r\n', '\n')


def sub(old, new, count=1):
    global t
    n = t.count(old)
    if n != count:
        sys.exit('patched %d times (want %d): %s' % (n, count, old[:120]))
    t = t.replace(old, new)


# ---------------------------------------------------------------- eye_mask
NEW_MASK = open('_scratch/new_eye_mask.txt', encoding='utf-8').read().rstrip(NL)
i = t.index('def eye_mask')
j = t.index('def cut_mask')
t = t[:i] + NEW_MASK + NL * 3 + t[j:]

# -------------------------------------------------------------- eye_patch
sub('def eye_patch(rows, palette, rgb, box, mask=None):',
    'def eye_patch(rows, palette, rgb, box, mask=None, skin=None):')

sub('''    def nearest(x, y, step):
        for yy in range(y, y + step * 24, step):
            if not (0 <= yy < H):
                break
            if g[yy, x] >= 0:
                return int(g[yy, x])
        return None''',
    '''    def nearest(x, y, step):
        for yy in range(y, y + step * 24, step):
            if not (0 <= yy < H):
                break
            if g[yy, x] < 0:
                continue
            if skin is not None and not skin[yy, x]:
                continue          # only skin colours; hair pink must not leak in
            return int(g[yy, x])
        return None''')

# ------------------------------------------------------------ lid frames
LID = open('_scratch/lid_frames_src.txt', encoding='utf-8').read().rstrip(NL)
sub('def skin_color(rows, lum, sat, box):', LID + NL * 3 + 'def skin_color(rows, lum, sat, box):')

# --------------------------------------------------------------- build()
sub('''    rgb, lum, sat = palette_arrays(palette)

    eyes = detect_eyes(rows, lum, sat)''',
    '''    rgb, lum, sat = palette_arrays(palette)
    ink = int(np.argmin(lum))          # eyelash colour: the darkest swatch

    eyes = detect_eyes(rows, lum, sat)''')

sub('''    eye_masks = [eye_mask(rows, lum, sat, box) for box in eyes]
    skin_px = (g >= 0) & (lum[np.maximum(g, 0)] > 196) & (sat[np.maximum(g, 0)] < 0.24)
    halos = []''',
    '''    eye_masks = [eye_mask(rows, lum, sat, box) for box in eyes]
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
    halos = []''')

sub('''    # task-6: expressions -- eyelid art + mouth art (see face_exprs)
    ink = int(np.argmin(lum))
    mouth_i = int(np.argsort(lum)[1])''',
    '''    # 2026-12-14: auto eyelids (only when the editor has no painted eyes)
    auto_lids = {}
    if not paint_any:
        for i, (box, m) in enumerate(zip(eyes, eye_masks)):
            auto_lids[('eye-l', 'eye-r')[i]] = lid_frames(
                palette, box, m, eye_pads[i], ink, skin_i, H, W)

    # task-6: expressions -- eyelid art + mouth art (see face_exprs)
    mouth_i = int(np.argsort(lum)[1])''')

sub('''    face_patch = ""
    for i, box in enumerate(eyes):
        grid = eye_patch(rows, palette, rgb, box, mask=eye_masks[i])
        for x, y, w, h, v in to_rects(grid):''',
    '''    face_patch = ""
    for i, box in enumerate(eyes):
        for x, y, w, h, v in to_rects(eye_pads[i]):''')

sub('''    def eye_group(part, rects, idx, lid):
        side = "l" if idx == 0 else "r"
        base = group(part, rects, palette, f"part part--eye eye eye--{side}", lid)''',
    '''    def lid_markup(key):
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

    def eye_group(part, rects, idx, lid):
        side = "l" if idx == 0 else "r"
        base = group(part, rects, palette, f"part part--eye eye eye--{side}",
                     lid + lid_markup(part))''')

sub('                eyepaint=bool(paint_any),',
    '''                eyepaint=bool(paint_any),
                lids=sorted(auto_lids.get('eye-l', {}).keys()),''')

out = t.replace('\n', '\r\n') if crlf else t
open(P, 'wb').write(out.encode('utf-8'))
print('patched', P)
