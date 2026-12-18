function createLiveEngine(){
  'use strict';
  /* DSP */
  let current;
  function bytes(base64){
    const s=atob(base64),b=new Uint8Array(s.length);
    for(let i=0;i<s.length;i++) b[i]=s.charCodeAt(i);
    return b.buffer;
  }
  function init({id,item,pcm}){
    const x=Float64Array.from(new Int16Array(bytes(pcm),item.start*2,item.size),v=>v/32768);
    const data=new Float32Array(bytes(item.data)), codes=new Int16Array(bytes(item.noise));
    const len=data.length/34, starts=new Uint32Array(len), f0=new Float64Array(len);
    const noise=new Float64Array(x.length+2048), frames=[];
    let end=0,cursor=0;
    for(let i=0;i<len;i++){
      const off=34*i,start=starts[i]=data[off]; f0[i]=data[off+1];
      const y=x.slice(start,start+2048);
      let mean=0;
      for(let j=0;j<y.length;j++)mean+=y[j];
      mean/=y.length;
      for(let j=0;j<y.length;j++)y[j]-=mean;
      frames.push({start,y,hz:data.subarray(off+2,off+34)});
      for(end=Math.max(end,start);end<start+4096;end++)noise[end]=codes[cursor++]/32767;
    }
    if(cursor!==codes.length||end>noise.length)throw Error('音框與錄音長度不符');
    current={id,x,starts,f0,frames,noise,cache:new Map()};
  }
  function cached(key,render){
    const cache=current.cache;
    if(cache.has(key))return cache.get(key);
    const v=render();let e=0;
    for(let j=0;j<v.length;j++)e+=v[j]*v[j];
    if(!(e>1e-25&&Number.isFinite(e)))throw Error('合成訊號異常，請換一組設定');
    if(cache.size>=8)cache.delete(cache.keys().next().value);
    cache.set(key,v);return v;
  }
  function render({mode,k,p,kind,exc,residual}){
    const bank=current,{x,starts,frames,f0,noise}=bank;
    if(mode==='O')return {one:x,two:null};
    const key=kind+k;
    if(!['O','A','S','H'].includes(mode))throw Error('請選擇合成模式');
    let a=null,b=null;
    if(mode!=='S'){
      if(kind==='harm'&&k>16) throw Error('諧波數上限為 16');
      a=cached(key,()=>{
        if(kind==='free')bank.free ||= prepareSines(frames,x.length);
        else bank.harm ||= prepareSines(frames.map(({start,y},i)=>({
          start,y,hz:Float64Array.from({length:16},(_,h)=>f0[i]*(h+1))
        })),x.length);
        return renderSines(bank[kind],k);
      });
    }
    if(mode!=='A'){
      const useResid=mode==='H'&&residual;
      b=cached((useResid?'r'+key:'s')+exc+p,()=>{
        const src=exc==='noise'?noise:(bank.pulses ||= pulseSource(x.length,starts,f0));
        let target=x;
        if(useResid){
          target=new Float64Array(x.length);
          for(let i=0;i<x.length;i++)target[i]=x[i]-a[i];
        }
        return renderLPC(target,starts,p,src);
      });
    }
    return {one:mode==='S'?b:a,two:mode==='H'?b:null};
  }
  return {init,render};
}
