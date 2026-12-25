#!/bin/bash
# Tests the logic on this computer, without a Pico. Run `make test` in firmware/ once first: it fetches the emulators.
set -euo pipefail
cd "$(dirname "$0")/.."; F=../firmware; E=$F/build/emulators; G=$E/gme/gme; mkdir -p build
[ -d "$G" ] || { echo "run 'make test' in firmware/ first"; exit 1; }
cc -O2 -Wall -Wextra -std=c11 -c src/core.c -o build/core.o
c++ -std=c++17 -O2 -w -I $E/chips -I $G -o build/test test/test.cpp build/core.o $G/Nes_Apu.cpp $G/Nes_Oscs.cpp $G/Blip_Buffer.cpp
exec build/test $F/nes-midi.bin
