"""Check release integrity without rerunning synthesis or collecting listening scores."""
from experiment import BASE,OUT,WAV,MODELS,rows,np,read_audio
from pathlib import Path
from collections import Counter
import base64,hashlib,re,json,sys,ast
for p in BASE.glob('*.py'):ast.parse(p.read_text(encoding='utf-8'))
for key,n in dict(files=160,scores=960,seeds=960,noise_check=960,trials=8,credits=8,paired=160,model_medians=24).items():
    assert len(rows(OUT/(key+'.csv')))==n
files=rows(OUT/'files.csv')
assert len({r['source'] for r in files})==106
assert sum(int(r['active']) for r in files)==47859
if len(sys.argv)>1:
    for r in files:
        file=Path(sys.argv[1])/'ASAS_Final_Project_SoundFile'/r['group']/r['file']
        assert hashlib.sha256(file.read_bytes()).hexdigest()==r['sha256']
scores=rows(OUT/'scores.csv')
s={(r['file'],r['model']):r for r in scores}
assert len(s)==960
def beats(m,n,k,r):
    a,b=s[r['file'],m][k],s[r['file'],n][k]
    return bool(a and b and float(a)<float(b))
for g,n,w,h,hw in [('pig',31,5,23,13),('sheep',30,20,28,27)]:
    sub=[r for r in files if r['group']==g and r['prediction']=='Subtractive']
    assert len(sub)==n and len({r['source'] for r in sub})==15
    assert sum(beats('P24','N24','sc',r) for r in sub)==w
    assert sum(beats('N24','P24','lsd_db',r) for r in sub)==n
    assert sum(int(r['strong'])>=10 for r in sub)==h
    assert sum(beats('P24','N24','strong_sc',r) for r in sub)==hw
for m,n,k,w in [('HY','N24','sc',160),('HY','N24','lsd_db',154),('H12','A8','wavefit',160),
                ('HY','A16','wavefit',160),('HY','A16','lsd_db',156)]:
    assert sum(beats(m,n,k,r) for r in files)==w
p=(BASE/'ASAS_mammals_blind.html').read_text(encoding='utf8')
assert '__STIMULI_JSON__' not in p
q=json.loads(p.split('<script id="stimuli" type="application/json">')[1].split('</script>')[0])
assert len(q)==8 and len(set(t['file'].split('-')[1] for t in q))==8
assert Counter(t['group'] for t in q)==dict(cat=2,dog=2,pig=2,sheep=2)
for t in q:
    assert set(t['audio'])=={'ref','A8','H12','P24','N24','HY'}
    levels=[]
    for k,a in t['audio'].items():
        path=WAV/f"{t['id']}_{k}.wav"
        assert base64.b64decode(a.split(',')[1],validate=True)==path.read_bytes()
        x=read_audio(path)
        assert len(x)==220500 and abs(x).max()<=.901
        levels.append(10*np.log10(np.mean(x**2)))
    assert np.ptp(levels)<.01
print('Verified 160 recordings, 960 model summaries, source counts, paired outcomes and 48 embedded WAVs.')
