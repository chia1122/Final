"""Reproduce the original M90 measurement and compare two spectral-band choices."""

from __future__ import annotations

import numpy as np


_FS = 44100
_N = 2048
_HOP = 512
_FREQ = np.fft.rfftfreq(_N, 1 / _FS)
_BAND = (_FREQ >= 80) & (_FREQ <= 10000)
_BAND_FREQ = _FREQ[_BAND]
_PAIR = np.zeros(_BAND_FREQ.size, dtype=bool)
for _hz in (1300, 2600):
    _k = int(np.argmin(np.abs(_BAND_FREQ - _hz)))
    _PAIR[_k - 2 : _k + 3] = True


def _peak_stats(power: np.ndarray) -> tuple[int, float]:
    """Count disjoint power contributions until M90 and also measure two picks."""
    residual = power.copy()
    total = power.sum()
    if total <= 0:
        raise ValueError("No power in the analysis band.")
    # Match MATLAB's left-inclusive, right-exclusive local maxima and tie order.
    padded = np.pad(power, 1, constant_values=-np.inf)
    peaks = np.flatnonzero((power >= padded[:-2]) & (power > padded[2:]))
    peaks = peaks[np.argsort(-power[peaks], kind="stable")]
    pos = count = m90 = 0
    covered = pair_share = 0.0
    while not m90 or count < 2:
        if pos < len(peaks):
            k = peaks[pos]
            pos += 1
            if residual[k] == 0:
                continue
        else:
            k = int(np.argmax(residual))
            if residual[k] == 0:
                # One band may already cover all nonzero bins.
                pair_share = 1.0
                break
        span = slice(max(0, k - 2), k + 3)
        covered += residual[span].sum()
        residual[span] = 0.0
        count += 1
        if count == 2:
            pair_share = min(1.0, covered / total)
        if not m90 and covered >= 0.9 * total:
            m90 = count
    return m90, float(pair_share)


def measure(x: np.ndarray) -> dict[str, int | float]:
    """Measure mono 44.1 kHz audio with the project's 2048-point, 512-hop FFT.

    Exclude frames more than 30 dB below the maximum mean-removed RMS.
    For each retained frame, remove its mean, apply a symmetric Hann window,
    and measure FFT power in 80–10000 Hz. Return the active frame count, median
    M90, and median shares (fractions, not percentages) captured by the fixed
    1300/2600 Hz pair and by two adaptive M90 selections. Each selection spans
    its center bin plus up to two bins on each side; overlaps count only once.
    main_hz is the strongest bin after summing power across all active frames.
    """
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 1 or x.size < _N or not np.isfinite(x).all():
        raise ValueError("Expected at least 2048 finite mono samples.")
    frames = np.lib.stride_tricks.sliding_window_view(x, _N)[::_HOP]
    frames = frames - frames.mean(axis=1, keepdims=True)
    energy = (frames * frames).mean(axis=1)
    if energy.max() <= 0:
        raise ValueError("Silent or constant signal.")
    frames = frames[energy >= energy.max() * 1e-3]
    power = np.abs(np.fft.rfft(frames * np.hanning(_N), axis=1)[:, _BAND]) ** 2
    counts, adaptive = zip(*(_peak_stats(row) for row in power))
    fixed = power[:, _PAIR].sum(axis=1) / power.sum(axis=1)
    return {
        "active_frames": int(len(frames)),
        "m90": float(np.median(counts)),
        "fixed_pair_share": float(np.median(fixed)),
        "top2_share": float(np.median(adaptive)),
        "main_hz": float(_BAND_FREQ[np.argmax(power.sum(axis=0))]),
    }


if __name__ == "__main__":
    import csv
    import wave
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    folder = root / "ASAS_Final_Project_SoundFile" / "frog"
    with (root / "median-480" / "recordings.csv").open(encoding="utf-8-sig", newline="") as f:
        baseline = {r["File"]: r for r in csv.DictReader(f) if r["Group"] == "frog"}
    assert len(baseline) == 40 and set(baseline) == {p.name for p in folder.glob("*.wav")}
    results = []
    for name, reference in baseline.items():
        with wave.open(str(folder / name), "rb") as wav:
            assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, _FS)
            samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2") / 32768.0
        result = measure(samples)
        assert result["active_frames"] == int(reference["ActiveFrames"]), name
        assert result["m90"] == float(reference["M90"]), name
        results.append(result)
    print(f"ActiveFrames and M90 match for all {len(results)} recordings.")
    for key in results[0]:
        values = [r[key] for r in results]
        print(key, "min / median / max", min(values), np.median(values), max(values))
