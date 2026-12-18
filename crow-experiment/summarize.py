"""Summaries, sensitivity checks and fully specified synthetic controls."""
from experiment import (OUT, HERE, SR, N, HOP, W, LO, HI, np, CASE, SHOW,
                        get_frames, ranked_bands, read_audio)
from pitch import quantify, autocorrelation, center
import pandas as pd

def read(name):
    return pd.read_csv(OUT/(name+'.csv'))

def save(name, rows):
    pd.DataFrame(rows).to_csv(OUT/(name+'.csv'),index=False,encoding='utf-8-sig',float_format='%.11g')

def cohort():
    full,clips=read('full'),read('clips')
    return full,clips,pd.concat([full,clips.loc[clips.kind!='first2']],ignore_index=True)

def desc(a):
    a=a.dropna()
    return dict(n=len(a),q1=a.quantile(.25),median=a.median(),q3=a.quantile(.75)) if len(a) else dict(n=0,q1=np.nan,median=np.nan,q3=np.nan)

def summarize():
    full,clips,allrows=cohort()
    sums=[]
    for df,label in [(allrows,'signal'),(pd.concat([read('full_models'),read('clips_models')]),'synthesis')]:
        for (group,kind),subset in df[df.kind!='first2'].groupby(['group','kind']):
            blocks=[('',subset)] if label=='signal' else subset.groupby('method')
            for method,d in blocks:
                fields=d.select_dtypes('number').columns.difference(['source','start_s','end_s','seed'])
                for unit,block in [('file',d),('source',d.groupby('source')[list(fields)].median())]:
                    for field in fields:
                        sums.append(dict(group=group,kind=kind,unit=unit,method=method,
                                         metric=field,**desc(block[field])))
    save('summary',sums)
    # Paired differences use the intersection of available measurements.
    pairs=[]; deltas=[]
    a=full[full.group=='crow'].set_index('file')
    fields=['M90','LPC_Error_dB','acf_2048','her12_all','her12_good','gain12_all','fit_A1','fit_A2','fit_A4']
    for kind,b in clips[clips.kind!='first2'].groupby('kind'):
        b=b.set_index('file')
        parent=a.loc[b.index]
        changes=b[fields]-parent[fields]
        part=changes.assign(source=b.source,kind=kind,A_vote=parent.vote,slice_vote=b.vote,flip=(b.vote!=parent.vote).astype(int))
        deltas.extend(part.reset_index().to_dict('records'))
        for k in fields:
            ix=changes[k].dropna().index
            v=changes.loc[ix,k]
            sources=v.groupby(b.loc[ix,'source']).median() if len(ix) else v
            pairs.append(dict(kind=kind,metric=k,full_median=parent.loc[ix,k].median() if len(ix) else np.nan,
                              slice_median=b.loc[ix,k].median() if len(ix) else np.nan,
                              n_up=(v>0).sum(),n_down=(v<0).sum(),n_sources=len(sources),
                              source_delta=sources.median() if len(sources) else np.nan,**desc(v)))
    save('paired_summary',pairs)
    save('paired_changes',deltas)
    comparison=[]
    for g,f in full.groupby('group'):
        m=read('full_models')
        for score in ['fit','fit_rms','LSD_dB','envelope_dB']:
            t=m[m.group==g].pivot(index='file',columns='method',values=score)
            # Smaller is better in this transformed table.
            if score.startswith('fit'): t=-t
            for vote,block in list(f.groupby('vote'))+[('all',f)]:
                r=t.loc[block.file]
                best=r[list(SHOW[1:])].idxmin(axis=1)
                comparison.append(dict(group=g,vote=vote,metric=score,n=len(r),
                    S1_beats_A2=(r.S1<r.A2).sum(),S1_beats_Free8=(r.S1<r.Free8).sum(),
                    S1_beats_S2=(r.S1<r.S2).sum(),H1_beats_S1=(r.H1<r.S1).sum(),
                    best_S_beats_best_A=(r[['S1','S2']].min(axis=1)<r[['A1','A2','A3','A4']].min(axis=1)).sum(),
                    **{'wins_'+k:(best==k).sum() for k in SHOW[1:]}))
    save('vote_check',comparison)
    assoc=[]
    for g,f in full.groupby('group'):
        for k in ['acf_2048','her12_all','acf2048_diff_Hz','fit_A2','fit_A4']:
            t=f[['M90',k]].dropna()
            assoc.append(dict(group=g,metric=k,n=len(t),spearman_M90=t.rank().corr().iloc[0,1]))
    save('correlations',assoc)

def context():
    # Same active grid as A. The 2 s comparison in clips.csv instead re-crops.
    frames=read('full_frames')
    c=frames[frames.file==CASE].copy()
    x=read_audio(HERE.parent/'ASAS_Final_Project_SoundFile'/'crow'/CASE)
    idx,z,db=get_frames(x)
    assert np.allclose(idx+1,c.frame_1based)
    q=abs(np.fft.rfft(z*W))[:,LO:HI+1]**2
    f=np.fft.rfftfreq(N,1/SR)[LO:HI+1]
    c['power_80_300']=q[:,f<=300].sum(1)/q.sum(1)
    c['peak_Hz']=f[q.argmax(1)]
    save('case_timeline',c[['frame_1based','center_s','dB','M90','power_80_300','peak_Hz']])
    print('Case timeline medians',c.groupby(c.center_s<2)[['M90','power_80_300','peak_Hz']].median())
    # Sensitivity of the analysis to using the original, unmodified reference grid.
    check=[]
    for _,r in read('clips').iterrows():
        a=frames[frames.file==r.file]
        use=a[(a.center_s>=r.start_s+N/(2*SR)-1e-8)&(a.center_s<=r.end_s-N/(2*SR)+1e-8)]
        if len(use):
            check.append(dict(file=r.file,kind=r.kind,active=len(use),M90=use.M90.median(),
                              LPC_Error_dB=use.LPC_Error_dB.median(),acf_2048=(use.r_2048>=.7).mean(),her12_all=use.her12.median()))
        else:
            check.append(dict(file=r.file,kind=r.kind,active=0))
    save('fixed_grid',check)

def controls():
    # Known generative mechanisms. Same tone levels; the noise is band-limited
    # to the analysis range before matching the time-domain RMS of the tones.
    t=np.arange(2*SR)/SR
    rng=np.random.default_rng(843)
    u=np.fft.rfft(rng.normal(size=len(t)))
    hz=np.fft.rfftfreq(len(t),1/SR)
    u[(hz<80)|(hz>10000)]=0
    noise=np.fft.irfft(u)
    noise/=np.std(noise)
    rows=[]
    for label,h,depth,snr in [('static2',2,0,None),('static6',6,0,None),('static12',12,0,None),
                              ('fm6',6,70,None),('mix6',6,0,0),('noise',0,0,None)]:
        true=400+depth*np.sin(2*np.pi*10*t)
        phase=2*np.pi*np.cumsum(true)/SR
        x=sum((np.sin(k*phase+.31*k*k) for k in range(1,h+1)),np.zeros_like(t))
        if h: x/=np.std(x)
        if snr is not None or h==0: x+=noise
        idx,z,db=get_frames(x)
        power=abs(np.fft.rfft(z*W))**2
        m=np.array([ranked_bands(p)[0] for p in power])
        r={}; frame={}
        pitch,ok=quantify(idx,z,power,m,r,frame)
        rows.append(dict(signal=label,harmonics=h,depth_Hz=depth,snr_dB=snr,M90=np.median(m),
                      **{k:r[k] for k in ('acf_2048','acf_1024','acf_512','yin_2048','her12_all','shift12_all')}))
    save('synthetic_controls',rows)
    print(pd.DataFrame(rows).round(3).to_string(index=False))

if __name__=='__main__':
    summarize()
    context()
    controls()

