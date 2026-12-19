// task-6 画板自测：打开编辑器 → 画一个点 → 保存（会自动构建）→ 检查磁盘与 index.html
import { spawn } from 'child_process';
import http from 'http';
import fs from 'fs';
const BIN='C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe';
const PORT=9700+Math.floor(Math.random()*60);
const child=spawn(BIN,[`--remote-debugging-port=${PORT}`,'--headless=new','--disable-gpu','--mute-audio','--no-first-run','--window-size=1500,950','--user-data-dir='+(process.env.TEMP||'.')+'/t6ed','about:blank'],{stdio:'ignore'});
const get=(p)=>new Promise((res,rej)=>http.get({host:'127.0.0.1',port:PORT,path:p},r=>{let d='';r.on('data',c=>d+=c);r.on('end',()=>res(JSON.parse(d)));}).on('error',rej));
const wait=(ms)=>new Promise(r=>setTimeout(r,ms));
(async()=>{
  for(let i=0;i<80;i++){try{await get('/json/version');break;}catch{await wait(150);}}
  const page=(await get('/json/list')).find(t=>t.type==='page');
  const ws=new WebSocket(page.webSocketDebuggerUrl);
  let id=0;const pend=new Map();const errs=[];
  ws.onmessage=e=>{const m=JSON.parse(e.data);
    if(m.method==='Runtime.exceptionThrown') errs.push(String(m.params.exceptionDetails?.exception?.description).slice(0,220));
    if(m.id&&pend.has(m.id)){pend.get(m.id)(m);pend.delete(m.id);}};
  const send=(m,p={})=>new Promise(res=>{const i=++id;pend.set(i,res);ws.send(JSON.stringify({id:i,method:m,params:p}));});
  const ev=async(x)=>{const r=await send('Runtime.evaluate',{expression:x,returnByValue:true,awaitPromise:true});
    if(r.result?.exceptionDetails) return {ERR:String(r.result.exceptionDetails.exception?.description).slice(0,400)};
    return r.result?.result?.value;};
  await new Promise((res)=>{ws.onopen=res;});
  await send('Runtime.enable');await send('Page.enable');
  await send('Page.navigate',{url:'http://127.0.0.1:8778/editor/'});
  await wait(2600);

  const out={};
  out.load = await ev(`({
    hasBoard: !!window.__board,
    who: window.__board && window.__board.state.who,
    zoom: window.__board && Math.round(window.__board.state.zoom),
    eye0: window.__board && window.__board.exportEyes('girl').eyes[0].box,
    mouth: window.__board && window.__board.exportMouths('girl').box,
  })`);

  // 画一个点（直接用内部状态，省掉坐标换算的脆弱性）
  out.paint = await ev(`(()=>{
    const b=window.__board;
    b.state.tab='eyes'; b.state.eye=0; b.state.frame='closed';
    const key='girl|eye0.closed';
    const m=b.boards[key]||new Map();
    // 在左眼正中点两格黑
    const box=b.exportEyes('girl').eyes[0].box;
    const cx=Math.round((box[0]+box[2])/2), cy=Math.round((box[1]+box[3])/2);
    m.set(cx+','+cy,'#201018'); m.set((cx+1)+','+cy,'#201018');
    b.boards[key]=m;
    return {cx, cy, size:m.size};
  })()`);

  out.save = await ev(`(async()=>{
    document.querySelector('#save').click();
    const t0=Date.now();
    while(Date.now()-t0<60000){
      const st=document.querySelector('#status').textContent;
      if(st.includes('已保存并构建')||st.includes('失败')) return {status:st, secs:((Date.now()-t0)/1000).toFixed(1)};
      await new Promise(r=>setTimeout(r,400));
    }
    return {status:'timeout: '+document.querySelector('#status').textContent};
  })()`);

  out.errors=errs;
  console.log(JSON.stringify(out,null,1));
  child.kill();process.exit(0);
})().catch(e=>{console.error('ERR',e.message);child.kill();process.exit(1);});
