#!/bin/bash
# Rebuild the case from enclosure.js, check it against the board, export print files.
# Usage: enclosure/build.sh   (VARIANT=pico-2 or usb-serial for those boards; needs SolidCraft and KiCad in /Applications)
set -euo pipefail
cd "$(dirname "$0")"
SC=/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli
KI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
export VARIANT=${VARIANT:-}; V=${VARIANT:+-$VARIANT}; export B=build${V:+/$VARIANT}
OUT=${OUT:-nes-style-case$V.sc}   # set OUT to check the fit without touching a case file that is open
if [ -e "$(dirname "$OUT")/.~$(basename "$OUT").lock" ]; then echo "$OUT is open in SolidCraft. Close it first, or your edits there could be lost."; exit 1; fi
PCB=../hardware/${VARIANT:+$VARIANT/}nes-midi$V.kicad_pcb; REF=pcb-reference.step; [ -n "$V" ] && REF=$B/pcb-reference.step
mkdir -p $B/stl stl
if [ $PCB -nt $REF ]; then
  "$KI" pcb export step --force --subst-models --drill-origin -o $REF $PCB >/dev/null
fi
{ echo "const VARIANT = '$VARIANT';"; cat enclosure.js; } | osascript -l JavaScript -  > $B/enclosure.json
# wall thickness is judged without the lettering: the gaps inside letters are not walls
python3 -c "
import json; c=json.load(open('$B/enclosure.json'))['commands']; t=lambda p: str(p.get('name','')).endswith((' engraving',' inlay'))
json.dump({'commands':[x for x in c if not t(x['params']) and not (x['command']=='appearance.assign' and x['params']['bodies'][0][:4]=='Red ')]},open('$B/plain.json','w'))"
"$SC" run $B/enclosure.json --save $B/case.sc --quiet &
"$SC" run $B/plain.json --save $B/plain.sc --quiet &
"$SC" run $B/enclosure.json --in $REF --save $OUT --quiet 2>$B/import.log || { cat $B/import.log; exit 1; }
wait

PRINTED='["Base","Top shell","Rear panel","Port plate","Front stripe","Rear stripe","Button A","Button B","Volume knob"]'
q() { "$SC" exec --in "$1" "$2" "$3" 2>/dev/null; }
q $OUT inspect.interference "{\"bodies\":$PRINTED,\"against\":\"*\"}" > $B/interference.json &
q $B/case.sc inspect.clearance "{\"bodies\":$PRINTED,\"clearance\":1}" > $B/clearance.json &
q $B/plain.sc inspect.thickness '{"min":0.85,"places":8,"edge_margin":0.3}' > $B/thickness.json &
"$SC" eval $B/case.sc --json-out $B/measure.json &
wait
rm -f $B/stl/*.stl
i=0
while IFS= read -r p; do
  f=$(echo "$p" | tr 'A-Z ' 'a-z-').stl
  q $B/case.sc file.export_stl "{\"path\":\"$PWD/$B/stl/$f\",\"bodies\":[\"$p\"],\"quality\":\"fine\"}" >/dev/null &
  i=$((i+1)); [ $((i%4)) -eq 0 ] && wait
done < <(python3 -c "import json;print('\n'.join(json.loads('''$PRINTED''')))")
wait
q $B/case.sc file.export_step "{\"path\":\"$PWD/${V:+$B/}nes-style-case.step\",\"bodies\":$PRINTED}" >/dev/null
python3 orient_stl.py
python3 check_case.py
