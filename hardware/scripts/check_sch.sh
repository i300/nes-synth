#!/bin/sh
# Regenerate the schematic, run ERC, and compare KiCad's netlist with the intended circuit.
set -e
S="$(cd "$(dirname "$0")" && pwd)"; V=${VARIANT:-}; N=nes-midi${V:+-$V}   # VARIANT: see variants.py
mkdir -p "$S/../$V/build"; cd "$S/../$V"
CLI=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}
python3 "$S/gen_schematic.py"
"$CLI" sch erc $N.kicad_sch -o build/erc.rpt --severity-all --exit-code-violations
"$CLI" sch export netlist --format kicadxml -o build/net.xml $N.kicad_sch
python3 "$S/check_netlist.py" build/net.xml $([ -n "$V" ] && echo build || echo scripts)/circuit.json
