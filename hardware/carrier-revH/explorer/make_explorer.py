"""Make board_explorer.html: the board as a model that can be turned round in
a web browser, with a card for every part (what it is, what it does on this
board) and for every connection, and the connection's tracks and pins lit up
to follow it.

Everything in the page is read from ../carrier.kicad_pcb at the moment this is
run, so it shows the board as it would be made. The words come from
explain.py. The page is one file with nothing to download: the drawing
library (three.js, MIT licence) is copied into it from vendor/.

Run with KiCad's Python:
    <kicad python> explorer/make_explorer.py
"""
import base64
import gzip
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pcbnew

SHARED = os.path.dirname(os.path.abspath(__file__))              # this folder: the page, the words, vendor/
HERE = os.path.dirname(SHARED)                                   # the board's folder
sys.path[:0] = [SHARED, HERE]
import circuit
import explain
import part_shapes

SOCKET_H = 8.5                                                   # the socket strips the two plug-in boards stand on
board = pcbnew.LoadBoard(os.path.join(HERE, "carrier.kicad_pcb"))
M = pcbnew.ToMM
edge = board.GetBoardEdgesBoundingBox()
OX, OY = M(edge.Centre().x), M(edge.Centre().y)
THICK = 1.6


def xy(p):
    return round(M(p.x) - OX, 3), round(M(p.y) - OY, 3)


# ---------------------------------------------------------------- every part and connection must have its words
missing = sorted(set(circuit.PARTS) - set(explain.PARTS))
nets_used = sorted({net for p in circuit.PARTS.values() for net in p["pads"].values() if net})
missing_nets = sorted(set(nets_used) - set(explain.NETS))
if missing or missing_nets:
    sys.exit(f"explain.py has no note for parts {missing} or connections {missing_nets}")

# ---------------------------------------------------------------- the outline, as one loop of corners
segments = []
for d in board.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts and isinstance(d, pcbnew.PCB_SHAPE):
        segments.append((xy(d.GetStart()), xy(d.GetEnd())))
loop = [segments[0][0], segments[0][1]]
rest = segments[1:]
while rest:
    for seg in rest:
        if seg[0] == loop[-1]:
            loop.append(seg[1])
        elif seg[1] == loop[-1]:
            loop.append(seg[0])
        else:
            continue
        rest.remove(seg)
        break
    else:
        sys.exit("the board outline is not one closed loop")
outline = loop[:-1]

# ---------------------------------------------------------------- parts
parts, holes = [], []
for fp in board.GetFootprints():
    ref = fp.GetReference()
    x, y = xy(fp.GetPosition())
    pads = []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        px, py = xy(p.GetPosition())
        kind = {pcbnew.PAD_ATTRIB_PTH: "th", pcbnew.PAD_ATTRIB_NPTH: "hole"}.get(p.GetAttribute(), "smd")
        if kind == "smd" and not p.IsOnLayer(pcbnew.F_Cu):
            continue                                   # a paste-only opening
        pads.append({"n": p.GetNumber(), "net": p.GetNetname(), "x": px, "y": py,
                     "w": round(M(bb.GetWidth()), 3), "h": round(M(bb.GetHeight()), 3), "k": kind,
                     "d": round(M(p.GetDrillSize().x), 2)})
    if ref.startswith("H"):
        holes.append([x, y, max([p["d"] for p in pads] or [3.2]) / 2])
    # What stands on the board for this part: a list of solids in the part's own frame (see
    # part_shapes.py), which the page turns by the part's angle.
    turn = fp.GetOrientationDegrees()
    th = math.radians(turn)
    own = [(p["n"], round((p["x"] - x) * math.cos(th) - (p["y"] - y) * math.sin(th), 3),
            round((p["x"] - x) * math.sin(th) + (p["y"] - y) * math.cos(th), 3)) for p in pads]
    shapes = part_shapes.shapes_for(ref, circuit.PARTS[ref]["footprint"], circuit.PARTS[ref]["value"] or "", own)
    shapes = [[round(v, 3) if isinstance(v, float) else v for v in sh] for sh in shapes]
    name, what, does = explain.PARTS[ref]
    parts.append({"ref": ref, "value": circuit.PARTS[ref]["value"] or "", "x": x, "y": y, "pads": pads,
                  "rot": turn, "shapes": shapes, "top": part_shapes.top_of(shapes),
                  "name": name, "what": what, "does": does,
                  "fitted": circuit.PARTS[ref]["lcsc"] is not None, "lcsc": circuit.PARTS[ref]["lcsc"] or ""})
parts.sort(key=lambda p: (p["ref"].rstrip("0123456789"), int("".join(ch for ch in p["ref"] if ch.isdigit()) or 0)))

# ---------------------------------------------------------------- copper
tracks, vias = [], []
for t in board.GetTracks():
    if t.GetClass() == "PCB_VIA":
        vx, vy = xy(t.GetPosition())
        vias.append([t.GetNetname(), vx, vy])
    elif t.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu):
        (x1, y1), (x2, y2) = xy(t.GetStart()), xy(t.GetEnd())
        tracks.append([t.GetNetname(), 0 if t.GetLayer() == pcbnew.F_Cu else 1, x1, y1, x2, y2, round(M(t.GetWidth()), 2)])

nets = {}
for name in nets_used:
    label, note = explain.NETS[name]
    mine = [t for t in tracks if t[0] == name]
    nets[name] = {"label": label, "note": note, "plane": name in ("GND", "PGND"),
                  "mm": round(sum(math.hypot(t[4] - t[2], t[5] - t[3]) for t in mine), 1),
                  "front": any(t[1] == 0 for t in mine), "back": any(t[1] == 1 for t in mine),
                  "vias": sum(1 for v in vias if v[0] == name)}

# ---------------------------------------------------------------- the two plug-in boards, as outlines
by_ref = {p["ref"]: p for p in parts}


def pad_at(ref, number):
    return next(p for p in by_ref[ref]["pads"] if p["n"] == str(number))


a, b, s1 = pad_at("J11", 1), pad_at("J11", 16), pad_at("J10", 1)
ux, uy = (b["x"] - a["x"]) / 38.1, (b["y"] - a["y"]) / 38.1          # along the Feather, away from its USB end
wx_, wy_ = s1["x"] - a["x"] - ux * 10.16, s1["y"] - a["y"] - uy * 10.16
wn = math.hypot(wx_, wy_)
wx_, wy_ = wx_ / wn, wy_ / wn                                         # across it, from the long row to the short

# The Feather STM32F405 Express, in its own frame: x along it from the middle of its USB end, y
# across it (the long row of pins at +10.16), z up from this board. The parts on it are placed
# from Adafruit's board file, so they are where they really are; their heights are approximate.
from part_shapes import bx, rb, cyl, shell, PLASTIC, GLOSS, TIN, GOLD, CERAMIC, TINC, GOLDC, STEELC, HOUSING, EPOXY
FZ = SOCKET_H + 2.5                                         # its underside: the sockets, and its own header plastic (2.5)
feather = [rb(0, -11.43, 50.8, 11.43, FZ, 1.6, 0x16181d, PLASTIC, 2.5)]
for row_y, first, count in ((10.16, 6.35, 16), (-10.16, 16.51, 12)):
    feather.append(bx(first - 1.27, row_y - 1.27, first + (count - 1) * 2.54 + 1.27, row_y + 1.27, SOCKET_H, 2.5, HOUSING))
    for k in range(count):
        px = first + k * 2.54
        feather.append(bx(px - 0.32, row_y - 0.32, px + 0.32, row_y + 0.32, 1.2, FZ + 1.6 + 0.5 - 1.2, GOLDC, GOLD))
        feather.append(cyl(px, row_y, FZ + 1.6, 0.5, 0.75, TINC, TIN, 0.4))
top = FZ + 1.6
feather += [shell("x", -1.14, 6.2, -0.13, top + 1.63, 8.94, 3.26, 0.3, STEELC, TIN),             # its USB-C socket
            bx(0.2, -3.48, 5.4, 3.22, top + 1.28, 0.7, 0x101012),
            bx(6.9, -10.87, 14.9, -3.37, top, 5.5, 0xe4e0d2),                                    # the battery socket
            bx(8.2, 3.5, 12.9, 6.3, top, 1.4, STEELC, TIN), cyl(10.54, 4.89, top + 1.4, 0.5, 0.8, 0x101012, PLASTIC),   # reset button
            bx(15.2, 3.95, 18.7, 7.45, top, 1.0, 0xf2f2ee, CERAMIC),                             # its coloured light
            bx(28.4, -4.75, 38.4, 5.25, top, 1.4, 0x1c1c1f, GLOSS),                              # the STM32F405 processor
            bx(43.9, -6.0, 48.9, -0.9, top, 1.5, 0x1c1c1f, GLOSS),                               # its flash memory
            bx(45.4, 0.05, 50.6, 6.05, top, 2.9, 0x26262a),                                      # the QT socket
            bx(27.5, -11.3, 42.5, -2.0, FZ - 1.9, 1.9, STEELC, TIN)]                             # the card socket, underneath
feather_at = (a["x"] - ux * 6.35 + wx_ * 10.16, a["y"] - uy * 6.35 + wy_ * 10.16)                # the middle of its USB end
feather_turn = math.degrees(math.atan2(-uy, ux))
if abs(-uy * wx_ + ux * wy_ + 1) > 0.01:                    # the short row must be on the -y side of that frame
    sys.exit("the Feather's two rows are not where make_explorer.py expects them")

# The ADS122C04 breakout (25.40 x 17.78 mm), in its own frame: x along its analog row from its
# corner, y across it toward its power row. Its two rows of six pins start 6.35 mm along, and sit
# 2.54 mm in from each long edge.
a1, a6 = pad_at("J1", 1), pad_at("J1", 6)
if abs(a6["x"] - a1["x"] - 12.7) > 0.02 or abs(a6["y"] - a1["y"]) > 0.02 or abs(pad_at("J2", 1)["y"] - a1["y"] - 12.7) > 0.02:
    sys.exit("the ADC breakout's two sockets are not where make_explorer.py expects them")
adc = [rb(0, 0, 25.4, 17.78, FZ, 1.6, 0x16181d, PLASTIC, 2.0)]
for row_y in (2.54, 15.24):
    adc.append(bx(6.35 - 1.27, row_y - 1.27, 19.05 + 1.27, row_y + 1.27, SOCKET_H, 2.5, HOUSING))
    for k in range(6):
        px = 6.35 + k * 2.54
        adc.append(bx(px - 0.32, row_y - 0.32, px + 0.32, row_y + 0.32, 1.2, FZ + 1.6 + 0.5 - 1.2, GOLDC, GOLD))
        adc.append(cyl(px, row_y, FZ + 1.6, 0.5, 0.75, TINC, TIN, 0.4))
adc += [bx(10.2, 6.7, 15.2, 11.1, top, 1.0, EPOXY, GLOSS),                                       # the ADS122C04 itself
        bx(0.3, 5.9, 4.7, 11.9, top, 2.9, 0x26262a), bx(20.7, 5.9, 25.1, 11.9, top, 2.9, 0x26262a)]   # its two QT sockets


def rounded(shapes):
    return [[round(v, 3) if isinstance(v, float) else v for v in sh] for sh in shapes]


neighbours = {
    "feather": {"x": round(feather_at[0], 3), "y": round(feather_at[1], 3), "rot": round(feather_turn, 2), "slabs": 1,
                "shapes": rounded(feather), "name": explain.NEIGHBOURS["feather"][0],
                "what": explain.NEIGHBOURS["feather"][1], "does": explain.NEIGHBOURS["feather"][2]},
    "adc": {"x": round(a1["x"] - 6.35, 3), "y": round(a1["y"] - 2.54, 3), "rot": 0, "slabs": 1, "shapes": rounded(adc),
            "name": explain.NEIGHBOURS["adc"][0], "what": explain.NEIGHBOURS["adc"][1], "does": explain.NEIGHBOURS["adc"][2]},
}

# ---------------------------------------------------------------- the lettering printed on the board
# KiCad draws each side's silkscreen as a picture cropped to the board, and the page lays it on
# the board's face. Without kicad-cli the page is made without it.
def silkscreen(layer):
    app = sys.executable.split("/Contents/")[0]
    cli = os.path.join(app, "Contents", "MacOS", "kicad-cli") if app.endswith(".app") else shutil.which("kicad-cli")
    if not cli or not os.path.exists(cli):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "silk.svg")
        done = subprocess.run([cli, "pcb", "export", "svg", "--layers", layer, "--exclude-drawing-sheet", "--page-size-mode", "2",
                               "--black-and-white", "--mode-single", "-o", out, os.path.join(HERE, "carrier.kicad_pcb")],
                              capture_output=True, text=True)
        if done.returncode or not os.path.exists(out):
            return None
        svg = open(out).read()
    size = re.search(r'width="([\d.]+)mm" height="([\d.]+)mm"', svg)
    if not size:
        return None
    w, h = float(size.group(1)), float(size.group(2))
    svg = svg[svg.index("<svg"):].replace(size.group(0), f'width="{round(w * 24)}" height="{round(h * 24)}"', 1)
    return {"w": w, "h": h, "svg": re.sub(r">\s+<", "><", svg)}


silk = {"front": silkscreen("F.SilkS"), "back": silkscreen("B.SilkS")}

data = {"title": "AutoOPTICS carrier, revision H", "outline": outline, "holes": holes, "thick": THICK, "parts": parts,
        "tracks": tracks, "vias": vias, "nets": nets, "neighbours": neighbours, "silk": silk, "socket_h": SOCKET_H,
        "feather_pins": {"J10": list(circuit.FEATHER_SHORT), "J11": list(circuit.FEATHER_LONG)},
        "adc_pins": {"J1": ["Ref+", "A0", "A1", "A2", "A3", "Ref-"], "J2": ["VIN", "GND", "SCL", "SDA", "DRDY", "RESET"]}}

page = open(os.path.join(SHARED, "explorer_page.html")).read()
three = open(os.path.join(SHARED, "vendor", "three.min.js")).read()
page = page.replace("/*__THREE_GZ__*/", base64.b64encode(gzip.compress(three.encode(), 9, mtime=0)).decode()).replace("/*__DATA__*/", json.dumps(data, separators=(",", ":")))
out = os.path.join(HERE, "board_explorer.html")
with open(out, "w") as f:
    f.write(page)
print(f"board_explorer.html: {len(parts)} parts, {len(nets)} connections, {len(tracks)} pieces of track, "
      f"{len(vias)} vias; {os.path.getsize(out) // 1024} KB")
