// task-6 画板 UI 自测：半透明底图 / 帧切换 / 已改标记
import { spawn } from 'child_process';
import http from 'http';
import fs from 'fs';
const BIN='C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe';
const PORT=9650+Math.floor(Math.random()*40);
const child=spawn(BIN,[`--remote-debugging-port=${PORT}`,'--headless=new','--disable-gpu','--mute-audio','--no-first-run','--window-size=1500,950','--user-data-dir='+(process.env.TEMP||'.')+'/t6ui','about:blank'],{stdio:'ignore'});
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
  const shot=async(n)=>{const r=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync('_qa/'+n+'.png',Buffer.from(r.result.data,'base64'));};
  await new Promise((res)=>{ws.onopen=res;});
  await send('Runtime.enable');await send('Page.enable');
  await send('Page.navigate',{url:'http://127.0.0.1:8778/editor/'});
  await wait(2600);
  const out={};
  out.init = await ev(`({alpha:window.__board.state.artAlpha, tab:window.__board.state.tab})`);
  await ev(`(()=>{const r=document.querySelector('#art-alpha'); r.value=35; r.dispatchEvent(new Event('input',{bubbles:true})); return 1;})()`);
  await shot('ed-t6-closed');

  // 在半闭帧上画一条红，再切到闭眼/睁眼：应该只有半闭带着红
  out.paintHalf = await ev(`(async()=>{
    const b=window.__board;
    const chip=f=>[...document.querySelectorAll('#eye-frame .chip')].find(x=>x.dataset.frame===f);
    chip('half').click(); await new Promise(r=>setTimeout(r,120));
    const key='girl|eye0.half';
    const box=b.exportEyes('girl').eyes[0].box;
    const cx=Math.round((box[0]+box[2])/2), cy=Math.round((box[1]+box[3])/2);
    const m=new Map(); for(let i=-3;i<=3;i++) m.set((cx+i)+','+cy,'#e02a4a');
    b.boards[key]=m;
    b.draw();
    await new Promise(r=>setTimeout(r,80));
    return {frame:b.state.frame, halfSize:m.size};
  })()`);
  await shot('ed-t6-half');
  out.afterSwitch = await ev(`(async()=>{
    const b=window.__board;
    const chip=f=>[...document.querySelectorAll('#eye-frame .chip')].find(x=>x.dataset.frame===f);
    const res={};
    for (const f of ['open','half','closed']) { chip(f).click(); await new Promise(r=>setTimeout(r,90)); res[f]=b.state.frame; }
    chip('half').click(); await new Promise(r=>setTimeout(r,120));
    res.chips=[...document.querySelectorAll('#eye-frame .chip')].map(c=>c.dataset.frame+':'+(c.dataset.dirty||'-'));
    res.halfSize=(b.boards['girl|eye0.half']||new Map()).size;
    res.openSize=(b.boards['girl|eye0.open']||new Map()).size;
    return res;
  })()`);
  await shot('ed-t6-half2');
  // 表情页
  await ev(`(()=>{document.querySelector('#tabs button[data-tab=mouth]').click();return 1;})()`);
  await wait(500);
  await shot('ed-t6-mouth');
  console.log(JSON.stringify({...out, errors:errs},null,1));
  child.kill();process.exit(0);
})().catch(e=>{console.error('ERR',e.message);child.kill();process.exit(1);});
