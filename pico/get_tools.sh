#!/bin/bash
# Downloads everything needed to compile the Pico program into pico/tools (ignored by git; delete it at any time).
# For a Mac with an Apple chip. Needs git and uv.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p tools; cd tools
GCC=arm-gnu-toolchain-16.2.rel1-darwin-arm64-arm-none-eabi
URL=https://gitlab.arm.com/api/v4/projects/tooling%2Fgnu-toolchains-for-arm/packages/generic/gnu-toolchain/16.2.rel1/$GCC.tar.xz
compiler() {
    [ -x gcc/bin/arm-none-eabi-gcc ] && return 0
    curl -fsSL --retry 3 -o gcc.tar.xz "$URL"
    echo "1660cffd8c92f8d57b3f04149c80604a3b5825c7cefa998f2f346a4d599ed29a  gcc.tar.xz" | shasum -a 256 -c -    # as published by Arm
    rm -rf gcc.new; mkdir gcc.new; tar -xJf gcc.tar.xz -C gcc.new --strip-components 1; mv gcc.new gcc; rm gcc.tar.xz
}
sdk() {
    [ -d pico-sdk/.git ] || git clone -q --depth 1 -b 2.3.1 https://github.com/raspberrypi/pico-sdk
    git -C pico-sdk submodule update -q --init --depth 1 lib/tinyusb       # the version this SDK is made for
}
picotool() { [ -d picotool/.git ] || git clone -q --depth 1 -b 2.3.1 https://github.com/raspberrypi/picotool; }
runners() { [ -x py/bin/cmake ] || { uv venv -q py; uv pip install -q --python py/bin/python cmake ninja; }; }
compiler & a=$!; sdk & b=$!; picotool & c=$!; runners & d=$!
wait $a; wait $b; wait $c; wait $d
export PATH="$PWD/py/bin:$PATH" PICO_SDK_PATH="$PWD/pico-sdk"
if [ ! -d picotool-install ]; then      # packs the .uf2 file. Without libusb it cannot talk to a Pico, which is not needed here
    cmake -S picotool -B picotool/build -G Ninja -DPICOTOOL_NO_LIBUSB=1 -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PWD/picotool-install" >/dev/null
    cmake --build picotool/build --target install >/dev/null
fi
echo "tools ready"
