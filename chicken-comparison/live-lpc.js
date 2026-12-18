// The first 2048 excitation samples precede t=0. Each frame uses its own
// filter state, warmed up on that same continuous source (subtractive.py).
function prepareFilter(frames, excitation) {
  const N = 2048, hop = 512, maxOrder = 64, length = excitation.length - N;
  const window = new Float64Array(N), scale = new Float64Array(length);
  for (let j = 0; j < N; ++j)
    window[j] = 0.5 - 0.5 * Math.cos(2 * Math.PI * j / (N - 1));
  // Include inactive frames in the overlap denominator, even across gaps.
  for (let s = 0; s + N <= length; s += hop)
    for (let j = 0; j < N; ++j) scale[s + j] += window[j];
  for (let i = 0; i < length; ++i) scale[i] = 1 / Math.max(scale[i], 1e-8);
  const half = Math.round(0.003 * 44100);
  for (let i = 0; i < half; ++i) {
    const fade = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (2 * half - 1));
    scale[i] *= fade;
    scale[length - 1 - i] *= fade;
  }

  // Every stage of Levinson-Durbin gives one slider setting. Store each
  // row in reverse lag order for a forward dot product during synthesis.
  const damping = Float64Array.from({length: maxOrder + 1}, (_, k) => 0.999 ** k);
  const filters = frames.map(({start, power, r}) => {
    const bank = new Float64Array(maxOrder * (maxOrder + 1) / 2);
    const a = new Float64Array(maxOrder + 1);
    let error = r[0], offset = 0;
    for (let m = 1; m <= maxOrder; ++m) {
      let sum = r[m];
      for (let j = 1; j < m; ++j) sum += a[j] * r[m - j];
      const k = -sum / error;
      if (!(Math.abs(k) < 1)) throw new Error('LPC 自相關資料異常');
      for (let l = 1, h = m - 1; l <= h; ++l, --h) {
        const left = a[l], right = a[h];
        a[l] = left + k * right;
        a[h] = right + k * left;
      }
      a[m] = k;
      error *= 1 - k * k;
      for (let j = m; j > 0; --j) bank[offset++] = -a[j] * damping[j];
    }
    return {start, power, bank};
  });
  return {filters, excitation, window, scale, maxOrder};
}

function renderFilter(model, order) {
  const {filters, excitation, window, scale, maxOrder} = model;
  if (!Number.isInteger(order) || order < 2 || order > maxOrder)
    throw new RangeError('LPC 階數須為 2 至 64 的整數');
  const N = window.length, offset = order * (order - 1) / 2;
  const out = new Float64Array(scale.length);
  // The first "order" samples always remain zero to reset each filter.
  const state = new Float64Array(order + 2 * N);
  for (const {start, power, bank} of filters) {
    const b = bank.subarray(offset, offset + order);
    for (let i = 0; i < 2 * N; ++i) {
      let sum = 0;
      for (let k = 0; k < order; ++k) sum += b[k] * state[i + k];
      state[i + order] = excitation[start + i] + sum;
    }
    let energy = 0;
    for (let j = 0; j < N; ++j) {
      const v = state[order + N + j];
      energy += v * v * window[j];
    }
    const gain = Math.sqrt(power / Math.max(energy, 1e-24));
    for (let j = 0; j < N; ++j)
      out[start + j] += state[order + N + j] * gain * window[j];
  }
  for (let i = 0; i < out.length; ++i) out[i] *= scale[i];
  return out;
}
