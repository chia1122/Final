"""Run with Python 3.10+ and NumPy, from the ASAS project root, or pass that folder as argument 1."""
from core import np, SR,N,HOP,W,LO,HI, read_audio,get_frames,ranked_bands,track_peaks,resynthesize,write_csv
import lpc,csv,zlib,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
HOME=Path(__file__).resolve().parent
GROUPS=('cat','dog','pig','sheep')
med=np.median

def periodicity(z, low=70, high=1200):
    # Peak normalized autocorrelation on overlapping portions of the two signals.
    k=np.arange(int(np.ceil(SR/high))-1,int(np.floor(SR/low))+2)
    ac=np.fft.irfft(abs(np.fft.rfft(z,2*N))**2,2*N)[:,k]
    cs=np.c_[np.zeros(len(z)),np.cumsum(z*z,axis=1)]
    r=ac/np.sqrt(np.maximum(cs[:,N-k]*(cs[:, -1:]-cs[:,k]),1e-30))
    b=r[:,1:-1]
    return np.max(np.where((b>=r[:,:-2])&(b>r[:,2:]),b,0),axis=1)

def measure(job):
    root,ref=job
    path=root/'ASAS_Final_Project_SoundFile'/ref['Group']/ref['File']
    x=read_audio(path)
    idx,z,db=get_frames(x)
    power=abs(np.fft.rfft(z*W))**2
    m,cov,centers=map(np.asarray,zip(*(ranked_bands(p) for p in power)))
    a,e=lpc.analyze(z)
    assert len(idx)==int(ref['ActiveFrames']) and med(m)==float(ref['M90'])
    assert abs(med(e)-float(ref['LPC_Error_dB']))<1e-6
    r=periodicity(z)
    top=db>=-10
    b=power[:,LO:HI+1]
    low_share=power[:,LO:1+int(200*N/SR)].sum(1)/b.sum(1)
    mid=power[:,int(np.ceil(200*N/SR)):HI+1]
    m200=[ranked_bands(np.r_[np.zeros(LO),v])[0] for v in mid]
    row=dict(group=ref['Group'],file=ref['File'],source=ref['File'].split('-')[1],prediction=ref['Prediction'],
        frames=len(idx),m90=med(m),lpc_db=med(e),band2=med(cov[:,1]),band5=med(cov[:,4]),band8=med(cov[:,6]),
        m90_loud=med(m[top]),band5_loud=med(cov[top,4]),lpc_loud_db=med(e[top]),m90_200hz=med(m200),low_share=med(low_share),
        acf=med(r),acf_pass=np.mean(r>=.70),acf_loud_pass=np.mean(r[top]>=.7),acf_narrow_pass=np.mean(periodicity(z,150,1000)>=.7))
    # Same free-peak synthesis, LPC and scoring convention as the crow experiment.
    peaks=track_peaks(power,centers)[:,:8]
    ya=resynthesize(x,idx,z,{'A8':peaks})['A8']
    starts=idx*HOP
    den=np.zeros_like(x)
    for s in range(0,len(x)-N+1,HOP): den[s:s+N]+=W
    den=np.maximum(den,1e-8)
    floor=1e-7*b.max(1,keepdims=True)
    refenv=lpc._smoothed_db(power)
    def metrics(y):
        fit=1-np.sum((x-y)**2)/np.sum(x*x)
        y=y*np.sqrt(np.sum(x*x)/np.sum(y*y))
        f=np.lib.stride_tricks.sliding_window_view(y,N)[::HOP][idx]
        q=abs(np.fft.rfft((f-f.mean(1,keepdims=True))*W))**2
        spec=q[:,LO:HI+1]
        delta=10*np.log10(np.maximum(spec,floor)/np.maximum(b,floor))
        lsd=np.sqrt(np.mean(delta**2,axis=1)).mean()
        env=np.std(lpc._smoothed_db(q)-refenv,axis=1).mean()
        sc=np.sqrt(np.sum((np.sqrt(spec)-np.sqrt(b))**2)/np.sum(b))
        return fit,lsd,env,sc
    av=metrics(ya)
    seed=zlib.crc32((path.name+'/A').encode())
    sv=[]
    for j in range(3):
        noise=np.random.default_rng(seed+j).standard_normal(len(x)+N)
        ys=lpc._filter(a,noise,starts,z,den)
        sv.append(metrics(ys))
    sv=np.array(sv)
    for key,p,q in zip(('wavefit','lsd_db','env_db','sc'),av,med(sv,axis=0)):
        assert np.isfinite(p) and np.isfinite(q)
        row['A8_'+key]=p
        row['S24_'+key]=q
    row['lsd_S_wins_3seeds']=sum(sv[:,1]<av[1])
    row['sc_A_wins_3seeds']=sum(sv[:,3]>av[3])
    return row

def main():
    root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
    with (root/'median-480'/'recordings.csv').open(encoding='utf-8-sig') as fp:
        refs=[x for x in csv.DictReader(fp) if x['Group'] in GROUPS]
    assert len(refs)==160
    rows=[]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for i,r in enumerate(pool.map(measure,[(root,x) for x in refs]),1):
            rows.append(r)
            if i%20==0: print(i,r['group'],flush=True)
    write_csv(HOME/'per_file.csv',rows)
    summary=[]
    for g in GROUPS:
        v=[r for r in rows if r['group']==g]
        assert len(v)==40
        row=dict(group=g,files=len(v),sources=len({r['source'] for r in v}),
                 a_votes=sum(r['prediction']=='Additive' for r in v),
                 a_wins_sc=sum(r['A8_sc']<r['S24_sc'] for r in v),
                 s_wins_lsd=sum(r['A8_lsd_db']>r['S24_lsd_db'] for r in v),
                 s_wins_env=sum(r['A8_env_db']>r['S24_env_db'] for r in v))
        row.update({k:med([r[k] for r in v]) for k in list(rows[0])[4:-2]})
        summary.append(row)
        print(row)
    write_csv(HOME/'summary.csv',summary)

if __name__=='__main__': main()

