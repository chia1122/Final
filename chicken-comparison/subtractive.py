"""Generate the paired listening examples from the two packaged reference WAVs.

The source is a new continuous phase pulse train plus seeded white noise.
The original signal supplies AR parameters, f0, periodicity and a gain envelope
only. No source samples or residual waveforms enter the excitation.
"""
from compare import OUT, GROUPS, SR, N, HOP, W, np, read_audio, write_audio, read_csv, write_csv, get_frames, pitch

ORDER=24
GAMMA=.999
SEED=20261218
LAGS=np.abs(np.subtract.outer(np.arange(ORDER),np.arange(ORDER)))

def rms(x):
    return float(np.sqrt(np.mean(x*x)))

def coefficients(z):
    y=z*W
    r=np.fft.irfft(abs(np.fft.rfft(y,2*N))**2)[:,:ORDER+1].copy()
    r/=r[:,:1]
    r[:,0]+=1e-9
    a=np.ones((len(z),ORDER+1))
    a[:,1:]=np.linalg.solve(r[:,LAGS],-r[:,1:,None])[:,:,0]
    a*=GAMMA**np.arange(ORDER+1)
    return a

def excitation(n,starts,f0,q,seed):
    # Interpolate phase across hops. Mismatched / weakly periodic frames receive
    # less pulse energy. Avoid single-frame octave glitches within active runs.
    track=f0.copy()
    for run in np.split(np.arange(len(q)),np.flatnonzero(np.diff(starts)>HOP)+1):
        v=f0[run]
        if len(v)>2:
            track[run[1:-1]]=np.median(np.lib.stride_tricks.sliding_window_view(v,3),axis=1)
    t=np.arange(-N,n)
    rate=np.interp(t,starts+N/2,track)/SR
    phase=np.cumsum(rate)
    k=np.flatnonzero(np.diff(np.floor(phase)))+1
    back=(phase[k]-np.floor(phase[k]))/rate[k]
    pulse=-rate.copy()
    pulse[k-1]+=back
    pulse[k]+=1-back
    # Scale the interpolated pulse train to roughly unit local power.
    pulse/=np.sqrt(rate*(2/3-rate))
    noise=np.random.default_rng(seed).standard_normal(len(t))
    weight=np.clip((q-.35)/.55,0,1)
    w=np.interp(t,starts+N/2,weight)
    return np.sqrt(w)*pulse+np.sqrt(1-w)*noise

def lpc_demo(x,seed):
    idx,z,db=get_frames(x)
    starts=idx*HOP
    f0,q=pitch(z)
    a=coefficients(z)
    radius=max(np.max(np.abs(np.roots(c))) for c in a)
    assert radius<1
    src=excitation(len(x),starts,f0,q,seed)
    # Each all-pole filter processes the same continuous excitation with an
    # extra 2048-sample prefix for state warm-up before the retained interval.
    u=np.lib.stride_tricks.sliding_window_view(src,2*N)[starts].T.copy()
    b=np.ascontiguousarray(-a[:,:0:-1].T)
    result=np.zeros((2*N+ORDER,len(idx)))
    for i,s in enumerate(u):
        result[i+ORDER]=s+np.einsum("ij,ij->j",b,result[i:i+ORDER])
    y=result[ORDER+N:].T
    gain=np.sqrt(np.sum(z*z*W,axis=1)/np.maximum(np.sum(y*y*W,axis=1),1e-24))
    den=np.zeros_like(x)
    out=np.zeros_like(x)
    for start in range(0,len(x)-N+1,HOP):
        den[start:start+N]+=W
    for start,frame,g in zip(starts,y,gain):
        out[start:start+N]+=frame*g*W
    out/=np.maximum(den,1e-8)
    # Avoid a hard edge for frames touching a file boundary.
    taper=np.hanning(2*round(.003*SR))
    half=len(taper)//2
    out[:half]*=taper[:half]
    out[-half:]*=taper[half:]
    assert np.isfinite(out).all() and rms(out)>1e-4
    return out,dict(active=len(idx),periodic=int((q>=.70).sum()),max_pole_radius=radius)

def build():
    rows=read_csv(OUT/"examples.csv")
    stats=[]
    for j,g in enumerate(GROUPS):
        row=next(r for r in rows if r["group"]==g)
        folder=OUT/g
        x=read_audio(folder/"original.wav")
        add=read_audio(folder/"free5.wav")
        y,info=lpc_demo(x,SEED+j)
        assert len(x)==len(add)==len(y)==5*SR
        assert info["active"]==int(row["active"]) and info["periodic"]==int(row["good_n"])
        # One constant gain per full clip, preserving all within-clip dynamics.
        # Keep the original and five-sine research files intact on disk.
        bank={"reference":x,"additive":add,"subtractive":y}
        target=min(rms(x),*(.90*rms(v)/np.max(np.abs(v)) for v in bank.values()))
        listen=folder/"ABC"
        listen.mkdir(exist_ok=True)
        saved=[]
        for k,v in bank.items():
            p=listen/(k+".wav")
            write_audio(p,v*(target/rms(v)))
            w=read_audio(p)
            assert len(w)==len(x) and np.max(np.abs(w))<=.901
            assert abs(20*np.log10(rms(w)/target))<.01
            saved.append(w)
            stats.append(dict(group=g,file=row["file"],version=k,seconds=len(w)/SR,
                     rms_dBFS=20*np.log10(rms(w)),peak_dBFS=20*np.log10(np.max(abs(w))),
                     lpc_order=ORDER if k=="subtractive" else "",seed=SEED+j if k=="subtractive" else "",
                     max_pole_radius=info["max_pole_radius"] if k=="subtractive" else "",
                     active=info["active"],periodic=info["periodic"]))
        gap=np.zeros(round(.3*SR))
        write_audio(listen/(g+"_ABC.wav"),np.concatenate([saved[0],gap,saved[1],gap,saved[2]]))
        print(g,info,"RMS dBFS:",[round(20*np.log10(rms(w)),3) for w in saved])
    write_csv(OUT/"listening_levels.csv",stats)

if __name__=="__main__":
    build()
