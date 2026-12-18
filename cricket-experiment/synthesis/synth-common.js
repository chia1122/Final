// In-place complex FFT. Forward is unscaled, inverse includes 1/N.
const fft = (() => {
  const plans = new Map();
  function plan(n) {
    const rev = new Uint32Array(n);
    const cos = new Float64Array(n/2), sin = new Float64Array(n/2);
    for(let i=1;i<n;i++) rev[i]=(rev[i>>1]>>1)|((i&1)*(n>>1));
    for(let k=0;k<n/2;k++){
      cos[k]=Math.cos(2*Math.PI*k/n);
      sin[k]=Math.sin(2*Math.PI*k/n);
    }
    const p={rev,cos,sin}; plans.set(n,p); return p;
  }
  return function fft(re,im,inverse=false) {
    const n=re.length;
    if(n<2 || (n&(n-1)) || im.length!==n) throw new Error('FFT size');
    const {rev,cos,sin}=plans.get(n)||plan(n);
    for(let j=0;j<n;j++){
      const k=rev[j];
      if(j<k){
        const r=re[j],q=im[j]; re[j]=re[k]; im[j]=im[k];re[k]=r;im[k]=q;
      }
    }
    const sign=inverse?1:-1;
    for(let h=1;h<n;h*=2){
      const step=n/(h*2);
      for(let i=0;i<n;i+=2*h){
        for(let a=i,t=0;a<i+h;a++,t+=step){
          const b=a+h,c=cos[t],s=sin[t]*sign;
          const r=re[b]*c-im[b]*s, q=re[b]*s+im[b]*c;
          re[b]=re[a]-r; im[b]=im[a]-q;
          re[a]+=r; im[a]+=q;
        }
      }
    }
    if(inverse)for(let i=0;i<n;i++){re[i]/=n;im[i]/=n;}
  };
})();

// Signal preparation and synthesis gain control. All audio calculations are
// performed at 44.1 kHz, even if Web Audio plays through a 48 kHz device.
function createSetup(x) {
  const n=2048, hop=512, size=x.length;
  const pad=new Float64Array(n+Math.ceil(size/hop)*hop);
  const weights=new Float64Array(pad.length);
  pad.set(x,n/2);
  const win=Float64Array.from({length:n},(_,i)=>0.5-0.5*Math.cos(2*Math.PI*i/(n-1)));
  let frameIndex=0,maxPower=-1;
  const frames=[];
  for(let off=0;off+n<=pad.length;off+=hop){
    const frame=pad.slice(off,off+n);
    let mean=0,energy=0;
    for(let i=0;i<n;i++)mean+=frame[i];
    mean/=n;
    for(let i=0;i<n;i++){
      frame[i]-=mean;
      energy+=frame[i]*frame[i];weights[off+i]+=win[i];
    }
    if(energy>maxPower){maxPower=energy;frameIndex=frames.length;}
    frames.push(frame);
  }
  function energy(a){let v=0;for(let j=0;j<a.length;j++)v+=a[j]*a[j];return v;}
  function envelope(a){
    const out=new Float64Array(size);
    let previous=0;
    for(let at=0;at<size;at+=44){
      let p=0;
      for(let i=at-88;i<at+88;i++){
        const v=a[i<0?-i:i>=size?2*size-2-i:i];p+=v*v;
      }
      const rms=Math.sqrt(p/176);
      if(at)for(let j=0;j<44;j++)out[at-44+j]=previous+(rms-previous)*j/44;
      previous=rms;
    }
    out.fill(previous,Math.floor((size-1)/44)*44);
    return out;
  }
  const target=envelope(x), total=energy(x);
  const ramp=Float64Array.from({length:89},(_,i)=>(.5-.5*Math.cos(2*Math.PI*i/88))/44);
  function finish(sum){
    if(sum.length!==pad.length)throw Error('Invalid overlap-add length');
    const out=new Float64Array(size);
    for(let i=0;i<size;i++)out[i]=sum[i+1024]/weights[i+1024];
    const gain=envelope(out);
    for(let i=0;i<size;i++)gain[i]=target[i]/Math.max(gain[i],.075);
    for(let i=0;i<size;i++){
      let g=0;
      const last=Math.min(89,size+44-i);
      for(let j=Math.max(0,44-i);j<last;j++)g+=ramp[j]*gain[i-44+j];
      out[i]*=g;
    }
    for(let i=0;i<132;i++){
      const v=.5-.5*Math.cos(Math.PI*i/131);
      out[i]*=v;out[size-1-i]*=v;
    }
    const scale=Math.sqrt(total/energy(out));
    if(!Number.isFinite(scale))throw Error('Invalid gain');
    const pcm=new Int16Array(size);
    for(let i=0;i<size;i++){
      const v=Math.round(out[i]*scale*32768);
      if(v>32767||v< -32768)throw Error('Peak exceeds PCM range');
      pcm[i]=v;
    }
    return pcm;
  }
  return {frames,finish,frameIndex,win};
}

