"""ASAS controlled resynthesis. Python 3.10+, NumPy 1.24+.
Adapted from the project's mammals-followup/core.py and lpc.py.
The original inputs for all 12 examples are included in inputs/.
"""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import quote
import wave
import numpy as np

HERE = Path(__file__).resolve().parent
SR, N, HOP = 44100, 2048, 512
WINDOW = np.hanning(N)
DF = SR / N
LO, HI = int(np.ceil(80 / DF)), int(np.floor(10000 / DF))
T = (np.arange(N) - (N - 1) / 2) * (2 * np.pi / SR)
DEFAULT_K, DEFAULT_P = (2, 5, 10, 20), (8, 16, 24, 32)


def read_pcm(path):
    with wave.open(str(path), 'rb') as f:
        if (f.getnchannels(), f.getframerate(), f.getsampwidth(), f.getnframes()) != (1, SR, 2, 3*SR):
            raise ValueError(f'Unexpected input format: {path}')
        return f.readframes(f.getnframes())


def decode(b):
    return np.frombuffer(b, '<i2').astype(float) / 32768


def write_pcm(path, y):
    if not np.isfinite(y).all() or np.max(abs(y)) > 0.9:
        raise ValueError(f'Invalid samples: {path}')
    with wave.open(str(path), 'wb') as f:
        f.setparams((1, 2, SR, 0, 'NONE', 'not compressed'))
        f.writeframes(np.rint(y * 32768).astype('<i2').tobytes())
    return decode(read_pcm(path))


def rms(x):
    return np.sqrt(np.mean(x*x))


def frames(x):
    z = np.lib.stride_tricks.sliding_window_view(x, N)[::HOP]
    return z - z.mean(axis=1, keepdims=True)


def active(z):
    power = np.mean(z*z, axis=1)
    if power.max() <= 0:
        raise ValueError('Silent input')
    return np.flatnonzero(power >= 1e-3 * power.max())


def spectrum(z):
    return abs(np.fft.rfft(z * WINDOW, axis=1))[:, LO:HI+1]**2


def peak_bands(row, k):
    # Rank local maxima. Count each bin only once, even when bands overlap.
    peaks = np.flatnonzero((row >= np.r_[-1., row[:-1]]) & (row > np.r_[row[1:], -1.]))
    peaks = peaks[np.argsort(-row[peaks], kind='stable')]
    mask = np.zeros(len(row), dtype=bool)
    centers = []
    for j in peaks:
        if not mask[j] and row[j] > 0:
            centers.append(j)
            mask[max(0, j-2):j+3] = True
            if len(centers) == k:
                break
    return centers, row[mask].sum() / max(1e-30, row.sum())


def additive(z, starts, den, k_values):
    logp = np.log(np.maximum(abs(np.fft.rfft(z * WINDOW, axis=1))**2, 1e-30))
    result = {k: np.zeros_like(den) for k in k_values}
    for row, data, s in zip(logp, z, starts):
        centers, _ = peak_bands(np.exp(row[LO:HI+1]), max(k_values))
        if not centers:
            continue
        j = np.array(centers) + LO
        a, b, c = row[j-1], row[j], row[j+1]
        delta = np.clip(.5*(a-c) / np.minimum(a-2*b+c, -1e-15), -.5, .5)
        freq = np.clip((j+delta)*DF, 80, 10000)
        # Interleave sine and cosine to reuse the design matrix at smaller K.
        phase = freq[:, None] * T
        design = np.stack((np.cos(phase), np.sin(phase)), axis=1).reshape(-1, N)
        weighted = design * WINDOW
        gram = weighted @ design.T + 1e-9 * np.eye(len(design))
        rhs = weighted @ data
        for k in k_values:
            coeff = np.linalg.solve(gram[:2*k, :2*k], rhs[:2*k])
            result[k][s:s+N] += coeff @ weighted[:2*k]
    return {k: v/den for k, v in result.items()}


def noise_lpc(z, starts, den, noise, p):
    # Autocorrelation LPC, diagonally loaded and slightly bandwidth-expanded.
    power = abs(np.fft.rfft(z * WINDOW, 2*N, axis=1))**2
    ac = np.fft.irfft(power, axis=1)[:, :p+1].copy()
    ac /= np.maximum(ac[:, :1], 1e-30)
    ac[:, 0] += 1e-9
    lag = np.abs(np.subtract.outer(np.arange(p), np.arange(p)))
    a = np.linalg.solve(ac[:, lag], -ac[:, 1:, None])[:, :, 0]
    a *= .999 ** np.arange(1, p+1)
    # Each filter sees a continuous stretch of the same noise, including N
    # preceding samples that are discarded before estimating the gain.
    u = np.lib.stride_tricks.sliding_window_view(noise, 2*N)[starts].T.copy()
    coeff = np.ascontiguousarray(-a[:, ::-1].T)
    signal = np.zeros((2*N+p, len(starts)))
    for i, sample in enumerate(u):
        signal[i+p] = sample + np.einsum('ij,ij->j', coeff, signal[i:i+p])
    y = signal[N+p:].T
    gains = np.sqrt(np.sum(z*z*WINDOW, axis=1) / np.maximum(np.sum(y*y*WINDOW, axis=1), 1e-30))
    out = np.zeros_like(den)
    for s, frame, g in zip(starts, y, gains):
        out[s:s+N] += g * frame * WINDOW
    return out / den


def render(x, k_values, p_values, seed):
    xp = np.pad(x, N//2)
    z = frames(xp)
    ix = active(z)
    den = np.zeros_like(xp)
    for s in range(0, len(xp)-N+1, HOP):
        den[s:s+N] += WINDOW
    den = np.maximum(den, 1e-8)
    starts = ix*HOP
    noise = np.random.default_rng(seed).standard_normal(len(xp)+N)
    waves = {'REF': x.copy()}
    for k, y in additive(z[ix], starts, den, k_values).items():
        waves[f'A{k}'] = y[N//2:-N//2]
    for p in p_values:
        y = noise_lpc(z[ix], starts, den, noise, p)
        waves[f'N{p}'] = y[N//2:-N//2]
    taper = np.sin(np.linspace(0, np.pi/2, round(.01*SR)))**2
    for y in waves.values():
        y[:len(taper)] *= taper
        y[-len(taper):] *= taper[::-1]
        y /= rms(y)
    gain = min(10**(-26/20), .89995 / max(np.max(abs(y)) for y in waves.values()))
    return {k: v * gain for k, v in waves.items()}


def measure(y, idx, reference):
    spec = spectrum(frames(y)[idx])
    floor = 1e-7 * reference.max(axis=1, keepdims=True)
    ratio = np.maximum(spec, floor) / np.maximum(reference, floor)
    lsd = np.sqrt(np.mean((10*np.log10(ratio))**2, axis=1)).mean()
    sc = np.sqrt(np.sum((np.sqrt(spec)-np.sqrt(reference))**2) / reference.sum())
    nonzero = spec[spec.max(axis=1) > 0]
    limited = np.maximum(nonzero, 1e-12 * nonzero.max(axis=1, keepdims=True))
    flatness = np.exp(np.log(limited).mean(axis=1)) / limited.mean(axis=1)
    tonality = [peak_bands(row, 5)[1] for row in nonzero]
    return dict(lsd_db=lsd, sc=sc, flatness=np.median(flatness), tonality=np.median(tonality),
                rms_dbfs=20*np.log10(rms(y)), peak=np.max(abs(y)))


def trial(item, out, args):
    cid = item['id']
    b = read_pcm(HERE/'inputs'/f'{cid}.wav')
    if hashlib.sha256(b).hexdigest() != item['sha256_pcm']:
        raise ValueError(f'Input changed: {cid}')
    seed = int(item['seed']) + args.seed_offset
    waves = render(decode(b), args.k, args.p, seed)
    result = []
    for model, wave_data in waves.items():
        wav = f'audio/{cid}_{model}.wav'
        y = write_pcm(out/wav, wave_data)
        if model == 'REF':
            idx = active(frames(y))
            reference = spectrum(frames(y)[idx])
        stats = measure(y, idx, reference)
        param = int(model[1:]) if model != 'REF' else 0
        family = dict(R='reference', A='additive', N='subtractive')[model[0]]
        cost = dict(R=0, A=3*param, N=param+1)[model[0]]
        row = {k: item[k] for k in ('id','group','animal','file','source','start_s','end_s')}
        row.update(model=model, family=family, param=param, cost=cost)
        row.update({k:round(float(v), 10) for k,v in stats.items()})
        row.update(wav=wav, seed=seed if model.startswith('N') else '', active=len(idx))
        result.append(row)
    if np.ptp([r['rms_dbfs'] for r in result]) >= .01:
        raise ValueError(f'RMS mismatch: {cid}')
    return result


def check(out):
    with (out/'sweep.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    ids, seen, previous = set(), set(), None
    for row in rows:
        cid = row['id']
        if (cid, row['model']) in seen:
            raise ValueError(f'Duplicate model in {cid}')
        seen.add((cid, row['model']))
        if row['model'] == 'REF':
            if cid in ids:
                raise ValueError('Duplicate reference')
            ids.add(cid)
            ref = decode(read_pcm(out/row['wav']))
            idx = active(frames(ref))
            reference = spectrum(frames(ref)[idx])
            previous = cid
        if previous != cid or len(idx) != int(row['active']):
            raise ValueError(f'Invalid order or frame count: {cid}')
        y = decode(read_pcm(out/row['wav']))
        if rms(y) <= 0 or max(abs(y)) > .9 or abs(20*np.log10(rms(y)/rms(ref))) >= .01:
            raise ValueError(f'Level check failed: {cid}')
        for k,v in measure(y,idx,reference).items():
            if not np.isclose(v, float(row[k]), rtol=1e-6, atol=1e-7):
                raise ValueError(f"Metric mismatch at {row['wav']}, {k}")
    with (HERE/'sources.csv').open(encoding='utf-8-sig', newline='') as f:
        expected = {row['id'] for row in csv.DictReader(f)}
    models = {r['model'] for r in rows}
    if out == HERE:
        models = {'REF', *(f'A{k}' for k in DEFAULT_K), *(f'N{p}' for p in DEFAULT_P)}
    if ids != expected or seen != {(cid, m) for cid in expected for m in models}:
        raise ValueError('Missing clip or model')
    print(f'Checked {len(rows)} files across {len(ids)} clips.')


def update_player(out, rows):
    template = HERE/'index.html'
    if not template.is_file():
        return
    page = template.read_text(encoding='utf-8')
    payload = json.dumps(rows, separators=(',', ':'), allow_nan=False).replace('<', r'\u003c')
    tag = r'(<script type="application/json" id="sweep">).*?(</script>)'
    page, count = re.subn(tag, lambda m: m[1] + payload + m[2], page, flags=re.S)
    if count != 1:
        print('Could not locate the data block. WAV and CSV output is ready.')
        return
    # Do not embed an absolute or user-specific path in a portable page.
    for target in ('../START.html', 'README.md', 'sources.csv'):
        if out.resolve().is_relative_to(HERE.parent):
            rel = Path(os.path.relpath((HERE/target).resolve(), out.resolve())).as_posix()
            link = quote(rel, safe='/')
        else:
            link = '#'
        page = page.replace(f'href="{target}"', f'href="{link}"')
    (out/'index.html').write_text(page, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HERE/'rerun', help='new output folder')
    parser.add_argument('--check', action='store_true', help='verify distributed sweep.csv and WAVs, no writes')
    parser.add_argument('--k', nargs='+', type=int, default=DEFAULT_K)
    parser.add_argument('--p', nargs='+', type=int, default=DEFAULT_P)
    parser.add_argument('--seed-offset', type=int, default=0)
    args = parser.parse_args()
    if args.check:
        check(HERE)
        return
    for values, maximum in ((args.k, 32), (args.p, 64)):
        if min(values) < 1 or max(values) > maximum or len(set(values)) != len(values):
            parser.error(f'Use distinct positive integers up to {maximum}.')
    if args.seed_offset < 0:
        parser.error('Use a nonnegative seed offset.')
    if args.out.exists():
        parser.error('Output folder already exists. Use --out with a new folder name.')
    with (HERE/'sources.csv').open(encoding='utf-8-sig', newline='') as f:
        clips = list(csv.DictReader(f))
    (args.out/'audio').mkdir(parents=True)
    rows = []
    for item in clips:
        print('Processing', item['id'], flush=True)
        rows.extend(trial(item, args.out, args))
    with (args.out/'sweep.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    check(args.out)
    update_player(args.out, rows)


if __name__ == '__main__':
    main()
