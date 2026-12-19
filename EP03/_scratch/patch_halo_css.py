"""Add the eyehalo translate rule next to the eye's gaze translate."""
import sys

P = 'css/reactions.css'
raw = open(P, 'rb').read().decode('utf-8')
crlf = '\r\n' in raw
t = raw.replace('\r\n', '\n')

old = '''.part--eye {
  translate: var(--look-x, 0) var(--look-y, 0);
  transition: translate .14s ease-out;
}'''
new = '''.part--eye {
  translate: var(--look-x, 0) var(--look-y, 0);
  transition: translate .14s ease-out;
}
/* 2026-12-14：眼睛外面那圈皮肤（缓冲圈）单独一层：跟着视线走，但不跟着眨眼 scale。
   否则一眨眼，皮肤圈被压扁成一条浅色带，糊住眼睛上方的刘海。 */
.part--eyehalo {
  translate: var(--look-x, 0) var(--look-y, 0);
  transition: translate .14s ease-out;
  pointer-events: none;
}'''
if t.count(old) != 1:
    sys.exit('anchor matched %d times' % t.count(old))
t = t.replace(old, new)
out = t.replace('\n', '\r\n') if crlf else t
open(P, 'wb').write(out.encode('utf-8'))
print('patched', P)
