#!/usr/bin/env python3
"""Lets you hear the synth before the board exists. Run "make test" once first.

demo.py OUT.wav               a short built-in tune, MULTI mode, channels 1-4
demo.py OUT.wav SONG.mid      your own MIDI file (add "multi" as a last argument for MULTI mode)
"""
import os, shutil, struct, subprocess, sys
FW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def tune():
    """(seconds, [bytes]) events: Am F C G, four bars twice"""
    ev = [(0, [0xC0, 1]), (0, [0xC1, 6]), (0, [0xB0, 7, 100]), (0, [0xB1, 7, 85]), (1, [0xB0, 1, 30])]
    step = 60 / 132 / 4
    def note(ch, at, length, n, v=100):
        ev.append((at * step, [0x90 | ch, n, v])); ev.append(((at + length) * step - .004, [0x80 | ch, n, 0]))
    chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]
    lead = [[(0, 6, 76), (6, 2, 74), (8, 4, 72), (12, 4, 69)], [(0, 6, 72), (6, 2, 74), (8, 8, 77)],
            [(0, 4, 76), (4, 4, 79), (8, 6, 76), (14, 2, 74)], [(0, 8, 74), (8, 4, 71), (12, 4, 67)]]
    for bar in range(8):
        c, b = chords[bar % 4], bar * 16
        for i in range(16): note(1, b + i, 1, c[i % 3] + 12 * (i // 3 % 2 + 1), 90)
        for i in range(0, 16, 2): note(2, b + i, 1.6, c[0] - 12 + (12 if i % 4 == 2 else 0))
        for i in range(0, 16, 2): note(3, b + i, .5, 36 if i in (0, 6, 8) else 38 if i in (4, 12) else 42, 120)
        if bar >= 1:
            for at, ln, n in lead[bar % 4]: note(0, b + at, ln, n, 110)
    note(0, 128, 12, 69, 110); note(1, 128, 12, 64, 90); note(2, 128, 12, 45); note(3, 128, 1, 49, 120)
    return ev

def smf(path):
    d = open(path, 'rb').read(); assert d[:4] == b'MThd', 'not a MIDI file'
    ntrk, div = struct.unpack('>HH', d[10:14]); assert div < 0x8000, 'SMPTE time is not supported'
    pos = 8 + struct.unpack('>I', d[4:8])[0]; ev = []
    for _ in range(ntrk):
        size = struct.unpack('>I', d[pos + 4:pos + 8])[0]; p = pos + 8; pos = end = p + size; t = 0; st = 0
        def var():
            nonlocal p; v = 0
            while True:
                b = d[p]; p += 1; v = v << 7 | b & 127
                if b < 128: return v
        while p < end:
            t += var()
            if d[p] >= 0x80: st = d[p]; p += 1
            if st == 0xFF:
                kind = d[p]; p += 1; n = var()
                if kind == 0x51: ev.append((t, 0, int.from_bytes(d[p:p + n], 'big')))
                p += n
            elif st >= 0xF0: p += var()
            else:
                n = 1 if st & 0xE0 == 0xC0 else 2; ev.append((t, 1, [st, *d[p:p + n]])); p += n
    out = []; now = last = 0; us = 500000
    for t, kind, x in sorted(ev, key=lambda e: e[:2]):
        now += (t - last) * us / div / 1e6; last = t
        if kind: out.append((now, x))
        else: us = x
    return out

args = sys.argv[1:]
if not args: sys.exit(__doc__)
multi = len(args) == 1 or args[-1] == 'multi'
ev = tune() if len(args) == 1 else smf(args[1])
os.makedirs(os.path.join(FW, 'build'), exist_ok=True); base = os.path.join(FW, 'build', 'demo')
with open(base + '.txt', 'w') as f:
    if multi: f.write('150 buttons 1\n210 buttons 0\n')
    for t, b in sorted(ev, key=lambda e: e[0]): f.write('%.3f midi %s\n' % (300 + t * 1000, ' '.join('%02X' % x for x in b)))
subprocess.run([os.path.join(FW, 'build', 'board'), os.path.join(FW, 'nes-midi.bin'), base + '.txt', base,
                'seconds=%.1f' % (max(t for t, _ in ev) + 1)], check=True)
shutil.copy(base + '.wav', args[0]); print('wrote', args[0])
