"""2026-12-14: cover the new doze action in the panel QA."""
import sys

P = '_qa/panel.mjs'
raw = open(P, 'rb').read().decode('utf-8')
crlf = '\r\n' in raw
t = raw.replace('\r\n', '\n')
old = "if (!['bow','hop','yawn','nod','shake'].includes(act)) continue;"
new = "if (!['bow','hop','yawn','doze','nod','shake'].includes(act)) continue;"
if t.count(old) != 1:
    sys.exit('matched %d' % t.count(old))
t = t.replace(old, new)
out = t.replace('\n', '\r\n') if crlf else t
open(P, 'wb').write(out.encode('utf-8'))
print('patched', P)
