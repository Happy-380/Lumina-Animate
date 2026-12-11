#!/usr/bin/env python3
"""
build_site.py  --  pixel grid (JSON) -> inline SVG + index.html  (task-1)

Why SVG instead of one box-shadow per pixel?
--------------------------------------------
The first draft (1x, 106x176 grid) used `box-shadow` per pixel - 10.5k shadows,
fine.  At 2x the same sprite is 42k pixels; a box-shadow is always square so
rectangles cannot be merged, and 42k+29k shadows in two CSS rules makes the
first paint crawl.  So the renderer changed, not the data:

    per colour  ->  ONE <path> made of merged rectangles

    M12 34h5v3z        (5x3 rectangle at 12,34, closed implicitly by z)

The grid is merged row-major with vertical extension (greedy) -> ~15k rects for
the girl instead of 42k cells, in 20 paths.  Still "code, not a picture":
no <img>, no data-URI, no network request, every pixel comes from
data/*.json and is emitted as path commands.

Outputs
    index.html                (page/template.html with the two <svg> injected)
    data/rects-{name}.json    (rect list, for debugging / later tools)
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
T1 = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(T1, "data")
TEMPLATE = os.path.join(T1, "page", "template.html")
OUT = os.path.join(T1, "index.html")


# --------------------------------------------------------------- rectangles
def to_rects(rows):
    """Greedy row-major rectangle cover: extend right, then downwards."""
    h, w = len(rows), len(rows[0])
    covered = [[False] * w for _ in range(h)]
    rects = []
    for y in range(h):
        x = 0
        while x < w:
            v = rows[y][x]
            if v < 0 or covered[y][x]:
                x += 1
                continue
            x2 = x
            while x2 + 1 < w and rows[y][x2 + 1] == v and not covered[y][x2 + 1]:
                x2 += 1
            y2 = y
            while y2 + 1 < h:
                if any(rows[y2 + 1][xx] != v or covered[y2 + 1][xx]
                       for xx in range(x, x2 + 1)):
                    break
                y2 += 1
            for yy in range(y, y2 + 1):
                for xx in range(x, x2 + 1):
                    covered[yy][xx] = True
            rects.append((x, y, x2 - x + 1, y2 - y + 1, v))
            x = x2 + 1
    return rects


def paths_by_color(rects, palette):
    """{colour -> 'M..h..v..z...'} keeping the shortest useful command form."""
    buckets = {}
    for x, y, w, h, v in rects:
        buckets.setdefault(v, []).append(f"M{x} {y}h{w}v{h}h-{w}z")
    return [(palette[v], "".join(d)) for v, d in sorted(buckets.items())]


def sprite_svg(data, name, label):
    rows = data["rows"]
    w, h = data["width"], data["height"]
    rects = to_rects(rows)
    paths = paths_by_color(rects, data["palette"])
    body = "\n      ".join(f'<path fill="{c}" d="{d}"/>' for c, d in paths)
    svg = (
        f'<svg class="sprite" viewBox="0 0 {w} {h}" shape-rendering="crispEdges"\n'
        f'         role="img" aria-label="{label}"\n'
        f'         data-width="{w}" data-height="{h}" data-cells="{w * h}"\n'
        f'         data-rects="{len(rects)}" data-colors="{len(paths)}">\n'
        f'      {body}\n'
        f'    </svg>'
    )
    return svg, rects, paths


def main():
    info = {}
    sprites = {}
    for name, label in (("girl", "粉发猫耳少女像素立绘"),
                        ("boy", "蓝发猫耳少年像素立绘")):
        with open(os.path.join(DATA, f"{name}.json"), encoding="utf-8") as f:
            data = json.load(f)
        svg, rects, paths = sprite_svg(data, name, label)
        sprites[name] = svg
        info[name] = dict(width=data["width"], height=data["height"],
                          cells=len(rects), colors=len(paths),
                          svg_kb=len(svg) // 1024)
        # debug dump of the rect list (kept small: just numbers)
        with open(os.path.join(DATA, f"rects-{name}.json"), "w", encoding="utf-8") as f:
            json.dump(rects, f, separators=(",", ":"))

    with open(TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    page = re.sub(r"<!--\s*\{\{GIRL\}\}\s*-->", lambda m: sprites["girl"], page)
    page = re.sub(r"<!--\s*\{\{BOY\}\}\s*-->", lambda m: sprites["boy"], page)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page)

    total = len(page) // 1024
    for k, v in info.items():
        print(f"{k}: {v['width']}x{v['height']} cells -> {v['cells']} rects "
              f"in {v['colors']} paths, svg {v['svg_kb']} KB")
    print(f"index.html -> {total} KB")


if __name__ == "__main__":
    main()
