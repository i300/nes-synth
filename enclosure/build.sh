#!/bin/bash
# Rebuild the case from enclosure.js, check it against the board, export print files.
# Usage: enclosure/build.sh   (needs SolidCraft and KiCad in /Applications)
set -euo pipefail
cd "$(dirname "$0")"
SC=/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli
KI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
OUT=${OUT:-nes-style-case.sc}   # set OUT to check the fit without touching a case file that is open
if [ -e "$(dirname "$OUT")/.~$(basename "$OUT").lock" ]; then echo "$OUT is open in SolidCraft. Close it first, or your edits there could be lost."; exit 1; fi
mkdir -p build/stl stl
if [ ../hardware/nes-midi.kicad_pcb -nt pcb-reference.step ]; then
  "$KI" pcb export step --force --subst-models --drill-origin -o pcb-reference.step ../hardware/nes-midi.kicad_pcb >/dev/null
fi
osascript -l JavaScript enclosure.js > build/enclosure.json
# wall thickness is judged without the lettering: the gaps inside letters are not walls
python3 -c "
import json; c=json.load(open('build/enclosure.json'))['commands']; t=lambda p: str(p.get('name','')).endswith((' engraving',' inlay'))
json.dump({'commands':[x for x in c if not t(x['params']) and not (x['command']=='appearance.assign' and x['params']['bodies'][0][:4]=='Red ')]},open('build/plain.json','w'))"
"$SC" run build/enclosure.json --save build/case.sc --quiet &
"$SC" run build/plain.json --save build/plain.sc --quiet &
"$SC" run build/enclosure.json --in pcb-reference.step --save $OUT --quiet 2>build/import.log || { cat build/import.log; exit 1; }
wait

PRINTED='["Base","Top shell","Rear panel","Port plate","Front stripe","Rear stripe","Button A","Button B","Volume knob"]'
q() { "$SC" exec --in "$1" "$2" "$3" 2>/dev/null; }
q $OUT inspect.interference "{\"bodies\":$PRINTED,\"against\":\"*\"}" > build/interference.json &
q build/case.sc inspect.clearance "{\"bodies\":$PRINTED,\"clearance\":1}" > build/clearance.json &
q build/plain.sc inspect.thickness '{"min":0.85,"places":8,"edge_margin":0.3}' > build/thickness.json &
"$SC" eval build/case.sc --json-out build/measure.json &
wait
rm -f build/stl/*.stl
i=0
while IFS= read -r p; do
  f=$(echo "$p" | tr 'A-Z ' 'a-z-').stl
  q build/case.sc file.export_stl "{\"path\":\"$PWD/build/stl/$f\",\"bodies\":[\"$p\"],\"quality\":\"fine\"}" >/dev/null &
  i=$((i+1)); [ $((i%4)) -eq 0 ] && wait
done < <(python3 -c "import json;print('\n'.join(json.loads('''$PRINTED''')))")
wait
q build/case.sc file.export_step "{\"path\":\"$PWD/nes-style-case.step\",\"bodies\":$PRINTED}" >/dev/null
python3 orient_stl.py
python3 check_case.py
