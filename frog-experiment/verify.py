"""Cross-check table arithmetic, counts, clip alignment, and offline assets."""
import base64, io, wave, argparse
from pathlib import Path
from html.parser import HTMLParser
from collections import defaultdict
from PIL import Image
import numpy as np
from envelope import BASE, OUT, FS, HOP, N, W, STEP, MS, read, read_csv, detect, synth

class Inspect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.assets = defaultdict(list)
        self.tables = []
    def handle_starttag(self,tag,attrs):
        data = dict(attrs)
        if tag in ('img','audio'):
            self.assets[tag].append(base64.b64decode(data['src'].split(',')[1],validate=True))
        if tag=='table':
            self.tables.append(0)
        if tag=='tr':
            self.tables[-1]+=1

def verify(root):
    files=read_csv(OUT/'files.csv')
    peaks=read_csv(OUT/'peaks.csv')
    frames=read_csv(OUT/'frames.csv')
    reference={r['File']:r for r in read_csv(root/'median-480'/'recordings.csv') if r['Group']=='frog'}
    assert len(files)==40 and len({r['source'] for r in files})==21
    assert len(frames)==14086 and len(peaks)==1846
    byfile=defaultdict(lambda:defaultdict(list))
    for r in peaks:
        byfile[r['file']][int(r['train'])].append(int(r['sample']))
    assert len(byfile)==18 and sum(map(len,byfile.values()))==170
    assert len(read_csv(OUT/'sensitivity.csv'))==440
    hit=multi=active=0
    for rec in files:
        name=rec['file']
        raw=read(root/'ASAS_Final_Project_SoundFile'/'frog'/name)
        assert float(rec['m90'])==float(reference[name]['M90'])
        assert rec['vote']==reference[name]['Prediction']
        starts=np.arange(0,len(raw)-N+1,HOP)
        powers=np.var(np.lib.stride_tricks.sliding_window_view(raw,N)[::HOP],axis=1)
        starts=starts[powers>=powers.max()*.001]
        ff=[z for z in frames if z['file']==name]
        assert len(ff)==int(reference[name]['ActiveFrames'])==int(rec['active_frames'])
        assert np.array_equal(starts,[int(f['start_sample']) for f in ff])
        if name not in byfile:
            assert all(int(z['peaks'])==0 for z in ff)
            continue
        g=byfile[name].values()
        assert min(map(len,g))>=6
        dt=np.concatenate([np.diff(group) for group in g])*MS
        assert np.isclose(np.median(dt),float(rec['period_ms']))
        for width in (N,1024,512,W):
            left=starts+(N-width)//2
            c=np.zeros(len(starts),int)
            for group in g:
                # Compare all peak positions directly, without the binary search used in run.py.
                dif=np.array(group)[None,:]-left[:,None]
                c=np.maximum(c,np.sum((dif>=0)&(dif<width),axis=1))
            assert np.array_equal(c,[int(r['peaks' if width==N else f'peaks_{width}']) for r in ff])
            assert sum(c>=2)==int(rec[f'multi_{width}'])
            assert sum(c>=1)==int(rec[f'hit_{width}'])
        active+=len(ff)
        multi+=int(rec['multi_2048'])
        hit+=int(rec['hit_2048'])
    assert (active,hit,multi)==(5932,2370,1951)
    assert sum(int(r['multi_2048'])>0 for r in files)==16
    assert sum(r['vote']=='Additive' and r['file'] in byfile for r in files)==15
    assert sum(r['vote']=='Additive' for r in files)==21
    assert np.isclose(np.median([float(r['residual_first']) for r in files]),8)
    ref=read(OUT/'pulsed.wav')
    s,e,t,w,g=detect(ref)
    assert s['pulses']==36 and len(g)==1
    # Check simulated onset bins and interval coverage, including two other rates.
    for tt in (15,22,38):
        summary,_,samples,_,groups=detect(synth(tt))
        assert summary['pulses']==36
        assert abs(summary['period_ms']-tt)<0.5
        phase=samples[groups[0]]*MS-(100+np.arange(36)*tt)
        assert np.all((phase>=0)&(phase<11))
    assert detect(synth(pulse=False))[0]['pulses']==0
    for kind in ('176','2048'):
        x=read(OUT/('demo_'+kind+'.wav'))
        assert len(x)==FS*5 and np.max(abs(x))<.99
        assert abs(np.std(x)-.086182)<.00001
    parser=Inspect()
    parser.feed((BASE/'ASAS_frog_experiment.html').read_text(encoding='utf-8'))
    assert parser.tables==[5,4,12,41]
    assert len(parser.assets['img'])==2 and len(parser.assets['audio'])==6
    for pic in parser.assets['img']:
        with Image.open(io.BytesIO(pic)) as im:
            assert im.size==(1920,1080)
            im.verify()
    assert parser.assets['audio'][0]==(root/'ASAS_Final_Project_SoundFile'/'frog'/'1-15689-A-4.wav').read_bytes()
    for i,sound in enumerate(parser.assets['audio']):
        with wave.open(io.BytesIO(sound)) as w:
            assert w.getframerate()==FS and w.getnchannels()==1 and w.getsampwidth()==2
            assert w.getnframes()==(FS*5 if i<3 else 43747)
    print('PASS: 40 original files, 14,086 frames, 1,846 peaks, 170 trains, 3 simulated rates, 6 WAVs, 2 figures and 4 report tables.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=BASE.parent)
    verify(parser.parse_args().root)

