#!/usr/bin/env python3
"""Checks the finished nes-midi.uf2: what it carries, what USB will report, and what the MIDI transmitter sends."""
import os, re, struct, subprocess, sys
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ok = True
def check(name, good, info=''):
    global ok; ok &= bool(good); print('%s  %s%s' % ('ok  ' if good else 'FAIL', name, info and ': ' + str(info)))
read = lambda *p: open(os.path.join(P, *p), 'rb').read()

# ---- the file as the Pico's flash will hold it
raw = read('nes-midi.uf2'); flash = {}; families = set()
for i in range(0, len(raw), 512):
    m0, m1, flags, addr, size, no, count, fam = struct.unpack_from('<8I', raw, i)
    assert (m0, m1) == (0x0A324655, 0x9E5D5157) and struct.unpack_from('<I', raw, i + 508)[0] == 0x0AB16F30
    if fam == 0xE48BFF59: flash[addr] = raw[i + 32:i + 32 + size]
    families.add(fam)
first, last = min(flash), max(flash) + 256
image = b''.join(flash.get(a, b'\xff' * 256) for a in range(first, last, 256))
check('program for the RP2350, starts at the flash start', first == 0x10000000, '%d KB' % (len(image) // 1024))
check('does not touch the update record or the saved settings', last < 0x10000000 + 4 * 1024 * 1024 - 4 * 4096)
check('contains the current firmware/nes-midi.bin', read('..', 'firmware', 'nes-midi.bin') in image)
check('contains the drive with the current web page', read('build', 'drive.bin') in image and read('..', 'firmware', 'web', 'nes-midi.html') in image)

# ---- USB descriptors, from the compiled program
dump = subprocess.run([os.path.join(P, 'tools/gcc/bin/arm-none-eabi-nm'), os.path.join(P, 'build/pico/nes-midi.elf')], capture_output=True, text=True, check=True).stdout
at = {n: int(a, 16) - 0x10000000 for a, n in re.findall(r'^(\w+) [rR] (device|configuration)$', dump, re.M)}
d = image[at['device']:][:18]; c = image[at['configuration']:]; c = c[:struct.unpack_from('<H', c, 2)[0]]
check('device descriptor', d[0] == 18 and d[1] == 1 and d[17] == 1, 'USB id %04X:%04X' % struct.unpack_from('<HH', d, 8))
i = 0; itf = []; eps = []; jacks = 0
while i < len(c):
    n, t = c[i], c[i + 1]; assert n
    if t == 4: itf.append(tuple(c[i + 5:i + 7]))
    if t == 5: eps.append((c[i + 2], c[i + 3] & 3, struct.unpack_from('<H', c, i + 4)[0]))
    if t == 0x24 and c[i + 2] in (2, 3) and itf[-1] == (1, 3): jacks += 1
    i += n
check('configuration is complete, asks for 500 mA', i == len(c) and c[4] == len(itf) and c[8] == 250, '%d bytes' % len(c))
check('USB MIDI interface with one input and one output', itf[:2] == [(1, 1), (1, 3)] and eps[:2] == [(1, 2, 64), (0x81, 2, 64)] and jacks == 4)
check('USB drive interface', itf[2:] == [(8, 6)] and eps[2:] == [(2, 2, 64), (0x82, 2, 64)])

# ---- run the assembled transmitter program, as the PIO would
src = open(os.path.join(P, 'build/pico/midi_out.pio.h')).read()
code = [int(x, 16) for x in re.findall(r'^\s+0x([0-9a-f]{4}), //', src, re.M)]
wrap = int(re.search(r'midi_out_wrap (\d+)', src)[1]); target = int(re.search(r'midi_out_wrap_target (\d+)', src)[1])
def run(data, cycles):
    fifo, pc, x, osr, pin, out = list(data), 0, 0, 0, 1, []
    while len(out) < cycles:
        w = code[pc]; op, arg = w >> 13, w & 0xFF; side = w >> 8 & 31; delay = side & 7   # 2 of 5 bits: enable, value
        if side & 16: pin = side >> 3 & 1
        nxt = target if pc == wrap else pc + 1
        if op == 4 and arg == 0xA0:                                 # pull, blocking
            if not fifo: out.append(pin); continue
            osr = fifo.pop(0)
        elif op == 7 and arg >> 5 == 1: x = arg & 31                # set x
        elif op == 3 and arg == 1: pin = osr & 1; osr >>= 1         # out pins, 1
        elif op == 0 and arg >> 5 == 2:                             # jmp x--
            if x: nxt = arg & 31
            x = (x - 1) & 0xFFFFFFFF
        else: raise SystemExit('unknown instruction %04X' % w)
        out += [pin] * (delay + 1); pc = nxt
    return out
def receive(line):
    got, i = [], 0
    while i < len(line) - 80:
        if line[i]: i += 1; continue
        bits = [line[i + 4 + 8 * k] for k in range(10)]; got.append((sum(b << k for k, b in enumerate(bits[1:9])), bits[0], bits[9])); i += 76
    return got
data = [0x90, 60, 100, 0x00, 0xFF, 0x55, 0xAA, 0xF8]; line = run(data, 1200)
check('transmitter sends bytes unchanged', receive(line) == [(v, 0, 1) for v in data])
start = [i for i in range(1, len(line)) if line[i - 1] and not line[i]]
check('a byte takes 10 bits of 8 steps, idle line is high', run([0xFF, 0xFF], 300).index(0) == 8 and start[0] == 8 and line[-1] == 1 and 80 in [b - start[0] for b in start])
check('exact speed at the 150 MHz clock', 150e6 / (8 * 31250) == 600, '31250 baud')
sys.exit(not ok)
