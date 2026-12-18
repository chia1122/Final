// Short-time sinusoidal synthesis, matching fit_additive in synthesize.py.
// Keep one model per reference. Changing K re-solves the weighted fit for the
// first K peaks; it does not simply mute some terms of a fixed 32-peak fit.
function prepareAdditive(frames) {
  const n = 2048, half = n / 2, fs = 44100, maxK = 32;
  const bin = 2 * Math.PI / n, step = 2 * Math.PI / (n - 1);
  const lo = Math.ceil(80 * n / fs), hi = Math.floor(10000 * n / fs);
  const win = Float64Array.from({length: n}, (_, j) => 0.5 - 0.5 * Math.cos(j * step));
  const re = new Float64Array(n), im = new Float64Array(n);
  const even = new Float64Array(half), odd = new Float64Array(half);
  const p = new Float64Array(hi + 2);

  // Centered Fourier transform of the symmetric Hann window. Product-to-sum
  // gives all weighted Gram entries in O(K²), rather than O(N K²).
  function dirichlet(w) {
    return Math.abs(w) < 1e-13 ? n : Math.sin(half * w) / Math.sin(w / 2);
  }
  function hann(w) {
    return 0.5 * dirichlet(w) + 0.25 * (dirichlet(w + step) + dirichlet(w - step));
  }

  // L and L⁻¹b from a Cholesky factorization. Their first K rows already
  // contain the corresponding factors for the K strongest components.
  function factor(a, b, m) {
    for (let i = 0; i < m; i++) {
      const row = i * m;
      for (let j = 0; j <= i; j++) {
        const other = j * m;
        let v = a[row+j];
        for (let k = 0; k < j; k++) v -= a[row+k] * a[other+k];
        a[row+j] = i === j ? Math.sqrt(v) : v / a[other+j];
      }
      for (let k = 0; k < i; k++) b[i] -= a[row+k] * b[k];
      b[i] /= a[row+i];
    }
  }

  function analyze(y) {
    let energy = 0;
    for (let j = 0; j < n; j++) {
      energy += y[j]*y[j];
      re[j] = y[j]*win[j];
    }
    if (energy < n * 1e-16) return null;
    // Reflection about the center separates the cosine and sine systems.
    for (let j = 0; j < half; j++) {
      const right = re[half+j], left = re[half-1-j];
      even[j] = right + left;
      odd[j] = right - left;
    }
    im.fill(0);
    fft(re, im);
    for (let j = lo-1; j <= hi+1; j++) p[j] = re[j]*re[j] + im[j]*im[j];
    const peaks = [];
    for (let j = lo; j <= hi; j++) {
      if (p[j] >= p[j-1] && p[j] > p[j+1]) peaks.push(j);
    }
    if (!peaks.length) return null;
    peaks.sort((a, b) => p[b] - p[a] || a - b);
    const floor = p[peaks[0]] * 1e-7;
    const centers = [];
    nextPeak: for (const j of peaks) {
      if (p[j] < floor) break;
      for (const k of centers) if (Math.abs(k - j) < 3) continue nextPeak;
      centers.push(j);
      if (centers.length === maxK) break;
    }
    const m = centers.length;
    const w = new Float64Array(m);
    const Lc = new Float64Array(m*m), Ls = new Float64Array(m*m);
    const bc = new Float64Array(m), bs = new Float64Array(m);
    for (let i = 0; i < m; i++) {
      const k = centers[i];
      const l = Math.log(Math.max(1e-30, p[k-1]));
      const mid = Math.log(Math.max(1e-30, p[k]));
      const r = Math.log(Math.max(1e-30, p[k+1]));
      const offset = 0.5 * (l-r) / Math.min(l-2*mid+r, -1e-20);
      w[i] = (k + Math.max(-0.5, Math.min(0.5, offset))) * bin;
      for (let j = 0; j <= i; j++) {
        const diff = 0.5 * hann(w[i] - w[j]);
        const sum = 0.5 * hann(w[i] + w[j]);
        const ridge = i === j ? 1e-8 : 0;
        Lc[i*m+j] = diff + sum + ridge;
        Ls[i*m+j] = diff - sum + ridge;
      }
      const dc = Math.cos(w[i]), ds = Math.sin(w[i]);
      let c = Math.cos(w[i]/2), s = Math.sin(w[i]/2);
      let rc = 0, rs = 0;
      for (let j = 0; j < half; j++) {
        rc += even[j]*c;
        rs += odd[j]*s;
        const next = c*dc - s*ds;
        s = s*dc + c*ds;
        c = next;
      }
      bc[i] = rc;
      bs[i] = rs;
    }
    factor(Lc, bc, m);
    factor(Ls, bs, m);
    return {m, w, Lc, Ls, bc, bs};
  }
  return {win, fits: frames.map(analyze)};
}

// Back-substitution in each truncated system. Called by both the renderer
// and the per-frame readout so that they use exactly the same parameters.
function solveAdditiveFit(fit, count, cosine, sine) {
  const {m, Lc, Ls, bc, bs} = fit;
  const k = Math.min(count, m);
  for (let i = k-1; i >= 0; i--) {
    let a = bc[i], b = bs[i];
    for (let j = i+1; j < k; j++) {
      a -= Lc[j*m+i] * cosine[j];
      b -= Ls[j*m+i] * sine[j];
    }
    cosine[i] = a / Lc[i*m+i];
    sine[i] = b / Ls[i*m+i];
  }
  return k;
}

// A * cos(2π f t + phase), t = 0 at the midpoint. Amplitudes precede
// frame-level normalization, overlap-add and the shared envelope adjustment.
function additiveFrame(model, count, zeroBasedIndex) {
  const fit = model.fits[zeroBasedIndex];
  if (!fit) return [];
  const c = new Float64Array(count), s = new Float64Array(count);
  const k = solveAdditiveFit(fit, count, c, s);
  return Array.from({length: k}, (_, i) => ({
    hz: fit.w[i] * 44100 / (2*Math.PI),
    amplitude: Math.hypot(c[i], s[i]),
    phase: Math.atan2(-s[i], c[i])
  }));
}

function renderAdditive(model, count) {
  if (!Number.isInteger(count) || count < 1 || count > 32) {
    throw new RangeError('K must be an integer from 1 to 32.');
  }
  const {win, fits} = model;
  const n = win.length, half = n / 2, hop = 512;
  const out = new Float64Array((fits.length - 1) * hop + n);
  const wave = new Float64Array(n);
  const cosine = new Float64Array(count), sine = new Float64Array(count);
  for (let frame = 0; frame < fits.length; frame++) {
    const fit = fits[frame];
    if (!fit) continue;
    const w = fit.w;
    const k = solveAdditiveFit(fit, count, cosine, sine);
    wave.fill(0);
    for (let i = k-1; i >= 0; i--) {
      const a = cosine[i], b = sine[i];
      // Generate a centered oscillator pair at t = ±(j+1/2).
      const dc = Math.cos(w[i]), ds = Math.sin(w[i]);
      let c = Math.cos(w[i]/2), s = Math.sin(w[i]/2);
      for (let j = 0; j < half; j++) {
        wave[half+j] += a*c + b*s;
        wave[half-1-j] += a*c - b*s;
        const next = c*dc - s*ds;
        s = s*dc + c*ds;
        c = next;
      }
    }
    let power = 0;
    for (let j = 0; j < n; j++) power += wave[j]*wave[j]*win[j];
    const gain = 1 / Math.max(1e-15, Math.sqrt(power / ((n-1)/2)));
    const start = frame * hop;
    for (let j = 0; j < n; j++) out[start+j] += wave[j]*win[j]*gain;
  }
  return out;
}
