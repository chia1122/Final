(() => {
  'use strict';
  const Audio = window.AudioContext || window.webkitAudioContext;
  if (!Audio) return;
  const sr = 44100, level = 10**(-4/20), referenceValues = {B:5,C:24};
  const names = {A:'A 原音', B:'B 加法', C:'C 減法'};
  const catalog = new Map(), pending = new Map(), init = [];
  let context, active, worker, local, busy, frameRequest;
  const bytes = b64 => {
    const text = atob(b64);
    const out = new Uint8Array(text.length);
    for (let i=0; i<text.length; i++) out[i]=text.charCodeAt(i);
    return out.buffer;
  };
  function getAudio(node) {
    const raw = bytes(node.getAttribute('src').split(',')[1]);
    const view = new DataView(raw);
    if (raw.byteLength !== 441044 || view.getUint32(24,true)!==sr ||
        view.getUint16(22,true)!==1 || view.getUint16(34,true)!==16) throw Error('WAV 格式不符');
    return Float32Array.from(new Int16Array(raw,44),n => n/32768*level);
  }
  function download(b) {
    const x = b.sounds[b.mode], data = new ArrayBuffer(44 + x.length*2);
    const v = new DataView(data);
    const tag = (i,s) => {for (let j=0;j<s.length;j++) v.setUint8(i+j,s.charCodeAt(j));};
    tag(0,'RIFF');tag(8,'WAVEfmt ');tag(36,'data');
    for (const [i,n] of [[4,data.byteLength-8],[16,16],[24,sr],[28,sr*2],[40,x.length*2]]) v.setUint32(i,n,true);
    for (const [i,n] of [[20,1],[22,1],[32,2],[34,16]]) v.setUint16(i,n,true);
    for (let i=0;i<x.length;i++) v.setInt16(44+i*2,Math.round(x[i]*32768),true);
    const url = URL.createObjectURL(new Blob([data],{type:'audio/wav'}));
    const a=document.createElement('a');
    a.href=url;
    const suffix = b.mode==='A'?'original':(b.mode==='B'?'additive_K':'subtractive_LPC')+b.done[b.mode];
    a.download='ASAS_'+b.id+'_'+suffix+'.wav';
    document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }

  // Coalesce slider events while the previous calculation finishes. No
  // stale result may overwrite a newer choice, even after pressing reset.
  function dispatch() {
    if (busy || !pending.size) return;
    const key=pending.keys().next().value;
    busy=pending.get(key);
    pending.delete(key);
    if (worker) worker.postMessage(busy);
    else setTimeout(()=>{
      try { receive(local(busy)); }
      catch(e) { failed(e); }
    },0);
  }
  function receive(result) {
    busy=null;
    const {id,mode,value,samples}=result, b=catalog.get(id);
    if (b.want[mode]===value && b.done[mode]!==value) {
      b.sounds[mode]=samples;
      b.done[mode]=value;
      if (b.mode===mode) {
        if (b.voice) startVoice(b,position(b));
        draw(b);
      }
      status(b);
    }
    dispatch();
  }
  function failed(error) {
    console.error(error);
    if (busy) {
      const {id,mode,value}=busy, b=catalog.get(id);
      busy=null;
      if (b.want[mode]===value) {
        b.want[mode]=b.done[mode];
        updateParam(b,mode);
        status(b);
        b.status.textContent='合成失敗，已保留上個設定';
      }
    }
    dispatch();
  }
  function startLocal() {
    if (worker) worker.terminate();
    worker=null;
    local=createSynth();
    init.forEach(item=>local(item));
    if (busy) {
      const key=busy.id+busy.mode;
      if (!pending.has(key)) pending.set(key,busy);
      busy=null;
    }
    dispatch();
  }
  function startEngine() {
    let url;
    try {
      const src='const render=('+createSynth.toString()+')();'+
        'onmessage=({data})=>{const out=render(data); if(out)postMessage(out,[out.samples.buffer]);};';
      url=URL.createObjectURL(new Blob([src],{type:'application/javascript'}));
      worker=new Worker(url);
      worker.onmessage=e=>receive(e.data);
      worker.onerror=e=>{e.preventDefault();startLocal();};
      init.forEach(item=>worker.postMessage(item));
    } catch(e) { startLocal(); }
    finally { if (url) URL.revokeObjectURL(url); }
  }
  function updateParam(b,mode) {
    const node=b.params[mode],input=node.querySelector('input'),val=b.want[mode];
    input.value=val;
    node.querySelector('output').textContent=val+(mode==='B'?' 個':' 階');
    input.setAttribute('aria-valuetext',val+(mode==='B'?' 個正弦波':' 階'));
    node.querySelector('[data-step="-1"]').disabled=val===+input.min;
    node.querySelector('[data-step="1"]').disabled=val===+input.max;
  }
  function change(b,mode,value,focus=true) {
    b.want[mode]=value;
    updateParam(b,mode);
    pending.delete(b.id+mode);
    if (b.done[mode]!==value) {
      if (value===referenceValues[mode]) {
        b.done[mode]=value;
        b.sounds[mode]=b.base[mode];
        if (b.mode===mode && b.voice) startVoice(b,position(b));
      } else {
        pending.set(b.id+mode,{id:b.id,mode,value});
        dispatch();
      }
    }
    if (focus && !b.sequence) b.mode=mode;
    // Keep the previous sound until the first buffer for the new slider arrives.
    if (b.voice && b.voice.mode!==b.mode && b.done[b.mode]===b.want[b.mode])
      startVoice(b,position(b));
    draw(b);status(b);
  }
  function duration(b) {
    return b.loop.checked && !b.sequence ? b.loopEnd : 5;
  }
  function position(b) {
    if (!b.voice) return b.offset;
    const elapsed=Math.max(0,context.currentTime-b.voice.time)+b.voice.offset;
    return b.voice.loop ? elapsed%b.voice.duration : Math.min(elapsed,b.voice.duration);
  }
  function tick(b) {
    const d=duration(b), t=position(b);
    b.seek.value=t;
    b.timeline.style.setProperty('--played',(100*t/d).toFixed(3)+'%');
    b.clock.textContent=t.toFixed(2);
  }
  function animation() {
    frameRequest=null;
    if (active && active.voice) {
      tick(active);
      frameRequest=requestAnimationFrame(animation);
    }
  }
  function draw(b) {
    const canvas=b.canvas, c=canvas.getContext('2d');
    const w=canvas.width,h=canvas.height,d=duration(b),x=b.sounds[b.mode];
    c.clearRect(0,0,w,h);
    c.fillStyle=getComputedStyle(b.node.querySelector('h3')).color;
    const width=5;
    for (let pixel=0;pixel<w;pixel+=width) {
      const a=Math.floor(pixel/w*d*sr), end=Math.floor((pixel+width)/w*d*sr);
      let peak=0;
      for (let i=a;i<end;i++) peak=Math.max(peak,Math.abs(x[i]));
      const bar=Math.max(2,Math.sqrt(peak)*h);
      c.fillRect(pixel,(h-bar)/2,width-1,bar);
    }
    b.seek.max=d;
    b.total.textContent='/ '+d.toFixed(2)+' s';
    tick(b);
  }
  function status(b) {
    const running=!!b.voice, current=b.mode;
    const loading=b.done[current]!==b.want[current];
    const prefix=b.sequence?'連播':running?'播放中':b.offset>0?'已暫停':'已選';
    b.node.classList.toggle('playing',running);
    b.node.dataset.current=current;
    b.node.dataset.k=b.done.B;
    b.node.dataset.order=b.done.C;
    b.status.textContent=loading?'合成中 · '+names[current]:prefix+' · '+names[current];
    b.run.textContent=b.sequence?'停止連播':'依序播放 A → B → C';
    b.loop.disabled=b.sequence;
    b.save.disabled=loading;
    b.save.textContent='下載 '+current+' · WAV';
    b.toggle.title=b.sequence?'停止連播':running?'暫停':'播放';
    b.toggle.setAttribute('aria-label',b.toggle.title+b.node.dataset.animal+' '+names[current]);
    for (const el of b.node.querySelectorAll('[data-play]')) {
      const m=el.dataset.play;
      el.setAttribute('aria-pressed',m===current);
      el.setAttribute('aria-label',((running && current===m && !b.sequence)?'暫停':'播放')+b.node.dataset.animal+' '+names[m]);
    }
  }
  // A short gain ramp switches sounds at the same time in the recording.
  function fadeOut(b) {
    const v=b.voice;
    if (!v) return;
    b.voice=null;
    const now=context.currentTime;
    v.node.onended=null;
    if (v.gain.gain.cancelAndHoldAtTime) v.gain.gain.cancelAndHoldAtTime(now);
    else {
      const val=v.gain.gain.value;
      v.gain.gain.cancelScheduledValues(now);
      v.gain.gain.setValueAtTime(val,now);
    }
    v.gain.gain.linearRampToValueAtTime(0,now+.012);
    v.node.stop(now+.014);
  }
  function stop(b,reset=false) {
    if (!b) return;
    b.offset=reset?0:position(b);
    clearTimeout(b.wait);b.sequence=false;
    if (b.offset>=duration(b)) b.offset=0;
    fadeOut(b);
    if (active===b) active=null;
    draw(b);status(b);
  }
  function startVoice(b,offset) {
    const x=b.sounds[b.mode],d=duration(b);
    if (offset>=d) offset=0;
    const buf=context.createBuffer(1,x.length,sr);
    buf.getChannelData(0).set(x);
    const node=context.createBufferSource(), gain=context.createGain();
    node.buffer=buf;
    node.loop=b.loop.checked&&!b.sequence;
    node.loopStart=0;node.loopEnd=d;
    node.connect(gain);gain.connect(context.destination);
    fadeOut(b);
    const time=context.currentTime;
    gain.gain.setValueAtTime(0,time);
    gain.gain.linearRampToValueAtTime(1,time+.012);
    const v={node,gain,time,offset,loop:node.loop,duration:d,mode:b.mode};
    b.voice=v;
    node.onended=()=>{
      if (b.voice!==v) return;
      b.voice=null;b.offset=0;
      if (b.sequence && b.mode!=='C') {
        b.wait=setTimeout(()=>{
          if (active!==b || !b.sequence) return;
          b.mode=b.mode==='A'?'B':'C';
          startVoice(b,0);draw(b);status(b);
        },300);
        tick(b);status(b);
      } else stop(b,true);
    };
    node.start(time,offset);
    if (!frameRequest) frameRequest=requestAnimationFrame(animation);
  }
  function play(b,mode,sequence=false) {
    try {
      if (!context) context=new Audio();
      if (context.state!=='running') context.resume().catch(()=>fallback(b));
      if (active && active!==b) stop(active,true);
      document.querySelectorAll('audio').forEach(a=>a.pause());
      const offset=(sequence||b.sequence)?0:position(b);
      clearTimeout(b.wait);
      active=b;b.sequence=sequence;b.mode=mode;
      startVoice(b,offset);draw(b);status(b);
    } catch(e) { console.error(e);fallback(b); }
  }
  function fallback(b) {
    stop(b,true);
    b.node.classList.remove('enhanced');
    b.run.hidden=true;b.panel.hidden=true;
    document.querySelector('.legacy-tip').hidden=false;
  }
  function setup(node) {
    const get=sel=>node.querySelector(sel), id=node.dataset.group;
    const base={};
    node.querySelectorAll('.take audio').forEach((a,i)=>{base['ABC'[i]]=getAudio(a);});
    const b={node,id,base,sounds:{...base},want:{...referenceValues},done:{...referenceValues},
      mode:'A',offset:0,loop:get('.loop'),loopEnd:+get('.seek').max,run:get('.run'),
      toggle:get('.toggle'),save:get('.export'),timeline:get('.timeline'),seek:get('.seek'),
      clock:get('.clock strong'),total:get('.clock small'),canvas:get('canvas'),panel:get('.live'),
      status:get('.status'),params:{}};
    const data=bytes(document.querySelector('[data-model="'+id+'"]').textContent);
    init.push({id,data,reference:base.A});
    catalog.set(id,b);
    b.run.onclick=()=>b.sequence?stop(b,true):play(b,'A',true);
    b.toggle.onclick=()=>b.sequence?stop(b,true):b.voice?stop(b):play(b,b.mode);
    b.loop.onchange=()=>{
      if (b.voice) startVoice(b,position(b));
      else if (b.offset>=duration(b)) b.offset=0;
      draw(b);status(b);
    };
    b.seek.oninput=()=>{
      b.offset=Math.min(+b.seek.value,duration(b)-.001);
      if (b.voice) startVoice(b,b.offset);
      tick(b);status(b);
    };
    b.save.onclick=()=>download(b);
    get('.reset').onclick=()=>{
      change(b,'B',referenceValues.B,false);
      change(b,'C',referenceValues.C,false);
    };
    for (const btn of node.querySelectorAll('[data-play]')) {
      const mode=btn.dataset.play;
      btn.onclick=()=>b.voice&&!b.sequence&&b.mode===mode?stop(b):play(b,mode);
    }
    for (const row of node.querySelectorAll('.param')) {
      const mode=row.dataset.mode,input=row.querySelector('input');
      b.params[mode]=row;
      input.oninput=()=>change(b,mode,+input.value);
      for (const button of row.querySelectorAll('[data-step]')) {
        button.onclick=()=>{
          if (+button.dataset.step>0) input.stepUp();
          else input.stepDown();
          input.oninput();
        };
      }
      updateParam(b,mode);
    }
    b.loop.checked=true;
    draw(b);status(b);
  }
  try {
    document.querySelectorAll('.bank').forEach(setup);
    startEngine();
    for (const b of catalog.values()) {
      b.node.classList.add('enhanced');
      b.panel.hidden=false;b.run.hidden=false;
    }
    document.querySelector('.instructions').hidden=false;
    document.querySelector('.legacy-tip').hidden=true;
    document.addEventListener('play',e=>{
      if (e.target.tagName!=='AUDIO') return;
      stop(active,true);
      document.querySelectorAll('audio').forEach(a=>{if (a!==e.target) a.pause();});
    },true);
    const refresh=()=>catalog.forEach(draw);
    document.querySelector('.theme').addEventListener('change',refresh);
    matchMedia('(prefers-color-scheme:dark)').addEventListener?.('change',refresh);
    window.addEventListener('pagehide',()=>stop(active,true));
  } catch(e) {
    console.error(e);
    for (const b of catalog.values()) fallback(b);
  }
})();
