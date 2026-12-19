#!/usr/bin/env python3
"""lids.py -- 2026-12-14 反馈①②的对照图（眼皮三帧 / 眨眼 / 打瞌睡）。

    python _qa/lids.py                 # -> _shots/task-6-lids.png
                                       #    _shots/task-6-blink.png
                                       #    _shots/task-6-doze-strip.png

全部无头、静音、一次只开一个浏览器（复用 _qa/.profile-frames）。
裁切框用的是**屏幕像素**（1440x920 的页面），不是 viewBox 坐标。

怎么做的：
    * 强制显示某一层眼皮：inline `animation:none; opacity:1`（不改构建产物）；
    * 打瞌睡：套 .is-doze，再用负 animation-delay + paused 把 4.6s 钉在相位上；
    * 眨眼：直接给 .part--eye 一个 `.07` 的 scale（和 anim.css 的 blink 同参数）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frames as F  # noqa: E402   同一个无头截图器

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SHOTS = os.path.join(ROOT, '_shots')
QA = os.path.join(ROOT, '_qa')
PROFILE = os.path.join(QA, '.profile-frames')

GIRL_BOX = (497, 292, 636, 344)
BOY_BOX = (812, 280, 946, 322)

PAGES = {}


def page(tag, js='', css=''):
    """从 index.html 派生一个临时页（注入 base + 自己的 css/js）"""
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    base = '<base href="file:///%s/">' % ROOT.replace(os.sep, '/')
    head = '<style>%s</style>' % css
    if js:
        html = html.replace('</body>',
                            '<script>addEventListener("DOMContentLoaded",()=>{%s});</script></body>' % js, 1)
    html = html.replace('<head>', '<head>' + base + head, 1)
    out = os.path.join(QA, 'lids-%s.html' % tag)
    open(out, 'w', encoding='utf-8').write(html)
    return out


def shoot(tag, js='', css=''):
    png = os.path.join(QA, 'lids', tag + '.png')
    os.makedirs(os.path.dirname(png), exist_ok=True)
    F.shoot(page(tag, js, css), png, '1440,920', PROFILE)
    PAGES[tag] = png
    return png


def force(sel):
    return "document.querySelectorAll('%s').forEach(e=>{e.style.animation='none';e.style.opacity=1;})" % sel


def main():
    os.makedirs(SHOTS, exist_ok=True)

    # 1) 睁眼 / 半闭 / 闭眼 / 睡着
    shoot('plain')
    shoot('half', force('.lidframe--half'))
    shoot('closed', force('.lidframe--closed'))
    shoot('doze', force('.lidframe--doze'))

    # 2) 待机眨眼（还是原来的 scale）+ 视线偏转
    shoot('blink', css='.part--eye{animation:none!important;scale:1 .07!important;}')
    shoot('gaze', css='.sprite{--look-x:2px;--look-y:-1px;}')

    # 3) 打瞌睡：4.6s 分 8 帧
    F.STATES['doze-qa'] = dict(cls='is-doze', step=4.6, cycle=4.6, pins={
        '%s .body': 0.0, '%s .part--torso': 0.0,
        '%s .lidframe--half': 0.0, '%s .lidframe--doze': 0.0})
    doze = []
    for i in range(8):
        h = F.page(os.path.join(QA, 'frames-doze-qa.html'), 'doze-qa', 'girl', i / 8)
        png = os.path.join(QA, 'lids', 'doze-%02d.png' % i)
        F.shoot(h, png, '1440,920', PROFILE)
        doze.append(png)

    from PIL import Image, ImageDraw, ImageFont
    # 中文标签：优先用系统里的雅黑（PIL 默认字体没有 CJK，会画成方框）
    def font_at(px):
        for f in ('C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/simhei.ttf',
                  'C:/Windows/Fonts/Deng.ttf'):
            if os.path.exists(f):
                try:
                    return ImageFont.truetype(f, px)
                except OSError:
                    pass
        return ImageFont.load_default(px)

    font = font_at(18)
    title = font_at(22)

    def label(d, xy, text, f=font, fill=(60, 40, 50)):
        d.text(xy, text, font=f, fill=fill)

    def stack_rows(rows_, out, scale=5):
        """每个角色一行：睁眼 / 半闭 / 闭眼 / 睡着"""
        tiles = []
        for name, box in rows_:
            tiles.append((name, [(lab, Image.open(PAGES[t]).convert('RGB').crop(box))
                                 for t, lab in (('plain', '睁眼'), ('half', '半闭'),
                                                ('closed', '闭眼'), ('doze', '睡着'))]))
        w, h = tiles[0][1][0][1].size
        cols = len(tiles[0][1])
        cw = w * scale
        ch = h * scale
        sheet = Image.new('RGB', (cols * (cw + 8), len(tiles) * (ch + 34)), 'white')
        d = ImageDraw.Draw(sheet)
        for r, (name, row) in enumerate(tiles):
            y = r * (ch + 34)
            label(d, (4, y + 2), name, title)
            for i, (lab, im) in enumerate(row):
                x = i * (cw + 8)
                label(d, (x + 4, y + 4), lab)
                sheet.paste(im.resize((cw, ch), Image.NEAREST), (x, y + 30))
        sheet.save(out)
        return out

    def strip(items, box, scale, labels, out):
        tiles = [Image.open(p).convert('RGB').crop(box) for p in items]
        w, h = tiles[0].size
        sheet = Image.new('RGB', (len(tiles) * (w * scale + 8), h * scale + 32), 'white')
        d = ImageDraw.Draw(sheet)
        for i, (t, lab) in enumerate(zip(tiles, labels)):
            x = i * (w * scale + 8)
            label(d, (x + 4, 2), lab)
            sheet.paste(t.resize((w * scale, h * scale), Image.NEAREST), (x, 30))
        sheet.save(out)
        return out

    print(stack_rows([('少女', GIRL_BOX), ('少年', BOY_BOX)],
                     os.path.join(SHOTS, 'task-6-lids.png')))
    print(strip([PAGES['plain'], PAGES['gaze'], PAGES['blink'], PAGES['closed']], GIRL_BOX, 6,
                ['睁眼', '视线（≤2 格）', '待机眨眼（头发不再被带走）', '闭眼（眼皮帧）'],
                os.path.join(SHOTS, 'task-6-blink.png')))
    print(strip(doze, (450, 180, 690, 400), 2,
                ['%.2f' % (i / 8) for i in range(8)],
                os.path.join(SHOTS, 'task-6-doze-strip.png')))


if __name__ == '__main__':
    main()
