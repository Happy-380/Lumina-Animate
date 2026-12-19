import { spawn } from 'child_process';
import http from 'http';
const BIN='C:/Users/seewo/.cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe';
const PORT=9600+Math.floor(Math.random()*40);
const child=spawn(BIN,[`--remote-debugging-port=${PORT}`,'--headless=new','--disable-gpu','--mute-audio','--no-first-run','--window-size=1500,950','--user-data-dir='+(process.env.TEMP||'.')+'/t6fd','about:blank'],{stdio:'ignore'});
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
  await send('Page.navigate',{url:'http://127.0.0.1:8778/editor/'});
  await wait(2600);
  const out=await ev(`(async()=>{
    const b=window.__board;
    const res={frame0:b.state.frame, keys:Object.keys(b.boards).filter(k=>k.startsWith('girl|eye'))};
    // 点“半闭”
    const chip=[...document.querySelectorAll('#eye-frame .chip')].find(x=>x.dataset.frame==='half');
    res.chipFound=!!chip;
    chip.click();
    await new Promise(r=>setTimeout(r,200));
    res.frameAfterHalf=b.state.frame;
    res.onClass=[...document.querySelectorAll('#eye-frame .chip')].map(c=>c.dataset.frame+':'+c.classList.contains('on'));
    // 再点闭眼
    [...document.querySelectorAll('#eye-frame .chip')].find(x=>x.dataset.frame==='closed').click();
    await new Promise(r=>setTimeout(r,150));
    res.frameAfterClosed=b.state.frame;
    // 画板内容是否真的不同（把半闭写两格，看是否只影响半闭）
    const key='girl|eye0.half';
    b.boards[key]=new Map([['80,99','#ff0000']]);
    const key2='girl|eye0.closed';
    res.closedSize=(b.boards[key2]||new Map()).size;
    res.halfSize=b.boards[key].size;
    return res;
  })()`);
  console.log(JSON.stringify({out, errors:errs},null,1));
  child.kill();process.exit(0);
})().catch(e=>{console.error('ERR',e.message);child.kill();process.exit(1);});
