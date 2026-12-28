#!/bin/bash
# Compiles the emulated board to WebAssembly and packs it with nes-midi.bin into web/nes-midi.html.
# Needs: make test (fetches the emulator cores), uv, which supplies the zig compiler, and Node, which fetches React and Materia UI.
set -euo pipefail
cd "$(dirname "$0")/.."
B=build; G=$B/emulators/gme/gme
if [ ! -f $B/board.wasm ] || [ -n "$(find web/wasm.cpp test/board.h test/uart16550.h -newer $B/board.wasm)" ]; then
    ${ZIG:-uvx --from ziglang==0.17.1 python-zig} c++ -target wasm32-wasi -mexec-model=reactor -O3 -s -w \
        -fno-exceptions -fno-rtti -Itest -I$B/emulators/chips -I$G -o $B/board.wasm \
        web/wasm.cpp $G/Nes_Apu.cpp $G/Nes_Oscs.cpp $G/Blip_Buffer.cpp
fi
(cd web; [ node_modules/.package-lock.json -nt package-lock.json ] || npm ci --no-fund --no-audit; node bundle.mjs)
python3 web/pack.py
node web/test_wasm.js
