"""Validate complete blind-test CSVs, aggregate sessions equally, and retain hidden reference."""
import sys,csv
from statistics import mean,median
from pathlib import Path
from collections import defaultdict

HOME=Path(__file__).resolve().parent
MODELS=('A8','N24','P24','H12','HY','ref')
def read(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def save(p,data):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def check(ok,p):
    if not ok: raise ValueError(f'Incomplete, inconsistent or duplicated session in {p}')
def main():
    if len(sys.argv)<3:raise SystemExit('python analyze_listening.py NEW_OUTPUT_DIR session1.csv [session2.csv ...]')
    target=Path(sys.argv[1])
    guide={r['id']:r for r in read(HOME/'results'/'trials.csv')}
    sessions=set()
    per_session=[];paired=[]
    for p in sys.argv[2:]:
        r=read(p)
        check(len(r)==48 and len({item['session'] for item in r})==1,p)
        sid=r[0]['session']
        check(sid and sid not in sessions and set(t['id'] for t in r)==set(guide),p)
        sessions.add(sid)
        sequence=set()
        for ID,src in guide.items():
            section=[t for t in r if t['id']==ID]
            check(len(section)==6 and {t['model'] for t in section}==set(MODELS)
                  and {t['label'] for t in section}==set('ABCDEF') and len({t['trial'] for t in section})==1,p)
            sequence.add(int(section[0]['trial']))
            for t in section:
                check(t['file']==src['file'] and t['group']==src['group'] and 0<=int(t['score'])<=100
                      and min(int(t['ref_plays']),int(t['plays']))>=1 and t['finished_utc'],p)
        check(sequence==set(range(1,9)),p)
        for group in ('all','cat','dog','pig','sheep'):
            sub=[t for t in r if group=='all' or t['group']==group]
            scores={m:mean(int(t['score']) for t in sub if t['model']==m) for m in MODELS}
            per_session.append(dict(session_number=len(sessions),group=group,**scores))
            for m,n in [('P24','N24'),('HY','N24'),('HY','A8'),('H12','A8')]:
                paired.append(dict(session_number=len(sessions),group=group,contrast=m+'-'+n,difference=scores[m]-scores[n]))
    summary=[]
    for g in ('all','cat','dog','pig','sheep'):
        for m in MODELS:
            x=[r[m] for r in per_session if r['group']==g]
            summary.append(dict(group=g,model=m,sessions=len(x),mean=mean(x),median=median(x)))
    target.mkdir(parents=True,exist_ok=False)
    save(target/'sessions.csv',per_session)
    save(target/'paired.csv',paired)
    save(target/'summary.csv',summary)
    print(len(sessions),'valid sessions. Scores are descriptive. Sessions may not be unique people.')
if __name__=='__main__':main()
