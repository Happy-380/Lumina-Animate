import { spawn } from 'child_process';
import http from 'http';
const BIN='C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe';
const PORT=9970+Math.floor(Math.random()*20);
const child=spawn(BIN,[`--remote-debugging-port=${PORT}`,'--headless=new','--disable-gpu','--mute-audio','--no-first-run','--window-size=1440,900','--user-data-dir='+(process.env.TEMP||'.')+'/t6dbg2','about:blank'],{stdio:'ignore'});
const get=(p)=>new Promise((res,rej)=>http.get({host:'127.0.0.1',port:PORT,path:p},r=>{let d='';r.on('data',c=>d+=c);r.on('end',()=>res(JSON.parse(d)));}).on('error',rej));
const wait=(ms)=>new Promise(r=>setTimeout(r,ms));
(async()=>{
  for(let i=0;i<80;i++){try{await get('/json/version');break;}catch{await wait(150);}}
  const page=(await get('/json/list')).find(t=>t.type==='page');
  const ws=new WebSocket(page.webSocketDebuggerUrl);
  let id=0;const pend=new Map();
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pend.has(m.id)){pend.get(m.id)(m);pend.delete(m.id);}};
  const send=(m,p={})=>new Promise(res=>{const i=++id;pend.set(i,res);ws.send(JSON.stringify({id:i,method:m,params:p}));});
  const ev=async(x)=>{const r=await send('Runtime.evaluate',{expression:x,returnByValue:true,awaitPromise:true});
    if(r.result?.exceptionDetails) return {ERR:String(r.result.exceptionDetails.exception?.description).slice(0,300)};
    return r.result?.result?.value;};
  await new Promise((res)=>{ws.onopen=res;});
  await send('Runtime.enable');await send('Page.enable');
  await send('Page.navigate',{url:'http://127.0.0.1:8778/index.html'});
  await wait(2200);
  const info=await ev(`(()=>{
    const el=(s)=>document.querySelector(s);
    const cs=(s)=>{const c=getComputedStyle(el(s));return {name:c.animationName,dur:c.animationDuration,delay:c.animationDelay,play:c.animationPlayState,op:c.opacity};};
    return {open:cs('.char--girl .lid--open'), half:cs('.char--girl .lid--half'), closed:cs('.char--girl .lid--closed')};
  })()`);
  // 逐秒采样 opacity，看闭眼那一帧到底会不会出现
  const series=await ev(`(async()=>{
    const g=s=>getComputedStyle(document.querySelector(s));
    const out=[];
    for(let i=0;i<64;i++){
      out.push([Math.round(i*0.09*100), +g('.char--girl .lid--open').opacity, +g('.char--girl .lid--half').opacity, +g('.char--girl .lid--closed').opacity]);
      await new Promise(r=>setTimeout(r,90));
    }
    return out;
  })()`);
  const seen=series.filter(r=>r[3]>0.5);
  console.log(JSON.stringify({info, closedFrames:seen.length, sample:series.slice(0,6), errors:[]},null,1));
  child.kill();process.exit(0);
})().catch(e=>{console.error('ERR',e.message);child.kill();process.exit(1);});
