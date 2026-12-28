// The looks of the synth page: React with the Materia UI library. Everything the controls do is in engine.js.
import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react';
import { createRoot } from 'react-dom/client';
import { Window, Button, Toggle, ToggleGroup, Slider, Gauge, Select, SelectTrigger, SelectValue, SelectContent, SelectItem } from '@bruceblay/materia-ui';
import '@bruceblay/materia-ui/styles.css';
import './app.css';
import * as E from './engine.js';
const { S, ui, CH, WHO, PADS, KNOB, KNOBS, QWERTY, name } = E;

const WAVES = [[0, '12.5%', 'M1 11V1h3v10h21'], [1, '25%', 'M1 11V1h6v10h18'], [2, '50%', 'M1 11V1h12v10h12'], [3, '75%', 'M1 11V1h18v10h6']];
const ENVELOPES = ['Organ: steady', 'Piano: slow fade', 'Pluck: quick fade', 'Pad: slow start', 'Custom'];
const NOISES = [[0, 'Each drum’s own'], [64, 'Always hiss'], [127, 'Always metallic']];
const use = pick => useSyncExternalStore(E.watch, pick);

function Knob({ label, text, wide, name: spoken, ...rest }) {
  return <div className={'knob' + (wide ? ' wide' : '')}><span>{label}</span><output>{text}</output><Slider min={0} max={127} aria-label={spoken || label} {...rest} /></div>;
}
function Pick({ label, value, options, onPick }) {        // options: [value, text]
  return <Select value={String(value)} onValueChange={v => v != null && onPick(+v)}>
    <SelectTrigger aria-label={label}><SelectValue>{options.find(o => o[0] === value)?.[1]}</SelectValue></SelectTrigger>
    <SelectContent>{options.map(([v, t]) => <SelectItem key={v} value={String(v)}>{t}</SelectItem>)}</SelectContent>
  </Select>;
}
// Calls draw(state, voices) for every new state of the emulated board
function useLive(draw) {
  const last = useRef(draw); last.current = draw;
  useEffect(() => {
    let id, seen; const step = () => { id = requestAnimationFrame(step); const s = E.live(); if (!s || s === seen) return; seen = s;
      const v = E.voices(s.regs); if (!s.ready) v[2].vol = 0; last.current(s, v); };       // the test tone uses pulse 1 only
    step(); return () => cancelAnimationFrame(id);
  }, []);
}

function Channel({ i }) {
  const [title, color] = CH[i], c = E.cfg(i), canvas = useRef(), note = useRef(), [level, setLevel] = useState(0), env = i < 3 ? E.envelope(i) : 0;
  useLive((s, v) => {
    const x = v[i]; setLevel(x.vol); E.scope(canvas.current, i, s.scope[i], x);
    note.current.textContent = !x.vol ? 'Silent' : i === 3 ? 'Rate ' + x.rate + '/15' : name(x.note) + '  ' + x.f.toFixed(x.f < 1000 ? 1 : 0) + ' Hz';
  });
  return <Window className="channel" role="group" aria-label={title} style={{ '--c': color }}>
    <div className="top"><h2>{title}</h2><Toggle pressed={!!S.mute[i]} onPressedChange={v => E.setMute(i, v)} aria-label={'Mute ' + title}>Mute</Toggle></div>
    <canvas ref={canvas} role="img" aria-label={title + ' waveform'} />
    <div className="out"><span ref={note}>Silent</span></div>
    <Gauge variant="exp" value={level} max={15} showValues={false} aria-label={title + ' level'} />
    {i < 2 && <ToggleGroup className="waves" aria-label={title + ' pulse width'} value={[String(c.duty)]} onValueChange={v => v.length && E.setWave(i, +v[0])}>
      {WAVES.map(([p, t, d]) => <Toggle key={p} value={String(p)}><svg viewBox="0 0 26 12" aria-hidden="true"><path d={d} /></svg>{t}</Toggle>)}</ToggleGroup>}
    {i < 3 ? <Pick label={title + ' envelope'} value={env} options={ENVELOPES.map((t, k) => [k, t]).filter(o => o[0] < 4 || env === 4)} onPick={v => E.setEnvelope(i, v)} />
      : <><div className="pads">{PADS.map(([t, n]) => <Button key={n} size="sm" onPointerDown={e => { if (!e.button) E.on('p' + e.pointerId, n, E.drumCh(), 120); }}
          onClick={e => { if (e.detail === 0) { E.on('c', n, E.drumCh(), 120); E.off('c'); } }}>{t}</Button>)}</div>
        <Pick label="Noise type" value={c.metal < 43 ? 0 : c.metal < 85 ? 64 : 127} options={NOISES} onPick={E.setNoise} /></>}
    <div className="knobs">{KNOBS[i].map(k => <Knob key={k} label={KNOB[k][0]} name={title + ' ' + KNOB[k][0].toLowerCase()} text={KNOB[k][2](c[k])} wide={k === 'vol' || i === 3} value={c[k]} onValueChange={v => E.setKnob(i, k, v)} />)}</div>
    {i === 2 && <p className="aside">The NES triangle has no volume control, only on and off. With sustain at 0, a note stops when its decay ends.</p>}
  </Window>;
}

function Piano() {
  const box = useRef(), [w, setW] = useState(0), base = S.base;
  useLayoutEffect(() => { const ro = new ResizeObserver(() => setW(box.current.clientWidth)); ro.observe(box.current); return () => ro.disconnect(); }, []);
  const n = Math.max(8, Math.min(29, Math.floor(w / 38))), kw = 100 / n, letters = matchMedia('(hover:hover)').matches && w > 600, keys = [];
  const letter = m => letters && QWERTY[m - base] ? QWERTY[m - base].toUpperCase() : '';
  for (let k = 0; w && k < n; k++) {
    const m = base + 12 * Math.floor(k / 7) + [0, 2, 4, 5, 7, 9, 11][k % 7]; if (m > 127) break;
    keys.push(<i key={m} data-n={m} style={{ left: k * kw + '%', width: kw + '%' }}>{letter(m) || (k % 7 === 0 ? name(m) : '')}</i>);
    if (![2, 6].includes(k % 7) && k < n - 1 && m < 127) keys.push(<i key={m + 1} className="b" data-n={m + 1} style={{ left: (k + .69) * kw + '%', width: kw * .62 + '%' }}>{letter(m + 1)}</i>);
  }
  useEffect(() => E.onMark(held => { for (const k of box.current.children) k.classList.toggle('d', held.has(+k.dataset.n)); }), []);
  useLive((s, v) => {
    for (const k of box.current.children) {
      const i = v.findIndex((x, i) => i < 3 && x.vol && x.note === +k.dataset.n);
      k.classList.toggle('on', i >= 0); if (i >= 0) k.style.setProperty('--k', CH[i][1]);
    }
  });
  const under = e => { const k = document.elementFromPoint(e.clientX, e.clientY); return k && k.parentNode === box.current ? +k.dataset.n : null; };
  useEffect(() => {
    const move = e => { const id = 'p' + e.pointerId; if (!E.held.has(id) || E.held.get(id)[2]) return; const n = under(e); if (n == null) { if (e.buttons) return; E.off(id); } else if (n !== E.held.get(id)[1]) E.on(id, n); };
    addEventListener('pointermove', move); return () => removeEventListener('pointermove', move);
  }, []);
  return <div id="keys" ref={box} role="group" aria-label="Piano keys" onPointerDown={e => { if (e.button) return; e.preventDefault(); const n = under(e); if (n != null) E.on('p' + e.pointerId, n); }}>{keys}</div>;
}

function Bend() {                                          // springs back when let go
  const [x, setX] = useState(8192), set = v => { setX(v); E.bend(v); }, t = (x - 8192) / 4096, back = () => { if (x !== 8192) set(8192); };
  useEffect(() => { if (x === 8192) return; for (const n of ['pointerup', 'pointercancel', 'keyup', 'blur']) addEventListener(n, back); return () => { for (const n of ['pointerup', 'pointercancel', 'keyup', 'blur']) removeEventListener(n, back); }; });
  return <Knob label="Pitch bend" text={Math.abs(t) < .01 ? '0' : (t > 0 ? '+' : '−') + Math.abs(t).toFixed(1)} max={16383} value={x} onValueChange={set} />;
}
function Keyboard() {
  const cents = Math.round(1200 * Math.log2(S.tune / 440)), multi = E.multi();
  return <Window className="keyboard" role="group" aria-label="Keyboard">
    <div className="bar"><ToggleGroup aria-label="What the keyboard plays" value={[S.who]} onValueChange={v => v.length && E.choose(v[0])}>{WHO.map(([v, t]) => <Toggle key={v} value={v}>{t}</Toggle>)}</ToggleGroup>
      <div className="row"><Button size="sm" aria-label="Octave down" onClick={() => E.octave(-12)}>Octave −</Button><Button size="sm" aria-label="Octave up" onClick={() => E.octave(12)}>Octave +</Button></div></div>
    {multi && <div className="bar"><div className="row"><span className="tag">Also on</span><ToggleGroup multiple aria-label="Also play on" value={S.also.map(String)} onValueChange={v => E.setAlso(v.map(Number).filter(c => c !== +S.who))}>
      {WHO.slice(1).filter(([v]) => v !== S.who).map(([v, t]) => <Toggle key={v} value={v}>{t}</Toggle>)}</ToggleGroup></div></div>}
    <Piano />
    <div className="knobs four">
      <Knob label="Velocity" text={S.vel} min={1} value={S.vel} onValueChange={E.setVelocity} /><Bend />
      <Knob label="Loudness" text={S.loud + '%'} max={100} value={S.loud} onValueChange={E.setLoud} />
      <Knob label="Tuning, A" name="Tuning, frequency of A" text={S.tune + ' Hz' + (cents ? ' (' + (cents > 0 ? '+' : '−') + Math.abs(cents) + '¢)' : '')} min={415} max={466} step={.5} value={S.tune} onValueChange={E.setTune} />
    </div>
    <div className="row"><Button size="sm" onClick={() => E.setTune(440)}>Tune to 440</Button><Button size="sm" onClick={E.panic}>All notes off</Button><Toggle pressed={S.sus} onPressedChange={E.setSustain}>Sustain</Toggle></div>
  </Window>;
}

function Lights() {
  const [s, set] = useState({ leds: 0, text: 'Off' });
  useLive(x => { const text = !x.ready ? 'Starting or test tone' : x.mode ? 'MULTI: one voice per channel' : 'POLY: three-note chords'; set(o => o.leds === x.leds && o.text === text ? o : { leds: x.leds, text }); });
  return <div><div className="row"><span className="led" style={{ '--l': '#5ce46c' }}><b className={s.leds & 1 ? 'on' : ''} />MIDI</span><span className="led" style={{ '--l': '#f0e442' }}><b className={s.leds & 2 ? 'on' : ''} />STATUS</span></div><div id="mode">{s.text}</div></div>;
}
function Message() { const text = use(() => ui.msg); return <div id="msg" role="status">{text}</div>; }
function Hint() { return <span id="hint">{use(() => ui.hint)}</span>; }

function App() {
  use(() => ui.version); use(() => ui.song); const file = useRef();
  return <>
    <Window className="head"><div><h1>NES MIDI synth</h1><p>The board’s own program, running on an emulated NES CPU in this page. <Hint /></p></div>
      <div className="row"><Button id="demo" onClick={E.demo}>{ui.song ? 'Stop' : 'Play demo'}</Button><Button onClick={() => file.current.click()}>Open MIDI file</Button>
        <input ref={file} id="file" type="file" accept=".mid,.midi" aria-label="MIDI file" hidden onChange={e => { const f = e.target.files[0]; e.target.value = ''; if (f) E.play(f); }} />
        <Button id="midi" onClick={E.connect}>Connect MIDI</Button>{ui.linked && <Toggle pressed={S.mon} onPressedChange={E.setMonitor}>Page sound</Toggle>}</div>
      <Message /></Window>
    <main><Keyboard /><div className="channels">{CH.map((_, i) => <Channel key={i} i={i} />)}</div>
      <Window className="board" role="group" aria-label="Board controls"><div className="row"><Button id="ba" aria-label="Button A, switch mode" onClick={E.buttonA}>A: Mode</Button><Button id="bb" aria-label="Button B, next sound" onClick={E.buttonB}>B: Sound</Button></div>
        <Lights /><div className="row"><Button size="sm" id="reset" onClick={E.reset}>Reset</Button><Button size="sm" onClick={E.testTone}>Reset with A held: test tone</Button></div></Window></main>
    <footer><p>Contains work by others: <a href="https://github.com/bruceblay/materia-ui">Materia UI</a> by Bruce Blay (MIT), <a href="https://react.dev">React</a> by Meta (MIT), <a href="https://github.com/vercel-labs/ui">UI SDK</a> by Vercel (Apache 2.0), the font Reactor7 by <a href="http://fontstruct.com/fontstructors/caveras">Caveras</a> (<a href="https://creativecommons.org/licenses/by-nc-sa/3.0/">CC BY-NC-SA 3.0</a>),
      sound from <a href="https://github.com/libgme/game-music-emu">Nes_Snd_Emu</a>, © 2003–2006 Shay Green (<a href="https://www.gnu.org/licenses/old-licenses/lgpl-2.1.html">LGPL 2.1</a>), and the 6502 from <a href="https://github.com/floooh/chips">chips</a>, © 2018 Andre Weissflog (zlib license).</p></footer>
  </>;
}

// ---- computer keyboard
const typing = e => e.target.closest?.('[role=combobox],[role=listbox],[role=option],[aria-haspopup=listbox]');
addEventListener('keydown', e => {
  if (e.repeat || e.ctrlKey || e.metaKey || e.altKey || typing(e)) return; const k = e.key.toLowerCase(), q = QWERTY.indexOf(k);
  if (q >= 0) { E.on('k' + e.code, S.base + q); e.preventDefault(); }
  else if (k === 'z') E.octave(-12); else if (k === 'x') E.octave(12);
  else if (k >= '1' && k <= '8') E.on('k' + e.code, PADS[k - 1][1], E.drumCh(), 120);
});
addEventListener('keyup', e => E.off('k' + e.code)); addEventListener('blur', E.release);
document.addEventListener('visibilitychange', () => { if (document.hidden) E.release(); });
for (const t of ['pointerup', 'pointercancel']) addEventListener(t, e => E.off('p' + e.pointerId));

createRoot(document.getElementById('app')).render(<App />); E.tryOut();
