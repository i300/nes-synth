// The synth page without its looks: the emulated board, what the controls send, songs, MIDI keyboards and the real board.
const DATA = window.DATA, NOTE = ['C','C♯','D','D♯','E','F','F♯','G','G♯','A','A♯','B'];
export const CH = [['Pulse 1', '#ff6a6e'], ['Pulse 2', '#f0e442'], ['Triangle', '#38c8e8'], ['Noise', '#d8d8e4']];
export const PADS = [['Kick', 36], ['Snare', 38], ['Clap', 39], ['Hat', 42], ['Open hat', 46], ['Crash', 49], ['Low tom', 45], ['High tom', 50]];
export const QWERTY = "awsedftgyhujkolp;'";
// slider: label, MIDI controller, readout
const time = v => { const t = 512 ** (v / 127) / 60; return t < 1 ? Math.round(t * 1000) + ' ms' : t.toFixed(1) + ' s'; };
export const KNOB = { a: ['Attack', 73, time], d: ['Decay', 75, time], s: ['Sustain', 79, v => Math.round(v / 1.27) + '%'], r: ['Release', 72, time],
  mod: ['Vibrato', 77, v => v], speed: ['Speed', 76, v => (Math.max(1, v * 104 >> 8) * 60 / 256).toFixed(1) + ' Hz'], vol: ['Volume', 7, v => v],
  tune: ['Drum pitch', 74, v => { const n = (v >> 2) - 16; return n > 0 ? '+' + n : n < 0 ? '−' + -n : 'Normal'; }] };
export const KNOBS = [['a','d','s','r','mod','speed','vol'],['a','d','s','r','mod','speed','vol'],['d','s','mod','speed'],['tune','vol']];
const CCS = { 1: 'vibrato', 2: 'breath', 7: 'volume', 11: 'expression', 64: 'sustain pedal', 70: 'pulse width', 71: 'noise type', 72: 'release', 73: 'attack', 74: 'drum pitch', 75: 'decay', 76: 'vibrato speed', 79: 'sustain level' };
// S is what the person has set; ui is what the page reports back. Both are plain objects: draw() tells the page to look again
export const S = { who: 'poly', mon: false, sus: false, also: [], tune: 440, base: 48, vel: 100, loud: 70, mute: [0,0,0,0], ch: [0,1,2,3].map(i => (i < 3 ? { duty: i === 1 ? 1 : 2, vol: 127, mod: 0, speed: 64 } : { vol: 127, tune: 64, metal: 0 })) };
export const ui = { hint: 'Starting…', msg: '', song: false, linked: false, version: 0 };
const watchers = new Set();
export const watch = f => { watchers.add(f); return () => watchers.delete(f); };
let due = 0;                                              // once per screen refresh, as a wind controller sends 100 messages a second
const tellPage = () => { due ||= requestAnimationFrame(() => { due = 0; for (const f of watchers) f(); }); };
export function draw() { ui.version++; tellPage(); }
const say = t => { ui.msg = t; tellPage(); };
const hint = t => { ui.hint = t; tellPage(); };

// ---- emulated board: runs in the audio thread
const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const rom = new Uint8Array(32768).fill(255); rom.set(bytes(DATA.code)); rom.set(DATA.vectors, 32762);
const at = (k, e) => rom[DATA.addr[k] - 0x8000 + e], preset = e => ({ env: e, a: at('env_atk', e), d: at('env_dec', e), s: at('env_sus', e), r: at('env_rel', e) });   // the program's own presets
const program = p => ({ ...preset(p >> 2), duty: [2, 1, 0, 3][p & 3] });
for (let i = 0; i < 3; i++) Object.assign(S.ch[i], preset(0));
let ctx, post, starting = [], st = null, isReady = false, quiet = 0, song = false, songAt = 0;
const opt = { wasm: bytes(DATA.wasm), rom, addr: DATA.addr };
const handle = m => d => { if (d.send) m.send(d.send); if (d.clear) m.clear(); if (d.gain) m.gain = d.gain; if (d.volume != null) m.volume = d.volume; };
const moduleURL = URL.createObjectURL(new Blob([document.getElementById('machine').textContent + `
  registerProcessor('board', class extends AudioWorkletProcessor {
    constructor(o) { super(); const m = this.m = new Machine({ ...o.processorOptions, rate: sampleRate }), f = (${handle})(m); this.k = 0; this.port.onmessage = e => f(e.data); }
    process(i, o) { this.m.block(o[0][0]); if (++this.k % 12 === 0) this.port.postMessage(this.m.state()); return true; }
  });`], { type: 'text/javascript' }));
const nodeOptions = { numberOfInputs: 0, outputChannelCount: [1], processorOptions: opt };
// Before the first key: run the board for a moment without sound, in the audio thread if the browser allows it
export async function tryOut() {
  try {
    const c = new OfflineAudioContext(1, 9600, 48000); await c.audioWorklet.addModule(moduleURL);
    const n = new AudioWorkletNode(c, 'board', nodeOptions), got = new Promise((ok, no) => { n.port.onmessage = e => ok(e.data); n.onprocessorerror = no; setTimeout(no, 4000); });
    n.connect(c.destination); c.startRendering(); if (!(await got).ready) throw 0;
    hint('Ready: press a key.');
  } catch {
    try { if (!new Machine({ ...opt, rate: 48000 }).state().ready) throw 0; hint('Ready: press a key. (No audio thread in this browser, so sound may lag a little.)'); }
    catch { hint('This browser blocked the emulator, so there will be no sound here.'); }
  }
}
export function power() {
  if (ctx) { if (ctx.state !== 'running') ctx.resume().catch(() => {}); return; }
  ctx = new (window.AudioContext || window.webkitAudioContext)({ latencyHint: 'interactive' });
  ctx.resume().catch(() => {});
  const go = p => { post = p; p({ gain: gains(), volume: loudness() }); for (const m of starting) p(m); starting = []; };
  Promise.resolve().then(() => ctx.audioWorklet.addModule(moduleURL)).then(() => {
    const n = new AudioWorkletNode(ctx, 'board', nodeOptions);
    n.onprocessorerror = () => say('The emulator stopped. Reload the page to start it again.');
    n.port.onmessage = e => show(e.data); n.connect(ctx.destination); go(m => n.port.postMessage(m));
  }).catch(() => {                                        // no audio thread here: use the page's own thread
    const m = new Machine({ ...opt, rate: ctx.sampleRate }), n = ctx.createScriptProcessor(1024, 1, 1), f = handle(m);
    n.onaudioprocess = e => { m.block(e.outputBuffer.getChannelData(0)); show(m.state()); };
    n.connect(ctx.destination); window.keepNode = n; go(f);
  }).catch(() => say('Sound could not start in this browser.'));
}
const tell = m => post ? post(m) : starting.push(m);
const midi = (...b) => { tell({ send: [[0, 'midi', b]] }); if (board) toBoard(b); };
// ---- the real board over USB: it gets every message that the emulated one gets
let board = null, later = [];
const loudness = () => board && !S.mon ? 0 : S.loud / 100;
function toBoard(b, at) {                                 // splits a list of messages; repeats a status byte that was left out
  for (let i = 0, s = 0; i < b.length;) {
    if (b[i] > 127) s = b[i++]; const n = (s & 0xE0) === 0xC0 ? 1 : 2;
    try { board.send([s, ...b.slice(i, i + n)], at); } catch { return; } i += n;
  }
}
setInterval(() => {                                       // songs: hand over the next 150 ms
  const now = performance.now(); while (later.length && later[0][0] < now + 150) { const [t, b] = later.shift(); if (board) toBoard(b, Math.max(t, now)); }
}, 40);
const gains = () => S.mute.map(m => m ? 0 : 1);

const marks = new Set();
export const onMark = f => { marks.add(f); return () => marks.delete(f); };
function mark() { const h = new Set([...held.values()].map(x => x[1])); for (const f of marks) f(h); }

// ---- MIDI to the board. POLY: keys on channel 1, drums on 10. MULTI: channels 1-4
export const multi = () => S.who !== 'poly';
export const drumCh = () => multi() ? 3 : 9;
const outs = () => multi() ? [+S.who, ...S.also.filter(c => c !== +S.who)] : [0];     // the voices the keyboard plays
// Playing goes to channel 1 and the program copies it to the voices (CC 80). While a song uses the channels, the page copies.
const each = (s, ...d) => { for (const c of song ? outs() : [0]) midi(s | c, ...d); };
const route = () => { midi(0xB0, 80, song || !multi() ? 0 : outs().reduce((a, c) => a | 1 << c, 0)); pedal(); };
export const cfg = i => !multi() && i < 3 ? S.ch[0] : S.ch[i];
function settings(i) {                                    // send one channel's sound settings
  const c = cfg(i), n = multi() ? i : i === 3 ? 9 : 0; quiet = performance.now() + 250;
  if (i < 3) midi(0xC0 | n, c.env << 2 | [2, 1, 0, 3][c.duty], 0xB0 | n, 70, c.duty * 32 + 16, 73, c.a, 75, c.d, 79, c.s, 72, c.r, 77, c.mod, 76, c.speed);
  else midi(0xB0 | n, 74, c.tune, 71, c.metal);
  if (i !== 2) midi(0xB0 | n, 7, c.vol);
}
function tuning() {                                       // MIDI fine tuning: 8192 = 440 Hz, 81.92 steps per cent
  const v = Math.max(0, Math.min(16383, Math.round(8192 + 1200 * Math.log2(S.tune / 440) * 81.92)));
  for (const c of multi() ? [0, 1, 2] : [0]) midi(0xB0 | c, 101, 0, 100, 1, 6, v >> 7, 38, v & 127, 101, 127, 100, 127);
}
function all() { tuning(); for (const i of multi() ? [0,1,2,3] : [0,3]) settings(i); pedal(); }
const pedal = () => each(0xB0, 64, S.sus ? 127 : 0);
function everything() { quiet = performance.now() + 600; midi(0xB0, multi() ? 126 : 127, 0); route(); all(); }
export function choose(w) {
  const was = multi(), old = outs(); release(); S.who = w; quiet = performance.now() + 600; draw(); power();   // quiet: let the program catch up before copying its settings
  if (was !== multi()) everything(); else if (song) { for (const c of old) if (!outs().includes(c)) midi(0xB0 | c, 64, 0, 123, 0); } else if (multi()) route();
}
let blown = false;                                        // a wind controller set the loudness: undo that before other notes
function unblow() { if (!blown) return; blown = false; for (const c of [0, 1, 2, 3]) midi(0xB0 | c, 121, 0); all(); }
export const held = new Map();                                   // who holds it -> [channels, note]
export function on(id, n, ch, v = S.vel) { if (n < 0 || n > 127) return; off(id); power(); if (ch == null) unblow(); const to = ch == null ? song ? outs() : [0] : [ch]; held.set(id, [to, n, ch != null]); for (const c of to) midi(0x90 | c, n, v); mark(); }
export function off(id) { const h = held.get(id); if (!h) return; held.delete(id); for (const c of h[0]) if (![...held.values()].some(x => x[0].includes(c) && x[1] === h[1])) midi(0x80 | c, h[1], 0); mark(); }
export function release() { for (const id of [...held.keys()]) off(id); }

// ---- what the sound registers say
const hz = 21477272.727 / 12;
export function voices(r) {
  return [0, 1, 2].map(i => {
    const f = hz / (i === 2 ? 32 : 16) / ((r[4 * i + 2] | (r[4 * i + 3] & 7) << 8) + 1), vol = i === 2 ? (r[0x15] & 4 ? 15 : 0) : r[4 * i] & 15;
    return { f, vol, note: Math.round(69 + 12 * Math.log2(f / S.tune)) };
  }).concat({ vol: r[12] & 15, rate: 15 - (r[14] & 15) });
}
export const name = n => NOTE[(n % 12 + 12) % 12] + (Math.floor(n / 12) - 1);
function show(s) {
  if (s.ready && !isReady) { if (s.mode !== +multi()) midi(0xB0, multi() ? 126 : 127, 0); route(); all(); draw(); }
  isReady = !!s.ready;
  if (s.ready && s.mode !== +multi() && performance.now() > quiet) { release(); S.who = s.mode ? '0' : 'poly'; everything(); draw(); }
  if (s.ready && performance.now() > quiet) for (const i of multi() ? [0, 1, 2, 3] : [0, 3]) {     // changed by button B, a file or a MIDI keyboard
    const c = S.ch[i], n = s.snd[i]; if (Object.keys(n).some(k => c[k] !== n[k])) { Object.assign(c, n); draw(); }
  }
  if (song && !s.left && performance.now() > songAt) { release(); song = ui.song = false; say(''); route(); }
  st = s;
}
export const live = () => st;                             // the newest state of the emulated board, about 30 times a second
export function scope(c, i, s, x) {
  const r = devicePixelRatio || 1, w = Math.round(c.clientWidth * r), h = Math.round(c.clientHeight * r); if (!w) return;
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  const g = c.getContext('2d'), rate = ctx.sampleRate; let n = 900, a = 0, zero = 0;
  g.clearRect(0, 0, w, h); g.strokeStyle = '#33365e'; g.beginPath(); g.moveTo(0, h * .86); g.lineTo(w, h * .86); g.stroke();
  if (i < 3 && x.vol) {
    n = Math.max(16, Math.min(1000, 4 * rate / x.f)); let lo = 1e9, hi = -1e9; for (const y of s) { if (y < lo) lo = y; if (y > hi) hi = y; }
    if (i === 2) zero = lo;                               // the triangle's level drifts, only its shape matters
    const m = (lo + hi) / 2; for (a = 1; a < 1000 && !(s[a - 1] < m && s[a] >= m); a++); if (a === 1000) a = 0;
  }
  g.strokeStyle = CH[i][1]; g.globalAlpha = S.mute[i] ? .35 : 1; g.lineWidth = 2 * r; g.lineJoin = 'round'; g.beginPath();
  for (let k = 0; k <= w; k++) { const y = h * .86 - (s[Math.min(2047, a + Math.floor(k / w * n))] - zero) / 8600 * h * .74; k ? g.lineTo(k, y) : g.moveTo(k, y); }
  if (i !== 2 || x.vol) g.stroke(); g.globalAlpha = 1;
}

// ---- what the controls do
const ENVS = 4;
export function envelope(i) { const c = cfg(i), p = preset(c.env); return Object.keys(p).every(k => p[k] === c[k]) ? c.env : ENVS; }     // 4 = changed by hand
export function setEnvelope(i, e) { if (e < ENVS) { Object.assign(cfg(i), preset(e)); settings(i); } draw(); }
const cc = (i, n, v) => { quiet = performance.now() + 250; midi(0xB0 | (multi() ? i : i === 3 ? 9 : 0), n, v); };
export function setKnob(i, k, v) { cfg(i)[k] = v; cc(i, KNOB[k][1], v); draw(); }
export function setWave(i, p) { cfg(i).duty = p; cc(i, 70, p * 32 + 16); draw(); }
export function setNoise(v) { S.ch[3].metal = v; cc(3, 71, v); draw(); }
export function setMute(i, v) { S.mute[i] = +v; tell({ gain: gains() }); draw(); }
export function setVoices(list) {                         // the voices the keyboard plays, at least one; from POLY this changes to MULTI
  const [who, ...also] = [...list].sort(); if (who == null) return; const old = outs(), was = multi();
  if (!was) { S.also = also; return choose(String(who)); }
  release(); S.who = String(who); S.also = also;
  if (song) { for (const c of old) if (!list.includes(c)) midi(0xB0 | c, 64, 0, 123, 0); pedal(); } else route(); draw();
}
export const voicesPlayed = () => multi() ? outs() : [];
export function setVelocity(v) { S.vel = v; draw(); }
export function setTune(v) { S.tune = v; tuning(); draw(); }
export function setLoud(v) { S.loud = v; tell({ volume: loudness() }); draw(); }
export function setSustain(v) { S.sus = v; pedal(); draw(); }
export function setMonitor(v) { S.mon = v; linked(); }
export const bend = x => each(0xE0, x & 127, x >> 7);
export function octave(d) { const b = S.base + d; if (b >= 12 && b <= 96) { release(); S.base = b; draw(); } }
function hush() { held.clear(); mark(); for (const c of [0, 1, 2, 3, 9]) midi(0xB0 | c, 120, 0); }
export const panic = () => { stop(); hush(); };
export const chords = () => { if (multi()) choose('poly'); };
export const buttonA = () => { if (multi()) choose('poly'); else setVoices([0]); };
export function buttonB() { power(); const p = (S.ch[0].env << 2 | [2, 1, 0, 3][S.ch[0].duty]) + 1 & 15; for (const i of multi() ? [0, 1] : [0]) { Object.assign(S.ch[i], program(p)); settings(i); } draw(); }
function restart(bits) { stop(); held.clear(); mark(); power(); isReady = false; tell({ send: [[0, 'reset', bits], [.3, 'buttons', 0]] }); }
export const reset = () => { restart(0); say('Restarted. The program tests its memory and UART first.'); };
export const testTone = () => { restart(1); say('Plain 440 Hz tone, as on the board. Press Reset to go back.'); };

// ---- songs
function stop() { if (!song) return; tell({ clear: 1 }); later = []; release(); song = ui.song = false; say(''); hush(); if (board) for (const c of [0, 1, 2, 3, 9]) toBoard([0xB0 | c, 120, 0], performance.now() + 170); route(); }
function perform(ev, text) {
  release(); unblow(); song = ui.song = true; songAt = performance.now() + 350; route(); say(text); const t0 = performance.now() + 400;
  ev = ev.filter(([, b]) => b[0] >> 4 !== 11 || ![80, 126, 127].includes(b[1])); tell({ send: ev.map(([t, b]) => [t + .4, 'midi', b]) });
  later = board ? ev.map(([t, b]) => [t0 + t * 1000, b]).sort((a, b) => a[0] - b[0]) : [];
}
function tune() {
  const ev = [], step = 60 / 132 / 4, note = (ch, at, len, n, v = 100) => ev.push([at * step, [0x90 | ch, n, v]], [(at + len) * step - .004, [0x80 | ch, n, 0]]);
  const chords = [[57,60,64],[53,57,60],[48,52,55],[55,59,62]];
  const lead = [[[0,6,76],[6,2,74],[8,4,72],[12,4,69]],[[0,6,72],[6,2,74],[8,8,77]],[[0,4,76],[4,4,79],[8,6,76],[14,2,74]],[[0,8,74],[8,4,71],[12,4,67]]];
  for (let bar = 0; bar < 16; bar++) {
    const c = chords[bar % 4], b = bar * 16;
    for (let i = 0; i < 16; i++) note(1, b + i, 1, c[i % 3] + 12 * (Math.floor(i / 3) % 2 + 1), 90);
    for (let i = 0; i < 16; i += 2) { note(2, b + i, 1.6, c[0] - 12 + (i % 4 === 2 ? 12 : 0)); note(3, b + i, .5, [0,6,8].includes(i) ? 36 : [4,12].includes(i) ? 38 : 42, 120); }
    if (bar) for (const [at, len, n] of lead[bar % 4]) note(0, b + at, len, n, 110);
  }
  note(0, 256, 12, 69, 110); note(1, 256, 12, 64, 90); note(2, 256, 12, 45); note(3, 256, 1, 49, 120);
  return ev;
}
export function demo() {
  if (song) return stop(); power(); release();
  Object.assign(S.ch[0], preset(0), { duty: 1, vol: 100, mod: 30, speed: 64 }); Object.assign(S.ch[1], preset(1), { duty: 0, vol: 85, mod: 0 }); Object.assign(S.ch[2], preset(0), { mod: 0 });
  if (multi()) all(); else choose('0'); draw(); perform(tune(), 'Demo tune. Change the sounds while it plays.');
}
function smf(d) {
  const u = new DataView(d), tag = p => String.fromCharCode(...new Uint8Array(d, p, 4)); if (tag(0) !== 'MThd') throw 0;
  const div = u.getUint16(12); if (!div || div & 0x8000) throw 0; let pos = 8 + u.getUint32(4), ev = [];
  while (pos + 8 <= d.byteLength) {
    const track = tag(pos) === 'MTrk'; let p = pos + 8, t = 0, s = 0; const end = Math.min(d.byteLength, p + u.getUint32(pos + 4)); pos = end; if (!track) continue;
    const num = () => { let v = 0, b; do { b = u.getUint8(p++); v = v * 128 + (b & 127); } while (b > 127); return v; };
    while (p < end) {
      t += num(); if (u.getUint8(p) > 127) s = u.getUint8(p++);
      if (s === 0xFF) { const k = u.getUint8(p++), n = num(); if (k === 0x51) ev.push([t, 0, u.getUint32(p - 1) & 0xFFFFFF]); p += n; }
      else if (s >= 0xF0) p += num();
      else { const n = (s & 0xE0) === 0xC0 ? 1 : 2; ev.push([t, 1, [s, ...new Uint8Array(d, p, n)]]); p += n; }
    }
  }
  ev.sort((a, b) => a[0] - b[0] || a[1] - b[1]); let last = 0, sec = 0, us = 5e5; const out = [];
  for (const [t, k, x] of ev) { sec += (t - last) * us / div / 1e6; last = t; k ? out.push([sec, x]) : us = x; }
  return out;
}
export async function play(f) {
  stop(); power();
  try {
    const ev = smf(await f.arrayBuffer()), use = {};
    for (const [, b] of ev) if (b[0] >> 4 === 9 && b[2]) { const u = use[b[0] & 15] ||= [0, 0]; u[0]++; u[1] += b[1]; }
    // the three busiest channels, highest first: pulse 1, pulse 2, triangle. Channel 10 is drums.
    const top = Object.keys(use).filter(c => c !== '9').sort((a, b) => use[b][0] - use[a][0]).slice(0, 3).sort((a, b) => use[b][1] / use[b][0] - use[a][1] / use[a][0]);
    if (!top.length && !use[9]) throw 0;
    const one = top.length < 2, map = { 9: one ? 9 : 3 }; top.forEach((c, i) => map[c] = i);
    if (one !== !multi()) choose(one ? 'poly' : '0');
    perform(ev.filter(([, b]) => map[b[0] & 15] != null && b[0] >> 4 !== 12).map(([t, b]) => [t, [b[0] & 0xF0 | map[b[0] & 15], ...b.slice(1)]]),
      f.name + (one ? ': playing as chords' : ': the busiest channels go to the four voices'));
  } catch { say('That file could not be read as a MIDI file.'); }
}
// ---- MIDI keyboards and the real board, where the browser allows it
const PLAYING = [1, 2, 11, 64, 120, 121, 123, 124, 125];  // controllers that the program layers, as in main.s
let asked = null;
function meet(out, input) {                               // take over the settings that the board has kept, then stay in step
  asked = out; const got = []; let timer;
  const done = () => { clearTimeout(timer); if (input) input.onmidimessage = null; if (asked !== out) return; stop(); release(); board = out; if (got.length) take(got); linked(); everything(); draw(); };
  if (input) input.onmidimessage = ({ data }) => { data[0] === 0xBF && data[1] === 119 ? done() : got.push([...data]); };
  timer = setTimeout(done, 3000); out.send([0xBF, 119, 127]);
}
function take(got) {
  tell({ send: [[0, 'midi', got.flat()]] }); let mask = 0, multiMode = false, rpn = 127, fine = null;
  for (const [s, n, v] of got) {
    const i = (s & 15) === 9 ? 3 : s & 15, c = S.ch[i]; if (!c) continue;
    if (s >> 4 === 12) { if (i < 3) Object.assign(c, program(n & 15)); continue; }
    if (n === 126 || n === 127) multiMode = n === 126; else if (n === 80) { if (!i) mask = v; }
    else if (n === 100) rpn = v; else if (n === 6 && rpn === 1 && !i) fine = v << 7; else if (n === 38 && rpn === 1 && !i) fine += v;
    else if (n === 70) c.duty = v >> 5; else if (n === 71) c.metal = v;
    else for (const k of KNOBS[i < 3 ? 0 : 3]) if (KNOB[k][1] === n) c[k] = v;
  }
  if (fine != null) S.tune = Math.round(880 * 2 ** ((fine - 8192) / 98304)) / 2;
  const list = [0, 1, 2, 3].filter(c => (mask || 1) >> c & 1); S.who = multiMode ? String(list[0]) : 'poly'; S.also = list.slice(1);
}
function linked() { ui.linked = !!board; tell({ volume: loudness() }); draw(); }
export async function connect() {
  const policy = document.permissionsPolicy || document.featurePolicy;
  if (!navigator.requestMIDIAccess) return say('This browser has no MIDI support. Open the page in Chrome, Edge, Firefox or Dia. Safari does not have it.');
  if (policy && !policy.allowsFeature('midi')) return say('MIDI is blocked where this page is shown. Open a downloaded copy of the page instead.');
  power();
  try {
    const a = await navigator.requestMIDIAccess(), ours = p => /NES MIDI Synth/i.test(p.name), hook = () => {
      const out = [...a.outputs.values()].find(p => ours(p) && p.state !== 'disconnected'), keys = [...a.inputs.values()].filter(i => !ours(i) && i.state !== 'disconnected');
      if (board && out !== board) { board = null; later = []; linked(); }
      if (out && !board && asked !== out) meet(out, [...a.inputs.values()].find(ours));
      if (!out) asked = null;
      say([out ? 'Connected to the board.' : '', keys.length ? 'Listening to ' + keys.map(i => i.name).join(', ') + '.' : out ? '' : 'No MIDI keyboard or board found. Plug one in.'].join(' ').trim());
      for (const i of keys) i.onmidimessage = ({ data: [s, ...d] }) => {
        if (s >= 0xF0) return; const k = s >> 4; if (k === 11 && d[0] === 2) blown = true;
        if ((s & 15) === 9) midi(s & 0xF0 | drumCh(), ...d);
        else if (k === 8 || k === 9 || k === 14 || k === 11 && PLAYING.includes(d[0])) each(s & 0xF0, ...d);
        else if (k === 12 || k === 11 && ![80, 126, 127].includes(d[0])) for (const c of outs()) midi(s & 0xF0 | c, ...d);    // a sound setting; aftertouch is not used
        say('Received: ' + (k === 9 && d[1] ? 'note ' + name(d[0]) + ', velocity ' + d[1] : k < 10 ? 'note ' + name(d[0]) + ' off' : k === 11 ? (CCS[d[0]] || 'controller') + ' (CC ' + d[0] + ') ' + d[1]
          : k === 10 || k === 13 ? 'aftertouch ' + d[d.length - 1] + ' (not used by the synth)' : k === 12 ? 'program ' + d[0] : 'pitch bend ' + (d[0] + d[1] * 128 - 8192)));
      };
    };
    a.onstatechange = hook; hook();
  } catch { say('The browser did not allow MIDI. Check the site permissions next to the address bar, then try again.'); }
}
window.synth = { S, opt, state: () => st, ctx: () => ctx };
