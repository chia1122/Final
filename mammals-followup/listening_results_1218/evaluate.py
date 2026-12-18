"""Re-score the exact embedded WAV stimulus for each validated blind-listening rating."""
import sys, csv, json,base64,hashlib,io,wave,statistics as st
from pathlib import Path
from itertools import combinations
from datetime import datetime
dest=Path(__file__).resolve().parent
home=dest.parent
sys.path.insert(0,str(home))
from core import SR,N,HOP,W,LO,HI,np,write_csv,get_frames
def read_csv(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
source=Path(sys.argv[1])
allrows=read_csv(source)
assert len(allrows)==48 and len({r['session'] for r in allrows})==1
models=('A8','H12','N24','P24','HY')
keys=models+('ref',)
page=(home/'ASAS_mammals_blind.html').read_text(encoding='utf-8')
audio={s['id']:s for s in json.loads(page.split('<script id="stimuli" type="application/json">')[1].split('</script>')[0])}
trials=read_csv(home/'results'/'trials.csv')
observed=[]; details=[]; compare=[]
def load(t,k):
    raw=base64.b64decode(audio[t]['audio'][k].split(',')[1],validate=True)
    assert (home/'listening_wav'/f'{t}_{k}.wav').read_bytes()==raw
    with wave.open(io.BytesIO(raw)) as f:
        assert (f.getnchannels(),f.getframerate(),f.getnframes(),f.getsampwidth())==(1,SR,220500,2)
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(float)/32768
def power(x,idx):
    z=np.lib.stride_tricks.sliding_window_view(x,N)[::HOP][idx]
    return np.abs(np.fft.rfft((z-z.mean(axis=1,keepdims=True))*W))[:,LO:HI+1]**2
for tr in trials:
    t=tr['id']
    rec={r['model']:r for r in allrows if r['id']==t}
    assert set(rec)==set(keys) and {r['label'] for r in rec.values()}==set('ABCDEF')
    assert all(r['group']==tr['group']==audio[t]['group'] and r['file']==tr['file']==audio[t]['file'] for r in rec.values())
    assert len({r['trial'] for r in rec.values()})==len({r['ref_plays'] for r in rec.values()})==1
    score={m:int(rec[m]['score']) for m in keys}
    assert all(0<=v<=100 for v in score.values())
    x=load(t,'ref')
    idx=get_frames(x)[0]
    ref=power(x,idx)
    floor=1.e-7*ref.max(1,keepdims=True)
    sc={};lsd={}
    for k in keys:
        y=load(t,k)
        y*=np.linalg.norm(x)/np.linalg.norm(y)
        p=power(y,idx)
        sc[k]=float(np.sqrt(np.sum((np.sqrt(p)-np.sqrt(ref))**2)/ref.sum()))
        lsd[k]=float(np.sqrt(np.mean((10*np.log10(np.maximum(p,floor)/np.maximum(ref,floor)))**2,axis=1)).mean())
    assert sc['ref']==lsd['ref']==0
    best=max(models,key=score.get)
    assert sum(score[k]==score[best] for k in models)==1
    msc=min(models,key=sc.get);mlsd=min(models,key=lsd.get)
    ab='Additive' if score['A8']>score['N24'] else 'Subtractive' if score['N24']>score['A8'] else 'Tie'
    one=dict(id=t,trial=int(rec['ref']['trial']),group=tr['group'],original=tr['prediction'],**score,best=best,min_sc=msc,min_lsd=mlsd,ab=ab,ab_agrees=ab==tr['prediction'])
    for metric,obj in [('sc',sc),('lsd',lsd)]:
        a=[(score[k]-score[l])*(obj[k]-obj[l]) for k,l in combinations(models,2)]
        one[metric+'_concordant']=sum(j<0 for j in a)
        one[metric+'_valid']=sum(j!=0 for j in a)
    observed.append(one)
    for k in keys:
        r=rec[k]
        details.append(dict(trial=r['trial'],id=t,group=tr['group'],file=r['file'],label=r['label'],model=k,
                score=score[k],plays=r['plays'],reference_plays=r['ref_plays'],
                highest_synthesis=int(k==best),sc=round(sc[k],6),lsd_db=round(lsd[k],6),lowest_synthesis_sc=int(k==msc),lowest_synthesis_lsd=int(k==mlsd),
                original_vote=tr['prediction'],A8_vs_N24=ab,A8_vs_N24_agrees=int(ab==tr['prediction'])))
    print(t,one['trial'],tr['group'],score,'best',best,'min_sc',msc,'min_lsd',mlsd,'agree',ab==tr['prediction'])
    print([(m,round(sc[m],3),round(lsd[m],3)) for m in models])
assert sorted(x['trial'] for x in observed)==list(range(1,9))
write_csv(dest/'ASAS_mammals_listening_scores.csv',sorted(details,key=lambda r:(int(r['trial']),r['label'])))
write_csv(dest/'by_clip.csv',observed)
for k in keys:
    vals=[r[k] for r in observed]
    print(k,st.mean(vals),st.median(vals),'zeros',vals.count(0),'wins',sum(r['best']==k for r in observed))
for metric in ('sc','lsd'):
    print(metric,'TOP-1',sum(r['best']==r['min_'+metric] for r in observed),'agree',sum(r[metric+'_concordant'] for r in observed),'of',sum(r[metric+'_valid'] for r in observed))
print('AB',sum(r['ab_agrees'] for r in observed))
for k in models[:-1]:
    diffs=[r['HY']-r[k] for r in observed]
    print('HY vs',k,sum(d>0 for d in diffs),sum(d==0 for d in diffs),'mean',st.mean(diffs))
for row in read_csv(dest/'sessions.csv'):
    sub=[r for r in observed if row['group']=='all' or r['group']==row['group']]
    assert all(st.mean(r[k] for r in sub)==float(row[k]) for k in keys)
