"""ASAS: test spectral concentration, harmonic structure and actual additive fits.

Usage: python rooster_experiment.py --root <ASAS project directory>
Requires Python 3.10+, NumPy 1.24+. No files outside the output directory are changed.
"""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import argparse
import csv
import wave
from pathlib import Path
import numpy as np

SR, N, HOP = 44100, 2048, 512
W = np.hanning(N)
BIN = SR / N
LO, HI = int(np.ceil(80 / BIN)), int(np.floor(10000 / BIN))
KSET = (1, 2, 3, 4, 5, 6, 8, 10)
EXAMPLE = "5-194930-A-1.wav"


def read_audio(p):
    with wave.open(str(p), "rb") as f:
        assert (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (SR, 1, 2)
        return np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float) / 32768


def write_audio(p, y):
    assert np.max(np.abs(y)) < 1
    with wave.open(str(p), "wb") as f:
        f.setparams((1, 2, SR, 0, "NONE", "not compressed"))
        f.writeframes(np.rint(32767*y).astype("<i2").tobytes())


def write_csv(p, rows):
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def get_frames(x):
    all_frames = np.lib.stride_tricks.sliding_window_view(x, N)[::HOP]
    z = all_frames - all_frames.mean(axis=1, keepdims=True)
    v = (z*z).mean(axis=1)
    assert v.max() > 0
    idx = np.flatnonzero(v >= v.max()*1e-3)
    return idx, z[idx], 10*np.log10(v[idx]/v.max())


def pitch(z, lo=150, hi=1000, pick=0.90):
    """First strong local maximum of normalized autocorrelation, with sub-sample lag."""
    a, b = round(SR/hi), round(SR/lo)
    magsq = abs(np.fft.rfft(z, 2*N, axis=1))**2
    ac = np.fft.irfft(magsq, axis=1)
    cs = np.c_[np.zeros(len(z)), np.cumsum(z*z, axis=1)]
    k = np.arange(a-1, b+2)
    corr = ac[:, k] / np.sqrt(np.maximum(cs[:, N-k]*(cs[:, -1:] - cs[:, k]), 1e-30))
    central = corr[:, 1:-1]
    peaks = np.where((central >= corr[:, :-2]) & (central > corr[:, 2:]), central, -np.inf)
    best = peaks.max(axis=1)
    col = np.argmax(peaks >= pick*best[:, None], axis=1) + 1
    missing = best <= 0
    col[missing] = central[missing].argmax(axis=1)+1
    l, m, r = corr[np.arange(len(z))[:, None], col[:, None]+np.arange(-1, 2)].T
    delta = np.clip(0.5*(l-r)/np.minimum(l-2*m+r, -1e-15), -0.5, 0.5)
    f0 = np.clip(SR/(k[col]+delta), lo, hi)
    return f0, np.where(missing, 0, m)


def ranked_bands(power):
    """Match predict_animal_synthesis.m. Continue after M90 for fixed-K comparisons."""
    b = power[LO:HI+1].copy()
    total = b.sum()
    ix = np.flatnonzero((b >= np.r_[-np.inf, b[:-1]]) & (b > np.r_[b[1:], -np.inf]))
    ix = ix[np.argsort(-b[ix], kind="stable")]
    acc, pos = 0., 0
    centers, coverage = [], []
    while acc < .9*total or len(centers) < max(KSET):
        if pos < len(ix):
            c = ix[pos]
            pos += 1
        else:
            c = b.argmax()
            if b[c] == 0:
                break
        if b[c] == 0:
            continue
        piece = b[max(0,c-2):c+3]
        acc += piece.sum()
        piece[:] = 0
        centers.append(LO+c)
        coverage.append(acc/total)
    assert len(centers) >= max(KSET)
    return np.searchsorted(coverage, .9)+1, coverage[:max(KSET)], centers[:max(KSET)]


def track_peaks(power, centers):
    logp = np.log(np.maximum(power, 1e-30))
    i = np.arange(len(power))[:, None]
    left, mid, right = (logp[i, centers+d] for d in (-1, 0, 1))
    shift = np.clip(0.5*(left-right)/np.minimum(left-2*mid+right, -1e-15), -.5, .5)
    return np.clip((centers+shift)*BIN, 80, 10000)


def harmonics(power, f0):
    # Clip and de-duplicate even for the extended, low-F0 sensitivity analysis.
    i = np.arange(len(power))[:, None]
    energies = []
    last = LO-1
    for h in (1, 2):
        bins = np.rint(h*f0/BIN).astype(int)[:, None]+np.arange(-2, 3)
        energies.append((power[i,bins]*((bins>last) & (bins<=HI))).sum(axis=1)/power[:, LO:HI+1].sum(axis=1))
        last = bins[:, -1:]
    return np.array(energies)


def event(idx, db, f0, good, level=-20, gap=.20):
    """Split the highest-energy event at the time midpoint, excluding weak gaps."""
    strong = np.flatnonzero(db >= level)
    runs = np.split(strong, np.flatnonzero((np.diff(idx[strong])-1)*HOP/SR > gap)+1)
    main = max(runs, key=lambda j: np.sum(10**(db[j]/10)))
    start, end = idx[main[0]]*HOP/SR, (idx[main[-1]]*HOP+N)/SR
    marks = np.zeros(len(idx), int)
    marks[main] = np.where((idx[main]*HOP+N/2)/SR < (start+end)/2, 1, 2)
    out = dict(start_s=start, end_s=end, events=len(runs))
    for num, name in ((1, "first"), (2, "last")):
        part = f0[(marks == num) & good]
        out[name+"_n"] = len(part)
        out[name+"_Hz"] = np.median(part) if len(part)>=10 else np.nan
        out[name+"_IQR_Hz"] = np.ptp(np.percentile(part, [25, 75])) if len(part)>=10 else np.nan
    return out, marks


def resynthesize(x, idx, z, frequency_groups):
    """Framewise Hann-weighted least squares followed by normalized overlap-add."""
    times = (np.arange(N)-(N-1)/2)*(2*np.pi/SR)
    starts = np.arange(0, len(x)-N+1, HOP)
    den = np.zeros_like(x)
    for s in starts:
        den[s:s+N] += W
    waves = {}
    for name, freq in frequency_groups.items():
        y = np.zeros_like(x)
        for j in range(0, len(z), 24):
            sub = slice(j, j+24)
            phase = freq[sub, :, None]*times
            A = np.concatenate((np.cos(phase), np.sin(phase)), axis=1)
            Aw = A * W
            gram = Aw @ A.transpose(0, 2, 1)
            rhs = Aw @ z[sub, :, None]
            coef = np.linalg.solve(gram + 1e-9*np.eye(gram.shape[-1]), rhs)
            frames = (coef.transpose(0, 2, 1) @ Aw)[:, 0]
            for s, frame in zip(starts[idx[sub]], frames):
                y[s:s+N] += frame
        waves[name] = y/np.maximum(den, 1e-8)
    return waves


def matched_fit(y, idx, z, power):
    """Same active frames and same frequency band as M90, then median over frames."""
    estimated = np.lib.stride_tricks.sliding_window_view(y, N)[::HOP][idx]
    diff = (z-estimated+estimated.mean(axis=1, keepdims=True))*W
    residual = abs(np.fft.rfft(diff, axis=1))**2
    return np.median(1 - residual[:,LO:HI+1].sum(1)/power[:,LO:HI+1].sum(1))


def analyze(p, example_dir=None):
    x = read_audio(p)
    idx, z, db = get_frames(x)
    power = abs(np.fft.rfft(z*W, axis=1))**2
    m, cover, centers = map(np.asarray, zip(*(ranked_bands(s) for s in power)))
    peaks = track_peaks(power, centers)
    f0, score = pitch(z)
    good = score >= .70
    h1, h2 = harmonics(power, f0)
    pair = np.sort(peaks[:, :2], axis=1)
    ratio = pair[:, 1]/pair[:, 0]
    harmonic_pair = np.all(np.abs(np.sort(centers[:, :2], axis=1) -
                                       np.rint(f0[:, None]*[1, 2]/BIN)) <= 2, axis=1)
    details, marks = event(idx, db, f0, good)
    row = dict(file=p.name, source=p.name.split("-")[1], active=len(idx), M90=np.median(m),
               good_n=int(good.sum()), pitch_coverage=good.mean(), ratio2_rate=np.mean(abs(ratio-2)<=.10),
               top2_is_H12=harmonic_pair[good].mean(), H1_share=np.median(h1[good]),
               H2_share=np.median(h2[good]), H12_share=np.median((h1+h2)[good]),
               H12_all=np.median(h1+h2), **details)
    row.update({f"band{k}":np.median(cover[:, k-1]) for k in KSET})
    freqs = {"fixed2":np.tile([600., 1200.], (len(idx), 1)),
             "harm2":f0[:, None]*[1, 2], "harm5":f0[:, None]*np.arange(1, 6),
             "free2":peaks[:, :2], "free5":peaks[:, :5], "free10":peaks}
    waves = resynthesize(x, idx, z, freqs)
    for name, y in waves.items():
        row["fit_"+name] = 1 - np.sum((x-y)**2)/np.sum(x*x)
    row["matched5"] = matched_fit(waves["free5"],idx,z,power)
    if example_dir:
        example_dir.mkdir(exist_ok=True, parents=True)
        # A shared gain protects against clipping and preserves differences in level.
        listening = {"original":x, **waves}
        gain = .93/max(np.max(abs(y)) for y in listening.values())
        for name, y in listening.items():
            write_audio(example_dir/(name+".wav"), y*gain)
    frames = [dict(file=p.name, frame_1based=i+1, center_s=(i*HOP+N/2)/SR, dB=db[j],
                   event_half=marks[j], F0_Hz=f0[j], correlation=score[j], good=int(good[j]),
                   peak1_Hz=peaks[j,0], peak2_Hz=peaks[j,1], ratio=ratio[j], H12_top=int(harmonic_pair[j]),
                   M90=m[j], H1=h1[j], H2=h2[j], **{f"band{k}":cover[j,k-1] for k in KSET})
              for j, i in enumerate(idx)]
    sensitivity = []
    for criterion, level, gap, pick, lo, hi in (
            (.70,-20,.20,.90,150,1000), (.60,-20,.20,.90,150,1000), (.80,-20,.20,.90,150,1000),
            (.70,-15,.20,.90,150,1000), (.70,-25,.20,.90,150,1000), (.70,-20,.10,.90,150,1000),
            (.70,-20,.30,.90,150,1000), (.70,-20,.20,.95,150,1000), (.70,-20,.20,.90,100,1500)):
        f, q = (f0,score) if (lo,hi,pick)==(150,1000,.90) else pitch(z, lo, hi, pick)
        keep = q >= criterion
        ev, _ = event(idx, db, f, keep, level, gap)
        h12 = harmonics(power, f).sum(axis=0)
        sensitivity.append(dict(file=p.name, min_corr=criterion, dB=level, gap=gap, pick=pick,
                                min_Hz=lo, max_Hz=hi, good_n=int(keep.sum()),
                                H12_share=np.median(h12[keep]) if keep.any() else np.nan, **ev))
    return row, frames, sensitivity


def crow_control(p):
    """Use the same unconstrained peak model. Do not impose a rooster F0 prior."""
    x = read_audio(p)
    idx, z, _ = get_frames(x)
    power = abs(np.fft.rfft(z*W, axis=1))**2
    m, cover, centers = map(np.asarray, zip(*(ranked_bands(s) for s in power)))
    peaks = track_peaks(power, centers)
    row = dict(file=p.name, source=p.name.split("-")[1], active=len(idx), M90=np.median(m))
    row.update({f"band{k}":np.median(cover[:, k-1]) for k in KSET})
    waves = resynthesize(x, idx, z, {f"free{k}":peaks[:, :k] for k in (2,5,10)})
    for name, y in waves.items():
        row["fit_"+name] = 1 - np.sum((x-y)**2)/np.sum(x*x)
    row["matched5"] = matched_fit(waves["free5"],idx,z,power)
    return row


def ranks(a):
    a = np.asarray(a)
    return (a[:,None]>a).sum(axis=1) + .5*((a[:,None]==a).sum(axis=1)+1)


def describe(rows, group):
    """Report equally weighted files and separately source medians (not individuals)."""
    keys = ["M90","matched5"]+[f"band{k}" for k in KSET]+[k for k in rows[0] if k.startswith("fit_")]
    if group=="rooster":
        keys += ["H12_share","H12_all","top2_is_H12","first_Hz","last_Hz","first_IQR_Hz","last_IQR_Hz"]
    srcs = sorted({r["source"] for r in rows})
    out = []
    for unit in ("file", "source"):
        data = {}
        for k in keys:
            if unit=="file":
                a = np.array([r[k] for r in rows])
            else:
                a = np.array([np.median(b) if b else np.nan for src in srcs
                              for b in [[r[k] for r in rows if r["source"]==src and np.isfinite(r[k])]]])
            data[k] = a
            q1, med, q3 = np.nanpercentile(a, [25, 50, 75])
            out.append(dict(group=group, unit=unit, metric=k, n=np.isfinite(a).sum(),
                            q1=q1, value=med, q3=q3, n_ge_90pct=(a>=.90).sum() if k.startswith(("band","fit_","H12")) else ""))
        for metric in ("fit_free5","matched5"):
            rho = np.corrcoef(ranks(data["M90"]), ranks(data[metric]))[0,1]
            out.append(dict(group=group, unit=unit, metric="spearman_M90_"+metric, n=len(data["M90"]),
                            q1="", value=rho, q3="", n_ge_90pct=""))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent/"results")
    parser.add_argument("--no-crow", action="store_true", help="Omit the optional 40-file comparison group")
    args = parser.parse_args()
    paths = sorted((args.root/"ASAS_Final_Project_SoundFile"/"rooster").glob("*.wav"))
    assert len(paths)==40, "Expected 40 rooster WAV files under --root/ASAS_Final_Project_SoundFile/rooster"
    with (args.root/"median-480"/"recordings.csv").open(encoding="utf-8-sig") as f:
        baseline = {r["File"]: r for r in csv.DictReader(f) if r["Group"] in ("rooster", "crow")}
    rows, frames, tests = [], [], []
    for p in paths:
        examples = {EXAMPLE:"audio", "4-164021-A-1.wav":"audio_H2", "2-81270-A-1.wav":"audio_H3"}
        row, f, t = analyze(p, args.out/examples[p.name] if p.name in examples else None)
        assert float(baseline[p.name]["M90"])==row["M90"], p.name
        assert int(baseline[p.name]["ActiveFrames"])==row["active"], p.name
        rows.append(row)
        frames.extend(f)
        tests.extend(t)
        print(f"{len(rows):02d}  {p.name}   {row['good_n']}/{row['active']}   {row['last_Hz']:.1f} Hz", flush=True)
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out/"per_file.csv", rows)
    write_csv(args.out/"per_frame.csv", frames)
    write_csv(args.out/"sensitivity.csv", tests)
    summary = describe(rows, "rooster")
    if not args.no_crow:
        crow_paths = sorted((args.root/"ASAS_Final_Project_SoundFile"/"crow").glob("*.wav"))
        assert len(crow_paths)==40
        crows = []
        for p in crow_paths:
            r = crow_control(p)
            assert float(baseline[p.name]["M90"])==r["M90"], p.name
            assert int(baseline[p.name]["ActiveFrames"])==r["active"], p.name
            crows.append(r)
            print("Crow control", len(crows), p.name, flush=True)
        write_csv(args.out/"crow_control.csv", crows)
        summary.extend(describe(crows, "crow"))
    write_csv(args.out/"summary.csv", summary)
    print("Checked individual M90 and frame counts for all files.")
    print("Files, sources, frames:", len(rows), len({r["source"] for r in rows}), len(frames))
    for key in list(rows[0])[3:]:
        vals = np.asarray([r[key] for r in rows])
        print(f"{key:18s}  n={np.isfinite(vals).sum():2d}  Q1/median/Q3", np.nanpercentile(vals, [25,50,75]))


if __name__ == "__main__":
    main()
