#!/bin/sh
# Rebuild the board from the schematic netlist, then run DRC with schematic parity.
set -e
cd "$(dirname "$0")/.."; mkdir -p build
APP=${KICAD_APP:-/Applications/KiCad/KiCad.app}
[ -f build/net.xml ] || scripts/check_sch.sh
"$APP/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3" scripts/gen_board.py "$@"
python3 scripts/project_settings.py
"$APP/Contents/MacOS/kicad-cli" pcb drc nes-midi.kicad_pcb --refill-zones --save-board --schematic-parity --severity-all -o build/drc.rpt
