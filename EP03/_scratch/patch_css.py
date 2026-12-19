"""2026-12-14 feedback (1): switch action squints from eye-scale to eyelid frames."""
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


LID_BLOCK = open('_scratch/lid_block.css', encoding='utf-8').read().rstrip('\n')

patch('css/anim.css', [
    ('.scene.no-blink .lid--half,\n.scene.no-blink .lid--closed { opacity: 0 !important; animation: none !important; }',
     '.scene.no-blink .lid--half,\n.scene.no-blink .lid--closed { opacity: 0 !important; animation: none !important; }\n\n'
     + LID_BLOCK),
    ('''.char.is-yawn .part--eye { animation: yawn-eye 2.6s cubic-bezier(.4, 0, .3, 1); }
@keyframes yawn-eye {
  0%, 12%   { scale: 1 1; }
  30%, 62%  { scale: 1 calc(1 - .88 * var(--act-amp)); }
  80%, 100% { scale: 1 1; }
}''',
     '/* 2026-12-14: the yawn squint is now .lidframe--half / --closed (see the lid block above) */'),
    ('''.char.is-ear .part--eye  { animation: micro-ear-squint 1.1s ease-in-out; }
@keyframes micro-ear-squint {
  0%, 100% { scale: 1 1; }
  40%, 70% { scale: 1 .86; }
}''',
     '/* 2026-12-14: the ear-twitch squint is now .lidframe--half (see the lid block above) */'),
    ('''  .part--arm { animation: none !important; }
  .part--eye { animation: none !important; }''',
     '''  .part--arm { animation: none !important; }
  .part--eye { animation: none !important; }
  .lidframe { animation: none !important; }'''),
])

patch('css/reactions.css', [
    ('.char.is-pat .part--eye { animation: happy-eyes .9s steps(1, end) 2; }',
     '/* 2026-12-14: the pat squint is now .lidframe--closed (see anim.css) */'),
    ('''@keyframes happy-eyes {
  0%, 100% { scale: 1 1; }
  40%, 90% { scale: 1.06 .42; }
}

''', ''),
    ('''  .char .part--eye,''',
     '''  .char .part--eye,
  .char .lidframe,'''),
])
