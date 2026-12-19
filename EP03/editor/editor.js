/* ============================================================
   task-6 · 表情 / 眼睛画板（本地服务 tools/serve.py 提供保存）
     * 眼睛：每只眼 睁 / 半闭 / 闭 三张画板（逐像素）
     * 表情：6 种嘴型各一张小板
     * 保存 = 写 data/eyes/<角色>.json、data/mouths/<角色>.json，
       再自动跑 tools/build_site.py 打进 index.html
   ============================================================ */
(() => {
  'use strict';

  const $ = (s) => document.querySelector(s);
  const $$ = (s) => [...document.querySelectorAll(s)];
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const hex2rgb = (h) => {
    const s = h.replace('#', '');
    return [parseInt(s.slice(0, 2), 16), parseInt(s.slice(2, 4), 16), parseInt(s.slice(4, 6), 16)];
  };

  const state = {
    who: 'girl',
    tab: 'eyes',
    eye: 0,
    frame: 'closed',
    expr: 'joy',
    tool: 'pencil',
    size: 1,
    color: '#58303a',
    zoom: 6,
    ox: 0,
    oy: 0,
    showArt: true,
    artAlpha: 0.55,
    showBox: true,
  };

  const SPRITE = {};
  const PARTS = {};
  const savedEyes = {};
  const savedMouths = {};
  const boards = {};
  const undoStack = {};
  const pristine = {};          // pristine[key] = 底稿签名（用来标“这一帧还没改”）
  const pristineMaps = {};      // pristineMaps[key] = 底稿快照（逐像素对比：只有改过的像素才不透明）

  const log = (msg) => {
    const el = $('#log');
    if (el) el.textContent = (msg + '\n' + el.textContent).slice(0, 4000);
  };

  /* ---------------------------------------------------------- 数据 */
  async function fetchJSON(url, fallback = null) {
    try {
      const r = await fetch(url, { cache: 'no-store' });
      if (!r.ok) return fallback;
      return await r.json();
    } catch (e) { return fallback; }
  }

  async function loadAll() {
    const [parts, girl, boy] = await Promise.all([
      fetchJSON('../data/parts.json', {}),
      fetchJSON('../data/girl.json'),
      fetchJSON('../data/boy.json'),
    ]);
    if (girl) SPRITE.girl = { w: girl.width, h: girl.height, palette: girl.palette, rows: girl.rows };
    if (boy) SPRITE.boy = { w: boy.width, h: boy.height, palette: boy.palette, rows: boy.rows };
    for (const w of ['girl', 'boy']) if (parts && parts[w]) PARTS[w] = parts[w];
    for (const w of ['girl', 'boy']) {
      savedEyes[w] = await fetchJSON('../data/eyes/' + w + '.json', null);
      savedMouths[w] = await fetchJSON('../data/mouths/' + w + '.json', null);
    }
  }

  /* ---------------------------------------------------------- 坐标 */
  function partsOf(who) {
    return PARTS[who] || { eyes: [[60, 80, 100, 110], [110, 80, 150, 110]], width: (SPRITE[who] || {}).w, chin: 140 };
  }

  function eyeBox(who, i) {
    const p = partsOf(who);
    const b = (p.eyes && p.eyes[i]) || [40, 60, 80, 90];
    const pad = 3;
    return [b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad];
  }

  function mouthBox(who) {
    const p = partsOf(who);
    const cx = Math.round(((SPRITE[who] || {}).w || 212) / 2);
    const my = (p.eyes && p.eyes[0] ? p.eyes[0][3] : 110) + 2;
    return [cx - 10, my - 5, cx + 10, my + 7];
  }

  function boxOf(kind, who) {
    if (kind === 'eye') return eyeBox(who, state.eye);
    return mouthBox(who);
  }

  const keyOf = () => (state.tab === 'eyes'
    ? state.who + '|eye' + state.eye + '.' + state.frame
    : state.who + '|mouth.' + state.expr);

  function board() {
    const k = keyOf();
    if (!boards[k]) boards[k] = new Map();
    return boards[k];
  }

  /* ---------------------------------------------------------- 底稿 */
  // 画板签名：键 + 颜色，够判断“和底稿一样吗”
  function sig(m) {
    if (!m || !m.size) return '0';
    let h = m.size * 2654435761 % 2147483647;
    for (const [k, c] of m) {
      for (let i = 0; i < k.length; i++) h = (h * 31 + k.charCodeAt(i)) % 2147483647;
      h = (h * 31 + c.length * 7 + (parseInt(c.slice(1, 3), 16) || 0)) % 2147483647;
    }
    return String(h) + '/' + m.size;
  }
  function isDirty(k) {
    const m = boards[k];
    if (!m) return false;
    if (pristine[k] === undefined) return true;      // 没有底稿记录（比如读回来的旧数据）
    return sig(m) !== pristine[k];
  }

  function spriteHex(who, x, y) {
    const S = SPRITE[who];
    if (!S) return null;
    if (x < 0 || y < 0 || x >= S.w || y >= S.h) return null;
    const idx = S.rows[y][x];
    if (idx < 0) return null;
    return S.palette[idx];
  }

  function seedBoard(kind, who, key, force) {
    if (!force && boards[key] && boards[key].size) return;
    const m = new Map();
    const b = boxOf(kind, who);
    for (let y = b[1]; y <= b[3]; y++) {
      for (let x = b[0]; x <= b[2]; x++) {
        const c = spriteHex(who, x, y);
        if (c) m.set(x + ',' + y, c);
      }
    }
    boards[key] = m;
  }

  function rectsToMap(list) {
    const m = new Map();
    for (const r of list || []) {
      const x = r[0], y = r[1], w = r[2] || 1, h = r[3] || 1, c = r[4];
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) m.set((x + i) + ',' + (y + j), c);
    }
    return m;
  }

  function frameFromSaved(who, i, f) {
    const d = savedEyes[who];
    if (!d || !d.eyes || !d.eyes[i]) return null;
    const frames = d.eyes[i].frames || d.eyes[i];
    const list = frames && frames[f];
    if (!list || !list.length) return null;
    return rectsToMap(list);
  }

  function mouthFromSaved(who, e) {
    const d = savedMouths[who];
    if (!d || !d.exprs || !d.exprs[e]) return null;
    return rectsToMap(d.exprs[e]);
  }

  function fillFromSprite(who, box) {
    const m = new Map();
    for (let y = box[1]; y <= box[3]; y++) {
      for (let x = box[0]; x <= box[2]; x++) {
        const c = spriteHex(who, x, y);
        if (c) m.set(x + ',' + y, c);
      }
    }
    return m;
  }

  // 两只眼各有自己的框：底稿必须按各自的框抄，用 state.eye 会两只眼抄成同一块
  function seedAllFor(who) {
    if (boards[who + '|done']) return;
    boards[who + '|done'] = true;
    for (let i = 0; i < 2; i++) {
      const box = eyeBox(who, i);
      for (const f of ['open', 'half', 'closed']) {
        const k = who + '|eye' + i + '.' + f;
        const saved = frameFromSaved(who, i, f);
        boards[k] = (saved && saved.size) ? saved : fillFromSprite(who, box);
        pristine[k] = sig(boards[k]);
        pristineMaps[k] = new Map(boards[k]);
      }
    }
    for (const e of ['natural', 'joy', 'sad', 'surprise', 'angry', 'shy']) {
      const k = who + '|mouth.' + e;
      boards[k] = mouthFromSaved(who, e) || new Map();
      // 嘴型底稿 = 自动嘴型（"natural" 是原画的嘴），空的就记空
      pristine[k] = sig(boards[k]);
      pristineMaps[k] = new Map(boards[k]);
    }
  }

  /* ---------------------------------------------------------- 画布 */
  const stage = $('#stage');
  const sx = stage.getContext('2d');
  let spriteCanvas = null;

  function buildSpriteCanvas(who) {
    const S = SPRITE[who];
    const cv = document.createElement('canvas');
    cv.width = S.w; cv.height = S.h;
    const cx = cv.getContext('2d');
    const img = cx.createImageData(S.w, S.h);
    for (let y = 0; y < S.h; y++) {
      for (let x = 0; x < S.w; x++) {
        const idx = S.rows[y][x];
        if (idx < 0) continue;
        const rgb = hex2rgb(S.palette[idx]);
        const o = (y * S.w + x) * 4;
        img.data[o] = rgb[0]; img.data[o + 1] = rgb[1]; img.data[o + 2] = rgb[2]; img.data[o + 3] = 255;
      }
    }
    cx.putImageData(img, 0, 0);
    return cv;
  }

  function fitView() {
    const S = SPRITE[state.who];
    if (!S) return;
    const w = stage.clientWidth, h = stage.clientHeight;
    state.zoom = clamp(Math.min(w / (S.w * 0.55), h / (S.h * 0.62)), 1, 14);
    const p = partsOf(state.who);
    const cx = S.w / 2;
    const cy = p.eyes && p.eyes[0] ? (p.eyes[0][1] + p.eyes[0][3]) / 2 + 6 : S.h * 0.3;
    state.ox = w / 2 - cx * state.zoom;
    state.oy = h / 2 - cy * state.zoom;
  }

  function resize() {
    const dpr = window.devicePixelRatio || 1;
    stage.width = Math.round(stage.clientWidth * dpr);
    stage.height = Math.round(stage.clientHeight * dpr);
    fitView();
    draw();
  }

  function toSprite(clientX, clientY) {
    const r = stage.getBoundingClientRect();
    const x = (clientX - r.left - state.ox) / state.zoom;
    const y = (clientY - r.top - state.oy) / state.zoom;
    return [Math.floor(x), Math.floor(y)];
  }

  function draw() {
    const S = SPRITE[state.who];
    if (!S) return;
    const dpr = window.devicePixelRatio || 1;
    sx.setTransform(dpr, 0, 0, dpr, 0, 0);
    sx.clearRect(0, 0, stage.width / dpr, stage.height / dpr);
    sx.imageSmoothingEnabled = false;

    if (!spriteCanvas) spriteCanvas = buildSpriteCanvas(state.who);
    if (state.showArt && state.artAlpha > 0) {
      // 原画半透明：底下那层是“参考”，画的像素（不透明）压在上面，一眼能分清
      sx.globalAlpha = state.artAlpha;
      sx.drawImage(spriteCanvas, state.ox, state.oy, S.w * state.zoom, S.h * state.zoom);
      sx.globalAlpha = 1;
    }

    const m = board();
    const z = state.zoom;
    const base = pristineMaps[keyOf()];
    for (const [k, c] of m) {
      // 和底稿一样的像素**不画**：底下那层半透明原画就是参考，你画的像素才实心显示
      if (base && base.get(k) === c) continue;
      const xy = k.split(',');
      sx.fillStyle = c;
      sx.fillRect(state.ox + Number(xy[0]) * z, state.oy + Number(xy[1]) * z, z, z);
    }
    sx.globalAlpha = 1;

    const b = boxOf(state.tab === 'eyes' ? 'eye' : 'mouth', state.who);
    if (state.showBox) {
      sx.strokeStyle = 'rgba(232,53,124,.95)';
      sx.lineWidth = 1.5;
      sx.setLineDash([5, 4]);
      sx.strokeRect(state.ox + b[0] * z, state.oy + b[1] * z, (b[2] - b[0] + 1) * z, (b[3] - b[1] + 1) * z);
      sx.setLineDash([]);
    }

    if (z >= 5) {
      sx.strokeStyle = 'rgba(120,110,118,.13)';
      sx.lineWidth = 1;
      sx.beginPath();
      for (let x = b[0]; x <= b[2] + 1; x++) {
        sx.moveTo(Math.round(state.ox + x * z) + 0.5, state.oy + b[1] * z);
        sx.lineTo(Math.round(state.ox + x * z) + 0.5, state.oy + (b[3] + 1) * z);
      }
      for (let y = b[1]; y <= b[3] + 1; y++) {
        sx.moveTo(state.ox + b[0] * z, Math.round(state.oy + y * z) + 0.5);
        sx.lineTo(state.ox + (b[2] + 1) * z, Math.round(state.oy + y * z) + 0.5);
      }
      sx.stroke();
    }

    // 左上角：现在这块画板是什么 + 改没改过
    const who = state.who === 'girl' ? '少女' : '少年';
    const what = state.tab === 'eyes'
      ? `${who} · ${state.eye === 0 ? '左眼' : '右眼'} · ${{ open: '睁眼', half: '半闭', closed: '闭眼' }[state.frame]}`
      : `${who} · 表情「${{ natural: '平常', joy: '开心', sad: '难过', surprise: '惊讶', angry: '生气', shy: '害羞' }[state.expr]}」`;
    const dirty = isDirty(keyOf());
    sx.font = '600 12px system-ui, sans-serif';
    sx.textBaseline = 'top';
    const label = what + (dirty ? '  ● 已修改' : '  （还没改：和原画一样）');
    const tw = sx.measureText(label).width;
    sx.fillStyle = 'rgba(255,255,255,.85)';
    sx.fillRect(8, 8, tw + 14, 22);
    sx.fillStyle = dirty ? '#c0175c' : 'rgba(90,80,88,.9)';
    sx.fillText(label, 15, 13);
  }

  /* ---------------------------------------------------------- 涂抹 */
  let painting = false;
  let panning = null;

  function pushUndo() {
    const k = keyOf();
    (undoStack[k] = undoStack[k] || []).push(new Map(board()));
    if (undoStack[k].length > 60) undoStack[k].shift();
  }

  function paintAt(cx, cy) {
    const xy = toSprite(cx, cy);
    const x = xy[0], y = xy[1];
    const b = boxOf(state.tab === 'eyes' ? 'eye' : 'mouth', state.who);
    if (x < b[0] || y < b[1] || x > b[2] || y > b[3]) return false;
    const m = board();
    const n = state.size;
    const half = Math.floor((n - 1) / 2);
    if (state.tool === 'picker') {
      const c = m.get(x + ',' + y) || spriteHex(state.who, x, y);
      if (c) { state.color = c; $('#color').value = c; }
      return true;
    }
    for (let j = 0; j < n; j++) {
      for (let i = 0; i < n; i++) {
        const px = x - half + i, py = y - half + j;
        if (px < b[0] || py < b[1] || px > b[2] || py > b[3]) continue;
        if (state.tool === 'eraser') m.delete(px + ',' + py);
        else m.set(px + ',' + py, state.color);
      }
    }
    return true;
  }

  stage.addEventListener('pointerdown', (e) => {
    stage.setPointerCapture(e.pointerId);
    if (e.button === 1 || (e.button === 0 && e.altKey)) {
      panning = { x: e.clientX - state.ox, y: e.clientY - state.oy };
      return;
    }
    if (e.button === 2) { paintAt(e.clientX, e.clientY); return; }
    pushUndo();
    painting = true;
    paintAt(e.clientX, e.clientY);
    draw();
  });
  stage.addEventListener('pointermove', (e) => {
    if (panning) {
      state.ox = e.clientX - panning.x;
      state.oy = e.clientY - panning.y;
      draw();
      return;
    }
    if (!painting) return;
    paintAt(e.clientX, e.clientY);
    draw();
  });
  stage.addEventListener('pointerup', () => { painting = false; });
  stage.addEventListener('pointercancel', () => { painting = false; });
  stage.addEventListener('contextmenu', (e) => e.preventDefault());
  stage.addEventListener('wheel', (e) => {
    e.preventDefault();
    const before = toSprite(e.clientX, e.clientY);
    state.zoom = clamp(state.zoom * (e.deltaY < 0 ? 1.15 : 1 / 1.15), 1, 18);
    const r = stage.getBoundingClientRect();
    state.ox = e.clientX - r.left - before[0] * state.zoom;
    state.oy = e.clientY - r.top - before[1] * state.zoom;
    $('#zoom-label').textContent = state.zoom.toFixed(0) + 'x';
    draw();
  }, { passive: false });

  /* ---------------------------------------------------------- 导出 */
  function mapToRects(m) {
    const out = [];
    const rows = new Map();
    for (const [k, c] of m) {
      const xy = k.split(',');
      const y = Number(xy[1]);
      if (!rows.has(y)) rows.set(y, []);
      rows.get(y).push([Number(xy[0]), c]);
    }
    const ys = [...rows.keys()].sort((a, b) => a - b);
    const open = new Map();
    const flushAt = (y) => {
      for (const [key, r] of [...open]) {
        if (r.y1 < y - 1) { out.push([r.x0, r.y0, r.x1 - r.x0 + 1, r.y1 - r.y0 + 1, r.c]); open.delete(key); }
      }
    };
    for (const y of ys) {
      const cells = rows.get(y).sort((a, b) => a[0] - b[0]);
      const runs = [];
      let s = cells[0][0], p = cells[0][0], c = cells[0][1];
      for (let i = 1; i < cells.length; i++) {
        const x = cells[i][0], cc = cells[i][1];
        if (x === p + 1 && cc === c) { p = x; continue; }
        runs.push([s, p, c]); s = p = x; c = cc;
      }
      runs.push([s, p, c]);
      flushAt(y);
      for (const run of runs) {
        const key = run[2] + '|' + run[0] + '|' + run[1];
        const cur = open.get(key);
        if (cur && cur.y1 === y - 1) cur.y1 = y;
        else open.set(key, { x0: run[0], x1: run[1], y0: y, y1: y, c: run[2] });
      }
    }
    for (const [, r] of open) out.push([r.x0, r.y0, r.x1 - r.x0 + 1, r.y1 - r.y0 + 1, r.c]);
    return out;
  }

  function exportEyes(who) {
    const eyes = [];
    for (let i = 0; i < 2; i++) {
      const frames = {};
      for (const f of ['open', 'half', 'closed']) {
        frames[f] = mapToRects(boards[who + '|eye' + i + '.' + f] || new Map());
      }
      eyes.push({ box: eyeBox(who, i), frames });
    }
    return { char: who, eyes };
  }

  function exportMouths(who) {
    const exprs = {};
    for (const e of ['natural', 'joy', 'sad', 'surprise', 'angry', 'shy']) {
      exprs[e] = mapToRects(boards[who + '|mouth.' + e] || new Map());
    }
    return { char: who, box: mouthBox(who), exprs };
  }

  /* ---------------------------------------------------------- 保存 */
  async function post(path, body) {
    const r = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    return r.json();
  }

  async function flash(msg, ok) {
    const el = $('#status');
    el.textContent = msg;
    el.className = 'status ' + (ok === false ? 'bad' : 'ok');
    clearTimeout(flash._t);
    flash._t = setTimeout(() => { el.textContent = ''; el.className = 'status'; }, 8000);
  }

  async function save() {
    const who = state.who;
    const eyes = exportEyes(who);
    const mouths = exportMouths(who);
    try {
      const r1 = await post('/api/eyes', { [who]: eyes });
      const r2 = await post('/api/mouths', { [who]: mouths });
      if (!r1.ok || !r2.ok) { flash('保存失败：' + (r1.error || r2.error || ''), false); return; }
      flash('已写入 data/，正在构建…', true);
      const st = Date.now();
      const r3 = await post('/api/build', {});
      log('build_site.py ' + (r3.ok ? 'ok' : 'FAILED') + ' (' + ((Date.now() - st) / 1000).toFixed(1) + 's)\n' + (r3.out || '') + '\n' + (r3.err || ''));
      if (r3.ok) {
        flash('已保存并构建：刷新页面就能看到', true);
        savedEyes[who] = eyes;
        savedMouths[who] = mouths;
        for (const k of Object.keys(boards)) {
          if (!k.startsWith(who + '|')) continue;
          pristine[k] = sig(boards[k]);
          pristineMaps[k] = new Map(boards[k]);
        }
        syncUI();
        $('#prev').contentWindow.location.reload();
      } else {
        flash('构建失败，看右下角日志', false);
      }
    } catch (err) {
      flash('没连上 serve.py（用「导出 JSON」手工存）', false);
      showExport();
    }
  }

  function showExport() {
    $('#json-eyes').value = JSON.stringify(exportEyes(state.who), null, 1);
    $('#json-mouths').value = JSON.stringify(exportMouths(state.who), null, 1);
    $('#json-dialog').showModal();
  }

  /* ---------------------------------------------------------- 界面 */
  function syncUI() {
    $$('#who button').forEach((b) => b.classList.toggle('on', b.dataset.who === state.who));
    $$('#tabs button').forEach((b) => b.classList.toggle('on', b.dataset.tab === state.tab));
    $('#pane-eyes').hidden = state.tab !== 'eyes';
    $('#pane-mouth').hidden = state.tab !== 'mouth';
    $$('#eye-list .chip').forEach((b) => b.classList.toggle('on', +b.dataset.eye === state.eye));
    $$('#eye-frame .chip').forEach((b) => {
      b.classList.toggle('on', b.dataset.frame === state.frame);
      b.dataset.dirty = isDirty(state.who + '|eye' + state.eye + '.' + b.dataset.frame) ? '1' : '';
    });
    $$('#expr-list .chip').forEach((b) => {
      b.classList.toggle('on', b.dataset.expr === state.expr);
      b.dataset.dirty = isDirty(state.who + '|mouth.' + b.dataset.expr) ? '1' : '';
    });
    $$('.tool').forEach((b) => b.classList.toggle('on', b.dataset.tool === state.tool));
    $('#size').value = state.size;
    $('#color').value = state.color;
    $('#zoom-label').textContent = state.zoom.toFixed(0) + 'x';
  }

  function buildPalette() {
    const pal = $('#palette');
    if (pal.childElementCount) return;
    const seen = new Set();
    for (const w of ['girl', 'boy']) {
      const S = SPRITE[w];
      if (!S) continue;
      for (const c of S.palette) seen.add(c);
    }
    for (const c of seen) {
      const i = document.createElement('i');
      i.style.background = c;
      i.title = c;
      i.onclick = () => { state.color = c; $('#color').value = c; };
      pal.appendChild(i);
    }
  }

  $$('#who button').forEach((b) => {
    b.onclick = () => {
      state.who = b.dataset.who;
      spriteCanvas = buildSpriteCanvas(state.who);
      fitView(); syncUI(); draw();
    };
  });
  $$('#tabs button').forEach((b) => {
    b.onclick = () => { state.tab = b.dataset.tab; fitView(); syncUI(); draw(); };
  });
  $$('#eye-list .chip').forEach((b) => {
    b.onclick = () => { state.eye = +b.dataset.eye; fitView(); syncUI(); draw(); };
  });
  $$('#eye-frame .chip').forEach((b) => {
    b.onclick = () => { state.frame = b.dataset.frame; syncUI(); draw(); };
  });
  $$('#expr-list .chip').forEach((b) => {
    b.onclick = () => { state.expr = b.dataset.expr; syncUI(); draw(); };
  });
  // 画完一笔就更新“已修改/未修改”标记（pointerup 时刷一次即可）
  stage.addEventListener('pointerup', () => { syncUI(); draw(); });
  $$('.tool').forEach((b) => { b.onclick = () => { state.tool = b.dataset.tool; syncUI(); }; });
  $('#size').oninput = (e) => { state.size = +e.target.value; };
  $('#color').oninput = (e) => { state.color = e.target.value; };
  $('#show-art').onchange = (e) => { state.showArt = e.target.checked; draw(); };
  $('#art-alpha').oninput = (e) => {
    state.artAlpha = +e.target.value / 100;
    $('#art-alpha-label').textContent = e.target.value + '%';
    draw();
  };
  $('#show-box').onchange = (e) => { state.showBox = e.target.checked; draw(); };
  $('#seed').onclick = () => {
    // 底稿 = 原画（这一步等于“这一帧不改”）：底稿像素不画，所以画面会变回半透明原画
    pushUndo();
    const kind = state.tab === 'eyes' ? 'eye' : 'mouth';
    const k = keyOf();
    seedBoard(kind, state.who, k, true);
    pristineMaps[k] = new Map(boards[k]);
    pristine[k] = sig(boards[k]);
    syncUI();
    draw();
    flash('已重置成原画 = 这一帧不改（想有变化就往上画）');
  };
  $('#clear').onclick = () => {
    pushUndo();
    boards[keyOf()] = new Map();
    draw();
  };
  $('#undo').onclick = () => {
    const st = undoStack[keyOf()];
    if (!st || !st.length) return flash('没有可撤销的了', false);
    boards[keyOf()] = st.pop();
    draw();
  };
  $('#save').onclick = save;
  $('#export').onclick = showExport;
  $('#json-close').onclick = () => $('#json-dialog').close();
  $('#prev-reload').onclick = () => $('#prev').contentWindow.location.reload();
  $('#prev-face').onclick = () => {
    const f = $('#prev');
    f.style.transform = 'scale(1.6)';
    f.style.transformOrigin = '50% 18%';
  };

  addEventListener('keydown', (e) => {
    if (e.ctrlKey && e.key.toLowerCase() === 'z') { e.preventDefault(); $('#undo').click(); return; }
    if (e.ctrlKey && e.key.toLowerCase() === 's') { e.preventDefault(); save(); return; }
    if (e.key === 'p') { state.tool = 'pencil'; syncUI(); }
    if (e.key === 'e') { state.tool = 'eraser'; syncUI(); }
    if (e.key === 'i') { state.tool = 'picker'; syncUI(); }
    if (e.key === '[') { state.size = Math.max(1, state.size - 1); syncUI(); }
    if (e.key === ']') { state.size = Math.min(5, state.size + 1); syncUI(); }
    if (e.key === '1') { state.frame = 'closed'; syncUI(); draw(); }
    if (e.key === '2') { state.frame = 'half'; syncUI(); draw(); }
    if (e.key === '3') { state.frame = 'open'; syncUI(); draw(); }
  });

  addEventListener('resize', resize);

  /* ---------------------------------------------------------- 启动 */
  (async function boot() {
    await loadAll();
    if (!SPRITE.girl && !SPRITE.boy) {
      flash('读不到 data/girl.json —— 请用 python tools/serve.py 打开', false);
      return;
    }
    state.who = SPRITE.girl ? 'girl' : 'boy';
    spriteCanvas = buildSpriteCanvas(state.who);
    seedAllFor('girl');
    seedAllFor('boy');
    buildPalette();
    resize();
    syncUI();
    draw();
    log('画板就绪。保存 = 写 data/eyes|mouths 并自动跑 build_site.py。');
    window.__board = { state, boards, exportEyes, exportMouths, draw, fitView };
  })();
})();
