"""2026-12-14 (2nd): girl's behind-board hair sampled deeper from the outer side."""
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


new_fn = open('_scratch/behind_fill_src.txt', encoding='utf-8').read().replace('\r\n', '\n').rstrip(NL)
i = t.index('def behind_fill(')
j = t.index('def arm_layers(')
t = t[:i] + new_fn + NL * 3 + t[j:]

# hair tones: saturated pink with hair-dark luminance (girl only, the boy is blue)
sub('''    rgb, lum, sat = palette_arrays(palette)
    ink = int(np.argmin(lum))          # eyelash colour: the darkest swatch''',
    '''    rgb, lum, sat = palette_arrays(palette)
    ink = int(np.argmin(lum))          # eyelash colour: the darkest swatch
    # 少女的“深一档发色”（#b55e76 / #e087a0）：偏红、够艳、亮度 100~175。
    # 少年是蓝发（R < G），一个都命中不了 —— 他的补板不受影响。
    _pink = np.array([int(c[1:3], 16) > int(c[3:5], 16) for c in palette], bool)
    hair_tone = (lum >= 100) & (lum < 175) & (sat >= 0.30) & _pink''')

sub('''    behind_grid = behind_fill(base_final, [hole], palette, rgb, lum, W, H, cx=face_cx)''',
    '''    behind_grid = behind_fill(base_final, [hole], palette, rgb, lum, W, H, cx=face_cx,
                              src=g, hair_tone=hair_tone)''')

out = t.replace('\n', '\r\n') if crlf else t
open(P, 'wb').write(out.encode('utf-8'))
print('patched', P)
