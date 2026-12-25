#!/bin/bash
# Export everything needed to order and assemble the board into hardware/fab,
# plus the schematic PDF and board renders. Run build_board.sh first.
set -euo pipefail
S="$(cd "$(dirname "$0")" && pwd)"; V=${VARIANT:-}; N=nes-midi${V:+-$V}; cd "$S/../$V"; D="$S/../../docs"
KI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PCB=$N.kicad_pcb; SCH=$N.kicad_sch; IMG=$D/images
rm -rf build/gerbers; mkdir -p build/gerbers fab $IMG
"$KI" pcb export gerbers --no-protel-ext --subtract-soldermask \
  --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts -o build/gerbers/ $PCB >/dev/null
"$KI" pcb export drill --format excellon --excellon-separate-th -o build/gerbers/ $PCB >/dev/null
rm -f fab/$N-gerbers.zip; (cd build/gerbers && zip -qX ../../fab/$N-gerbers.zip *)
"$KI" pcb export pos --format csv --units mm --side both --exclude-dnp -o fab/$N-positions.csv $PCB >/dev/null
"$KI" sch export bom --fields 'Reference,Value,Footprint,${QUANTITY},${DNP}' --labels 'Reference,Value,Footprint,Qty,DNP' \
  --group-by 'Value,Footprint' --ref-range-delimiter '' -o fab/$N-bom.csv $SCH >/dev/null
"$KI" sch export pdf -o $D/schematic${V:+-$V}.pdf $SCH >/dev/null
"$KI" pcb render --side top --width 1800 --height 1400 --quality high -o $IMG/board-top${V:+-$V}.png $PCB >/dev/null &
"$KI" pcb render --rotate '-40,0,20' --perspective --width 1800 --height 1200 --quality high -o $IMG/board-3d${V:+-$V}.png $PCB >/dev/null &
wait
