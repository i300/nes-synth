#!/usr/bin/env python3
"""Puts the bundled page, the WebAssembly, the program and its RAM addresses into page.html -> nes-midi.html"""
import base64, json, os, re
W = os.path.dirname(os.path.abspath(__file__)); F = os.path.dirname(W)
read = lambda *p: open(os.path.join(F, *p), 'rb').read()
rom = read('nes-midi.bin'); code = rom[:-6].rstrip(b'\xff')       # the rest is empty flash
lbl = {m[2]: int(m[1], 16) for m in re.finditer(r'al (\w+) \.(\w+)', read('build', 'main.lbl').decode())}
data = dict(wasm=base64.b64encode(read('build', 'board.wasm')).decode(), code=base64.b64encode(code).decode(),
            vectors=list(rom[-6:]), addr={k: lbl[k] for k in ('mode', 'pt_prog', 'pt_duty', 'pt_atk', 'pt_dec', 'pt_slev', 'pt_rel',
                                                            'dr_tune', 'dr_mode', 'env_atk', 'env_dec', 'env_sus', 'env_rel')})
page = read('web', 'page.html').decode()
def put(mark, text):
    global page; assert page.count(mark) == 1, mark
    page = page.replace(mark, text)
put('/*DATA*/null', json.dumps(data)); put('/*MACHINE*/', read('web', 'machine.js').decode())
put('/*CSS*/', read('build', 'app.css').decode().replace('</style', '<\\/style')); put('/*APP*/', read('build', 'app.js').decode().replace('</script', '<\\/script'))
open(os.path.join(W, 'nes-midi.html'), 'w').write(page); print('wrote web/nes-midi.html, %d KB' % (len(page) // 1024))
