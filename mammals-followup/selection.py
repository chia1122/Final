"""Selection check: same full-recording reference grid and original thresholds."""
from core import np, SR, N, HOP, W, get_frames, ranked_bands, read_audio, write_csv
import lpc,csv,sys
from pathlib import Path
HOME=Path(__file__).resolve().parent
def main():
    root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
    with (HOME/'per_file.csv').open(encoding='utf-8-sig') as fp:
        data=list(csv.DictReader(fp))
    out=[]
    for r in data:
        x=read_audio(root/'ASAS_Final_Project_SoundFile'/r['group']/r['file'])
        idx,z,db=get_frames(x)
        cs=np.r_[0.,np.cumsum(x*x)]
        length=SR//2
        s=int(np.argmax(cs[length:]-cs[:-length]))
        ok=(HOP*idx>=s)&(HOP*idx+N<=s+length)
        assert ok.sum()>0
        sub=z[ok]
        power=abs(np.fft.rfft(sub*W))**2
        m=np.median([ranked_bands(p)[0] for p in power])
        e=np.median(lpc.analyze(sub)[1])
        out.append(dict(group=r['group'],file=r['file'],source=r['source'],original=r['prediction'],start_s=s/SR,end_s=(s+length)/SR,
            frames=len(sub),m90=m,lpc_db=e,halfsec='Additive' if m/10<=e/2.95543138325232 else 'Subtractive'))
    write_csv(HOME/'halfsecond.csv',out)
    for g in ('cat','dog','pig','sheep'):
        rows=[i for i in out if i['group']==g]
        records=[i for i in data if i['group']==g]
        a=np.mean([np.mean([r['prediction']=='Additive' for r in records if r['source']==s]) for s in set(r['source'] for r in records)])
        print(g,'source weighted %A',round(100*a,1),'halfsec',sum(i['halfsec']=='Additive' for i in rows),np.median([r['m90'] for r in rows]))
        for key in ['acf_pass','band5','A8_wavefit','A8_sc','A8_lsd_db','S24_lsd_db']:
            print(key, [round(float(np.median([float(r[key]) for r in records if r['prediction']==j])),4) for j in ['Additive','Subtractive']])
        print('all seeds SC / LSD',*[sum(int(r[k])==3 for r in records) for k in ('sc_A_wins_3seeds','lsd_S_wins_3seeds')])
        if g=='sheep':print([r for r in rows if r['file']=='5-198891-B-8.wav'])
if __name__=='__main__': main()
