#!/bin/bash
# Render the case into docs/images. Run build.sh first.
set -euo pipefail
cd "$(dirname "$0")"
SC=/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli
V=${VARIANT:+-$VARIANT}; mkdir -p build; S=nes-style-case$V.sc; O=../docs/images; K="--no-grid --no-axes --width 1800 --height 1100 --supersample 2"
echo '{"commands":[{"command":"browser.visibility","params":{"items":["Top shell","Front stripe","Rear stripe","Red title","Red port title"],"visible":false}}]}' > build/open$V.json
cam() { echo "{\"target\":[80,64,$4],\"yaw\":$1,\"pitch\":$2,\"distance\":$3}"; }
if [ -z "$V" ]; then   # the versions look the same from the front
"$SC" snapshot $S --out $O/case-front$V.png --camera "$(cam -0.55 0.5 330 20)" $K >/dev/null &
"$SC" snapshot $S --out $O/case-straight$V.png --camera "$(cam 0 0.02 300 23)" $K >/dev/null &
fi
"$SC" snapshot $S --out $O/case-rear$V.png --camera "$(cam 3.6 0.45 330 20)" $K >/dev/null &
"$SC" snapshot build/open$V.json --in $S --out $O/case-open$V.png --camera "$(cam -0.4 0.8 330 10)" $K >/dev/null &
wait
