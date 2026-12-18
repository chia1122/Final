"""Unmodified measurement and fit functions extracted from rooster_experiment.py."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import csv, wave
from pathlib import Path
import numpy as np

SR, N, HOP = 44100, 2048, 512
W = np.hanning(N)
BIN = SR / N
LO, HI = int(np.ceil(80 / BIN)), int(np.floor(10000 / BIN))
KSET = (1, 2, 3, 4, 5, 6, 8, 10)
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


def ranks(a):
    a = np.asarray(a)
    return (a[:,None]>a).sum(axis=1) + .5*((a[:,None]==a).sum(axis=1)+1)


