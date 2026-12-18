"""Periodicity and harmonic alignment on the same 2048-sample reference frames."""
from core import SR, N, HOP, BIN, LO, HI, np

K = (1, 2, 3, 5, 8, 10, 12)
SIZES = (2048, 1024, 512)
A, B = round(SR/1000), round(SR/150)


def center(z, n):
    zz = z[:, (N-n)//2:(N+n)//2]
    return zz-zz.mean(1, keepdims=True)


def autocorrelation(x):
    # As in the rooster experiment, normalize both lag-dependent overlap energies.
    n = x.shape[1]
    ac = np.fft.irfft(abs(np.fft.rfft(x, 2*n))**2)
    cs = np.c_[np.zeros(len(x)), np.cumsum(x*x, axis=1)]
    k = np.arange(A-1, B+2)
    corr = ac[:, k]/np.sqrt(np.maximum(cs[:, n-k]*(cs[:, -1:]-cs[:, k]), 1e-30))
    mid = corr[:, 1:-1]
    peaks = np.where((mid >= corr[:, :-2]) & (mid > corr[:, 2:]), mid, -np.inf)
    best = peaks.max(1)
    col = np.argmax(peaks >= .90*best[:, None], 1)+1
    missing = best <= 0
    col[missing] = mid[missing].argmax(1)+1
    l, m, r = corr[np.arange(len(x))[:, None], col[:, None]+np.arange(-1, 2)].T
    delta = np.clip(.5*(l-r)/np.minimum(l-2*m+r, -1e-15), -.5, .5)
    return np.clip(SR/(k[col]+delta), 150, 1000), np.where(missing, 0, m)


def yin(x):
    # Fixed support d(tau) for all lags. CMNDF and first trough below threshold.
    n = x.shape[1]
    w = n-(B+1)
    tau = np.arange(1, B+2)
    c = np.c_[np.zeros(len(x)), np.cumsum(x*x, axis=1)]
    cross = np.fft.irfft(np.conj(np.fft.rfft(x[:, :w], 2*n))*np.fft.rfft(x, 2*n))
    d = np.maximum(0., c[:, w:w+1]+c[:, w+tau]-c[:, tau]-2*cross[:, tau])
    avg = np.cumsum(d, axis=1)/tau
    v = np.c_[np.ones(len(x)), np.divide(d, avg, out=np.ones_like(d), where=avg>1e-20)]
    mid = v[:, A:B+1]
    trough = (mid < v[:, A-1:B]) & (mid <= v[:, A+1:B+2])
    ok = trough & (mid < .10)
    col = np.where(ok.any(1), ok.argmax(1), mid.argmin(1))+A
    l, m, r = v[np.arange(len(x))[:, None], col[:, None]+np.arange(-1, 2)].T
    dlag = np.clip(.5*(l-r)/np.maximum(l-2*m+r, 1e-15), -.5, .5)
    return np.clip(SR/(col+dlag), 150, 1000), m, ok.any(1), (trough & (mid < .20)).any(1)


def med(a, minimum=1):
    return float(np.median(a)) if len(a)>=minimum else np.nan


def harmonic(power, f0, width=2):
    # Explicit set union, clipped to the original band even at its edges.
    p = power[:, LO:HI+1]
    mask = np.zeros_like(p, bool)
    den = p.sum(1)
    out = {}
    for k in range(1, max(K)+1):
        idx = np.rint(k*f0[:, None]/BIN).astype(int)+np.arange(-width, width+1)
        i,j = np.where((idx>=LO) & (idx<=HI))
        mask[i, idx[i,j]-LO] = True
        if k in K:
            out[k] = np.sum(mask*p, 1)/den
    return out


def quantify(idx, z, power, m, row, frame):
    for n in SIZES:
        x = center(z, n)
        f, r = autocorrelation(x)
        yf, cm, yo, relaxed = yin(x)
        ok = r>=.70
        both = ok & yo
        same = both & (np.abs(1200*np.log2(f/yf))<=50)
        row.update({f'acf_{n}':ok.mean(), f'r_{n}':med(r), f'yin_{n}':yo.mean(),
                    f'yin20_{n}':relaxed.mean(), f'both_{n}':both.mean(),
                    f'agree50_{n}':same.sum()/both.sum() if both.any() else np.nan})
        frame.update({f'f0_{n}':f, f'r_{n}':r, f'yin_f0_{n}':yf, f'cmndf_{n}':cm,
                      f'yin_ok_{n}':yo.astype(int)})
        for name, ff, valid in [('acf', f, ok), ('yin', yf, yo)]:
            # Gaps in the active frame list are never bridged.
            pairs = (np.diff(idx)==1) & valid[1:] & valid[:-1]
            change = np.abs(np.diff(ff))[pairs]
            trusted = ff[valid]
            stem = f'{name}{n}_'
            row.update({stem+'n':valid.sum(), stem+'pairs':pairs.sum(), stem+'Hz':med(trusted,10),
                        stem+'iqr_Hz':np.ptp(np.percentile(trusted,[25,75])) if len(trusted)>=10 else np.nan,
                        stem+'diff_Hz':med(change,5), stem+'diff_cents':med(np.abs(1200*np.diff(np.log2(ff)))[pairs],5)})
        if n==N:
            pitch, good, yinf, ygood = f, ok, yf, yo
    actual = harmonic(power, pitch)
    low, high = harmonic(power, pitch*.90), harmonic(power, pitch*1.10)
    for k in K:
        v, ctrl = actual[k], (low[k]+high[k])/2
        frame[f'her{k}'] = v
        frame[f'shift{k}'] = ctrl
        for suffix, use, count in [('all',np.ones(len(z),bool),1),('good',good,10)]:
            row[f'her{k}_{suffix}'] = med(v[use],count)
            row[f'shift{k}_{suffix}'] = med(ctrl[use],count)
            row[f'gain{k}_{suffix}'] = med((v-ctrl)[use],count)
    row['her12_yin'] = med(harmonic(power,yinf)[12][ygood],10)
    row['her12_narrow'] = med(harmonic(power,pitch,1)[12])
    row['her12_wide'] = med(harmonic(power,pitch,3)[12])
    row['m90_good'] = med(m[good],10)
    row['m90_weak'] = med(m[~good],10)
    row['high_m_n'] = int((m>10).sum())
    row['tracked_given_high_m'] = good[m>10].mean() if row['high_m_n']>=10 else np.nan
    row['her12_high_m'] = med(actual[12][m>10],10)
    row['her12_weak'] = med(actual[12][~good],10)
    return pitch, good

