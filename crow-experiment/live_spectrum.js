// Mean unscaled rFFT power at the original active frame offsets (in samples).
function crowSpectrum(x, starts) {
  const n = 2048, half = n >>> 1;
  const out = new Float32Array(half + 1);
  if (!starts.length) return out;
  const re = new Float64Array(n), im = new Float64Array(n);
  const cos = new Float64Array(half), sin = new Float64Array(half);
  const win = new Float64Array(n), rev = new Uint16Array(n);
  const sum = new Float64Array(half + 1);
  for (let i = 0; i < n; i++) {
    win[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (n - 1));
    rev[i] = (rev[i >>> 1] >>> 1) | ((i & 1) * half);
  }
  for (let i = 0; i < half; i++) {
    cos[i] = Math.cos(-2 * Math.PI * i / n);
    sin[i] = Math.sin(-2 * Math.PI * i / n);
  }
  // Pack two real frames into a single complex FFT. For a final unpaired
  // frame the imaginary input is zero, so every frame is counted once.
  for (let f = 0; f < starts.length; f += 2) {
    const a = starts[f], b = starts[f + 1] ?? a;
    if (a < 0 || b < 0 || a + n > x.length || b + n > x.length)
      throw new RangeError('Invalid spectrum frame offset');
    const paired = f + 1 < starts.length;
    let ma = 0, mb = 0;
    for (let j = 0; j < n; j++) {
      ma += x[a + j];
      mb += x[b + j];
    }
    ma /= n;
    mb /= n;
    for (let j = 0; j < n; j++) {
      const k = rev[j];
      re[k] = (x[a + j] - ma) * win[j];
      im[k] = paired ? (x[b + j] - mb) * win[j] : 0;
    }
    for (let step = 1, stride = half; step < n; step <<= 1, stride >>= 1) {
      for (let base = 0; base < n; base += step * 2) {
        const end = base + step;
        for (let i = base, w = 0; i < end; i++, w += stride) {
          const j = i + step;
          const r = re[j] * cos[w] - im[j] * sin[w];
          const v = re[j] * sin[w] + im[j] * cos[w];
          re[j] = re[i] - r;
          im[j] = im[i] - v;
          re[i] += r;
          im[i] += v;
        }
      }
    }
    // The symmetric power average cancels both cross terms of FFT(a + ib).
    for (let k = 0; k <= half; k++) {
      const j = (n - k) & (n - 1);
      sum[k] += 0.5 * (re[k]*re[k] + im[k]*im[k] + re[j]*re[j] + im[j]*im[j]);
    }
  }
  for (let k = 0; k <= half; k++) out[k] = sum[k] / starts.length;
  return out;
}
