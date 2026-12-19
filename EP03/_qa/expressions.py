#!/usr/bin/env python3
"""expressions.py -- 6 种表情的对照图（每个角色一张 3x2 拼图）。

    python _qa/expressions.py        # -> _shots/task-6-expressions.png（少女）
                                     #    _shots/task-6-expressions-boy.png（少年）

2026-12-14：表情的嘴改成画在原画嘴的位置 + 盖住原嘴（见 HANDOVER §9⑦）。
直接复用 _qa/shoot.py 的冻结页 + 无头截图，帧里只有 data-expr 不同。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shoot as S  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SHOTS = os.path.join(ROOT, '_shots')
QA = os.path.join(ROOT, '_qa')

# 屏幕像素（1440x920 页面）：脸 + 下巴，够看嘴
BOXES = {'girl': (505, 300, 640, 400), 'boy': (815, 285, 950, 380)}
TAGS = [('idle', '平常'), ('expr-joy', '开心'), ('expr-sad', '难过'),
        ('expr-surprise', '惊讶'), ('expr-angry', '生气'), ('expr-shy', '害羞')]


def main():
    out = os.path.join(QA, 'expr')
    os.makedirs(out, exist_ok=True)
    pngs = {}
    for tag, _ in TAGS:
        h = S.page(os.path.join(ROOT, 'index.html'), os.path.join(QA, 'gap-%s.html' % tag),
                   S.STATES[tag])
        png = os.path.join(out, tag + '.png')
        S.shoot(os.path.abspath(h), png, '1440,920')
        pngs[tag] = png

    from PIL import Image, ImageDraw, ImageFont

    def font_at(px):
        for f in ('C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf'):
            if os.path.exists(f):
                try:
                    return ImageFont.truetype(f, px)
                except OSError:
                    pass
        return ImageFont.load_default(px)

    font = font_at(18)
    for who, box in BOXES.items():
        tiles = [(lab, Image.open(pngs[tag]).convert('RGB').crop(box)) for tag, lab in TAGS]
        w, h = tiles[0][1].size
        s = 4
        sheet = Image.new('RGB', (3 * (w * s + 6), 2 * (h * s + 24)), 'white')
        d = ImageDraw.Draw(sheet)
        for i, (lab, im) in enumerate(tiles):
            x = (i % 3) * (w * s + 6)
            y = (i // 3) * (h * s + 24)
            d.text((x + 4, y + 2), lab, font=font, fill=(60, 40, 50))
            sheet.paste(im.resize((w * s, h * s), Image.NEAREST), (x, y + 22))
        name = 'task-6-expressions.png' if who == 'girl' else 'task-6-expressions-boy.png'
        p = os.path.join(SHOTS, name)
        sheet.save(p)
        print(p)


if __name__ == '__main__':
    main()
