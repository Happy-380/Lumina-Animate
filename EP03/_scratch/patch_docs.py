"""Append the 2026-12-14 sections to HANDOVER.md / NOTES.md."""
import sys

NL = chr(10)


def append(path, src):
    raw = open(path, 'rb').read().decode('utf-8')
    crlf = '\r\n' in raw
    t = raw.replace('\r\n', '\n')
    add = open(src, encoding='utf-8').read().replace('\r\n', '\n')
    if not t.endswith('\n'):
        t += '\n'
    t += '\n' + add.rstrip('\n') + '\n'
    open(path, 'wb').write((t.replace('\n', '\r\n') if crlf else t).encode('utf-8'))
    print('appended to', path)


def patch(path, pairs):
    raw = open(path, 'rb').read().decode('utf-8')
    crlf = '\r\n' in raw
    t = raw.replace('\r\n', '\n')
    for old, new in pairs:
        if t.count(old) != 1:
            sys.exit('%s: matched %d: %s' % (path, t.count(old), old[:100]))
        t = t.replace(old, new)
    open(path, 'wb').write((t.replace('\n', '\r\n') if crlf else t).encode('utf-8'))
    print('patched', path)


patch('HANDOVER.md', [
    ('> 更新：2026-12-02 · 当前版本：**骨架 + 表情 + 控制面板 + 抬手臂补板**',
     '> 更新：2026-12-14 · 当前版本：**骨架 + 表情 + 控制面板 + 抬手臂补板 + 像素眼皮**'),
    ('''7. 不要结束 `Lumina-Engine-Train.exe`。''',
     '''7. 不要结束 `Lumina-Engine-Train.exe`。
8. **别把皮肤圈塞回 `.part--eye`**：它是 `scale` 的对象，眨眼会把一圈皮肤压成浅色带（§9①）。
9. **别把 `eye_mask` 的种子阈值调回 168**：暗粉 / 暗蓝的刘海就会被当眼睛，眨眼拖头发（§9①）。'''),
])
append('HANDOVER.md', '_scratch/handover_append.md')
append('NOTES.md', '_scratch/notes_append.md')
