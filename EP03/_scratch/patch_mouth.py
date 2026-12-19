"""2026-12-14 (3rd): expression mouths sit on the art's own mouth + hide the original.

Option A: locate the mouth in the base art (detect_mouth), draw the expression
mouths there, and add a skin pad (.mouth-pad) that covers the original mouth
whenever an expression is active.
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
        sys.exit('matched %d times (want %d): %s' % (n, count, old[:160]))
    t = t.replace(old, new)


# ---- swap face_exprs() (from "def face_exprs(" up to "def build(") ----
new_src = open('_scratch/face_exprs_src.txt', encoding='utf-8').read().replace('\r\n', '\n').rstrip(NL)
i = t.index('def face_exprs(')
j = t.index('def build(')
t = t[:i] + new_src + NL * 3 + t[j:]

# ---- build(): detect the mouth anchor + build the cover pad ----
sub('''    # task-6: expressions -- eyelid art + mouth art (see face_exprs)
    mouth_i = int(np.argsort(lum)[1])
    lid_l, lid_r, mouth_exprs = face_exprs(eyes, face_cx, palette, rows, lum,
                                          ink, mouth_i, W, H, painted=painted_mouths)''',
    '''    # task-6: expressions -- mouth art (see face_exprs)
    mouth_i = int(np.argsort(lum)[1])
    mouth_at, mouth_mask = detect_mouth(rows, lum, sat, eyes, chin, face_cx, skin_i)
    mouth_pad = "".join(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{palette[v]}"/>'
        for x, y, w, h, v in mouth_cover(rows, palette, lum, skin_i, mouth_mask, H, W))
    mouth_pad = f'<g class="mouth-pad">{mouth_pad}</g>' if mouth_pad else ""
    lid_l, lid_r, mouth_exprs = face_exprs(eyes, face_cx, palette, rows, lum,
                                          ink, mouth_i, W, H, painted=painted_mouths,
                                          mouth_at=mouth_at, mouth_pad=mouth_pad)''')

sub('''                eyepaint=bool(paint_any),
                lids=sorted(auto_lids.get('eye-l', {}).keys()),''',
    '''                eyepaint=bool(paint_any),
                lids=sorted(auto_lids.get('eye-l', {}).keys()),
                mouth=list(mouth_at),''')

out = t.replace('\n', '\r\n') if crlf else t
open(P, 'wb').write(out.encode('utf-8'))
print('patched', P)

# ---- css/face.css: show the cover only while an expression is on ----
P2 = 'css/face.css'
raw2 = open(P2, 'rb').read().decode('utf-8')
crlf2 = '\r\n' in raw2
c = raw2.replace('\r\n', '\n')
old = '''.char[data-expr="natural"] .expr[data-expr="natural"],'''
new = '''/* 2026-12-14：表情的嘴现在画在原画嘴的位置（build_site 的 detect_mouth），
   这块皮肤补丁（.mouth-pad）在选表情时把底图里的原嘴盖住 ——
   不盖的话原嘴和表情嘴会同时出现，像两张嘴。平常（data-expr=""）不显示。 */
.mouth-pad {
  display: none;
}
.char[data-expr="joy"] .mouth-pad,
.char[data-expr="sad"] .mouth-pad,
.char[data-expr="surprise"] .mouth-pad,
.char[data-expr="angry"] .mouth-pad,
.char[data-expr="shy"] .mouth-pad {
  display: inline;
}
.char[data-expr="natural"] .expr[data-expr="natural"],'''
if c.count(old) != 1:
    sys.exit('face.css anchor x%d' % c.count(old))
c = c.replace(old, new)
open(P2, 'wb').write((c.replace('\n', '\r\n') if crlf2 else c).encode('utf-8'))
print('patched', P2)
