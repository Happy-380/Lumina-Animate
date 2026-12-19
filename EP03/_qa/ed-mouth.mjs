import { spawn } from 'child_process';
import http from 'http';
import fs from 'fs';
const BIN='C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe';
const PORT=9900+Math.floor(Math.random()*40);
const child=spawn(BIN,[`--remote-debugging-port=${PORT}`,'--headless=new','--disable-gpu','--mute-audio','--no-first-run','--window-size=1500,950','--user-data-dir='+(process.env.TEMP||'.')+'/t6mouth','about:blank'],{stdio:'ignore'});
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
  await new Promise((res)=>{ws.onopen=res;});
  await send('Runtime.enable');await send('Page.enable');
  await send('Page.navigate',{url:'http://127.0.0.1:8778/editor/'});
  await wait(2600);
  const out={};
  out.paintMouth = await ev(`(()=>{
    const b=window.__board;
    const box=b.exportMouths('girl').box;
    const cx=Math.round((box[0]+box[2])/2), cy=Math.round((box[1]+box[3])/2);
    const m=new Map();
    // 开心：把嘴画成 5 格宽 2 格高的深色块，测试“手绘真的能进代码”
    for(let i=-2;i<=2;i++){ m.set((cx+i)+','+cy,'#7a2233'); m.set((cx+i)+','+(cy+1),'#7a2233'); }
    b.boards['girl|mouth.joy']=m;
    return {cx,cy,box,size:m.size};
  })()`);
  out.save = await ev(`(async()=>{
    document.querySelector('#save').click();
    const t0=Date.now();
    while(Date.now()-t0<60000){
      const st=document.querySelector('#status').textContent;
      if(st.includes('已保存并构建')||st.includes('失败')) return st;
      await new Promise(r=>setTimeout(r,400));
    }
    return 'timeout';
  })()`);
  out.errors=errs;
  console.log(JSON.stringify(out,null,1));
  child.kill();process.exit(0);
})().catch(e=>{console.error('ERR',e.message);child.kill();process.exit(1);});
