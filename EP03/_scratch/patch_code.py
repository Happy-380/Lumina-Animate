"""2026-12-14: new doze action + feedback (2) = option B (smaller eye deflection)."""
import sys


def patch(path, pairs):
    raw = open(path, 'rb').read().decode('utf-8')
    crlf = '\r\n' in raw
    t = raw.replace('\r\n', '\n')
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            sys.exit('%s: matched %d times: %s' % (path, n, old[:120]))
        t = t.replace(old, new)
    out = t.replace('\n', '\r\n') if crlf else t
    open(path, 'wb').write(out.encode('utf-8'))
    print('patched', path)


patch('js/rig.js', [
    ('''    yawn: ['is-yawn', 2600],''',
     '''    yawn: ['is-yawn', 2600],
    doze: ['is-doze', 4600],'''),
])

patch('page/template.html', [
    ('''      <button class="chip" data-act="yawn">打哈欠</button>''',
     '''      <button class="chip" data-act="yawn">打哈欠</button>
      <button class="chip" data-act="doze">打瞌睡</button>'''),
])

patch('js/app.js', [
    ('''    const lx = clamp(dxCells * 0.11, -2.5, 2.5);
    const ly = clamp(dyCells * 0.07, -1.8, 1.8);''',
     '''    // 2026-12-14 反馈②（选了 B：把眼睛的偏转压到 0~2 之间）：
    // 眼睛几乎占满眼窝，原来最多挪 2.5 / 1.8 格，头不动、只有眼珠在脸上滑，
    // 歪头 / 摆姿势时特别明显。现在横向 ≤2 格、纵向 ≤1 格，
    // 连着看只会觉得“瞄了一眼”，不会脱开眼窝。
    const lx = clamp(dxCells * 0.10, -2, 2);
    const ly = clamp(dyCells * 0.06, -1, 1);'''),
    ('''    c.svg.style.setProperty('--lean', `${(lx * 1.3).toFixed(2)}deg`);''',
     '''    c.svg.style.setProperty('--lean', `${(lx * 0.9).toFixed(2)}deg`);'''),
])
