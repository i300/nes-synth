#!/bin/bash
# Try the flush rear panel at tilts along its way in: feet into the floor pockets first, then the top swings forward.
# Every tilt must clear the base, the board and the connectors. The control is upright but 1.5 mm too high: the
# connectors must then hit their openings. Run VARIANT=pico-2 build.sh first.
cd "$(dirname "$0")"; SC=/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli; D=build/pico-2/tilt; mkdir -p $D
try() {   # tilt in degrees, mm back, mm up
  python3 - "$@" > $D/$1.json <<'PY'
import json, sys
a, y, z = map(float, sys.argv[1:]); m = {"bodies": ["Rear panel"], "translate": [0, y, z]}
if a: m["rotate"] = {"axis": [-1, 0, 0], "angle": a, "origin": [0, 136.24, -6.2]}
print(json.dumps({"commands": [{"command": "solid.move", "params": m}, {"command": "inspect.interference", "params": {"bodies": ["Rear panel"], "against": "*"}}]}))
PY
  "$SC" run $D/$1.json --in nes-style-case-pico-2.sc --results --json-out $D/$1.out --quiet 2>$D/$1.err || { echo "FAIL could not test $*"; head -3 $D/$1.err; return; }
  python3 - "$D/$1.out" "$@" <<'PY'
import json, sys
r = json.load(open(sys.argv[1])); r = (r['results'] if isinstance(r, dict) else r)[-1]; r = r.get('result', r)
h = [(i['a'][:24], i['b'][:24], round(i['volume_mm3'], 2)) for i in r['interferences'] if not any(s in i['a'] + i['b'] for s in ('Red ', 'Top shell', 'stripe'))]
control = sys.argv[4] == '1.5'
print('ok  ' if bool(h) == control else 'FAIL', 'tilt %s deg, %s mm back, %s mm up:' % tuple(sys.argv[2:]), h or 'clear', '(control, should collide)' if control else '')
PY
}
for p in "14 0.6 0.2" "10 0.4 0.1" "6 0.2 0.1" "3 0.1 0" "0 0 1.5"; do try $p & done; wait
