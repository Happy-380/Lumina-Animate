// 手臂角度检查：跑各个动作，采样 .arm--up-l/r 的计算 rotate，报告最大值
import { spawn } from 'child_process';
import http from 'http';
import fs from 'fs';
const BIN='C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe';
const PORT=9700+Math.floor(Math.random()*80);
const child=spawn(BIN,[`--remote-debugging-port=${PORT}`,'--headless=new','--disable-gpu','--mute-audio','--no-first-run','--window-size=1440,920','--user-data-dir='+(process.env.TEMP||'.')+'/t6arm','about:blank'],{stdio:'ignore'});
const get=(p)=>new Promise((res,rej)=>http.get({host:'127.0.0.1',port:PORT,path:p},r=>{let d='';r.on('data',c=>d+=c);r.on('end',()=>res(JSON.parse(d)));}).on('error',rej));
const wait=(ms)=>new Promise(r=>setTimeout(r,ms));
(async()=>{
  for(let i=0;i<80;i++){try{await get('/json/version');break;}catch{await wait(150);}}
  const page=(await get('/json/list')).find(t=>t.type==='page');
  const ws=new WebSocket(page.webSocketDebuggerUrl);
  let id=0;const pend=new Map();
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pend.has(m.id)){pend.get(m.id)(m);pend.delete(m.id);}};
  const send=(method,params={})=>new Promise(res=>{const i=++id;pend.set(i,res);ws.send(JSON.stringify({id:i,method,params}));});
  await new Promise((res)=>{ws.onopen=res;});
  await send('Runtime.enable');await send('Page.enable');
  await send('Page.navigate',{url:'file:///D:/Lumina-Animate/task-6/index.html'});
  await wait(2500);
  const expr = `(async()=>{
    const out={};
    const measure=async(cls,ms)=>{
      document.querySelectorAll('.char').forEach(e=>{e.className=e.className.replace(/\s*is-[\w-]+/g,'');e.classList.add(cls);});
      let mx=0;
      const t0=performance.now();
      while(performance.now()-t0<ms){
        document.querySelectorAll('.arm--up-l,.arm--up-r').forEach(el=>{
          const r=getComputedStyle(el).rotate; const v=Math.abs(parseFloat(r)||0); if(v>mx) mx=v;});
        await new Promise(r=>requestAnimationFrame(r));
      }
      document.querySelectorAll('.char').forEach(e=>e.classList.remove(cls));
      return Math.round(mx*10)/10;
    };
    for (const [cls,ms] of [['is-greeting',2600],['is-pat',2000],['is-startled',1400],['is-tickle',900],['is-bow',2000],['is-yawn',2700],['is-hop',1200],['is-nod',1600],['is-tilt',1900],['is-ear',1200],['is-look',1800]]) out[cls]=await measure(cls,ms);
    return out;
  })()`;
  const r=await send('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true});
  console.log(JSON.stringify(r.result?.result?.value||r.result?.exceptionDetails,null,1));
  child.kill();process.exit(0);
})();
