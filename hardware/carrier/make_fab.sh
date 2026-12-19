#!/usr/bin/env bash
# Regenerate the board from make_board.py, check it, and write the files a
# board house needs into fab/ (Gerbers and drill files zipped, parts list,
# placement list). Needs KiCad in ~/Applications or /Applications.
set -euo pipefail
cd "$(dirname "$0")"
for K in "$HOME/Applications/KiCad/KiCad.app/Contents" "/Applications/KiCad/KiCad.app/Contents"; do
  [ -x "$K/MacOS/kicad-cli" ] && break
done
[ -x "$K/MacOS/kicad-cli" ] || { echo "KiCad not found" >&2; exit 1; }
PY="$(ls "$K"/Frameworks/Python.framework/Versions/*/bin/python3 | head -1)"

rm -rf fab && mkdir -p fab/gerbers
"$PY" make_board.py 2>&1 | grep -v "stdpbase\|wxApp" || true
"$K/MacOS/kicad-cli" pcb drc --severity-error --exit-code-violations --output fab/drc_report.txt carrier.kicad_pcb
"$K/MacOS/kicad-cli" pcb export gerbers --layers "F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,F.Paste,Edge.Cuts" \
  --subtract-soldermask --output fab/gerbers/ carrier.kicad_pcb >/dev/null
"$K/MacOS/kicad-cli" pcb export drill --format excellon --excellon-units mm --excellon-separate-th \
  --output fab/gerbers/ carrier.kicad_pcb >/dev/null
(cd fab && zip -q -r carrier_gerbers.zip gerbers && rm -rf gerbers)
"$K/MacOS/kicad-cli" pcb render --side top --width 1500 --height 1100 --background opaque --quality basic \
  --perspective --rotate "-25,0,-15" --zoom 0.9 --output carrier_render.png carrier.kicad_pcb >/dev/null
echo "fab/ is ready:"; ls -1 fab
