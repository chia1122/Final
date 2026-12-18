// Per-clip DSP state. Runs in a dedicated Worker or, if blocked, on the page.
function processor(){
  let setup, add, sub, reference, source, noise;
  function spectrum(pcm){
    const w=setup.win, n=2048, a=new Float64Array(n), b=new Float64Array(n);
    const powers=[], energy=[], total=new Float64Array(461);
    let max=0;
    for(let start=0;start+n<=pcm.length;start+=512){
      let mean=0, e=0;
      for(let i=0;i<n;i++)mean+=pcm[start+i];
      mean/=n;
      for(let i=0;i<n;i++){
        const d=pcm[start+i]-mean;
        a[i]=d*w[i];e+=d*d;
      }
      b.fill(0);fft(a,b);
      const row=new Float64Array(461);
      for(let j=4;j<=464;j++){
        const v=a[j]*a[j]+b[j]*b[j];
        row[j-4]=v; total[j-4]+=v;
        if(v>max)max=v;
      }
      powers.push(row);energy.push(e);
    }
    const peakHz=(total.indexOf(Math.max(...total))+4)*44100/n;
    return {powers,energy,peakHz,floor:max*1e-7,gate:Math.max(...energy)*.001};
  }
  function distance(other){
    const floor=reference.floor;
    let frames=0, sum=0;
    for(let i=0;i<reference.energy.length;i++){
      if(reference.energy[i]<reference.gate)continue;
      let m=0;
      const a=reference.powers[i], b=other.powers[i];
      for(let j=0;j<a.length;j++){
        const d=10*Math.log10(Math.max(a[j],floor)/Math.max(b[j],floor));
        m+=d*d;
      }
      sum+=Math.sqrt(m/a.length);
      frames++;
    }
    return sum/frames;
  }
  return function processMessage(msg) {
    if(msg.init){
      source=msg.input;
      noise=msg.noise;
      setup=createSetup(Float64Array.from(source,n=>n/32768));
      reference=spectrum(source);
      add=null;sub=null;
      return {init:true,frame:setup.frameIndex,peak:reference.peakHz};
    }
    const {mode,value}=msg;
    if(!Number.isInteger(value) || (mode==='a'?(value<1||value>32):(mode!=='s'||value<2||value>64)))throw Error('參數超出範圍');
    let output, details;
    if(mode==='a'){
      if(!add)add=prepareAdditive(setup.frames);
      output=renderAdditive(add,value);
      details=additiveFrame(add,value,setup.frameIndex);
    }else{
      if(!sub)sub=prepareLPC(setup.frames,noise);
      output=renderLPC(sub,value);
      details=Array.from(lpcCoefficients(sub,setup.frameIndex,value)).slice(1);
    }
    const pcm=setup.finish(output);
    const analysis=spectrum(pcm);
    return {mode,value,pcm,details,peak:analysis.peakHz,lsd:distance(analysis)};
  };
}

