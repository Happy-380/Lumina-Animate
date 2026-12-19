// interact.js -- headless click + screenshot probe (CDP, Node built-ins only).
//   node _qa/interact.js <url> <out.png> [xFraction] [yFraction] [waitMs]
// Clicks once at (xFraction,yFraction) of the viewport, waits, screenshots and
// prints the resulting reaction classes + a mesh-warp summary as JSON.
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');

const URL_ = process.argv[2] || 'file:///D:/Lumina-Animate/task-4/index.html';
const OUT = process.argv[3] || '';
const FX = +(process.argv[4] || 0.5);
const FY = +(process.argv[5] || 0.5);
const WAIT = +(process.argv[6] || 1200);
const PORT = 9533 + Math.floor(Math.random() * 200);
const BROWSERS = [
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
];
const bin = BROWSERS.find(p => fs.existsSync(p));
if (!bin) { console.error('no browser'); process.exit(2); }

const child = spawn(bin, [
  '--headless=new', '--disable-gpu', '--mute-audio', '--no-first-run',
  '--no-default-browser-check', '--hide-scrollbars', '--window-size=1440,920',
  '--user-data-dir=' + __dirname + '/.profile-probe',
  '--remote-debugging-port=' + PORT, 'about:blank',
], { stdio: 'ignore' });

const get = (path) => new Promise((res, rej) => {
  http.get({ host: '127.0.0.1', port: PORT, path }, r => {
    let d = ''; r.on('data', c => d += c); r.on('end', () => res(JSON.parse(d)));
  }).on('error', rej);
});

(async () => {
  for (let i = 0; i < 100; i++) {
    try { await get('/json/version'); break; } catch { await new Promise(r => setTimeout(r, 100)); }
  }
  const page = (await get('/json/list')).find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0; const pending = new Map();
  ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
  const send = (method, params = {}) => new Promise(res => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
  await new Promise(r => ws.onopen = r);
  const errors = [];
  ws.addEventListener('message', ev => {
    const m = JSON.parse(ev.data);
    if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') errors.push(m.params.entry.text);
    if (m.method === 'Runtime.exceptionThrown') errors.push(String(m.params.exceptionDetails.text));
  });
  await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable');
  await send('Page.navigate', { url: URL_ });
  await new Promise(r => setTimeout(r, 1500));
  const x = Math.round(1440 * FX), y = Math.round(920 * FY);
  for (const type of ['mousePressed', 'mouseReleased']) {
    await send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
  }
  await new Promise(r => setTimeout(r, WAIT));
  const expr = `(() => {
    const cls = [...document.querySelectorAll('.char')].map(c => c.className);
    const polys = [...document.querySelectorAll('polygon.deform-cell')];
    // how many mesh polygons are currently away from their rest rectangle?
    let warped = 0;
    for (const p of polys) { const b = p.getBBox(); if (Math.abs(b.width - Math.round(b.width)) > 0.05 || Math.abs(b.height - Math.round(b.height)) > 0.05) warped++; }
    return { classes: cls, warpedPolygons: warped, totalPolygons: polys.length };
  })()`;
  const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true });
  if (OUT) {
    const shot = await send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(OUT, Buffer.from(shot.result.data, 'base64'));
  }
  console.log(JSON.stringify({ click: [x, y], out: OUT, ...(r.result.result.value || {}), errors }, null, 1));
  try { await send('Browser.close'); } catch {}
  setTimeout(() => { child.kill(); process.exit(0); }, 300);
})().catch(e => { console.error(String(e)); child.kill(); process.exit(1); });
