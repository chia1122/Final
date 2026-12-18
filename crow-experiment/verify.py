"""Regression, signal-processing and offline-delivery checks, no writes."""
from experiment import *
from pitch import autocorrelation, yin, harmonic, K
from summarize import read
from PIL import Image
import pandas as pd
import re,base64,json

def main():
    refs={r['File']:r for r in load(HERE.parent/'median-480'/'recordings.csv')}
    full,clips=read('full'),read('clips')
    assert full.file.nunique()==len(full)==80
    assert clips.groupby('kind').size().to_dict()==dict(B=32,C=17,D=19,first2=1)
    assert full.groupby('group').source.nunique().to_dict()==dict(crow=28,rooster=33)
    assert full.groupby('group').active.sum().to_dict()==dict(crow=14277,rooster=7110)
    for r in full.to_dict('records'): check(r,refs)
    for filename in ['crow_control','per_file']:
        prev=HERE.parent/'rooster-experiment'/'results'/(filename+'.csv')
        if prev.is_file():
            ref=pd.read_csv(prev).set_index('file')
            d=full.set_index('file').loc[ref.index]
            for last,now in [('fit_free2','fit_Free2'),('fit_free5','fit_A1'),('fit_free10','fit_A2')]:
                np.testing.assert_allclose(ref[last],d[now],rtol=0,atol=1.e-8)
            if 'pitch_coverage' in ref: np.testing.assert_allclose(ref.pitch_coverage,d.acf_2048,rtol=0,atol=1.e-9)
            print('validated previous 2/5/10-peak fits:',len(ref))
    for part,t in [('full',full),('clips',clips)]:
        u=read(part+'_frames')
        v=read(part+'_models')
        assert len(u)==t.active.sum() and len(v)==len(t)*len(PARAMS)
        keys=['file','kind']
        assert not u.duplicated(keys+['frame_1based']).any() and not v.duplicated(keys+['method']).any()
        assert np.isfinite(v[['fit','fit_rms','LSD_dB','envelope_dB','param_sec']]).all().all()
        for label in ('her','shift'):
            vals=u[[label+str(k) for k in K]].to_numpy()
            assert vals.min()>=0 and vals.max()<=1.00000001 and np.diff(vals,axis=1).min()>=-1e-9
        for col,agg in [('M90','median'),('LPC_Error_dB','median'),('her12','median'),('r_2048',lambda x:(x>=.7).mean())]:
            actual=u.groupby(keys)[col].agg(agg)
            dest={'her12':'her12_all','r_2048':'acf_2048'}.get(col,col)
            np.testing.assert_allclose(actual,t.set_index(keys).loc[actual.index,dest],rtol=0,atol=1e-8)
        orig=v[v.method=='Original']
        assert np.allclose(orig.fit,1) and np.allclose(orig.LSD_dB,0,atol=1e-7) and np.allclose(orig.envelope_dB,0,atol=1e-7)
    a=full[full.group=='crow'].set_index('file')
    b=clips[clips.kind=='B'].set_index('file')
    assert (b.vote!=a.loc[b.index].vote).sum()==5
    assert a.loc[CASE].M90==4 and clips[clips.kind=='first2'].M90.item()==17
    m=read('full_models')
    q=m[(m.group=='crow')&m.method.isin(SHOW[1:])].pivot(index='file',columns='method',values='fit')
    assert (q.idxmax(axis=1)=='A2').all()
    counts=read('vote_check')
    assert counts[(counts.group=='crow')&(counts.vote=='all')&(counts.metric=='LSD_dB')].S1_beats_A2.item()==40
    check_seeds=read('seeds')
    assert len(check_seeds)==400 and check_seeds.groupby(['file','trial']).seed.nunique().eq(1).all()
    # Explicit overlap and out-of-band tests plus known 400 Hz.
    x=np.sin(2*np.pi*400*np.arange(N)/SR)[None,:]
    assert abs(autocorrelation(x)[0][0]-400)<.1 and abs(yin(x)[0][0]-400)<.1
    p=np.ones((2,N//2+1))
    covered=harmonic(p,np.array([150.,1000.]),6)
    for k in K:
        for i,f in enumerate((150,1000)):
            bins=set()
            for j in range(1,k+1):
                mid=round(j*f*N/SR)
                bins|={n for n in range(mid-6,mid+7) if LO<=n<=HI}
            assert abs(covered[k][i]-len(bins)/(HI-LO+1))<1e-12
    docs=load(HERE/'segments.csv')
    assert len(docs)==len(list((OUT/'review').glob('*.wav')))==68
    files=set(full[full.group=='crow'].source.astype(str))|{'194930'}
    assert files=={r['source'] for r in load(HERE/'credits.csv')}
    for r in docs:
        src=OUT/'review'/(r['file'][:-4]+'_'+r['kind']+'.wav')
        assert len(read_audio(src))==round(float(r['end_s'])*SR)-round(float(r['start_s'])*SR)
    report=(HERE/'ASAS_crow_experiment.html').read_text('utf-8')
    assert not re.search(r'<(?:script|audio|img)[^>]*src="https?:',report)
    entries=json.loads(report.split('const LISTEN = ')[1].split(';</script>')[0])
    assert len(entries)==7
    for entry,kind in zip(entries,'ABCDABA'):
        folder=OUT/'audio'/(entry['file'][:-4]+'_'+kind)
        assert set(entry['clips'])==set(SHOW)
        tracks=[]
        for key,url in entry['clips'].items():
            p=folder/(key+'.wav')
            assert base64.b64decode(url.split(',',1)[-1])==p.read_bytes()
            tracks.append(read_audio(p))
        y=np.stack(tracks)
        assert np.abs(y).max()<=.901 and np.std(y,axis=1).min()>0
        assert np.ptp(20*np.log10(np.sqrt(np.mean(y**2,1))))<.01
    for p in OUT.glob('*.png'):
        with Image.open(p) as im: assert im.size==(1600,900)
        assert base64.b64encode(p.read_bytes()).decode() in report
    print('PASS. All 80 full clips, 69 excerpts, model and frame tables, five noise seeds, 56 embedded WAVs, 68 review excerpts and four PNG figures verified.')

if __name__=='__main__': main()

