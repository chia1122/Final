'use strict';
// Run with node check_audio.cjs. Opens only the generated file in an isolated,
// muted, offline Chrome context. Keeps WAVs and a CSV in a fresh temp folder.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {performance} = require('node:perf_hooks');
const {chromium} = require(require.resolve('playwright', {paths: [
  __dirname, path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node')
]}));
const base = path.resolve(__dirname, '..');
const html = path.join(base, 'ASAS_mammals_live.html');
const models = ['ref', 'A8', 'H12', 'P24', 'N24', 'HY'];
const n = 5 * 44100;
const tag = (buf, pos) => buf.toString('ascii', pos, pos + 4);
function pcm(filename) {
  const wav = fs.readFileSync(filename);
  assert.equal(tag(wav, 0), 'RIFF');
  assert.equal(wav.readUInt32LE(4), wav.length - 8);
  assert.equal(tag(wav, 8), 'WAVE');
  let hasFmt = false, data;
  for (let i = 12; i + 8 <= wav.length;) {
    const key = tag(wav, i), size = wav.readUInt32LE(i + 4);
    i += 8;
    assert.ok(i + size <= wav.length, 'Unexpected end of file');
    if (key === 'fmt ') {
      assert.equal(wav.readUInt16LE(i), 1, 'Linear PCM');
      assert.equal(wav.readUInt16LE(i + 2), 1, 'Mono');
      assert.equal(wav.readUInt32LE(i + 4), 44100);
      assert.equal(wav.readUInt32LE(i + 8), 88200);
      assert.equal(wav.readUInt16LE(i + 12), 2);
      assert.equal(wav.readUInt16LE(i + 14), 16);
      hasFmt = true;
    } else if (key === 'data') {
      assert.equal(size, 2 * n);
      data = wav.subarray(i, i + size);
    }
    i += size + (size & 1);
  }
  assert.ok(hasFmt && data);
  return data;
}
function compare(actual, expected) {
  const a = pcm(actual), b = pcm(expected);
  let x = 0, y = 0, xx = 0, yy = 0, xy = 0, peak = 0, err = 0, maxError = 0;
  for (let i = 0; i < n; ++i) {
    const u = a.readInt16LE(i * 2), v = b.readInt16LE(i * 2);
    x += u; y += v; xx += u*u; yy += v*v; xy += u*v;
    peak = Math.max(peak, Math.abs(u));
    err += (u-v)**2;
    maxError = Math.max(maxError, Math.abs(u-v));
  }
  const pearson = (xy - x*y/n) / Math.sqrt((xx - x*x/n) * (yy - y*y/n));
  const dbfs = sum => 10*Math.log10(sum/n/32768**2);
  return {pearson, rms_DBFS: dbfs(xx), ref_DBFS: dbfs(yy), gain_diff_dB: dbfs(xx)-dbfs(yy),
          peak: peak/32768, rms_error: Math.sqrt(err/n)/32768, max_diff_lsb: maxError};
}
async function run() {
  assert.ok(fs.existsSync(html), 'Generate ASAS_mammals_live.html first.');
  const root = process.argv[2] || (fs.existsSync('C:\\workspace') ? 'C:\\workspace' : os.tmpdir());
  const out = fs.mkdtempSync(path.join(root, 'ASAS_mammal_dsp_'));
  console.log('Exporting into', out);
  const chrome = process.env.CHROME || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
  const browser = await chromium.launch({
    headless: true, args: ['--mute-audio'],
    ...(fs.existsSync(chrome) ? {executablePath: chrome} : {})
  });
  const results = [], errors = [];
  try {
    const context = await browser.newContext({acceptDownloads: true, offline: true});
    const page = await context.newPage();
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });
    page.setDefaultTimeout(12000);
    await page.goto(pathToFileURL(html).href);
    const ready = page.locator('#desk[data-ready="yes"] #download:enabled');
    for (let i = 1; i <= 8; i++) {
      const id = 'T'+String(i).padStart(2,'0');
      await page.locator('button[data-id="'+id+'"]').click();
      for (const model of models) {
        const button = page.locator(model === 'ref' ? 'button[data-mode="O"]' : 'button[data-set="'+model+'"]');
        const start = performance.now();
        await button.click();
        await ready.waitFor({state: 'visible'});
        const wait_ms = Math.round(performance.now() - start);
        const [download] = await Promise.all([page.waitForEvent('download'), ready.click()]);
        const file = id+'_'+model+'.wav', actual = path.join(out, file);
        await download.saveAs(actual);
        const metrics = compare(actual, path.join(base, 'listening_wav', file));
        results.push({id, model, ...metrics, wait_ms, filename: download.suggestedFilename()});
      }
      console.log(id, results.slice(-models.length).map(r =>
        r.model+' r='+r.pearson.toFixed(8)+' ΔdB='+r.gain_diff_dB.toFixed(4)).join(' | '));
    }
    await context.close();
  } finally {
    await browser.close();
    if (errors.length) console.error('Page errors:', errors);
  }
  const keys = Object.keys(results[0]);
  fs.writeFileSync(path.join(out,'metrics.csv'), [keys.join(','), ...results.map(r =>
    keys.map(k => JSON.stringify(r[k])).join(','))].join('\r\n'));
  assert.equal(results.length, 48);
  for (const model of [...models, 'ALL']) {
    const sub = results.filter(r => model === 'ALL' || r.model === model);
    const minimum = col => Math.min(...sub.map(r=>r[col]));
    const maximum = col => Math.max(...sub.map(r=>r[col]));
    console.log(model, 'min r', minimum('pearson'), 'max |ΔdB|', Math.max(...sub.map(r=>Math.abs(r.gain_diff_dB))),
      'RMS dBFS', minimum('rms_DBFS'), maximum('rms_DBFS'), 'peak', maximum('peak'), 'max wait ms', maximum('wait_ms'));
  }
  assert.deepEqual(errors, []);
  assert.ok(results.every(r => Number.isFinite(r.pearson) && Number.isFinite(r.rms_DBFS) &&
    r.peak>0 && r.peak<1), 'Silent or clipped output');
  assert.ok(results.every(r => r.pearson > 0.999 && Math.abs(r.gain_diff_dB)<0.05),
    'Mismatch against original listening WAVs — see metrics.csv');
}
run().catch(e => {console.error(e);process.exitCode = 1;});
