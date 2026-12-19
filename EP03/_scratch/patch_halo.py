"""Move the skin halo out of the eye group: the blink scale must not drag it."""
import sys

P = 'tools/build_site.py'
NL = chr(10)
raw = open(P, 'rb').read().decode('utf-8')
crlf = '\r\n' in raw
t = raw.replace('\r\n', '\n')


def sub(old, new, count=1):
    global t
    n = t.count(old)
    if n != count:
        sys.exit('matched %d times (want %d): %s' % (n, count, old[:160]))
    t = t.replace(old, new)


# 1) keep the halo rects in their own list instead of gluing them onto the eye part
sub('''    parts = split_parts(to_rects(body_grid.tolist()), eyes, hip, W, masks=eye_masks)
    # 皮肤圈**不从 base 里挖走**（它是一层叠加）：挪开时底下还是同一块皮肤
    for key, halo in (("eye--l", halos[0]), ("eye--r", halos[1])):
        parts[key].extend(to_rects(np.where(halo, g, -1).tolist()))''',
    '''    parts = split_parts(to_rects(body_grid.tolist()), eyes, hip, W, masks=eye_masks)
    # 皮肤圈**不从 base 里挖走**（它是一层叠加）：挪开时底下还是同一块皮肤。
    # 2026-12-14：它也不再塞进眼睛组 —— 眨眼是给整只眼做 scale，
    # 皮肤圈跟着一起压扁的话就会在眼睛上方糊出一条浅色带（把刘海盖掉）。
    # 现在它是一层单独的 .part--eyehalo：跟着视线 translate，但永远不 scale。
    eye_halos = [to_rects(np.where(h, g, -1).tolist()) for h in halos]''')

# 2) emit the halo groups in front of the eyes (they are skin, so below is fine)
sub('''        f'      <g data-part="eyepad" class="part part--eyepad">{face_patch}</g>',
        f'      {eye_group("eye-l", parts["eye--l"], 0, lid_l)}',''',
    '''        f'      <g data-part="eyepad" class="part part--eyepad">{face_patch}</g>',
        f'      {halo_group("eyehalo-l", eye_halos[0], "l")}',
        f'      {halo_group("eyehalo-r", eye_halos[1], "r")}',
        f'      {eye_group("eye-l", parts["eye--l"], 0, lid_l)}',''')

sub('''    def eye_group(part, rects, idx, lid):''',
    '''    def halo_group(name, rects, side):
        """皮肤缓冲圈：跟着视线走，不跟着眨眼压扁（见上面 eye_halos 的注释）"""
        if not rects:
            return ""
        return group(name, rects, palette,
                     f"part part--eyehalo eyehalo eyehalo--{side}")

    def eye_group(part, rects, idx, lid):''')

out = t.replace('\n', '\r\n') if crlf else t
open(P, 'wb').write(out.encode('utf-8'))
print('patched', P)
