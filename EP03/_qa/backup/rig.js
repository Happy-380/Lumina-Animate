/* ============================================================
   task-6 · rig.js
   骨架 + 控制面板。

   1) 骨头：每根骨头就是一个 CSS 变量（见 css/anim.css 末尾）
        --r-torso / --r-head / --r-arm-up-l … --r-leg-lo-r
      数值以“格”为单位的绝对坐标为准，轴点是 SVG 里的 transform-origin，
      由 tools/build_site.py 写在行内 style 上（view-box 坐标）。
   2) 骨架线框：按当前的 rotate 值做一次正向运动学，把骨头画成虚线。
      不依赖 getScreenCTM（那条路径对独立变换属性 rotate 不稳），
      只读 getComputedStyle(el).rotate，和 js/deform.js 读的是同一个值 ——
      所以“线框对得上”也说明网格拿到的关节角是对的。
   3) 控制面板：动作 / 表情 / 关节滑杆 / 骨架开关。
      面板只在页面里，不参与绘图，点它不会触发角色反应。
   ============================================================ */
(() => {
  'use strict';

  const DEG = Math.PI / 180;
  const sprites = [...document.querySelectorAll('svg.sprite')];
  if (!sprites.length) return;

  const num = (v) => {
    const n = parseFloat(v);
    return Number.isFinite(n) ? n : 0;
  };

  /* ------------------------------------------------------------ 几何 */
  const gridOrigin = (el) => {
    const cs = getComputedStyle(el);
    const [ox, oy] = (cs.transformOrigin || '0px 0px').split(/\s+/).map(num);
    let px = ox;
    let py = oy;
    if (cs.transformBox === 'fill-box' || cs.transformBox === 'border-box') {
      const b = el.getBBox();
      px += b.x;
      py += b.y;
    }
    return [px, py];
  };

  const bboxBottom = (el) => {
    const b = el.getBBox();
    return [b.x + b.width / 2, b.y + b.height];
  };

  const rotateAbout = ([x, y], [cx, cy], deg) => {
    if (!deg) return [x, y];
    const a = deg * DEG;
    const c = Math.cos(a);
    const s = Math.sin(a);
    const dx = x - cx;
    const dy = y - cy;
    return [cx + dx * c - dy * s, cy + dx * s + dy * c];
  };

  const angleOf = (el) => num(getComputedStyle(el).rotate);

  function geometry(svg) {
    const q = (sel) => svg.querySelector(sel);
    const arm = {};
    const leg = {};
    for (const side of ['l', 'r']) {
      const up = q(`.arm--up-${side}`);
      const lo = q(`.arm--lo-${side}`);
      if (up && lo) {
        arm[side] = {
          up, lo,
          shoulder: gridOrigin(up),
          elbow: gridOrigin(lo),
          hand: bboxBottom(lo),
        };
      }
      const lup = q(`.leg--up-${side}`);
      const llo = q(`.leg--lo-${side}`);
      if (lup && llo) {
        leg[side] = {
          up: lup, lo: llo,
          hip: gridOrigin(lup),
          knee: gridOrigin(llo),
          foot: bboxBottom(llo),
        };
      }
    }
    const torso = q('.part--torso');
    const head = q('.part--head');
    const eyes = q('.part--eye');
    const W = num(svg.dataset.width);
    const H = num(svg.dataset.height);
    const face = (svg.dataset.face || '0,0').split(',').map(num);
    const eyeTop = num((svg.dataset.eyeL || '0,0,0,0').split(',')[1]);
    return {
      arm, leg,
      torso, head, eyes,
      waist: torso ? gridOrigin(torso) : [W / 2, H * 0.7],
      neck: head ? gridOrigin(head) : [W / 2, H * 0.42],
      faceCentre: face,
      headTop: [face[0], Math.max(4, eyeTop - 28)],
    };
  }

  /* 正向运动学：返回每根骨头的两端点（viewBox 坐标） */
  function solve(g) {
    const at = angleOf(g.torso);
    const ah = angleOf(g.head);
    const pts = { torso: [], head: [], arm: {}, leg: {} };

    const W = g.waist;
    const neck = rotateAbout(g.neck, W, at);
    pts.torso.push({ a: W, b: neck });
    // task-7: 头骨现在嵌在躯干里（FK）—— 头的旋转在躯干局部坐标里发生，
    // 所以画线框时要把脖子那一段再乘上躯干的旋转，否则两个角一起用会偏。
    const headPt = (p) => rotateAbout(rotateAbout(p, g.neck, ah), W, at);
    pts.head.push({ a: neck, b: headPt(g.faceCentre) });
    pts.head.push({ a: pts.head[0].b, b: headPt(g.headTop) });
    pts.waist = W;
    pts.neck = neck;

    for (const side of ['l', 'r']) {
      const a = g.arm[side];
      if (a) {
        const a1 = angleOf(a.up);
        const a2 = angleOf(a.lo);
        const elbow = rotateAbout(a.elbow, a.shoulder, a1);
        const hand = rotateAbout(rotateAbout(a.hand, a.elbow, a2), a.shoulder, a1);
        const shoulder = a.shoulder;
        pts.arm[side] = [
          { a: shoulder, b: elbow },
          { a: elbow, b: hand },
          { dot: shoulder }, { dot: elbow }, { dot: hand },
        ];
      }
      const l = g.leg[side];
      if (l) {
        const b1 = angleOf(l.up);
        const b2 = angleOf(l.lo);
        const knee = rotateAbout(l.knee, l.hip, b1);
        const foot = rotateAbout(rotateAbout(l.foot, l.knee, b2), l.hip, b1);
        pts.leg[side] = [
          { a: l.hip, b: knee },
          { a: knee, b: foot },
          { dot: l.hip }, { dot: knee }, { dot: foot },
        ];
      }
    }
    return pts;
  }

  /* ------------------------------------------------------ 骨架线框 */
  const SVG_NS = 'http://www.w3.org/2000/svg';

  function makeOverlay(svg) {
    const g = document.createElementNS(SVG_NS, 'g');
    g.setAttribute('class', 'rig-layer');
    g.setAttribute('aria-hidden', 'true');
    svg.appendChild(g);
    return g;
  }

  const overlays = new Map();

  function drawOverlay(svg, g) {
    const geo = geometry(svg);
    const pts = solve(geo);
    const out = [];
    const line = (a, b) => out.push(
      `<line x1="${a[0].toFixed(1)}" y1="${a[1].toFixed(1)}" x2="${b[0].toFixed(1)}" y2="${b[1].toFixed(1)}"/>`);
    const dot = (p) => out.push(`<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="1.4"/>`);

    // 脊柱 / 头
    for (const s of pts.torso) line(s.a, s.b);
    for (const s of pts.head) line(s.a, s.b);
    dot(pts.waist);
    dot(pts.neck);
    // 头部轮廓：一个圈，读起来像“头骨”
    const headR = Math.max(10, (geo.faceCentre[1] - geo.headTop[1]) * 0.62);
    out.push(`<circle class="rig-halo" cx="${pts.head[1].b[0].toFixed(1)}" cy="${geo.faceCentre[1].toFixed(1)}" r="${headR.toFixed(1)}"/>`);
    // 肩线
    if (pts.arm.l && pts.arm.r) line(pts.arm.l[0].a, pts.arm.r[0].a);
    // 四肢
    for (const side of ['l', 'r']) {
      for (const list of [pts.arm[side], pts.leg[side]]) {
        if (!list) continue;
        for (const s of list) {
          if (s.dot) dot(s.dot);
          else line(s.a, s.b);
        }
      }
    }
    g.innerHTML = out.join('');
  }

  // 只在有人打开骨架时才跑 rAF：关着的时候一帧都不多花（实测差 8-10 fps）
  let rigCount = 0;
  let running = false;

  function refresh() {
    for (const svg of sprites) {
      if (!svg.classList.contains('rig-on')) continue;
      let g = overlays.get(svg);
      if (!g) {
        g = makeOverlay(svg);
        overlays.set(svg, g);
      }
      drawOverlay(svg, g);
    }
    if (rigCount > 0) requestAnimationFrame(refresh);
    else running = false;
  }

  function kick() {
    if (running || rigCount === 0) return;
    running = true;
    requestAnimationFrame(refresh);
  }

  /* ------------------------------------------------------------ API */
  const BONES = ['torso', 'head', 'arm-up-l', 'arm-lo-l', 'arm-up-r', 'arm-lo-r',
                 'leg-up-l', 'leg-lo-l', 'leg-up-r', 'leg-lo-r'];

  const charEls = [...document.querySelectorAll('.char')];

  const charsOf = (target) => charEls.filter((el) => target === 'both' || el.dataset.char === target);

  function setPose(el, bone, deg) {
    el.style.setProperty(`--r-${bone}`, `${deg}deg`);
    el.classList.add('is-posed');
    stopDirector();
  }

  function setExpr(el, name) {
    el.dataset.expr = name;
    stopDirector();
  }

  function resetPose(el) {
    for (const b of BONES) el.style.removeProperty(`--r-${b}`);
    el.classList.remove('is-posed');
  }

  function setRig(el, on) {
    for (const svg of el.querySelectorAll('svg.sprite')) {
      const was = svg.classList.contains('rig-on');
      svg.classList.toggle('rig-on', on);
      if (was !== on) rigCount += on ? 1 : -1;
    }
    if (on) kick();
  }

  const query = new URLSearchParams(location.search);
  if (query.get('rig') === '1') charEls.forEach((el) => setRig(el, true));

  /* -------------------------------------------------------- 控制面板 */
  const panel = document.getElementById('panel');
  if (!panel) {
    window.luminaRig = { setPose, setExpr, resetPose, setRig, BONES };
    return;
  }

  const app = () => window.luminaApp;

  let target = 'girl';

  // 面板一旦被用过，自动演出就停机，不会自己在旁边走来走去；
  // 连“点角色/点地面 9 秒后自动恢复”也一起按住（app.js 会问这个标志）。
  // 只有“自动”按钮能把控制权交还给导演（见 NOTES 3.5）。
  let panelOwns = false;

  function stopDirector() {
    panelOwns = true;
    const api = app();
    if (!api) return;
    api.stopAuto();
    for (const c of api.chars) {
      c.el.classList.remove('is-greeting', 'is-pat', 'is-shy', 'is-startled', 'is-tickle');
    }
  }

  const chips = (root, attr) => [...root.querySelectorAll(`.chip[data-${attr}]`)];

  function syncChips(root, attr, value) {
    for (const b of chips(root, attr)) {
      b.classList.toggle('is-on', b.dataset[attr] === value);
    }
  }

  const targetRow = panel.querySelector('#panel-target');
  for (const b of chips(targetRow, 'target')) {
    b.addEventListener('click', () => {
      target = b.dataset.target;
      syncChips(targetRow, 'target', target);
    });
  }

  /* 动作：面板直接调 app.js 的导演/反应（点击角色时是同一套） */

  function greeting(el, ms = 2400) {
    const name = el.dataset.char;
    const api = app();
    if (api) {
      const c = api.chars.find((k) => k.name === name);
      if (c) {
        api.greet(c, ms);
        return;
      }
    }
    el.classList.add('is-greeting');
    setTimeout(() => el.classList.remove('is-greeting'), ms);
  }

  // 纯 CSS 动画类动作：加类 → 到点去掉。不经过 app.js 的导演，也不会和别的东西抢状态。
  const CLS_ACTIONS = {
    bow: ['is-bow', 1900],
    hop: ['is-hop', 1100],
    yawn: ['is-yawn', 2600],
    nod: ['is-nod', 1500],
    shake: ['is-shake', 1500],
    // 2026-12-09：微动作也进面板，替代原来那批大幅动作
    tilt: ['is-tilt', 1800],
    ear: ['is-ear', 1100],
    look: ['is-look', 1700],
  };
  let clsTimer = 0;

  function playCls(name, els) {
    const spec = CLS_ACTIONS[name];
    if (!spec) return false;
    clearTimeout(clsTimer);
    for (const el of charEls) el.classList.remove(...Object.values(CLS_ACTIONS).map((v) => v[0]));
    void els[0] && els[0].offsetWidth;      // 触发重排，动画能重新开始
    for (const el of els) el.classList.add(spec[0]);
    clsTimer = setTimeout(() => {
      for (const el of charEls) el.classList.remove(spec[0]);
    }, spec[1]);
    return true;
  }

  async function doAction(kind) {
    const api = app();
    const els = charsOf(target);
    if (!api) return;
    const pick = (el) => api.chars.find((k) => k.name === el.dataset.char);
    stopDirector();
    if (kind === 'idle') {
      for (const el of els) {
        el.classList.remove('is-walking', 'is-greeting', 'is-pat', 'is-shy', 'is-startled', 'is-tickle');
      }
      return;
    }
    if (CLS_ACTIONS[kind]) {
      playCls(kind, els);
      return;
    }
    if (kind === 'auto') {
      // 自动演出接管：先把骨架姿势交还给动画，否则 .is-posed 会把动画按死
      for (const el of charEls) resetPose(el);
      syncSliders();
      setAuto(true);
      return;
    }
    // 动作是动画：先把这些角色的姿势交还，动作才看得见
    for (const el of els) resetPose(el);
    syncSliders();
    if (kind === 'walk') {
      // 2026-12-09 反馈：面板的动作不要大幅度 —— “走一走”缩成走一步（左右各 22px）
      for (const el of els) {
        const c = pick(el);
        if (c) await api.walk(c, el.dataset.char === 'girl' ? 22 : -18, 1100);
      }
      return;
    }
    if (kind === 'greet') {
      for (const el of els) greeting(el, 2400);
    } else {
      for (const el of els) {
        const c = pick(el);
        if (c) api.react(c, kind);
      }
    }
  }

  const actRow = panel.querySelector('#panel-acts');
  for (const b of chips(actRow, 'act')) {
    b.addEventListener('click', () => {
      syncChips(actRow, 'act', b.dataset.act);
      doAction(b.dataset.act);
    });
  }

  /* 表情 */
  const exprRow = panel.querySelector('#panel-exprs');
  for (const b of chips(exprRow, 'expr')) {
    b.addEventListener('click', () => {
      syncChips(exprRow, 'expr', b.dataset.expr);
      for (const el of charsOf(target)) setExpr(el, b.dataset.expr);
    });
  }

  /* 关节滑杆 */
  const sliders = [...panel.querySelectorAll('input[type="range"][data-bone]')];

  // 鞋的朝向由 js/feet.js 兜住（鞋是独立骨头，世界角度每帧归零），
  // 所以这里不用替用户补膝盖：推大腿就是大腿，推膝盖就是膝盖。

  function syncSliders() {
    const first = charsOf(target)[0];
    for (const s of sliders) {
      const bone = s.dataset.bone;
      if (!first) continue;
      const v = parseFloat(getComputedStyle(first).getPropertyValue(`--r-${bone}`));
      s.value = Number.isFinite(v) ? v : 0;
    }
  }

  for (const s of sliders) {
    s.addEventListener('input', () => {
      const angle = parseFloat(s.value) || 0;
      for (const el of charsOf(target)) setPose(el, s.dataset.bone, angle);
    });
  }

  const reset = panel.querySelector('#panel-reset');
  if (reset) {
    reset.addEventListener('click', () => {
      for (const el of charEls) resetPose(el);
      syncSliders();
    });
  }

  // ---- 行为开关：待机 / 视线跟随 / 眨眼 + 表情与动作强度
  const scene = document.querySelector('.scene');
  // 2026-12-09：待机微动作默认关；勾上才让导演跑（而且是小幅微动作，不再走两步+举手）
  const idleBox = panel.querySelector('#panel-idle');
  function setAuto(on) {
    const api = app();
    if (on) {
      panelOwns = false;
      if (idleBox) idleBox.checked = true;
      if (api && api.auto) api.auto();
    } else {
      if (api && api.autoOff) api.autoOff();
      stopDirector();
    }
  }
  if (idleBox) {
    idleBox.checked = false;
    idleBox.addEventListener('change', () => setAuto(idleBox.checked));
  }

  const followBox = panel.querySelector('#panel-follow');
  if (followBox) followBox.addEventListener('change', () => {
    document.documentElement.classList.toggle('no-follow', !followBox.checked);
  });

  const blinkBox = panel.querySelector('#panel-blink');
  if (blinkBox) blinkBox.addEventListener('change', () => {
    if (scene) scene.classList.toggle('no-blink', !blinkBox.checked);
  });

  const exprSl = panel.querySelector('#panel-expr');
  if (exprSl) exprSl.addEventListener('input', () => {
    document.documentElement.style.setProperty('--expr-strength', exprSl.value);
  });

  const ampSl = panel.querySelector('#panel-amp');
  if (ampSl) ampSl.addEventListener('input', () => {
    document.documentElement.style.setProperty('--act-amp', ampSl.value);
  });

  function resumeDirector() {
    setAuto(true);
  }

  const rigBox = panel.querySelector('#panel-rig');
  const setRigAll = (on) => charEls.forEach((el) => setRig(el, on));
  if (rigBox) {
    rigBox.addEventListener('change', () => {
      setRigAll(rigBox.checked);
      stopDirector();
    });
  }

  const hide = panel.querySelector('#panel-hide');
  const togglePanel = () => panel.classList.toggle('is-hidden');
  if (hide) hide.addEventListener('click', togglePanel);

  const open = document.getElementById('panel-open');
  if (open) open.addEventListener('click', () => panel.classList.remove('is-hidden'));

  // 小屏（笔记本/竖屏）默认收起：面板会把角色挡住
  if (innerWidth < 980 || innerHeight < 760) panel.classList.add('is-hidden');

  addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === 'h' || e.key === 'H') togglePanel();
    if (e.key === 'r' || e.key === 'R') {
      const on = !charEls[0].querySelector('svg.sprite').classList.contains('rig-on');
      setRigAll(on);
      if (rigBox) rigBox.checked = on;
    }
  });

  // 面板外的点击不要漏到场景里（角色会以为被戳了）
  panel.addEventListener('pointerdown', (e) => e.stopPropagation());

  window.luminaRig = {
    setPose, setExpr, resetPose, setRig, BONES, solve,
    holdsAuto: () => panelOwns,
  };
})();
