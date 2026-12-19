// 进页面静置 6 秒：有没有自己走/自己挥手？顺便看面板“待机微动作”默认是关的
import { spawn } from 'child_process';
import http from 'http';
const BIN='C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe';
const PORT=9900+Math.floor(Math.random()*80);
const child=spawn(BIN,[`--remote-debugging-port=${PORT}`,'--headless=new','--disable-gpu','--mute-audio','--no-first-run','--window-size=1440,920','--user-data-dir='+(process.env.TEMP||'.')+'/t6noauto','about:blank'],{stdio:'ignore'});
const get=(p)=>new Promise((res,rej)=>http.get({host:'127.0.0.1',port:PORT,path:p},r=>{let d='';r.on('data',c=>d+=c);r.on('end',()=>res(JSON.parse(d)));}).on('error',rej));
const wait=(ms)=>new Promise(r=>setTimeout(r,ms));
(async()=>{
  for(let i=0;i<80;i++){try{await get('/json/version');break;}catch{await wait(150);}}
  const page=(await get('/json/list')).find(t=>t.type==='page');
  const ws=new WebSocket(page.webSocketDebuggerUrl);
  let id=0;const pend=new Map();
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pend.has(m.id)){pend.get(m.id)(m);pend.delete(m.id);}};
  const send=(m,p={})=>new Promise(res=>{const i=++id;pend.set(i,res);ws.send(JSON.stringify({id:i,method:m,params:p}));});
  await new Promise((res)=>{ws.onopen=res;});
  await send('Runtime.enable');await send('Page.enable');
  await send('Page.navigate',{url:'file:///D:/Lumina-Animate/task-6/index.html'});
  await wait(1500);
  const expr=`(async()=>{
    const seen=new Set(); const dx=new Set();
    const t0=performance.now();
    while(performance.now()-t0<6000){
      document.querySelectorAll('.char').forEach(e=>{
        [...e.classList].filter(c=>c.startsWith('is-')).forEach(c=>seen.add(c));
        dx.add(e.style.getPropertyValue('--dx')||'0px');
      });
      await new Promise(r=>setTimeout(r,60));
    }
    return {classes:[...seen], dx:[...dx], idleBox: document.querySelector('#panel-idle') ? document.querySelector('#panel-idle').checked : 'no-panel'};
  })()`;
  const r=await send('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true});
  console.log(JSON.stringify(r.result?.result?.value,null,1));
  child.kill();process.exit(0);
})();
