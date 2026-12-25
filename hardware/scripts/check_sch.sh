#!/bin/sh
# Regenerate the schematic, run ERC, and compare KiCad's netlist with the intended circuit.
set -e
cd "$(dirname "$0")/.."; mkdir -p build
CLI=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}
python3 scripts/gen_schematic.py
"$CLI" sch erc nes-midi.kicad_sch -o build/erc.rpt --severity-all --exit-code-violations
"$CLI" sch export netlist --format kicadxml -o build/net.xml nes-midi.kicad_sch
python3 scripts/check_netlist.py build/net.xml
