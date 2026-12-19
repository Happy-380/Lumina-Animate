#!/usr/bin/env python3
"""serve.py -- task-6 编辑器用的本地服务（静态文件 + 保存接口 + 自动构建）。

    python tools/serve.py                 # http://127.0.0.1:8778/editor/
    python tools/serve.py --port 8790

和 Plan-B 那个服务**互不影响**（Plan-B 用 8777，这个默认 8778），
可以同时开着。

接口：
    POST /api/eyes     body = {char: {eyes:[{box, frames:{open,half,closed}}]}}
        -> 写 data/eyes/<角色>.json       （逐像素画板：睁/半闭/闭 三帧）
    POST /api/mouths   body = {char: {box, exprs:{joy:[...], sad:[...]}}}
        -> 写 data/mouths/<角色>.json     （6 种嘴型）
    POST /api/build    {}
        -> 跑 tools/build_site.py，把上面两份数据打进 index.html（约 5 秒）

不开服务也能用：编辑器里的「导出」会给你能直接存盘的 JSON。
"""
import argparse
import json
import os
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, 'data')
EYES_DIR = os.path.join(DATA, 'eyes')
MOUTHS_DIR = os.path.join(DATA, 'mouths')
BUILD = os.path.join(HERE, 'build_site.py')

_build_lock = threading.Lock()


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    return os.path.getsize(path)


def write_eyes(pack):
    names = []
    for ch, data in pack.items():
        p = os.path.join(EYES_DIR, f'{ch}.json')
        _write_json(p, data)
        names.append(os.path.relpath(p, ROOT))
    return names


def write_mouths(pack):
    names = []
    for ch, data in pack.items():
        p = os.path.join(MOUTHS_DIR, f'{ch}.json')
        _write_json(p, data)
        names.append(os.path.relpath(p, ROOT))
    return names


def run_build():
    """跑 build_site.py（生成 index.html）。串行执行，避免两个保存撞一起。"""
    with _build_lock:
        r = subprocess.run([sys.executable, BUILD], cwd=ROOT,
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        return r.returncode, (r.stdout or '')[-4000:], (r.stderr or '')[-2000:]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def end_headers(self):
        # 不许缓存：编辑器读 data/*.json 和 index.html，旧缓存会“保存了但没变”
        self.send_header('Cache-Control', 'no-store, max-age=0')
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write('[serve] ' + fmt % args + '\n')

    def _json(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        raw = self.rfile.read(n).decode('utf-8') or '{}'
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            return self._json(400, {'ok': False, 'error': f'JSON 解析失败：{exc}'})
        try:
            if self.path.startswith('/api/eyes'):
                files = write_eyes(data)
                print(f'[serve] 眼睛画板已写入 {files}')
                return self._json(200, {'ok': True, 'files': files})
            if self.path.startswith('/api/mouths'):
                files = write_mouths(data)
                print(f'[serve] 嘴型已写入 {files}')
                return self._json(200, {'ok': True, 'files': files})
            if self.path.startswith('/api/build'):
                code, out, err = run_build()
                print(f'[serve] build_site.py -> {code}')
                return self._json(200 if code == 0 else 500,
                                  {'ok': code == 0, 'out': out, 'err': err})
        except Exception as exc:                                   # noqa: BLE001
            import traceback
            traceback.print_exc()
            return self._json(500, {'ok': False, 'error': str(exc)})
        return self._json(404, {'ok': False, 'error': 'unknown endpoint'})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8778)
    ap.add_argument('--host', default='127.0.0.1')
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f'[serve] task-6 editor -> http://{a.host}:{a.port}/editor/')
    print(f'[serve] 根目录 {ROOT}')
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print('[serve] bye')


if __name__ == '__main__':
    main()
