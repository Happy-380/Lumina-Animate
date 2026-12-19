// 蹦一下：采样左右手（arm--up-l/r）以及手肘的角度序列，检查是否“同一时刻一起动”
import { spawn } from 'child_process';
import http from 'http';
const BIN='C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe';
const PORT=9800+Math.floor(Math.random()*80);
const child=spawn(BIN,[`--remote-debugging-port=${PORT}`,'--headless=new','--disable-gpu','--mute-audio','--no-first-run','--window-size=1440,920','--user-data-dir='+(process.env.TEMP||'.')+'/t6hop','about:blank'],{stdio:'ignore'});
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
  await wait(2500);
  const expr=`(async()=>{
    const g=document.querySelector('.char--girl');
    g.classList.add('is-hop');
    const s=[];
    const t0=performance.now();
    while(performance.now()-t0<1150){
      const L=parseFloat(getComputedStyle(g.querySelector('.arm--up-l')).rotate)||0;
      const R=parseFloat(getComputedStyle(g.querySelector('.arm--up-r')).rotate)||0;
      s.push([Math.round(performance.now()-t0), +L.toFixed(1), +R.toFixed(1)]);
      await new Promise(r=>requestAnimationFrame(r));
    }
    g.classList.remove('is-hop');
    // 找左右手“开始动”的第一帧
    const firstIdx=(k)=>s.findIndex(f=>Math.abs(f[k])>0.3);
    const zeroCross=(k)=>s.slice(0,80).map((f,i)=>[i,f[k]]).filter(([i,v],j,arr)=>j>0&&Math.sign(v)!==Math.sign(arr[j-1][1]));
    return {firstL:firstIdx(1), firstR:firstIdx(2), maxL:Math.max(...s.map(f=>Math.abs(f[1]))), maxR:Math.max(...s.map(f=>Math.abs(f[2]))),
            sample:s.filter((_,i)=>i%4===0).slice(0,24)};
  })()`;
  const r=await send('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true});
  console.log(JSON.stringify(r.result?.result?.value,null,1));
  child.kill();process.exit(0);
})();
