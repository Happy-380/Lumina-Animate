"""Grow the lid coverage a few rows below the eye mask (iris bottom / lower lid).

The mask stops at the dark lash, so the eye's lighter lower iris would stay
visible under a closed lid.  Frames only; the eye group (and therefore the
blink / gaze) is untouched.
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


# lid_frames gains a "not skin" map so it can reach the bottom of the iris
sub('def lid_frames(palette, box, mask, pad, ink, skin_i, H, W):',
    'def lid_frames(palette, box, mask, pad, ink, skin_i, H, W, notskin=None):')

sub('''    ftop, fbot = flat(top), flat(bot)''',
    '''    # 2026-12-14: the mask stops at the dark lash line, but the boy's lighter
    # lower iris sits just below it -- a closed lid would leave a blue strip.
    # Grow the *frame* coverage (never the eye group) down over the non-skin
    # pixels, at most 3 rows and only inside the eye box.
    if notskin is not None:
        for i, x in enumerate(cols):
            if bot[i] < 0:
                continue
            y = int(bot[i]) + 1
            while y <= min(y1 - 1, int(bot[i]) + 3) and notskin[y, x]:
                bot[i] = y
                y += 1

    ftop, fbot = flat(top), flat(bot)''')

# build(): pass the map in
sub('''            auto_lids[('eye-l', 'eye-r')[i]] = lid_frames(
                palette, box, m, eye_pads[i], ink, skin_i, H, W)''',
    '''            auto_lids[('eye-l', 'eye-r')[i]] = lid_frames(
                palette, box, m, eye_pads[i], ink, skin_i, H, W,
                notskin=(g >= 0) & ~skin_px)''')

out = t.replace('\n', '\r\n') if crlf else t
open(P, 'wb').write(out.encode('utf-8'))
print('patched', P)
