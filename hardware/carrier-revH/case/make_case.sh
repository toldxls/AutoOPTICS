#!/usr/bin/env bash
# Build the printed case for carrier revision H from the board file.
#
#   1. make_case.py reads ../carrier.kicad_pcb and writes board.scad: the
#      outline, the mounting holes, where each connector is, and a box for
#      every fitted part.
#   2. case.scad is rendered into base.stl and lid.stl, each lying the way it
#      goes on the printer's bed (the lid upside down).
#   3. Three checks, and the script stops if any fails: nothing on the board
#      comes within 0.3 mm of the case; the USB plug, the six wires, the
#      switch's plunger and each light's line of sight all pass through the
#      walls; and the lid can be lowered past the plunger.
#   4. case_view.html, the case and the board as a model to turn round in a
#      web browser, and case.png, a picture with the lid lifted.
#
# Needs KiCad (for its Python) and OpenSCAD 2021 or later. Both are looked for
# in ~/Applications, /Applications and on the PATH; set KICAD_PYTHON or
# OPENSCAD to use another copy. Only step 1 needs KiCad: with board.scad
# already here, `SKIP_BOARD=1 ./make_case.sh` runs the rest.
set -euo pipefail
cd "$(dirname "$0")"

SCAD="${OPENSCAD:-}"
if [ -z "$SCAD" ]; then
  for A in "$HOME/Applications/OpenSCAD.app" "/Applications/OpenSCAD.app"; do
    [ -x "$A/Contents/MacOS/OpenSCAD" ] && { SCAD="$A/Contents/MacOS/OpenSCAD"; break; }
  done
fi
[ -n "$SCAD" ] || SCAD="$(command -v openscad || true)"
[ -n "$SCAD" ] || { echo "OpenSCAD not found (looked in ~/Applications, /Applications and the PATH)" >&2; exit 1; }

if [ -z "${SKIP_BOARD:-}" ]; then
  PY="${KICAD_PYTHON:-}"
  if [ -z "$PY" ]; then
    for K in "$HOME/Applications/KiCad/KiCad.app/Contents" "/Applications/KiCad/KiCad.app/Contents"; do
      [ -d "$K/Frameworks/Python.framework" ] && { PY="$(ls "$K"/Frameworks/Python.framework/Versions/*/bin/python3 | head -1)"; break; }
    done
  fi
  [ -n "$PY" ] || PY="$(command -v python3)"
  # KiCad's Python prints a harmless start-up line about wxApp; hide only that.
  "$PY" make_case.py 2> >(grep -v "create wxApp before calling this" >&2)
fi

LOG="$(mktemp)"; TMP="$(mktemp -d)"; trap 'rm -rf "$LOG" "$TMP"' EXIT

render() {   # render <part> <file>
  "$SCAD" -o "$2" --export-format binstl -D "part=\"$1\"" case.scad >"$LOG" 2>&1 || { cat "$LOG" >&2; exit 1; }
}

# An interference check passes when what is left over is nothing at all, which
# OpenSCAD reports as an empty object and refuses to export.
clear_of() {   # clear_of <part> <what a failure means>
  if "$SCAD" -o "$TMP/$1.stl" --export-format binstl -D "part=\"$1\"" case.scad >"$LOG" 2>&1; then
    cp "$TMP/$1.stl" "clash-$1.stl"
    echo "FAILED: $2. What overlaps is in case/clash-$1.stl." >&2
    exit 1
  fi
  grep -q "top level object is empty" "$LOG" || { cat "$LOG" >&2; exit 1; }
  rm -f "clash-$1.stl"
}

render base base.stl
render lid_flat lid.stl
grep -o 'case: [^"]*' "$LOG"
clear_of fit "a part on the board is closer than 0.3 mm to the case"
clear_of plugs "the plug, a wire, the switch or a light is blocked by a wall"
clear_of lower "the lid cannot be lowered past the switch's plunger"
echo "fit: nothing on the board within 0.3 mm of the case"
echo "openings: the plug, all six wires, the switch and the four lights pass; the lid lowers past the switch"

# The turnable view: the two halves as they sit when closed, and the board and its parts, one file a colour.
cp base.stl "$TMP/base.stl"
render lid "$TMP/lid.stl"
for piece in view_pcb view_parts view_modules view_plunger view_green view_yellow view_red; do
  render "$piece" "$TMP/$piece.stl"
done
python3 make_view.py "$TMP"

"$SCAD" -o case.png --imgsize=1500,1100 --camera=44,-33,20,58,0,25,300 -D 'part="open"' -D 'label_depth=0' case.scad >"$LOG" 2>&1 \
  || echo "case.png not redrawn (OpenSCAD could not open a window to draw in)" >&2
echo "written: base.stl, lid.stl, case_view.html, case.png"
