// Runs the emulated board and turns its four sound channels into audio.
// Used inside the audio thread, on the main thread as a fallback, and by test_wasm.js.
class Machine {
  constructor({ wasm, rom, rate, addr }) {
    const none = () => 0;
    const x = this.x = new WebAssembly.Instance(new WebAssembly.Module(wasm), {
      wasi_snapshot_preview1: { fd_close: none, fd_seek: none, fd_write: none } }).exports;
    x._initialize();
    new Uint8Array(x.memory.buffer, x.rom_ptr(), 32768).set(rom);
    if (x.start(rate)) { this.rate = rate; this.addr = addr; }
    else throw new Error('the emulated board did not start');
    this.gain = [1, 1, 1, 1]; this.now = [1, 1, 1, 1]; this.volume = 0.7; this.dc = 0;
    this.queue = []; this.time = 0; this.scope = [0, 1, 2, 3].map(() => new Int16Array(2048)); this.at = 0;
    for (let i = 0; i < 12; i++) this.x.run(512);              // let the self-test finish before the first key
  }
  // list: [seconds from now, 'midi', bytes] | [s, 'buttons', bits] | [s, 'reset', bits held]
  send(list) {
    for (const [s, kind, v] of list) this.queue.push([this.time + s, kind, v]);
    this.queue.sort((a, b) => a[0] - b[0]);
  }
  clear() { this.queue = this.queue.filter(q => q[1] !== 'midi'); }
  views() {                                                    // the memory object can grow
    const m = this.x.memory.buffer;
    if (this.mem !== m) {
      this.mem = m; this.ram = new Uint8Array(m, this.x.ram_ptr(), 2048); this.regs = new Uint8Array(m, this.x.regs_ptr(), 24);
      this.pcm = [0, 1, 2, 3].map(i => new Int16Array(m, this.x.out_ptr(i), 2048));
    }
  }
  block(out) {
    const x = this.x, n = out.length;
    while (this.queue.length && this.queue[0][0] <= this.time) {
      const [, kind, v] = this.queue.shift();
      if (kind === 'midi') for (const b of v) x.midi(b);
      else if (kind === 'buttons') x.buttons(v);
      else { x.buttons(v); x.reset(); }
    }
    x.run(n); this.views(); this.time += n / this.rate;
    for (let i = 0; i < n; i++) {
      let s = 0;
      for (let c = 0; c < 4; c++) {
        this.now[c] += (this.gain[c] - this.now[c]) * 0.01;    // no click when muting
        s += this.pcm[c][i] * this.now[c]; this.scope[c][this.at] = this.pcm[c][i];
      }
      this.at = (this.at + 1) & 2047;
      this.dc += (s - this.dc) * 0.0007;                       // the board's coupling capacitors
      out[i] = Math.max(-1, Math.min(1, (s - this.dc) / 24000 * this.volume));
    }
  }
  state() {
    this.views(); const a = this.addr;
    return { time: this.time, regs: this.regs.slice(), leds: this.x.leds(), ready: this.x.ready(), mode: this.ram[a.mode],
      // what the program itself holds: sound settings of the three tone parts, then the drum part
      snd: [0, 1, 2].map(i => { const g = k => this.ram[a[k] + i];
        return { env: g('pt_prog') >> 2, duty: g('pt_duty') >> 6, a: g('pt_atk'), d: g('pt_dec'), s: g('pt_slev'), r: g('pt_rel') }; })
        .concat({ tune: this.ram[a.dr_tune], metal: this.ram[a.dr_mode] }), left: this.queue.filter(q => q[1] === 'midi').length,
      scope: this.scope.map(s => { const o = new Int16Array(2048); o.set(s.subarray(this.at)); o.set(s.subarray(0, this.at), 2048 - this.at); return o; }) };
  }
}
