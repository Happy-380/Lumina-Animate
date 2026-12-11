#!/usr/bin/env python3
"""arm_editor.py -- 生成「手臂分离 · 逐像素微调」单文件编辑器（task-3）。

把当前的像素网格、arms.json 掩码、css/anim.css 的肩轴点全部内嵌进一个 HTML，
输出 _preview/arm-editor.html。双击即用（file:// 也能跑，不需要起服务器）。

    python tools/arm_editor.py            # 生成 _preview/arm-editor.html
    python tools/arm_editor.py --open     # 生成后用默认浏览器打开

编辑器只改掩码（data/arms.json），不改 data/{girl,boy}.json 的像素数据。
保存/下载 arms.json 之后，回到仓库重跑：

    python tools/build_site.py            # arms.json -> index.html

约定：待机（手臂 0°）时合成必须和原图逐像素相同；编辑器顶部有「待机差异」实时显示。
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(ROOT, "data")
CSS = os.path.join(ROOT, "css")
PREVIEW = os.path.join(ROOT, "_preview")
TEMPLATE = os.path.join(HERE, "arm_editor.template.html")
OUT = os.path.join(PREVIEW, "arm-editor.html")

LABELS = {"girl": "粉发猫耳少女", "boy": "蓝发猫耳少年"}


def read_pivots(path):
    """从 anim.css 读肩轴点（和真实动画同一个 transform-origin）。"""
    css = open(path, encoding="utf-8").read()
    pivots = {}
    pat = re.compile(
        r"\.char--(girl|boy)\s+\.arm--([lr])\s*\{[^}]*?transform-origin:\s*"
        r"(-?[\d.]+)px\s+(-?[\d.]+)px")
    for m in pat.finditer(css):
        pivots.setdefault(m.group(1), {})["arm-" + m.group(2)] = [
            float(m.group(3)), float(m.group(4))]
    return pivots


def build():
    arms = json.load(open(os.path.join(DATA, "arms.json"), encoding="utf-8"))
    pivots = read_pivots(os.path.join(CSS, "anim.css"))

    chars = {}
    for key, label in LABELS.items():
        d = json.load(open(os.path.join(DATA, f"{key}.json"), encoding="utf-8"))
        if key not in arms:
            raise SystemExit(f"data/arms.json 里缺少 {key}")
        if (d["width"], d["height"]) != (arms[key]["width"], arms[key]["height"]):
            raise SystemExit(
                f"{key}: 网格 {d['width']}x{d['height']} 与 arms.json "
                f"{arms[key]['width']}x{arms[key]['height']} 不一致")
        chars[key] = {
            "label": label,
            "width": d["width"],
            "height": d["height"],
            "palette": d["palette"],
            "rows": d["rows"],          # 像素：-1 = 透明，>=0 = 调色板下标
            "arms": arms[key],          # 当前版本的手工掩码（编辑器加载它）
        }
    for key in chars:
        if key not in pivots:
            print(f"  ! {key}: anim.css 里没找到 transform-origin，"
                  f"编辑器预览会没有肩轴点", file=sys.stderr)

    sig = hashlib.sha1(
        json.dumps(arms, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:12]

    embed = {
        "build": {
            "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "sig": sig,
            "source": "data/arms.json + data/{girl,boy}.json + css/anim.css",
        },
        "pivots": pivots,
        "chars": chars,
    }

    html = open(TEMPLATE, encoding="utf-8").read()
    if "/*__EMBED__*/" not in html:
        raise SystemExit("模板里找不到 /*__EMBED__*/ 占位符")
    html = html.replace("/*__EMBED__*/", json.dumps(embed, ensure_ascii=False,
                                                    separators=(",", ":")))

    os.makedirs(PREVIEW, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)

    kb = len(html) / 1024
    print(f"arm editor -> {os.path.relpath(OUT, ROOT)}  ({kb:.0f} KB)  sig={sig}")
    for key, c in chars.items():
        a = arms[key]["arms"]
        print(f"  {key}: {c['width']}x{c['height']}  "
              f"arm-l={a['arm-l']['cells']} arm-r={a['arm-r']['cells']} "
              f"strand={arms[key]['strand']['cells']}  "
              f"pivot={pivots.get(key)}")
    return OUT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--open", action="store_true", help="生成后打开编辑器")
    args = ap.parse_args()
    out = build()
    if args.open:
        webbrowser.open("file:///" + out.replace(os.sep, "/"))


if __name__ == "__main__":
    main()
