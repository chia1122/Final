"""Re-run the 40 full crow clips under five paired S1/H1 noise seeds.

Run after experiment.py --part full. Each trial uses the same source noise
for S1 and H1 within a file. Replicates measure sensitivity to excitation,
not independent recordings. Trial zero must reproduce the main results.
"""
import argparse
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch

import experiment as ex
import lpc
import pitch
from core import N, SR, W, get_frames, np, read_audio, resynthesize, write_csv


MODELS = {k: ex.PARAMS[k] for k in ('S1', 'H1')}
METRICS = ('fit', 'LSD_dB', 'envelope_dB')
TRIALS = range(5)


def run(path):
    x = read_audio(path)
    assert len(x) == 5 * SR
    idx, z, _ = get_frames(x)
    power = np.abs(np.fft.rfft(z * W)) ** 2
    a, _ = lpc.analyze(z)
    f0, r = pitch.autocorrelation(pitch.center(z, N))
    harmonic = resynthesize(x, idx, z, {'A4': f0[:, None] * np.arange(1, 11)})['A4']
    base = zlib.crc32(f'{path.name}/A'.encode('utf-8'))
    rows = []
    # Restrict the main evaluator to these two methods, without duplicating
    # its DSP or changing experiment.py's module state outside this block.
    with patch.dict(ex.PARAMS, MODELS, clear=True):
        for trial in TRIALS:
            seed = base + trial
            waves = lpc.synthesize(x, idx, z, a, f0, harmonic, seed)
            metrics, _ = ex.evaluate(x, idx, power, waves, r >= .70, {}, seed)
            for m in metrics:
                rows.append(dict(file=path.name, trial=trial, seed=seed, method=m['method'],
                                 **{key: m[key] for key in METRICS}))
    return rows


def summarize(rows, refs):
    files = sorted({r['file'] for r in rows})
    data = {(r['file'], r['trial'], r['method']): r for r in rows}
    assert len(files) == 40 and len(data) == len(rows) == 400
    for (file, method), ref in refs.items():
        trial0 = data[file, 0, method]
        assert trial0['seed'] == int(ref['seed'])
        np.testing.assert_allclose([trial0[k] for k in METRICS],
                                   [float(ref[k]) for k in METRICS], rtol=0, atol=1.e-7)
    for method, n in MODELS.items():
        cost = np.median([float(refs[f, method]['param_sec']) for f in files])
        print(f'{method}: {n} parameters/active frame, median {cost:g}/s')
    for metric in METRICS:
        x = {m: np.array([[data[f, t, m][metric] for f in files] for t in TRIALS])
             for m in MODELS}
        for method, values in x.items():
            assert np.all(np.isfinite(values))
            print(metric, method, 'file median per trial', np.median(values, axis=1))
        diff = x['H1'] - x['S1']
        wins = diff > 0 if metric == 'fit' else diff < 0
        print('  paired H1-S1 medians', np.median(diff, axis=1))
        print('  H1 wins per trial', wins.sum(axis=1),
              'all five', wins.all(axis=0).sum(),
              'never', (~wins).all(axis=0).sum(),
              'on five-trial mean', np.sum(diff.mean(axis=0) * (1 if metric == 'fit' else -1) > 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ex.HERE.parent)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    refs = {(r['file'], r['method']): r for r in ex.load(ex.OUT / 'full_models.csv')
            if r['group'] == 'crow' and r['kind'] == 'A' and r['method'] in MODELS}
    paths = sorted((args.root.resolve() / 'ASAS_Final_Project_SoundFile' / 'crow').glob('*.wav'))
    assert len(paths) == 40 and len(refs) == 80
    with ProcessPoolExecutor(max_workers=args.workers) as workers:
        rows = [r for file_rows in workers.map(run, paths) for r in file_rows]
    summarize(rows, refs)
    write_csv(ex.OUT / 'seeds.csv', rows)


if __name__ == '__main__':
    main()
