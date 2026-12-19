/* ============================================================
   task-3 · app.js（task-6 加了 window.luminaApp 给控制面板用）
   两件事：
     1) 导演：按时间线自动演（呼吸/眨眼是 CSS 常驻，走路/问好由这里指挥）
     2) 互动：点击处 -> 命中测试 -> 合适的反应

   命中测试不靠矩形猜：直接问浏览器「这个点上是哪个 SVG 图形」
   （document.elementFromPoint），所以点到头发/衣服的镂空处不会误判；
   再用点击处的格子 y 与 svg 上的 data-chin / data-hip 分成 头 / 身 / 腿。

   状态类：.is-walking / .is-greeting / .is-pat / .is-shy / .is-startled / .is-tickle
   CSS 变量：--dx / --travel-ms（横移）、--look-x / --look-y（视线）
   ============================================================ */
(() => {
  'use strict';

  const scene = document.querySelector('.scene');
  if (!scene) return;

  const floor = document.querySelector('.layer--floor');
  const chars = [...document.querySelectorAll('.char')].map((el) => {
    const svg = el.querySelector('svg.sprite');
    return {
      el, svg,
      name: el.dataset.char,
      hip: +svg.dataset.hip,
      chin: +svg.dataset.chin,
      face: svg.dataset.face.split(',').map(Number),
      W: +svg.dataset.width,
      H: +svg.dataset.height,
      token: 0,
    };
  });

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

  /* ------------------------------------------------------------ 移动 */
  const dxOf = (c) => parseFloat(getComputedStyle(c.el).getPropertyValue('--dx')) || 0;
  let baseCenter = null;   // 角色在 --dx = 0 时的屏幕中心 x

  function measure() {
    baseCenter = {};
    for (const c of chars) {
      const r = c.svg.getBoundingClientRect();
      baseCenter[c.name] = r.left + r.width / 2 - dxOf(c);
    }
  }

  async function walk(c, dx, ms) {
    const g = ++c.token;
    c.el.classList.remove('is-pat', 'is-shy', 'is-startled', 'is-tickle');
    c.el.style.setProperty('--travel-ms', `${Math.round(ms)}ms`);
    c.el.style.setProperty('--dx', `${Math.round(dx)}px`);
    c.el.classList.add('is-walking');
    await sleep(ms);
    if (g !== c.token) return;
    c.el.classList.remove('is-walking');
    await sleep(60);
  }

  function walkTo(c, targetX) {
    const rect = scene.getBoundingClientRect();
    const centre = baseCenter[c.name];
    const half = c.svg.getBoundingClientRect().width / 2;
    const margin = 18;   // 整个人（不是中心点）留在画面里
    const minDx = rect.left + margin + half - centre;
    const maxDx = rect.right - margin - half - centre;
    const dx = clamp(targetX - centre, minDx, maxDx);
    const ms = clamp(Math.abs(dx - dxOf(c)) * 26, 900, 4200);
    return walk(c, dx, ms);
  }

  /* ------------------------------------------------------------ 视线 */
  function lookAt(c, x, y) {
    const r = c.svg.getBoundingClientRect();
    const [fx, fy] = c.face;
    const dxCells = (x - (r.left + (fx / c.W) * r.width)) / r.width * c.W;
    const dyCells = (y - (r.top + (fy / c.H) * r.height)) / r.height * c.H;
    const lx = clamp(dxCells * 0.11, -2.5, 2.5);
    const ly = clamp(dyCells * 0.07, -1.8, 1.8);
    c.svg.style.setProperty('--look-x', `${lx.toFixed(2)}px`);
    c.svg.style.setProperty('--look-y', `${ly.toFixed(2)}px`);
    c.svg.style.setProperty('--lean', `${(lx * 1.3).toFixed(2)}deg`);
    clearTimeout(c.lookTimer);
    c.lookTimer = setTimeout(() => {
      c.svg.style.setProperty('--look-x', '0px');
      c.svg.style.setProperty('--look-y', '0px');
      c.svg.style.setProperty('--lean', '0deg');
    }, 3200);
  }

  function lookAll(x, y, except) {
    for (const c of chars) if (c !== except) lookAt(c, x, y);
  }

  /* ------------------------------------------------------------ 反应 */
  const REACT_MS = { pat: 2000, shy: 1300, startled: 1200, tickle: 1300 };

  async function react(c, kind) {
    const g = ++c.token;
    c.el.classList.remove('is-pat', 'is-shy', 'is-startled', 'is-tickle', 'is-greeting');
    void c.el.offsetWidth;                       // 让动画能重新触发
    c.el.classList.add(`is-${kind}`);
    await sleep(REACT_MS[kind] || 1200);
    if (g !== c.token) return;
    c.el.classList.remove(`is-${kind}`);
  }

  /* --------------------------------------------------------- 点击标记 */
  function ping(x, y, colour) {
    const el = document.createElement('i');
    el.className = 'ping';
    el.style.left = `${x}px`;
    el.style.top = `${y}px`;
    el.style.setProperty('--ping-a', colour);
    scene.appendChild(el);
    setTimeout(() => el.remove(), 800);
  }

  /* ------------------------------------------------------------ 导演 */
  const girl = chars.find((c) => c.name === 'girl');
  const boy = chars.find((c) => c.name === 'boy');
  let gen = 0;
  let resumeTimer = null;

  function stopAuto() {
    gen++;
    clearTimeout(resumeTimer);
    for (const c of chars) {
      c.el.classList.remove('is-walking', 'is-greeting');
      // 把正在进行的补间"钉"在当前位置，避免点到一半角色继续滑
      const r = c.svg.getBoundingClientRect();
      const cur = r.left + r.width / 2 - baseCenter[c.name];
      c.el.style.setProperty('--travel-ms', '0ms');
      c.el.style.setProperty('--dx', `${cur.toFixed(1)}px`);
      c.token++;                                  // 取消还没跑完的 walk 回调
    }
  }

  function resumeAutoLater(ms = 9000) {
    // task-6：控制面板接管时不要自己恢复演出（面板按“自动”才会）
    if (window.luminaRig && window.luminaRig.holdsAuto && window.luminaRig.holdsAuto()) return;
    // 2026-12-09：待机默认关着 —— 点了角色也别自己开始演出
    if (!autoOn) return;
    clearTimeout(resumeTimer);
    resumeTimer = setTimeout(() => choreography(), ms);
  }

  /* 待机演出（面板“自动”打开的才是这一套）。
     2026-12-09 反馈：不要大幅度动作 —— 原来这里是“走两步 → 两个人一起举手问好 →
     走回来”的循环，手臂抬到 118°，太跳。现在改成**小幅微动作**：
     歪头 / 点头 / 摇头 / 抖耳朵 / 看一眼对方，一个接一个，幅度都在几度以内。
     想彻底不要任何自行动作：面板里把「自动待机」关掉（默认就是关的）。 */
  let autoOn = false;
  const IDLE_MOVES = [
    ['nod', 1500],      // 点头
    ['tilt', 1800],     // 歪头（小的头部角度）
    ['ear', 1100],      // 抖耳朵
    ['look', 1700],     // 东张西望
    ['shake', 1500],    // 摇头
  ];
  const CLS_IDLE = { nod: 'is-nod', tilt: 'is-tilt', ear: 'is-ear', look: 'is-look', shake: 'is-shake' };

  async function idleMove(kind, ms) {
    const cls = CLS_IDLE[kind];
    if (!cls) return;
    for (const c of chars) c.el.classList.add(cls);
    await sleep(ms);
    for (const c of chars) c.el.classList.remove(cls);
  }

  async function choreography() {
    const g = ++gen;
    const alive = () => g === gen;
    await sleep(2600);
    let i = 0;
    while (alive()) {
      const [kind, ms] = IDLE_MOVES[i++ % IDLE_MOVES.length];
      await idleMove(kind, ms);
      if (!alive()) return;
      await sleep(1800 + Math.random() * 2600);
      if (!alive()) return;
    }
  }

  /* ------------------------------------------------------------ 互动 */
  function handleCharacter(c, x, y, part) {
    lookAt(c, x, y);
    lookAll(x, y, c);
    let kind;
    if (part.startsWith('eye')) {
      kind = 'startled';
    } else {
      const r = c.svg.getBoundingClientRect();
      const cy = ((y - r.top) / r.height) * c.H;
      kind = cy < c.chin ? 'pat' : cy < c.hip ? 'shy' : 'tickle';
    }
    react(c, kind);
  }

  function onPointerDown(ev) {
    if (ev.button !== 0) return;
    const x = ev.clientX;
    const y = ev.clientY;

    stopAuto();

    const under = document.elementFromPoint(x, y);
    const svg = under && under.closest ? under.closest('svg.sprite') : null;

    if (svg) {
      const c = chars.find((k) => k.svg === svg);
      if (c) {
        const group = under.closest('g[data-part]');
        const part = group ? group.dataset.part : '';
        ping(x, y, c.name === 'girl' ? '#e8357c' : '#1f7fd4');
        handleCharacter(c, x, y, part);
        resumeAutoLater();
        return;
      }
    }

    const floorTop = floor ? floor.getBoundingClientRect().top : scene.clientHeight * 0.66;
    if (y > floorTop) {
      // 点地面：最近的角色走过去
      const nearest = chars
        .map((c) => ({ c, d: Math.abs(c.svg.getBoundingClientRect().left + c.svg.getBoundingClientRect().width / 2 - x) }))
        .sort((a, b) => a.d - b.d)[0].c;
      ping(x, y, '#ffffff');
      lookAt(nearest, x, y);
      lookAll(x, y, nearest);
      walkTo(nearest, x);
    } else {
      // 点天空：两个人一起看过去
      ping(x, y, '#ffffff');
      lookAll(x, y, null);
    }
    resumeAutoLater();
  }

  /* ------------------------------------------------------------ 启动 */
  function start() {
    measure();
    scene.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('resize', measure);
    // 命中测试要能打到 SVG 图形本身
    for (const c of chars) c.svg.style.pointerEvents = 'auto';
    // 2026-12-09 反馈：**默认关闭待机动作**（原本一进页面就自己走来走去、
    // 走来走去+问好循环）。面板“自动”或面板的「自动待机」开关可以打开；
    // 打开时跑的也不再是“走两步 + 举手”，而是一组小幅微动作（见 choreography）。
    autoOn = false;
  }

  if (document.readyState === 'complete') start();
  else window.addEventListener('load', start, { once: true });

  /* task-6: 控制面板（js/rig.js）用这几个入口，和点击角色走同一套逻辑 */
  window.luminaApp = {
    chars,
    react,
    walk,
    walkTo,
    lookAt,
    stopAuto,
    resumeAutoLater,
    auto() { autoOn = true; gen++; choreography(); },
    autoOff() { autoOn = false; gen++; clearTimeout(resumeTimer); },
    // 2026-12-09 反馈：“招手”不再大幅摆手（原来是 52–60°，少年甚至 118°），
    // 改成一串**轻微的小动作**：歪头 → 点两下头 → 抖耳朵 → 抬一点点手（≤ 40°，
    // 只到头侧），全程没有大角度挥手。
    greet(c, ms = 2400) {
      const g = ++c.token;
      const cls = ['is-tilt', 'is-nod', 'is-ear', 'is-greeting'];
      const off = () => cls.forEach((k) => c.el.classList.remove(k));
      off();
      void c.el.offsetWidth;
      c.el.classList.add('is-tilt');
      setTimeout(() => { if (g === c.token) { c.el.classList.remove('is-tilt'); c.el.classList.add('is-nod'); } }, Math.min(2600, ms * 0.3));
      setTimeout(() => { if (g === c.token) { c.el.classList.remove('is-nod'); c.el.classList.add('is-ear'); } }, Math.min(3200, ms * 0.55));
      setTimeout(() => { if (g === c.token) { c.el.classList.remove('is-ear'); c.el.classList.add('is-greeting'); } }, Math.min(3600, ms * 0.7));
      setTimeout(() => { if (g === c.token) off(); }, ms + 400);
    },
  };
})();
