#!/usr/bin/env python3
"""Read carrier.kicad_pcb and write board.scad, the measurements the case is built around.

Run with KiCad's own Python (it needs the pcbnew module); make_case.sh does that.
Nothing about the case is decided here. This file only reports where things are
on the board: its outline, the four M3 holes, the terminals, the on/off switch
and its light, the two plug-in boards, and a box for every fitted part with the height it stands above
the board. case.scad holds the design.

Coordinates in board.scad: x as on the board, y negated, so that the model seen
from above looks like the board in KiCad (top edge away from the viewer).
Millimetres throughout.
"""
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD_FILE = os.path.join(HERE, "..", "carrier.kicad_pcb")
OUT = os.path.join(HERE, "board.scad")
OX, OY = 100.0, 70.0                      # where make_board.py puts the board on the sheet

# Height of each kind of part above the board. The first pattern that matches
# the footprint's name wins; anything else is a small surface-mount part.
HEIGHTS = (
    (r"PinSocket_", 8.5),                 # the strips are 8.5 mm tall; what plugs into them is added in case.scad
    (r"TerminalBlock_", 8.8),             # KF350-3.5-2P
    (r"SW_XKB5858", 5.8),                 # the on/off switch
    (r"LED_0805", 1.0),
    (r"CP_Elec_5x5\.8", 6.0),             # 5.8 mm can
    (r"L_Sunlord_MWSA0603S", 3.2),
    (r"D_SMB", 2.6),
    (r"SOT-223", 1.9),
    (r"Fuse_1812", 2.0),
    (r"C_1206", 2.0),
    (r"R_2512", 1.0),
)
SMALL = 1.6
IGNORED = (r"MountingHole", r"TestPoint", r"NetTie", r"Fiducial")

# Adafruit's board file for the Feather STM32F405 Express (50.80 x 22.86 mm):
# the 16-pin row starts 6.35 mm from the USB end, the rows are 20.32 mm apart
# and 1.27 mm in from the long edges; the USB-C socket's axis is 11.557 mm from
# the 16-pin row's edge and its mouth stands 1.14 mm proud of the board's end.
FEATHER_L, FEATHER_W = 50.80, 22.86
FEATHER_FIRST_PIN = 6.35
FEATHER_USB_AXIS = 11.557
FEATHER_USB_PROUD = 1.14
# The ADC breakout (25.40 x 17.78 mm): header pins start 6.35 mm from its left
# edge, the rows are 2.54 mm in from the long edges.
ADC_L, ADC_W = 25.40, 17.78


def mm(v):
    return pcbnew.ToMM(v)


def main():
    board = pcbnew.LoadBoard(BOARD_FILE)
    edge = board.GetBoardEdgesBoundingBox()
    xs, ys = [], []
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            xs += [mm(d.GetStart().x) - OX, mm(d.GetEnd().x) - OX]
            ys += [mm(d.GetStart().y) - OY, mm(d.GetEnd().y) - OY]
    if not xs:
        sys.exit("no outline found on Edge.Cuts")
    bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    del edge

    fps = {f.GetReference(): f for f in board.GetFootprints()}

    def pads(ref):
        return [(mm(p.GetPosition().x) - OX, mm(p.GetPosition().y) - OY) for p in fps[ref].Pads()]

    def body(f):
        """The part's own outline: its pads and whatever is drawn on the fabrication layer."""
        boxes = [p.GetBoundingBox() for p in f.Pads()]
        boxes += [g.GetBoundingBox() for g in f.GraphicalItems()
                  if g.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab) and g.GetClass() == "PCB_SHAPE"]
        return (min(mm(b.GetX()) for b in boxes) - OX, min(mm(b.GetY()) for b in boxes) - OY,
                max(mm(b.GetRight()) for b in boxes) - OX, max(mm(b.GetBottom()) for b in boxes) - OY)

    holes, parts, pins, switch = [], [], [], None
    for ref in sorted(fps, key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))):
        f = fps[ref]
        name = str(f.GetFPID().GetLibItemName())
        if name.startswith("MountingHole") and "M3" in name:
            p = f.GetPosition()
            holes.append((ref, mm(p.x) - OX, mm(p.y) - OY))
        if any(re.search(pat, name) for pat in IGNORED):
            continue
        if f.IsFlipped():
            sys.exit(f"{ref} is on the back of the board; the case allows only for pins there")
        height = next((h for pat, h in HEIGHTS if re.search(pat, name)), SMALL)
        x0, y0, x1, y1 = body(f)
        if ref == "SW1":
            # XKB's drawing: pins 1 and 3 are 2.30 mm behind the body's front face and 3.05 mm either
            # side of the plunger's axis; the body is 5.8 mm wide and 5.1 mm deep, and the last two
            # pins come out 0.2 mm behind it. The plunger is not part of this box: it goes through the wall.
            pin = {p.GetNumber(): (mm(p.GetPosition().x) - OX, mm(p.GetPosition().y) - OY) for p in f.Pads()}
            sx, sy = pin["1"][0] + 2.30, (pin["1"][1] + pin["3"][1]) / 2
            if abs(pin["1"][0] - pin["3"][0]) > 0.01 or abs(abs(pin["1"][1] - pin["3"][1]) - 6.10) > 0.05 or pin["5"][0] > pin["1"][0]:
                sys.exit("SW1 is not lying with its plunger toward the right-hand edge")
            x0, y0, x1, y1 = sx - 6.2, sy - 2.9, sx, sy + 2.9
            switch = (sx, sy)
        parts.append((ref, x0, y0, x1, y1, height))
        through = [p for p in f.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
        if through:
            px = [mm(p.GetPosition().x) - OX for p in through]
            py = [mm(p.GetPosition().y) - OY for p in through]
            pins.append((ref, min(px) - 0.8, min(py) - 0.8, max(px) + 0.8, max(py) + 0.8))

    if len(holes) != 4:
        sys.exit(f"expected four M3 mounting holes, found {len(holes)}")

    def terminal(ref):
        """(position along the edge of each of its two wires, lowest first)."""
        return sorted(pads(ref))

    # Terminals along the top edge take their wires from beyond y = 0.
    top = [(ref, [p[0] for p in terminal(ref)]) for ref in ("J3", "J4", "J5")]
    for ref, _ in top:
        if abs(pads(ref)[0][1] - by0) > 8:
            sys.exit(f"{ref} is not at the top edge any more")
    if switch is None or abs(switch[0] - bx1) > 0.3:
        sys.exit("the on/off switch's front face is not at the right-hand edge")
    # The four lights, each named on the lid: the name is only right while this net is still on that light.
    lights = []
    for ref, name, pad, want in (("LED1", "POWER", "2", "LED_A"), ("LED2", "LINK", "1", "LINK_N"),
                                 ("LED3", "HEAT", "1", "HEAT_K"), ("LED4", "FAULT", "2", "FAULT_A")):
        got = {p.GetNumber(): p.GetNetname() for p in fps[ref].Pads()}.get(pad)
        if got != want:
            sys.exit(f"{ref} pad {pad} is on {got}, not {want}: the lid would name the wrong light {name}")
        at = fps[ref].GetPosition()
        at = (mm(at.x) - OX, mm(at.y) - OY)
        if bx1 - at[0] > 3.0:
            sys.exit(f"{ref} ({name}) is more than 3 mm in from the right-hand edge: it would not show through the wall")
        lights.append((name, at[0], at[1]))
    ys = sorted(y for _, _, y in lights)
    if min(b - a for a, b in zip(ys, ys[1:])) < 4.0:
        sys.exit("two lights are less than 4 mm apart: their holes in the wall would run together")
    if min(abs(y - switch[1]) for y in ys) < 4.2:
        sys.exit("a light is less than 4.2 mm from the switch's axis: its hole would run into the switch's slot")

    # The lid names each opening. Those names are only right while these nets
    # are still on these terminals, so check before writing anything.
    def nets(ref):
        return {p.GetNumber(): p.GetNetname() for p in fps[ref].Pads()}
    for ref, want in (("J3", "NTC0"), ("J4", "NTC1"), ("J5", "HEAT_P"), ("SW1", "SW_EN")):
        if nets(ref).get("1") != want:
            sys.exit(f"{ref} pin 1 is on {nets(ref).get('1')}, not {want}: the labels on the lid would be wrong")

    long_row, short_row = sorted(pads("J11")), sorted(pads("J10"))
    fx = long_row[0][0] - FEATHER_FIRST_PIN
    fy = short_row[0][1] - 1.27
    if abs((long_row[0][1] + 1.27) - (fy + FEATHER_W)) > 0.05:
        sys.exit("the Feather's two sockets are not 20.32 mm apart")
    analog, digital = sorted(pads("J1")), sorted(pads("J2"))
    ax, ay = analog[0][0] - 6.35, analog[0][1] - 2.54

    def n(v):
        return f"{v:.3f}".rstrip("0").rstrip(".")

    def flip(y0, y1):
        return -y1, -y0

    out = ["// Written by make_case.py from ../carrier.kicad_pcb. Do not edit: run make_case.sh again.",
           "// x as on the board, y negated (the top edge of the board is y = 0, the bottom edge y = -66).",
           ""]
    fy0, fy1 = flip(by0, by1)
    out.append(f"BOARD = [{n(bx0)}, {n(fy0)}, {n(bx1)}, {n(fy1)}];        // x0, y0, x1, y1")
    out.append("HOLES = [" + ", ".join(f"[{n(x)}, {n(-y)}]" for _, x, y in holes) + "];   // " + ", ".join(r for r, _, _ in holes))
    out.append("// Screw terminals on the top edge: the x of each one's two wires.")
    out.append("TOP_TERMINALS = [" + ", ".join(f"[{n(a)}, {n(b)}]" for _, (a, b) in top) + "];   // " + ", ".join(r for r, _ in top))
    out.append(f"SWITCH_Y = {n(-switch[1])};               // the on/off switch's plunger: its axis; the body's front face is at the right-hand edge")
    out.append("LIGHTS = [" + ", ".join(f'[{n(x)}, {n(-y)}, "{name}"]' for name, x, y in lights) + "];   // x, y, what the lid calls it")
    out.append(f"FEATHER = [{n(fx)}, {n(-(fy + FEATHER_W))}, {n(fx + FEATHER_L)}, {n(-fy)}];   // the Feather's outline")
    out.append(f"USB_Y = {n(-(fy + FEATHER_W - FEATHER_USB_AXIS))};                // the axis of the Feather's USB-C socket")
    out.append(f"USB_MOUTH_X = {n(fx - FEATHER_USB_PROUD)};           // where that socket's mouth is")
    out.append(f"ADC = [{n(ax)}, {n(-(ay + ADC_W))}, {n(ax + ADC_L)}, {n(-ay)}];   // the ADC breakout's outline")
    out.append("// Every fitted part: x0, y0, x1, y1, height above the board.")
    out.append("PARTS = [")
    for ref, x0, y0, x1, y1, h in parts:
        a, b = flip(y0, y1)
        out.append(f"  [{n(x0)}, {n(a)}, {n(x1)}, {n(b)}, {n(h)}],   // {ref}")
    out.append("];")
    out.append("// Where through-hole pins come out under the board: x0, y0, x1, y1.")
    out.append("PINS = [")
    for ref, x0, y0, x1, y1 in pins:
        a, b = flip(y0, y1)
        out.append(f"  [{n(x0)}, {n(a)}, {n(x1)}, {n(b)}],   // {ref}")
    out.append("];")
    with open(OUT, "w") as fh:
        fh.write("\n".join(out) + "\n")
    print(f"board.scad: board {n(bx1 - bx0)} x {n(by1 - by0)} mm, {len(parts)} parts, {len(holes)} holes")


main()
