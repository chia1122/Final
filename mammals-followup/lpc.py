"""Autocorrelation LPC and source-filter resynthesis for the ASAS experiment.

NumPy only. Signals use 44.1 kHz. Rows are active 2048-sample frames after
removing the unweighted frame mean. idx is zero-based on the full hop grid.
"""
import numpy as np


SR, N, HOP, ORDER = 44100, 2048, 512, 24
W = np.hanning(N)
LAGS = np.abs(np.subtract.outer(np.arange(ORDER), np.arange(ORDER)))
FREQ = np.fft.rfftfreq(N, 1 / SR)
BAND = np.flatnonzero((FREQ >= 80) & (FREQ <= 10000))
LEFT = np.maximum(0, BAND - 5)
RIGHT = np.minimum(len(FREQ), BAND + 6)


def _fit(y):
    """Autocorrelation Yule-Walker solution with the MATLAB diagonal load."""
    power = np.abs(np.fft.rfft(y, 2 * N, axis=1)) ** 2
    r = np.fft.irfft(power, axis=1)[:, :ORDER + 1].copy()
    r /= np.maximum(r[:, :1], 1.e-30)
    r[:, 0] += 1.e-9
    a = np.ones((len(y), ORDER + 1))
    a[:, 1:] = np.linalg.solve(r[:, LAGS], -r[:, 1:, None])[:, :, 0]
    return a, power[:, ::2]


def _smoothed_db(p):
    # movmean(...,11) across the whole one-sided spectrum BEFORE band selection.
    running = np.cumsum(np.pad(p, ((0, 0), (1, 0))), axis=1)
    s = (running[:, RIGHT] - running[:, LEFT]) / (RIGHT - LEFT)
    return 10 * np.log10(np.maximum(s / np.maximum(s.max(1, keepdims=True), 1.e-30), 1.e-7))


def analyze(z):
    """Return LPC denominators [n,25] and gain-aligned envelope RMSE [n], dB."""
    a, power = _fit(z * W)
    model = 1 / np.abs(np.fft.rfft(a, N, axis=1)) ** 2
    return a, np.std(_smoothed_db(power) - _smoothed_db(model), axis=1)


def _pulses(n, starts, f0):
    """A continuous pulse clock, with linear interpolation of F0 and pulse timing."""
    t = np.arange(-N, n)
    rate = np.interp(t, starts + N / 2, f0) / SR
    phase = np.cumsum(rate)
    # Locate exact phase crossings and share a pulse between adjacent samples.
    k = np.flatnonzero(np.diff(np.floor(phase))) + 1
    back = (phase[k] - np.floor(phase[k])) / rate[k]
    pulses = -rate  # subtract the local DC level
    pulses[k - 1] += back
    pulses[k] += 1 - back
    return pulses


def _filter(a, source, starts, target, den):
    """Filter each frame including an N-sample prefix for IIR state warm-up."""
    blocks = np.lib.stride_tricks.sliding_window_view(source, 2 * N)[starts].T.copy()
    # Vectorize over independent filters and iterate over time. Each denominator
    # is fixed for one block. No periodic wraparound or phase reset at hops.
    b = np.ascontiguousarray(-a[:, :0:-1].T)
    y = np.zeros((2 * N + ORDER, len(starts)))
    for i, u in enumerate(blocks):
        y[i + ORDER] = u + np.einsum("ij,ij->j", b, y[i:i + ORDER])
    signal = y[N + ORDER:].T
    gain = np.sqrt(np.sum(target**2 * W, axis=1) /
                   np.maximum(np.sum(signal**2 * W, axis=1), 1.e-30))
    out = np.zeros_like(den)
    for start, v, g in zip(starts, signal, gain):
        out[start:start + N] += (g * W) * v
    return out / den


def synthesize(x, idx, z, a, f0, harmonic, seed):
    """Return S1 noise-LPC, S2 pulse-LPC, and H1 harmonic + noise-LPC.

    S1 and H1 share the same white-noise realization. H1 fits a separate LPC
    to the residual of the supplied A4 waveform. The continuous pulse clock
    and noise sequence include the N-sample warm-up preceding sample zero.
    Per-frame gains match Hann-weighted energy before overlap-add. No
    whole-record normalization or clipping is performed here.
    """
    starts = HOP * np.asarray(idx, dtype=int)
    noise = np.random.default_rng(seed).standard_normal(len(x) + N)
    pulses = _pulses(len(x), starts, f0)
    residual = np.lib.stride_tricks.sliding_window_view(x - harmonic, N)[starts]
    residual -= residual.mean(axis=1, keepdims=True)
    ar, _ = _fit(residual * W)
    den = np.zeros(len(x))
    for s in range(0, len(x) - N + 1, HOP):
        den[s:s + N] += W
    den = np.maximum(den, 1.e-8)
    return {
        "S1": _filter(a, noise, starts, z, den),
        "S2": _filter(a, pulses, starts, z, den),
        "H1": harmonic + _filter(ar, noise, starts, residual, den),
    }
