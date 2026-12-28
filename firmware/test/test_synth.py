#!/usr/bin/env python3
"""Runs nes-midi.bin on the emulated board and checks what comes out. Standard library only."""
import array, math, os, random, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); FW = os.path.dirname(HERE)
HZ = float(sys.argv[1]) if len(sys.argv) > 1 else 21477272.727 / 12
OUT = os.path.join(FW, 'build', 'run'); os.makedirs(OUT, exist_ok=True)
LBL = {m[2]: int(m[1], 16) for m in re.finditer(r'al (\w+) \.(\w+)', open(os.path.join(FW, 'build', 'main.lbl')).read())}
RATE = 48000
START = 300     # ms: well after the self-test

class Run:
    def __init__(self, name, script, seconds, rom=os.path.join(FW, 'nes-midi.bin'), **opt):
        base = os.path.join(OUT, name)
        lines = [' '.join([str(t), k] + [('%02X' % b if k in ('midi', 'damaged') else str(b)) for b in v]) for t, k, *v in script]
        open(base + '.txt', 'w').write('\n'.join(lines) + '\n')
        o = dict(hz=repr(HZ), seconds=seconds, head=LBL['rx_head'], tail=LBL['rx_tail']); o.update(opt)
        subprocess.run([os.path.join(FW, 'build', 'board'), rom, base + '.txt', base]
                       + ['%s=%s' % kv for kv in o.items()], check=True)
        self.w, self.led, self.stat, self.ready = [], [], {}, None
        for l in open(base + '.log'):
            f = l.split()
            if f[0] == 'stat': self.stat[f[1]] = int(f[2])
            elif f[1] == 'w': self.w.append((float(f[0]) * 1000, int(f[2], 16), int(f[3], 16)))
            elif f[1] == 'led': self.led.append((float(f[0]) * 1000, int(f[2])))
            elif f[1] == 'ready': self.ready = float(f[0]) * 1000
        p = array.array('h'); p.frombytes(open(base + '.pcm', 'rb').read()); self.ch = [p[i::4] for i in range(4)]
        s = self.stat
        self.clean = not (s['rom_writes'] or s['unmapped'] or s['ram2_used'] or s['dmc'] or s['overruns'] or s['empty_reads'])
    def regs(self, ms):
        r = {}
        for t, a, v in self.w:
            if t > ms: break
            r[a] = v
        return r
    def vol(self, v, ms):
        r = self.regs(ms)
        if v == 2: return 15 if r.get(0x4015, 0) & 4 else 0
        return r.get(0x4000 + 4 * v, 0) & 15
    def period(self, v, ms):
        r = self.regs(ms); return r[0x4002 + 4 * v] | (r[0x4003 + 4 * v] & 7) << 8
    def pitch(self, v, ms):         # MIDI note number, with fraction, from the registers
        return 69 + 12 * math.log2(HZ / (32 if v == 2 else 16) / (self.period(v, ms) + 1) / 440)
    def level(self, v, a, b):       # loudness of the sound itself
        s = self.ch[v][int(a * RATE / 1000):int(b * RATE / 1000)]; m = sum(s) / len(s)
        return math.sqrt(sum((x - m) ** 2 for x in s) / len(s))
    def heard(self, v, a, b):       # pitch measured on the sound itself
        s = self.ch[v][int(a * RATE / 1000):int(b * RATE / 1000)]; m = (max(s) + min(s)) / 2
        h = (max(s) - min(s)) * 0.1; up = []; armed = False
        for i in range(1, len(s)):
            if s[i] < m - h: armed = True
            if armed and s[i - 1] < m <= s[i]: up.append(i - 1 + (m - s[i - 1]) / (s[i] - s[i - 1])); armed = False
        return 69 + 12 * math.log2((len(up) - 1) / (up[-1] - up[0]) * RATE / 440) if len(up) > 2 else None
    def sounding(self, ms): return sorted(round(self.pitch(v, ms)) for v in range(3) if self.vol(v, ms))

results = []
def check(name, ok, info=''):
    results.append(ok); print('%s  %s%s' % ('ok  ' if ok else 'FAIL', name, '   ' + str(info) if info != '' else ''))
def on(t, n, v=100, ch=0): return (t, 'midi', 0x90 | ch, n, v)
def off(t, n, ch=0): return (t, 'midi', 0x80 | ch, n, 0)
def cc(t, c, v, ch=0): return (t, 'midi', 0xB0 | ch, c, v)
def press(t, b=1): return [(t, 'buttons', b), (t + 60, 'buttons', 0)]
S = START
def ideal_error(n, div):            # tuning error the hardware forces: periods are whole numbers
    f = 440 * 2 ** ((n - 69) / 12); return 1200 * math.log2(HZ / div / round(HZ / div / f) / f)

# ---- power-up
r = Run('boot', [], 1)
check('starts', r.ready is not None and r.ready < 250, 'ready after %.0f ms' % r.ready)
check('UART set to MIDI speed', r.stat['baud'] == 31250)
check('silent without MIDI', all(r.level(v, 5, 990) < 1 for v in range(4)))
check('60 Hz interrupt runs', 40 <= r.stat['irqs'] <= 62, r.stat['irqs'])
check('status light on', r.led[-1][1] == 2)

# ---- pitch of every note, measured on the sound
def sweep(name, v, notes, pre, ch):
    sc = list(pre); t0 = S + 200
    for i, n in enumerate(notes): sc += [on(t0 + i * 180, n, 127, ch), off(t0 + i * 180 + 170, n, ch)]
    r = Run(name, sc, (t0 + len(notes) * 180) / 1000 + 0.1)
    return r, [(n, r.heard(v, t0 + i * 180 + 10, t0 + i * 180 + 165)) for i, n in enumerate(notes)]
low = next(n for n in range(128) if round(HZ / 16 / (440 * 2 ** ((n - 69) / 12))) - 1 <= 0x7FF)
r, got = sweep('pulse', 0, range(low, 109), press(S), 0)
worst = max(abs((g - n) * 100 - ideal_error(n, 16)) for n, g in got)
check('pulse: every note %d-108 has the right pitch' % low, worst < 2, 'at most %.1f cents from the closest the chip can do' % worst)
print('      tuning error forced by the chip: up to %.0f cents to C7, %.0f cents to C8' %
      (max(abs(ideal_error(n, 16)) for n in range(low, 97)), max(abs(ideal_error(n, 16)) for n in range(low, 109))))
r, got = sweep('triangle', 2, range(low - 12, 97), press(S), 2)
worst = max(abs((g - n) * 100 - ideal_error(n, 32)) for n, g in got)
check('triangle: every note %d-96 has the right pitch' % (low - 12), worst < 2, 'at most %.1f cents' % worst)
r = Run('extremes', press(S) + [on(S + 200 + i * 50, n, 100, c) for i, (n, c) in enumerate([(0, 0), (0, 2), (127, 0), (127, 2)])], 1)
check('notes 0 and 127 stay playable', abs(r.pitch(0, S + 240) - 36) < .2 and abs(r.pitch(2, S + 290) - 24) < .2
      and abs(r.pitch(0, S + 340) - 127) < 1 and r.period(2, S + 390) >= 2,
      [round(x, 2) for x in (r.pitch(0, S + 240), r.pitch(2, S + 290), r.pitch(0, S + 340))])

# ---- POLY
r = Run('poly', [on(S, 60), on(S + 50, 64), on(S + 100, 67), on(S + 150, 72), off(S + 200, 64), off(S + 250, 67), off(S + 251, 72), off(S + 252, 60)], .8)
check('POLY: chord of three', r.sounding(S + 140) == [60, 64, 67], r.sounding(S + 140))
check('POLY: fourth note replaces the oldest', r.sounding(S + 190) == [64, 67, 72], r.sounding(S + 190))
check('POLY: key up stops only its note', r.sounding(S + 247) == [67, 72], r.sounding(S + 247))
check('POLY: all keys up is silent', all(r.level(v, 700, 790) < 1 for v in range(3)))
r = Run('bass', [on(S, 24), on(S + 50, 60)], .5)
check('POLY: lowest notes go to the triangle', r.vol(2, S + 90) and round(r.pitch(2, S + 90)) == 24 and r.vol(0, S + 90) > 0)
r = Run('melody', [x for i in range(12) for x in (on(S + i * 40, 60 + i), off(S + i * 40 + 38, 60 + i))], 1)
check('POLY: a fast melody stays on the pulses', all(r.vol(2, S + i * 40 + 20) == 0 for i in range(12)))
r = Run('velocity', [x for i, v in enumerate([1, 32, 64, 96, 127]) for x in (on(S + i * 100, 60, v), off(S + i * 100 + 50, 60))], 1)
vs = [r.vol(0, S + i * 100 + 30) for i in range(5)]
check('velocity sets the volume', vs[0] >= 1 and vs == sorted(vs) and len(set(vs)) == 5 and vs[-1] == 15, vs)
r = Run('volume', [on(S, 60, 127), cc(S + 50, 7, 64), cc(S + 100, 11, 64), cc(S + 150, 7, 0)], .6)
vs = [r.vol(0, S + t) for t in (40, 90, 140, 190)]; check('volume and expression', vs == [15, 8, 4, 0], vs)

r = Run('breath', [on(S, 60, 40), cc(S + 50, 2, 127), cc(S + 100, 2, 64), cc(S + 150, 2, 0), cc(S + 200, 2, 100), on(S + 250, 64, 1), off(S + 251, 60),
                   (S + 300, 'midi', 0xD0, 30), cc(S + 350, 121, 0)], .8)
vs = [r.vol(0, S + t) for t in (40, 90, 140, 190, 240)] + [r.vol(1, S + t) for t in (290, 340, 390)]
check('breath (CC 2) follows a held note and replaces the velocity', vs == [5, 15, 8, 0, 12, 12, 12, 1], vs)
r = Run('breath_tri', press(S) + [on(S + 100, 60, 100, 2), cc(S + 150, 2, 0, 2), cc(S + 200, 2, 50, 2), on(S + 201, 60, 100, 0)], .8)
check('breath 0 stops the triangle, other channels keep their velocity', [r.vol(2, S + t) for t in (140, 190, 240)] == [15, 0, 15] and r.vol(0, S + 240) == 12, r.vol(0, S + 240))

# ---- MIDI stream details
r = Run('running', [(S, 'midi', 0x90, 60, 100, 64, 100), (S + 50, 'midi', 60, 0), (S + 100, 'midi', 0x90, 0xF8, 67, 0xFE, 100),
                    (S + 150, 'midi', 0xF0, 0x7E, 60, 100, 0xF7), (S + 160, 'midi', 0xF2, 1, 2, 72, 100), (S + 200, 'midi', 0xC0, 0, 0xD0, 50, 0xA0, 60, 1, 0x90, 76, 100)], .8)
check('running status', r.sounding(S + 40) == [60, 64]); check('velocity 0 is key up', r.sounding(S + 90) == [64])
check('clock bytes inside a message', r.sounding(S + 140) == [64, 67]); check('SysEx and song position ignored', r.sounding(S + 190) == [64, 67])
check('unused messages skipped', r.sounding(S + 240) == [64, 67, 76], r.sounding(S + 240))
r = Run('pedal', [on(S, 60), cc(S + 20, 64, 127), off(S + 40, 60), on(S + 60, 64), off(S + 80, 64), cc(S + 250, 64, 0)], .8)
check('sustain pedal', r.sounding(S + 240) == [60, 64] and r.sounding(S + 400) == [], r.sounding(S + 240))
r = Run('channel', [on(S, 60, 100, 1), (S + 50, 'switch', 1), on(S + 100, 62, 100, 1), on(S + 150, 64, 100, 0), (S + 200, 'switch', 0)], .8)
check('channel switch', r.sounding(S + 40) == [] and r.sounding(S + 190) == [62] and r.sounding(S + 250) == [])
r = Run('drums', [on(S, 36, 127, 9), on(S + 300, 38, 127, 9), on(S + 600, 42, 127, 9)], 1.5)
lv = [[r.level(3, S + t + a, S + t + b) for a, b in ((5, 60), (250, 290))] for t in (0, 300, 600)]
check('drums on MIDI channel 10, and they fade', all(a > 100 and b < 1 for a, b in lv) and r.sounding(S + 50) == [], [(round(a), round(b)) for a, b in lv])

# ---- bend, vibrato, sounds
def bend(t, x): return (t, 'midi', 0xE0, x & 127, x >> 7)
r = Run('bend', [on(S, 69), bend(S + 50, 16383), bend(S + 100, 0), bend(S + 150, 8192), bend(S + 160, 4096),
                 cc(S + 200, 101, 0), cc(S + 201, 100, 0), cc(S + 202, 6, 12), bend(S + 210, 16383), bend(S + 260, 0), bend(S + 300, 8193), bend(S + 350, 8191)], .8)
ps = [r.pitch(0, S + t) for t in (90, 140, 155, 190, 250, 290, 340, 390)]
check('pitch bend', all(abs(p - e) < .07 for p, e in zip(ps, [71, 67, 69, 68, 81, 57, 69, 69])), [round(p, 2) for p in ps])
r = Run('vibrato', [on(S, 69), cc(S + 10, 1, 127)], 1.4)
ps = [r.pitch(0, S + 50 + i * 4) for i in range(240)]
ups = sum(1 for a, b in zip(ps, ps[1:]) if a < 69 <= b)
check('mod wheel vibrato', .4 < max(ps) - 69 < .55 and .4 < 69 - min(ps) < .55 and 5 <= ups <= 7, '%.2f to %.2f, %d swings' % (min(ps), max(ps), ups))
sc = []
for p in range(16): sc += [(S + p * 200, 'midi', 0xC0, p), on(S + p * 200 + 1, 60, 127), off(S + p * 200 + 120, 60)]
r = Run('programs', sc, 3.8)
check('programs 0-15: waveforms', [r.regs(S + p * 200 + 90)[0x4000] >> 6 for p in range(16)] == [2, 1, 0, 3] * 4)
env = [[r.vol(0, S + p * 200 + t) for t in (10, 60, 115)] for p in (0, 4, 8, 12)]
check('programs 0-15: envelopes', env[0] == [15] * 3 and env[1][0] >= env[1][2] > 5 and env[2][0] - env[2][2] >= 4 and env[3][0] < env[3][2], env)

# ---- sound controllers: CC 70-76, 79
def when(r, v, a, b, test):         # first time in a..b ms that the volume passes the test
    return next((t for t in range(a, b, 2) if test(r.vol(v, t))), None)
def secs(v): return 512 ** (v / 127) * 29830 / HZ     # the 60 Hz interrupt follows the CPU clock
def edge(n): return (16 * n - 8) / 250                # envelope, 0-1, where the 4-bit volume becomes n
for a, d, u, l in ((40, 50, 64, 40), (80, 70, 32, 90), (0, 100, 100, 0)):
    A, D, R = (1000 * secs(x) for x in (a, d, l)); up = int(S + A + D + 400); s15, lv = edge(15), 2 * u / 255
    r = Run('adsr', [cc(S - 20, 73, a), cc(S - 18, 75, d), cc(S - 16, 79, u), cc(S - 14, 72, l), on(S, 60, 127), off(up, 60)], (up + R + 300) / 1000)
    top = when(r, 0, S, up, lambda x: x == 15); hold = r.vol(0, up - 5); at = when(r, 0, top, up, lambda x: x == hold); gone = when(r, 0, up, int(up + R + 290), lambda x: x == 0)
    want = (A * s15, D * (1 - edge(hold + 1)), R * lv)
    got = (top - S, at - top - A * (1 - s15), gone - up)
    check('ADSR %d/%d/%d/%d' % (a, d, u, l), hold == round(15 * lv) and all(abs(g - w) < 36 + .01 * w for g, w in zip(got, want)),
          'attack %.0f, decay %.0f, release %.0f ms, level %d' % (*got, hold) + ' (expected %.0f, %.0f, %.0f)' % want)
r = Run('adsr_program', [cc(S, 73, 100), cc(S + 1, 79, 40), cc(S + 2, 121, 0), on(S + 10, 60, 127), off(S + 100, 60), (S + 400, 'midi', 0xC0, 0), on(S + 410, 60, 127)], 1)
check('ADSR survives a controller reset, a program change reloads it', r.vol(0, S + 90) < 3 and r.vol(0, S + 450) == 15 and r.vol(0, S + 600) == 15)
r = Run('adsr_live', [on(S, 60, 127), cc(S + 100, 79, 64), cc(S + 101, 75, 0), cc(S + 250, 79, 100)], .8)
check('sustain level follows a held note', [r.vol(0, S + t) for t in (90, 200, 350)] == [15, 8, 12], [r.vol(0, S + t) for t in (90, 200, 350)])
r = Run('adsr_parts', press(S) + [cc(S + 100, 79, 32, 1), cc(S + 101, 75, 0, 1), cc(S + 102, 70, 0, 0), on(S + 110, 60, 127, 0), on(S + 111, 60, 127, 1)], .8)
check('MULTI: each pulse has its own settings', (r.vol(0, S + 300), r.vol(1, S + 300)) == (15, 4) and r.regs(S + 300)[0x4000] >> 6 == 0 and r.regs(S + 300)[0x4004] >> 6 == 2)
r = Run('duty', [on(S, 60, 127)] + [cc(S + 50 + i * 50, 70, v) for i, v in enumerate((0, 32, 64, 127))], .8)
check('CC 70: pulse width', [r.regs(S + 90 + i * 50)[0x4000] >> 6 for i in range(4)] == [0, 1, 2, 3])
def swings(speed):
    r = Run('speed', [on(S, 69), cc(S + 5, 1, 127), cc(S + 6, 76, speed)], 2.4)
    ps = [r.pitch(0, S + 50 + i * 4) for i in range(500)]; return sum(1 for a, b in zip(ps, ps[1:]) if a < 69 <= b) / 2
sp = [swings(v) for v in (16, 64, 127)]; check('CC 76: vibrato speed', 1 <= sp[0] <= 2 and 5.5 <= sp[1] <= 6.5 and 11 <= sp[2] <= 13, '%.1f, %.1f, %.1f per second' % tuple(sp))
r = Run('drumctl', [on(S, 38, 127, 9)] + [x for i, (c, v) in enumerate([(74, 80), (74, 32), (74, 0), (74, 127), (74, 64), (71, 64), (71, 127)]) for x in (cc(S + 40 + i * 40, c, v, 9), on(S + 41 + i * 40, 38, 127, 9))]
        + [on(S + 330, 37, 127, 9), cc(S + 340, 71, 64, 9), on(S + 341, 37, 127, 9), cc(S + 370, 71, 0, 9), on(S + 371, 37, 127, 9)], 1)
got = [r.regs(S + t)[0x400E] for t in (30, 70, 110, 150, 190, 230, 270, 310, 335, 360, 390)]
check('CC 74 and 71: drum pitch and metallic mode', got == [7, 3, 15, 15, 0, 7, 7, 0x87, 0x84, 4, 0x84], got)

def tuning(t, x, ch=0): return [cc(t, 101, 0, ch), cc(t + 1, 100, 1, ch), cc(t + 2, 6, x >> 7, ch), cc(t + 3, 38, x & 127, ch), cc(t + 4, 101, 127, ch), cc(t + 5, 100, 127, ch)]
def cents(hz): return 1200 * math.log2(hz / 440)
sc = [on(S, 57), cc(S + 10, 6, 0), cc(S + 11, 38, 0)]; hzs = (432, 415.31, 466, 443, 440)
for i, h in enumerate(hzs): sc += tuning(S + 100 + i * 100, max(0, min(16383, round(8192 + cents(h) * 81.92))))
r = Run('tuning', sc + [cc(S + 580, 6, 12)], 1.2)
got = [440 * 2 ** ((r.pitch(0, S + 190 + i * 100) - 57) / 12) for i in range(5)]
check('fine tuning (RPN 1), A = 415 to 466 Hz', all(abs(cents(a) - cents(b)) < 2.5 for a, b in zip(got, hzs)) and abs(r.pitch(0, S + 90) - 57) < .03 and abs(r.pitch(0, S + 700) - 57) < .03, [round(x, 1) for x in got])
r = Run('tuning_keep', press(S) + tuning(S + 100, 5570, 0) + [cc(S + 110, 121, 0), on(S + 120, 57), on(S + 121, 57, 100, 1), bend(S + 200, 16383), cc(S + 250, 101, 0), cc(S + 251, 100, 0), cc(S + 252, 6, 2)], .9)
ps = [r.pitch(0, S + 180), r.pitch(1, S + 180), r.pitch(0, S + 240)]
check('tuning adds to the bend, is per channel, survives a controller reset', all(abs(p - e) < .04 for p, e in zip(ps, (56.68, 57, 58.68))), [round(p, 2) for p in ps])

# ---- MULTI
r = Run('multi', press(S) + [on(S + 100, 60, 100, 0), on(S + 101, 64, 100, 1), on(S + 102, 40, 100, 2), on(S + 103, 38, 127, 3), on(S + 200, 67, 100, 0), on(S + 230, 72, 100, 0),
        off(S + 260, 67, 0), off(S + 300, 72, 0), off(S + 350, 60, 0), on(S + 400, 60, 100, 4)], 1)
check('MULTI: four channels, four voices', [round(r.pitch(v, S + 150)) for v in range(3)] == [60, 64, 40] and r.vol(3, S + 110) > 0)
check('MULTI: newest key wins, older keys return', [round(r.pitch(0, S + t)) for t in (220, 250, 290, 340)] == [67, 72, 72, 60] and r.vol(0, S + 450) == 0)
r = Run('multi_deep', press(S) + [on(S + 100 + i, 50 + i) for i in range(12)] + [off(S + 150 + i * 20, 61 - i) for i in range(12)], .8)
check('MULTI: twelve keys held at once', [round(r.pitch(0, S + 165 + i * 20)) for i in range(7)] == [60 - i for i in range(7)] and r.vol(0, S + 480) == 0)
r = Run('multi_pedal', press(S) + [on(S + 100, 60), cc(S + 110, 64, 127), off(S + 120, 60), cc(S + 250, 64, 0)], .8)
check('MULTI: sustain pedal', r.vol(0, S + 240) > 0 and r.vol(0, S + 350) == 0)

r = Run('layer', press(S) + [cc(S + 100, 80, 6), on(S + 110, 60), cc(S + 150, 2, 40), bend(S + 200, 16383), cc(S + 250, 70, 0), off(S + 300, 60), on(S + 350, 67, 100, 1), cc(S + 400, 80, 0), on(S + 410, 50),
        cc(S + 500, 80, 15), on(S + 510, 60), on(S + 540, 64), off(S + 570, 64), off(S + 600, 60)], 1.2)
lay = lambda ms: [round(r.pitch(v, ms)) if r.vol(v, ms) else 0 for v in range(3)]
got = [lay(S + t) for t in (140, 240, 390, 450, 535, 565, 595, 680)]
check('CC 80: the base channel plays several parts', got == [[0, 60, 60], [0, 62, 62], [0, 69, 0], [50, 0, 0], [60] * 3, [64] * 3, [60] * 3, [0] * 3], got)
check('  breath is layered, sound settings are not', r.vol(1, S + 190) == 5 and r.regs(S + 290)[0x4004] >> 6 == 2 and r.vol(3, S + 515) > 0, (r.vol(1, S + 190), r.regs(S + 290)[0x4004] >> 6))
r = Run('modes', [cc(S, 126, 0), on(S + 20, 60), on(S + 30, 64, 100, 1), cc(S + 60, 126, 0, 1), cc(S + 100, 127, 0), on(S + 120, 60), on(S + 121, 64), on(S + 122, 67), cc(S + 160, 127, 0)], .8)
got = [r.sounding(S + t) for t in (50, 98, 150, 250)]; check('CC 126 and 127: MULTI and POLY', got == [[60, 64], [60], [60, 64, 67], []], got)
r = Run('depth', [cc(S, 77, 60), on(S + 5, 69), cc(S + 6, 121, 0), cc(S + 1000, 1, 127)], 2.2)
ps = [[abs(r.pitch(0, S + t + i * 4) - 69) for i in range(230)] for t in (30, 1050)]; check('CC 77: vibrato depth, adds to the mod wheel', .17 < max(ps[0]) < .3 and .4 < max(ps[1]) < .55, [round(max(p), 2) for p in ps])

# ---- stopping stuck notes
for name, msg in (('all notes off', cc(S + 50, 123, 0)), ('all sound off', cc(S + 50, 120, 0)), ('system reset', (S + 50, 'midi', 0xFF))):
    r = Run('stop', [on(S, 60), on(S + 1, 64), on(S + 2, 67), msg], .6); check(name, r.sounding(S + 45) != [] and r.sounding(S + 150) == [])
r = Run('sense', [on(S, 60)] + [(S + 10 + i * 270, 'midi', 0xFE) for i in range(5)], 2.2)
check('cable pulled out: notes stop (active sensing)', r.sounding(S + 1300) == [60] and r.sounding(S + 1500) == [])
r = Run('nosense', [on(S, 60)], 2); check('without active sensing notes hold', r.sounding(1990) == [60])

# ---- errors on the cable
r = Run('damaged', [on(S, 60), (S + 50, 'midi', 0x90), (S + 51, 'damaged', 64), (S + 52, 'midi', 100, 70, 100), on(S + 100, 67)], .8)
check('damaged byte: message dropped, next one plays', r.sounding(S + 90) == [60] and r.sounding(S + 150) == [60, 67])
check('damaged byte: status light flickers', len([1 for t, v in r.led if S + 50 < t < S + 450]) > 5)

# ---- load and speed
random.seed(4); sc = []; held = []; t = S; expect = []
for i in range(1200):
    t += random.choice([1, 2, 5, 20, 40])
    if held and (len(held) == 3 or random.random() < .45):
        n = held.pop(random.randrange(len(held))); sc.append(off(t, n))
    else:
        n = random.choice([x for x in range(40, 90) if x not in held]); held.append(n); sc.append(on(t, n, random.randint(20, 127)))
    if i % 5 == 0: sc.append((t, 'midi', 0xF8))
    t += 3; expect.append((t, sorted(held)))
r = Run('random', sc, t / 1000 + .2)
# released pulses fade for a few ticks, so look only at keys that are down
state = {}; k = 0; bad = 0
for t, h in expect:
    while k < len(r.w) and r.w[k][0] <= t: state[r.w[k][1]] = r.w[k][2]; k += 1
    snd = set()
    for v in range(3):
        a = 4 * v; live = state.get(0x4015, 0) & 4 if v == 2 else state.get(0x4000 + a, 0) & 15
        if live: snd.add(round(69 + 12 * math.log2(HZ / (32 if v == 2 else 16) / ((state[0x4002 + a] | (state[0x4003 + a] & 7) << 8) + 1) / 440)))
    bad += not set(h) <= snd
check('1200 random note events: held keys always sound', bad == 0 and r.clean, '%d wrong' % bad)

sc = [cc(S, 1, 127)]; t = S + 5; n = 0
while t < S + 5000:                 # cable 100 % busy: 3-byte messages back to back for 5 s
    k = n % 5
    sc.append([on(t, 48 + n % 40), bend(t, n * 97 % 16384), off(t, 48 + (n - 2) % 40), cc(t, 11, 64 + n % 64), on(t, 35 + n % 20, 100, 9)][k]); n += 1; t += .96
sc += [cc(t, 123, 0), bend(t, 8192), cc(t, 1, 0), on(t + 200, 69)]
r = Run('flood', sc, t / 1000 + .5)
check('5 s of nonstop MIDI: no byte lost', r.clean and r.stat['bad_frames'] == 0 and r.sounding(t + 300) == [69],
      'UART FIFO at most %(fifo_max)d of 16, ring %(ring_max)d of 256, stack %(stack_used)d bytes' % r.stat)

def latency(extra):
    lat = []
    for i in range(40):
        t = S + 20 + i * 61.7
        extra += [on(t, 60 + i % 12, 127), off(t + 40, 60 + i % 12)]
    r = Run('latency', sorted(extra, key=lambda e: e[0]), 3.2)
    for i in range(40):
        t = S + 20 + i * 61.7; f = [w for w, a, v in r.w if w > t + .9 and a in (0x4000, 0x4004) and v & 15 >= 12]
        lat.append(f[0] - t - .96)
    return max(lat)
l = latency([cc(S, 1, 127)]); check('note reaches the sound chip quickly', l < 5, 'at most %.1f ms after its last byte' % l)

random.seed(9); junk = [(S + i * .32, 'midi', random.choice([random.randrange(256), random.randrange(128), 0x90, 0xE0, 0xB0])) for i in range(8000)]
e = S + 2600
r = Run('junk', junk + press(e) + press(e + 200) + sorted([cc(e + 396, 127, 0), cc(e + 398, 80, 0), cc(e + 399, 77, 0), *tuning(e + 390, 8192), cc(e + 400, 7, 127), (e + 402, 'midi', 0xC0, 0), on(e + 410, 69, 127)], key=lambda x: x[0]), (e + 600) / 1000)
check('8000 random bytes do not crash it', r.clean and r.sounding(e + 500) == [69] and abs(r.pitch(0, e + 500) - 69) < .1)

# ---- self-tests for bringing up the board
r = Run('tone', [(0, 'buttons', 1)], .5, uart=0); p = r.heard(0, 100, 490)
check('button A at power-up: 440 Hz, no UART needed', p is not None and abs(p - 69) < .05, '%.1f Hz' % (440 * 2 ** ((p - 69) / 12)))
r = Run('tone_noram', [(0, 'buttons', 1)], .5, uart=0, bad_ram=5); p = r.heard(0, 100, 490); check('  and no RAM needed', abs(p - 69) < .05)
for a in (0, 0x1FD, 0x7FF):
    r = Run('badram', [], .5, bad_ram=a); p = r.heard(0, 200, 490); check('bad RAM at $%04X: low buzz' % a, r.ready is None and p is not None and abs(p - 45) < .1 and r.led[-1][1] == 3)
rom = bytearray(open(os.path.join(FW, 'nes-midi.bin'), 'rb').read())
for at in (0, 3000, len(rom[:-6].rstrip(b'\xff')) - 1):
    bad = os.path.join(OUT, 'bad.bin'); rom[at] ^= 4; open(bad, 'wb').write(rom); rom[at] ^= 4
    r = Run('badrom', [], .6, rom=bad); p = r.heard(0, 300, 590)
    check('damaged program at $%04X: low buzz, MIDI light' % (0x8000 + at), r.ready is None and p is not None and abs(p - 45) < .1 and r.led[-1][1] == 1)
for name, o in (('missing', dict(uart=0)), ('without its clock', dict(uart_hz=0))):
    r = Run('baduart', [], 1.5, **o); check('UART %s: two-tone alarm' % name, r.ready is None and len(r.led) >= 4 and r.level(0, 300, 1400) > 100)
r = Run('noram2', [on(S, 60)], .5, ram2=0); check('works without RAM 2 (U4)', r.sounding(S + 90) == [60])

print('\n%d of %d checks passed' % (sum(results), len(results)))
sys.exit(not all(results))
