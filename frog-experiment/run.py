"""Run the frog experiment and save tables and three control signals."""
from pathlib import Path
import argparse
import numpy as np
from envelope import (BASE,OUT,FS,N,HOP,W,STEP,MS,read,save_audio,read_csv,
                      write_csv,frames,detect,rms,coverage,synth)
from spectral import measure

SETTINGS = {"main":{}, "rms_2ms":{"width":88}, "rms_6ms":{"width":264},
            "acf_030":{"cutoff":.30}, "acf_050":{"cutoff":.50},
            "gate_15":{"threshold":-15}, "gate_25":{"threshold":-25},
            "tolerance_15":{"tol":.15},"tolerance_25":{"tol":.25},
            "min_5":{"min_peaks":5},"min_8":{"min_peaks":8}}
WIN = [2048,1024,512,176]

def diagnose(x, starts):
    """Additional selection-order control. Does not replace the original M90."""
    z = np.lib.stride_tricks.sliding_window_view(x,N)[starts]
    f = np.fft.rfftfreq(N,1/FS)
    use = (f>=80)&(f<=10000)
    f = f[use]
    p = abs(np.fft.rfft((z-z.mean(axis=1,keepdims=True))*np.hanning(N),axis=1)[:,use])**2
    p /= p.sum(axis=1,keepdims=True)
    wide = p[:,(abs(f-1300)<=250)|(abs(f-2600)<=250)].sum(axis=1)
    counts = []
    for row in p:
        total = 0.
        n = 0
        while total<.9:
            k = int(row.argmax())
            view = row[max(0,k-2):k+3]
            total += view.sum()
            view[:] = 0
            n += 1
        counts.append(n)
    return dict(residual_first=float(np.median(counts)),wide_share=float(np.median(wide)))

def extract(name,x):
    active = frames(x)
    spectrum = measure(x)
    assert len(active)==spectrum["active_frames"]
    info,e,t,w,groups = detect(x)
    row = dict(file=name,**spectrum,**diagnose(x,active),**info)
    peaks, windows = [], []
    for i,g in enumerate(groups,1):
        for j,k in enumerate(g):
            peaks.append(dict(file=name,train=i,peak=j+1,sample=int(t[k]),time_s=t[k]/FS,
                              height=e[(t[k]-W//2)//STEP],fwhm_ms=w[k],
                              prev_gap_ms=(t[k]-t[g[j-1]])*MS if j else None))
    for n in WIN:
        c = coverage(active,t,groups,n)
        n1,n2 = int(sum(c>=1)),int(sum(c>=2))
        row[f"hit_{n}"] = n1
        row[f"multi_{n}"] = n2
        row[f"multi_of_active_{n}"] = n2/len(c) if groups else None
        row[f"multi_of_hit_{n}"] = n2/n1 if n1 else None
        if n==N:
            for start,count in zip(active,c):
                windows.append(dict(file=name,frame=int(start//HOP+1),start_sample=int(start),
                                    center_s=(start+N//2)/FS,peaks=int(count)))
        else:
            for win,count in zip(windows,c):
                win[f"peaks_{n}"] = int(count)
    return row, peaks, windows

def summary(rows,setting):
    pos = [r for r in rows if r['pulses']]
    sources = sorted(set(r['source'] for r in pos))
    def source_med(key):
        return np.median([np.median([r[key] for r in pos if r['source']==s]) for s in sources])
    return dict(setting=setting,acf_pass=sum(r['acf_pass'] for r in rows),accepted=len(pos),
                sources=len(sources),any_multi=sum(r['multi_2048']>0 for r in pos),
                n_lt_22=sum(r['period_ms']<22 for r in pos),
                near_22=sum(19.8<=r['period_ms']<=24.2 for r in pos),
                period_ms=np.median([r['period_ms'] for r in pos]),
                per_source_ms=source_med('period_ms'),
                fwhm_ms=np.median([r['fwhm_ms'] for r in pos]),
                multi_of_active=np.median([r['multi_of_active_2048'] for r in pos]),
                multi_of_hit=np.median([r['multi_of_hit_2048'] for r in pos]))

def run(root):
    OUT.mkdir(exist_ok=True)
    raw = root/"ASAS_Final_Project_SoundFile"/"frog"
    ref = {r["File"]:r for r in read_csv(root/"median-480"/"recordings.csv") if r["Group"]=="frog"}
    assert len(ref)==40 and set(ref)=={p.name for p in raw.glob("*.wav")}
    files, allpeaks, windows, tests = [],[],[],[]
    for name,old in sorted(ref.items()):
        x=read(raw/name)
        assert len(x)==5*FS
        row,pk,ww=extract(name,x)
        assert row["m90"]==float(old["M90"]) and row["active_frames"]==int(old["ActiveFrames"])
        row.update(source=name.split("-")[1],vote=old["Prediction"],lpc_db=float(old["LPC_Error_dB"]))
        files.append(row)
        allpeaks.extend(pk)
        windows.extend(ww)
        start=frames(x)
        for setting,kwargs in SETTINGS.items():
            info,e,t,w,groups = detect(x,**kwargs)
            c=coverage(start,t,groups,N)
            n1,n2=int(sum(c>=1)),int(sum(c>=2))
            tests.append(dict(file=name,source=row['source'],setting=setting,**info,
                              multi_2048=n2,multi_of_active_2048=n2/len(c) if groups else None,
                              multi_of_hit_2048=n2/n1 if n1 else None))
    agg = [summary([r for r in tests if r["setting"]==s],s) for s in SETTINGS]
    for key,rows in [('files',files),('peaks',allpeaks),('frames',windows),
                     ('sensitivity',tests),('summary',agg)]:
        write_csv(OUT/(key+'.csv'),rows)
    print(agg[0])
    controls, contrast, shifts = [],[],[]
    for name,x in [('continuous',synth(pulse=False)),('pulsed',synth()),('smoothed',synth(smooth=True))]:
        path = OUT/(name+".wav")
        save_audio(path,x)
        x = read(path)
        row,pk,ww=extract(path.name,x)
        controls.append(row)
        if name=='pulsed':
            write_csv(OUT/'control_peaks.csv',pk)
            write_csv(OUT/'control_frames.csv',ww)
            assert len(pk)==36 and abs(row["period_ms"]-22)<.25
            for offset in range(0,512,64):
                z = np.r_[np.zeros(offset),x]
                shifts.append(dict(offset_samples=offset,**measure(z),**diagnose(z,frames(z))))
        else:
            assert len(pk)==0
        for n in [W,N]:
            for step in [STEP,HOP]:
                e = rms(x,n,step)
                t=(np.arange(len(e))*step+n/2)*MS
                p,q = np.percentile(e[(t>=160)&(t<820)],[5,95])
                contrast.append(dict(file=path.name,width=n,step=step,p05=p,p95=q,contrast=(q-p)/(q+p)))
    write_csv(OUT/'controls.csv',controls)
    write_csv(OUT/'contrast.csv',contrast)
    write_csv(OUT/'alignment.csv',shifts)
    # Same carrier in both listening examples, varied RMS window only.
    example=next(r for r in files if r['file']=='1-15689-A-4.wav')
    x=read(raw/example['file'])
    idx=np.arange(len(x))
    tone=np.sin(2*np.pi*example['main_hz']*idx/FS)
    fade=np.clip(np.minimum(idx,len(x)-1-idx)/(.005*FS),0.,1.)
    listening=[]
    for width in (W,N):
        e=rms(x,width,STEP)
        env=np.interp(idx,np.arange(len(e))*STEP+width//2,e)
        v=tone*env*fade
        v *= np.sqrt(np.mean(x*x)/np.mean(v*v))
        name=f'demo_{width}.wav'
        save_audio(OUT/name,v)
        v=read(OUT/name)
        listening.append(dict(file=name,width=width,carrier_hz=example['main_hz'],
                              rms=np.sqrt(np.mean(v*v)),**detect(v)[0]))
    write_csv(OUT/'listening.csv',listening)
    print("Matched original frames and M90 for 40 WAVs. Outputs:",OUT)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=BASE.parent)
    run(parser.parse_args().root)

