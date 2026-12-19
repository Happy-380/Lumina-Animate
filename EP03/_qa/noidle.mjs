// 验收 1：进页面静置 7 秒 —— 没有任何动作类、位置不动；只剩呼吸（.body 有 breathe）与眨眼。
import { spawn } from 'child_process';
import http from 'http';
import path from 'path';
const BIN='C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe';
const PORT=9500+Math.floor(Math.random()*40);
const child=spawn(BIN,[`--remote-debugging-port=${PORT}`,'--headless=new','--disable-gpu','--mute-audio','--no-first-run','--window-size=1440,900','--user-data-dir='+(process.env.TEMP||'.')+'/t6noidle','about:blank'],{stdio:'ignore'});
const get=(p)=>new Promise((res,rej)=>http.get({host:'127.0.0.1',port:PORT,path:p},r=>{let d='';r.on('data',c=>d+=c);r.on('end',()=>res(JSON.parse(d)));}).on('error',rej));
const wait=(ms)=>new Promise(r=>setTimeout(r,ms));
(async()=>{
  for(let i=0;i<80;i++){try{await get('/json/version');break;}catch{await wait(150);}}
  const page=(await get('/json/list')).find(t=>t.type==='page');
  const ws=new WebSocket(page.webSocketDebuggerUrl);
  let id=0;const pend=new Map();const errs=[];
  ws.onmessage=e=>{const m=JSON.parse(e.data);
    if(m.method==='Runtime.exceptionThrown') errs.push(String(m.params.exceptionDetails?.exception?.description).slice(0,200));
    if(m.id&&pend.has(m.id)){pend.get(m.id)(m);pend.delete(m.id);}};
  const send=(m,p={})=>new Promise(res=>{const i=++id;pend.set(i,res);ws.send(JSON.stringify({id:i,method:m,params:p}));});
  const ev=async(x)=>{const r=await send('Runtime.evaluate',{expression:x,returnByValue:true,awaitPromise:true});
    if(r.result?.exceptionDetails) return {ERR:String(r.result.exceptionDetails.exception?.description).slice(0,300)};
    return r.result?.result?.value;};
  await new Promise((res)=>{ws.onopen=res;});
  await send('Runtime.enable');await send('Page.enable');
  await send('Page.navigate',{url:'file:///D:/Lumina-Animate/task-6/index.html'});
  await wait(1500);
  const out=await ev(`(async()=>{
    const seen=new Set();
    const t0=performance.now();
    while(performance.now()-t0<7000){
      document.querySelectorAll('.char').forEach(e=>[...e.classList].filter(c=>c.startsWith('is-')).forEach(c=>seen.add(c)));
      await new Promise(r=>setTimeout(r,70));
    }
    const g=document.querySelector('.char--girl');
    const anim=(sel)=>{const el=g.querySelector(sel); return el?getComputedStyle(el).animationName:'-';};
    return {classes:[...seen],
      body:anim('.body'), armL:anim('.arm--l'), legL:anim('.leg--l'),
      torso:anim('.part--torso'), head:anim('.part--head'),
      amp:getComputedStyle(document.documentElement).getPropertyValue('--act-amp').trim(),
      panelAmp:document.querySelector('#panel-amp')?document.querySelector('#panel-amp').value:'no',
      hasAutoChip:!!document.querySelector('[data-act="auto"]'),
      hasIdleBox:!!document.querySelector('#panel-idle')};
  })()`);
  console.log(JSON.stringify({...out, errors:errs},null,1));
  child.kill();process.exit(0);
})().catch(e=>{console.error('ERR',e.message);child.kill();process.exit(1);});
