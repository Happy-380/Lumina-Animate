// probe.js -- drive a headless Edge/Chrome over CDP and report runtime facts.
//   node _qa/probe.js <url> [waitMs]
// Prints JSON: {fps, frames, errors, meshCells, polygons}
// Uses only Node built-ins (global WebSocket, http, child_process).
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');

const URL_ = process.argv[2] || 'file:///D:/Lumina-Animate/task-4/index.html';
const WAIT = +(process.argv[3] || 2500);
const PORT = 9333 + Math.floor(Math.random() * 200);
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

async function waitForPort() {
  for (let i = 0; i < 100; i++) {
    try { return await get('/json/version'); } catch { await new Promise(r => setTimeout(r, 100)); }
  }
  throw new Error('devtools port never opened');
}

(async () => {
  await waitForPort();
  const targets = await get('/json/list');
  const page = targets.find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0;
  const pending = new Map();
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  };
  const send = (method, params = {}) => new Promise((res) => {
    const i = ++id;
    pending.set(i, res);
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  await new Promise(r => ws.onopen = r);
  await send('Runtime.enable');
  await send('Log.enable');
  const errors = [];
  ws.addEventListener('message', (ev) => {
    const m = JSON.parse(ev.data);
    if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') errors.push(m.params.entry.text);
    if (m.method === 'Runtime.exceptionThrown') errors.push(String(m.params.exceptionDetails.text));
  });
  await send('Page.enable');
  await send('Page.navigate', { url: URL_ });
  await new Promise(r => setTimeout(r, WAIT));
  const expr = `(() => {
    const t0 = performance.now(); let n = 0;
    return new Promise(res => {
      const tick = () => { n++; if (performance.now() - t0 < 1000) requestAnimationFrame(tick);
        else res({ frames: n, fps: +(n * 1000 / (performance.now() - t0)).toFixed(1),
                   meshCells: document.querySelectorAll('polygon.deform-cell').length,
                   sprites: document.querySelectorAll('svg.sprite').length,
                   deformData: document.querySelectorAll('script.deform-data').length }); };
      requestAnimationFrame(tick);
    });
  })()`;
  const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
  const out = Object.assign({ url: URL_ }, r.result.result.value || {}, { errors });
  console.log(JSON.stringify(out, null, 1));
  try { await send('Browser.close'); } catch {}
  setTimeout(() => { child.kill(); process.exit(0); }, 300);
})().catch(e => { console.error(String(e)); child.kill(); process.exit(1); });
