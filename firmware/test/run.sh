#!/bin/bash
# Fetches the two emulator cores (pinned versions), builds the board emulator, runs the tests.
set -euo pipefail
cd "$(dirname "$0")/.."
HZ="${1:-1789772.727}"
B=build; X=$B/emulators; mkdir -p "$X"
fetch() { # name url commit
    [ "$(git -C "$X/$1" rev-parse HEAD 2>/dev/null)" = "$3" ] && return
    rm -rf "${X:?}/$1"; git init -q "$X/$1"
    git -C "$X/$1" fetch -q --depth 1 "$2" "$3"; git -C "$X/$1" checkout -q FETCH_HEAD
}
fetch chips https://github.com/floooh/chips           7ef8776f637a6424ac615da64de6b968b06de791
fetch gme   https://github.com/libgme/game-music-emu  579fc3b64ae20fe3c1adbd4561c44c9f222136b9
G=$X/gme/gme
if [ ! -x $B/board ] || [ test/board.cpp -nt $B/board ] || [ test/board.h -nt $B/board ] || [ test/uart16550.h -nt $B/board ]; then
    c++ -std=c++17 -O2 -w -I "$X/chips" -I "$G" -o $B/board \
        test/board.cpp "$G/Nes_Apu.cpp" "$G/Nes_Oscs.cpp" "$G/Blip_Buffer.cpp"
fi
exec python3 test/test_synth.py "$HZ"
