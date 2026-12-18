"""Synthetic controls for the ASAS cricket analysis. Run: python controls.py

Python 3.10+ and NumPy only. Writes results/controls.csv next to this file.
Each condition is a 1 s, mono, float64 signal. The first four controls contain
no noise. Multitone signals have equal-amplitude, zero-phase sinusoids spaced
360 Hz apart. The pulsed control repeats a 20 ms tone burst every 40 ms, with
2 ms raised-cosine onset and release, without resetting carrier phase.

Noise is real Gaussian white noise with only 80..10000 Hz bins retained in
the 1 s DFT. Each seed (1..10) uses the same noise draw at all requested
SNRs. SNR is the ratio of summed, in-band STFT powers of the *separate*
carrier and noise components over all frames, before summing waveforms.
All test signals are peak-scaled to 0.95 after mixing, without quantization.
These controls illustrate metric behavior, not species or source counts.
"""
from pathlib import Path
import csv
import numpy as np

FS, N, HOP = 44100, 2048, 512
WINDOW = np.hanning(N)
FREQ = np.fft.rfftfreq(N, 1 / FS)
IN_BAND = (FREQ >= 80) & (FREQ <= 10000)
SEEDS = range(1, 11)
SNRS_DB = (20, 12, 10, 9, 8, 7, 6, 3, 0)
TIME = np.arange(FS) / FS


def spectrum(x):
    frames = np.lib.stride_tricks.sliding_window_view(x, N)[::HOP]
    y = frames - frames.mean(axis=1, keepdims=True)
    var = np.mean(y**2, axis=1)
    power = np.abs(np.fft.rfft(y * WINDOW, axis=1))**2
    return power[:, IN_BAND], var >= var.max() * 1e-3


def count_bands(power, original=True):
    """Count bands in descending original peak order or by remaining maximum."""
    p = power.copy()
    target = 0.90 * p.sum()
    peaks = np.empty(0, dtype=int)
    if original:
        peaks = np.flatnonzero((p >= np.r_[-np.inf, p[:-1]]) &
                               (p > np.r_[p[1:], -np.inf]))
        peaks = peaks[np.argsort(-p[peaks], kind="stable")]
    covered = 0.
    pos = count = 0
    while covered < target:
        if pos < len(peaks):
            center = peaks[pos]
            pos += 1
            if p[center] == 0:
                continue
        else:
            center = p.argmax()
        part = p[max(0, center - 2):center + 3]
        covered += part.sum()
        part[:] = 0
        count += 1
    return count


def tones(freqs):
    return sum(np.sin(2 * np.pi * f * TIME) for f in freqs) / np.sqrt(len(freqs))


def pulsed_carrier(carrier):
    t = (np.arange(FS) % round(.040 * FS)) / FS
    ramp = np.clip(np.minimum(t, .020 - t) / .002, 0, 1)
    return carrier * (0.5 - 0.5 * np.cos(np.pi * ramp))


def noise_at_unit_power(seed):
    rng = np.random.Generator(np.random.PCG64(seed))
    z = np.fft.rfft(rng.standard_normal(FS))
    f = np.fft.rfftfreq(FS, 1 / FS)
    z[(f < 80) | (f > 10000)] = 0.
    noise = np.fft.irfft(z, n=FS)
    return noise / np.sqrt(spectrum(noise)[0].sum())


def measure(condition, freqs, x, seed=None, snr=None):
    power, active = spectrum(x * (0.95 / np.max(np.abs(x))))
    assert active.all() and len(active) == 83
    original = [count_bands(p) for p in power[active]]
    greedy = [count_bands(p, original=False) for p in power[active]]
    return dict(condition=condition, tones_Hz="|".join(map(str, freqs)),
                SNR_dB=snr, seed=seed, active_frames=int(active.sum()),
                M90=float(np.median(original)), M90_greedy=float(np.median(greedy)))


def run():
    single = (5000,)
    carrier = tones(single)
    rows = []
    for freqs in (single, (4820, 5180), (4460, 4820, 5180, 5540)):
        result = measure(f"tones_{len(freqs)}", freqs, tones(freqs))
        assert result["M90"] == result["M90_greedy"] == len(freqs)
        rows.append(result)
    rows.append(measure("pulsed", single, pulsed_carrier(carrier)))
    power = spectrum(carrier)[0].sum()
    noises = {seed: noise_at_unit_power(seed) for seed in SEEDS}
    for snr in SNRS_DB:
        for seed, noise in noises.items():
            component = noise * np.sqrt(power * 10**(-snr / 10))
            actual = 10 * np.log10(power / spectrum(component)[0].sum())
            assert abs(actual - snr) < 1e-9
            rows.append(measure("tone_noise", single, carrier + component, seed, snr))
    out = Path(__file__).resolve().parent / "results" / "controls.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Condition / SNR     trials     M90 [min, max]     Greedy [min, max]")
    for key in ("tones_1", "tones_2", "tones_4", "pulsed", *SNRS_DB):
        subset = [r for r in rows if key in (r["condition"], r["SNR_dB"])]
        print(f"{key!s:>15} {len(subset):>10}", end="")
        for metric in ("M90", "M90_greedy"):
            values = [r[metric] for r in subset]
            print(f"  {np.median(values):>6g} [{min(values):>3g}, {max(values):>3g}]", end="")
        print()
    print(out)


if __name__ == "__main__":
    run()
