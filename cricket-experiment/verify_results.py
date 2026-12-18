"""Cross-check raw inputs, two independent scoring paths, figures, and WAV embeds."""
import io, base64, wave
from html.parser import HTMLParser
from itertools import combinations
from PIL import Image
from cricket_experiment import (np, ROOT,HERE,OUT,read_csv,read_wav,spectra,ranked,
                                optimum,SR,H,N)
from revote import residual_m90
from controls import count_bands

def verify_algorithms():
    rng=np.random.default_rng(295)
    for length in [10,13,15,16,19,20]:
        trials=rng.exponential(size=(10,length))
        # Independently enumerate all possible non-overlapping full intervals.
        for b in trials:
            for size in range(1,length//5+1):
                cover=max(sum(b[i:i+5].sum() for i in starts)
                          for starts in combinations(range(length-4),size)
                          if all(j-i>=5 for i,j in zip(starts,starts[1:])))
                if cover>=.9*b.sum():
                    break
            # On tiny non-multiple-of-five grids a disjoint cover may not exist.
            if cover>=.9*b.sum():
                assert optimum(b[None,:])[0]==size
            else:
                try:
                    optimum(b[None,:])
                except ValueError as err:
                    assert str(err)=='Target unreachable'
                else:
                    raise AssertionError('Unexpected cover on an infeasible grid')
    for x in [np.ones(461),np.eye(461)[0],np.eye(461)[-1], rng.uniform(size=461)]:
        assert len(ranked(x)[0])==count_bands(x)
        assert len(ranked(x,False)[0])==residual_m90(x[None,:])[0]
    print('Passed 60 exhaustive interval comparisons and four edge cases.')

def verify_data():
    refs={r['File']:r for r in read_csv(ROOT/'median-480'/'recordings.csv') if r['Group']=='crickets'}
    rows=read_csv(OUT/'per_file.csv')
    frames=read_csv(OUT/'per_frame.csv')
    votes={r['file']:r for r in read_csv(OUT/'revote_480.csv')}
    assert len(votes)==480 and len(refs)==len(rows)==40 and len(frames)==16955
    assert len({r['source'] for r in rows})==38 and len({r['sha256_pcm'] for r in rows})==40
    assert [np.median([float(r[key]) for r in rows]) for key in ('original','residual','minimum',
            'loud_original','loud_residual','loud_minimum','ref_original','ref_residual','ref_minimum')]==[
                20,13,10,17.5,10.5,8,21,11.5,8.5]
    assert sum(float(r['residual'])<float(r['original']) for r in rows)==37
    assert sum(float(r['peak_at_5k_rate'])>.5 for r in rows)==3
    assert sum(float(r['original'])>=90 and float(r['residual'])<=7 for r in rows)==5
    for r in rows:
        file=r['file']
        x,sha=read_wav(ROOT/'ASAS_Final_Project_SoundFile'/'crickets'/file)
        idx,_,b,_=spectra(x)
        block=[t for t in frames if t['file']==file]
        assert sha==r['sha256_pcm'] and len(block)==len(idx)==int(refs[file]['ActiveFrames'])
        assert float(r['original'])==float(refs[file]['M90'])
        assert float(r['residual'])==float(votes[file]['new_m90'])
        assert [int(t['frame_1based']) for t in block]==list(idx+1)
        assert [int(t['residual']) for t in block]==list(residual_m90(b))
        assert [int(t['original']) for t in block]==[count_bands(x) for x in b]
        for key in ('original','residual','minimum'):
            assert np.median([int(t[key]) for t in block])==float(r[key])
    s=read_csv(OUT/'revote_summary.csv')
    assert all(r['old_majority']==r['new_majority'] for r in s)
    assert s[-1]['changed']=='22' and s[-1]['new_m_limit']=='9.0'
    c=next(r for r in s if r['group']=='crickets')
    assert [int(c[k]) for k in ['old_subtractive','fixed_subtractive','new_subtractive','changed']]==[30,24,24,6]
    ctrl=read_csv(OUT/'controls.csv')
    assert len(ctrl)==94 and [float(r['M90']) for r in ctrl[:4]]==[1,2,4,1]
    assert [np.median([float(r['M90']) for r in ctrl if r['SNR_dB']==str(db)])
            for db in (20,12,10,9,8,7,6,3,0)]==[1,1,1,5,13,21,29,48,61]
    trace=read_csv(OUT/'frame196_trace.csv')
    assert len(trace)==99 and trace[96]['center_Hz']==trace[98]['center_Hz']
    assert float(trace[95]['captured_share'])<.9<float(trace[96]['captured_share'])
    print('Verified baseline, 16,955 frames, 480 votes, 94 controls, and frame 196.')

class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pictures=[]
        self.samples=[]
        self.refs=set()
        self.ids=set()
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a: self.ids.add(a['id'])
        if tag=='a' and a['href'].startswith('#'): self.refs.add(a['href'][1:])
        if tag in ('img','audio'):
            header,data=a['src'].split(',',1)
            raw=base64.b64decode(data,validate=True)
            if tag=='img':
                assert a.get('alt') and header=='data:image/png;base64'
                with Image.open(io.BytesIO(raw)) as im:
                    assert im.size==(1920,1080)
                    im.verify()
                self.pictures.append(raw)
            else:
                assert 'controls' in a and 'autoplay' not in a and header=='data:audio/wav;base64'
                with wave.open(io.BytesIO(raw)) as w:
                    assert (w.getframerate(),w.getnchannels(),w.getsampwidth())==(SR,1,2)
                    data=np.frombuffer(w.readframes(w.getnframes()),'<i2')
                    assert 0<np.max(np.abs(data.astype(float)))<32767
                    self.samples.append(data)

def verify_document():
    doc=Document()
    doc.feed((HERE/'ASAS_cricket_experiment.html').read_text(encoding='utf-8'))
    doc.close()
    assert doc.refs<=doc.ids
    assert len(doc.pictures)==4 and set(doc.pictures)=={p.read_bytes() for p in OUT.glob('ASAS_cricket_*.png')}
    clips=doc.samples
    assert len(clips)==7 and all(len(clips[j])==5*SR for j in (0,2,3))
    assert all(len(x)==SR for x in clips[-3:])
    e=next(r for r in read_csv(OUT/'events.csv') if r['file']=='5-210540-A-13.wav' and r['threshold_dB']=='-6')
    assert e['frames']=='22' and float(e['original'])==12 and float(e['residual'])==8.5
    assert np.array_equal(clips[1],clips[0][round(float(e['start_s'])*SR):round(float(e['end_s'])*SR)])
    print('Verified four PNGs, seven embedded WAVs and exact waveform of the selected event.')

if __name__=='__main__':
    verify_algorithms()
    verify_data()
    verify_document()

