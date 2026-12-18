"""Cricket listening examples: sinusoidal analysis/resynthesis and noise-excited LPC.
Run with Python 3.10+ and NumPy 1.24+, from any directory. Input reference WAVs
are included and sufficient to reproduce both methods. No SciPy is required.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
import wave,csv,io
from pathlib import Path
import numpy as np
BASE=Path(__file__).resolve().parent
FS,N,HOP,K,ORDER=44100,2048,512,8,24
W=np.hanning(N)
F=np.fft.rfftfreq(N,1/FS)
BAND=(F>=80)&(F<=10000)
T=(np.arange(N)-(N-1)/2)*(2*np.pi/FS)
GAP=np.zeros(round(.5*FS))
KEYS=['4.5kHz','5kHz','2.35kHz','Field']
NAMES=['Reference','Additive','Subtractive']
SOURCES={
    '4.5kHz':('216216','RSilveira_88','Crickets_01.wav','CC BY 4.0','0.10-3.10 s | reduced background'),
    '2.35kHz':('216213','RSilveira_88','Crickets_04.wav','CC BY 4.0','0.34-3.34 s | reduced background'),
    '5kHz':('210540','Sclolex','crickets.wav','CC0','0.30-3.30 s | reduced background'),
    'Field':('210540','Sclolex','crickets.wav','CC0','0.30-3.30 s | field recording')
}

def read(path):
    with wave.open(str(path),'rb') as wav:
        assert (wav.getframerate(),wav.getnchannels(),wav.getsampwidth())==(FS,1,2)
        return np.frombuffer(wav.readframes(wav.getnframes()),'<i2').astype(float)/32768

def fname(key,mode):
    return BASE/f'Cricket_{key}_{mode}.wav'

def chunk(k,d):
    return k+len(d).to_bytes(4,'little')+d+bytes(len(d)%2)

def write(key,mode,y):
    assert np.all(np.isfinite(y)) and np.max(abs(y))<.91
    b=io.BytesIO()
    pcm=np.rint(32768*y).astype('<i2').tobytes()
    with wave.open(b,'wb') as wav:
        wav.setparams((1,2,FS,0,'NONE','not compressed'))
        wav.writeframes(pcm)
    source,by,title,license,mod=SOURCES[key]
    attrs={b'INAM':f'Cricket {key} | {mode}',
           b'IART':f'{by} - {title} | https://freesound.org/people/{by}/sounds/{source}/',
           b'ICOP':license+' | ESC-50 by K. Piczak CC BY-NC | github.com/karolpiczak/ESC-50/blob/master/LICENSE',
           b'ICMT':f'5-{source}-A-13.wav | {mod} | ASAS research demo | {mode}'}
    payload=b.getvalue()+chunk(b'LIST',b'INFO'+b''.join(chunk(k,t.encode('ascii')+b'\0') for k,t in attrs.items()))
    path=fname(key,mode)
    path.write_bytes(payload[:4]+(len(payload)-8).to_bytes(4,'little')+payload[8:])
    return read(path)

def rms(x):
    return float(np.sqrt(np.mean(x*x)))

def envelope(x):
    # Smooth a short-time energy estimate at 1 ms spacing. No source samples
    # or source phase are transferred to the subtractive excitation.
    width=176
    at=np.arange(0,len(x),44)
    t=np.pad(x,(width//2,width//2),mode='reflect')
    p=np.r_[0.,np.cumsum(t*t)]
    z=np.sqrt(np.maximum((p[at+width]-p[at])/width,0))
    return np.interp(np.arange(len(x)),at,z)

def fit_additive(y):
    # 8 largest local maxima within 80 Hz - 10 kHz, ≥3 FFT bins apart.
    p=abs(np.fft.rfft(y*W))**2
    maxima=np.flatnonzero((p>=np.r_[-1.,p[:-1]])&(p>np.r_[p[1:],-1.])&BAND)
    if not len(maxima) or not np.any(p[maxima]): return np.zeros(N)
    centers=[]
    for j in maxima[np.argsort(-p[maxima],kind='stable')]:
        if p[j]<p[maxima].max()*1e-7:break
        if all(abs(int(j)-i)>=3 for i in centers): centers.append(int(j))
        if len(centers)==K:break
    k=np.array(centers)
    l,c,r=np.log(np.maximum(p[k[:,None]+[-1,0,1]],1e-30)).T
    f=(k+np.clip(.5*(l-r)/np.minimum(l-2*c+r,-1e-20),-.5,.5))*FS/N
    angle=f[:,None]*T
    A=np.concatenate((np.cos(angle),np.sin(angle)))
    aw=A*W
    v=np.linalg.solve(aw@A.T+1e-8*np.eye(len(A)),aw@y)
    return v@A

def lpc_coeff(y):
    # Autocorrelation LPC with the same diagonal loading as the ASAS project.
    r=np.fft.irfft(np.abs(np.fft.rfft(y*W,2*N))**2,2*N)[:ORDER+1]
    if r[0]<=1e-18:return np.r_[1.,np.zeros(ORDER)]
    r/=r[0]
    r[0]+=1e-9
    j=np.arange(ORDER)
    return np.r_[1.,np.linalg.solve(r[abs(j[:,None]-j)],-r[1:])]

def resynthesize(x,seed):
    # Centered frames for playback, zero padding outside both boundaries.
    extra=(-len(x))%HOP
    buf=np.pad(x,(N//2,N//2+extra))
    a=np.zeros_like(buf)
    s=np.zeros_like(buf)
    den=np.zeros_like(buf)
    nfft=8192
    margin=(nfft-N)//2
    noise=np.random.default_rng(seed).standard_normal(len(buf)+2*margin)
    for start in range(0,len(buf)-N+1,HOP):
        sel=slice(start,start+N)
        y=buf[sel]-buf[sel].mean()
        den[sel]+=W
        if rms(y)<1e-8:continue
        # Additive audio only uses the fitted sinusoids.
        aw=fit_additive(y)
        # Independent Gaussian excitation with extra context on either side.
        # A slight pole contraction damps ringing; complex FFT filtering retains
        # the phase of the LPC response, never the phase of the source sound.
        coeff=lpc_coeff(y)*(.999**np.arange(ORDER+1))
        excitation=np.fft.rfft(noise[start:start+nfft])
        sw=np.fft.irfft(excitation/np.fft.rfft(coeff,nfft),nfft)[margin:margin+N]
        for wave_frame,out in [(aw,a),(sw,s)]:
            norm=np.sqrt(np.sum(wave_frame**2*W)/W.sum())
            out[sel]+=W*wave_frame/max(norm,1e-15)
    level=envelope(x)
    outputs=[]
    for bufout in (a,s):
        out=(bufout/np.maximum(den,1e-10))[N//2:N//2+len(x)]
        # Divide by a smooth estimate of the synthesized carrier magnitude;
        # use the same measured pulse envelope in both branches.
        amp=level/np.maximum(envelope(out),.075)
        ramp=np.hanning(89);ramp/=ramp.sum()
        out*=np.convolve(amp,ramp,'same')
        n=round(.003*FS)
        rise=.5-.5*np.cos(np.linspace(0,np.pi,n))
        out[:n]*=rise
        out[-n:]*=rise[::-1]
        outputs.append(out*rms(x)/rms(out))
    return outputs

def stats(x,y):
    def power(z):
        frames=np.lib.stride_tricks.sliding_window_view(z,N)[::HOP]
        frames=frames-frames.mean(axis=1,keepdims=True)
        return abs(np.fft.rfft(frames*W,axis=1)[:,BAND])**2,(frames**2).mean(axis=1)
    p,v=power(x);q,_=power(y)
    mask=v>=1e-3*v.max()
    base=p.max()*1e-7
    diff=10*np.log10(np.maximum(p[mask],base)/np.maximum(q[mask],base))
    return dict(peak=float(abs(y).max()),rms_dbfs=20*np.log10(rms(y)),
                spectral_peak_hz=F[BAND][np.argmax(q.sum(axis=0))],
                envelope_correlation=np.corrcoef(envelope(x)[::44],envelope(y)[::44])[0,1],
                mean_LSD_dB=np.sqrt((diff**2).mean(axis=1)).mean())

def main():
    rows=[]
    for key in KEYS:
        x=read(fname(key,'Reference'))
        assert len(x)==3*FS
        a,s=resynthesize(x,1621+KEYS.index(key))
        ys=[x,write(key,'Additive',a),write(key,'Subtractive',s)]
        for label,y in zip(NAMES,ys):
            row=dict(clip=key,method=label,**stats(x,y))
            print(key,label,*(f'{k}={v:.3f}' for k,v in list(row.items())[2:]))
            assert abs(row['rms_dbfs']-20*np.log10(rms(x)))<.01
            assert len(y)==len(x) and np.max(abs(y))<.9
            rows.append(row)
        compare=write(key,'Compare',np.concatenate((ys[0],GAP,ys[1],GAP,ys[2])))
        assert len(compare)==10*FS and not np.array_equal(ys[1],ys[2])
        for t,y in zip([0,3.5,7],ys):
            assert np.array_equal(y,compare[round(t*FS):round((t+3)*FS)])
        for t in (3,6.5):
            assert not compare[round(t*FS):round((t+.5)*FS)].any()
    with (BASE/'measures.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader();w.writerows(rows)

if __name__=='__main__':
    main()

