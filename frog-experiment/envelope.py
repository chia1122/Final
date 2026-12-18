"""Short-time RMS and pulse-train measurements, no species labels or target periods."""
from pathlib import Path
import csv, wave
import numpy as np

BASE = Path(__file__).resolve().parent
OUT = BASE / "results"
FS, N, HOP = 44100, 2048, 512
W, STEP = 176, 22
MS = 1000 / FS

def read(path):
    with wave.open(str(path), "rb") as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (FS, 1, 2)
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)/32768

def save_audio(path, x):
    assert np.max(abs(x)) < 1
    with wave.open(str(path), "wb") as w:
        w.setparams((1,2,FS,0,"NONE","not compressed"))
        w.writeframes(np.rint(32767*x).astype("<i2").tobytes())

def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

def read_csv(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def rms(x, width=W, step=STEP):
    """RMS after subtracting each rectangular window's own mean."""
    p, q = (np.r_[0., np.cumsum(y)] for y in (x, x*x))
    mean = (p[width::step]-p[:-width:step])/width
    var = (q[width::step]-q[:-width:step])/width - mean**2
    return np.sqrt(np.maximum(0.,var))

def frames(x):
    v = rms(x,N,HOP)
    return np.flatnonzero(v >= v.max()*10**(-30/20))*HOP

def ac_peak(e):
    """Normalized linear ACF. Reject zero lag, monotone shoulders and negative maxima."""
    h = e - np.convolve(e, np.ones(301)/301, "same")
    nfft = 1 << (2*len(h)-1).bit_length()
    ac = np.fft.irfft(np.abs(np.fft.rfft(h,nfft))**2,nfft)[:int(100/(STEP*MS))+2]
    ac /= max(ac[0],1e-30)
    a = np.flatnonzero((ac[1:-1]>ac[:-2]) & (ac[1:-1]>=ac[2:]))+1
    a = a[(a*STEP*MS>=7) & (a*STEP*MS<=100) & (ac[a]>0)]
    if not len(a):
        return 0, 0.
    k = int(a[np.argmax(ac[a])])
    return k, float(ac[k])

def peaks(e, threshold):
    """Require a distinct half-height dip on each side, with linear crossing interpolation."""
    limit = e.max()*10**(threshold/20)
    cand = np.flatnonzero((e[1:-1]>e[:-2]) & (e[1:-1]>=e[2:]) & (e[1:-1]>=limit))+1
    indices, widths = [], []
    max_side = int(60/(STEP*MS))
    for p in cand:
        half = e[p]/2
        a, b = p-1, p+1
        while a>0 and half<e[a]<e[p] and p-a<max_side:
            a -= 1
        while b<len(e)-1 and half<e[b]<=e[p] and b-p<max_side:
            b += 1
        if e[a]<=half and e[b]<=half:
            left = a + (half-e[a])/(e[a+1]-e[a])
            right = b - (half-e[b])/(e[b-1]-e[b])
            indices.append(p)
            widths.append((right-left)*STEP*MS)
    return np.array(indices,int), np.array(widths,float)

def detect(x, width=W, threshold=-20, cutoff=.40, tol=.20, min_peaks=6):
    e = rms(x,width)
    lag, rho = ac_peak(e)
    pp, widths = peaks(e, threshold)
    times = pp*STEP + width//2
    delta = np.diff(pp)
    match = (abs(delta-lag)<=tol*lag+1e-10) & (lag>0)
    d = np.diff(np.r_[0,match,0].astype(int))
    groups = []
    for a,b in zip(np.flatnonzero(d==1),np.flatnonzero(d==-1)):
        if b-a+1>=min_peaks:
            groups.append(np.arange(a,b+1))
    keep = groups if rho>=cutoff else []
    selected = np.concatenate(keep) if keep else np.array([],int)
    intervals = np.concatenate([np.diff(times[g]) for g in keep])*MS if keep else []
    def med(values):
        return float(np.median(values)) if len(values) else None
    summary = dict(acf_ms=lag*STEP*MS if lag else None, acf_r=rho if lag else None,
                   acf_pass=int(rho>=cutoff), n_candidates=len(pp), local_runs=len(groups),
                   runs=len(keep), pulses=len(selected), gaps=len(intervals),
                   period_ms=med(intervals), fwhm_ms=med(widths[selected]))
    return summary, e, times, widths, keep

def coverage(starts, times, groups, width):
    """Count detected peaks in centered half-open windows, restricted to a single train."""
    left = starts+(N-width)//2
    counts = np.zeros(len(left), int)
    for g in groups:
        t = times[g]
        c = np.searchsorted(t,left+width)-np.searchsorted(t,left)
        counts = np.maximum(counts,c)
    return counts

def synth(period_ms=22., pulse=True, smooth=False):
    """Controlled approximation, phase continuous. All conditions share the same tone pair."""
    t = np.arange(int(round(FS*(.20+.001*period_ms*36))))/FS
    rel = (t-.1)*1000
    u = rel % period_ms
    in_call = (rel>=0)&(rel<35*period_ms+11)
    carrier = np.sin(2*np.pi*2600*t) + 10**(-9/20)*np.sin(2*np.pi*1300*t)
    def curve(z):
        return np.expm1(-3*np.clip(z,0,1))/np.expm1(-3.)
    shape = np.where(u<4,curve(u/4),1-curve((u-4)/7))
    if not pulse:
        shape = np.clip(np.minimum(rel,35*period_ms+11-rel)/4,0,1)
    amp = shape*in_call
    if smooth:
        # A long rectangular power average, evaluated every sample to isolate window length.
        amp = np.sqrt(np.maximum(0,np.convolve(amp**2,np.ones(N)/N,'same')))
    x = amp*carrier
    return x*(.11/np.sqrt(np.mean(x*x)))

