"""Apply controlled white noise to the same half-second, holding frame selection fixed."""
from experiment import BASE,OUT,SR,N,HOP,W,rows,read_audio,np,write_csv,lpc
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys,zlib
import core

def evaluate(job):
    root,r=job
    name=r['file']
    x=read_audio(root/'ASAS_Final_Project_SoundFile'/r['group']/name)
    idx,_,_=core.get_frames(x)
    start=round(float(r['start_s'])*SR)
    u=x[start:start+SR//2].copy()
    u-=u.mean()
    positions=idx*HOP-start
    positions=positions[(positions>=0)&(positions+N<=len(u))]
    assert len(positions)==int(r['frames'])
    def vote(y):
        z=np.lib.stride_tricks.sliding_window_view(y,N)[positions]
        z-=z.mean(1,keepdims=True)
        m=np.median([core.ranked_bands(p)[0] for p in abs(np.fft.rfft(z*W))**2])
        e=np.median(lpc.analyze(z)[1])
        return m,e,'Additive' if m/10<=e/2.95543138325232 else 'Subtractive'
    m,e,v=vote(u)
    assert v==r['halfsec'] and m==float(r['m90']) and abs(e-float(r['lpc_db']))<1e-6
    results=[]
    for j in range(3):
        seed=zlib.crc32((name+'/background').encode())+j
        w=np.random.default_rng(seed).standard_normal(len(u))
        w-=w.mean()
        w*=np.sqrt(np.sum(u*u)/np.sum(w*w))
        for snr in (20,10):
            mn,en,vn=vote(u+10**(-snr/20)*w)
            results.append(dict(group=r['group'],file=name,source=r['source'],start_s=r['start_s'],frames=len(positions),
                                original_half=v,original_m90=m,original_lpc_db=e,seed=seed,snr_db=snr,
                                m90=mn,lpc_db=en,vote=vn))
    return results

if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    OUT.mkdir(exist_ok=True)
    data=rows(BASE/'halfsecond.csv')
    with ProcessPoolExecutor(max_workers=3) as pool:
        out=[s for one in pool.map(evaluate,[(root,r) for r in data]) for s in one]
    assert len(out)==960
    write_csv(OUT/'noise_check.csv',out)
