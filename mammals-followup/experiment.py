"""ASAS. Run: python experiment.py <ASAS project root> [--workers 4]"""
import argparse, csv, zlib, hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import core
from core import SR,N,HOP,W,LO,HI,np,read_audio,write_audio,get_frames,write_csv
import lpc

BASE=Path(__file__).resolve().parent
OUT=BASE/'results'
WAV=BASE/'listening_wav'
GROUPS=('cat','dog','pig','sheep')
MODELS=('A8','N24','P24','H12','HY','A16')
core.KSET=(*core.KSET,16)
def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as fp:
        return list(csv.DictReader(fp))

def select(data):
    # Two deterministic examples per class, no synthesis scores used.
    out={}
    for g in GROUPS:
        vote='Additive' if g in ('dog','cat') else 'Subtractive'
        subset=[r for r in data if r['group']==g and r['prediction']==vote]
        used=set()
        for p in (.25,.75):
            target=float(np.quantile([float(r['acf_pass']) for r in subset],p))
            r=min((r for r in subset if r['source'] not in used),key=lambda x:(abs(float(x['acf_pass'])-target),x['file']))
            used.add(r['source'])
            out[r['file']]=dict(id=f'T{len(out)+1:02}',group=g,file=r['file'],source=r['source'],
                prediction=vote,quantile=p,target=target,acf_pass=float(r['acf_pass']),band5=float(r['band5']))
    return out

def pitch(z):
    k=np.arange(int(np.ceil(SR/1200))-1,int(np.floor(SR/70))+2)
    ac=np.fft.irfft(abs(np.fft.rfft(z,2*N))**2,2*N)[:,k]
    cs=np.c_[np.zeros(len(z)),np.cumsum(z*z,axis=1)]
    ac/=np.sqrt(np.maximum(cs[:,N-k]*(cs[:,-1:]-cs[:,k]),1e-30))
    b=ac[:,1:-1]
    rp=np.where((b>=ac[:,:-2])&(b>ac[:,2:]),b,0.)
    r=rp.max(1)
    j=np.argmax(rp>=.90*r[:,None],axis=1)+1
    missing=r<=0
    j[missing]=np.argmax(b[missing],axis=1)+1
    left,mid,right=ac[np.arange(len(z))[:,None],j[:,None]+np.arange(-1,2)].T
    delta=np.clip(.5*(left-right)/np.minimum(left+right-2*mid,-1e-15),-.5,.5)
    delta[missing]=0.
    f0=np.clip(SR/(k[j]+delta),70,1200)
    return r,f0

def render_audio(trial,waves):
    # Common taper, then identical RMS across all six candidates within trial.
    fade=np.ones(SR*5)
    taper=np.sin(np.linspace(0,np.pi/2,round(.01*SR)))**2
    fade[:len(taper)]=taper
    fade[-len(taper):]=taper[::-1]
    ys={k:v*fade for k,v in waves.items() if k!='A16'}
    ys={k:v/np.sqrt(np.mean(v*v)) for k,v in ys.items()}
    gain=min(10**(-23/20),.90/max(abs(v).max() for v in ys.values()))
    for k,v in ys.items():
        write_audio(WAV/f"{trial['id']}_{k}.wav",gain*v)
    return 20*np.log10(gain)

def process(job):
    root,ref,trial,half=job
    path=root/'ASAS_Final_Project_SoundFile'/ref['group']/ref['file']
    x=read_audio(path)
    assert len(x)==5*SR
    idx,z,_=get_frames(x)
    starts=idx*HOP
    power=abs(np.fft.rfft(z*W))**2
    m,cov,centers=map(np.asarray,zip(*(core.ranked_bands(p) for p in power)))
    a,e=lpc.analyze(z)
    r,f0=pitch(z)
    good=r>=.70
    assert len(idx)==int(ref['frames']) and np.median(m)==float(ref['m90'])
    assert abs(np.median(e)-float(ref['lpc_db']))<1e-6
    assert abs(good.mean()-float(ref['acf_pass']))<1e-9
    assert abs(np.median(cov[:,4])-float(ref['band5']))<1e-10
    ss=round(float(half['start_s'])*SR)
    cs=np.r_[0,np.cumsum(x*x)]
    assert ss==int(np.argmax(cs[SR//2:]-cs[:-SR//2]))
    keep=(starts>=ss)&(starts+N<=ss+SR//2)
    assert keep.sum()==int(half['frames'])
    vote='Additive' if np.median(m[keep])/10<=np.median(e[keep])/2.95543138325232 else 'Subtractive'
    assert vote==half['halfsec']
    rv=np.clip(r,1e-6,1-1e-6)
    base=dict(group=ref['group'],file=ref['file'],source=ref['source'],prediction=ref['prediction'],
              active=len(idx),strong=int(good.sum()),weak=int((~good).sum()),acf_pass=good.mean(),
              hnr_acf_db=np.median(10*np.log10(rv/(1-rv))),nonpositive_acf=int((r<=0).sum()),
              half_vote=vote,half_acf_pass=good[keep].mean(),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    peaks=core.track_peaks(power,centers)
    waves=core.resynthesize(x,idx,z,{'A8':peaks[:,:8],'H12':f0[:,None]*np.arange(1,13),'A16':peaks[:,:16]})
    den=np.zeros_like(x)
    for s in range(0,len(x)-N+1,HOP): den[s:s+N]+=W
    den=np.maximum(den,1e-8)
    waves['P24']=lpc._filter(a,lpc._pulses(len(x),starts,f0),starts,z,den)
    residual=np.lib.stride_tricks.sliding_window_view(x-waves['A8'],N)[starts]
    residual-=residual.mean(axis=1,keepdims=True)
    ar,_=lpc._fit(residual*W)
    b=power[:,LO:HI+1]
    floor=1e-7*b.max(1,keepdims=True)
    env=lpc._smoothed_db(power)
    def metrics(y):
        assert np.isfinite(y).all() and np.sum(y*y)>0
        fit=1-np.sum((x-y)**2)/np.sum(x*x)
        y=y*np.sqrt(np.sum(x*x)/np.sum(y*y))
        f=np.lib.stride_tricks.sliding_window_view(y,N)[starts]
        q=abs(np.fft.rfft((f-f.mean(1,keepdims=True))*W))**2
        spec=q[:,LO:HI+1]
        delta=10*np.log10(np.maximum(spec,floor)/np.maximum(b,floor))
        lsd=np.sqrt(np.mean(delta**2,axis=1))
        err=(np.sqrt(spec)-np.sqrt(b))**2
        answer=dict(wavefit=fit,lsd_db=lsd.mean(),env_db=np.std(lpc._smoothed_db(q)-env,axis=1).mean(),
                    sc=np.sqrt(err.sum()/b.sum()))
        for tag,mask in [('strong',good),('weak',~good),('half',keep)]:
            if mask.sum()>=10:
                answer[tag+'_lsd_db']=lsd[mask].mean()
                answer[tag+'_sc']=np.sqrt(err[mask].sum()/b[mask].sum())
            else:
                answer[tag+'_lsd_db']=answer[tag+'_sc']=''
        assert all(v=='' or np.isfinite(v) for v in answer.values())
        return answer
    all_scores={k:[metrics(y)] for k,y in waves.items()}
    all_scores.update(N24=[],HY=[])
    seed=zlib.crc32((path.name+'/A').encode())
    details=[]
    for j in range(3):
        noise=np.random.default_rng(seed+j).standard_normal(len(x)+N)
        candidates={'N24':lpc._filter(a,noise,starts,z,den),'HY':waves['A8']+lpc._filter(ar,noise,starts,residual,den)}
        for k,y in candidates.items():
            scores=metrics(y)
            all_scores[k].append(scores)
            details.append(dict(group=ref['group'],file=ref['file'],model=k,seed=seed+j,**scores))
        if j==0 and trial:
            level=render_audio(trial,dict(ref=x,**waves,**candidates))
    out=[]
    for k in MODELS:
        arows=all_scores[k]
        stats={key:np.median([t[key] for t in arows]) if val!='' else '' for key,val in arows[0].items()}
        if k in ('A8','N24'):
            col='S24' if k=='N24' else k
            for key in ('wavefit','lsd_db','env_db','sc'):
                assert abs(stats[key]-float(ref[col+'_'+key]))<1.e-6,(path,k,key,stats[key],ref[col+'_'+key])
        out.append(dict(group=ref['group'],file=ref['file'],source=ref['source'],model=k,**stats))
    return base,out,details,({**trial,'rms_dbfs':level,'seed':seed} if trial else None)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('project',type=Path)
    parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args()
    root=args.project.resolve()
    OUT.mkdir(exist_ok=True)
    WAV.mkdir(exist_ok=True)
    data=rows(BASE/'per_file.csv')
    half={r['file']:r for r in rows(BASE/'halfsecond.csv')}
    check={r['File']:r for r in rows(root/'median-480'/'recordings.csv') if r['Group'] in GROUPS}
    assert len(data)==len(check)==len(half)==160 and {r['file'] for r in data}==set(check)==set(half)
    for r in data:
        t=check[r['file']]
        assert t['Group']==r['group'] and t['Prediction']==r['prediction'] and t['ActiveFrames']==r['frames']
    items=select(data)
    print(list(items),flush=True)
    bases,scores,seeds,trials=[],[],[],[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs=[(root,r,items.get(r['file']),half[r['file']]) for r in data]
        for i,(b,s,d,t) in enumerate(pool.map(process,jobs),1):
            bases.append(b)
            scores.extend(s)
            seeds.extend(d)
            if t:trials.append(t)
            if i%10==0 or i==1:print(i,b['group'],flush=True)
    assert len(trials)==8 and len(scores)==960 and len(seeds)==960
    for name,val in [('files',bases),('scores',scores),('seeds',seeds),('trials',sorted(trials,key=lambda t:t['id']))]:
        write_csv(OUT/(name+'.csv'),val)

if __name__=='__main__':main()
