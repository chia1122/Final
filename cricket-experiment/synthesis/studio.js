// One active recording. All synthesis is local, using the embedded source PCM
// and repeatable excitation. Only the latest requested parameter is dispatched.
(()=>{
'use strict';
const $=id=>document.getElementById(id), all=selector=>Array.from(document.querySelectorAll(selector));
const root=$('studio'), canvas=$('wave'), plot=canvas.getContext('2d');
const colors={r:'#c7d8e8',a:'#82bcff',s:'#64dfc7'};
const labels={r:'參考音',a:'加法合成',s:'減法合成'};
const params={a:8,s:24}, bounds={a:[1,32],s:[2,64]}, sr=44100,len=sr*3;
const suffix=m=>m.toUpperCase();
const slider=m=>$('range'+suffix(m)), number=m=>$('num'+suffix(m));
const labelOf=(m,v)=>labels[m]+(m==='r'?'':m==='a'?' · K = '+v:' · P = '+v);
let clip=0, mode='a', cache, busy=false, seq=0, reference, frame, seed, noise64;
let worker, fallback, initialized=false, rendered=null, timer;
let context=null, voice=null, playing=false, start=0, cursor=0, raf=0;
const current=m=>m==='r'?reference:cache[m].get(params[m]);
const fmt=v=>v.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
function fail(message){
  $('warning').textContent=message;
  $('warning').hidden=false;
}
function bytes(encoded){
  const raw=atob(encoded), buf=new Uint8Array(raw.length);
  for(let i=0;i<raw.length;i++)buf[i]=raw.charCodeAt(i);
  return buf;
}
function referencePCM(){
  const src=document.querySelector('#clip-'+clip+' .tracks audio').getAttribute('src');
  const raw=bytes(src.slice(src.indexOf(',')+1));
  const dv=new DataView(raw.buffer);
  let off=12;
  while(off+8<=raw.length){
    const n=dv.getUint32(off+4,true);
    if(dv.getUint32(off,false)===0x64617461){
      if(n!==2*len)throw Error('參考音長度不符');
      return new Int16Array(raw.buffer,off+8,len).slice();
    }
    off+=8+n+(n%2);
  }
  throw Error('找不到內嵌音源');
}
function draw(result){
  if(!result)return;
  const rect=canvas.getBoundingClientRect(), ratio=Math.min(3,window.devicePixelRatio||1);
  const w=canvas.width=Math.max(1,Math.round(rect.width*ratio));
  const h=canvas.height=Math.max(1,Math.round(rect.height*ratio));
  const pcm=result.pcm;
  plot.fillStyle='rgba(194,221,250,.15)';
  for(let i=0;i<=6;i++)plot.fillRect(Math.min(w-1,Math.round(i*w/6)),0,1,h);
  plot.fillRect(0,Math.round(h/2),w,1);
  let peak=1;
  for(let i=0;i<pcm.length;i++)peak=Math.max(peak,Math.abs(pcm[i]));
  const scale=h*.475/peak;
  plot.fillStyle=colors[result.mode];
  for(let i=0;i<w;i++){
    let hi=0,lo=0;
    const end=Math.floor((i+1)*pcm.length/w);
    for(let j=Math.floor(i*pcm.length/w);j<end;j++){
      if(pcm[j]>hi)hi=pcm[j];else if(pcm[j]<lo)lo=pcm[j];
    }
    plot.fillRect(i,h/2-hi*scale,1,Math.max(1,(hi-lo)*scale));
  }
}
function position(){
  if(!voice||!context)return cursor;
  const p=Math.max(0,context.currentTime-start);
  return $('loop').checked?p%3:Math.min(3,p);
}
function progress(t){
  $('marker').style.left=Math.min(99.76,t*100/3)+'%';
  $('clock').textContent=t.toFixed(2)+' / 3.00 s';
  $('seek').value=Math.round(t*1000);
  $('seek').setAttribute('aria-valuetext',t.toFixed(2)+' 秒');
}
function tick(){
  cancelAnimationFrame(raf);
  progress(position());
  if(playing)raf=requestAnimationFrame(tick);
}
function retire(){
  if(!voice)return;
  const old=voice; voice=null;
  old.node.onended=null;
  const now=context.currentTime;
  const par=old.gain.gain;
  if(par.cancelAndHoldAtTime)par.cancelAndHoldAtTime(now);
  else {par.cancelScheduledValues(now);par.setValueAtTime(par.value,now);}
  par.linearRampToValueAtTime(0,now+.015);
  old.node.stop(now+.018);
}
function switchSound(result,at=position()){
  if(!context||!playing||!result)return;
  const source=context.createBufferSource(), gain=context.createGain();
  const buffer=context.createBuffer(1,len,sr);
  const pcm=result.pcm,samples=buffer.getChannelData(0);
  for(let i=0;i<len;i++)samples[i]=pcm[i]/32768;
  source.buffer=buffer;source.loop=$('loop').checked;
  source.connect(gain);gain.connect(context.destination);
  retire();
  cursor=at>=3?0:at;
  const now=context.currentTime;
  start=now-cursor;
  gain.gain.setValueAtTime(0,now);
  gain.gain.linearRampToValueAtTime(1,now+.015);
  voice={node:source,gain,result};
  source.onended=()=>{
    if(voice?.node!==source)return;
    voice=null;playing=false;cursor=0;updatePlay();tick();
  };
  source.start(now,cursor);
  tick();
}
function updatePlay(){
  const word=playing?'暫停':'播放';
  $('play').querySelector('span').textContent=word;
  $('play').querySelector('path').setAttribute('d',playing?'M4 3H8V17H4Z M12 3H16V17H12Z':'M5 2L18 10L5 18Z');
}
function pause(){
  cursor=position();playing=false;retire();updatePlay();tick();
}
function play(){
  try {
    const AC=window.AudioContext||window.webkitAudioContext;
    if(!context)context=new AC();
    if(context.state!=='running')context.resume().catch(()=>{pause();fail('瀏覽器暫停了音訊，請再按一次播放。');});
    all('audio').forEach(el=>el.pause());
    playing=true;updatePlay();
    const result=current(mode);
    if(result&&voice?.result!==result)switchSound(result);
    tick();
  }catch(e){pause();fail('此瀏覽器無法播放即時音訊，請改用新版瀏覽器或下載 WAV。');}
}
function details(){
  if(!$('liveDetails').open)return;
  const a=current('a'),s=current('s');
  $('frameInfo').textContent=frame===undefined?'準備音框…':
    '參考音主峰 '+fmt(reference.peak)+' Hz。以下取自去平均後 RMS 最高的第 '+(frame+1)+' 框，中心在 '+(frame*512/sr).toFixed(4)+' 秒。';
  $('liveAtitle').textContent='加法合成 · K = '+params.a+(a?'，此框用 '+a.details.length+' 條正弦波':'，合成中…');
  $('liveStitle').textContent='減法合成 · P = '+params.s+'，白噪聲種子 '+seed+(s?'，分母常數項為 1':'，合成中…');
  $('liveA').innerHTML=a?a.details.map((q,i)=>'<tr><td>'+(i+1)+'</td><td>'+fmt(q.hz)+'</td><td>'+q.amplitude.toFixed(6)+'</td><td>'+q.phase.toFixed(4)+'</td></tr>').join(''):'';
  $('liveS').innerHTML=s?s.details.map((v,i)=>'<div><dt>b<sub>'+(i+1)+'</sub></dt><dd>'+v.toFixed(7)+'</dd></div>').join(''):'';
}
function refresh(){
  const result=current(mode);
  all('[data-mode]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.mode===mode)));
  for(const m of ['a','s']){
    const r=current(m);
    $('lsd'+suffix(m)).textContent=r?r.lsd.toFixed(2)+' dB':'…';
    $('peak'+suffix(m)).textContent=r?fmt(r.peak)+' Hz':'…';
  }
  if(result&&rendered!==result){
    rendered=result;
    $('monitor').style.setProperty('--line',colors[result.mode]);
    draw(result);
    if(playing&&voice?.result!==result)switchSound(result);
  }
  $('now').textContent=result?labelOf(mode,params[mode]):(voice?labelOf(voice.result.mode,voice.result.value)+' · 更新中':'準備'+labels[mode]+'…');
  const ok=!!current('a')&&!!current('s');
  $('status').textContent=ok?'合成完成 · 3 秒':'正在合成'+(!current('a')?'加法':'減法')+'版本…';
  $('download').disabled=!result;$('sequence').disabled=!ok;
  details();
}
function engineFailure(err){
  busy=false;
  pause();
  $('status').textContent='無法合成';
  fail('即時合成未能完成，請重新選擇錄音，或使用下方的預設試聽。');
  console.error(err);
}
function receive(msg){
  busy=false;
  if(msg.error){engineFailure(msg.error);return;}
  if(msg.init){
    initialized=true;frame=msg.frame;reference.peak=msg.peak;
  }else{
    const c=cache[msg.mode];
    c.set(msg.value,msg);
    if(c.size>10)for(const key of c.keys()){
      if(key!==params[msg.mode]){c.delete(key);break;}
    }
  }
  refresh();pump();
}
function post(msg){
  busy=true;
  if(worker){
    worker.postMessage(msg,msg.init?[msg.input.buffer,msg.noise.buffer]:[]);
  }else{
    const n=seq;
    setTimeout(()=>{if(n===seq)try{ receive(fallback(msg)); }catch(e){engineFailure(e);}},4);
  }
}
function pump(){
  if(busy||!initialized)return;
  const next=(mode==='s'?['s','a']:['a','s']).find(m=>!current(m));
  if(next)post({mode:next,value:params[next]});
}
function makeInline(){
  if(worker)worker.terminate(); worker=null;
  fallback=createEngine();initialized=false;
  initModel();
}
function initModel(){
  const raw=bytes(noise64);
  post({init:true,input:reference.pcm.slice(),noise:new Float64Array(raw.buffer)});
}
function choose(id){
  if(id===clip&&initialized&&!$('warning').textContent)return;
  seq++;const n=seq;
  clip=id;cursor=0;frame=undefined;
  if(worker)worker.terminate();
  worker=null;busy=false;initialized=false;rendered=null;fallback=null;
  clearTimeout(timer);retire();tick();
  $('warning').hidden=true;$('warning').textContent='';
  all('[data-clip]').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.clip===id)));
  const card=$('clip-'+id);
  $('sourceID').textContent=card.querySelector('small').textContent;
  const tag=$('excitation-'+id);
  seed=tag.dataset.seed;noise64=tag.textContent.trim();
  reference={mode:'r',pcm:referencePCM()}; cache={a:new Map(),s:new Map()};
  draw(reference);refresh();
  try{
    const code='const run=('+createEngine.toString()+')();onmessage=function(e){try{const v=run(e.data);postMessage(v,v.pcm?[v.pcm.buffer]:[])}catch(err){postMessage({error:String(err)})}}';
    const url=URL.createObjectURL(new Blob([code],{type:'text/javascript'}));
    try {worker=new Worker(url);}finally {URL.revokeObjectURL(url);}
    worker.onmessage=e=>{if(seq===n&&worker)receive(e.data);};
    worker.onerror=e=>{if(seq===n){e.preventDefault();makeInline();}};
  }catch(e){makeInline();return;}
  initModel();
}
function adjust(m,val){
  if(!Number.isFinite(val))val=params[m];
  const [lo,hi]=bounds[m];
  params[m]=Math.min(hi,Math.max(lo,Math.round(val)));
  slider(m).value=params[m];number(m).value=params[m];
  mode=m;
  refresh();clearTimeout(timer);timer=setTimeout(pump,26);
}
function save(compare){
  const list=compare?[reference,current('a'),current('s')]:[current(mode)];
  if(list.some(r=>!r))return;
  const sampleCount=compare?10*sr:len;
  const wav=new ArrayBuffer(44+sampleCount*2),dv=new DataView(wav);
  const put=(n,str)=>{for(let j=0;j<str.length;j++)dv.setUint8(n+j,str.charCodeAt(j));};
  put(0,'RIFF');dv.setUint32(4,wav.byteLength-8,true);put(8,'WAVEfmt ');
  dv.setUint32(16,16,true);dv.setUint16(20,1,true);dv.setUint16(22,1,true);
  dv.setUint32(24,sr,true);dv.setUint32(28,sr*2,true);dv.setUint16(32,2,true);dv.setUint16(34,16,true);
  put(36,'data');dv.setUint32(40,sampleCount*2,true);
  const body=new Int16Array(wav,44);
  list.forEach((r,i)=>body.set(r.pcm,i*3.5*sr));
  // Reuse the original credits as a RIFF LIST/INFO chunk, updating its title.
  const base=document.querySelectorAll('#clip-'+clip+' .tracks audio')[compare?0:{r:0,a:1,s:2}[mode]];
  const raw=bytes(base.getAttribute('src').split(',')[1]);
  const meta=raw.slice(44+len*2);
  const title=compare?'Compare_K'+params.a+'_P'+params.s:mode==='r'?'Reference':mode==='a'?'Additive_K'+params.a:'Subtractive_P'+params.s;
  const file='ASAS_Cricket_'+['','4.5kHz','5kHz','Field','2.35kHz'][clip]+'_'+title+'.wav';
  const blocks=[wav];
  if(String.fromCharCode(...meta.subarray(0,4))==='LIST'){
    const unpack=new DataView(meta.buffer,meta.byteOffset,meta.byteLength);
    const listChunk=new Uint8Array(12);listChunk.set(meta.subarray(0,12));
    const parts=[listChunk];
    for(let off=12;off+8<=meta.length;){
      const name=String.fromCharCode(...meta.subarray(off,off+4)), l=unpack.getUint32(off+4,true), end=off+8+l+(l%2);
      if(end>meta.length)break;
      if(name==='INAM'||name==='ICMT'){
        const old=new TextDecoder().decode(meta.subarray(off+8,off+8+l-1));
        const txt=(name==='INAM'?file:old.slice(0,old.lastIndexOf('|')+1)+' '+title)+'\0';
        const bytesText=new TextEncoder().encode(txt);
        const chunk=new Uint8Array(8+bytesText.length+(bytesText.length%2));
        chunk.set(meta.subarray(off,off+4));new DataView(chunk.buffer).setUint32(4,bytesText.length,true);chunk.set(bytesText,8);parts.push(chunk);
      }else parts.push(meta.slice(off,end));
      off=end;
    }
    const size=parts.reduce((n,p)=>n+p.length,0);
    new DataView(listChunk.buffer).setUint32(4,size-8,true);
    dv.setUint32(4,wav.byteLength-8+size,true);blocks.push(...parts);
  }
  const url=URL.createObjectURL(new Blob(blocks,{type:'audio/wav'}));
  const a=document.createElement('a');a.href=url;a.download=file;document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
$('play').onclick=()=>playing?pause():play();
$('seek').oninput=e=>{cursor=+e.target.value/1000;if(voice)switchSound(voice.result,cursor);tick();};
$('loop').onchange=()=>{if(voice){const t=(context.currentTime-start)%3;switchSound(voice.result,t);}};
$('liveDetails').ontoggle=details;
$('download').onclick=()=>save(false);$('sequence').onclick=()=>save(true);
$('reset').onclick=()=>{
  for(const m of ['a','s']){
    params[m]=m==='a'?8:24;
    number(m).value=slider(m).value=params[m];
  }
  clearTimeout(timer);refresh();pump();
};
for(const m of ['a','s']){
  slider(m).oninput=e=>adjust(m,+e.target.value);
  const field=number(m);
  field.oninput=()=>{if(field.value!==''&&field.validity.valid)adjust(m,field.valueAsNumber);};
  field.onchange=()=>adjust(m,field.value===''?params[m]:field.valueAsNumber);
  field.onkeydown=e=>{if(e.key==='Enter')field.blur();};
}
all('[data-clip]').forEach(b=>b.onclick=()=>choose(+b.dataset.clip));
all('[data-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;refresh();pump();play();});
document.addEventListener('play',e=>{if(e.target.tagName==='AUDIO')pause();},true);
window.addEventListener('resize',()=>draw(rendered||reference));
window.addEventListener('pagehide',()=>pause());
root.hidden=false;
try{choose(1);}catch(e){engineFailure(e);}
})();
