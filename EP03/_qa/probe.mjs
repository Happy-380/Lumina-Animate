// headless probe: rig wiring, mesh response, frame rate, console errors
import { spawn } from 'child_process';
import http from 'http';
import fs from 'fs';
const BROWSERS = ['C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe',
                  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'];
const bin = BROWSERS.find(p => fs.existsSync(p));
const PORT = 9800 + Math.floor(Math.random() * 90);
const child = spawn(bin, [`--remote-debugging-port=${PORT}`, '--headless=new', '--disable-gpu', '--mute-audio',
  '--no-first-run', '--user-data-dir=' + process.env.TEMP + '/t5probe', 'about:blank'], { stdio: 'ignore' });
const get = (p) => new Promise((res, rej) => { http.get({ host: '127.0.0.1', port: PORT, path: p }, r => { let d = ''; r.on('data', c => d += c); r.on('end', () => res(JSON.parse(d))); }).on('error', rej); });
const wait = (ms) => new Promise(r => setTimeout(r, ms));
(async () => {
  for (let i = 0; i < 80; i++) { try { await get('/json/version'); break; } catch { await wait(150); } }
  const page = (await get('/json/list')).find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0; const pend = new Map(); const logs = [];
  ws.onmessage = (e) => { const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); }
    if (m.method === 'Runtime.exceptionThrown') logs.push('EXC ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
    if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') logs.push('ERR ' + m.params.entry.text);
  };
  const send = (method, params = {}) => new Promise(res => { const i = ++id; pend.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
  await new Promise(r => ws.onopen = r);
  await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable');
  await send('Page.navigate', { url: process.argv[2] || 'file:///D:/Lumina-Animate/task-5/index.html' });
  await wait(2500);
  const expr = `(() => {
    const polys = [...document.querySelectorAll('g.deform polygon')];
    const parts = [...document.querySelectorAll('g[data-part]')].map(g => g.dataset.part);
    const t0 = performance.now(); let n = 0;
    return new Promise(res => {
      const tick = () => { n++; if (performance.now() - t0 < 1000) requestAnimationFrame(tick);
        else res({ fps: +(n * 1000 / (performance.now() - t0)).toFixed(1),
                   deformGroups: document.querySelectorAll('g.deform').length, deformPolys: polys.length,
                   limbParts: parts.filter(p => /^(arm|leg)-(up|lo)-/.test(p)).length,
                   allParts: parts }); };
      requestAnimationFrame(tick);
    });
  })()`;
  const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
  console.log(JSON.stringify({ ...r.result.result.value, errors: logs }, null, 1));
  await send('Browser.close').catch(() => {});
  setTimeout(() => { child.kill(); process.exit(0); }, 300);
})().catch(e => { console.error(e); child.kill(); process.exit(1); });
