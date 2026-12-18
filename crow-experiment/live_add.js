// Match rooster_experiment.py's resynthesize() for the supplied ranked peaks.
// The centered Hann window makes the cosine and sine bases mutually orthogonal.
function prepareSines(frames, length) {
  const n = 2048, half = n / 2, hop = 512, radians = 2 * Math.PI / 44100;
  const step = 2 * Math.PI / (n - 1);
  const win = Float64Array.from({length: n}, (_, j) => 0.5 - 0.5 * Math.cos(j * step));
  const den = new Float64Array(length);
  // Include every window in the denominator, even where the signal was gated.
  for (let start = 0; start + n <= den.length; start += hop) {
    for (let j = 0; j < n; j++) den[start+j] += win[j];
  }
  const even = new Float64Array(half), odd = new Float64Array(half);

  // The centered Fourier transform of the window gives the weighted inner
  // products at the sum and difference of each pair of angular frequencies.
  function dirichlet(w) {
    return Math.abs(w) < 1e-13 ? n : Math.sin(half * w) / Math.sin(w / 2);
  }
  function hann(w) {
    return 0.5 * dirichlet(w) + 0.25 * (dirichlet(w + step) + dirichlet(w - step));
  }

  // Store L and the solution of L z = b in place. Each leading K x K block
  // is also the Cholesky factor for that rank, so every K gets its own fit.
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

  function analyze({start, y, hz}) {
    for (let j = 0; j < half; j++) {
      const right = y[half+j], left = y[half-1-j];
      even[j] = (right + left) * win[half+j];
      odd[j] = (right - left) * win[half+j];
    }
    const m = hz.length;
    const w = new Float64Array(m);
    const Lc = new Float64Array(m*m), Ls = new Float64Array(m*m);
    const bc = new Float64Array(m), bs = new Float64Array(m);
    for (let i = 0; i < m; i++) {
      w[i] = radians * hz[i];
      for (let j = 0; j <= i; j++) {
        const diff = 0.5 * hann(w[i] - w[j]);
        const sum = 0.5 * hann(w[i] + w[j]);
        const ridge = i === j ? 1e-9 : 0;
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
    return {start, m, w, Lc, Ls, bc, bs};
  }
  return {win, den, fits: frames.map(analyze)};
}

function renderSines(model, k) {
  if (!Number.isInteger(k) || k < 1 || k > 32) {
    throw new RangeError('K must be an integer from 1 to 32.');
  }
  const {win, den, fits} = model;
  const n = win.length, half = n / 2;
  const out = new Float64Array(den.length), wave = new Float64Array(n);
  const cosine = new Float64Array(k), sine = new Float64Array(k);
  for (const {start, m, w, Lc, Ls, bc, bs} of fits) {
    const count = Math.min(k, m);
    wave.fill(0);
    for (let i = count-1; i >= 0; i--) {
      // Back-substitute for the current K and synthesize at +/-(j+1/2).
      let a = bc[i], b = bs[i];
      for (let j = i+1; j < count; j++) {
        a -= Lc[j*m+i] * cosine[j];
        b -= Ls[j*m+i] * sine[j];
      }
      cosine[i] = a /= Lc[i*m+i];
      sine[i] = b /= Ls[i*m+i];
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
    for (let j = 0; j < n; j++) out[start+j] += wave[j]*win[j];
  }
  for (let j = 0; j < out.length; j++) out[j] /= Math.max(den[j], 1e-8);
  return out;
}
