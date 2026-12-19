// panel.mjs -- headless functional test for the task-6 control panel.
//
//   node _qa/panel.mjs [url]
//
// Drives the real page (no CSS overrides): every expression chip, one bone
// slider, the skeleton checkbox and two action chips, then prints what the DOM
// actually ended up with.  Nothing is clicked with the mouse -- the buttons are
// clicked via el.click(), so no window and no audio is involved.
import { spawn } from 'child_process';
import http from 'http';
import fs from 'fs';
import path from 'path';

const BROWSERS = ['C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe',
                  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'];
const bin = BROWSERS.find((p) => fs.existsSync(p));
const PORT = 9600 + Math.floor(Math.random() * 90);
const profile = path.join(process.env.TEMP || '.', 't6panel');
const child = spawn(bin, [`--remote-debugging-port=${PORT}`, '--headless=new', '--disable-gpu',
  '--mute-audio', '--no-first-run', '--user-data-dir=' + profile, 'about:blank'], { stdio: 'ignore' });

const get = (p) => new Promise((res, rej) => {
  http.get({ host: '127.0.0.1', port: PORT, path: p }, (r) => {
    let d = '';
    r.on('data', (c) => (d += c));
    r.on('end', () => res(JSON.parse(d)));
  }).on('error', rej);
});
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  for (let i = 0; i < 80; i++) {
    try { await get('/json/version'); break; } catch { await wait(150); }
  }
  const page = (await get('/json/list')).find((t) => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0;
  const pend = new Map();
  const logs = [];
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); }
    if (m.method === 'Runtime.exceptionThrown') {
      logs.push('EXC ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
    }
    if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') logs.push('ERR ' + m.params.entry.text);
  };
  const send = (method, params = {}) => new Promise((res) => {
    const i = ++id;
    pend.set(i, res);
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  const evaluate = async (expr) => {
    const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.result?.exceptionDetails) return { error: r.result.exceptionDetails.text };
    return r.result?.result?.value;
  };

  await new Promise((r) => (ws.onopen = r));
  await send('Runtime.enable');
  await send('Log.enable');
  await send('Page.enable');
  await send('Page.navigate', { url: process.argv[2] || 'file:///D:/Lumina-Animate/task-6/index.html' });
  await wait(2600);

  const report = {};
  report.panel = await evaluate(`!!document.getElementById('panel')`);

  // expressions
  report.expr = await evaluate(`(() => {
    const out = {};
    const chars = [...document.querySelectorAll('.char')];
    for (const b of document.querySelectorAll('#panel-exprs .chip')) {
      b.click();
      out[b.dataset.expr || 'natural'] = chars.map((el) => el.dataset.expr || '(none)').join('|');
    }
    return out;
  })()`);

  // bone slider (arm-up-l) on the girl: pose must take over from every loop
  report.pose = await evaluate(`(() => {
    const s = document.querySelector('#panel input[data-bone="arm-up-l"]');
    s.value = '54';
    s.dispatchEvent(new Event('input', { bubbles: true }));
    const girl = document.querySelector('.char--girl');
    const body = getComputedStyle(girl.querySelector('.body'));
    const arm = getComputedStyle(girl.querySelector('.arm--l'));
    const eye = getComputedStyle(girl.querySelector('.part--eye'));
    return {
      var: girl.style.getPropertyValue('--r-arm-up-l'),
      posed: girl.classList.contains('is-posed'),
      rotate: getComputedStyle(girl.querySelector('.arm--up-l')).rotate,
      bodyAnim: body.animationName,
      armAnim: arm.animationName,
      eyeAnim: eye.animationName,
      walking: girl.classList.contains('is-walking'),
      holdsAuto: !!(window.luminaRig && window.luminaRig.holdsAuto()),
    };
  })()`);

  // thigh slider: the shoe must stay level on its own (js/feet.js), no auto knee
  report.knee = await evaluate(`(() => {
    const s = document.querySelector('#panel input[data-bone="leg-up-l"]');
    s.value = '24';
    s.dispatchEvent(new Event('input', { bubbles: true }));
    const girl = document.querySelector('.char--girl');
    return {
      thigh: girl.style.getPropertyValue('--r-leg-up-l'),
      knee: girl.style.getPropertyValue('--r-leg-lo-l'),
      kneeSlider: document.querySelector('#panel input[data-bone="leg-lo-l"]').value,
    };
  })()`);

  // foot bone: shoe world angle must stay 0 while the leg moves (js/feet.js)
  report.feet = await evaluate(`(async () => {
    const girl = document.querySelector('.char--girl');
    const s = document.querySelector('#panel input[data-bone="leg-up-l"]');
    s.value = '24'; s.dispatchEvent(new Event('input', { bubbles: true }));
    const k = document.querySelector('#panel input[data-bone="leg-lo-l"]');
    k.value = '-18'; k.dispatchEvent(new Event('input', { bubbles: true }));
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    const up = getComputedStyle(girl.querySelector('.leg--up-l')).rotate;
    const lo = getComputedStyle(girl.querySelector('.leg--lo-l')).rotate;
    const ft = getComputedStyle(girl.querySelector('.part--foot')).rotate;
    return { up, lo, foot: ft };
  })()`);

  // skeleton overlay (the overlay is created on the next animation frame)
  await evaluate(`(() => {
    const box = document.getElementById('panel-rig');
    box.checked = true;
    box.dispatchEvent(new Event('change', { bubbles: true }));
  })()`);
  await wait(200);
  report.rig = await evaluate(`(() => {
    const box = document.getElementById('panel-rig');
    box.checked = true;
    box.dispatchEvent(new Event('change', { bubbles: true }));
    const svgs = [...document.querySelectorAll('svg.sprite')];
    const on = svgs.filter((s) => s.classList.contains('rig-on')).length;
    const layer = document.querySelector('.rig-layer');
    return { on, hasLayer: !!layer, lines: layer ? layer.querySelectorAll('line').length : 0,
             dots: layer ? layer.querySelectorAll('circle').length : 0 };
  })()`);

  // 自动：应该交还给导演（退出摆姿势）
  report.auto = await evaluate(`(() => {
    // 2026-12-13：自动待机已彻底移除，没有这个按钮了 —— 检查它确实不在
    const autoChip = document.querySelector('#panel-acts .chip[data-act="auto"]');
    if (autoChip) autoChip.click();
    const girl = document.querySelector('.char--girl');
    return {
      posed: girl.classList.contains('is-posed'),
      var: girl.style.getPropertyValue('--r-arm-up-l'),
      holdsAuto: !!(window.luminaRig && window.luminaRig.holdsAuto()),
    };
  })()`);
  await wait(400);

  // actions
  report.actions = {};
  for (const act of ['greet', 'pat', 'walk', 'idle']) {
    const r = await evaluate(`(() => {
      document.querySelector('#panel-acts .chip[data-act="${act}"]').click();
      const girl = document.querySelector('.char--girl');
      return [...girl.classList].filter((c) => c.startsWith('is-')).join(' ');
    })()`);
    report.actions[act] = r;
    await wait(700);
  }

  // behaviour toggles + strengths (task-6 second pass)
  report.behave = await evaluate(`(() => {
    const out = {};
    const tick = (id, v) => { const el = document.getElementById(id); el.checked = v; el.dispatchEvent(new Event('change', { bubbles: true })); };
    const slide = (id, v) => { const el = document.getElementById(id); el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); };
    const scene = document.querySelector('.scene');
    tick('panel-blink', false); out.noBlink = scene.classList.contains('no-blink');
    tick('panel-blink', true);  out.blinkBack = !scene.classList.contains('no-blink');
    slide('panel-expr', '0.4');
    out.exprVar = getComputedStyle(document.documentElement).getPropertyValue('--expr-strength').trim();
    slide('panel-amp', '1.4');
    out.ampVar = getComputedStyle(document.documentElement).getPropertyValue('--act-amp').trim();
    tick('panel-idle', false); out.idleOff = !!(window.luminaRig && window.luminaRig.holdsAuto());
    tick('panel-idle', true);  out.idleOn = !(window.luminaRig && window.luminaRig.holdsAuto());
    return out;
  })()`);

  // new CSS actions
  report.cssActs = await evaluate(`(() => {
    const out = {};
    for (const b of document.querySelectorAll('#panel-acts .chip')) {
      const act = b.dataset.act;
      if (!['bow','hop','yawn','doze','nod','shake'].includes(act)) continue;
      b.click();
      out[act] = [...document.querySelectorAll('.char')].map(el => [...el.classList].filter(c => c.startsWith('is-')).join(' '));
    }
    return out;
  })()`);

  // collapse / reopen (H key and the little pill both go through panel.is-hidden)
  report.collapse = await evaluate(`(() => {
    const panel = document.getElementById('panel');
    const open = document.getElementById('panel-open');
    panel.classList.add('is-hidden');
    const hidden = getComputedStyle(panel).display;
    const pill = open ? getComputedStyle(open).display : null;
    if (open) open.click();
    return { hiddenDisplay: hidden, pillDisplay: pill, reopen: !panel.classList.contains('is-hidden') };
  })()`);

  // reset
  report.reset = await evaluate(`(() => {
    document.getElementById('panel-reset').click();
    const girl = document.querySelector('.char--girl');
    return { posed: girl.classList.contains('is-posed'), var: girl.style.getPropertyValue('--r-arm-up-l') };
  })()`);

  report.errors = logs;
  console.log(JSON.stringify(report, null, 1));
  child.kill();
  process.exit(0);
})();
