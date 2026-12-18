/* Noise-excited, time-varying all-pole synthesis. Requires the worker's fft().
 * Input frames are already centered, padded and demeaned. Only the excitation
 * and the reference autocorrelation are retained, never its phase or residual.
 * The shared synthesis code handles OLA division, cropping and pulse shaping.
 */
function prepareLPC(frames, noise) {
  const n = 2048, hop = 512, size = 8192, half = size / 2, maxOrder = 64;
  const length = (frames.length - 1) * hop + n;
  if (!frames.length || noise.length !== length + size - n) {
    throw new RangeError('LPC frames and excitation have incompatible lengths');
  }
  const window = new Float64Array(n);
  let windowSum = 0;
  for (let i = 0; i < n; ++i) {
    window[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (n - 1));
    windowSum += window[i];
  }
  const ac = new Float64Array(2 * n), ai = new Float64Array(2 * n);
  const er = new Float64Array(size), ei = new Float64Array(size);
  const data = new Array(frames.length).fill(null);
  for (let j = 0; j < frames.length; ++j) {
    const frame = frames[j];
    let power = 0;
    for (let i = 0; i < n; ++i) {
      power += frame[i] * frame[i];
      ac[i] = frame[i] * window[i];
    }
    if (power < n * 1e-16) continue;
    ac.fill(0, n);
    ai.fill(0);
    fft(ac, ai);
    for (let i = 0; i < 2 * n; ++i) ac[i] = ac[i] * ac[i] + ai[i] * ai[i];
    ai.fill(0);
    fft(ac, ai, true);
    const r = new Float64Array(maxOrder + 1);
    r[0] = 1 + 1e-9;
    if (ac[0] > 1e-18) {
      for (let k = 1; k <= maxOrder; ++k) r[k] = ac[k] / ac[0];
    }
    // Adjacent analysis frames share the same underlying noise stream.
    const start = j * hop;
    er.set(noise.subarray(start, start + size));
    ei.fill(0);
    fft(er, ei);
    data[j] = { r, re: er.slice(0, half + 1), im: ei.slice(0, half + 1) };
  }
  return { n, hop, size, half, maxOrder, length, window, windowSum, data };
}

function lpcCoefficients(model, frameIndex, order) {
  if (!Number.isInteger(order) || order < 2 || order > model.maxOrder) {
    throw new RangeError('LPC order must be an integer from 2 to 64');
  }
  const a = new Float64Array(order + 1);
  a[0] = 1;
  const frame = model.data[frameIndex];
  if (!frame) return a;
  // Levinson-Durbin solves the loaded Yule-Walker Toeplitz system.
  const r = frame.r;
  let error = r[0];
  for (let m = 1; m <= order; ++m) {
    let sum = r[m];
    for (let i = 1; i < m; ++i) sum += a[i] * r[m - i];
    const reflection = -sum / error;
    for (let i = 1, j = m - 1; i <= j; ++i, --j) {
      const left = a[i], right = a[j];
      a[i] = left + reflection * right;
      a[j] = right + reflection * left;
    }
    a[m] = reflection;
    error *= 1 - reflection * reflection;
  }
  for (let i = 1; i <= order; ++i) a[i] *= Math.pow(0.999, i);
  return a;
}

function renderLPC(model, order) {
  const { n, hop, size, half, length, window, windowSum, data } = model;
  const margin = (size - n) / 2;
  const re = new Float64Array(size), im = new Float64Array(size);
  const out = new Float64Array(length);
  function addFrame(samples, start) {
    let power = 0;
    for (let i = 0; i < n; ++i) {
      const sample = samples[margin + i];
      power += sample * sample * window[i];
    }
    const gain = 1 / Math.max(Math.sqrt(power / windowSum), 1e-15);
    for (let i = 0; i < n; ++i) out[start + i] += window[i] * samples[margin + i] * gain;
  }
  // Pack two real frames into one complex FFT pair. For an odd last frame
  // reuse its filter for the imaginary channel and discard that channel.
  const active = [];
  for (let j = 0; j < data.length; ++j) if (data[j]) active.push(j);
  for (let j = 0; j < active.length; j += 2) {
    const u = active[j], v = active[j + 1] ?? u;
    const e = data[u], f = data[v];
    re.fill(0);
    im.fill(0);
    re.set(lpcCoefficients(model, u, order));
    im.set(lpcCoefficients(model, v, order));
    fft(re, im);
    for (let i = 0; i <= half; ++i) {
      // Unpack A and B from Z = FFT(a + i*b), using conjugate symmetry.
      const k = i === 0 ? 0 : size - i;
      const ar = (re[i] + re[k]) * 0.5, ai = (im[i] - im[k]) * 0.5;
      const br = (im[i] + im[k]) * 0.5, bi = (re[k] - re[i]) * 0.5;
      // Filter each excitation independently, then repack P + i*Q for IFFT.
      const da = ar * ar + ai * ai, db = br * br + bi * bi;
      const pr = (e.re[i] * ar + e.im[i] * ai) / da;
      const pi = (e.im[i] * ar - e.re[i] * ai) / da;
      const qr = (f.re[i] * br + f.im[i] * bi) / db;
      const qi = (f.im[i] * br - f.re[i] * bi) / db;
      re[i] = pr - qi; im[i] = pi + qr;
      re[k] = pr + qi; im[k] = qr - pi;
    }
    fft(re, im, true);
    addFrame(re, u * hop);
    if (v !== u) addFrame(im, v * hop);
  }
  return out;
}
