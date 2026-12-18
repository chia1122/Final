const host=document.getElementById('studio');
const root=host.attachShadow({mode:'open'});
root.append(document.getElementById('studio-ui').content.cloneNode(true));
const $=id=>root.getElementById(id), all=s=>[...root.querySelectorAll(s)];
const data=JSON.parse(document.getElementById('studio-data').textContent);
const SR=44100, base={mode:'O',kind:'free',exc:'noise',k:10,p:24,residual:false,mix:50};
const presets={
 A1:{mode:'A',kind:'free',k:5},A2:{mode:'A',kind:'free',k:10},
 A3:{mode:'A',kind:'harm',k:5},A4:{mode:'A',kind:'harm',k:10},
 S1:{mode:'S',exc:'noise',p:24},S2:{mode:'S',exc:'pulse',p:24},
 H1:{mode:'H',kind:'harm',k:10,p:24,exc:'noise',residual:true,mix:50}
};
const state={...base,id:0,loop:true};
let x,ref,pcm,starts,seconds,refSpectrum,rawSpectrum,limited=false,rendered='',parts=null;
let worker,local,engineIndex=-1,busy=null,queued=null,mixFrame=0,drawFrame=0,showSpectrum=false;
let audio,bus,voice,elapsed=0,playing=false,anim,ready=false;
let dark=!!window.matchMedia?.('(prefers-color-scheme:dark)').matches;
const energy=y=>{let e=0;for(let j=0;j<y.length;j++)e+=y[j]*y[j];return e};
const isPreset=p=>Object.keys(p).every(k=>p[k]===state[k]);
const selected=()=>Object.keys(presets).find(key=>isPreset(presets[key]))||'';
function setPressed(node,on){node.setAttribute('aria-pressed',String(!!on))}
function name(){
 const a=(state.kind==='free'?'自由選峰 ':'時變諧波 ')+state.k+' 條';
 const s=(state.exc==='noise'?'白噪音':'週期脈衝')+' · LPC '+state.p+' 階';
 const h=(state.residual?'殘差混合':'直接混合')+' · '+(100-state.mix)+' : '+state.mix;
 return (selected()?selected()+'　':'')+({O:'原始錄音',A:a,S:s,H:h})[state.mode];
}
function failure(err){
 console.error(err);queued=null;busy=null;playing=false;stopVoice();markReady(false);
 $('error').hidden=false;$('error').textContent='目前無法播放。請重設參數，或將 HTML 下載到電腦後用 Chrome 或 Edge 開啟。';
 $('pending').textContent='';syncPlay()
}
function key(){
 const {id,mode,kind,k,exc,p,residual}=state;
 return id+mode+(mode==='A'||mode==='H'?kind+k:'')+
     (mode==='S'||mode==='H'?exc+p:'')+(mode==='H'&&residual?'r':'');
}
function refresh(){
 const {mode,kind,k,p,exc,residual,mix}=state;
 $('desk').dataset.mode=mode;
 $('k').max=kind==='free'?32:10;
 $('kmax').textContent=$('k').max+' 條';
 for(const k of ['k','p','mix']){
   const el=$(k); el.value=state[k];
   el.style.setProperty('--pos',((+el.value-el.min)/(el.max-el.min)*100)+'%');
 }
 $('kval').textContent=k;$('pval').textContent=p;$('mval').textContent=(100-mix)+' : '+mix;
 $('left-label').textContent='加法 '+(100-mix)+'%';
 $('right-label').textContent=(residual?'濾波殘差 ':'減法 ')+mix+'%';
 $('mix').setAttribute('aria-valuetext',$('left-label').textContent+'，'+$('right-label').textContent);
 $('k').setAttribute('aria-valuetext',k+' 條正弦波');
 $('p').setAttribute('aria-valuetext',p+' 階');
 all('[data-step]').forEach(b=>{const el=$(b.dataset.for);b.disabled=+b.dataset.step<0?+el.value<=+el.min:+el.value>=+el.max});
 all('button[data-mode]').forEach(b=>setPressed(b,b.dataset.mode===mode));
 all('button[data-kind]').forEach(b=>setPressed(b,b.dataset.kind===kind));
 all('button[data-exc]').forEach(b=>setPressed(b,b.dataset.exc===exc));
 all('button[data-mix]').forEach(b=>setPressed(b,b.dataset.mix===(residual?'resid':'direct')));
 all('[data-set]').forEach(b=>setPressed(b,isPreset(presets[b.dataset.set])));
 $('adesc').textContent=kind==='free'?'每個音框選出最強的 '+k+' 個頻譜峰，重新估計振幅與相位。':'以每框估計的基頻和整數倍頻率重建，這段的基頻追蹤率為 '+data.items[state.id].acf+'%。';
 $('sdesc').textContent='用'+(exc==='noise'?'固定的白噪音':'跟隨基頻的脈衝列')+'激勵 '+p+' 階濾波器。階數提高時可描述更細的頻譜變化。';
 $('hdesc').textContent=residual?'以原音減去加法結果，用 LPC 重建剩餘聲音。50 : 50 為兩路等增益。':'把目前的加法與減法調到相同 RMS 後混合。往左增加加法，往右增加減法。';
 $('track').textContent=name();
 $('guidetext').textContent=mode==='H'?'混合試聽中，調整加法和減法參數也會更新混合聲。按「原音」可在同一位置比較。':'可先選第 2 組，按 H1，再左右拖動混合比例，聽聽叫聲的音高和粗糙度如何改變。';
 $('error').hidden=true;
}
function markReady(ok){
 ready=ok;$('download').disabled=!ok;
 $('pending').textContent=ok?(limited?'已限制峰值':''):'合成中…';
 $('desk').dataset.ready=ok?'yes':'no';
 $('desk').dataset.rendered=ok?key()+'_'+state.mix:'';
}
function normalize(y){
 const out=new Float32Array(y.length);
 let en=0,peak=0;
 for(let j=0;j<y.length;j++){const s=y[j];en+=s*s;peak=Math.max(peak,Math.abs(s))}
 if(!(en>0&&Number.isFinite(en)))throw Error('Signal has no energy');
 const rms=Math.sqrt(y.length/en)*.095,gain=Math.min(rms,.92/peak);
 limited=gain<rms;
 for(let j=0;j<y.length;j++)out[j]=y[j]*gain;
 const l=88;
 for(let j=0;j<l;j++){
  const f=.5-.5*Math.cos(Math.PI*j/l);
  out[j]*=f;out[out.length-1-j]*=f;
 }
 return out;
}
function mixNow(){
 mixFrame=0;
 if(rendered!==key()||!parts)return;
 try{
  const {one,two,match}=parts;
  if(!two||state.mix===0)pcm=normalize(one);
  else if(state.mix===100)pcm=normalize(two);
  else{
    const y=new Float64Array(one.length),t=state.mix/100,sa=1-t,sb=t*(state.residual?1:match);
    for(let i=0;i<y.length;i++)y[i]=sa*one[i]+sb*two[i];
    pcm=normalize(y);
  }
  rawSpectrum=null; markReady(true);
  if(playing)replaceVoice(position());
  drawSoon();syncPlay();
 }catch(err){failure(err)}
}
function handle(result){
 const req=busy;busy=null;
 if(!req)return;
 if(req.key===key()){
   queued=null;
   if(result.error){failure(result.error);return}
   parts=result;
   if(parts.two)parts.match=Math.sqrt(energy(parts.one)/energy(parts.two));
   rendered=req.key;
   mixNow();
 }
 pump();
}
function fallback(){
 if(worker)worker.terminate();
 worker=null;local=createLiveEngine();engineIndex=-1;
 if(busy&&!queued&&busy.key===key())queued=busy;
 busy=null;pump();
}
function launch(){
 let url;
 try{
   const src='const engine=('+createLiveEngine.toString()+')();'+
    'onmessage=({data:q})=>{try{if(q.setup)engine.init(q.setup);const r=engine.render(q.spec);'+
    'postMessage(r)}catch(err){postMessage({error:String(err)})}};';
   url=URL.createObjectURL(new Blob([src],{type:'application/javascript'}));
   worker=new Worker(url);
   worker.onmessage=ev=>handle(ev.data);
   worker.onerror=e=>{e.preventDefault();fallback()};
 }catch(_){fallback()}
 finally{if(url)URL.revokeObjectURL(url)}
}
function pump(){
 if(busy||!queued)return;
 busy=queued;queued=null;
 const id=busy.spec.id,item=data.items[id];
 const setup=engineIndex===id?null:{id,item,pcm:data.raw[item.file].pcm};
 engineIndex=id;
 const spec=busy.spec;
 if(worker)worker.postMessage({setup,spec});
 else setTimeout(()=>{try{if(setup)local.init(setup);handle(local.render(spec))}catch(e){handle({error:String(e)})}},0);
}
function request(){
 refresh();
 const want=key();
 if(mixFrame){cancelAnimationFrame(mixFrame);mixFrame=0}
 if(state.mode==='O'){
  queued=null;pcm=ref;rawSpectrum=null;limited=refLimited;
  markReady(true);if(playing)replaceVoice(position());drawSoon();syncPlay();return;
 }
 markReady(false);
 if(want===rendered&&parts){queued=null;mixFrame=requestAnimationFrame(mixNow);return}
 queued=busy?.key===want?null:{key:want,spec:{...state}};
 pump();
}
function bytes(s){
 const t=atob(s),arr=new Uint8Array(t.length);
 for(let i=0;i<arr.length;i++)arr[i]=t.charCodeAt(i);
 return arr.buffer
}
let refLimited=false;
function choose(i){
 stopVoice();elapsed=0;
 state.id=i;rendered='';parts=null;
 const item=data.items[i];
 x=Float64Array.from(new Int16Array(bytes(data.raw[item.file].pcm),item.start*2,item.size),v=>v/32768);
 const info=new Float32Array(bytes(item.data));
 starts=Uint32Array.from({length:info.length/34},(_,j)=>info[j*34]);
 seconds=x.length/SR;ref=normalize(x);refLimited=limited;pcm=ref;refSpectrum=rawSpectrum=null;
 $('file').textContent=item.file;
 $('info').textContent='M90 '+item.m90+'　·　基頻追蹤 '+item.acf+'%';
 $('timeline').max=seconds;
 $('duration').textContent=seconds.toFixed(2);
 tick();request();drawSoon()
}
function syncPlay(){
 $('play-icon').hidden=playing;$('pause-icon').hidden=!playing;
 $('play-icon').toggleAttribute('hidden',playing);$('pause-icon').toggleAttribute('hidden',!playing);
 $('play').setAttribute('aria-label',playing?'暫停':'播放');
 $('desk').classList.toggle('playing',playing);
 setPressed($('loop'),state.loop);
 if(playing&&!anim)anim=requestAnimationFrame(animate);
 tick()
}
function position(){
 if(!voice)return elapsed;
 const p=voice.start+Math.max(0,audio.currentTime-voice.when);
 return voice.loop?p%seconds:Math.min(seconds,p);
}
function tick(){
 const p=position(),percent=(100*p/seconds)+'%';
 $('timeline').value=p;$('position').textContent=p.toFixed(2);
 $('curtain').style.width=percent;$('needle').style.left=percent;
}
function animate(){
 anim=0;tick();if(playing)anim=requestAnimationFrame(animate)
}
function ensureAudio(){
 if(!audio){
   const Audio=window.AudioContext||window.webkitAudioContext;
   audio=new Audio();bus=audio.createGain();bus.gain.value=+$('vol').value/100;bus.connect(audio.destination);
 }
 if(audio.state!=='running')audio.resume().catch(failure);
}
function stopVoice(){
 if(!voice)return;
 const prev=voice;voice=null;
 prev.node.onended=null;
 const now=audio.currentTime, g=prev.gain.gain;
 if(g.cancelAndHoldAtTime)g.cancelAndHoldAtTime(now);
 else{const old=g.value;g.cancelScheduledValues(now);g.setValueAtTime(old,now)}
 g.linearRampToValueAtTime(0,now+.012);
 prev.node.stop(now+.015);
}
function replaceVoice(pos){
 const buf=audio.createBuffer(1,pcm.length,SR);
 buf.getChannelData(0).set(pcm);
 const node=audio.createBufferSource(),gain=audio.createGain();
 node.buffer=buf;node.loop=state.loop;node.connect(gain);gain.connect(bus);
 // Keep the same clock position through source and parameter changes.
 stopVoice();
 const when=audio.currentTime,start=pos>=seconds?0:Math.max(0,pos);
 gain.gain.setValueAtTime(0,when);gain.gain.linearRampToValueAtTime(1,when+.012);
 voice={node,gain,when,start,loop:state.loop};
 node.onended=()=>{if(voice?.node===node){voice=null;playing=false;elapsed=0;syncPlay()}};
 node.start(when,start);
}
function pause(){
 elapsed=position();stopVoice();playing=false;syncPlay()
}
function toggle(){
 if(playing){pause();return}
 try{
   ensureAudio();playing=true;
   if(ready)replaceVoice(elapsed);else request();
   syncPlay();
 }catch(e){failure(e)}
}
function audition(mode){
 try{ensureAudio();state.mode=mode;playing=true;request();syncPlay()}catch(err){failure(err)}
}
function seek(sec){
 elapsed=sec>=seconds?0:sec;
 if(playing&&voice)replaceVoice(elapsed);
 tick()
}
function updatePart(mode){
 if(state.mode!=='H'||mode==='H')state.mode=mode;
 request();
}
function setKnob(id,value){
 const el=$(id);
 state[id]=Math.max(+el.min,Math.min(+el.max,Math.round(+value)));
 updatePart({k:'A',p:'S',mix:'H'}[id]);
}
function save(){
 if(!ready)return;
 const buffer=new ArrayBuffer(44+2*pcm.length),v=new DataView(buffer);
 function str(at,s){for(let j=0;j<s.length;j++)v.setUint8(at+j,s.charCodeAt(j))}
 str(0,'RIFF');str(8,'WAVEfmt ');str(36,'data');
 for(const [i,n] of [[4,buffer.byteLength-8],[16,16],[24,SR],[28,SR*2],[40,pcm.length*2]])v.setUint32(i,n,true);
 for(const [i,n] of [[20,1],[22,1],[32,2],[34,16]])v.setUint16(i,n,true);
 for(let j=0;j<pcm.length;j++)v.setInt16(44+2*j,Math.round(pcm[j]*32767),true);
 const {id,mode,k,p,mix,kind,exc,residual}=state;
 const a=kind+'K'+k, b=exc+'LPC'+p;
 const tag={O:'Original',A:'Add_'+a,S:'Sub_'+b,H:'Hybrid_'+(residual?'resid_':'direct_')+a+'_'+b+'_A'+(100-mix)+'_B'+mix}[mode];
 const anchor=document.createElement('a');
 anchor.download='ASAS_'+data.items[id].file.slice(0,-4)+'_set'+(id+1)+'_'+tag+'.wav';
 const url=URL.createObjectURL(new Blob([buffer],{type:'audio/wav'}));
 anchor.href=url;document.body.append(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),30000)
}
function drawSoon(){
 if(!drawFrame)drawFrame=requestAnimationFrame(()=>{drawFrame=0;draw()})
}
function draw(){
 const canvas=$('plot'),w=canvas.clientWidth,h=canvas.clientHeight;
 if(!w||!h||!pcm)return;
 const ratio=Math.max(1,Math.min(3,devicePixelRatio||1));
 canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
 const ctx=canvas.getContext('2d');
 ctx.scale(ratio,ratio);
 const color=getComputedStyle($('desk').querySelector('.console')).getPropertyValue('--accent').trim();
 ctx.lineWidth=1;ctx.strokeStyle='#375064';ctx.globalAlpha=.52;
 for(let i=0;i<=10;i++){
  const x=w*i/10;ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,h);ctx.stroke();
 }
 for(let i=1;i<4;i++){
  ctx.beginPath();ctx.moveTo(0,h*i/4);ctx.lineTo(w,h*i/4);ctx.stroke()
 }
 ctx.globalAlpha=1;
 const labels=[];
 if(!showSpectrum){
   const bars=(samples,c,alpha)=>{
     ctx.globalAlpha=alpha;ctx.fillStyle=c;
     const pitch=w>700?2.8:2.1,columns=Math.round(w/pitch);
     for(let j=0;j<columns;j++){
       const i0=Math.floor(j*samples.length/columns),i1=Math.floor((j+1)*samples.length/columns);
       let min=0,max=0;
       for(let i=i0;i<i1;i++){min=Math.min(min,samples[i]);max=Math.max(max,samples[i])}
       const top=(h/2-2)*Math.sqrt(max),bot=(h/2-2)*Math.sqrt(-min);
       ctx.fillRect(j*w/columns,h/2-top-.65,Math.max(1,w/columns-.85),top+bot+1.3);
     }
   };
   if(state.mode!=='O')bars(ref,'#e6ecfa',.23);
   bars(pcm,color,.96);
   for(let i=0;i<=10;i++)labels.push((seconds*i/10).toFixed(seconds<1?3:2)+(i===10?' s':''));
 }else{
   refSpectrum ||= crowSpectrum(ref,starts);
   rawSpectrum ||= state.mode==='O'?refSpectrum:crowSpectrum(pcm,starts);
   const last=Math.floor(10000*2048/SR),top=Math.max(...refSpectrum.slice(0,last+1),...rawSpectrum.slice(0,last+1));
   const trace=(spec,stroke,width)=>{
    ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.beginPath();
    for(let i=0;i<=last;i++){
      const px=w*i/last,py=2+(h-4)*Math.min(1,-10*Math.log10(Math.max(1e-8,spec[i]/top))/75);
      if(i===0)ctx.moveTo(px,py);else ctx.lineTo(px,py);
    }ctx.stroke()
   };
   if(state.mode!=='O')trace(refSpectrum,'#8e9fab',1.2);
   trace(rawSpectrum,color,1.7);
   ctx.fillStyle='#ccdae5';ctx.font='11px Segoe UI, sans-serif';ctx.textAlign='right';
   ctx.fillText('0 dB',w-3,12);ctx.fillText('−75 dB',w-3,h-3);
   for(let i=0;i<=10;i++)labels.push(i+(i===10?' kHz':''));
 }
 $('ticks').replaceChildren(...labels.map(label=>{const n=document.createElement('span');n.textContent=label;return n}));
 tick();
}
function setView(freq){
 showSpectrum=freq;setPressed($('wave'),!freq);setPressed($('spectrum'),freq);
 for(const id of ['timeline','needle','curtain'])$(id).hidden=freq;
 $('chart').title=freq?'平均功率頻譜，灰線為原音，色線為目前版本':'點選或拖曳波形可跳到指定位置';
 drawSoon();
}
function theme(){
 $('desk').classList.toggle('dark',dark);
 $('theme').title=dark?'切換為淺色':'切換為深色';
 $('theme').setAttribute('aria-label',$('theme').title);
 $('theme').innerHTML=dark?'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/></svg>':'<svg viewBox="0 0 24 24"><path d="M20.4 14.5A9.1 9.1 0 0 1 9.5 3.6a8.8 8.8 0 1 0 10.9 10.9Z"/></svg>';
}
function paper(target){
 const section=document.getElementById('paper');
 if(!section)return;
 if(target){
   pause();host.hidden=true;section.hidden=false;
   requestAnimationFrame(()=>{const dest=document.getElementById(target); if(dest)window.scrollTo(0,Math.max(0,dest.getBoundingClientRect().top+scrollY-62))})
 }else{
   document.querySelectorAll('audio').forEach(el=>el.pause());section.hidden=true;host.hidden=false;
   window.scrollTo(0,0);drawSoon();
 }
}
function connect(){
 for(const [i,item] of data.items.entries()){
  const time=item.a===0&&item.b===5?'5 秒':item.a.toFixed(2)+'–'+item.b.toFixed(2)+' 秒';
  $('clip').add(new Option(String(i+1).padStart(2,'0')+'　'+item.label+'　·　'+time,String(i)));
 }
 $('clip').onchange=e=>choose(+e.target.value);
 $('play').onclick=toggle;
 $('home').onclick=()=>seek(0);
 $('timeline').oninput=e=>seek(+e.target.value);
 $('loop').onclick=()=>{
    state.loop=!state.loop;
    if(voice){const at=position();replaceVoice(at)}
    syncPlay()
 };
 $('vol').oninput=()=>{if(bus)bus.gain.setTargetAtTime(+$('vol').value/100,audio.currentTime,.01)};
 $('download').onclick=save;
 $('reset').onclick=()=>{const old=state.mode;Object.assign(state,base);state.mode=old;request()};
 $('theme').onclick=()=>{dark=!dark;theme()};
 $('spectrum').onclick=()=>setView(true);$('wave').onclick=()=>setView(false);
 all('button[data-mode]').forEach(b=>b.onclick=()=>audition(b.dataset.mode));
 all('button[data-kind]').forEach(b=>b.onclick=()=>{
  state.kind=b.dataset.kind;if(state.kind==='harm')state.k=Math.min(10,state.k);updatePart('A')
 });
 all('button[data-exc]').forEach(b=>b.onclick=()=>{state.exc=b.dataset.exc;updatePart('S')});
 all('button[data-mix]').forEach(b=>b.onclick=()=>{state.residual=b.dataset.mix==='resid';updatePart('H')});
 all('[data-step]').forEach(b=>b.onclick=()=>setKnob(b.dataset.for,state[b.dataset.for]+Number(b.dataset.step)));
 for(const id of ['k','p','mix'])$(id).oninput=e=>setKnob(id,e.target.value);
 all('[data-set]').forEach(b=>b.onclick=()=>{Object.assign(state,presets[b.dataset.set]);audition(state.mode)});
 $('report').onclick=()=>paper('top');$('blind').onclick=()=>paper('lab');
 const back=document.getElementById('return-studio');
 if(back)back.onclick=()=>paper(null);
 document.addEventListener('keydown',e=>{
  if(host.hidden||e.repeat||e.altKey||e.ctrlKey||e.metaKey||e.code!=='Space')return;
  if(['BUTTON','SELECT','SUMMARY','A'].includes(e.composedPath()[0]?.tagName))return;
  e.preventDefault();toggle()
 });
 document.addEventListener('play',e=>{if(playing&&e.target.tagName==='AUDIO')pause()},true);
 if(window.ResizeObserver)new ResizeObserver(drawSoon).observe($('chart'));
 window.addEventListener('resize',drawSoon);
 window.addEventListener('pagehide',pause);
 launch();theme();setView(false);choose(0);syncPlay();
 if(location.hash==='#lab')paper('lab')
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',connect,{once:true});
else connect();

