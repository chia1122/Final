"""Encode the two measured sets of peaks, autocorrelations and fresh excitations.

The compact binary format is decoded by live-core.js. No fitted sine weights
or selectable output waveforms are needed here.
"""
from compare import HERE, OUT, GROUPS, get_frames, pitch, track_peaks, read_audio, read_csv, np, W, HOP, N, SR
import rooster_experiment as base
import subtractive


def measure(raw):
    idx, frames, _ = get_frames(raw)
    power = abs(np.fft.rfft(frames * W)) ** 2
    original = base.KSET
    try:
        base.KSET = (*original, 32)
        peaks = np.array([base.ranked_bands(p)[2] for p in power])
    finally:
        base.KSET = original
    return idx, track_peaks(power, peaks)


def build():
    folder = OUT / "live"
    folder.mkdir(exist_ok=True)
    for row in read_csv(OUT / "examples.csv"):
        group = row["group"]
        path = HERE.parent / "ASAS_Final_Project_SoundFile" / group / row["file"]
        x = read_audio(OUT / group / "original.wav")
        idx, frames, _ = get_frames(x)
        starts = idx * HOP
        assert len(x) == SR * 5 and len(idx) == int(row["active"])
        target = folder / (group + ".bin")
        if path.is_file():
            raw_idx, hz = measure(read_audio(path))
            assert np.array_equal(idx, raw_idx)
        else:
            # Rebuild from the archived ranked frequencies without ESC-50.
            cached = np.fromfile(target, "<f8", 99 * len(idx), offset=16).reshape(-1, 99)
            assert np.array_equal(cached[:, 0], starts)
            hz = cached[:, 2:34]
        assert hz.shape == (len(idx), 32) and np.isfinite(hz).all()
        r = np.fft.irfft(abs(np.fft.rfft(frames * W, 2*N))**2)[:, :65].copy()
        r /= r[:, :1]
        r[:, 0] += 1e-9
        energy = (frames * frames * W).sum(1)
        features = np.column_stack((starts, energy, hz, r))
        seed = subtractive.SEED + GROUPS.index(group)
        src = subtractive.excitation(len(x), starts, *pitch(frames), seed)
        # Pack the union of active excitation spans, including filter warm-up.
        used = np.zeros(len(src), dtype=bool)
        for start in starts:
            used[start:start + 2*N] = True
        src = src[used]
        scale = np.max(abs(src)) / 32767
        packed = (np.array([len(idx), scale], "<f8").tobytes()
                  + features.astype("<f8").tobytes()
                  + np.rint(src / scale).astype("<i2").tobytes())
        target.write_bytes(packed)
        print(group, len(idx), "frames,", len(packed), "bytes")


if __name__ == "__main__":
    build()
