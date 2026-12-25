#!/bin/bash
# Rebuild the enclosure from enclosure.js, check it against the board, export print files.
# Usage: enclosure/build.sh   (needs SolidCraft and KiCad in /Applications)
set -euo pipefail
cd "$(dirname "$0")"
SC=/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli
KI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
mkdir -p build/stl stl
if [ ../hardware/nes-midi.kicad_pcb -nt pcb-reference.step ]; then
  "$KI" pcb export step --force --subst-models --drill-origin -o pcb-reference.step ../hardware/nes-midi.kicad_pcb >/dev/null
fi
osascript -l JavaScript enclosure.js > build/enclosure.json
"$SC" run build/enclosure.json --save build/case.sc --quiet
"$SC" run build/enclosure.json --in pcb-reference.step --save nes-midi-enclosure.sc --quiet 2>build/import.log || { cat build/import.log; exit 1; }

PARTS='["Base","Lid","Front panel","Rear panel"]'
q() { "$SC" exec --in "$1" "$2" "$3" 2>/dev/null; }
q nes-midi-enclosure.sc inspect.interference "{\"bodies\":$PARTS,\"against\":\"*\"}" > build/interference.json &
q build/case.sc inspect.clearance "{\"bodies\":$PARTS,\"clearance\":1}" > build/clearance.json &
q build/case.sc inspect.thickness '{"min":0.9,"places":8,"edge_margin":0.3}' > build/thickness.json &
"$SC" eval build/case.sc --json-out build/measure.json &
(cd build/stl && for p in "Base" "Lid" "Front panel" "Rear panel"; do
  f=$(echo "$p" | tr 'A-Z ' 'a-z-').stl
  q ../case.sc file.export_stl "{\"path\":\"$PWD/$f\",\"bodies\":[\"$p\"],\"quality\":\"fine\"}" >/dev/null
done) &
q build/case.sc file.export_step "{\"path\":\"$PWD/nes-midi-enclosure.step\",\"bodies\":$PARTS}" >/dev/null &
wait
python3 orient_stl.py
python3 - <<'PY'
import json
L=lambda f: json.load(open(f'build/{f}.json'))
bad=[]
def check(ok,what):
    print(('ok   ' if ok else 'FAIL ')+what)
    if not ok: bad.append(what)
i=L('interference'); c=L('clearance'); t=L('thickness'); m=L('measure')
check(i['count']==0 and not i['unchecked'] and i['pairs_not_checked']==0, f"no overlap between the case and the board ({i['pairs_candidate']} pairs)")
check(not c['overlaps'], 'printed parts do not overlap each other')
g=[n['distance_mm'] for n in c['near'] if 'panel' in n['a']+n['b']]
check(len(g)==4 and min(g)>=0.149, f'panels have {min(g):.2f} mm play in their grooves')
printed=[b for b in m['bodies'] if not b['name'].startswith('standin')]
check(len(printed)==4 and all(b['closed'] for b in printed), 'four closed printed bodies')
for b in t['bodies']:
    if not b['body'].startswith('standin'):
        check(not b['below_min'], f"{b['body']}: thinnest sampled wall {b['thinnest']['thickness']:.2f} mm")
lo=[min(b['bbox']['min'][k] for b in printed) for k in range(3)]; hi=[max(b['bbox']['max'][k] for b in printed) for k in range(3)]
print('outside size', ' x '.join(f'{h-l:.1f}' for l,h in zip(lo,hi)),'mm')
raise SystemExit(bool(bad))
PY
