"""frames.py: pin the new eyelid layers for the yawn strip (they replaced the eye scale)."""
import sys

P = '_qa/frames.py'
raw = open(P, 'rb').read().decode('utf-8')
crlf = '\r\n' in raw
t = raw.replace('\r\n', '\n')
old = """    'yawn': dict(cls='is-yawn', step=2.6, cycle=2.6, pins={
        '%s .body': 0.0, '%s .part--head': 0.0, '%s .part--torso': 0.0,
        '%s .arm--up-l': 0.0, '%s .arm--up-r': 0.0, '%s .part--eye': 0.0}),"""
new = """    # 2026-12-14: the yawn squint is now two eyelid layers (.lidframe--half /
    # --closed); pin them too, otherwise the strip shows whatever phase the
    # screenshot happens to land on.
    'yawn': dict(cls='is-yawn', step=2.6, cycle=2.6, pins={
        '%s .body': 0.0, '%s .part--head': 0.0, '%s .part--torso': 0.0,
        '%s .arm--up-l': 0.0, '%s .arm--up-r': 0.0,
        '%s .lidframe--half': 0.0, '%s .lidframe--closed': 0.0}),"""
if t.count(old) != 1:
    sys.exit('matched %d' % t.count(old))
t = t.replace(old, new)
open(P, 'wb').write((t.replace('\n', '\r\n') if crlf else t).encode('utf-8'))
print('patched', P)
