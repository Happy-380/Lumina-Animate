// task-4/task-5 -- runtime for the local deformer meshes (see tools/deform_mesh.py).
// Each vertex has soft weights for four rotation deformers.  The limb's live
// CSS rotate/translate is read every frame and applied around its pivot:
//     p' = pivot + R(angle*w) * (p-pivot) + translate*w
// The mesh cells that touch a joint mask have w=1, the outer edge w=0, so the
// seam stays glued while the surrounding cloth stretches.
// v2 (2026-11-15): the arm mesh only covers the arm-TOP <-> shoulder seam (the
// top rows of the sleeve seed it), and the arm cells are drawn ON TOP of their
// own static pixels, so warping them can never expose the background.
(() => {
'use strict';

// task-5: every mesh names the limbs it listens to in `data-joints`
// (in vertex-weight order).  The shoulder/hip band listens to the upper
// segments; the elbow/knee band listens to the lower one.
const SELECTORS = {
  'arm-up-l': '.arm--up-l', 'arm-up-r': '.arm--up-r',
  'leg-up-l': '.leg--up-l', 'leg-up-r': '.leg--up-r',
  'arm-lo-l': '.arm--lo-l', 'arm-lo-r': '.arm--lo-r',
  'leg-lo-l': '.leg--lo-l', 'leg-lo-r': '.leg--lo-r',
  // task-7: the head bone also deforms the face (face + hair follow the head)
  'head': '.part--head',
};
const D2R = Math.PI / 180;

function num(v) {
  const n = parseFloat(v);
  return Number.isFinite(n) ? n : 0;
}
function parseAngle(s) {
  if (!s || s === 'none') return 0;
  const v = num(s);
  if (s.endsWith('rad')) return v;
  if (s.endsWith('turn')) return v * 360;
  if (s.endsWith('grad')) return v * 0.9;
  return v; // deg (or unitless)
}
function parseTranslate(s) {
  if (!s || s === 'none') return [0, 0];
  const m = s.match(/-?[\d.]+(?:e[-+]?\d+)?/g);
  if (!m) return [0, 0];
  return [parseFloat(m[0]) || 0, m.length > 1 ? parseFloat(m[1]) || 0 : 0];
}

function makeRig(group) {
  const sprite = group.closest('svg.sprite');
  const char = group.closest('.char') || sprite.closest('.char');
  const id = group.dataset.mesh;
  const dataEl = document.getElementById('deform-' + id);
  if (!dataEl) return null;
  const data = JSON.parse(dataEl.textContent);
  const polys = [...group.querySelectorAll('polygon')];
  if (polys.length !== data.polys.length) {
    console.warn('[deform] polygon/data mismatch', id, polys.length, data.polys.length);
  }
  const names = (group.dataset.joints || '').split(',').filter(Boolean);
  if (!names.length) return null;
  const limbs = [];
  for (const name of names) {
    const el = char.querySelector(SELECTORS[name] || '');
    if (!el) return null;
    const cs = getComputedStyle(el);
    const boxMode = cs.transformBox;
    const org = (cs.transformOrigin || '0px 0px').split(/\s+/).map(num);
    let px = org[0] || 0, py = org[1] || 0;
    if (boxMode === 'fill-box' || boxMode === 'border-box') {
      const b = el.getBBox();
      px += b.x;
      py += b.y;
    }
    limbs.push({ name, el, px, py });
  }
  // A seam band whose host pixels are still drawn underneath can be hidden
  // entirely while parked: at rest it paints the same colours as the limb.
  // The shoulder/hip mesh must stay visible -- its leg cells are cut out of base.
  const canHide = group.dataset.hideWhenParked === 'true';
  // "is this joint actually moving?" threshold -- arms/legs sit at rest with the
  // idle sway (+-1.6deg), the head band must answer 1deg expression tilts too.
  const minAngle = num(group.dataset.minAngle) || 2.5;
  return { id, group, sprite, data, polys, limbs, canHide, minAngle };
}

const rigs = [...document.querySelectorAll('g.deform')].map(makeRig).filter(Boolean);
if (rigs.length) {
  // Debug mesh: M (or ?mesh=1) shows the warped cell outlines.
  const meshOn = /[?&]mesh=1\b/.test(location.search);
  const setMesh = (on) => {
    for (const r of rigs) r.sprite.classList.toggle('mesh-on', on);
  };
  setMesh(meshOn);
  addEventListener('keydown', (e) => {
    if ((e.key === 'm' || e.key === 'M') && !e.ctrlKey && !e.metaKey && !e.altKey) {
      setMesh(!rigs[0].sprite.classList.contains('mesh-on'));
    }
  });

  const last = new Array(rigs.length).fill('');
  const restPoints = rigs.map(r => r.polys.map(p => p.getAttribute('points')));

  function update() {
    for (let ri = 0; ri < rigs.length; ri++) {
      const rig = rigs[ri];
      const st = [];
      let sig = '';
      for (const limb of rig.limbs) {
        const cs = getComputedStyle(limb.el);
        const a = parseAngle(cs.rotate);
        const t = parseTranslate(cs.translate);
        st.push({ a, tx: t[0], ty: t[1], px: limb.px, py: limb.py });
        sig += a + ',' + t[0] + ',' + t[1] + ';';
      }
      // Idle arm sway is only ±1.6deg; keep the mesh parked at rest so the
      // idle frame stays pixel-identical to task-3.  Real gestures are > 2.5deg.
      let active = false;
      for (const s of st) {
        if (Math.abs(s.a) > rig.minAngle || Math.abs(s.tx) > 0.01 || Math.abs(s.ty) > 0.01) active = true;
      }
      if (!active) {
        if (last[ri] !== 'rest') {
          for (let p = 0; p < rig.polys.length; p++) rig.polys[p].setAttribute('points', restPoints[ri][p]);
          if (rig.canHide) rig.group.style.display = 'none';
          last[ri] = 'rest';
        }
        continue;
      }
      if (sig === last[ri]) continue;
      if (last[ri] === 'rest' && rig.canHide) rig.group.style.display = '';
      last[ri] = sig;

      const verts = rig.data.verts, n = verts.length;
      const nj = rig.limbs.length;
      const pos = new Float32Array(n * 2);
      for (let i = 0; i < n; i++) {
        const v = verts[i];
        let x = v[0], y = v[1];
        for (let j = 0; j < nj; j++) {
          const w = v[2 + j];
          if (w <= 0.0005) continue;
          const s = st[j];
          const ang = s.a * D2R * w;
          const dx = x - s.px, dy = y - s.py;
          const c = Math.cos(ang), sn = Math.sin(ang);
          x = s.px + dx * c - dy * sn + s.tx * w;
          y = s.py + dx * sn + dy * c + s.ty * w;
        }
        pos[i * 2] = x;
        pos[i * 2 + 1] = y;
      }
      for (let p = 0; p < rig.data.polys.length; p++) {
        const idx = rig.data.polys[p];
        let s = '';
        for (let k = 0; k < idx.length; k++) {
          const q = idx[k] * 2;
          if (k) s += ' ';
          s += Math.round(pos[q] * 100) / 100 + ',' + Math.round(pos[q + 1] * 100) / 100;
        }
        rig.polys[p].setAttribute('points', s);
      }
    }
    requestAnimationFrame(update);
  }
  requestAnimationFrame(update);
}
})();
