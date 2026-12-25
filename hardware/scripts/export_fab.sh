#!/bin/bash
# Export everything needed to order and assemble the board into hardware/fab,
# plus the schematic PDF and board renders. Run build_board.sh first.
set -euo pipefail
cd "$(dirname "$0")/.."
KI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PCB=nes-midi.kicad_pcb; SCH=nes-midi.kicad_sch; IMG=../docs/images
rm -rf build/gerbers; mkdir -p build/gerbers fab $IMG
"$KI" pcb export gerbers --no-protel-ext --subtract-soldermask \
  --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts -o build/gerbers/ $PCB >/dev/null
"$KI" pcb export drill --format excellon --excellon-separate-th -o build/gerbers/ $PCB >/dev/null
rm -f fab/nes-midi-gerbers.zip; (cd build/gerbers && zip -qX ../../fab/nes-midi-gerbers.zip *)
"$KI" pcb export pos --format csv --units mm --side both --exclude-dnp -o fab/nes-midi-positions.csv $PCB >/dev/null
"$KI" sch export bom --fields 'Reference,Value,Footprint,${QUANTITY},${DNP}' --labels 'Reference,Value,Footprint,Qty,DNP' \
  --group-by 'Value,Footprint' --ref-range-delimiter '' -o fab/nes-midi-bom.csv $SCH >/dev/null
"$KI" sch export pdf -o ../docs/schematic.pdf $SCH >/dev/null
"$KI" pcb render --side top --width 1800 --height 1400 --quality high -o $IMG/board-top.png $PCB >/dev/null &
"$KI" pcb render --rotate '-40,0,20' --perspective --width 1800 --height 1200 --quality high -o $IMG/board-3d.png $PCB >/dev/null &
wait
