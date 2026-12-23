"""Check that the drawn board is the circuit in circuit.py.

Run with KiCad's own Python (make_fab.sh does):

    python3 check_netlist.py [carrier.kicad_pcb]

It reads the board file back with pcbnew and stops with an error if

  * a part in circuit.py is missing from the board, or the board has one that
    circuit.py does not list, or its footprint is a different one;
  * any pad is on a different net from the one circuit.py gives it (a
    resistor, capacitor, inductor or fuse may lie either way round; nothing
    else may), or a footprint has a pad circuit.py does not know, or lacks one;
  * a net has only one pad on it, or a net exists that circuit.py never names;
  * two nets are joined by copper anywhere but at the two ground links;
  * a net that may have no via has one;
  * a silkscreen text is under 1.0 mm high or its line under 0.15 mm;
  * the parts list or the placement list in fab/ differs from circuit.py in
    which parts are fitted, their values or their board-house numbers.

It prints every difference it finds, not just the first.
"""
import csv
import os
import sys

import pcbnew

import circuit

HERE = os.path.dirname(os.path.abspath(__file__))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "carrier.kicad_pcb")
board = pcbnew.LoadBoard(path)
problems = []


def bad(message):
    problems.append(message)


# ---------------------------------------------------------------- parts, footprints and pads
on_board = {}
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if ref in on_board:
        bad(f"{ref} appears twice on the board")
    on_board[ref] = fp
for ref in sorted(set(circuit.PARTS) - set(on_board)):
    bad(f"{ref} is in circuit.py but not on the board")
for ref in sorted(set(on_board) - set(circuit.PARTS)):
    bad(f"{ref} is on the board but not in circuit.py")

pads_on_net = {}
for ref, want in sorted(circuit.PARTS.items()):
    fp = on_board.get(ref)
    if fp is None:
        continue
    name = fp.GetFPID().GetLibItemName().wx_str()
    if name != want["footprint"]:
        bad(f"{ref}: footprint is {name}, circuit.py says {want['footprint']}")
    got = {}
    for pad in fp.Pads():
        number = pad.GetNumber()
        netname = pad.GetNetname() or None
        if number in got and got[number] != netname:
            bad(f"{ref}: its pads numbered {number} are on different nets ({got[number]} and {netname})")
        got[number] = netname
        if netname:
            pads_on_net.setdefault(netname, []).append(f"{ref}.{number}")
    expected = dict(want["pads"])
    if set(got) != set(expected):
        bad(f"{ref}: pads on the board {sorted(got)} are not the pads in circuit.py {sorted(expected)}")
        continue
    if got == expected:
        continue
    swapped = {"1": expected["2"], "2": expected["1"]} if want["either_way"] and set(expected) == {"1", "2"} else None
    if got == swapped:
        continue
    for number in sorted(expected):
        if got[number] != expected[number]:
            bad(f"{ref} pad {number}: on net {got[number]}, circuit.py says {expected[number]}")

# ---------------------------------------------------------------- nets
wanted_nets = {n for p in circuit.PARTS.values() for n in p["pads"].values() if n}
for netname, pads in sorted(pads_on_net.items()):
    if len(pads) < 2:
        bad(f"net {netname} has a single pad: {pads[0]}")
    if netname not in wanted_nets:
        bad(f"net {netname} is on the board but not in circuit.py")
for netname, allowed in sorted(circuit.EXACT_PADS.items()):
    refs = {pad if pad in allowed else pad.split(".")[0] for pad in pads_on_net.get(netname, [])}
    if refs != allowed:
        bad(f"net {netname} is on {sorted(refs)}; circuit.py allows exactly {sorted(allowed)}")
for netname in sorted(wanted_nets - set(pads_on_net)):
    bad(f"net {netname} is in circuit.py but no pad on the board is on it")
for netname in board.GetNetsByName().keys():
    netname = str(netname)
    if netname and netname not in wanted_nets:
        bad(f"net {netname} exists in the board file but circuit.py never names it")

# Two nets joined by copper: only the footprints declared as net ties may do it.
ties = {}
for ref, fp in on_board.items():
    nets_here = {pad.GetNetname() for pad in fp.Pads() if pad.GetNetname()}
    if fp.IsNetTie():
        ties[ref] = nets_here
for ref, nets_here in sorted(ties.items()):
    if circuit.NET_TIES.get(ref) != nets_here:
        bad(f"{ref} ties {sorted(nets_here)} together; circuit.py allows {circuit.NET_TIES.get(ref)}")
for ref in sorted(set(circuit.NET_TIES) - set(ties)):
    bad(f"{ref} should be a net tie and is not")

# Tracks and vias: every one on a net circuit.py knows; no via where none is allowed.
for item in board.GetTracks():
    netname = item.GetNetname()
    if not netname:
        bad(f"a track or via at ({pcbnew.ToMM(item.GetPosition().x):.2f}, {pcbnew.ToMM(item.GetPosition().y):.2f}) has no net")
    elif netname not in wanted_nets:
        bad(f"a track or via is on net {netname}, which circuit.py never names")
    if item.GetClass() == "PCB_VIA" and netname in circuit.NO_VIA_NETS:
        bad(f"net {netname} has a via at ({pcbnew.ToMM(item.GetPosition().x):.2f}, {pcbnew.ToMM(item.GetPosition().y):.2f}); it may have none")
for zone in board.Zones():
    if not zone.GetIsRuleArea() and zone.GetNetname() not in wanted_nets:
        bad(f"a copper pour is on net {zone.GetNetname()!r}, which circuit.py never names")

# ---------------------------------------------------------------- silkscreen
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)


def check_text(item, where):
    if item.GetLayer() not in SILK or not item.IsVisible():
        return
    height = pcbnew.ToMM(item.GetTextHeight())
    stroke = pcbnew.ToMM(item.GetTextThickness())
    if height < circuit.MIN_SILK_HEIGHT - 1e-6:
        bad(f'silkscreen text "{item.GetText()}" {where} is {height:.2f} mm high; the minimum is {circuit.MIN_SILK_HEIGHT}')
    if stroke < circuit.MIN_SILK_STROKE - 1e-6:
        bad(f'silkscreen text "{item.GetText()}" {where} has a {stroke:.2f} mm line; the minimum is {circuit.MIN_SILK_STROKE}')


texts = 0
for item in board.GetDrawings():
    if isinstance(item, pcbnew.PCB_TEXT):
        check_text(item, "on the board")
        texts += item.GetLayer() in SILK
for ref, fp in on_board.items():
    for field in fp.GetFields():
        check_text(field, f"of {ref}")
    for item in fp.GraphicalItems():
        if isinstance(item, pcbnew.PCB_TEXT):
            check_text(item, f"in {ref}")
        elif item.GetLayer() in SILK and isinstance(item, pcbnew.PCB_SHAPE) and 0 < pcbnew.ToMM(item.GetWidth()) < circuit.MIN_SILK_STROKE - 1e-6:
            bad(f"{ref}: a silkscreen line is {pcbnew.ToMM(item.GetWidth()):.2f} mm wide; the minimum is {circuit.MIN_SILK_STROKE}")

# ---------------------------------------------------------------- the factory's lists
fitted = {ref: p for ref, p in circuit.PARTS.items() if p["lcsc"]}
bom_path = os.path.join(HERE, "fab", "bom.csv")
placement_path = os.path.join(HERE, "fab", "placement.csv")
if os.path.exists(bom_path) and os.path.exists(placement_path):
    in_bom = {}
    with open(bom_path, newline="") as f:
        for row in csv.DictReader(f):
            for ref in row["Designator"].split(","):
                if ref in in_bom:
                    bad(f"{ref} is on two lines of fab/bom.csv")
                in_bom[ref] = row
    for ref in sorted(set(fitted) - set(in_bom)):
        bad(f"{ref} is fitted according to circuit.py but missing from fab/bom.csv")
    for ref in sorted(set(in_bom) - set(fitted)):
        bad(f"{ref} is in fab/bom.csv but circuit.py does not fit it")
    for ref in sorted(set(fitted) & set(in_bom)):
        row, want = in_bom[ref], fitted[ref]
        if row["LCSC Part #"] != want["lcsc"]:
            bad(f"{ref}: fab/bom.csv gives {row['LCSC Part #']}, circuit.py says {want['lcsc']}")
        if row["Comment"] != want["value"]:
            bad(f"{ref}: fab/bom.csv gives the value {row['Comment']!r}, circuit.py says {want['value']!r}")
        if row["Footprint"] != want["footprint"]:
            bad(f"{ref}: fab/bom.csv gives the footprint {row['Footprint']}, circuit.py says {want['footprint']}")
    with open(placement_path, newline="") as f:
        placed = [row["Designator"] for row in csv.DictReader(f)]
    if sorted(placed) != sorted(fitted):
        bad(f"fab/placement.csv and circuit.py disagree about which parts are fitted: "
            f"{sorted(set(placed) ^ set(fitted))}")
else:
    bad("fab/bom.csv or fab/placement.csv is missing")

if problems:
    print(f"check_netlist: {len(problems)} difference(s) between the board and circuit.py", file=sys.stderr)
    for message in problems:
        print("  " + message, file=sys.stderr)
    sys.exit(1)
pads = sum(len(p) for p in pads_on_net.values())
print(f"check_netlist: the board matches circuit.py: {len(on_board)} footprints ({len(fitted)} fitted), "
      f"{pads} pads on {len(pads_on_net)} nets, {texts} silkscreen labels, all at least {circuit.MIN_SILK_HEIGHT} mm high")
