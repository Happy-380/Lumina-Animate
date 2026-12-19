import { spawn } from 'child_process';
import http from 'http';
import fs from 'fs';
const BIN='C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe';
const PORT=9950+Math.floor(Math.random()*40);
const child=spawn(BIN,[`--remote-debugging-port=${PORT}`,'--headless=new','--disable-gpu','--mute-audio','--no-first-run','--window-size=1440,900','--user-data-dir='+(process.env.TEMP||'.')+'/t6fin','about:blank'],{stdio:'ignore'});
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
    if(r.result?.exceptionDetails) return {ERR:String(r.result.exceptionDetails.exception?.description).slice(0,250)};
    return r.result?.result?.value;};
  const shot=async(name)=>{
    const r=await send('Page.captureScreenshot',{format:'png',clip:{x:380,y:60,width:360,height:520,scale:2}});
    fs.writeFileSync('_qa/'+name+'.png', Buffer.from(r.result.data,'base64'));
  };
  await new Promise((res)=>{ws.onopen=res;});
  await send('Runtime.enable');await send('Page.enable');
  await send('Page.navigate',{url:'http://127.0.0.1:8778/index.html'});
  await wait(2200);
  await ev(`(()=>{document.querySelector('.char--girl').dataset.expr='joy';return 1;})()`);
  await wait(200);
  await shot('t6-joy');
  // 闭眼那一帧：把三帧动画停在 93.5%~96% 之间
  await ev(`(()=>{
    const st=document.createElement('style');
    st.textContent='.lid--open{animation-play-state:paused!important;animation-delay:-5.1s!important}.lid--half{animation-play-state:paused!important;animation-delay:-5.1s!important}.lid--closed{animation-play-state:paused!important;animation-delay:-5.1s!important}';
    document.head.appendChild(st);return 1;})()`);
  await wait(300);
  const op = await ev(`(()=>{const g=s=>getComputedStyle(document.querySelector(s)).opacity;
    return {open:g('.char--girl .lid--open'),half:g('.char--girl .lid--half'),closed:g('.char--girl .lid--closed')};})()`);
  await shot('t6-closed');
  console.log(JSON.stringify({op, errors:errs}));
  child.kill();process.exit(0);
})().catch(e=>{console.error('ERR',e.message);child.kill();process.exit(1);});
