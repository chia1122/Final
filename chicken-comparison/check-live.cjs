// Run with Node 18+ and the packaged results, with no network or dependencies.
const fs = require('node:fs'), path = require('node:path');
const assert = require('node:assert/strict');
const read = n => fs.readFileSync(path.join(__dirname,n));
const engine = String(read('live-core.js')).replace('/* INSERT_ENGINES */',
  ['live-add.js','live-lpc.js'].map(n=>String(read(n))).join('\n'));
const render = new Function(engine + '\nreturn createSynth()')();
const dot = (x,y) => {
  let sum = 0;
  for (let i = 0; i < x.length; i++) sum += x[i]*y[i];
  return sum;
};
for (const id of ['rooster','hen']) {
  const wav = name => {
    const b = read('results/'+id+'/ABC/'+name+'.wav');
    assert.equal(b.readUInt32LE(24),44100);
    return Float32Array.from(new Int16Array(b.buffer,b.byteOffset+44,220500),v=>v/32768);
  };
  const reference = wav('reference').map(x=>x*10**(-4/20)), bytes = Uint8Array.from(read('results/live/'+id+'.bin'));
  render({id,reference,data:bytes.buffer});
  for (const [mode,min,max,baseline,expect] of [['B',1,32,5,'additive'],['C',2,64,24,'subtractive']]) {
    const file = wav(expect), times = [];
    let prev, levelLimited = 0;
    for (let value = min; value <= max; value++) {
      const t = performance.now();
      const {samples:y,limited} = render({id,mode,value});
      times.push(performance.now()-t);
      assert.equal(y.length,220500);
      const yy = dot(y,y);
      assert(yy>0 && Number.isFinite(yy));
      let peak = 0, delta = 0;
      for (let i=0; i<y.length; i++) {
        peak = Math.max(peak,Math.abs(y[i]));
        if (prev) delta += (prev[i]-y[i])**2;
      }
      assert(peak<=.90001 && (!prev || delta>1e-8));
      if (!limited) assert(Math.abs(yy/dot(reference,reference)-1)<.00001);
      else levelLimited++;
      if (value===baseline) {
        const cosine = dot(y,file)/Math.sqrt(yy*dot(file,file));
        assert(Math.abs(10*Math.log10(yy/dot(file,file))+4)<.001);
        console.log(id,mode,'default similarity',cosine);
        assert(cosine>.99999);
      }
      prev=y;
    }
    assert.equal(levelLimited,0);
    console.log(id, mode, min+'..'+max, 'passed, peak limited',levelLimited,
      'median ms',times.sort((a,b)=>a-b)[Math.floor(times.length/2)].toFixed(1));
  }
}
