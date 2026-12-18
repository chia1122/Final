"""Source and file summaries. No subjective ratings enter these tables."""
from experiment import BASE,OUT,rows,write_csv,GROUPS,MODELS,np
from collections import defaultdict
from statistics import mean,median
from random import Random

def source_means(sub,col):
    d=defaultdict(list)
    for r in sub:d[r['source']].append(r[col])
    return [mean(v) for v in d.values()]

def main():
    files=rows(OUT/'files.csv')
    prior={r['file']:r for r in rows(BASE/'per_file.csv')}
    harm={r['file']:r for r in rows(BASE/'harmonics.csv')}
    info={r['file']:r for r in files}
    scores=rows(OUT/'scores.csv')
    assert len(scores)==len(files)*len(MODELS)==960
    ss={(r['file'],r['model']):r for r in scores}
    noise=defaultdict(list)
    for r in rows(OUT/'noise_check.csv'):noise[r['file'],r['snr_db']].append(r)
    dat=[]
    for name,t in info.items():
        p=prior[name]
        assert int(harm[name]['periodic_frames'])==int(t['strong'])
        row=dict(group=t['group'],file=name,source=t['source'],prediction=t['prediction'],half_vote=t['half_vote'],
                acf_pass=float(t['acf_pass']),loud_acf=float(p['acf_loud_pass']),half_acf=float(t['half_acf_pass']),
                band5=float(p['band5']),m90=float(p['m90']),lpc_db=float(p['lpc_db']),hnr_acf_db=float(t['hnr_acf_db']),
                switched=int(t['half_vote']!=t['prediction']))
        for lev in ('20','10'):
            cases=noise[name,lev]
            assert len(cases)==3
            n=sum(r['vote']=='Additive' for r in cases)
            row['add_trials_'+lev]=n
            row['add_majority_'+lev]=int(n>=2)
        def diff(m,n,k):
            v,w=ss[name,m][k],ss[name,n][k]
            return float(v)-float(w) if v and w else ''
        for k in ('sc','lsd_db','strong_sc','weak_sc','half_sc'):
            row['N_minus_P_'+k]=diff('N24','P24',k)
        row['P_wins_sc']=int(row['N_minus_P_sc']>0)
        row['P_wins_lsd']=int(row['N_minus_P_lsd_db']>0)
        row['N_minus_HY_lsd_db']=diff('N24','HY','lsd_db')
        row['N_minus_HY_sc']=diff('N24','HY','sc')
        row['A16_minus_HY_lsd_db']=diff('A16','HY','lsd_db')
        row['A16_minus_HY_sc']=diff('A16','HY','sc')
        row['A16_minus_A8_fit']=diff('A16','A8','wavefit')
        row['A8_minus_H12_fit']=diff('A8','H12','wavefit')
        dat.append(row)
    write_csv(OUT/'paired.csv',dat)
    comparisons=[];groups=[];medians=[];src=[]
    for g in GROUPS:
        sub=[r for r in dat if r['group']==g]
        ga=[r for r in sub if r['prediction']=='Additive']
        gs=[r for r in sub if r['prediction']=='Subtractive']
        assert len(sub)==40
        for vote,v in [('all',sub),('Subtractive',gs),('Additive',ga)]:
            h=[harm[r['file']] for r in v if harm[r['file']]['harm12']]
            entry=dict(group=g,subset=vote,files=len(v),sources=len(set(r['source'] for r in v)),switched=sum(r['switched'] for r in v))
            for k in ('band5','m90','lpc_db','acf_pass','hnr_acf_db','half_acf'):
                entry[k]=median(r[k] for r in v)
            entry['her_files']=len(h)
            for k in ('strongest_two_of_12','harm12','shift12'):
                entry[k]=median(float(t[k]) for t in h) if h else ''
            for k in ('acf_pass','loud_acf','switched','P_wins_sc','N_minus_P_sc','N_minus_HY_lsd_db'):
                entry['source_mean_'+k]=mean(source_means(v,k))
            groups.append(entry)
            for k in ('N_minus_P_sc','N_minus_P_lsd_db','N_minus_P_strong_sc','N_minus_P_weak_sc','N_minus_P_half_sc','N_minus_HY_lsd_db','N_minus_HY_sc','A16_minus_HY_lsd_db','A16_minus_HY_sc','A16_minus_A8_fit','A8_minus_H12_fit'):
                z=[r[k] for r in v if r[k]!='']
                comparisons.append(dict(group=g,subset=vote,metric=k,n=len(z),positive=sum(j>0 for j in z),negative=sum(j<0 for j in z),
                                        ties=z.count(0),median=median(z) if z else ''))
        for model in MODELS:
            v=[ss[r['file'],model] for r in sub]
            m=dict(group=g,model=model,n=len(v))
            for key in ('wavefit','lsd_db','sc','env_db','strong_sc','weak_sc','half_sc'):
                numbers=[float(t[key]) for t in v if t[key]!='']
                m[key]=median(numbers)
                m[key+'_n']=len(numbers)
            medians.append(m)
        src.append(dict(group=g,full_add=len(ga),half_add=sum(r['half_vote']=='Additive' for r in sub),
            add_to_sub=sum(r['switched'] for r in ga),sub_to_add=sum(r['switched'] for r in gs),
            half_add_20dB=sum(r['add_majority_20'] for r in sub),half_add_10dB=sum(r['add_majority_10'] for r in sub)))
    for key,v in [('group_summary',groups),('model_medians',medians),('paired_summary',comparisons),('selection_noise',src)]:
        write_csv(OUT/(key+'.csv'),v)
    boot=[]
    for k in ('band5','acf_pass','loud_acf','switched','P_wins_sc','N_minus_P_sc','N_minus_HY_lsd_db'):
        sheep,pig=[source_means([r for r in dat if r['group']==g and r['prediction']=='Subtractive'],k) for g in ('sheep','pig')]
        assert len(sheep)==len(pig)==15
        rng=Random(20261218)
        def sample(a):return sum(rng.choices(a,k=len(a)))/len(a)
        differences=sorted(sample(sheep)-sample(pig) for _ in range(20000))
        boot.append(dict(metric=k,sheep=mean(sheep),pig=mean(pig),sheep_minus_pig=mean(sheep)-mean(pig),
                    lo_025=differences[499],hi_975=differences[19499]))
    write_csv(OUT/'bootstrap.csv',boot)
    for v in boot:print(v)
    for r in src:print(r)
if __name__=='__main__':main()
