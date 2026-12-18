// ASAS crow source-filter model, 44.1 kHz. The excitation always includes a
// 2048-sample prefix. Frame offsets are sample positions in the unpadded signal.
function pulseSource(length, starts, f0) {
  const n = 2048, pulse = new Float64Array(length + n);
  if (!starts.length || starts.length !== f0.length) throw new RangeError('Invalid F0 track');
  let phase = 0, j = 0;
  for (let i = 0; i < pulse.length; i++) {
    // Relative to the frame center; use constant extension at both boundaries.
    const t = i - n - n / 2;
    while (j + 1 < starts.length && t >= starts[j + 1]) j++;
    let hz = f0[j];
    if (j + 1 < starts.length && t > starts[j]) {
      hz += (f0[j + 1] - hz) / (starts[j + 1] - starts[j]) * (t - starts[j]);
    }
    const rate = hz / 44100, previous = Math.floor(phase);
    phase += rate;
    pulse[i] = -rate;
    if (Math.floor(phase) !== previous && i > 0) {
      const back = (phase - Math.floor(phase)) / rate;
      pulse[i - 1] += back;
      pulse[i] += 1 - back;
    }
  }
  return pulse;
}

function renderLPC(x, starts, order, excitation) {
  const n = 2048, hop = 512, length = x.length;
  if (!Number.isInteger(order) || order < 2 || order > 64)
    throw new RangeError('LPC order must be an integer from 2 to 64');
  if (excitation.length !== length + n) throw new RangeError('Invalid excitation length');
  const win = new Float64Array(n), frame = new Float64Array(n);
  const den = new Float64Array(length), out = new Float64Array(length);
  for (let i = 0; i < n; i++) win[i] = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (n - 1));
  // The denominator includes the windows of frames rejected by the level gate.
  for (let s = 0; s + n <= length; s += hop)
    for (let i = 0; i < n; i++) den[s + i] += win[i];
  const r = new Float64Array(order + 1), a = new Float64Array(order + 1);
  const b = new Float64Array(order), state = new Float64Array(order + 2 * n);
  for (let q = 0; q < starts.length; q++) {
    const s = starts[q];
    if (s < 0 || s + n > length) throw new RangeError('Invalid frame offset');
    let mean = 0, power = 0;
    for (let i = 0; i < n; i++) mean += x[s + i];
    mean /= n;
    for (let i = 0; i < n; i++) {
      const y = x[s + i] - mean;
      frame[i] = y * win[i];
      power += y * y * win[i];
    }
    if (power <= 1e-30) continue;
    // Linear autocorrelation of the windowed data, normalized and diagonally
    // loaded exactly as in lpc.py. Solve the Toeplitz system by Levinson-Durbin.
    for (let k = 0; k <= order; k++) {
      let sum = 0;
      for (let i = k; i < n; i++) sum += frame[i] * frame[i - k];
      r[k] = sum;
    }
    const scale = Math.max(r[0], 1e-30);
    for (let k = 0; k <= order; k++) r[k] /= scale;
    let error = r[0] + 1e-9;
    for (let k = 1; k <= order; k++) {
      let sum = r[k];
      for (let i = 1; i < k; i++) sum += a[i] * r[k - i];
      const reflection = -sum / error;
      if (!(Math.abs(reflection) < 1)) throw new Error('Unstable LPC coefficients');
      for (let i = 1, j = k - 1; i <= j; i++, j--) {
        const left = a[i], right = a[j];
        a[i] = left + reflection * right;
        a[j] = right + reflection * left;
      }
      a[k] = reflection;
      error *= 1 - reflection * reflection;
    }
    // Every filter starts with zero state. The first n outputs warm it up.
    // The zero prefix never changes; the remaining state is overwritten in order.
    for (let k = 0; k < order; k++) b[k] = -a[order - k];
    for (let i = 0; i < 2 * n; i++) {
      let sum = 0;
      for (let k = 0; k < order; k++) sum += b[k] * state[i + k];
      state[i + order] = excitation[s + i] + sum;
    }
    let energy = 0;
    for (let i = 0; i < n; i++) {
      const v = state[order + n + i];
      energy += v * v * win[i];
    }
    if (!Number.isFinite(energy)) throw new Error('Non-finite LPC output');
    const gain = Math.sqrt(power / Math.max(energy, 1e-30));
    for (let i = 0; i < n; i++) out[s + i] += state[order + n + i] * win[i] * gain;
  }
  for (let i = 0; i < length; i++) out[i] /= Math.max(den[i], 1e-8);
  return out;
}
