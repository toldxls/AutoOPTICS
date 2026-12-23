#!/usr/bin/env bash
# Regenerate the revision G board from make_board.py, check it, and write
# everything that is derived from it: the manufacturing files in fab/ (Gerbers
# and drill files zipped, parts list, placement list, design-rule report), the
# full-size drawing carrier_1to1.pdf and the picture carrier_render.png.
#
# Stops with an error if the generator fails, if the design-rule check finds
# any error or any unconnected pad, or if check_netlist.py finds the drawn
# board differing from the circuit written down in circuit.py. Prints how many
# warnings the design-rule check found.
#
# Needs KiCad 9 or later. It is looked for in ~/Applications and /Applications
# (macOS), then as kicad-cli on the PATH (Linux). To use another copy, set
# KICAD_CLI, KICAD_PYTHON and KICAD_FOOTPRINTS.
set -euo pipefail
cd "$(dirname "$0")"

CLI="${KICAD_CLI:-}"; PY="${KICAD_PYTHON:-}"; FOOTPRINTS="${KICAD_FOOTPRINTS:-}"
if [ -z "$CLI" ]; then
  for K in "$HOME/Applications/KiCad/KiCad.app/Contents" "/Applications/KiCad/KiCad.app/Contents"; do
    if [ -x "$K/MacOS/kicad-cli" ]; then
      CLI="$K/MacOS/kicad-cli"
      [ -n "$PY" ] || PY="$(ls "$K"/Frameworks/Python.framework/Versions/*/bin/python3 | head -1)"
      [ -n "$FOOTPRINTS" ] || FOOTPRINTS="$K/SharedSupport/footprints"
      break
    fi
  done
fi
if [ -z "$CLI" ] && command -v kicad-cli >/dev/null 2>&1; then
  CLI="$(command -v kicad-cli)"
  [ -n "$PY" ] || PY="$(command -v python3)"
  [ -n "$FOOTPRINTS" ] || FOOTPRINTS="/usr/share/kicad/footprints"
fi
[ -n "$CLI" ] && [ -x "$CLI" ] || { echo "KiCad not found (looked in ~/Applications, /Applications and the PATH)" >&2; exit 1; }
[ -n "$PY" ] || { echo "No Python with KiCad's pcbnew module found; set KICAD_PYTHON" >&2; exit 1; }
[ -d "$FOOTPRINTS" ] || { echo "KiCad footprint library not found at '$FOOTPRINTS'; set KICAD_FOOTPRINTS" >&2; exit 1; }
export KICAD_FOOTPRINTS="$FOOTPRINTS"

LOG="$(mktemp)"; trap 'rm -f "$LOG"' EXIT

# 1. Generate. KiCad's Python prints two harmless start-up lines; hide only those.
# Replace only the files this script makes. Anything else kept in fab/, such as
# the board house's own parts list for an order, is left alone.
mkdir -p fab
rm -rf fab/gerbers
rm -f fab/bom.csv fab/placement.csv fab/carrier_gerbers.zip fab/drc_report.txt \
      fab/bom_through_hole.csv fab/placement_through_hole.csv
mkdir -p fab/gerbers
if ! "$PY" make_board.py >"$LOG" 2>&1; then
  cat "$LOG" >&2
  echo "make_board.py failed; nothing was written to fab/" >&2
  exit 1
fi
grep -v "stdpbase\|wxApp" "$LOG" || true

# 2. Design-rule check, errors and warnings both.
"$CLI" pcb drc --severity-all --all-track-errors --output fab/drc_report.txt carrier.kicad_pcb >"$LOG" 2>&1 \
  || { cat "$LOG" >&2; echo "the design-rule check could not run" >&2; exit 1; }
count() { grep -c "$1" fab/drc_report.txt || true; }
ERRORS="$(count '; error$')"
WARNINGS="$(count '; warning$')"
UNCONNECTED="$(sed -n 's/^\*\* Found \([0-9]*\) unconnected pads \*\*$/\1/p' fab/drc_report.txt)"
[ -n "$UNCONNECTED" ] || { echo "could not read the design-rule report (fab/drc_report.txt)" >&2; exit 1; }
echo "design-rule check: $ERRORS errors, $WARNINGS warnings, $UNCONNECTED unconnected pads"
if [ "$ERRORS" != 0 ] || [ "$UNCONNECTED" != 0 ]; then
  grep -B1 -A3 '; error$' fab/drc_report.txt >&2 || true
  echo "design-rule check failed; see fab/drc_report.txt" >&2
  exit 1
fi

# 2b. Is the board the circuit? Every pad's net against circuit.py, lone pads,
# silkscreen letter height, and the factory's lists.
if ! "$PY" check_netlist.py carrier.kicad_pcb >"$LOG" 2>&1; then
  grep -v "stdpbase\|wxApp" "$LOG" >&2 || true
  echo "the board is not the circuit in circuit.py" >&2
  exit 1
fi
grep -v "stdpbase\|wxApp" "$LOG" || true

# 3. Manufacturing files.
run() { "$@" >"$LOG" 2>&1 || { cat "$LOG" >&2; echo "failed: $*" >&2; exit 1; }; }
run "$CLI" pcb export gerbers --layers "F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,F.Paste,Edge.Cuts" \
  --subtract-soldermask --output fab/gerbers/ carrier.kicad_pcb
run "$CLI" pcb export drill --format excellon --excellon-units mm --excellon-separate-th \
  --output fab/gerbers/ carrier.kicad_pcb
(cd fab && zip -q -r -X carrier_gerbers.zip gerbers && rm -rf gerbers)

# 4. Full-size drawing for the paper fit check, and the picture in the README.
run "$CLI" pcb export pdf --mode-single --layers "F.SilkS,F.Fab,Edge.Cuts,F.Cu" --black-and-white \
  --output carrier_1to1.pdf carrier.kicad_pcb
run "$CLI" pcb render --side top --width 1500 --height 1100 --background opaque --quality basic \
  --perspective --rotate "-25,0,-15" --zoom 0.8 --output carrier_render.png carrier.kicad_pcb
[ -s carrier_1to1.pdf ] && [ -s carrier_render.png ] || { echo "the drawing or the picture was not written" >&2; exit 1; }

echo "fab/ is ready:"; ls -1 fab
