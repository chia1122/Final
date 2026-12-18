// This factory also runs in a Blob Worker in a single offline file.
function createSynth() {
  'use strict';
  /* INSERT_ENGINES */
  const banks = new Map();
  function init({id, data, reference}) {
    const header = new Float64Array(data, 0, 2);
    const count = header[0], scale = header[1];
    const coef = new Float64Array(data, 16, 99 * count);
    const codes = new Int16Array(data, 16 + coef.byteLength);
    const excitation = new Float64Array(reference.length + 2048);
    const frames = [];
    let cursor = 0, filled = 0, target = 0;
    for (const x of reference) target += x * x;
    for (let i = 0; i < count; i++) {
      const j = i * 99, start = coef[j], power = coef[j+1];
      const hz = coef.subarray(j+2, j+34), r = coef.subarray(j+34, j+99);
      const y = new Float64Array(reference.subarray(start, start+2048));
      let sum = 0;
      for (const x of y) sum += x;
      for (let k = 0; k < y.length; k++) y[k] -= sum / y.length;
      for (filled = Math.max(filled, start); filled < start + 4096; filled++) {
        excitation[filled] = codes[cursor++] * scale;
      }
      frames.push({start, power, hz, r, y});
    }
    if (cursor !== codes.length || filled > excitation.length || reference.length !== 220500)
      throw new Error('試聽資料長度不符');
    banks.set(id, {frames, excitation, target});
  }
  return function process(msg) {
    if (msg.data) return init(msg);
    const {id, mode, value} = msg, bank = banks.get(id);
    let signal;
    if (mode === 'B') {
      bank.add ||= prepareSines(bank.frames);
      signal = renderSines(bank.add, value);
    } else if (mode === 'C') {
      bank.sub ||= prepareFilter(bank.frames, bank.excitation);
      signal = renderFilter(bank.sub, value);
    } else throw new Error('無效的合成模式');
    let energy = 0, max = 0;
    for (let i = 0; i < signal.length; i++) {
      energy += signal[i] ** 2;
      max = Math.max(max, Math.abs(signal[i]));
    }
    if (!(energy > 0 && Number.isFinite(energy))) throw new Error('合成訊號異常');
    const match = Math.sqrt(bank.target / energy);
    const gain = Math.min(match, 0.9 / max);
    const samples = new Float32Array(signal.length);
    for (let i = 0; i < samples.length; i++) samples[i] = signal[i] * gain;
    return {id, mode, value, samples, limited:gain < match};
  };
}
