// Plays the same notes on the WebAssembly board and the native one: the sound must be identical.
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const F = path.dirname(__dirname), B = path.join(F, 'build');
const Machine = eval(fs.readFileSync(path.join(__dirname, 'machine.js'), 'utf8') + ';Machine');
const m = new Machine({ wasm: fs.readFileSync(path.join(B, 'board.wasm')), rom: fs.readFileSync(path.join(F, 'nes-midi.bin')), rate: 48000, addr: {} });
const x = m.x, script = [], got = [];
const skip = 12 * 512, out = new Float32Array(128), blocks = 3 * 375;
let seed = 7; const rnd = n => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) % n;
const t0 = Date.now();
for (let i = 0; i < blocks; i++) {
  if (i % 9 === 0) {
    const b = [[0x90, 40 + rnd(50), rnd(128)], [0xE0, rnd(128), rnd(128)], [0x99, 35 + rnd(15), 100], [0xB0, 1, rnd(128)], [0xC0, rnd(16)], [0xB0, 70 + rnd(10), rnd(128)], [0xB9, 71 + 3 * rnd(2), rnd(128)]][rnd(7)];
    script.push((x.now() * 1000).toFixed(7) + ' midi ' + b.map(v => v.toString(16)).join(' ')); m.send([[0, 'midi', b]]);
  }
  m.block(out); for (let k = 0; k < 128; k++) for (let c = 0; c < 4; c++) got.push(m.pcm[c][k]);
}
const ms = Date.now() - t0, audio = blocks * 128 / 48;
fs.writeFileSync(path.join(B, 'wasm.txt'), script.join('\n') + '\n');
execFileSync(path.join(B, 'board'), [path.join(F, 'nes-midi.bin'), path.join(B, 'wasm.txt'), path.join(B, 'wasm'), 'seconds=3.3']);
const r = fs.readFileSync(path.join(B, 'wasm.pcm')), ref = new Int16Array(r.buffer, r.byteOffset, r.length >> 1);
// Noise is compared by loudness only: the sound core shuffles its random sequence at frame ends while silent.
let diff = 0, loud = 0, ea = 0, eb = 0;
for (let i = 0; i < got.length; i++) {
  const a = got[i], b = ref[skip * 4 + i];
  if (i % 4 === 3) { ea += a * a; eb += b * b; } else { if (a !== b) diff++; if (a) loud++; }
}
const noise = Math.sqrt(ea / eb), ok = diff === 0 && loud > 1000 && Math.abs(noise - 1) < 0.1;
console.log(`${ok ? 'ok  ' : 'FAIL'}  WebAssembly equals the native emulator: ${diff} pulse and triangle samples differ (${loud} not silent), noise loudness x ${noise.toFixed(2)}`);
console.log(`      ${(audio / ms).toFixed(1)} x real time`);
process.exit(ok ? 0 : 1);
