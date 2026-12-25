#!/bin/bash
# Render the case (closed front, closed rear, lid off) into docs/images. Run build.sh first.
set -euo pipefail
cd "$(dirname "$0")"
SC=/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli
S=nes-midi-enclosure.sc; O=../docs/images; K="--no-grid --no-axes --width 1600 --height 1000 --supersample 2"
mkdir -p $O build
echo '{"commands":[{"command":"browser.visibility","params":{"items":["Lid"],"visible":false}}]}' > build/nolid.json
cam() { echo "{\"target\":[80,58,$4],\"yaw\":$1,\"pitch\":$2,\"distance\":$3}"; }
"$SC" snapshot $S --out $O/case-front.png --camera "$(cam 0.45 0.4 300 6)" $K >/dev/null &
"$SC" snapshot $S --out $O/case-rear.png --camera "$(cam 3.6 0.4 300 6)" $K >/dev/null &
"$SC" snapshot build/nolid.json --in $S --out $O/case-open.png --camera "$(cam 0.45 0.8 300 6)" $K >/dev/null &
wait
