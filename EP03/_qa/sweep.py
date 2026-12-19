#!/usr/bin/env python3
"""sweep.py -- screenshot one bone through a list of angles (panel pose mode).

    python _qa/sweep.py --bone arm-up-l --angles 0,20,40,60,70 --char girl
    python _qa/sweep.py --bone leg-up-l --angles 0,10,20,30 --extra leg-lo-l:-0.8

*everything in the pose is driven the same way the panel drives it* (the CSS
variable + .is-posed), so this is exactly what dragging the slider shows.
`--extra bone:ratio` adds a compensating bone at ratio * angle (e.g. knee = -0.8
of the thigh) -- the rule for keeping the foot flat.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shoot  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bone', default='arm-up-l')
    ap.add_argument('--angles', default='0,20,40,60,70')
    ap.add_argument('--char', default='girl')
    ap.add_argument('--extra', default='', help='bone:ratio, e.g. leg-lo-l:-0.8')
    ap.add_argument('--crop', default='330,120,760,900')
    ap.add_argument('--out', default='_qa/sweep')
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    angles = [float(v) for v in a.angles.split(',')]
    extra = []
    for item in filter(None, a.extra.split(',')):
        bone, ratio = item.split(':')
        extra.append((bone, float(ratio)))

    # one page per angle
    from PIL import Image, ImageDraw
    tiles = []
    for ang in angles:
        body = ''.join(f"e.style.setProperty('--r-{b}','{ang * r}deg');" for b, r in extra)
        spec = {'js': f"const e=document.querySelector('.char--{a.char}');"
                      f"e.classList.add('is-posed');"
                      f"e.style.setProperty('--r-{a.bone}','{ang}deg');{body}"}
        h = shoot.page(shoot.os.path.join(shoot.T4, 'index.html'),
                       os.path.join(shoot.QA, 'sweep.html'), spec)
        png = os.path.join(a.out, f'{a.bone}-{int(ang)}.png')
        shoot.shoot(h, png, '1440,920')
        tiles.append((ang, Image.open(png).convert('RGB')))
        print(png)

    box = tuple(int(v) for v in a.crop.split(','))
    crops = [(ang, im.crop(box)) for ang, im in tiles]
    w, hh = crops[0][1].size
    S = 2
    sheet = Image.new('RGB', ((w * S + 6) * len(crops), hh * S + 22), 'white')
    d = ImageDraw.Draw(sheet)
    for i, (ang, im) in enumerate(crops):
        x = i * (w * S + 6)
        d.text((x + 4, 4), f'{a.bone} {ang:g}deg', fill=(80, 50, 70))
        sheet.paste(im.resize((w * S, hh * S), Image.NEAREST), (x, 20))
    out = os.path.join(a.out, f'sweep-{a.bone}.png')
    sheet.save(out)
    print(out)


if __name__ == '__main__':
    main()
