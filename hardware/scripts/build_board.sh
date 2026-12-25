#!/bin/sh
# Rebuild the board from the schematic netlist, then run DRC with schematic parity.
set -e
S="$(cd "$(dirname "$0")" && pwd)"; V=${VARIANT:-}; N=nes-midi${V:+-$V}   # VARIANT: see variants.py
mkdir -p "$S/../$V/build"; cd "$S/../$V"
APP=${KICAD_APP:-/Applications/KiCad/KiCad.app}
[ -f build/net.xml ] || "$S/check_sch.sh"
"$APP/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3" "$S/gen_board.py" "$@"
python3 "$S/project_settings.py"
"$APP/Contents/MacOS/kicad-cli" pcb drc $N.kicad_pcb --refill-zones --save-board --schematic-parity --severity-all -o build/drc.rpt
