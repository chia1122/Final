"""Run the same sinusoidal models on both ESC-50 classes, without changing source files."""
from pathlib import Path
import sys, csv, argparse
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rooster-experiment"))
from rooster_experiment import (np, N, SR, HOP, W, LO, HI, BIN, read_audio, write_audio,
                               get_frames, pitch, ranked_bands, track_peaks, harmonics,
                               resynthesize, matched_fit, ranks, write_csv)

OUT=HERE/"results"
GROUPS=("rooster","hen")

def read_csv(path):
    with path.open(encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp))

def med(a):
    v=np.array(a,dtype=float)
    return np.nanmedian(v) if np.isfinite(v).any() else np.nan

def analyze(path,base,save=None):
    x=read_audio(path)
    assert len(x)==SR*5
    idx,z,db=get_frames(x)
    p=abs(np.fft.rfft(z*W))**2
    m,coverage,centers=map(np.asarray,zip(*(ranked_bands(v) for v in p)))
    assert len(m)==int(base["ActiveFrames"]) and np.median(m)==float(base["M90"]),path
    peaks=track_peaks(p,centers)
    f0,q=pitch(z)
    good=q>=.7
    e0,e1=harmonics(p,f0)
    bands=p[:,LO:HI+1]
    low=p[:,LO:int(200/BIN)+1].sum(1)/bands.sum(1)
    freqs={"harm2":f0[:,None]*[1,2],"harm5":f0[:,None]*np.arange(1,6),
           **{f"free{k}":peaks[:,:k] for k in (2,5,10)}}
    wav=resynthesize(x,idx,z,freqs)
    row=dict(group=base["Group"],file=path.name,source=path.stem.split("-")[1],
             active=len(m),M90=med(m),LPC_dB=float(base["LPC_Error_dB"]),
             additive=int(base["Prediction"]=="Additive"),good_n=good.sum(),periodic=good.mean(),
             f0_Hz=med(f0[good]) if good.sum()>=10 else np.nan,
             f0f1_good=med((e0+e1)[good]) if good.sum()>=10 else np.nan,
             f0f1_all=med(e0+e1),low80_200=med(low),peak_Hz=med(peaks[:,0]),
             band2=med(coverage[:,1]),band5=med(coverage[:,4]),band10=med(coverage[:,9]))
    row.update({key:1-np.sum((x-y)**2)/np.sum(x*x) for key,y in wav.items()})
    # Score the same complete 5 seconds, including both Fourier sides via weights.
    freq=np.fft.rfftfreq(len(x),1/SR)
    weight=np.full(len(freq),2.)
    weight[[0,-1]]=1.
    fft_energy=weight*abs(np.fft.rfft(x))**2
    fft_err=weight*abs(np.fft.rfft(x-wav["free5"]))**2
    assert abs(row["free5"]-(1-fft_err.sum()/fft_energy.sum()))<1e-9
    in_band=(freq>=80)&(freq<=10000)
    row["below80"]=fft_energy[freq<80].sum()/fft_energy.sum()
    row["bandlimited5"]=1-fft_err[in_band].sum()/fft_energy[in_band].sum()
    row["matched5"]=matched_fit(wav["free5"],idx,z,p)
    # Keep the same synthesized signal. Only change the frame subset used for scoring.
    estimate=np.lib.stride_tricks.sliding_window_view(wav["free5"],N)[::HOP][idx]
    error=(z-estimate+estimate.mean(axis=1,keepdims=True))*W
    resid=abs(np.fft.rfft(error))**2
    fit_frame=1-resid[:,LO:HI+1].sum(1)/bands.sum(1)
    assert abs(np.median(fit_frame)-row["matched5"])<1e-9
    for name,mask in (("periodic",good),("other",~good)):
        for key,vals in (("M90",m),("matched5",fit_frame),("band5",coverage[:,4])):
            row[f"{key}_{name}"]=med(vals[mask]) if mask.sum()>=10 else np.nan
    row["gain_2to5"]=row["free5"]-row["free2"]
    row["gain_5to10"]=row["free10"]-row["free5"]
    if save is not None:
        save.mkdir(exist_ok=True,parents=True)
        waves={"original":x,**wav}
        gain=.92/max(np.abs(y).max() for y in waves.values())
        for name,y in waves.items():
            write_audio(save/(name+".wav"),gain*y)
        return row
    sens=[]
    for min_db,th,lo,hi in [(-30,.7,150,1000),(-30,.6,150,1000),(-30,.8,150,1000),
                            (-30,.7,100,1500),(-20,.7,150,1000),(-15,.7,150,1000),(-10,.7,150,1000)]:
        f,t=(f0,q) if lo==150 else pitch(z,lo,hi)
        take=db>=min_db
        valid=(t>=th)&take
        e=harmonics(p,f).sum(0)
        sens.append(dict(group=base["Group"],file=path.name,source=row["source"],min_dB=min_db,
                         min_corr=th,min_Hz=lo,max_Hz=hi,active=take.sum(),good_n=valid.sum(),
                         periodic=valid.sum()/take.sum(),M90=med(m[take]),low80_200=med(low[take]),
                         band5=med(coverage[take,4]),matched5=med(fit_frame[take]),
                         M90_periodic=med(m[valid]) if valid.sum()>=10 else np.nan,
                         matched5_periodic=med(fit_frame[valid]) if valid.sum()>=10 else np.nan,
                         f0_Hz=med(f[valid]) if valid.sum()>=10 else np.nan,
                         f0f1_good=med(e[valid]) if valid.sum()>=10 else np.nan))
    frames=[dict(group=base["Group"],file=path.name,frame_1based=n+1,center_s=(n*HOP+N/2)/SR,
                 dB=db[i],M90=m[i],corr=q[i],is_periodic=int(good[i]),candidate_f0_Hz=f0[i],
                 peak_Hz=peaks[i,0],band5=coverage[i,4],f0_energy=e0[i],f1_energy=e1[i],
                 low80_200=low[i],matched5=fit_frame[i]) for i,n in enumerate(idx)]
    return row,sens,frames

def summarize(rows):
    out=[]
    sources={g:set(r["source"] for r in rows if r["group"]==g) for g in GROUPS}
    shared=sources["rooster"] & sources["hen"]
    print("Shared CLIP_ID:",sorted(shared))
    for g in GROUPS:
        files=[r for r in rows if r["group"]==g]
        keys=[k for k in files[0] if k not in ("group","file","source","additive")]
        for unit in ["file","source","source_exclusive"]:
            if unit=="file":
                data={k:np.array([r[k] for r in files]) for k in keys}
            else:
                ids=sorted(sources[g]-(shared if unit=="source_exclusive" else set()))
                data={k:np.array([med([r[k] for r in files if r["source"]==s]) for s in ids]) for k in keys}
            for k,v in data.items():
                q1,v0,q3=np.nanpercentile(v,[25,50,75])
                out.append(dict(group=g,unit=unit,metric=k,n=np.isfinite(v).sum(),q1=q1,value=v0,q3=q3))
            for k in ["free5","matched5"]:
                rho=np.corrcoef(ranks(data["M90"]),ranks(data[k]))[0,1]
                out.append(dict(group=g,unit=unit,metric="rho_M90_"+k,n=len(data[k]),q1="",value=rho,q3=""))
            print(g,unit,len(data["free5"]),"M90, periodic, f0, free2, free5, free10:",
                  [round(med(data[k]),4) for k in ["M90","periodic","f0_Hz","free2","free5","free10"]])
    return out

def main(root):
    OUT.mkdir(exist_ok=True)
    base={r["File"]:r for r in read_csv(root/"median-480"/"recordings.csv") if r["Group"] in GROUPS}
    prior=root/"rooster-experiment"/"results"/"per_file.csv"
    old={r["file"]:r for r in read_csv(prior)} if prior.exists() else {}
    rows,tests,frames=[],[],[]
    paths={}
    for g in GROUPS:
        batch=sorted((root/"ASAS_Final_Project_SoundFile"/g).glob("*.wav"))
        assert len(batch)==40
        for path in batch:
            paths[path.name]=path
            row,s,f=analyze(path,base[path.name])
            if g=="rooster" and old:
                for k in ["free2","free5","free10","harm2","harm5"]:
                    assert abs(row[k]-float(old[path.name]["fit_"+k]))<1e-8
            rows.append(row)
            tests.extend(s)
            frames.extend(f)
            if len(rows)%10==0: print(len(rows),"/ 80 recordings done",flush=True)
    write_csv(OUT/"per_file.csv",rows)
    write_csv(OUT/"summary.csv",summarize(rows))
    write_csv(OUT/"sensitivity.csv",tests)
    write_csv(OUT/"per_frame.csv",frames)
    demos=[]
    for g in GROUPS:
        rs=[r for r in rows if r["group"]==g]
        target=med([r["free5"] for r in rs])
        # The two middle scores are equidistant. Use the lower one in each class.
        pick=sorted(rs,key=lambda r:(r["free5"],r["file"]))[19]
        name=pick["file"]
        demo=analyze(paths[name],base[name],OUT/g)
        assert abs(demo["free5"]-pick["free5"])<1e-8
        demos.append(demo)
        print("Example:",name,pick["free5"],"group median",target)
    write_csv(OUT/"examples.csv",demos)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",type=Path,default=HERE.parent)
    main(ap.parse_args().root)
