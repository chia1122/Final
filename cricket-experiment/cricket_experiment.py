"""Reproduce the ASAS M90 scores and vary selection rules on the SAME FFT powers.
Python >=3.10 + numpy >=1.24. Run in place in the ASAS project. No external input.
"""
import argparse
import csv
import hashlib
import wave
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "results"
SR, N, H = 44100, 2048, 512
W = np.hanning(N)
DF = SR/N
FREQ = np.fft.rfftfreq(N, 1/SR)
BAND = np.flatnonzero((FREQ >= 80) & (FREQ <= 10000))
F = FREQ[BAND]
REF = (F >= 4500) & (F <= 5500)
WIDTH = 5
SCORES = ("original", "residual", "minimum")


def read_wav(path):
    with wave.open(str(path), 'rb') as f:
        assert (f.getnchannels(),f.getframerate(),f.getsampwidth(),f.getnframes()) == (1,SR,2,5*SR)
        raw = f.readframes(f.getnframes())
    return np.frombuffer(raw, dtype='<i2').astype(float)/32768, hashlib.sha256(raw).hexdigest()


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def spectra(x):
    frames = np.lib.stride_tricks.sliding_window_view(x,N)[::H]
    z = frames - frames.mean(axis=1,keepdims=True)
    power = (z*z).mean(axis=1)
    assert power.max() > 0
    idx = np.flatnonzero(power >= 1e-3*power.max())
    raw = abs(np.fft.rfft(z[idx]*W, axis=1))**2
    b = raw[:,BAND]
    assert np.all(b.sum(axis=1)>0)
    return idx, power[idx], b, b.sum(axis=1)/raw[:,1:].sum(axis=1)


def ranked(row, original=True):
    """Project policy or immediate re-selection. Return power fractions, centres,
    and whether the original local peak list ran out before reaching 90%."""
    b = row.copy()
    order = []
    if original:
        peaks = np.flatnonzero((b>=np.r_[-np.inf,b[:-1]]) & (b>np.r_[b[1:],-np.inf]))
        order = peaks[np.argsort(-b[peaks],kind='stable')]
    total = row.sum()
    captured, pos, fallback = 0., 0, False
    fractions, centers = [], []
    while captured < .9*total:
        if pos < len(order):
            c = order[pos]
            pos += 1
            if b[c]==0:
                continue
        else:
            c = b.argmax()
            assert b[c]>0
            fallback = original
        part = b[max(0,c-2):c+3]
        captured += part.sum()
        part[:] = 0.
        centers.append(c)
        fractions.append(captured/total)
    return np.array(fractions), np.array(centers), fallback


def optimum(power):
    """Exact minimum number of disjoint, freely positioned five-bin intervals.
    D[k,j] = best mass in bins [0,j) using at most k intervals. For j >= 5:
    max(D[k,j-1], D[k-1,j-5] + sum(power[j-5:j])). No placement beyond band.
    The last interval may also stop earlier (prefix maximum). Nonnegative power.
    """
    cs = np.cumsum(np.pad(power,((0,0),(1,0))),axis=1)
    vals = cs[:,WIDTH:] - cs[:,:-WIDTH]
    prev = np.zeros_like(cs)
    result = np.zeros(len(power),dtype=int)
    for k in range(1,power.shape[1]//WIDTH+1):
        prev[:,WIDTH:] = np.maximum.accumulate(prev[:,:-WIDTH]+vals,axis=1)
        result[(result==0) & (prev[:,-1] >= .9*cs[:,-1])] = k
        if result.all():
            return result
    raise ValueError('Target unreachable')


def simultaneous(row):
    """Two local peaks in 2–8 kHz, each ±2 bins >=10% of in-band power,
    separation >=300 Hz. This is NOT a count of animals."""
    k = np.flatnonzero((row[1:-1] >= row[:-2]) & (row[1:-1]>row[2:]))+1
    k = k[(F[k]>=2000) & (F[k]<=8000)]
    k = k[row[k[:,None]+np.arange(-2,3)].sum(axis=1) >= .1*row.sum()]
    return int(len(k)>1 and F[k[-1]]-F[k[0]]>=300)


def loud_window(x, idx, ref_power):
    # Fixed 0.50 s on 0.05 s grid. Ignore candidates with <20 active frames.
    # Only frames lying ENTIRELY within the selected interval are rescored.
    starts = np.arange(0, len(x)-SR//2+1, SR//20)
    each = ((idx[None,:]*H>=starts[:,None]) &
            (idx[None,:]*H+N<=starts[:,None]+SR//2))
    eligible = each.sum(axis=1)>=20
    assert eligible.any()
    cs = np.r_[0.,np.cumsum(x*x)]
    levels = cs[starts+SR//2]-cs[starts]
    fixed = (each * ref_power).sum(axis=1)/np.maximum(1, each.sum(axis=1))
    for name, val in [('loud',levels),('ref',fixed)]:
        best = np.argmax(np.where(eligible,val,-1.))
        yield name, starts[best]/SR, each[best]


def analyze(path, old):
    x, sha = read_wav(path)
    idx, power, b, inband = spectra(x)
    assert len(idx)==int(old['ActiveFrames'])
    total = b.sum(axis=1)
    ref_power = b[:,REF].sum(axis=1)
    mean_k = b.mean(axis=0).argmax()
    peak = F[b.argmax(axis=1)]
    values = {s:[] for s in ('original','residual','orig_m50','orig_m80',
                                'fallback','two_peaks','first_share','res_first2_share')}
    for row in b:
        frac, _, fallback = ranked(row)
        greedy, _, _ = ranked(row,False)
        for key, v in zip(values,(len(frac),len(greedy),1+np.searchsorted(frac,.5),
                                  1+np.searchsorted(frac,.8),int(fallback),simultaneous(row),
                                  frac[0],greedy[min(1,len(greedy)-1)])):
            values[key].append(v)
    values = {k:np.asarray(v) for k,v in values.items()}
    values.update(minimum=optimum(b), peak_Hz=peak,
                  peak_at_5k=((peak>=4500)&(peak<=5500)).astype(int),
                  share_5k=ref_power/total, share_lt2k=b[:,F<2000].sum(axis=1)/total,
                  share_fixed100=b[:,abs(F-F[mean_k])<=100].sum(axis=1)/total,
                  share_inband=inband, level_dB=10*np.log10(power/power.max()))
    assert np.median(values['original'])==float(old['M90'])
    assert all(np.all(values['minimum']<=values[key]) for key in ('original','residual'))
    rec = dict(file=path.name,source=path.name.split('-')[1],active=len(idx),
               mean_spectrum_peak_Hz=F[mean_k],sha256_pcm=sha)
    for key,v in values.items():
        if key in ('peak_at_5k','two_peaks','fallback'):
            rec[key+'_rate'] = float(v.mean())
        elif key not in ('peak_Hz','level_dB'):
            rec[key] = np.median(v)
    rec['peak_iqr_Hz'] = np.ptp(np.percentile(peak,[25,75]))
    rec['residual_le_10_rate'] = np.mean(values['residual']<=10)
    masks = {}
    for name,t,mask in loud_window(x,idx,ref_power):
        masks[name] = mask
        rec[name+'_start_s'] = t
        rec[name+'_frames'] = mask.sum()
        rec[name+'_peak_iqr_Hz'] = np.ptp(np.percentile(peak[mask],[25,75]))
        for key in SCORES+('peak_at_5k','share_5k'):
            fn = np.mean if key=='peak_at_5k' else np.median
            rec[name+'_'+key] = fn(values[key][mask])
    q = int(np.ceil(len(idx)/4))
    for tag,ids in [('q4',np.argsort(-power,kind='stable')[:q]),
                    ('q1',np.argsort(power,kind='stable')[:q])]:
        for key in SCORES:
            rec[tag+'_'+key] = np.median(values[key][ids])
    frames = [dict(file=path.name,frame_1based=j+1,start_s=j*H/SR,end_s=(j*H+N)/SR,
                   loud=int(masks['loud'][i]),ref=int(masks['ref'][i]),
                   **{k:v[i] for k,v in values.items()}) for i,j in enumerate(idx)]
    return rec,frames


def stats(rows):
    sources = sorted(set(r['source'] for r in rows))
    variables = [k for k in rows[0] if k not in ('file','source','sha256_pcm')]
    for var in variables:
        v = np.array([r[var] for r in rows],dtype=float)
        source_v = np.array([np.median([r[var] for r in rows if r['source']==s]) for s in sources])
        for unit,col in [('file',v),('source',source_v)]:
            q1,median,q3 = np.percentile(col,[25,50,75])
            yield dict(variable=var,unit=unit,n=len(col),median=median,q1=q1,q3=q3,
                       low=col.min(),high=col.max())


def main(root=ROOT):
    OUT.mkdir(exist_ok=True)
    baseline = {r['File']:r for r in read_csv(root/'median-480'/'recordings.csv')
                if r['Group']=='crickets'}
    paths = sorted((root/'ASAS_Final_Project_SoundFile'/'crickets').glob('*.wav'))
    assert len(paths)==len(baseline)==40
    records, frames = [], []
    for p in paths:
        r, sub = analyze(p,baseline[p.name])
        records.append(r)
        frames.extend(sub)
        print(p.name, *(r[k] for k in SCORES),flush=True)
    assert len({r['sha256_pcm'] for r in records})==40
    write_csv(OUT/'per_file.csv',records)
    write_csv(OUT/'per_frame.csv',frames)
    write_csv(OUT/'summary.csv',list(stats(records)))
    for width in (250,500,1000):
        rate = [np.mean(abs(np.array([f['peak_Hz'] for f in frames if f['file']==r['file']])-5000)<=width)
                for r in records]
        print('Peak near 5 kHz for >50% frames, +/-',width,'Hz:',sum(x>.5 for x in rate))
    print('Validated files, sources, frames:',len(records),len({r['source'] for r in records}),len(frames))


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=ROOT)
    main(ap.parse_args().root)

