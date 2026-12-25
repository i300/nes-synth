#!/bin/bash
# Try the board at positions along its way into the base: lowered in 13 mm toward the rear, then slid forward.
# Each position must be clear of the base, button caps and port plate. The last line is a control: 3 mm too far
# forward must collide. Run build.sh first.
cd "$(dirname "$0")"; SC=/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli; V=${VARIANT:+-$VARIANT}; export B=build${V:+/$VARIANT}; mkdir -p $B/slide
try() {
  python3 - "$1" "$2" > $B/slide/$1_$2.json <<'PY'
import json, sys
y, z = map(float, sys.argv[1:]); case = ["Base", "Button A", "Button B", "Port plate"]   # moving the case is the same as moving the board the other way
print(json.dumps({"commands": [{"command": "solid.move", "params": {"bodies": case, "translate": [0, -y, -z]}},
                               {"command": "inspect.interference", "params": {"bodies": case, "against": "*"}}]}))
PY
  "$SC" run $B/slide/$1_$2.json --in ${OUT:-nes-style-case$V.sc} --results --json-out $B/slide/$1_$2.out --quiet 2>$B/slide/$1_$2.err
  python3 - "$1" "$2" <<'PY'
import json, os, sys
y, z = sys.argv[1:]; r = json.load(open('%s/slide/%s_%s.out' % (os.environ['B'], y, z))); r = (r['results'] if isinstance(r, dict) else r)[-1]; r = r.get('result', r)
skip = ('standin', 'Red ', 'Volume knob', 'Rear panel', 'Top shell', 'stripe')   # not fitted yet at this point
h = [(i['a'], i['b'], round(i['volume_mm3'], 2)) for i in r['interferences'] if not (i['a'] + i['b']).startswith(skip) and not any(s in i['a'] + i['b'] for s in skip)]
control = float(y) < 0
print('%s board %s mm back, %s mm up: %s' % ('ok  ' if bool(h) == control else 'FAIL', y, z, 'collides, as it should (control)' if control and h else h or 'clear'))
PY
}
for group in "13:20 13:8 13:0 10:0" "7:0 5:0 3:0 1:0" "-3:0"; do
  for p in $group; do try ${p%:*} ${p#*:} & done; wait
done
