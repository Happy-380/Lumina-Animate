#!/usr/bin/env bash
# 像素数据 + 页面：assets -> data/*.json -> index.html(内联 SVG)
#   ./build.sh                        # 默认 h=352(2x) colors=20 sat=1.0
#   ./build.sh h=704 colors=24        # 4x，体积会翻 ~4 倍
set -e
cd "$(dirname "$0")"
python pixelize.py "$@"
python build_site.py
