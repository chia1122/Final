"""Exploratory selection by 4.5–5.5 kHz power only, never by the outcome M90."""
from cricket_experiment import (read_wav, spectra, F, REF, H, N, SR, np, ROOT, OUT,
                                read_csv,write_csv)


def strongest_run(idx,power,threshold):
    keep=np.flatnonzero(power>=power.max()*10**(threshold/10))
    runs=np.split(keep,np.flatnonzero(np.diff(idx[keep])>1)+1)
    return max((z for z in runs if len(z)>=3),key=lambda z:power[z].sum(),default=None)


def main():
    intervals=[]
    files=read_csv(OUT/'per_file.csv')
    frames=read_csv(OUT/'per_frame.csv')
    counts=[]
    for item in files:
        name=item['file']
        rows=[r for r in frames if r['file']==name]
        peak=np.array([float(r['peak_Hz']) for r in rows])
        counts.append(dict(file=name, **{'within_'+str(w)+'Hz':np.mean(abs(peak-5000)<=w)
                                          for w in (250,500,1000)}))
        if float(item['peak_at_5k_rate'])<=.5:
            continue
        x,_=read_wav(ROOT/'ASAS_Final_Project_SoundFile'/'crickets'/name)
        idx,_,b,_=spectra(x)
        ref=b[:,REF].sum(axis=1)
        assert np.array_equal(F[b.argmax(axis=1)],peak)
        for limit in (None,-10,-6,-3):
            j=np.arange(len(idx)) if limit is None else strongest_run(idx,ref,limit)
            rec=dict(file=name,threshold_dB='full' if limit is None else limit,
                     frames=0 if j is None else len(j))
            if j is not None:
                rec.update(start_s=0 if limit is None else idx[j[0]]*H/SR,
                           end_s=5 if limit is None else (idx[j[-1]]*H+N)/SR,
                           peak_Hz=np.median(peak[j]),peak_iqr_Hz=np.ptp(np.percentile(peak[j],[25,75])),
                           share_5k=np.median(ref[j]/b[j].sum(axis=1)))
                for col in ('original','residual','minimum'):
                    rec[col]=np.median([float(rows[q][col]) for q in j])
            intervals.append(rec)
    write_csv(OUT/'events.csv',intervals)
    write_csv(OUT/'frequency_sensitivity.csv',counts)


if __name__=='__main__':
    main()

