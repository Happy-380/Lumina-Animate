#!/usr/bin/env python3
"""shoot.py -- headless screenshots for task-4 QA.

Builds frozen-animation harness pages from task-4/index.html (and a task-3
frozen page for the pixel-diff baseline), then screenshots them with a headless
browser.  No visible window, audio muted (mute-audio), nothing to close.

    python _qa/shoot.py --out _scratch/shots          # all states
    python _qa/shoot.py --out _scratch/shots girl-l52 # one state
"""
import argparse, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
T4 = os.path.join(ROOT)
QA = os.path.join(ROOT, "_qa")

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

FREEZE = ("*,*::before,*::after{animation:none!important;transition:none!important;}"
          ".char{--dx:0px!important;--lean:0deg!important;}"
          ".body{translate:0 0!important;rotate:0deg!important;scale:1!important;}")

STATES = {
    "idle": [],
    "girl-l52": [(".char--girl .arm--l", "rotate:52deg!important;")],
    "girl-l62": [(".char--girl .arm--l", "rotate:62deg!important;")],
    "girl-pat": [(".char--girl .arm--l", "rotate:42deg!important;"),
                 (".char--girl .arm--r", "rotate:-42deg!important;")],
    "girl-startle": [(".char--girl .arm--l", "rotate:62deg!important;"),
                     (".char--girl .arm--r", "rotate:-62deg!important;")],
    "girl-walk": [(".char--girl .leg--l", "rotate:8deg!important;translate:-1px 0!important;"),
                  (".char--girl .leg--r", "rotate:-7deg!important;translate:1px 0!important;")],
    "boy-up": [(".char--boy .arm--l", "rotate:118deg!important;"),
               (".char--boy .arm--r", "rotate:-118deg!important;")],
    "boy-pat": [(".char--boy .arm--l", "rotate:42deg!important;"),
                (".char--boy .arm--r", "rotate:-42deg!important;")],
    "boy-walk": [(".char--boy .leg--l", "rotate:8deg!important;"),
                 (".char--boy .leg--r", "rotate:-7deg!important;")],
    # ---- task-5: two-segment limbs ----
    "girl-elbow": [(".char--girl .arm--l", "rotate:52deg!important;"),
                   (".char--girl .arm--lo-l", "rotate:-40deg!important;")],
    "girl-elbow-pos": [(".char--girl .arm--l", "rotate:52deg!important;"),
                       (".char--girl .arm--lo-l", "rotate:34deg!important;")],
    "girl-wrist": [(".char--girl .arm--l", "rotate:18deg!important;"),
                   (".char--girl .arm--lo-l", "rotate:-58deg!important;")],
    "girl-knee": [(".char--girl .leg--l", "rotate:8deg!important;"),
                  (".char--girl .leg--r", "rotate:-8deg!important;"),
                  (".char--girl .leg--lo-l", "rotate:-18deg!important;"),
                  (".char--girl .leg--lo-r", "rotate:-3deg!important;")],
    "girl-knee-nomesh": [(".deform", "display:none!important;"),
                         (".char--girl .leg--l", "rotate:8deg!important;"),
                         (".char--girl .leg--r", "rotate:-8deg!important;"),
                         (".char--girl .leg--lo-l", "rotate:-18deg!important;"),
                         (".char--girl .leg--lo-r", "rotate:-3deg!important;")],
    "boy-elbow": [(".char--boy .arm--l", "rotate:64deg!important;"),
                  (".char--boy .arm--lo-l", "rotate:-46deg!important;"),
                  (".char--boy .arm--r", "rotate:-64deg!important;"),
                  (".char--boy .arm--lo-r", "rotate:46deg!important;")],
    # the walk phase with the new knee sign: thigh forward, calf trailing
    "girl-walk-knee": [(".char--girl .leg--l", "rotate:8deg!important;translate:-1px 0!important;"),
                       (".char--girl .leg--r", "rotate:-8deg!important;translate:1px 0!important;"),
                       (".char--girl .leg--lo-l", "rotate:-18deg!important;"),
                       (".char--girl .leg--lo-r", "rotate:-3deg!important;"),
                       (".char--girl .arm--l", "rotate:-7deg!important;"),
                       (".char--girl .arm--r", "rotate:7deg!important;"),
                       (".char--girl .arm--lo-l", "rotate:6deg!important;"),
                       (".char--girl .arm--lo-r", "rotate:16deg!important;")],
    # same poses with every deformer mesh hidden: the diff vs the normal shot
    # is exactly what the meshes contribute
    "girl-elbow-nomesh": [(".deform", "display:none!important;"),
                          (".char--girl .arm--l", "rotate:52deg!important;"),
                          (".char--girl .arm--lo-l", "rotate:-40deg!important;")],
    # 隐藏手臂，看袖后到底缺了什么（补头发的诊断用）
    "girl-noarm": [(".char--girl .arm--up-l", "display:none!important;"),
                   (".char--girl .arm--lo-l", "display:none!important;")],
    # ---- task-6: expressions (attribute, so drive them with a tiny script) ----
    "expr-joy": dict(js="document.querySelectorAll('.char').forEach(el=>el.dataset.expr='joy')"),
    "expr-sad": dict(js="document.querySelectorAll('.char').forEach(el=>el.dataset.expr='sad')"),
    "expr-surprise": dict(js="document.querySelectorAll('.char').forEach(el=>el.dataset.expr='surprise')"),
    "expr-angry": dict(js="document.querySelectorAll('.char').forEach(el=>el.dataset.expr='angry')"),
    "expr-shy": dict(js="document.querySelectorAll('.char').forEach(el=>el.dataset.expr='shy')"),
    # ---- task-6: bones driven by the panel variables ----
    "pose-arm": dict(css=[(".char--girl .arm--l", "rotate:var(--r-arm-up-l,0deg)!important;"),
                          (".char--girl .arm--lo-l", "rotate:var(--r-arm-lo-l,0deg)!important;")],
                     js="const e=document.querySelector('.char--girl');e.classList.add('is-posed');"
                        "e.style.setProperty('--r-arm-up-l','54deg');"
                        "e.style.setProperty('--r-arm-lo-l','38deg');"),
    "pose-lean": dict(css=[(".char--girl", "--r-torso:9deg;")],
                      js="const e=document.querySelector('.char--girl');e.classList.add('is-posed');"
                         "e.style.setProperty('--r-torso','9deg');"
                         "e.style.setProperty('--r-arm-up-l','20deg');"
                         "e.style.setProperty('--r-arm-up-r','-20deg');"),
    # 面板收起来，用来和 task-5 的 idle 做逐像素回归
    "idle-nopanel": dict(js="document.getElementById('panel').classList.add('is-hidden');"
                             "const b=document.getElementById('panel-open');if(b)b.style.display='none';"),    # 摆腿：只转大腿（脚会跟着翘） vs 大腿+膝盖反向（脚面找平）
    "pose-leg-thigh": dict(css=[(".char--girl .leg--l", "rotate:var(--r-leg-up-l,0deg)!important;"),
                                (".char--girl .leg--lo-l", "rotate:var(--r-leg-lo-l,0deg)!important;")],
                           js="const e=document.querySelector('.char--girl');e.classList.add('is-posed');"
                              "e.style.setProperty('--r-leg-up-l','20deg');"),
    "pose-leg-both": dict(css=[(".char--girl .leg--l", "rotate:var(--r-leg-up-l,0deg)!important;"),
                               (".char--girl .leg--lo-l", "rotate:var(--r-leg-lo-l,0deg)!important;")],
                          js="const e=document.querySelector('.char--girl');e.classList.add('is-posed');"
                             "e.style.setProperty('--r-leg-up-l','20deg');"
                             "e.style.setProperty('--r-leg-lo-l','-16deg');"),    # ---- task-6: 新动作（CSS 类动作）
    "bow": dict(js="document.querySelectorAll('.char').forEach(el=>el.classList.add('is-bow'))"),
    "hop": dict(js="document.querySelectorAll('.char').forEach(el=>el.classList.add('is-hop'))"),
    "yawn": dict(js="document.querySelectorAll('.char').forEach(el=>el.classList.add('is-yawn'))"),
    "nod": dict(js="document.querySelectorAll('.char').forEach(el=>el.classList.add('is-nod'))"),
    "shake": dict(js="document.querySelectorAll('.char').forEach(el=>el.classList.add('is-shake'))"),
    "rig": dict(js="document.querySelectorAll('svg.sprite').forEach(s=>s.classList.add('rig-on'))"),
    "rig-posed": dict(js="document.querySelectorAll('svg.sprite').forEach(s=>s.classList.add('rig-on'));"
                           "const e=document.querySelector('.char--girl');e.classList.add('is-posed');"
                           "e.style.setProperty('--r-arm-up-l','58deg');"
                           "e.style.setProperty('--r-arm-lo-l','36deg');"
                           "e.style.setProperty('--r-torso','-5deg');"),
    "boy-up64": [(".char--boy .arm--l", "rotate:64deg!important;"),
                 (".char--boy .arm--r", "rotate:-64deg!important;")],
    "boy-fore": [(".char--boy .arm--lo-l", "rotate:-46deg!important;"),
                 (".char--boy .arm--lo-r", "rotate:46deg!important;")],
    "boy-knee": [(".char--boy .leg--l", "rotate:8deg!important;"),
                 (".char--boy .leg--r", "rotate:-8deg!important;"),
                 (".char--boy .leg--lo-l", "rotate:26deg!important;"),
                 (".char--boy .leg--lo-r", "rotate:4deg!important;")],
}


def browser():
    for b in BROWSERS:
        if os.path.exists(b):
            return b
    sys.exit("no headless browser found")


GREEN_BG = ("html,body,.scene{background:#00ff00!important;background-image:none!important;}"
            ".layer--sky,.layer--back,.layer--floor,.layer--front{display:none!important;}"
            ".contact{display:none!important;}")


MESH_JS = ("<script>addEventListener('DOMContentLoaded',()=>{"
           "document.querySelectorAll('svg.sprite').forEach(s=>s.classList.add('mesh-on'));"
           "});</script>")


def page(src_html, out_html, spec, green=False, mesh=False):
    # a state is either a list of css rules or {"css": [...], "js": "..."}
    rules = spec.get("css", []) if isinstance(spec, dict) else spec
    extra_js = spec.get("js", "") if isinstance(spec, dict) else ""
    html = open(src_html, encoding="utf-8").read()
    css = ["<style id='qa-freeze'>", FREEZE, ".part--arm-back{opacity:0!important;}",
           *( [GREEN_BG] if green else [] ),
           *[f"{sel}{{{body}}}" for sel, body in rules], "</style>"]
    base = f'<base href="file:///{os.path.dirname(src_html).replace(os.sep, "/")}/">'
    html = re.sub(r"<head>", "<head>" + base + "".join(css), html, count=1)
    if mesh:
        html = html.replace("</body>", MESH_JS + "</body>")
    if extra_js:
        html = html.replace("</body>", f"<script>{extra_js}</script></body>")
    open(out_html, "w", encoding="utf-8").write(html)
    return out_html


def shoot(path, png, size="1440,920", budget=2500):
    png = os.path.abspath(png)
    cmd = [browser(), "--headless=new", "--disable-gpu", "--mute-audio",
           "--no-first-run", "--no-default-browser-check",
           "--user-data-dir=" + os.path.join(QA, ".profile"),
           "--hide-scrollbars", f"--window-size={size}",
           f"--virtual-time-budget={budget}", f"--screenshot={png}",
           "file:///" + path.replace(os.sep, "/")]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not os.path.exists(png):
        sys.exit("shot failed (%s):\n%s\n%s" % (r.returncode, r.stdout[-2000:], r.stderr[-2000:]))
    return png


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "_scratch", "shots"))
    ap.add_argument("--size", default="1440,920")
    ap.add_argument("--src", default=os.path.join(T4, "index.html"))
    ap.add_argument("--mesh", action="store_true", help="add .mesh-on (wireframe)")
    ap.add_argument("--green-bg", action="store_true",
                    help="hide the scene background and paint it green (hole detection)")
    ap.add_argument("tags", nargs="*")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tags = a.tags or list(STATES)
    for tag in tags:
        suffix = "-green" if a.green_bg else ""
        h = page(a.src, os.path.join(QA, f"gap-{tag}{suffix}.html"), STATES[tag],
                 green=a.green_bg, mesh=a.mesh)
        png = os.path.join(os.path.abspath(a.out), f"{tag}{'-mesh' if a.mesh else ''}.png")
        shoot(h, png, a.size)
        print(png)


if __name__ == "__main__":
    main()
