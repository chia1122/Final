"""Run the paired ASAS crow/rooster analysis and render the listening examples."""
from core import (np, SR, N, HOP, W, LO, HI, Path, read_audio, write_audio,
                  write_csv, get_frames, ranked_bands, track_peaks, resynthesize)
from pitch import quantify, med
import lpc
import argparse, csv, zlib
from concurrent.futures import ProcessPoolExecutor


HERE = Path(__file__).resolve().parent
OUT = HERE/'results'
CASE = '2-109231-C-9.wav'
TONAL = '2-108766-A-9.wav'
TRIO = '4-173865-B-9.wav'
CONTROL = '5-194930-A-1.wav'
PARAMS = dict(Original=0, A1=15, A2=30, A3=11, A4=21, S1=25, S2=26, H1=46,
              Free8=24, Fixed10=20, Free2=6)
SHOW = tuple(PARAMS)[:8]
M_LIMIT, E_LIMIT = 10., 2.95543138325232


def load(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def spectrum(p):
    return p[:, LO:HI+1]


def evaluate(x, idx, power, waves, good, info, seed):
    # Raw fit preserves the historical measurement. For LSD and the second
    # waveform comparison, all methods match the entire clip's reference RMS.
    den = np.sum(x*x)
    target = spectrum(power)
    floor = 1.e-7*target.max(axis=1, keepdims=True)
    ref_db = 10*np.log10(np.maximum(target, floor))
    ref_env = lpc._smoothed_db(power)
    result, audio = [], {}
    for method, count in PARAMS.items():
        raw = waves[method]
        assert np.isfinite(raw).all() and np.sum(raw**2)>1.e-20
        gain = np.sqrt(den/np.sum(raw**2))
        y = raw*gain
        frames = np.lib.stride_tricks.sliding_window_view(y,N)[::HOP][idx]
        z = frames-frames.mean(1,keepdims=True)
        estimate = np.abs(np.fft.rfft(z*W))**2
        delta = 10*np.log10(np.maximum(spectrum(estimate),floor))-ref_db
        lsd = np.sqrt((delta**2).mean(1))
        env = np.std(lpc._smoothed_db(estimate)-ref_env,axis=1)
        raw_frames = np.lib.stride_tricks.sliding_window_view(x-raw,N)[::HOP][idx]
        resid = spectrum(abs(np.fft.rfft((raw_frames-raw_frames.mean(1,keepdims=True))*W))**2)
        bandfit = 1-resid.sum(1)/target.sum(1)
        result.append(dict(**info, method=method, active=len(idx), param_frame=count,
                           param_sec=count*len(idx)*SR/len(x), rms_gain=gain,
                           seed=seed if method in ('S1','H1') else '',
                           fit=1-np.sum((x-raw)**2)/den, fit_rms=1-np.sum((x-y)**2)/den,
                           LSD_dB=lsd.mean(), envelope_dB=env.mean(),
                           bandfit=med(bandfit),bandfit_good=med(bandfit[good],10),
                           bandfit_weak=med(bandfit[~good],10)))
        if method in SHOW:
            audio[method]=y
    return result, audio


def run(job):
    path, kind, start, end, render = job
    group = path.parent.name
    x = read_audio(path)[round(start*SR):round(end*SR)]
    idx,z,db = get_frames(x)
    power = np.abs(np.fft.rfft(z*W))**2
    m, cov, centers = map(np.asarray, zip(*(ranked_bands(p) for p in power)))
    peaks = track_peaks(power, centers)
    a, err = lpc.analyze(z)
    info = dict(group=group, file=path.name, source=path.name.split('-')[1],
                kind=kind, start_s=start, end_s=end)
    row = dict(**info, active=len(idx), M90=med(m), LPC_Error_dB=med(err),
               vote='Additive' if med(m)/M_LIMIT<=med(err)/E_LIMIT else 'Subtractive')
    frame = dict(frame_1based=idx+1, center_s=(round(start*SR)+idx*HOP+N/2)/SR,
                 dB=db,M90=m,LPC_Error_dB=err)
    f0, good = quantify(idx, z, power, m, row, frame)
    # No silent substitution on low-confidence frames. The same candidate
    # (including forced candidates) drives A3, A4, S2 and the tonal part of H1.
    freq = f0[:, None]*np.arange(1,11)
    fixed = np.full_like(f0,med(f0[good]) if good.any() else med(f0))
    row['fixed_Hz'] = fixed[0]
    waves = {'Original':x, **resynthesize(x,idx,z,dict(
        A1=peaks[:,:5], A2=peaks, A3=freq[:,:5], A4=freq,
        Free8=peaks[:,:8], Fixed10=fixed[:,None]*np.arange(1,11), Free2=peaks[:,:2]))}
    seed = zlib.crc32(f'{path.name}/{kind}'.encode('utf-8'))
    waves.update(lpc.synthesize(x,idx,z,a,f0,waves['A4'],seed))
    models, audio = evaluate(x,idx,power,waves,good,info,seed)
    for res in models:
        row['fit_'+res['method']] = res['fit']
    if render:
        folder = OUT/'audio'/(path.stem+'_'+kind)
        folder.mkdir(parents=True,exist_ok=True)
        g = .90/max(np.max(np.abs(y)) for y in audio.values())
        for method,y in audio.items():
            write_audio(folder/(method+'.wav'),y*g)
    # Keep the input time axis, including gaps. Non-active frames are absent.
    detail = [dict(file=path.name,kind=kind,**{key:round(float(v),9) for key,v in zip(frame,values)})
              for values in zip(*frame.values())]
    return row,models,detail


def check(row, baseline):
    ref = baseline[row['file']]
    assert row['active']==int(ref['ActiveFrames']) and row['M90']==float(ref['M90'])
    assert abs(row['LPC_Error_dB']-float(ref['LPC_Error_dB'])) < 1.e-6
    assert row['vote']==ref['Prediction'] and M_LIMIT==float(ref['M_limit'])
    assert abs(E_LIMIT-float(ref['Error_limit_dB']))<1e-12


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--workers',type=int,default=3)
    p.add_argument('--part',choices=('all','full','clips'),default='all')
    args=p.parse_args()
    OUT.mkdir(exist_ok=True)
    root=args.root.resolve()
    files=root/'ASAS_Final_Project_SoundFile'
    baseline={r['File']:r for r in load(root/'median-480'/'recordings.csv')
              if r['Group'] in ('crow','rooster')}
    assert len(baseline)==80
    for part in ('full','clips'):
        if args.part not in ('all',part): continue
        jobs=[]
        if part=='full':
            for group in ('crow','rooster'):
                paths=sorted((files/group).glob('*.wav'))
                assert len(paths)==40
                jobs.extend((path,'A',0.,5.,path.name in (CASE,CONTROL,TRIO)) for path in paths)
        else:
            jobs.append((files/'crow'/CASE,'first2',0.,2.,False))
            chosen=set()
            for r in load(HERE/'segments.csv'):
                s,e=float(r['start_s']),float(r['end_s'])
                kind=r['kind']
                assert kind in ('B','C','D') and 0<=s<e<=5 and e-s>=.14
                assert (r['file'],kind) not in chosen and baseline[r['file']]['Group']=='crow'
                chosen.add((r['file'],kind))
                # Save all annotated excerpts as original PCM for an independent review.
                path=files/'crow'/r['file']
                folder=OUT/'review'
                folder.mkdir(exist_ok=True)
                x=read_audio(path)[round(s*SR):round(e*SR)]
                write_audio(folder/(path.stem+'_'+kind+'.wav'),x*.85/max(abs(x)))
                render=(path.name==TRIO or (path.name==TONAL and kind=='B'))
                jobs.append((path,kind,s,e,render))
        rows,models=[],[]
        with ProcessPoolExecutor(max_workers=args.workers) as workers, \
                (OUT/(part+'_frames.csv')).open('w',encoding='utf-8-sig',newline='') as stream:
            for i,(row,synth,frames) in enumerate(workers.map(run,jobs),1):
                if part=='full': check(row,baseline)
                rows.append(row)
                models.extend(synth)
                if i==1:
                    writer=csv.DictWriter(stream,fieldnames=list(frames[0]))
                    writer.writeheader()
                writer.writerows(frames)
                print(f"{i}/{len(jobs)} {row['file']} {row['kind']} M={row['M90']} active={row['active']}",flush=True)
        write_csv(OUT/(part+'.csv'),rows)
        write_csv(OUT/(part+'_models.csv'),models)


if __name__=='__main__': main()

