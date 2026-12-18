"""Recompute objective measures from the exact listening clips, independently of scores."""
from pathlib import Path
import argparse
import csv
import hashlib
import os
import re
import wave
import numpy as np

BASE = Path(__file__).resolve().parent
SRC = BASE.parents[1] / '01_Listening'
KEY = BASE.parent / 'key.csv'
SR, N, HOP = 44100, 2048, 512
WIN = np.hanning(N)
LO = int(np.ceil(80 * N / SR))
HI = int(np.floor(10000 * N / SR))
SHOW = {'C': ('A2', 'S1'), 'T': ('A8', 'N24')}


def mp3_reader():
    """Use python-soundfile or a local libsndfile 1.2+ compiled with MPEG support."""
    if not os.environ.get('LIBSNDFILE'):
        import soundfile as sf

        def decode(p):
            a, rate = sf.read(str(p), dtype='float64')
            if rate != SR or a.ndim != 1:
                raise ValueError(f'Expected 44.1 kHz mono in {p}')
            return a
        return decode

    import ctypes as c

    class Info(c.Structure):
        _fields_ = [('frames', c.c_longlong), ('rate', c.c_int), ('channels', c.c_int),
                    ('format', c.c_int), ('sections', c.c_int), ('seekable', c.c_int)]

    lib = c.CDLL(os.environ['LIBSNDFILE'])
    windows = os.name == 'nt'
    op = lib.sf_wchar_open if windows else lib.sf_open
    op.restype = c.c_void_p
    op.argtypes = [c.c_wchar_p if windows else c.c_char_p, c.c_int, c.POINTER(Info)]
    lib.sf_readf_double.restype = c.c_longlong
    lib.sf_readf_double.argtypes = [c.c_void_p, c.POINTER(c.c_double), c.c_longlong]
    lib.sf_close.argtypes = [c.c_void_p]

    def decode(p):
        info = Info()
        handle = op(str(p) if windows else os.fsencode(p), 0x10, c.byref(info))
        if not handle:
            raise OSError(f'MP3 decoding failed for {p}')
        try:
            if info.rate != SR or info.channels != 1:
                raise ValueError(f'Expected 44.1 kHz mono in {p}')
            a = np.empty(info.frames, dtype=np.float64)
            if lib.sf_readf_double(handle, a.ctypes.data_as(c.POINTER(c.c_double)),
                                   info.frames) != info.frames:
                raise OSError(f'Short read in {p}')
            return a
        finally:
            lib.sf_close(handle)
    return decode


def load(r, decode):
    p = (SRC / r['audio']).resolve()
    if p.parent != (SRC / 'audio').resolve():
        raise ValueError('Unexpected audio directory')
    if hashlib.sha256(p.read_bytes()).hexdigest() != r['sha256']:
        raise ValueError(f'Audio does not match key.csv: {p.name}')
    if p.suffix == '.mp3':
        a = decode(p)
    elif p.suffix == '.wav':
        with wave.open(str(p), 'rb') as f:
            if f.getparams()[:3] != (1, 2, SR):
                raise ValueError(f'Expected PCM16 44.1 kHz mono in {p}')
            a = np.frombuffer(f.readframes(f.getnframes()), '<i2').astype(float) / 32768
    else:
        raise ValueError(f'Unknown audio extension in {p.name}')
    n = round((float(r['end_s']) - float(r['start_s'])) * SR)
    if len(a) != n or not np.isfinite(a).all() or not np.any(a):
        raise ValueError(f'Check decoder, length and samples of {p.name}: {len(a)} vs {n}')
    return a


def stft(a):
    frames = np.lib.stride_tricks.sliding_window_view(a, N)[::HOP]
    z = frames - frames.mean(axis=1, keepdims=True)
    rms2 = (z*z).mean(axis=1)
    return np.abs(np.fft.rfft(z * WIN))[:, LO:HI+1]**2, rms2


def top_five(b):
    # Local maxima in descending order, same ±2-bin policy as ranked_bands().
    r = b.copy()
    ix = np.flatnonzero((r >= np.r_[-np.inf, r[:-1]]) & (r > np.r_[r[1:], -np.inf]))
    ix = ix[np.argsort(-r[ix], kind='stable')]
    pos = 0
    for _ in range(5):
        while pos < len(ix) and r[ix[pos]] == 0:
            pos += 1
        i = ix[pos] if pos < len(ix) else r.argmax()
        r[max(0, i-2):i+3] = 0
    return 1. - r.sum()/b.sum()


def features(b):
    b = b[b.max(axis=1) > 0]
    if not len(b):
        raise ValueError('No frames with energy in the measurement band')
    floor = b.max(axis=1, keepdims=True) * 1e-12
    q = np.maximum(b, floor)
    flatness = np.exp(np.log(q).mean(axis=1)) / q.mean(axis=1)
    return np.median(flatness), np.median([top_five(frame) for frame in b])


def envelope(a):
    cs = np.r_[0., np.cumsum(a*a)]
    return np.sqrt(np.maximum((cs[176:] - cs[:-176])[::22] / 176, 0.))


def compare(q, b):
    floor = b.max(axis=1, keepdims=True) * 1e-7
    delta = 10*np.log10(np.maximum(q, floor) / np.maximum(b, floor))
    lsd = np.sqrt((delta**2).mean(axis=1)).mean()
    sc = np.sqrt(((np.sqrt(q) - np.sqrt(b))**2).sum() / b.sum())
    return lsd, sc


def analyze(clips, decode, plots):
    ref = clips['ref']
    x = load(ref, decode)
    target = np.sqrt(np.mean(x*x))
    p, rms2 = stft(x)
    active = rms2 >= rms2.max()*1e-3
    b = p[active]
    flatness, tonality = features(b)
    reference_env = envelope(x)
    output = []
    visible = ('ref', *SHOW.get(ref['id'][0], ('ADD', 'SUB')))
    panels = {}
    for model, row in clips.items():
        y = x if model == 'ref' else load(row, decode)
        rms = np.sqrt(np.mean(y*y))
        q = p if model == 'ref' else stft(y * (target/rms))[0]
        lsd, sc = compare(q[active], b)
        measured_flat, measured_tone = features(q[active])
        env = float(np.corrcoef(reference_env, envelope(y))[0, 1])
        if not np.isfinite([flatness, tonality, lsd, sc, measured_flat, measured_tone, env]).all():
            raise ValueError(f'Invalid result in {row["id"]}/{model}')
        output.append(dict(id=row['id'], model=model, lsd_db=round(lsd, 6), sc=round(sc, 7),
                           flatness=round(flatness, 12), tonality=round(tonality, 9),
                           model_flatness=round(measured_flat, 12), model_tonality=round(measured_tone, 9),
                           envelope_r=round(env, 7),
                           active_frames=active.sum(), total_frames=len(p), duration_s=len(y)/SR,
                           rms_dbfs=round(20*np.log10(rms), 6), peak=round(abs(y).max(), 7),
                           source=row['source'], file=row['file'], start_s=row['start_s'],
                           end_s=row['end_s'], codec=Path(row['audio']).suffix[1:],
                           sha256=row['sha256']))
        if model in visible:
            panels[model] = (q, lsd, sc)
    if plots:
        draw_spectra(ref, visible, panels, flatness, tonality, active, plots)
    return output


def draw_spectra(ref, visible, panels, flatness, tonality, active, folder):
    from PIL import Image, ImageDraw, ImageFont
    regular = os.environ.get('FONT_TC', 'C:/Windows/Fonts/msjh.ttc')
    bold = os.environ.get('FONT_TC_BOLD', 'C:/Windows/Fonts/msjhbd.ttc')
    chinese = Path(regular).is_file()
    def font(size, strong=False):
        if chinese:
            path = bold if strong and Path(bold).is_file() else regular
            return ImageFont.truetype(path, size)
        return ImageFont.load_default(size=size)

    navy, muted, teal = '#142D47', '#425B73', '#006F67'
    im = Image.new('RGB', (1440, 960), '#FFFFFF')
    d = ImageDraw.Draw(im)
    def label(x, y, t, size, color=navy, strong=False, anchor='lm'):
        d.text((x, y), t, fill=color, font=font(size, strong), anchor=anchor)
    def tr(zh, en):
        return zh if chinese else en

    # Dark violet to pale yellow, monotonic relative luminance.
    stops = np.array([[10,17,37],[31,41,82],[60,64,136],[45,111,159],
                      [16,153,156],[93,195,136],[192,225,109],[255,247,171]])
    lut = np.stack([np.interp(np.linspace(0, 7, 256), np.arange(8), c)
                    for c in stops.T], axis=1).round().astype(np.uint8)
    title = tr(ref['condition'], ref['group'].capitalize())
    label(45, 49, f"{ref['id']}   /   {title}", 36, strong=True)
    clip = f"{ref['file']}    {float(ref['start_s']):.2f}–{float(ref['end_s']):.2f} s"
    label(45, 96, clip, 22, muted)
    label(1396, 31, tr('相對參考音全段最強功率', 'Power relative to reference maximum'),
          19, muted, anchor='rm')
    im.paste(Image.fromarray(lut[None]).resize((357, 14)), (1039, 55))
    for k in range(5):
        anchor = ('lm' if k == 0 else 'rm' if k == 4 else 'mm')
        label(1039+357*k/4, 89, str(-80+20*k) + (' dB' if k == 4 else ''), 18,
              muted, anchor=anchor)
    d.line((45, 133, 1396, 133), fill='#CBD7DF', width=2)
    x0, x1, height = 125, 1395, 178
    peak = np.max(panels['ref'][0])
    duration = float(ref['end_s'])-float(ref['start_s'])
    k = {'C':10,'T':8,'I':8}.get(ref['id'][0], 5)
    exc = {'H':tr('脈衝與噪聲', 'pulse + noise')}.get(ref['id'][0],tr('白噪聲', 'noise'))
    tags = [tr('參考音','Reference'), tr(f'加法合成 · 自由 {k} 峰', f'Additive · {k} peaks'),
            tr(f'減法合成 · 24 階 LPC · {exc}', f'Subtractive · LPC 24 · {exc}')]
    for n, model in enumerate(visible):
        p, lsd, sc = panels[model]
        y = 198 + 238*n
        label(x0, y-31, tags[n] + '    /    '+model, 23, teal, True)
        flat_text = format(flatness, '.5f' if flatness >= 1e-4 else '.2e')
        note = (tr('平坦度','Flatness')+f'  {flat_text}      '+
                tr('前五峰功率比','Five-peak power')+f'  {tonality:.1%}') if n == 0 else (
                f'LSD  {lsd:.2f} dB       SC  {sc:.3f}')
        label(x1, y-31, note, 21, navy, True, 'rm')
        db = 10*np.log10(np.maximum(p / peak, 1e-8))
        data = np.clip((db.T[::-1] + 80)*255/80, 0, 255).round().astype('uint8')
        # Each column represents a complete window centered at N/2 + i*HOP.
        left = x0+round((N-HOP)/(2*SR*duration)*(x1-x0))
        right = left+round(len(p)*HOP/(SR*duration)*(x1-x0))
        tile = Image.fromarray(data).resize((len(p), height), Image.Resampling.BOX)
        tile = tile.resize((right-left, height), Image.Resampling.NEAREST)
        d.rectangle((x0, y, x1-1, y+height-1), fill='#E3EAF0')
        im.paste(Image.fromarray(lut[np.array(tile)]), (left, y))
        for hz, txt in [(10000,'10'), (5000,'5'), (80,'0.08')]:
            yi = y + (10000-hz)/9920 * (height-1)
            label(x0-15, yi, txt, 17, muted, anchor='rm')
            d.line((x0-9, yi, x0-1, yi), fill=muted, width=2)
        label(30, y+height/2, 'kHz', 17, muted)
    bottom = 198 + 2*238 + height
    for j in range(6):
        x = x0 + j*(x1-x0)/5
        d.line((x, bottom, x, bottom+7), fill=muted, width=2)
        t = f'{j*duration/5:.3f}'.rstrip('0').rstrip('.')
        label(x, bottom+26, t+' s', 19, muted, anchor='mm')
    label(x0, 927, tr('灰邊為無完整音框中心的區間。深色區仍可能有聲音。',
                       'Grey margins fall outside the plotted frame centers.'), 17, muted)
    label(x1, 927, f'Hann 2048     /     Hop 512     /     {active.sum()} of {len(active)} frames',
          17, muted, anchor='rm')
    im.quantize(256, dither=Image.Dither.NONE).save(folder / (ref['id'] + '.png'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=BASE)
    parser.add_argument('--no-plots', action='store_true')
    args = parser.parse_args()
    grouped = {}
    with KEY.open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            if not re.fullmatch(r'[CTFHI]\d{2}', row['id']):
                raise ValueError('Unknown trial identifier')
            trial = grouped.setdefault(row['id'], {})
            if row['model'] in trial:
                raise ValueError('Duplicate (id, model)')
            trial[row['model']] = row
    if len(grouped) != 24 or sum(map(len, grouped.values())) != 131:
        raise ValueError('Expected 24 trials and 131 clips')
    args.out.mkdir(parents=True, exist_ok=True)
    plots = None if args.no_plots else args.out / 'spectrograms'
    if plots:
        plots.mkdir(exist_ok=True)
    decode = mp3_reader()
    results = []
    for trial in grouped.values():
        results.extend(analyze(trial, decode, plots))
    with (args.out / 'metrics.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
    print(f'{len(grouped)} trials, {len(results)} clips. Output: {args.out}')


if __name__ == '__main__':
    main()
