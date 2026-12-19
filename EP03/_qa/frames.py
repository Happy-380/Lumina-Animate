#!/usr/bin/env python3
"""frames.py -- pin a CSS animation to N points of its cycle and screenshot each.

    python _qa/frames.py --out _qa/frames --state walk --n 8
    python _qa/frames.py --out _qa/frames --state walk --n 8 --char girl --crop 0,0,0,0

Everything is headless and muted; one browser per frame, no window.

A "state" is a small dict below: the CSS classes to put on the character and the
animations to pin.  `--delay` pins `animation-delay` on the listed selectors, so
the frame is deterministic instead of depending on when the screenshot lands.
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
QA = os.path.join(ROOT, '_qa')
SRC = os.path.join(ROOT, 'index.html')

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

# selector list = what gets its animation pinned; delay = per-selector offset
STATES = {
    'walk': dict(
        cls='is-walking',
        step=0.46,
        cycle=0.92,
        pins={
            '%s .leg--l': 0.0,
            '%s .leg--lo-l': 0.0,
            '%s .leg--r': None,      # None = half a cycle later
            '%s .leg--lo-r': None,
            '%s .arm--l': -0.18,
            '%s .arm--lo-l': -0.18,
            '%s .arm--r': None,
            '%s .arm--lo-r': None,
            '%s .body': 0.0,
        },
    ),
    'pat': dict(cls='is-pat', step=1.9, cycle=1.9, pins={
        '%s .arm--up-l': 0.0, '%s .arm--up-r': 0.0,
        '%s .arm--lo-l': 0.0, '%s .arm--lo-r': 0.0, '%s .sprite': 0.0}),
    'shy': dict(cls='is-shy', step=1.3, cycle=1.3, pins={
        '%s .arm--up-l': 0.0, '%s .arm--up-r': 0.0,
        '%s .arm--lo-l': 0.0, '%s .arm--lo-r': 0.0}),
    'startle': dict(cls='is-startled', step=1.2, cycle=1.2, pins={
        '%s .arm--up-l': 0.0, '%s .arm--up-r': 0.0, '%s .body': 0.0}),
    'bow': dict(cls='is-bow', step=1.9, cycle=1.9, pins={
        '%s .part--torso': 0.0, '%s .part--head': 0.0, '%s .body': 0.0,
        '%s .arm--up-l': 0.0, '%s .arm--up-r': 0.0}),
    'hop': dict(cls='is-hop', step=1.1, cycle=1.1, pins={
        '%s .body': 0.0, '%s .arm--up-l': 0.0, '%s .arm--up-r': 0.0,
        '%s .leg--up-l': 0.0, '%s .leg--up-r': 0.0}),
    # 2026-12-14: the yawn squint is now two eyelid layers (.lidframe--half /
    # --closed); pin them too, otherwise the strip shows whatever phase the
    # screenshot happens to land on.
    'yawn': dict(cls='is-yawn', step=2.6, cycle=2.6, pins={
        '%s .body': 0.0, '%s .part--head': 0.0, '%s .part--torso': 0.0,
        '%s .arm--up-l': 0.0, '%s .arm--up-r': 0.0,
        '%s .lidframe--half': 0.0, '%s .lidframe--closed': 0.0}),
    'nod': dict(cls='is-nod', step=1.5, cycle=1.5, pins={'%s .part--torso': 0.0}),
    'shake': dict(cls='is-shake', step=1.5, cycle=1.5, pins={'%s .part--torso': 0.0}),
    'greet': dict(
        cls='is-greeting',
        step=2.4,
        cycle=2.4,
        pins={
            '%s .arm--l': 0.0,
            '%s .arm--lo-l': 0.0,
            '%s .arm--r': 0.0,
            '%s .arm--lo-r': 0.0,
            '%s .sprite': 0.0,
            '%s .body': 0.0,
        }),
}


def browser():
    for b in BROWSERS:
        if os.path.exists(b):
            return b
    sys.exit('no headless browser found')


def page(out_html, state, char, phase):
    html = open(SRC, encoding='utf-8').read()
    st = STATES[state]
    step = st['step']
    rules = []
    for sel, off in st['pins'].items():
        s = sel % ('.char--' + char)  # '%s' is the char class, e.g. .char--girl .leg--l
        cycle = st.get('cycle', step * 2)
        delay = (step * 0.5 if off is None else off * step) - phase * cycle
        rules.append(f'{s}{{animation-delay:{delay:.4f}s!important;'
                     f'animation-play-state:paused!important;}}')
    css = ('<style id="qa-pin">'
           + ''.join(rules)
           + '</style>')
    base = f'<base href="file:///{ROOT.replace(os.sep, "/")}/">'
    html = html.replace('<head>', '<head>' + base + css, 1)
    cls = st['cls']
    js = ("<script>addEventListener('DOMContentLoaded',()=>{"
          f"document.querySelector('.char--{char}').classList.add('{cls}');"
          "});</script>")
    html = html.replace('</body>', js + '</body>', 1)
    open(out_html, 'w', encoding='utf-8').write(html)
    return out_html


def shoot(path, png, size, profile):
    cmd = [browser(), '--headless=new', '--disable-gpu', '--mute-audio',
           '--no-first-run', '--no-default-browser-check',
           '--user-data-dir=' + profile, '--hide-scrollbars',
           f'--window-size={size}', '--virtual-time-budget=1500',
           f'--screenshot={png}', 'file:///' + path.replace(os.sep, '/')]
    subprocess.run(cmd, capture_output=True, text=True)
    if not os.path.exists(png):
        sys.exit('shot failed: ' + png)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(QA, 'frames'))
    ap.add_argument('--state', default='walk', choices=list(STATES))
    ap.add_argument('--char', default='girl')
    ap.add_argument('--n', type=int, default=8)
    ap.add_argument('--size', default='1440,920')
    ap.add_argument('--crop', default='', help='left,top,right,bottom for the strip')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    profile = os.path.join(QA, '.profile-frames')
    pngs = []
    for i in range(a.n):
        phase = i / a.n
        h = page(os.path.join(QA, 'frames.html'), a.state, a.char, phase)
        png = os.path.join(os.path.abspath(a.out), f'{a.state}-{a.char}-{i:02d}.png')
        shoot(h, png, a.size, profile)
        pngs.append(png)
        print(png)
    if a.crop:
        from PIL import Image, ImageDraw
        box = tuple(int(v) for v in a.crop.split(','))
        tiles = [Image.open(p).convert('RGB').crop(box) for p in pngs]
        w, h = tiles[0].size
        s = 2
        sheet = Image.new('RGB', (w * s * len(tiles) + 4 * len(tiles), h * s + 20), 'white')
        d = ImageDraw.Draw(sheet)
        for i, t in enumerate(tiles):
            x = i * (w * s + 4)
            d.text((x + 4, 4), f'{i / a.n:.2f}', fill=(80, 50, 70))
            sheet.paste(t.resize((w * s, h * s), Image.NEAREST), (x, 18))
        out = os.path.join(os.path.abspath(a.out), f'strip-{a.state}-{a.char}.png')
        sheet.save(out)
        print(out)


if __name__ == '__main__':
    main()
