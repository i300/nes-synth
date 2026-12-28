#!/bin/bash
# Compiles pico/nes-midi.uf2, which also contains ../firmware/nes-midi.bin and ../firmware/web/nes-midi.html. Run get_tools.sh once first.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p build; T=$PWD/tools
export PATH="$T/py/bin:$PATH" PICO_SDK_PATH="$T/pico-sdk" PICO_TOOLCHAIN_PATH="$T/gcc"
python3 src/make_drive.py ../firmware/web/nes-midi.html build/drive.bin build/drive_image.h
cmake -S . -B build/pico -G Ninja -DCMAKE_BUILD_TYPE=Release -Dpicotool_DIR="$T/picotool-install/lib/cmake/picotool" > build/cmake.log 2>&1 || { tail -30 build/cmake.log; exit 1; }
cmake --build build/pico
cp build/pico/nes-midi.uf2 nes-midi.uf2
"$T/gcc/bin/arm-none-eabi-size" build/pico/nes-midi.elf
"$T/picotool-install/bin/picotool" info -a nes-midi.uf2

python3 -I test/check_uf2.py
