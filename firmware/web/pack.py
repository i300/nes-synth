#!/usr/bin/env python3
"""Puts the WebAssembly, the program and its RAM addresses into page.html -> nes-midi.html"""
import base64, json, os, re
W = os.path.dirname(os.path.abspath(__file__)); F = os.path.dirname(W)
read = lambda *p: open(os.path.join(F, *p), 'rb').read()
rom = read('nes-midi.bin'); code = rom[:-6].rstrip(b'\xff')       # the rest is empty flash
lbl = {m[2]: int(m[1], 16) for m in re.finditer(r'al (\w+) \.(\w+)', read('build', 'main.lbl').decode())}
data = dict(wasm=base64.b64encode(read('build', 'board.wasm')).decode(), code=base64.b64encode(code).decode(),
            vectors=list(rom[-6:]), addr={k: lbl[k] for k in ('mode', 'pt_prog', 'pt_duty', 'pt_atk', 'pt_dec', 'pt_slev', 'pt_rel',
                                                            'dr_tune', 'dr_mode', 'env_atk', 'env_dec', 'env_sus', 'env_rel')})
page = read('web', 'page.html').decode()
assert page.count('/*DATA*/null') == 1
page = page.replace('/*DATA*/null', json.dumps(data)).replace('/*MACHINE*/', read('web', 'machine.js').decode())
open(os.path.join(W, 'nes-midi.html'), 'w').write(page); print('wrote web/nes-midi.html, %d KB' % (len(page) // 1024))
