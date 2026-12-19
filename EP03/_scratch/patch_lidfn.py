"""Replace lid_frames() in tools/build_site.py with _scratch/lid_frames_src.txt."""
import sys

P = 'tools/build_site.py'
NL = chr(10)
raw = open(P, 'rb').read().decode('utf-8')
crlf = '\r\n' in raw
t = raw.replace('\r\n', '\n')

new = open('_scratch/lid_frames_src.txt', encoding='utf-8').read().replace('\r\n', '\n').rstrip(NL)
i = t.index('def lid_frames(')
j = t.index('def skin_color(')
t = t[:i] + new + NL * 3 + t[j:]

out = t.replace('\n', '\r\n') if crlf else t
open(P, 'wb').write(out.encode('utf-8'))
print('lid_frames replaced')
