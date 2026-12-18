from pathlib import Path
import csv
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
SOURCE = OUT.parent / "ASAS_Final_Project_SoundFile" / "\u6211\u89ba\u5f97\u4e0d\u932f\u7684"
N, HOP, FS = 2048, 512, 44100
WINDOW = np.hanning(N)
LAGS = np.arange(int(np.ceil(FS / 5000)), FS // 100 + 1)
FONT_DIR = Path("C:/Windows/Fonts")


def wav_samples(path):
    with wave.open(str(path)) as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, FS):
            raise ValueError(f"Expected mono 16-bit PCM at {FS} Hz: {path}")
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2") / 32768
    peak = np.max(np.abs(samples))
    return samples * (0.9 / peak) if peak else samples


def measure(samples):
    frames = np.lib.stride_tricks.sliding_window_view(samples, N)[::HOP]
    centered = frames - frames.mean(axis=1, keepdims=True)
    rms = np.sqrt(np.mean(centered**2, axis=1))
    # Peak-relative energy gate. A tiny absolute floor also excludes digital silence.
    active = rms >= max(rms.max() * 10**(-30 / 20), 1e-12)
    power = abs(np.fft.rfft(centered * WINDOW))**2
    frequencies = np.fft.rfftfreq(N, 1 / FS)
    band = power[:, (frequencies >= 80) & (frequencies <= 10000)]
    average = band.mean(axis=1)
    safe = np.maximum(band, average[:, None] * 1e-12)
    flatness = np.full(len(frames), np.nan)
    valid = active & (average > 0)
    flatness[valid] = 10 / np.log(10) * (np.log(safe[valid]).mean(axis=1) - np.log(average[valid]))

    # Linear autocorrelation, with overlap-specific energy normalization.
    acf = np.fft.irfft(abs(np.fft.rfft(centered, n=2*N))**2, n=2*N)
    cumulative = np.pad(np.cumsum(centered**2, axis=1), ((0, 0), (1, 0)))
    norm = np.sqrt(cumulative[:, N-LAGS] * (cumulative[:, -1:] - cumulative[:, LAGS]))
    corr = np.divide(acf[:, LAGS], norm, out=np.zeros_like(norm), where=norm > 0)
    # Require a local maximum to avoid counting the broad zero-lag peak.
    peaks = (corr[:, 1:-1] > corr[:, :-2]) & (corr[:, 1:-1] >= corr[:, 2:])
    strength = np.where(peaks, corr[:, 1:-1], 0).max(axis=1)
    tonality = np.where(active, np.clip(strength, 0, 1), np.nan)
    times = (np.arange(len(frames))*HOP + (N-1)/2) / FS
    return times, power, frequencies, rms, active, flatness, tonality


def draw_plot(path, label, duration, metrics):
    times, power, frequencies, _, active, flatness, tonality = metrics
    image = Image.new("RGB", (1250, 815), "#ffffff")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(FONT_DIR / "arial.ttf"), 17)
    title = ImageFont.truetype(str(FONT_DIR / "arialbd.ttf"), 27)
    ink = "#19273a"
    left, right = 106, 1105
    width = right - left
    draw.text((left, 20), label, font=title, fill=ink)
    draw.text((left, 59), "Spectrogram  |  44.1 kHz  |  Hann 2048  |  Hop 512", font=font, fill=ink)
    start = round(left + (times[0] - HOP / (2*FS)) / duration * width)
    end = round(left + (times[-1] + HOP / (2*FS)) / duration * width)
    palette = np.array([(12, 13, 34), (53, 26, 102), (132, 37, 109),
                        (210, 70, 82), (250, 146, 62), (252, 246, 180)])

    def colors(db):
        scaled = np.clip((db + 75) / 75, 0, 1) * (len(palette)-1)
        return np.stack([np.interp(scaled, np.arange(len(palette)), c)
                         for c in palette.T], axis=-1).astype("uint8")

    top, bottom = 90, 391
    # Interpolate frequency rows to make the plot extent exactly 0 to 10 kHz.
    bins = np.linspace(10000, 0, bottom-top) / (FS/N)
    lo = bins.astype(int)
    fraction = (bins-lo)[:, None]
    relative = 10*np.log10(np.maximum(power.T / max(power.max(), 1e-300), 1e-15))
    db = relative[lo] * (1-fraction) + relative[lo+1] * fraction
    draw.rectangle((left, top, right, bottom), fill="#e9edf2")
    image.paste(Image.fromarray(colors(db)).resize((end-start, bottom-top)), (start, top))
    scale = colors(np.linspace(0, -75, bottom-top)[:, None])
    image.paste(Image.fromarray(scale).resize((18, bottom-top)), (1122, top))
    for value in (0, -25, -50, -75):
        draw.text((1149, top-value/75*(bottom-top)-9), str(value), font=font, fill=ink)
    draw.text((1122, bottom+13), "dB rel.", font=font, fill=ink)
    draw.text((21, top-25), "kHz", font=font, fill=ink)
    for khz in range(0, 11, 2):
        y = bottom-khz/10*(bottom-top)
        draw.text((58, y-9), str(khz), font=font, fill=ink)

    def trace(top, bottom, values, low, high, ticks, name, color):
        draw.text((left, top-27), name, font=font, fill=ink)
        draw.rectangle((left, top, right, bottom), fill="#f6f8fa")
        for t, selected in zip(times, active):
            if not selected:
                x = left + t/duration*width
                half = HOP / (2*FS*duration) * width
                draw.rectangle((x-half, top, x+half, bottom), fill="#e1e6eb")
        for value in ticks:
            y = bottom-(bottom-top)*(value-low)/(high-low)
            draw.line((left, y, right, y), fill="#cfd7df")
            draw.text((52, y-9), f"{value:g}", font=font, fill=ink)
        previous = None
        for t, value in zip(times, values):
            if not np.isfinite(value):
                previous = None
                continue
            x = left+t/duration*width
            y = bottom-(bottom-top)*(np.clip(value, low, high)-low)/(high-low)
            if previous is not None:
                draw.line((*previous, x, y), fill=color, width=2)
            previous = (x, y)

    trace(455, 553, flatness, -100, 0, [-100, -50, 0], "Spectral Flatness (dB, 80 Hz–10 kHz)", "#087f8c")
    trace(620, 718, tonality, 0, 1, [0, .5, 1], "Tonality (normalized autocorrelation)", "#87368e")
    for t in np.linspace(0, duration, 6):
        x = left+t/duration*width
        for y in (391, 553, 718):
            draw.line((x, y, x, y+5), fill=ink)
        draw.text((x, 728), f"{t:g}", font=font, fill=ink, anchor="mt")
    draw.text((605, 754), "Time (s)", font=font, fill=ink, anchor="mt")
    draw.text((left, 784), "Gray shading marks frames below the relative RMS threshold.", font=font, fill=ink)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    summary, frame_rows = [], []
    for path in sorted(SOURCE.glob("*/*.wav")):
        category = path.parent.name
        samples = wav_samples(path)
        metrics = measure(samples)
        times, _, _, rms, active, sf, tone = metrics
        img = Path("plots") / category / f"{path.stem}.png"
        draw_plot(OUT / img, f"{category} / {path.name}", len(samples)/FS, metrics)
        stats = [*np.nanpercentile(sf, [25, 50, 75]), *np.nanpercentile(tone, [25, 50, 75])]
        summary.append([category, path.name, len(samples)/FS, len(times), int(active.sum()),
                        round(active.mean()*100, 2), *np.round(stats, 5), img.as_posix()])
        frame_rows.extend([category, path.name, round(t, 6), int(on),
                           round(20*np.log10(max(r, 1e-15)), 4),
                           round(f, 5) if np.isfinite(f) else "",
                           round(p, 5) if np.isfinite(p) else ""]
                          for t, on, r, f, p in zip(times, active, rms, sf, tone))
    if not summary:
        raise FileNotFoundError(SOURCE)
    write_csv(OUT/"summary.csv", ["category", "file", "duration_s", "frames", "active_frames",
              "active_pct", "flatness_db_p25", "flatness_db_median", "flatness_db_p75",
              "tonality_p25", "tonality_median", "tonality_p75", "plot"], summary)
    write_csv(OUT/"frames.csv", ["category", "file", "center_s", "active",
                                "rms_dbfs_normalized", "flatness_db", "tonality"], frame_rows)
    print(f"{len(summary)} WAVs, {len(frame_rows)} frames")


if __name__ == "__main__":
    main()
