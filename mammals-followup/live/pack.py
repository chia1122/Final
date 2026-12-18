"""Build packed PCM, feature grids and repeatable excitation for the live mammal lab.

Run with Python 3 + NumPy from any directory. Data come from the original ASAS
project and the eight blind-test selections in mammals-followup/results.
"""
import base64
import hashlib
import json
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from experiment import core, np, SR, N, HOP, W, rows, pitch, get_frames, read_audio

ROOT = HERE.parent.parent
LABELS = {'cat': '貓', 'dog': '狗', 'pig': '豬', 'sheep': '羊'}
SHORT = ('T01', 'T03', 'T05', 'T08')
K = 32


def encode(x, dtype):
    return base64.b64encode(np.asarray(x, dtype=dtype).tobytes()).decode('ascii')


def analyze(trial, credit, x, offset, noise):
    idx, z, _ = get_frames(x)
    starts = idx * HOP
    r, f0 = pitch(z)
    power = abs(np.fft.rfft(z * W, axis=1)) ** 2
    m90, _, bins = map(np.asarray, zip(*(core.ranked_bands(frame) for frame in power)))
    peaks = core.track_peaks(power, bins)
    features = np.column_stack((starts, f0, peaks))
    assert features.shape == (len(z), 2 + K) and np.isfinite(features).all()
    assert (starts[-1] + N) <= len(x)

    # Each active frame's fixed filter needs the preceding N samples for warm-up.
    # Pack the union in ascending order for live_engine.js to reconstruct.
    used = np.zeros(len(noise), dtype=bool)
    for pos in starts:
        used[pos:pos + 2 * N] = True
    samples = noise[used]
    codes = np.rint(samples * (32767. / np.max(np.abs(samples))))
    return dict(id=trial['id'], group=trial['group'], file=trial['file'],
                label=LABELS[trial['group']], start=0, size=len(x), offset=offset / SR,
                m90=float(np.median(m90)), acf=round(float(np.mean(r >= .70)) * 100, 1),
                data=encode(features, '<f4'), noise=encode(codes, '<i2'),
                author=credit['author'], license=credit['original_license'], url=credit['url'])


def main():
    trials = rows(HERE.parent / 'results' / 'trials.csv')
    credits = {v['file']: v for v in rows(HERE.parent / 'results' / 'credits.csv')}
    meta = {v['file']: v for v in rows(HERE.parent / 'results' / 'files.csv')}
    ref = {v['file']: v for v in rows(HERE.parent / 'per_file.csv')}
    assert [v['id'] for v in trials] == [f'T{i:02d}' for i in range(1, 9)]
    bundles = {k: {'raw': {}, 'items': []} for k in ('full', 'mini')}
    core.KSET = (*core.KSET, K)
    for trial in trials:
        filename = trial['file']
        path = ROOT / 'ASAS_Final_Project_SoundFile' / trial['group'] / filename
        assert hashlib.sha256(path.read_bytes()).hexdigest() == meta[filename]['sha256']
        x = read_audio(path)
        assert len(x) == 5 * SR
        seed = int(trial['seed'])
        assert seed == zlib.crc32((filename + '/A').encode())
        noise = np.random.default_rng(seed).standard_normal(len(x) + N)
        for name, bundle in bundles.items():
            if name == 'mini':
                if trial['id'] not in SHORT:
                    continue
                length = round(1.20 * SR)
                half = SR // 2
                cs = np.r_[0., np.cumsum(x*x)]
                loud = int(np.argmax(cs[half:] - cs[:-half]))
                start = max(0, min(loud - (length - half) // 2, len(x) - length))
                assert start <= loud and loud + half <= start + length
            else:
                length, start = len(x), 0
            clip = x[start:start+length]
            item = analyze(trial, credits[filename], clip, start, noise[start:start+length+N])
            if name == 'full':
                assert item['acf'] == round(float(trial['acf_pass']) * 100, 1)
                assert item['m90'] == float(ref[filename]['m90'])
                assert len(base64.b64decode(item['data'])) == int(ref[filename]['frames']) * (K + 2) * 4
            bundle['raw'][filename] = {'pcm': encode(clip * 32768, '<i2')}
            bundle['items'].append(item)
    for name, bundle in bundles.items():
        assert len(bundle['raw']) == len(bundle['items']) == (8 if name == 'full' else 4)
        s = json.dumps(bundle, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
        assert '</script' not in s.lower()
        out = HERE / f'{name}.json'
        out.write_bytes(s.encode('utf-8'))
        print(out.name, out.stat().st_size, 'bytes')
        for item in bundle['items']:
            print(item['id'], item['size'], round(item['offset'], 3), item['m90'], item['acf'])


if __name__ == '__main__':
    main()
