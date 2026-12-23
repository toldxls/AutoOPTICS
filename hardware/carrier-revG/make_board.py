"""Generate the AutoOPTICS carrier board, revision G (carrier.kicad_pcb).

The board is described in code: every part position, net and track is written
out below, so the layout can be reviewed and changed as text. It is run with
KiCad's own Python and then checked:

    KICAD=~/Applications/KiCad/KiCad.app/Contents
    $KICAD/Frameworks/Python.framework/Versions/Current/bin/python3 make_board.py
    $KICAD/MacOS/kicad-cli pcb drc carrier.kicad_pcb

or simply ./make_fab.sh, which finds KiCad, runs this, checks the result
against circuit.py and writes the manufacturing files.

Coordinates are millimetres, y downwards, measured from the top-left corner the
board had up to revision C, so the left-hand edge is at x = 3 as on revisions
D to F. Revision G keeps the sensing corner, the ADC breakout's sockets and the
Feather's sockets where revision F has them, takes the MOSFET driver breakout
off, and puts the heater's own supply on the board: a barrel jack, a step-down
converter to a 1.8 V rail, and a linear current stage set by the Feather's
DAC, with a latch that four comparators can trip. The board is 10 mm wider,
83 x 66 mm, and ends at x = 86.

The circuit is written down a second time, independently, in circuit.py;
check_netlist.py reads the generated board back and compares the two pad by
pad.
"""
import math
import os
import sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
REV = "G"


def find_footprints():
    candidates = [os.environ.get("KICAD_FOOTPRINTS", ""),
                  os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"),
                  "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints",
                  "/usr/share/kicad/footprints"]
    for path in candidates:
        if path and os.path.isdir(os.path.join(path, "Resistor_SMD.pretty")):
            return path
    sys.exit("KiCad footprint library not found; set KICAD_FOOTPRINTS to the folder holding the .pretty libraries")


FPLIB = find_footprints()
OX, OY = 100.0, 70.0          # where the board sits on the KiCad sheet
W, H = 86.0, 66.0             # right-hand and bottom edges
XL = 3.0                      # left-hand edge: the board is W - XL = 83 mm wide

F, B = pcbnew.F_Cu, pcbnew.B_Cu
SIG, KELVIN, PWR = 0.25, 0.2, 1.5     # track widths: signal, sense line, heater current
MIN_TEXT = 1.0                        # smallest silkscreen letter height, mm
MIN_STROKE = 0.15                     # thinnest silkscreen line

# Nets on which a solder bridge to a neighbour would defeat a protection: the
# pass transistor's drain and gate, and the supply before and after the
# reverse-polarity switch and the fuse. Their copper keeps 0.5 mm from every
# other net. The one exception is at U2's own pins, where the package's 0.5 mm
# pitch sets the gap (see the rule area drawn round U2).
PROTECTED = ("DRAIN", "GATE", "VIN_RAW", "VIN_P", "VIN_F")
PROTECT_CLEARANCE = 0.5


def mm(v):
    return pcbnew.FromMM(float(v))


def P(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


board = pcbnew.BOARD()
nets = {}
rules = board.GetDesignSettings()
rules.m_MinClearance = mm(0.15)
rules.m_TrackMinWidth = mm(0.2)
rules.m_ViasMinSize = mm(0.6)
rules.m_MinThroughDrill = mm(0.3)
rules.m_CopperEdgeClearance = mm(0.4)
default_class = rules.m_NetSettings.GetDefaultNetclass()
default_class.SetClearance(mm(0.15))
default_class.SetTrackWidth(mm(SIG))
default_class.SetViaDiameter(mm(0.6))
default_class.SetViaDrill(mm(0.3))


def net(name):
    if name not in nets:
        item = pcbnew.NETINFO_ITEM(board, name)
        board.Add(item)
        nets[name] = item
    return nets[name]


PARTS = {}      # reference -> (value, footprint, part description, function, board-house number)
HOLES = []      # (reference, x, y, keep-out radius) for every mounting hole


def add(fp, ref, value, x, y, rot, pads, part, function, lcsc):
    """Put a footprint on the board. pads maps pad number -> net name."""
    fp.SetReference(ref)
    fp.SetValue(function or value)
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    fp.Reference().SetVisible(False)      # labels are placed by hand in the silkscreen section
    if not fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE:
        fp.Value().SetVisible(False)      # the fabrication drawing shows each small part's reference, not its job
    if part is None:
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    else:
        PARTS[ref] = (value, fp.GetFPID().GetLibItemName().wx_str(), part, function, lcsc)
    board.Add(fp)
    for number, netname in (pads or {}).items():
        found = [p for p in fp.Pads() if p.GetNumber() == str(number)]
        if not found:
            sys.exit(f"{ref}: no pad {number}")
        for pad in found:                 # a SOT-223's pin 2 and its tab share a number
            pad.SetNet(net(netname))
    return fp


def load(lib, name):
    fp = pcbnew.FootprintLoad(os.path.join(FPLIB, lib + ".pretty"), name)
    if fp is None:
        sys.exit(f"footprint not found: {lib}:{name}")
    return fp


def place(lib, name, ref, value, x, y, rot=0, pads=None, part=None, function="", lcsc=""):
    """Add a library footprint. part=None means nothing is fitted there.

    value says what the part is (it goes in the parts list); function says what
    it is for on this board (it is what the fabrication drawing shows)."""
    return add(load(lib, name), ref, value, x, y, rot, pads, part, function, lcsc)


def pad_xy(fp, number):
    """Pad centre in board millimetres (the first pad carrying that number)."""
    pos = fp.FindPadByNumber(str(number)).GetPosition()
    return pcbnew.ToMM(pos.x) - OX, pcbnew.ToMM(pos.y) - OY


def expect(fp, number, x, y):
    """Stop if a pad did not land where the routing below assumes it is."""
    hits = [p for p in fp.Pads() if p.GetNumber() == str(number)]
    got = [(pcbnew.ToMM(p.GetPosition().x) - OX, pcbnew.ToMM(p.GetPosition().y) - OY) for p in hits]
    if not any(abs(g[0] - x) < 0.03 and abs(g[1] - y) < 0.03 for g in got):
        sys.exit(f"{fp.GetReference()} pad {number} is at {got}, expected ({x:.3f}, {y:.3f})")
    return x, y


def track(netname, points, width=SIG, layer=F):
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(x1, y1))
        t.SetEnd(P(x2, y2))
        t.SetWidth(mm(width))
        t.SetLayer(layer)
        t.SetNet(net(netname))
        board.Add(t)


def via(netname, x, y, size=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(P(x, y))
    v.SetDrill(mm(drill))
    v.SetWidth(pcbnew.F_Cu, mm(size))
    v.SetLayerPair(F, B)
    v.SetNet(net(netname))
    board.Add(v)


def to_plane(netname, start, end, width=SIG):
    """A short track from a pad to a via into that net's pour on the back."""
    track(netname, [start, end], width)
    via(netname, *end)


def hop(netname, points, width=SIG):
    """A run on the back of the board between two vias: how one track gets past another."""
    via(netname, *points[0])
    track(netname, points, width, B)
    via(netname, *points[-1])


def zone_poly(netname, layer, points, clearance=0.3, connect=pcbnew.ZONE_CONNECTION_THERMAL):
    """A copper pour with any outline, given as its corner points."""
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net(netname))
    outline = z.Outline()
    outline.NewOutline()
    for x, y in points:
        outline.Append(mm(OX + x), mm(OY + y))
    z.SetMinThickness(mm(0.25))
    z.SetLocalClearance(mm(clearance))
    z.SetPadConnection(connect)
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.5))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)
    return z


def line(layer, x1, y1, x2, y2, width=MIN_STROKE):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(x1, y1))
    s.SetEnd(P(x2, y2))
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    board.Add(s)


def box(layer, x1, y1, x2, y2, width=MIN_STROKE):
    for a, b in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
        line(layer, a[0], a[1], b[0], b[1], width)


def keepout(x, y, radius, fills_only=False):
    """No tracks, vias or copper pour within radius of a mounting hole, on either
    side, so a screw head, nut or metal standoff cannot touch copper."""
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    layers = pcbnew.LSET()
    layers.AddLayer(F)
    layers.AddLayer(B)
    z.SetLayerSet(layers)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowTracks(not fills_only)
    z.SetDoNotAllowVias(not fills_only)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    outline = z.Outline()
    outline.NewOutline()
    sides = 48
    r = radius / math.cos(math.pi / sides)          # so the flats of the polygon, not its corners, sit at the radius
    for i in range(sides):
        a = 2 * math.pi * i / sides
        outline.Append(mm(OX + x + r * math.cos(a)), mm(OY + y + r * math.sin(a)))
    board.Add(z)


def named_area(name, x1, y1, x2, y2):
    """A rule area that forbids nothing. The design rules in carrier.kicad_dru
    refer to it by name."""
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetZoneName(name)
    layers = pcbnew.LSET()
    layers.AddLayer(F)
    z.SetLayerSet(layers)
    for setter in (z.SetDoNotAllowZoneFills, z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowFootprints):
        setter(False)
    outline = z.Outline()
    outline.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        outline.Append(mm(OX + x), mm(OY + y))
    board.Add(z)


def hole(ref, x, y, m3=False, spacer=None, clear=None):
    """A mounting hole with its copper keep-out. spacer is the widest spacer
    that fits there, where a neighbouring part limits it: the footprint's
    outline, which otherwise allows for a full-size screw head, is drawn at
    that size so the design-rule check tests the real limit."""
    fp = place("MountingHole", "MountingHole_3.2mm_M3" if m3 else "MountingHole_2.7mm_M2.5", ref, "M3" if m3 else "M2.5", x, y)
    if spacer:
        for item in fp.GraphicalItems():
            if item.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd) and item.GetShape() == pcbnew.SHAPE_T_CIRCLE:
                c = item.GetCenter()
                item.SetEnd(pcbnew.VECTOR2I(c.x + mm(spacer / 2), c.y))
    radius = 3.5 if m3 else 3.0
    keepout(x, y, radius)
    if clear:                             # a wider ring that only copper pours must stay out of
        keepout(x, y, clear, fills_only=True)
    HOLES.append((ref, x, y, radius))


def text(s, x, y, size=MIN_TEXT, layer=pcbnew.F_SilkS, rot=0, bold=False):
    if layer in (pcbnew.F_SilkS, pcbnew.B_SilkS) and size < MIN_TEXT:
        sys.exit(f'silkscreen text "{s}" is {size} mm high; the smallest allowed is {MIN_TEXT}')
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(P(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(max(MIN_STROKE, size * (0.2 if bold else 0.15))))
    t.SetTextAngleDegrees(rot)
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    board.Add(t)


# ---------------------------------------------------------------- parts used more than once
R0603 = ("Resistor_SMD", "R_0603_1608Metric")
C0603 = ("Capacitor_SMD", "C_0603_1608Metric")
C0805 = ("Capacitor_SMD", "C_0805_2012Metric")
C1206 = ("Capacitor_SMD", "C_1206_3216Metric")
SOT23 = ("Package_TO_SOT_SMD", "SOT-23")
MSOP8 = ("Package_SO", "MSOP-8_3x3mm_P0.65mm")
TESTPAD = ("TestPoint", "TestPoint_Pad_D1.5mm")


def uniroyal(code, text_value):
    return f"Uniroyal 0603WAF{code}T5E ({text_value}, 1 %, 0603)"


# name used below -> (value on the parts list, manufacturer's part, board-house number)
RES = {
    "100R": ("100R", uniroyal("1000", "100 ohm"), "C22775"),
    "1k": ("1k", uniroyal("1001", "1 k"), "C21190"),
    "2k8": ("2.80k", uniroyal("2801", "2.80 k"), "C22947"),
    "2k2": ("2.2k", uniroyal("2201", "2.2 k"), "C4190"),
    "4k7": ("4.7k", uniroyal("4701", "4.7 k"), "C23162"),
    "22k": ("22k", uniroyal("2202", "22 k"), "C31850"),
    "47k": ("47k", uniroyal("4702", "47 k"), "C25819"),
    "10k": ("10k", uniroyal("1002", "10 k"), "C25804"),
    "20k": ("20.0k", uniroyal("2002", "20.0 k"), "C4184"),
    "24k9": ("24.9k", uniroyal("2492", "24.9 k"), "C25962"),
    "30k1": ("30.1k", uniroyal("3012", "30.1 k"), "C23000"),
    "33k2": ("33.2k", uniroyal("3322", "33.2 k"), "C23003"),
    "34k8": ("34.8k", uniroyal("3482", "34.8 k"), "C23141"),
    "43k2": ("43.2k", uniroyal("4322", "43.2 k"), "C23053"),
    "100k": ("100k", uniroyal("1003", "100 k"), "C25803"),
    "4M7": ("4.7M", uniroyal("4704", "4.7 M"), "C23163"),
    "100k 0.1%": ("100k 0.1%", "RESI PTFR0603B100KN9 (100 k, 0.1 %, 10 ppm/C thin film, 0603)", "C394537"),
    "6k19 0.1%": ("6.19k 0.1%", "Yageo RT0603BRD076K19L (6.19 k, 0.1 %, 25 ppm/C thin film, 0603)", "C861530"),
}
CAP = {
    "100nF": ("100nF", "Yageo CC0603KRX7R9BB104 (100 nF, X7R, 50 V, 0603)", "C14663"),
    "10nF C0G": ("10nF C0G", "Murata GCM1885C1H103GA16D (10 nF, C0G, 50 V, 2 %, 0603)", "C20042067"),
    "10nF": ("10nF", "Fenghua 0603B103K500NT (10 nF, X7R, 50 V, 0603)", "C57112"),
}
TEN_UF = ("10uF", "Murata GRM21BZ71E106KE15L (10 uF, X7R, 25 V, 0805)", "C237493")
SCHOTTKY = ("BAT54A", "Nexperia BAT54A,215 (two Schottky diodes, common anode, 30 V, SOT-23)", "C130910")
COMPARATOR = ("TLV9032", "Texas Instruments TLV9032DGKR (two push-pull comparators, VSSOP-8)", "C3658717")


def res(kind, ref, x, y, rot, pads, function=""):
    value, part, lcsc = RES[kind]
    return place(*R0603, ref, value, x, y, rot, pads, part=part, function=function, lcsc=lcsc)


def cap(kind, ref, x, y, rot, pads, function=""):
    value, part, lcsc = CAP[kind]
    return place(*C0603, ref, value, x, y, rot, pads, part=part, function=function, lcsc=lcsc)


def testpad(ref, netname, x, y):
    return place(*TESTPAD, ref, netname, x, y, 0, {1: netname})


# ---------------------------------------------------------------- outline and holes
box(pcbnew.Edge_Cuts, XL, 0, W, H, 0.1)
# Four M3 holes for the carrier's own feet. The two on the left are where
# revision F has them. The top right one sits in the corner beside the pass
# transistor's copper, which is the drain and not a ground: that copper stays
# 5 mm from the hole's centre, so a washer or a hexagonal standoff there
# touches bare board only. The bottom right one is on the right-hand edge just
# below the barrel jack, where a plug is pushed in; the corner below it holds
# the input's bulk capacitor.
H2_XY, H4_XY = (W - 4, 4), (W - 3.5, 56.2)
HOLE_CLEAR = 5.0
for i, (x, y) in enumerate(((XL + 3.6, 4), H2_XY, (XL + 3.5, H - 3.3), H4_XY), 1):
    hole(f"H{i}", x, y, m3=True, clear=HOLE_CLEAR if (x, y) == H2_XY else None)

# ---------------------------------------------------------------- ADC breakout, on two sockets (as revision F)
# Breakout corner at (AX, AY). Its analog header is the row nearer the top edge.
AX, AY = 12.0, 14.0
ANALOG_Y, DIGITAL_Y = AY + 2.54, AY + 15.24
COL = [AX + 6.35 + 2.54 * i for i in range(6)]
X_REFP, X_A0, X_A1, X_A2, X_A3, X_REFN = COL
X_3V3, X_GND, X_SCL, X_SDA, X_DRDY, X_RST = COL

SOCKET6 = "BOOMELE 2.54-1*6P (1x6 socket strip, 2.54 mm pitch, 8.5 mm tall, through-hole)"
J1 = place("Connector_PinSocket_2.54mm", "PinSocket_1x06_P2.54mm_Vertical", "J1", "Socket 1x6", COL[0], ANALOG_Y, 90,
           part=SOCKET6, function="ADC analog", lcsc="C40877")
J2 = place("Connector_PinSocket_2.54mm", "PinSocket_1x06_P2.54mm_Vertical", "J2", "Socket 1x6", COL[0], DIGITAL_Y, 90,
           part=SOCKET6, function="ADC power/I2C", lcsc="C40877")


# The two sockets' own printed outlines are left off: the breakout's outline
# is drawn in the silkscreen section, and the pin names need the room.
for socket in (J1, J2):
    for item in socket.GraphicalItems():
        if item.GetLayer() == pcbnew.F_SilkS:
            item.SetLayer(pcbnew.Dwgs_User)


def assign_by_position(fp, wanted):
    """Give each pad the net listed for the x position it actually landed on."""
    for pad in fp.Pads():
        x = pcbnew.ToMM(pad.GetPosition().x) - OX
        match = [name for px, name in wanted if abs(px - x) < 0.05]
        if len(match) != 1:
            sys.exit(f"{fp.GetReference()}: pad at x={x:.2f} matches {match}")
        if match[0]:
            pad.SetNet(net(match[0]))


# Ref- and the sense input A3 each reach the sensors' ground (SGND) through
# 1 kohm, never directly. If the breakout is ever plugged in turned end for
# end, the Ref- contact receives its 3.3 V supply pin; through 1 kohm that is
# 3 mA and harmless, where a direct connection would put 3.3 V on the ground
# plane. In normal use these inputs draw a few nanoamps, so each resistor
# shifts its pin by microvolts.
assign_by_position(J1, [(X_REFP, "REFP"), (X_A0, "A0"), (X_A1, "A1"), (X_A2, "A2"), (X_A3, "A3"), (X_REFN, "REFN")])
assign_by_position(J2, [(X_3V3, "3V3"), (X_GND, "GND"), (X_SCL, "SCL"), (X_SDA, "SDA"), (X_DRDY, ""), (X_RST, "")])

# ---------------------------------------------------------------- NTC terminals, top edge, wire entry upward (as revision F)
# Each sensor has two wires. One goes to its input node (NTC0, NTC1). The other
# goes to SGND, the sensors' own ground, which is separate copper from the
# ground plane and meets it at one point only (NT2, just below J4).
# The terminal fitted is a Cixi Kefa KF350-3.5-2P, which the board house
# stocks. The footprint is KiCad's for the Phoenix part the board was first
# drawn around, and is kept because the KF350 drops into it: same 3.50 mm
# pitch, 0.8 mm pins in these 1.2 mm holes, and a body 7.0 mm long and 6.9 mm
# deep against the footprint's 7.1 x 7.7 mm outline. Being near-symmetrical it
# can be fitted facing either way, which is why each terminal has an arrow on
# the silkscreen.
TERM2 = ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal")
T2 = "Cixi Kefa KF350-3.5-2P (2-way screw terminal, 3.5 mm pitch, 24 to 18 AWG, through-hole)"
T2_LCSC = "C474892"
TV = "Screw terminal 2-way"
TY = 5.2
J3 = place(*TERM2, "J3", TV, 16.0, TY, 180, {1: "NTC0", 2: "SGND"}, part=T2, function="NTC block", lcsc=T2_LCSC)
J4 = place(*TERM2, "J4", TV, 25.0, TY, 180, {1: "NTC1", 2: "SGND"}, part=T2, function="NTC oil", lcsc=T2_LCSC)

# ---------------------------------------------------------------- sensing network (as revision F, pad for pad)
#
#   Ref+ --+--[100k R2]-- NTC0 --[1k R9 ]-- A0 pin --+
#          |               |                          [10n C2]
#          |             sensor                       |
#          +--[100k R3]-- NTC1 --[1k R10]-- A1 pin --[10n C3]--+-- A3 pin --[1k R11]-- SGND
#          |               |                                                             |
#          |             sensor                               Ref- pin --[1k R8]--------+
#          +--[100n C6]-- Ref- pin                      both sensor returns ------------+
#                                                       SGND --(NT2)-- ground plane
#
#  * A3 is the sense input. The firmware can read A0 - A3 and A1 - A3, so any
#    voltage between the sensors' ground and the converter's own ground drops
#    out of the result. Ref- follows the same node.
#  * Only the sensors' excitation current and, on this revision, the current
#    in the two trip thresholds' dividers flow in SGND, and they leave through
#    NT2. Nothing else may connect SGND to ground: no vias.
#  * R9, R10 and R11 stand between the outside world and the converter's pins.
#    C2 and C3 sit on the converter's side of them, straight across the two
#    inputs being measured. They are C0G.
BUS_Y = 23.1                                      # the Ref+ node runs along here, under the breakout
RS_Y = 13.1                                       # the row of upright resistors just above the socket
CAP_Y = 20.35                                     # the row of upright capacitors just below it
GAP_X = (X_A3 + X_REFN) / 2                       # Ref+ comes up between the A3 and Ref- pins


def upright(kind, name, ref, x, y, top, bottom):
    """An 0603 standing on a socket column; returns its (top, bottom) pad centres."""
    fp = (res if kind == "R" else cap)(name, ref, x, y, 90, {2: top, 1: bottom})
    t, b = pad_xy(fp, 2), pad_xy(fp, 1)
    assert t[1] < b[1], f"{ref} is upside down"
    return t, b


# series resistors and the upper ends, above the row
r9t, r9b = upright("R", "1k", "R9", X_A0, RS_Y, "NTC0", "A0")
r10t, r10b = upright("R", "1k", "R10", X_A1, RS_Y, "NTC1", "A1")
r3t, r3b = upright("R", "100k 0.1%", "R3", X_A2, RS_Y, "NTC1", "REFP")
r11t, r11b = upright("R", "1k", "R11", X_A3, RS_Y, "SGND", "A3")
r8t, r8b = upright("R", "1k", "R8", X_REFN, RS_Y, "SGND", "REFN")
R2 = res("100k 0.1%", "R2", X_REFP - 0.825, 11.0, 0, {1: "NTC0", 2: "REFP"})
r2n, r2r = pad_xy(R2, 1), pad_xy(R2, 2)
assert r2n[0] < r2r[0] and abs(r2r[0] - X_REFP) < 0.01, "R2 is the wrong way round"
for (x, y), name in ((r9b, "A0"), (r10b, "A1"), (r11b, "A3"), (r8b, "REFN")):
    track(name, [(x, y), (x, ANALOG_Y)])
# block sensor: terminal -> R2 and, over the top of the Ref+ column, -> R9
NTC0_Y = 9.7
track("NTC0", [(16.0, TY), (16.0, r2n[1]), r2n])
track("NTC0", [(16.0, NTC0_Y), (X_A0, NTC0_Y), r9t])
# oil sensor: terminal -> R10 and R3
track("NTC1", [(25.0, TY), (25.0, r10t[1])])
track("NTC1", [r10t, r3t])
# Ref+ : up from its own pin to R2; and from under the breakout, up between the
# A3 and Ref- pins and under R11's body, to R3
track("REFP", [(X_REFP, ANALOG_Y), r2r])
track("REFP", [(GAP_X, BUS_Y), (GAP_X, RS_Y), (27.1, RS_Y), (27.1, r3b[1]), r3b], KELVIN)
# the sensors' ground: the two return terminals joined above their pads, and
# from there east to R11 and R8, the sense taps, along a run that carries no
# current. Its one tie to the ground plane (NT2) hangs straight off the oil
# sensor's return pad.
SG_Y = 2.4
track("SGND", [(12.5, TY), (12.5, SG_Y), (21.5, SG_Y), (21.5, TY)])
track("SGND", [(21.5, SG_Y), (GAP_X, SG_Y), (GAP_X, 11.2)])
track("SGND", [r11t, (r11t[0], 11.2), (r8t[0], 11.2), r8t])
NT2_Y = 7.4
NT2 = place("NetTie", "NetTie-2_SMD_Pad0.5mm", "NT2", "SGND-GND", 22.0, NT2_Y, 0, {1: "SGND", 2: "GND"})
nt2s, nt2g = pad_xy(NT2, 1), pad_xy(NT2, 2)
assert abs(nt2s[0] - 21.5) < 0.01 and nt2g[0] > nt2s[0], "NT2 is the wrong way round"
track("SGND", [(21.5, TY), nt2s])
to_plane("GND", nt2g, (23.6, NT2_Y))

# under the breakout: input capacitors across A0 - A3 and A1 - A3
c2t, c2b = upright("C", "10nF C0G", "C2", X_A0, CAP_Y, "A0", "A3")
c3t, c3b = upright("C", "10nF C0G", "C3", X_A1, CAP_Y, "A1", "A3")
c6t, c6b = upright("C", "100nF", "C6", X_REFN, CAP_Y, "REFN", "REFP")
for (x, y), name in ((c2t, "A0"), (c3t, "A1"), (c6t, "REFN")):
    track(name, [(x, ANALOG_Y), (x, y)])
track("A3", [c2b, c3b, (X_A3, c3b[1]), (X_A3, ANALOG_Y)])
# A2 is a spare input, brought to a test pad.
TP2 = testpad("TP2", "A2", X_A2, 20.0)
track("A2", [(X_A2, ANALOG_Y), (X_A2, 20.0)])
# reference filter: 3.3 V -> R1 -> Ref+, 10 uF to ground, 100 nF straight across Ref+ and Ref-
R1 = res("100R", "R1", X_REFP, 25.3, 90, {1: "3V3", 2: "REFP"})
C1 = place(*C0805, "C1", TEN_UF[0], 26.5, 24.9, 0, {1: "REFP", 2: "GND"}, part=TEN_UF[1], lcsc=TEN_UF[2])
r1_top = min((pad_xy(R1, 1), pad_xy(R1, 2)), key=lambda p: p[1])
r1_bot = max((pad_xy(R1, 1), pad_xy(R1, 2)), key=lambda p: p[1])
assert R1.FindPadByNumber("2").GetPosition().y < R1.FindPadByNumber("1").GetPosition().y, "R1 is upside down"
c1p, c1g = pad_xy(C1, 1), pad_xy(C1, 2)
track("REFP", [(X_REFP, ANALOG_Y), (X_REFP, BUS_Y), r1_top])
track("REFP", [(X_REFP, BUS_Y), (GAP_X, BUS_Y)])
track("REFP", [(c1p[0], BUS_Y), c1p])
track("REFP", [(GAP_X, c6b[1]), c6b])
track("3V3", [r1_bot, (X_3V3, DIGITAL_Y)])
to_plane("GND", c1g, (c1g[0] + 1.5, c1g[1]))

# ---------------------------------------------------------------- the Feather, on two sockets (as revision F)
# The Feather plugs in by its own header pins, USB end toward the left-hand
# edge, component side up. Positions are from Adafruit's board file for the
# Feather STM32F405 Express (50.80 x 22.86 mm):
#   12-pin row, 1.27 mm in from the upper edge, pins at 16.51 ... 44.45 mm
#     from the USB end:  BAT EN USB 13 12 11 10 9 6 5 SCL SDA
#   16-pin row, 1.27 mm in from the lower edge, pins at 6.35 ... 44.45 mm:
#     RST 3V 3V GND A0 A1 A2 A3 A4 A5 SCK MO MI RX TX B0
# From Adafruit's schematic for the same board: A0 is PA4 (the processor's
# first DAC output, with nothing else on it), A1 is PA5, 5 is PC7, 6 is PC6,
# 9 is PB8, 10 is PB9 and 11 is PC3.
#
#   3V  -> 3V3: the carrier's 3.3 V (one pin only, as on revision F)
#   GND -> GND
#   SDA, SCL -> the I2C lines to the ADC breakout and the current monitor
#   A0  -> DAC: sets the heater current
#   A1  -> DRAIN_DIV: the heater's low side, divided by four
#   6   -> HEAT_EN: high lets the step-down converter run
#   5   -> LATCH_RST: a rising edge sets the latch, if no trip is present
#   9   -> RUN: the latch's state, read back
#   10  -> INA_ALERT: the current monitor's alert output
#   11  -> GND: tells the firmware this is a revision G board
FX, FY = 7.0, 36.5                                   # Feather corner, USB end at the left
F_TOP_Y, F_BOT_Y = FY + 1.27, FY + 21.59
F_TOP = {name: FX + 16.51 + 2.54 * i for i, name in enumerate(
    ("BAT", "EN", "USB", "13", "12", "11", "10", "9", "6", "5", "SCL", "SDA"))}
F_BOT = {name: FX + 6.35 + 2.54 * i for i, name in enumerate(
    ("RST", "3Va", "3V", "GND", "A0", "A1", "A2", "A3", "A4", "A5", "SCK", "MO", "MI", "RX", "TX", "B0"))}
J10 = place("Connector_PinSocket_2.54mm", "PinSocket_1x12_P2.54mm_Vertical", "J10", "Socket 1x12", F_TOP["BAT"], F_TOP_Y, 90,
            part="HCTL PM254-1-12-Z-8.5 (1x12 socket strip, 2.54 mm pitch, 8.5 mm tall, through-hole)",
            function="Feather, short row", lcsc="C2897375")
J11 = place("Connector_PinSocket_2.54mm", "PinSocket_1x16_P2.54mm_Vertical", "J11", "Socket 1x16", F_BOT["RST"], F_BOT_Y, 90,
            part="HCTL PM254-1-16-Z-8.5 (1x16 socket strip, 2.54 mm pitch, 8.5 mm tall, through-hole)",
            function="Feather, long row", lcsc="C2897379")
TOP_NETS = {"11": "GND", "10": "INA_ALERT", "9": "RUN", "6": "HEAT_EN", "5": "LATCH_RST", "SCL": "SCL", "SDA": "SDA"}
BOT_NETS = {"3V": "3V3", "GND": "GND", "A0": "DAC", "A1": "DRAIN_DIV"}
assign_by_position(J10, [(x, TOP_NETS.get(name, "")) for name, x in F_TOP.items()])
assign_by_position(J11, [(x, BOT_NETS.get(name, "")) for name, x in F_BOT.items()])


def pins(fp):
    """Pad centres by pad number. Where two pads share a number, the last one wins."""
    return {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x) - OX, pcbnew.ToMM(p.GetPosition().y) - OY) for p in fp.Pads()}


PIN_TOP = {name: (x, F_TOP_Y) for name, x in F_TOP.items()}
PIN_BOT = {name: (x, F_BOT_Y) for name, x in F_BOT.items()}

# ---------------------------------------------------------------- current monitor (INA226) and its shunt
# Pins: 1 A1, 2 A0, 3 ALERT, 4 SDA, 5 SCL, 6 VS, 7 GND, 8 VBUS, 9 IN-, 10 IN+.
# A1 low and A0 high make its address 0x41; the ADC already has 0x40.
# The shunt stands between the step-down converter's rail (VRAIL) and the
# heater terminal (HEAT_P). The monitor is where revision F has it; the shunt
# is 3 mm further east, which leaves room below the monitor for the two
# comparators that watch the rail and the current.
UX, UY = 63.2, 33.0
U1 = place("Package_SO", "MSOP-10_3x3mm_P0.5mm", "U1", "INA226", UX, UY, 0,
           {1: "GND", 2: "3V3", 3: "INA_ALERT", 4: "SDA", 5: "SCL", 6: "3V3", 7: "GND", 8: "HEAT_P", 9: "HEAT_P", 10: "VRAIL"},
           part="Texas Instruments INA226AIDGSR (current and voltage monitor, I2C, VSSOP-10)", function="current monitor", lcsc="C49851")
u = {n: pad_xy(U1, n) for n in range(1, 11)}
assert u[1][0] < u[10][0] and u[1][1] < u[5][1], "U1 is not oriented as the routing expects"
RS = place("Resistor_SMD", "R_1206_3216Metric", "R7", "0R05 1%", 72.0125, 32.75, 0, {1: "HEAT_P", 2: "VRAIL"},
           part="TA-I RLM12FTCMR050 (50 milliohm, 1 %, 1 W, 1206 current-sense resistor)", function="monitor shunt", lcsc="C912768")
rs_load, rs_src = pad_xy(RS, 1), pad_xy(RS, 2)
assert rs_load[0] < rs_src[0], "R7 is the wrong way round"
LANE_X = rs_load[0]                                  # the heater's supply side runs north from here
# Kelvin sense lines. Both leave the shunt from the inside edges of its pads,
# in the gap under the resistor, clear of the current path: the heater side
# comes up into the gap from below, the rail side down into it from above
# (having ducked under the heavy track on the back of the board).
KV_X, KV_Y = 66.0, 30.4
GAP_L, GAP_R = rs_load[0] + 0.5625, rs_src[0] - 0.5625        # the two pads' inside edges
track("HEAT_P", [u[9], (66.6, u[9][1]), (66.6, u[8][1])], KELVIN)
track("HEAT_P", [u[8], (66.6, u[8][1]), (66.6, 34.15), (GAP_L + 0.45, 34.15), (GAP_L + 0.45, rs_load[1]), (GAP_L - 0.2, rs_load[1])], KELVIN)
track("VRAIL", [u[10], (KV_X, u[10][1]), (KV_X, KV_Y)], KELVIN)
hop("VRAIL", [(KV_X, KV_Y), (GAP_R - 0.45, KV_Y)], KELVIN)
track("VRAIL", [(GAP_R - 0.45, KV_Y), (GAP_R - 0.45, rs_src[1]), (GAP_R + 0.2, rs_src[1])], KELVIN)
to_plane("GND", u[1], (u[1][0], u[1][1] - 1.4), KELVIN)
to_plane("GND", u[7], (UX, u[7][1]), KELVIN)
# 3.3 V reaches pin 2 from the west and goes on under the chip to pin 6 and its capacitor.
track("3V3", [u[2], (62.3, u[2][1]), (62.3, 34.75), (u[6][0], 34.75), u[6]], KELVIN)
C5 = cap("100nF", "C5", u[6][0] - 0.775, UY + 3.0, 0, {1: "GND", 2: "3V3"})
c5 = pins(C5)
track("3V3", [(u[6][0], 34.75), c5["2"]], KELVIN)
to_plane("GND", c5["1"], (63.0, 36.6))

# ---------------------------------------------------------------- I2C, 3.3 V and the alert line: ADC breakout, Feather, monitor
# Four lines run east between the ADC breakout and the Feather: 3.3 V, the
# monitor's alert, SDA and SCL. 3.3 V leaves the ADC's pin on the back of the
# board to get past the two I2C lines. The alert line starts at the Feather's
# pin 10, which it leaves on the back of the board, and comes up between the
# 3.3 V and SDA lines. East of the Feather's SCL pin the alert and SDA lines
# drop down a little, which makes room for the alert line's pull-up (R51)
# between it and the 3.3 V line.
Y_3V3, Y_ALERT, Y_SDA, Y_SCL = 33.0, 33.6, 34.2, 35.4
Y_ALERT_LOW, Y_SDA_LOW = 35.0, 35.9
X_3V3R, X_ALERTR, X_SDAR, X_SCLR = 56.4, 57.3, 58.2, 59.4      # where each turns toward U1
Y_SCL_LOW = 40.2                                               # SCL's run east, below the Feather's upper socket
track("3V3", [(X_3V3, DIGITAL_Y), (X_3V3, Y_3V3), (28.0, Y_3V3)], SIG, B)
via("3V3", 28.0, Y_3V3)
track("3V3", [(28.0, Y_3V3), (X_3V3R, Y_3V3)])
track("3V3", [(X_3V3R, Y_3V3), (X_3V3R, u[2][1]), u[2]], KELVIN)
track("SDA", [(X_SDA, DIGITAL_Y), (X_SDA, Y_SDA), (49.6, Y_SDA), (49.6, Y_SDA_LOW), (X_SDAR, Y_SDA_LOW)])
track("SDA", [(X_SDAR, Y_SDA_LOW), (X_SDAR, u[4][1]), u[4]], KELVIN)
track("SDA", [(F_TOP["SDA"], Y_SDA_LOW), PIN_TOP["SDA"]])
track("SCL", [(X_SCL, DIGITAL_Y), (X_SCL, Y_SCL), (F_TOP["SCL"], Y_SCL), PIN_TOP["SCL"]])
track("SCL", [PIN_TOP["SCL"], (F_TOP["SCL"], Y_SCL_LOW), (X_SCLR, Y_SCL_LOW), (X_SCLR, u[5][1]), u[5]], KELVIN)
track("INA_ALERT", [PIN_TOP["10"], (F_TOP["10"], Y_ALERT)], SIG, B)
via("INA_ALERT", F_TOP["10"], Y_ALERT)
track("INA_ALERT", [(F_TOP["10"], Y_ALERT), (50.4, Y_ALERT), (50.4, Y_ALERT_LOW), (X_ALERTR, Y_ALERT_LOW)])
track("INA_ALERT", [(X_ALERTR, Y_ALERT_LOW), (X_ALERTR, u[3][1]), u[3]], KELVIN)
R51 = res("10k", "R51", 53.2, 34.15, 90, {2: "3V3", 1: "INA_ALERT"}, "alert pull-up")
# 3.3 V from the Feather: straight up the front from its 3V pin to the ADC
# breakout's supply pin, west of everything else.
track("3V3", [PIN_BOT["3V"], (F_BOT["3V"], 44.0), (X_3V3, 44.0), (X_3V3, DIGITAL_Y)])

# ---------------------------------------------------------------- heater terminal, pass transistor and sense resistor
#
#   VRAIL --[R7 0.05]-- HEAT_P -- J5.1  heater  J5.2 -- DRAIN --|Q2|-- SENSE --[R24 0.1]-- PGND
#
# The heater terminal is on the top edge with the two sensor terminals. The
# pass transistor stands just below it, tab upward, so the drain's copper runs
# from the terminal across the top right-hand corner of the board: the corner
# furthest from the ADC breakout. HEAT_P comes up from the shunt on the back of
# the board, which leaves the drain's copper on the front in one piece.
J5 = place(*TERM2, "J5", TV, 65.4, TY, 180, {1: "HEAT_P", 2: "DRAIN"}, part=T2, function="HEATER", lcsc=T2_LCSC)
j5 = pins(J5)
assert j5["2"][0] < j5["1"][0], "J5 is not oriented as expected"
Q2 = place("Package_TO_SOT_SMD", "SOT-223-3_TabPin2", "Q2", "DMN3032LE", 61.9, 13.3, 90, {1: "GATE", 2: "DRAIN", 3: "SENSE"},
           part="Diodes Inc. DMN3032LE-13 (N-channel MOSFET, 30 V, SOT-223)", function="pass transistor", lcsc="C156338")
Q2G, Q2D, Q2S, Q2TAB = (59.6, 16.45), (61.9, 16.45), (64.2, 16.45), (61.9, 10.15)
expect(Q2, 1, *Q2G); expect(Q2, 2, *Q2D); expect(Q2, 2, *Q2TAB); expect(Q2, 3, *Q2S)
track("DRAIN", [j5["2"], Q2TAB], PWR)
track("DRAIN", [Q2TAB, Q2D], 1.0)                    # under the transistor's body, from its tab to its middle pin
# 10 uF straight across the heater terminals: the current loop is compensated
# for it (see hardware/carrier-revG/sim), and it keeps the rail's ripple current
# out of the heater leads.
C24 = place(*C0805, "C24", TEN_UF[0], 69.4, TY, 0, {1: "HEAT_P", 2: "DRAIN"}, part=TEN_UF[1], function="across the heater", lcsc=TEN_UF[2])
c24 = pins(C24)
track("HEAT_P", [j5["1"], c24["1"]], 1.0)
track("DRAIN", [c24["2"], (c24["2"][0], 8.0)], 1.0)
# The heater's supply side: up from the shunt on the front for a few
# millimetres, through three vias, then north on the back to the terminal.
LANE_TOP = 28.6
track("HEAT_P", [rs_load, (LANE_X, LANE_TOP - 0.9)], PWR)
for dy in (0.0, -0.9):
    via("HEAT_P", LANE_X - 0.45, LANE_TOP + dy, 0.8, 0.4)
    via("HEAT_P", LANE_X + 0.45, LANE_TOP + dy, 0.8, 0.4)
track("HEAT_P", [(LANE_X, LANE_TOP), (LANE_X, TY), j5["1"]], PWR, B)

# The 0.1 ohm sense resistor. Its footprint is KiCad's 2512 with the pads
# resized to Vishay's own land pattern for the WSL2512 above 7 milliohm:
# 1.65 mm long, 3.68 mm wide, 4.06 mm apart.
R24 = load("Resistor_SMD", "R_2512_6332Metric")
for pad in R24.Pads():
    side = -1 if pad.GetNumber() == "1" else 1
    pad.SetPosition(pcbnew.VECTOR2I(mm(side * (4.06 + 1.65) / 2), 0))
    pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(mm(1.65), mm(3.68)))
R24X, R24Y = Q2S[0], 21.68
for item in list(R24.GraphicalItems()):              # the wider pads cover the library outline's silkscreen lines
    if item.GetLayer() == pcbnew.F_SilkS:
        R24.Remove(item)
for item in R24.GraphicalItems():                    # the courtyard follows the wider pads
    if item.GetLayer() == pcbnew.F_CrtYd and isinstance(item, pcbnew.PCB_SHAPE):
        a, b = item.GetStart(), item.GetEnd()
        grow = lambda v, lim: pcbnew.FromMM(math.copysign(lim, v)) if abs(v) > mm(0.5) else v
        item.SetStart(pcbnew.VECTOR2I(grow(a.x, 3.93), grow(a.y, 2.09)))
        item.SetEnd(pcbnew.VECTOR2I(grow(b.x, 3.93), grow(b.y, 2.09)))
add(R24, "R24", "0R1 1%", R24X, R24Y, 270, {1: "SENSE", 2: "PGND"},
    "Vishay WSL2512R1000FEA (100 milliohm, 1 %, 1 W, 2512 current-sense resistor)", "current sense", "C844904")
R24S, R24G = (R24X, R24Y - 2.855), (R24X, R24Y + 2.855)
expect(R24, 1, *R24S); expect(R24, 2, *R24G)
track("SENSE", [Q2S, R24S], PWR)
# The one link between the power ground and the board's ground sits on the
# inside edge of the sense resistor's ground pad, under the resistor. Whatever
# in the current loop says "ground" comes back to this point by a track of its
# own (called KGND in the comments; it is part of the net GND), so no heater
# current flows between the reference the DAC's divider uses and the bottom of
# the sense resistor. The ground plane joins the link through a via right
# beside it.
NT1 = place("NetTie", "NetTie-2_SMD_Pad0.5mm", "NT1", "GND-PGND", R24X, R24Y + 1.72, 270, {1: "GND", 2: "PGND"})
STAR = pad_xy(NT1, 1)
assert STAR[1] < pad_xy(NT1, 2)[1] and pad_xy(NT1, 2)[1] > R24G[1] - 0.825, "NT1 is not on the ground pad's inside edge"
to_plane("GND", STAR, (STAR[0] + 1.1, STAR[1]))
KG_Y = 23.4                                          # the loop's ground reference runs west along here
SK_Y = 21.0                                          # and the sense line along here
track("GND", [STAR, (62.2, STAR[1]), (61.5, KG_Y)], KELVIN)
# The sense line leaves the top pad from its inside edge too: east to a test
# pad, and west toward the op-amp.
TP5 = testpad("TP5", "SENSE", 67.7, 20.3)
track("SENSE", [(R24X, R24S[1] + 0.6), (R24X, SK_Y), (61.2, SK_Y)], KELVIN)
track("SENSE", [(R24X, 20.5), (66.6, 20.5), (67.7, 20.3)], KELVIN)

# ---------------------------------------------------------------- the current loop
#
#   DAC --[R30 34.8k]--+-- SET --(+)\
#                      |             U3 >-- OA --[R25 4.7k]-- GATE -- Q2
#        [R31 1k][C27 100n]      (-)/   |
#                      |          |    [C25 10n]
#                    KGND         +-----+--[R27 10k]-- SENSE
#                              [R28 4.7M] to 3.3 V
#
# U3 (TLV333, SOT-23-5): 1 OUT, 2 V-, 3 +IN, 4 -IN, 5 V+.
U3X, U3Y = 52.5, KG_Y
U3 = place("Package_TO_SOT_SMD", "SOT-23-5", "U3", "TLV333", U3X, U3Y, 0, {1: "OA", 2: "GND", 3: "SET", 4: "INN", 5: "3V3"},
           part="Texas Instruments TLV333IDBVR (zero-drift op-amp, SOT-23-5)", function="current loop", lcsc="C473369")
u3 = pins(U3)
assert u3["1"][0] < u3["5"][0] and u3["1"][1] < u3["3"][1] and abs(u3["2"][1] - KG_Y) < 0.01, "U3 is not oriented as expected"
# KGND comes in from the east between pins 5 and 4, under the chip, to pin 2,
# and goes on west to the bottom of the DAC's divider.
R31 = res("1k", "R31", 49.2, KG_Y + 0.825, 90, {2: "GND", 1: "SET"}, "DAC divider, lower")
C27 = cap("100nF", "C27", 47.6, KG_Y + 0.775, 90, {2: "GND", 1: "SET"}, "DAC filter")
r31, c27 = pins(R31), pins(C27)
assert abs(r31["2"][1] - KG_Y) < 0.01
C26 = cap("100nF", "C26", 55.35, KG_Y - 0.775, 90, {2: "3V3", 1: "GND"}, "U3 supply")
c26 = pins(C26)
assert abs(c26["1"][1] - KG_Y) < 0.01
track("GND", [(61.5, KG_Y), u3["2"], r31["2"], c27["2"]], KELVIN)
track("SET", [u3["3"], (50.2, u3["3"][1]), (49.9, r31["1"][1]), r31["1"], c27["1"]])
R30 = res("34k8", "R30", 50.75, 26.9, 90, {2: "SET", 1: "DAC"}, "DAC divider, upper")
r30 = pins(R30)
track("SET", [(50.2, u3["3"][1]), (50.75, 24.9), r30["2"]])
TP6 = testpad("TP6", "SET", 47.75, 27.0)
track("SET", [c27["1"], (c27["1"][0], 26.3)])
# C25 stands across the KGND track, one pad either side of it.
C25 = cap("10nF C0G", "C25", 57.0, KG_Y, 90, {2: "OA", 1: "INN"}, "loop compensation")
c25 = pins(C25)
assert c25["2"][1] < KG_Y < c25["1"][1]
R28 = res("4M7", "R28", 56.0, 26.45, 90, {2: "INN", 1: "3V3"}, "zero-current bias")
r28 = pins(R28)
R27 = res("10k", "R27", 59.3, 24.6, 0, {1: "INN", 2: "SENSE"}, "loop feedback")
r27 = pins(R27)
track("INN", [u3["4"], (56.0, u3["4"][1]), (56.5, c25["1"][1]), c25["1"]])
track("INN", [(56.0, u3["4"][1]), r28["2"]])
track("INN", [c25["1"], (57.9, r27["1"][1]), r27["1"]])
OA_Y = 20.9
track("OA", [u3["1"], (50.3, u3["1"][1]), (50.3, OA_Y), (c25["2"][0], OA_Y), c25["2"]])
# 3.3 V for the op-amp comes up from the 3.3 V line on the back of the board,
# passing R28 on the way.
track("3V3", [(55.6, Y_3V3), (55.6, 32.2)])
via("3V3", 55.6, 32.2)
track("3V3", [(55.6, 32.2), (55.6, 28.5), (54.6, 27.5), (54.6, 27.3)], SIG, B)
via("3V3", 54.6, 27.3)
track("3V3", [(54.6, 27.3), r28["1"]])
track("3V3", [(54.6, 27.3), (53.9, 26.6), (53.9, 21.55)], SIG, B)
via("3V3", 53.9, 21.55)
track("3V3", [(53.9, 21.55), (54.6, c26["2"][1]), c26["2"]])
track("3V3", [u3["5"], (54.4, u3["5"][1]), (55.0, 22.0)])
# The sense line: through a via just west of the resistor, under the KGND
# track on the back of the board, and up again beside R27.
track("SENSE", [(61.2, SK_Y), (60.6, 21.6)], KELVIN)
hop("SENSE", [(60.6, 21.6), (61.2, 22.2), (61.2, 24.6)], KELVIN)
track("SENSE", [(61.2, 24.6), r27["2"]], KELVIN)
# Gate drive. R25 is in series with the op-amp's output; R26 holds the gate
# low when nothing drives it; Q3 clamps the gate to ground whenever the latch
# is tripped. Q3 (AO3400A, SOT-23): 1 gate, 2 source, 3 drain.
R25 = res("4k7", "R25", 53.2, Q2G[1], 0, {1: "OA", 2: "GATE"}, "gate series")
r25 = pins(R25)
track("GATE", [r25["2"], Q2G])
track("OA", [(r25["1"][0], OA_Y), r25["1"]])
Q3 = place(*SOT23, "Q3", "AO3400A", 56.5, 18.6, 90, {1: "TRIPPED", 2: "PGND", 3: "GATE"},
           part="Alpha & Omega AO3400A (N-channel MOSFET, 30 V, SOT-23)", function="gate clamp", lcsc="C20917")
q3 = pins(Q3)
assert q3["3"][1] < q3["1"][1] and q3["1"][0] < q3["2"][0], "Q3 is not oriented as expected"
track("GATE", [q3["3"], (q3["3"][0], Q2G[1])])
R26 = res("100k", "R26", 60.0, 19.25, 90, {2: "GATE", 1: "PGND"}, "gate pull-down")
r26 = pins(R26)
track("GATE", [r26["2"], (r26["2"][0], Q2G[1] + 0.6)])
TP4 = testpad("TP4", "GATE", 56.5, 14.2)
track("GATE", [(56.5, 14.2), (56.5, Q2G[1])])
# Q3's source and R26 return to the power ground at the sense resistor's
# ground pad. The two sense tracks lie between, so the return goes under them
# on the back of the board.
track("PGND", [q3["2"], (58.9, q3["2"][1]), (59.2, 19.9), (59.2, 21.5)])
track("PGND", [r26["1"], (59.5, 20.5), (59.2, 20.8)])
hop("PGND", [(59.2, 21.5), (59.5, 21.8), (59.5, 29.3)])
track("PGND", [(59.5, 29.3), (62.6, 29.3), (62.6, 27.0)], 0.4)
# The latch's "tripped" output reaches Q3's gate from the west. It passes
# under the op-amp's output on the back of the board.
TRIP_X, TRIP_Y = 46.6, 18.9
hop("TRIPPED", [(51.4, TRIP_Y), (53.4, TRIP_Y)])
track("TRIPPED", [(53.4, TRIP_Y), (54.6, q3["1"][1]), q3["1"]])

# ---------------------------------------------------------------- the DAC's way in, and the heater's low side on its way out
# The Feather's A0 pin (the DAC) is on its lower row. The line runs east under
# the Feather, crosses under the I2C lines on the back of the board, and comes
# up at R30. R29 holds it low until the firmware first writes the DAC.
R29 = res("100k", "R29", F_BOT["A0"], 54.75, 90, {1: "DAC", 2: "GND"}, "DAC pull-down")
r29 = pins(R29)
assert r29["1"][1] > r29["2"][1]
track("DAC", [PIN_BOT["A0"], r29["1"]])
to_plane("GND", r29["2"], (r29["2"][0] - 1.1, r29["2"][1]))
DAC_Y = 47.8
DAC_X = (F_TOP["SCL"] + F_TOP["SDA"]) / 2                # the hop passes between the Feather's SCL and SDA pins
track("DAC", [r29["1"], (24.78, 54.6), (24.78, DAC_Y), (DAC_X, DAC_Y)])
hop("DAC", [(DAC_X, DAC_Y), (DAC_X, 30.1), (50.75, 29.5), (50.75, 29.2)])
track("DAC", [(50.75, 29.2), r30["1"]])
# DRAIN_DIV: a quarter of the voltage on the heater's low side, for the
# Feather's A1 input. With the monitor's reading of the high side it gives the
# voltage across the heater. R52 is at the drain's copper; R53 and C31 are at
# the Feather's pin. The run between them is on the back of the board.
R52 = res("30k1", "R52", 56.7, 8.0, 0, {1: "DRAIN_DIV", 2: "DRAIN"}, "low-side divider, upper")
r52 = pins(R52)
track("DRAIN", [r52["2"], (60.4, 8.0)], 0.5)
DD_X = (F_TOP["6"] + F_TOP["5"]) / 2                     # the run south passes between the Feather's pins 6 and 5
track("DRAIN_DIV", [r52["1"], (DD_X, 8.0), (DD_X, 9.4)])
hop("DRAIN_DIV", [(DD_X, 9.4), (DD_X, 49.4)])
track("DRAIN_DIV", [(DD_X, 49.4), (F_BOT["A1"], 49.4), PIN_BOT["A1"]])
R53 = res("10k", "R53", F_BOT["A1"] + 0.825, 54.0, 0, {1: "DRAIN_DIV", 2: "GND"}, "low-side divider, lower")
C31 = cap("100nF", "C31", F_BOT["A1"] + 0.775, 51.8, 0, {1: "DRAIN_DIV", 2: "GND"}, "low-side filter")
to_plane("GND", pins(R53)["2"], (pins(R53)["2"][0] + 1.1, 54.0))
to_plane("GND", pins(C31)["2"], (pins(C31)["2"][0] + 1.1, 51.8))

# ---------------------------------------------------------------- the latch
# U4 (74LVC1G74, VSSOP-8): 1 CP, 2 D, 3 Q-bar, 4 GND, 5 Q, 6 reset-bar, 7 set-bar, 8 VCC.
# Reset-bar is the fault line, so a trip clears the latch and holds it clear
# whatever the Feather does; D and set-bar are high, so a rising edge on CP
# sets it. Q is RUN, Q-bar is TRIPPED. The pads are KiCad's, narrowed from
# 0.35 to 0.30 mm, which leaves 0.2 mm between neighbours.
U4 = load("Package_SO", "VSSOP-8_2.3x2mm_P0.5mm")
for pad in U4.Pads():
    pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(pad.GetSize(pcbnew.F_Cu).x, mm(0.30)))
U4X, U4Y = 43.9, 29.5
add(U4, "U4", "74LVC1G74", U4X, U4Y, 180,
    {1: "LATCH_RST", 2: "3V3", 3: "TRIPPED", 4: "GND", 5: "RUN", 6: "FAULT_N", 7: "3V3", 8: "3V3"},
    "Nexperia 74LVC1G74DC,125 (D flip-flop with set and reset, VSSOP-8)", "trip latch", "C503431")
u4 = pins(U4)
assert u4["5"][0] < u4["4"][0] and u4["5"][1] < u4["8"][1], "U4 is not oriented as expected"
# The fault line comes down from the block-temperature comparators at the top
# of the board, with its pull-up, its capacitor and a test pad on the way.
FN_X, V3_X = 42.05, 40.4
track("FAULT_N", [(FN_X, 1.5), (FN_X, 26.5), (41.3, 27.2), (41.3, u4["6"][1]), u4["6"]])
track("3V3", [(V3_X, Y_3V3), (V3_X, 6.0)])
R33 = res("100k", "R33", (FN_X + V3_X) / 2, 24.0, 0, {1: "3V3", 2: "FAULT_N"}, "fault pull-up")
C28 = cap("100nF", "C28", FN_X + 0.775, 22.0, 0, {1: "FAULT_N", 2: "GND"}, "fault hold")
to_plane("GND", pins(C28)["2"], (pins(C28)["2"][0], 23.1))
TP7 = testpad("TP7", "FAULT_N", 43.7, 19.0)
track("FAULT_N", [(FN_X, 19.0), (43.7, 19.0)])
# 3.3 V to pins 8 and 7, and under the chip from pin 7 to pin 2.
track("3V3", [(V3_X, 30.0), (u4["8"][0] - 0.45, 30.0)])
track("3V3", [(u4["8"][0] - 0.45, u4["7"][1]), (u4["8"][0] - 0.45, u4["8"][1])], KELVIN)
track("3V3", [u4["7"], u4["2"]], KELVIN)
C29 = cap("100nF", "C29", V3_X - 0.775, 31.4, 0, {1: "GND", 2: "3V3"}, "U4 supply")
to_plane("GND", pins(C29)["1"], (pins(C29)["1"][0], 30.4))
track("GND", [u4["4"], (44.5, u4["4"][1]), (44.0, 28.3)], KELVIN)
to_plane("GND", (44.0, 28.3), (44.0, 27.9), KELVIN)
# RUN and the reset line come up from the Feather's pins 9 and 5 on the back
# of the board, under the I2C lines.
track("RUN", [PIN_TOP["9"], (F_TOP["9"], 33.9), (42.9, 32.3), (42.9, 27.3)], SIG, B)
via("RUN", 42.9, 27.3)
track("RUN", [(42.9, 27.3), (42.9, u4["5"][1] - 0.3), u4["5"]], KELVIN)
TP8 = testpad("TP8", "RUN", 44.3, 25.6)
track("RUN", [(42.9, 27.3), (43.9, 26.3), (44.3, 25.6)])
track("LATCH_RST", [PIN_TOP["5"], (F_TOP["5"], 31.5)], SIG, B)
via("LATCH_RST", F_TOP["5"], 31.5)
track("LATCH_RST", [(F_TOP["5"], 31.5), (F_TOP["5"], u4["1"][1]), u4["1"]], KELVIN)
track("TRIPPED", [u4["3"], (TRIP_X, u4["3"][1]), (TRIP_X, TRIP_Y), (51.4, TRIP_Y)])
# Under the Feather: the reset line's pull-down, and the network that turns
# RUN and the Feather's pin 6 into the step-down converter's enable.
#
#   RUN --[R34 22k]--+-- BUCK_EN --> U2 EN      (R35 47k and C38 10 nF to PGND at U2)
#                     |
#                    D3 (anode here; cathodes to HEAT_EN)
#   pin 6 -- HEAT_EN --[R36 2.2k]-- GND
#
# The converter runs only while the latch is set and pin 6 is high. A Feather
# in reset leaves pin 6 floating, and R36 then holds the enable low. The
# values are low enough that the diode's leakage cannot lift the enable line:
# 20 uA into 22 k and 47 k in parallel is 0.3 V, against a 1.1 V threshold.
R32 = res("100k", "R32", F_TOP["5"], 41.1, 90, {2: "LATCH_RST", 1: "GND"}, "reset pull-down")
r32 = pins(R32)
track("LATCH_RST", [PIN_TOP["5"], r32["2"]])
to_plane("GND", r32["1"], (r32["1"][0] + 1.05, r32["1"][1]))
HE_Y, RUN_Y = 43.2, 46.2
D3 = place(*SOT23, "D3", SCHOTTKY[0], 54.6, 42.6, 0, {1: "HEAT_EN", 2: "HEAT_EN", 3: "BUCK_EN"},
           part=SCHOTTKY[1], function="enable gate", lcsc=SCHOTTKY[2])
d3 = pins(D3)
assert d3["1"][0] < d3["3"][0] and d3["1"][1] < d3["2"][1]
track("HEAT_EN", [PIN_TOP["6"], (F_TOP["6"], HE_Y), (53.1, HE_Y), (53.1, d3["2"][1]), d3["2"]])
track("HEAT_EN", [(53.1, HE_Y), (53.1, d3["1"][1]), d3["1"]])
R36 = res("2k2", "R36", 50.2, HE_Y + 0.825, 90, {2: "HEAT_EN", 1: "GND"}, "enable pull-down")
to_plane("GND", pins(R36)["1"], (pins(R36)["1"][0] - 1.05, pins(R36)["1"][1]))
R34 = res("22k", "R34", 55.5, RUN_Y, 0, {1: "RUN", 2: "BUCK_EN"}, "enable from the latch")
r34 = pins(R34)
track("RUN", [PIN_TOP["9"], (F_TOP["9"], RUN_Y), r34["1"]])
BE_X = 58.0
track("BUCK_EN", [r34["2"], (r34["2"][0], d3["3"][1]), d3["3"]])
track("BUCK_EN", [d3["3"], (BE_X, d3["3"][1]), (BE_X, 62.6)])
TP9 = testpad("TP9", "BUCK_EN", BE_X + 1.1, 51.2)
track("BUCK_EN", [(BE_X, 51.2), (BE_X + 1.1, 51.2)])

# ---------------------------------------------------------------- "block too hot" and "sensor open"
# U5 (TLV9032, VSSOP-8): 1 OUT1, 2 IN1-, 3 IN1+, 4 V-, 5 IN2+, 6 IN2-, 7 OUT2, 8 V+.
# Both comparators watch the block sensor's own divider node, NTC0, taken at
# the sensor's terminal through R54 (10 k) with C36 (10 nF C0G) to the
# sensors' ground at the comparators: the resistor stands between the bare
# sensor lead and the comparator's inputs, as R9 does for the converter's, and
# the pair keep pickup on the long run out of the comparison. The inputs draw
# picoamps, so the 10 k shifts them by nanovolts. Their thresholds are dividers off the same reference
# the sensor's divider hangs from, so the trip points are ratios:
#   too hot   : NTC0 below 6.19k / 106.19k of Ref+  -> sensor under 6.19 k -> about 38 C (a shorted lead trips this too)
#   open lead : NTC0 above 33.2k / 133.2k of Ref+   -> sensor over 33.2 k
# Either output going low pulls the fault line low through D4.
U5X, U5Y = 36.0, 6.66
U5 = place(*MSOP8, "U5", COMPARATOR[0], U5X, U5Y, 0,
           {1: "TRIP_HOT", 2: "TH_HOT", 3: "NTC0_F", 4: "GND", 5: "TH_OPEN", 6: "NTC0_F", 7: "TRIP_OPEN", 8: "3V3"},
           part=COMPARATOR[1], function="block too hot / sensor open", lcsc=COMPARATOR[2])
u5 = pins(U5)
assert u5["1"][0] < u5["8"][0] and u5["1"][1] < u5["4"][1], "U5 is not oriented as expected"
D4 = place(*SOT23, "D4", SCHOTTKY[0], U5X, 2.9, 90, {1: "TRIP_HOT", 2: "TRIP_OPEN", 3: "FAULT_N"},
           part=SCHOTTKY[1], function="trips to the fault line", lcsc=SCHOTTKY[2])
d4 = pins(D4)
assert d4["3"][1] < d4["1"][1] and d4["1"][0] < d4["2"][0]
track("TRIP_HOT", [u5["1"], (d4["1"][0], u5["1"][1]), d4["1"]], KELVIN)
track("TRIP_OPEN", [u5["7"], (d4["2"][0], u5["7"][1]), d4["2"]], KELVIN)
track("FAULT_N", [d4["3"], (36.6, 1.5), (FN_X, 1.5)])
# R54 is beside the block sensor's terminal, so the sensor's own node stays as
# short as it is on revision F and only the filtered side makes the run: on
# the back of the board, up beside the comparators, and under the chip to
# pins 3 and 6.
R54 = res("10k", "R54", 13.9, r2n[1], 0, {1: "NTC0_F", 2: "NTC0"}, "comparator input")
r54 = pins(R54)
track("NTC0", [r54["2"], (16.0, r2n[1])])
NF_X = 32.05
track("NTC0_F", [r54["1"], (12.2, r2n[1])])
hop("NTC0_F", [(12.2, r2n[1]), (12.2, 9.1), (NF_X, 9.1), (NF_X, 8.6)])
track("NTC0_F", [(NF_X, 8.6), (NF_X, u5["3"][1]), u5["3"], u5["6"]], KELVIN)
C36 = cap("10nF C0G", "C36", NF_X - 0.8, 7.75, 0, {1: "SGND", 2: "NTC0_F"}, "comparator input")
track("NTC0_F", [pins(C36)["2"], (NF_X, 7.75)], KELVIN)
to_plane("GND", u5["4"], (u5["4"][0], 8.6), KELVIN)
C32 = cap("100nF", "C32", 40.0, 4.2, 90, {1: "3V3", 2: "GND"}, "U5 supply")
c32 = pins(C32)
assert c32["1"][1] > c32["2"][1]
track("3V3", [u5["8"], (39.5, u5["8"][1]), c32["1"]])
track("3V3", [(V3_X, 6.0), c32["1"]])
to_plane("GND", c32["2"], (c32["2"][0], 2.35))
# The two threshold dividers, in two rows below the chip. Their top ends meet
# at Ref+, which comes round from under the ADC breakout; their bottom ends
# return to the sensors' ground by a track of their own that joins it where
# its current leaves (at the oil sensor's return terminal), so the run to the
# sense taps still carries none.
ROW1, ROW2 = 10.2, 11.9
R43 = res("33k2", "R43", 33.65, ROW1, 0, {1: "SGND", 2: "TH_OPEN"}, "open-lead threshold, lower")
R42 = res("100k", "R42", 36.67, ROW1, 0, {1: "TH_OPEN", 2: "REFP"}, "open-lead threshold, upper")
R41 = res("6k19 0.1%", "R41", 33.65, ROW2, 0, {1: "SGND", 2: "TH_HOT"}, "too-hot threshold, lower")
R40 = res("100k 0.1%", "R40", 36.67, ROW2, 0, {1: "TH_HOT", 2: "REFP"}, "too-hot threshold, upper")
r40, r41, r42, r43 = pins(R40), pins(R41), pins(R42), pins(R43)
track("REFP", [r42["2"], r40["2"], (38.5, ROW2), (38.5, c6b[1]), c6b], KELVIN)
track("TH_OPEN", [r43["2"], r42["1"]])
track("TH_OPEN", [(35.15, ROW1), (35.15, 8.9), (39.4, 8.9), (39.4, u5["5"][1]), u5["5"]], KELVIN)
track("TH_HOT", [r41["2"], r40["1"]])
track("TH_HOT", [(35.15, ROW2), (35.15, 13.05)], KELVIN)
hop("TH_HOT", [(35.15, 13.05), (35.5, 12.7), (35.5, u5["2"][1])], KELVIN)
track("TH_HOT", [(35.5, u5["2"][1]), u5["2"]], KELVIN)
track("SGND", [r43["1"], r41["1"]])
track("SGND", [r43["1"], (30.6, ROW1), (30.6, 1.5), (21.5, 1.5), (21.5, SG_Y)])
track("SGND", [pins(C36)["1"], (30.6, 7.75)], KELVIN)

# ---------------------------------------------------------------- "rail too high" and "too much current"
# U6 (TLV9032), turned half round so that the current sense comes in on its
# west side and the rail on its east:
#   rail too high    : VRAIL x 10/40.1 above 3.3 V x 10/53.2      -> rail over about 2.5 V
#   too much current : sense voltage above 3.3 V x 2.8/102.8      -> over about 90 mV, 0.9 A
U6X, U6Y = 66.0, 38.6
U6 = place(*MSOP8, "U6", COMPARATOR[0], U6X, U6Y, 180,
           {1: "TRIP_OV", 2: "RAIL_DIV", 3: "REF_OV", 4: "GND", 5: "REF_OC", 6: "SENSE_F", 7: "TRIP_OC", 8: "3V3"},
           part=COMPARATOR[1], function="rail too high / too much current", lcsc=COMPARATOR[2])
u6 = pins(U6)
assert u6["5"][0] < u6["4"][0] and u6["5"][1] < u6["8"][1], "U6 is not oriented as expected"
D5 = place(*SOT23, "D5", SCHOTTKY[0], 64.2, 42.4, 270, {1: "TRIP_OV", 2: "TRIP_OC", 3: "FAULT_N"},
           part=SCHOTTKY[1], function="trips to the fault line", lcsc=SCHOTTKY[2])
d5 = pins(D5)
assert d5["3"][1] > d5["1"][1] and d5["2"][0] < d5["1"][0]
# 3.3 V from the monitor's capacitor, under the chip to pin 8; and east past
# the monitor to U6's own capacitor and the rail trip's reference.
track("3V3", [c5["2"], (c5["2"][0], u6["8"][1]), u6["8"]], KELVIN)
C35 = cap("100nF", "C35", 67.6, 36.0, 0, {1: "3V3", 2: "GND"}, "U6 supply")
c35 = pins(C35)
track("3V3", [c5["2"], c35["1"]])
to_plane("GND", c35["2"], (c35["2"][0], 37.0))
to_plane("GND", u6["4"], (66.5, u6["4"][1]), KELVIN)
track("TRIP_OV", [u6["1"], (66.3, u6["1"][1]), (65.45, 40.4), (d5["1"][0], 40.8), d5["1"]], KELVIN)
track("TRIP_OC", [u6["7"], (62.6, u6["7"][1]), (62.6, 41.0), d5["2"]], KELVIN)
# reference for the rail trip, and the rail's own divider
R46 = res("43k2", "R46", 70.0, 37.1, 90, {2: "3V3", 1: "REF_OV"}, "rail-trip reference, upper")
R47 = res("10k", "R47", 70.0, 40.12, 90, {2: "REF_OV", 1: "GND"}, "rail-trip reference, lower")
r46, r47 = pins(R46), pins(R47)
track("3V3", [(u[6][0], 34.75), (r46["2"][0], 34.75), r46["2"]])
track("REF_OV", [r46["1"], r47["2"]])
track("REF_OV", [u6["3"], (r46["1"][0], u6["3"][1])], KELVIN)
to_plane("GND", r47["1"], (r47["1"][0], 42.0))
R45 = res("10k", "R45", 67.6, 41.2, 0, {2: "RAIL_DIV", 1: "GND"}, "rail divider, lower")
R44 = res("30k1", "R44", 68.0, 42.75, 0, {2: "RAIL_DIV", 1: "VRAIL"}, "rail divider, upper")
r44, r45 = pins(R44), pins(R45)
track("RAIL_DIV", [u6["2"], (69.0, u6["2"][1]), (69.2, 39.15), (69.2, 40.6), (68.9, 41.2), r45["2"]], KELVIN)
track("RAIL_DIV", [r45["2"], r44["2"]])
to_plane("GND", r45["1"], (66.1, 42.0))
# reference for the current trip, and the filtered sense voltage
R49 = res("100k", "R49", 62.02, 36.3, 90, {2: "3V3", 1: "REF_OC"}, "current-trip reference, upper")
R50 = res("2k8", "R50", 60.5, 36.3, 90, {2: "GND", 1: "REF_OC"}, "current-trip reference, lower")
r49, r50 = pins(R49), pins(R50)
track("3V3", [(62.3, 34.75), r49["2"]], KELVIN)
track("REF_OC", [r50["1"], r49["1"], (62.5, r49["1"][1]), (63.0, u6["5"][1]), u6["5"]], KELVIN)
to_plane("GND", r50["2"], (r50["2"][0], 34.75))
R48 = res("10k", "R48", 60.9, 26.9, 90, {2: "SENSE", 1: "SENSE_F"}, "current-trip filter")
r48 = pins(R48)
track("SENSE", [(61.2, 24.6), (60.9, 24.9), r48["2"]], KELVIN)
C30 = cap("100nF", "C30", 60.6, 40.0, 90, {2: "SENSE_F", 1: "GND"}, "current-trip filter")
c30 = pins(C30)
track("SENSE_F", [r48["1"], (60.9, 28.5)], KELVIN)
hop("SENSE_F", [(60.9, 28.5), (60.9, 29.6), (58.9, 31.6), (58.9, 36.9), (60.25, 38.25), (60.6, 38.25)], KELVIN)
track("SENSE_F", [(60.6, 38.25), c30["2"], (61.1, c30["2"][1]), (62.0, u6["6"][1]), u6["6"]], KELVIN)
to_plane("GND", c30["1"], (c30["1"][0], 41.75))
# The fault line from these two comparators goes north on the back of the
# board, past the current loop, and joins the main fault line above it.
FN2_X, FN2_Y = 57.4, 11.8
track("FAULT_N", [d5["3"], (59.6, d5["3"][1])])
hop("FAULT_N", [(59.6, d5["3"][1]), (FN2_X, d5["3"][1] - 2.2), (FN2_X, FN2_Y)])
track("FAULT_N", [(FN2_X, FN2_Y), (FN_X, FN2_Y)])

# ---------------------------------------------------------------- power in: jack, terminal, reverse-polarity switch, fuse, clamp
#
#   jack centre pin --+-- VIN_RAW --|Q1|-- VIN_P --[F1]-- VIN_F --+-- step-down converter
#   DC IN +  ---------+              |                             |
#                              gate: R20 100k to PGND          [D2 SMBJ18A] to PGND
#                                    D1 10 V zener to VIN_P
#
# The barrel jack is an HRO DC-005C-20A (5.5 mm barrel, 2.0 mm pin). KiCad's
# stock jack footprint does not fit it, so the footprint is built here from
# HRO's drawing. Measured from the front face, along the jack's axis:
#   pin 2 (sleeve)  at  6.90 mm, a blade lying across the axis
#   pin 3 (switch)  at 11.00 mm, 4.70 mm to one side, a blade lying along the axis
#   pin 1 (centre)  at 13.55 mm, a blade lying across the axis
# The body is 9.0 mm wide, 14.2 mm long and 11.0 mm tall. The drawing gives
# 1.5 x 0.8 mm slots; they are 1.6 x 0.8 here, because a board house mills a
# slot more truly when it is at least twice as long as it is wide. Seen from
# above with the mouth to the left, the switch pin is on the lower side (the
# drawing's front view, a photograph of the same style of jack and KiCad's own
# footprint for it all agree; the drawing's caption for its hole pattern,
# "copper-side view", would put it on the other side and is taken to be loose
# wording).
def barrel_jack():
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("", "BarrelJack_HRO_DC-005C-20A"))
    fp.SetAttributes(pcbnew.FP_THROUGH_HOLE)
    for number, x, y, across in (("1", 13.55, 0.0, True), ("2", 6.90, 0.0, True), ("3", 11.00, 4.70, False)):
        pad = pcbnew.PAD(fp)
        pad.SetNumber(number)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        pad.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_OVAL)
        pad.SetLayerSet(pcbnew.PAD.PTHMask())
        slot = (0.8, 1.6) if across else (1.6, 0.8)
        pad.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG)
        pad.SetDrillSize(pcbnew.VECTOR2I(mm(slot[0]), mm(slot[1])))
        pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(mm(slot[0] + 1.2), mm(slot[1] + 1.2)))
        pad.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)   # a slot leaves no room for four spokes
        fp.Add(pad)

    def seg(layer, x1, y1, x2, y2, width):
        s = pcbnew.PCB_SHAPE(fp)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(mm(x1), mm(y1)))
        s.SetEnd(pcbnew.VECTOR2I(mm(x2), mm(y2)))
        s.SetLayer(layer)
        s.SetWidth(mm(width))
        fp.Add(s)

    def rect(layer, x1, y1, x2, y2, width):
        for a, b in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
            seg(layer, a[0], a[1], b[0], b[1], width)

    rect(pcbnew.F_Fab, 0.0, -4.5, 14.2, 4.5, 0.1)
    rect(pcbnew.F_CrtYd, 0.0, -4.75, 14.85, 6.0, 0.05)
    # silkscreen: the body's outline, left open at the mouth, which is at the board's edge
    seg(pcbnew.F_SilkS, 0.6, -4.6, 14.3, -4.6, MIN_STROKE)
    seg(pcbnew.F_SilkS, 14.3, -4.6, 14.3, -1.9, MIN_STROKE)
    seg(pcbnew.F_SilkS, 14.3, 1.9, 14.3, 4.6, MIN_STROKE)
    seg(pcbnew.F_SilkS, 0.6, 4.6, 9.2, 4.6, MIN_STROKE)
    seg(pcbnew.F_SilkS, 12.8, 4.6, 14.3, 4.6, MIN_STROKE)
    return fp


JACK_Y = 47.0
J20 = add(barrel_jack(), "J20", "Barrel jack 5.5/2.0", W, JACK_Y, 180, {1: "VIN_RAW", 2: "PGND", 3: "PGND"},
          "HRO DC-005C-20A (DC barrel jack, 5.5 mm barrel, 2.0 mm pin, through-hole)", "DC in", "C84007")
J20_1, J20_2, J20_3 = (W - 13.55, JACK_Y), (W - 6.90, JACK_Y), (W - 11.00, JACK_Y - 4.70)
expect(J20, 1, *J20_1); expect(J20, 2, *J20_2); expect(J20, 3, *J20_3)
# The screw terminal is a second way in, in parallel with the jack.
J6 = place(*TERM2, "J6", TV, W - 5.2, 38.0, 90, {1: "VIN_RAW", 2: "PGND"}, part=T2, function="DC IN 5-12V", lcsc=T2_LCSC)
j6 = pins(J6)
assert j6["2"][1] < j6["1"][1], "J6 is not oriented as expected"
# From the terminal's + screw down between the jack's sleeve and switch pins to its centre pin.
track("VIN_RAW", [j6["1"], (77.25, j6["1"][1]), (77.25, JACK_Y), J20_1], 0.6)
# Q1 (AO3407A, SOT-23: 1 gate, 2 source, 3 drain) is the reverse-polarity
# switch: its body diode conducts when the supply is the right way round, its
# gate is then pulled to ground through R20 and it turns on. D1 keeps the gate
# within 10 V of the source for supplies above that.
Q1 = place(*SOT23, "Q1", "AO3407A", 71.75, 53.85, 90, {1: "RP_GATE", 2: "VIN_P", 3: "VIN_RAW"},
           part="Alpha & Omega AO3407A (P-channel MOSFET, 30 V, SOT-23)", function="reverse-polarity switch", lcsc="C15155")
q1 = pins(Q1)
assert q1["3"][1] < q1["1"][1] and q1["1"][0] < q1["2"][0], "Q1 is not oriented as expected"
track("VIN_RAW", [J20_1, (J20_1[0], 50.6), (q1["3"][0], 51.3), q1["3"]], 0.6)
D1 = place("Diode_SMD", "D_SOD-123", "D1", "BZT52C10", 75.85, 53.2, 0, {1: "VIN_P", 2: "RP_GATE"},
           part="Diodes Inc. BZT52C10-7-F (10 V zener, SOD-123)", function="gate clamp for Q1", lcsc="C155227")
d1 = pins(D1)
assert d1["1"][0] < d1["2"][0], "D1 is not oriented as expected"
R20 = res("100k", "R20", 75.85, 55.15, 0, {1: "PGND", 2: "RP_GATE"}, "Q1 gate to ground")
r20 = pins(R20)
# The gate's node is on both sides of the switch's source, so its link goes
# under on the back of the board: from beside Q1's gate to a via that sits
# between D1's anode and R20.
RPV = (77.3, 54.28)
track("RP_GATE", [d1["2"], RPV, r20["2"]])
track("RP_GATE", [q1["1"], (70.5, 56.2)])
hop("RP_GATE", [(70.5, 56.2), (71.6, 57.3), (74.3, 57.3), RPV])
F1 = place("Fuse", "Fuse_1812_4532Metric", "F1", "PTC 1.5A", 74.0, 58.6, 0, {1: "VIN_P", 2: "VIN_F"},
           part="Bourns MF-MSMF150/24X-2 (resettable fuse, 1.5 A hold, 3 A trip, 24 V, 1812)", function="input fuse", lcsc="C78695")
f1 = pins(F1)
assert f1["1"][0] < f1["2"][0], "F1 is not oriented as expected"
track("VIN_P", [q1["2"], (73.4, 54.1), d1["1"]], 0.6)
track("VIN_P", [q1["2"], (72.2, 56.2), (72.0, f1["1"][1] - 1.2)], 0.6)
# D2 clamps what gets past the fuse: a plug pushed into a live adapter rings.
D2 = place("Diode_SMD", "D_SMB", "D2", "SMBJ18A", 73.35, 62.9, 180, {1: "VIN_F", 2: "PGND"},
           part="Littelfuse SMBJ18A (600 W transient suppressor, 18 V stand-off, SMB)", function="input clamp", lcsc="C151256")
d2 = pins(D2)
assert d2["1"][0] > d2["2"][0], "D2 is not oriented as expected"
track("VIN_F", [f1["2"], (f1["2"][0], 60.3), (76.0, 61.9)], 0.8)
# C39 is the bulk capacitor TI's datasheet asks for when the supply arrives on
# long leads, as an adapter's does: aluminium, so that its own resistance
# (0.36 ohm) damps the ringing of the lead's inductance against the ceramic
# input capacitors. Panasonic EEE-FT1V470AR, 5 x 5.8 mm: leads 0.65 mm wide,
# 1.5 mm apart, 5.9 mm tip to tip (Panasonic's drawing, size code C), which
# KiCad's footprint for that can size suits. Pad 1 is the positive terminal;
# the can's black mark and the footprint's cut corners are at the other end.
C39 = place("Capacitor_SMD", "CP_Elec_5x5.8", "C39", "47uF 35V", 81.6, 62.7, 0, {1: "VIN_F", 2: "PGND"},
            part="Panasonic EEE-FT1V470AR (47 uF, 35 V, 0.36 ohm, aluminium electrolytic, 5 x 5.8 mm)", function="input bulk", lcsc="C193627")
c39 = pins(C39)
assert c39["1"][0] < c39["2"][0], "C39 is not oriented as expected"
track("VIN_F", [d2["1"], (c39["1"][0], d2["1"][1] - 0.1), c39["1"]], 0.8)

# ---------------------------------------------------------------- step-down converter: VIN_F -> VRAIL, 1.8 V
# U2 (TPS62933F, SOT-583), from TI's datasheet SLUSEA4:
#   1 RT, 2 EN, 3 VIN, 4 GND, 5 SW, 6 BST, 7 SS, 8 FB.
# Turned a quarter turn, so the row VIN, GND, EN, RT faces the bottom edge,
# where the supply arrives, and the row SW, BST, SS, FB faces the inductor
# above. Following the datasheet's layout advice: the 100 nF input capacitor
# sits against the VIN and GND pins with the 10 uF just beyond it; the
# switching node is the inductor's pad and a 0.7 mm stub; the feedback
# divider is at the far corner from the switching node and takes its sample
# of the rail by a track of its own.
#   output : 0.8 V x (1 + 24.9k / 20.0k) = 1.80 V
#   RT     : 33.2k -> 17293 x 33.2^-0.942 = 638 kHz (TI's equation 2). The ADC's
#            modulator runs at 256 kHz and does not reject twice that, 512 kHz,
#            which the chip's default 500 kHz sits beside.
U2X, U2Y = 65.6, 59.0
U2 = place("Package_TO_SOT_SMD", "SOT-583-8", "U2", "TPS62933F", U2X, U2Y, 90,
           {1: "RT", 2: "BUCK_EN", 3: "VIN_F", 4: "PGND", 5: "SW", 6: "BST", 7: "SS", 8: "FB"},
           part="Texas Instruments TPS62933FDRLR (3 A step-down converter, forced PWM, SOT-583)", function="step-down converter", lcsc="C5219272")
u2 = pins(U2)
assert u2["1"][0] < u2["4"][0] and u2["8"][1] < u2["1"][1] and u2["8"][0] < u2["5"][0], "U2 is not oriented as expected"
named_area("U2_PINS", U2X - 0.6, U2Y - 0.15, U2X + 1.75, U2Y + 2.0)
L1 = place("Inductor_SMD", "L_Sunlord_MWSA0603S", "L1", "4.7uH", U2X + 0.8, 51.55, 90, {1: "SW", 2: "VRAIL"},
           part="Sunlord MWSA0603S-4R7MT (4.7 uH, 33 milliohm, 7.2 A saturation, 7.0 x 6.6 mm)", function="converter inductor", lcsc="C408447")
l1 = pins(L1)
assert l1["1"][1] > l1["2"][1], "L1 is not oriented as expected"
C33 = cap("100nF", "C33", U2X + 0.8, 56.8, 0, {1: "BST", 2: "SW"}, "bootstrap")
c33 = pins(C33)
track("BST", [u2["6"], (u2["6"][0], c33["1"][1] + 0.2)], KELVIN)
track("SW", [u2["5"], (u2["5"][0], 57.75), (c33["2"][0] - 0.3, 57.25), (c33["2"][0] - 0.3, c33["2"][1])], 0.3)
track("SW", [c33["2"], (c33["2"][0], l1["1"][1] + 0.8)], 0.6)
C21 = cap("100nF", "C21", u2["3"][0] + 0.35 + 0.775, 61.1, 0, {1: "VIN_F", 2: "PGND"}, "converter input")
C20 = place(*C1206, "C20", "10uF 50V", u2["3"][0] + 1.475, 63.05, 0, {1: "VIN_F", 2: "PGND"},
            part="Samsung CL31A106KBHNNNE (10 uF, X5R, 50 V, 1206)", function="converter input", lcsc="C13585")
c21, c20 = pins(C21), pins(C20)
# The supply's stub from pin 3 hugs the far side of its pad, away from the
# enable pin, and its capacitor sits 0.35 mm east of centre for the same reason.
track("VIN_F", [(u2["3"][0] + 0.025, u2["3"][1]), (u2["3"][0] + 0.025, 60.75), c21["1"]], 0.25)
track("VIN_F", [c21["1"], c20["1"], (c20["1"][0], 65.0), (d2["1"][0], 65.0), d2["1"]], 0.8)
track("PGND", [u2["4"], (u2["4"][0], 60.0), (66.95, 60.3), (c21["2"][0] - 0.25, 60.75), c21["2"]], 0.3)
track("PGND", [c21["2"], (c20["2"][0], 62.0), c20["2"]], 0.6)
# soft start, switching frequency, feedback
C34 = cap("10nF", "C34", 61.85, 56.4, 90, {1: "SS", 2: "PGND"}, "soft start")
c34 = pins(C34)
assert c34["1"][1] > c34["2"][1]
track("SS", [u2["7"], (u2["7"][0], 57.6), (c34["1"][0], 57.6), c34["1"]], KELVIN)
R21 = res("24k9", "R21", 60.3, 57.4, 90, {1: "FB", 2: "VRAIL"}, "feedback, upper")
R22 = res("20k", "R22", 60.3, 60.45, 90, {2: "FB", 1: "PGND"}, "feedback, lower")
r21, r22 = pins(R21), pins(R22)
track("FB", [u2["8"], (60.8, u2["8"][1]), r21["1"]], KELVIN)
track("FB", [r21["1"], r22["2"]], KELVIN)
R23 = res("33k2", "R23", 64.0, 61.1, 0, {1: "PGND", 2: "RT"}, "switching frequency")
r23 = pins(R23)
track("RT", [u2["1"], (u2["1"][0], 60.6), r23["2"]], KELVIN)
to_plane("PGND", r23["1"], (63.3, 59.9))
R35 = res("47k", "R35", 62.2, 63.45, 90, {2: "BUCK_EN", 1: "PGND"}, "enable pull-down")
C38 = cap("10nF", "C38", 63.75, 63.375, 90, {2: "BUCK_EN", 1: "PGND"}, "enable filter")
r35, c38 = pins(R35), pins(C38)
EN_RUN_Y = 62.6
assert abs(r35["2"][1] - EN_RUN_Y) < 0.03 and abs(c38["2"][1] - EN_RUN_Y) < 0.03
# The enable pin sits between RT and VIN, 0.2 mm from each. Its track leaves
# the pad inward, under the chip, and goes west between the two rows of pads
# (0.3 mm from each), so that it never runs beside the supply's track; it
# comes out past the chip's corner and drops to R35 and C38.
EN_Y = U2Y
track("BUCK_EN", [u2["2"], (u2["2"][0] - 0.05, EN_Y), (63.2, EN_Y), (61.6, 60.6), (61.6, EN_RUN_Y)], KELVIN)
track("BUCK_EN", [(BE_X, EN_RUN_Y), (c38["2"][0], EN_RUN_Y)], KELVIN)
# output capacitors (three: two above the inductor's pad and one beside it), and the rail on its way to the shunt
# They are 25 V parts although the rail is 1.8 V: if the converter's switch
# ever fails short, the rail goes to the adapter's voltage until the
# over-voltage trip acts, and these must survive that.
OUT_CAP = ("22uF 25V", "Samsung CL31A226KAHNNNE (22 uF, X5R, 25 V, 1206)", "C12891")
C22 = place(*C1206, "C22", OUT_CAP[0], l1["2"][0] - 2.4, 45.85, 0, {1: "PGND", 2: "VRAIL"},
            part=OUT_CAP[1], function="converter output", lcsc=OUT_CAP[2])
C23 = place(*C1206, "C23", OUT_CAP[0], l1["2"][0] + 2.4, 45.85, 0, {1: "VRAIL", 2: "PGND"},
            part=OUT_CAP[1], function="converter output", lcsc=OUT_CAP[2])
C37 = place(*C1206, "C37", OUT_CAP[0], 60.45, 48.3, 0, {1: "PGND", 2: "VRAIL"},
            part=OUT_CAP[1], function="converter output", lcsc=OUT_CAP[2])
c22, c23, c37 = pins(C22), pins(C23), pins(C37)
track("VRAIL", [c37["2"], (l1["2"][0], c37["2"][1])], 1.0)
RAIL_X = l1["2"][0]
track("VRAIL", [l1["2"], (RAIL_X, 45.85)], 2.0)
track("VRAIL", [c22["2"], c23["1"]], PWR)
track("VRAIL", [(RAIL_X, 45.85), (RAIL_X, 44.1)], PWR)
track("VRAIL", [(RAIL_X - 0.15, 44.1), (71.75, 44.1)], 1.2)
track("VRAIL", [(71.9, 44.1), (71.9, 41.5), (rs_src[0], 39.9), rs_src], PWR)
track("VRAIL", [r44["1"], (r44["1"][0], 43.6)], 0.5)
TP3 = testpad("TP3", "VRAIL", 75.4, KV_Y)
track("VRAIL", [rs_src, (rs_src[0], KV_Y), (75.4, KV_Y)], 0.5)
# and a ground pad beside it for the meter's other lead
TP10 = testpad("TP10", "PGND", 79.0, 28.4)
# the feedback divider's own sample of the rail
track("VRAIL", [(RAIL_X, 44.55), (60.3, 44.55), r21["2"]], KELVIN)

# ---------------------------------------------------------------- copper pours
# Back of the board: the ground plane (GND) under the sensing network, the two
# plug-in boards, the latch, the current loop and the comparators; the power
# ground (PGND) under the supply, down the right-hand side below the heater
# terminal; and the drain's copper in the top right-hand corner. The power
# ground does not come within 20 mm of the sensing network. The grounds meet
# at NT1 and nowhere else.
THT = pcbnew.ZONE_CONNECTION_THT_THERMAL             # surface-mount pads joined solidly, through-hole pins by spokes
zone_poly("GND", B, [(XL + 0.6, 0.6), (58.9, 0.6), (58.9, 17.7), (66.4, 17.7), (66.4, 35.2), (70.9, 35.2), (70.9, 43.4),
                     (57.1, 43.4), (57.1, H - 0.6), (XL + 0.6, H - 0.6)])
zone_poly("PGND", B, [(66.9, 22.6), (W - 0.6, 22.6), (W - 0.6, H - 0.6), (57.6, H - 0.6), (57.6, 43.9), (71.4, 43.9),
                      (71.4, 34.7), (66.9, 34.7)], PROTECT_CLEARANCE, THT)
zone_poly("PGND", F, [(62.2, 23.7), (66.9, 23.7), (66.9, 22.6), (W - 0.6, 22.6), (W - 0.6, H - 0.6), (57.6, H - 0.6),
                      (57.6, 44.4), (74.6, 44.4), (74.6, 29.4), (62.2, 29.4)], PROTECT_CLEARANCE, THT)
# The drain's copper: the heat from the pass transistor (0.6 W at the worst)
# spreads here, on both sides of the board, joined by vias.
zone_poly("DRAIN", F, [(59.4, 7.0), (W - 0.6, 7.0), (W - 0.6, 22.0), (69.3, 22.0), (69.3, 17.2), (67.2, 17.2), (67.2, 14.6), (59.4, 14.6)], PROTECT_CLEARANCE, THT)
zone_poly("DRAIN", B, [(59.4, 7.0), (W - 0.6, 7.0), (W - 0.6, 22.0), (67.2, 22.0), (67.2, 17.2), (59.4, 17.2)], PROTECT_CLEARANCE, THT)
for x, y in ((60.2, 7.8), (60.2, 12.0), (60.2, 13.8), (64.4, 7.8), (64.4, 12.0), (64.4, 13.8), (66.4, 9.9), (66.4, 12.9),
             (68.4, 8.0), (68.4, 11.0), (68.4, 14.0),
             (73.0, 8.0), (73.0, 11.0), (73.0, 14.0), (73.0, 17.0), (73.0, 20.5),
             (76.0, 9.5), (76.0, 12.5), (76.0, 15.5), (76.0, 18.5),
             (79.0, 11.0), (79.0, 14.0), (79.0, 17.0), (79.0, 20.5),
             (82.0, 9.5), (82.0, 12.5), (82.0, 15.5), (82.0, 18.5), (84.6, 11.0), (84.6, 14.0), (84.6, 17.0), (84.6, 20.5)):
    via("DRAIN", x, y, 0.8, 0.4)
# The power ground is on both sides wherever the supply's parts are, joined by vias.
for x, y in ((68.3, 24.6), (68.3, 26.8), (72.5, 24.0), (76.0, 24.0), (80.0, 24.0), (84.0, 24.0), (76.0, 27.0), (80.0, 27.0), (84.0, 27.0),
             (84.6, 31.0), (84.6, 43.2),
             (58.95, 46.3), (58.95, 45.4), (59.1, 49.95), (61.25, 45.1), (61.25, 46.0), (61.25, 46.9), (70.4, 48.0), (70.6, 51.0),                                       # output capacitors
             (59.7, 64.0), (60.9, 64.3), (63.0, 65.0), (61.85, 54.5), (59.4, 61.3),          # small parts round U2
             (67.4, 59.4), (68.6, 61.3), (67.4, 58.3), (70.3, 60.9), (68.9, 57.5),            # input capacitors
             (74.2, 56.0), (70.9, 61.2),                                                     # R20, clamp
             (84.95, 61.2), (84.95, 64.2), (83.8, 60.8),                                     # bulk capacitor
             (79.5, 52.3), (78.6, 57.9)):
    via("PGND", x, y)

# The fault line's run up the back of the board cuts the ground plane from
# y = 12 to y = 43. Two short links on the front step over it, so the ground
# under the monitor and the two right-hand comparators joins the rest in three
# places and not only round the top of that run.
for y in (31.0, 38.4):
    hop_over = [(FN2_X - 0.85, y), (FN2_X + 0.85, y)]
    track("GND", hop_over, 0.4)
    via("GND", *hop_over[0])
    via("GND", *hop_over[1])

# ---------------------------------------------------------------- spare holes under the ADC breakout (as revision F)
# The sockets under both of the breakout's long edges already support it. Each
# hole is in line with a socket and only 3.81 mm from its end pin, so the
# socket's plastic starts 2.54 mm from the hole centre: a 4 mm round nylon
# spacer is the widest that fits.
ADC_SPACER = 4.0
for i, (dx, dy) in enumerate(((2.54, 2.54), (2.54, 15.24), (22.86, 2.54), (22.86, 15.24)), 11):
    hole(f"H{i}", AX + dx, AY + dy, spacer=ADC_SPACER)

# ---------------------------------------------------------------- silkscreen
# Every label is at least 1.0 mm high with a 0.15 mm line. The terminal and
# test-pad labels stay readable with everything fitted. The outlines, board
# names and socket pin names end up underneath the plugged-in boards: they are
# there for the moment of fitting, to be matched against the names printed on
# each board.
SILK = pcbnew.F_SilkS
# The ADC breakout's outline. Its top edge is left open over the row of
# resistors that stand just above the analog socket.
for a, b in (((AX, AY), (X_REFP - 0.9, AY)), ((X_REFN + 0.9, AY), (AX + 25.4, AY)),
             ((AX + 25.4, AY), (AX + 25.4, AY + 17.78)), ((AX + 25.4, AY + 17.78), (AX, AY + 17.78)), ((AX, AY + 17.78), (AX, AY))):
    line(SILK, a[0], a[1], b[0], b[1])
text("ADC BREAKOUT", 10.6, 22.9, rot=90)
text("ANALOG >", 7.9, ANALOG_Y - 2.0)                      # these two stay visible with the breakout fitted
text("POWER >", 7.6, DIGITAL_Y + 2.0)
for x, name in zip(COL, ("R+", "A0", "A1", "A2", "A3", "R-")):
    text(name, x, 18.3)
# Three-letter names do not fit side by side at the pins' 2.54 mm pitch, so
# the power row's names alternate above and below the row.
for i, (x, name) in enumerate(zip(COL, ("VIN", "GND", "SCL", "SDA", "DR", "RST"))):
    text(name, x, 27.3 if i % 2 == 0 else 32.5)
# Where the breakout's two Qwiic sockets sit, on its short edges.
for qx, qy in ((3.17, 17.78 - 8.64), (22.23, 17.78 - 8.89)):
    box(SILK, AX + qx - 2.4, AY + qy - 3.0, AX + qx + 2.4, AY + qy + 3.0)
# The Feather's outline. Its long edges are left open where the two sockets'
# own outlines run, which lie almost on top of them.
FR, FB = FX + 50.8, FY + 22.86
for a, b in (((FX, FY), (FX, FB)), ((FR, FY), (FR, FB)),
             ((FX, FY), (F_TOP["BAT"] - 1.9, FY)), ((F_TOP["SDA"] + 1.9, FY), (FR, FY)),
             ((FX, FB), (F_BOT["RST"] - 1.9, FB)), ((F_BOT["B0"] + 1.9, FB), (FR, FB))):
    line(SILK, a[0], a[1], b[0], b[1])
text("FEATHER", 36.0, 51.4, 1.2)
text("pins down, parts up", 38.0, 53.6)
text("USB", FX + 2.0, FY + 11.4, 1.0, rot=90, bold=True)
text("USB THIS END", 5.0, FY + 11.4, 1.0, rot=90, bold=True)      # outside the outline: still readable with the Feather fitted
# The names of the Feather pins the carrier uses, written upward beside each pin.
for name in ("11", "10", "9", "6", "5", "SCL", "SDA"):
    text(name, F_TOP[name], 36.0 - 0.45 * len(name), rot=90)
for name, label in (("3V", "3V"), ("GND", "GND"), ("A0", "A0"), ("A1", "A1")):
    text(label, F_BOT[name], F_BOT_Y + 2.9, rot=90)


def arrow(x1, y1, x2, y2, head=0.7):
    """A silkscreen arrow from (x1, y1) to its point at (x2, y2), along x or y."""
    line(SILK, x1, y1, x2, y2, 0.2)
    if abs(x2 - x1) < 1e-6:
        back = head if y1 > y2 else -head
        line(SILK, x2, y2, x2 - head * 0.6, y2 + back, 0.2); line(SILK, x2, y2, x2 + head * 0.6, y2 + back, 0.2)
    else:
        back = head if x1 > x2 else -head
        line(SILK, x2, y2, x2 + back, y2 - head * 0.6, 0.2); line(SILK, x2, y2, x2 + back, y2 + head * 0.6, 0.2)


# Which side of each screw terminal the wire goes in: toward the board edge.
# The arrows sit beside the terminals, not under them, so they can still be
# seen once the terminals are fitted.
arrow(18.75, 7.6, 18.75, 1.2)                        # between the two NTC terminals
arrow(27.8, 7.6, 27.8, 1.2)                          # and to their right
text("WIRE", 29.0, 5.2, rot=90)
text("NTC BLOCK", 12.3, 9.45)
text("NTC OIL", 23.4, 9.3)
arrow(59.2, 6.4, 59.2, 1.2)                          # beside the heater terminal
text("HEATER", 57.8, 3.7, rot=90)
arrow(79.6, 40.55, W - 0.9, 40.55)                   # below the DC IN terminal
text("DC IN", 81.5, 30.3)
text("5-12V", 81.5, 31.7)
text("+", 76.4, j6["1"][1], 1.2, bold=True)          # each sign beside its own screw
text("-", 76.4, j6["2"][1], 1.2, bold=True)
text("CENTRE +", 81.5, 41.6)                         # the barrel jack's polarity, between the terminal and the jack
text("GND", 81.6, 28.4)
# test pads
text("VRAIL", 75.4, 28.8)
text("GATE", 53.8, 14.2)
text("SENSE", 69.1, 18.7)
text("SET", 47.75, 28.7)
text("FAULT_N", 45.6, 17.3)
text("RUN", 44.3, 24.0)
text("BUCK_EN", 58.8, 56.2, rot=90)
text(f"AutoOPTICS carrier rev {REV}", 32.0, 64.7)

# ---------------------------------------------------------------- finish
# Library footprints draw their outlines with a 0.12 mm line; bring them up to
# the same minimum as the labels.
for fp in board.GetFootprints():
    for item in fp.GraphicalItems():
        if item.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and isinstance(item, pcbnew.PCB_SHAPE):
            if item.GetWidth() < mm(MIN_STROKE):
                item.SetWidth(mm(MIN_STROKE))
# The protected nets get their own net class, so the design-rule check holds
# them 0.5 mm from everything else. (The pours already use that clearance.)
protect_class = pcbnew.NETCLASS("Protect")
protect_class.SetClearance(mm(PROTECT_CLEARANCE))
protect_class.SetTrackWidth(mm(SIG))
protect_class.SetViaDiameter(mm(0.6))
protect_class.SetViaDrill(mm(0.3))
rules.m_NetSettings.SetNetclass("Protect", protect_class)
for name in PROTECTED:
    rules.m_NetSettings.SetNetclassPatternAssignment(name, "Protect")
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
out = os.path.join(HERE, "carrier.kicad_pcb")
pcbnew.SaveBoard(out, board)
import json
net_class = {"bus_width": 12, "wire_width": 6, "diff_pair_gap": 0.25, "diff_pair_width": 0.2,
             "diff_pair_via_gap": 0.25, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
             "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
             "track_width": 0.25, "via_diameter": 0.6, "via_drill": 0.3}
project = {
    # A label under the minimum height or line width is an error here, not the warning KiCad makes it by default.
    "board": {"design_settings": {"rule_severities": {"text_height": "error", "text_thickness": "error"}, "rules": {
        "min_clearance": 0.15, "min_track_width": 0.2, "min_via_diameter": 0.6,
        "min_through_hole_diameter": 0.3, "min_copper_edge_clearance": 0.4,
        "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25, "min_via_annular_width": 0.13,
        "min_text_height": MIN_TEXT, "min_text_thickness": MIN_STROKE}}},
    "net_settings": {
        "classes": [dict(net_class, name="Default", clearance=0.15, priority=2147483647),
                    dict(net_class, name="Protect", clearance=PROTECT_CLEARANCE, priority=0)],
        "netclass_patterns": [{"netclass": "Protect", "pattern": name} for name in PROTECTED],
        "meta": {"version": 4}},
    "meta": {"filename": "carrier.kicad_pro", "version": 3},
}
with open(os.path.join(HERE, "carrier.kicad_pro"), "w") as f:
    json.dump(project, f, indent=2)
# One rule of its own. U2's package puts its supply pin 0.2 mm from its
# neighbours, and the short tracks that leave those pins start that close
# too. Inside the area drawn round U2, and nowhere else, the 0.5 mm kept
# round the protected nets is relaxed to the board's ordinary minimum.
with open(os.path.join(HERE, "carrier.kicad_dru"), "w") as f:
    f.write("""(version 1)
(rule "U2 pin pitch"
  (condition "A.Type != 'Zone' && B.Type != 'Zone' && A.intersectsArea('U2_PINS') && B.intersectsArea('U2_PINS')")
  (constraint clearance (min 0.15mm)))
""")
# Parts list and placement list. The first four columns of the parts list and
# the five of the placement list are the layout board houses with an assembly
# service take. Identical parts share one line, whatever they are used for.
import csv
os.makedirs(os.path.join(HERE, "fab"), exist_ok=True)


def ref_order(ref):
    letters = ref.rstrip("0123456789")
    return letters, int(ref[len(letters):])


through_hole = {fp.GetReference() for fp in board.GetFootprints() if fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE}
groups = {}
for ref, (value, footprint, part, function, lcsc) in PARTS.items():
    if not lcsc:
        sys.exit(f"{ref} has no board-house part number")
    groups.setdefault((part, footprint, lcsc), {"value": value, "refs": []})["refs"].append(ref)
with open(os.path.join(HERE, "fab", "bom.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Part", "Mounting", "Used for"])
    for (part, footprint, lcsc), g in sorted(groups.items(), key=lambda item: ref_order(sorted(item[1]["refs"], key=ref_order)[0])):
        refs = sorted(g["refs"], key=ref_order)
        used = "; ".join(f"{r} {PARTS[r][3]}" for r in refs if PARTS[r][3])
        w.writerow([g["value"], ",".join(refs), footprint, lcsc, part,
                    "through-hole" if refs[0] in through_hole else "surface-mount", used])

# Board-house rotation corrections. A placement file gives each part's angle,
# but the angle only means something relative to how the part lies in the
# assembler's own library. The corrections below are keyed on the board
# house's part number, because they belong to its drawing of that part and
# not to a footprint's name. Each was found by laying EasyEDA's own footprint
# for the part (the library JLCPCB's placement uses) over this board's pads
# and choosing the turn at which every pad number lands on its own pad; the
# current monitor's and the socket strips' are the two revision F already had.
# Parts not listed need none: the two-pad parts, the diodes D1 and D2, the
# inductor, the fuse, the screw terminals, the jack and the bulk capacitor
# were checked the same way and lie as KiCad has them.
BOARD_HOUSE_ROTATION = {
    "C49851": 270,                                   # U1, INA226, VSSOP-10
    "C40877": 90, "C2897375": 90, "C2897379": 90,    # socket strips
    "C15155": 180, "C20917": 180, "C130910": 180,    # Q1, Q3, D3 to D5: SOT-23
    "C156338": 180,                                  # Q2, SOT-223
    "C5219272": 180,                                 # U2, SOT-583
    "C503431": 180,                                  # U4, VSSOP-8 2.3 mm
    "C473369": 270,                                  # U3, SOT-23-5
    "C3658717": 270,                                 # U5, U6, VSSOP-8 3 mm
}


def placement_point(fp):
    """Where the factory's machine is told the part is. For a surface-mount
    part that is the footprint's own origin. For a through-hole part it is the
    middle of its pins, which is where the board house's footprints for the
    sockets, the terminals and the jack have their origins."""
    if fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE:
        xs = [p.GetPosition().x for p in fp.Pads()]
        ys = [p.GetPosition().y for p in fp.Pads()]
        return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return fp.GetPosition().x, fp.GetPosition().y


with open(os.path.join(HERE, "fab", "placement.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for fp in sorted(board.GetFootprints(), key=lambda fp: ref_order(fp.GetReference())):
        ref = fp.GetReference()
        if ref not in PARTS:
            continue
        x, y = placement_point(fp)
        turn = BOARD_HOUSE_ROTATION.get(PARTS[ref][4], 0)
        w.writerow([ref, f"{pcbnew.ToMM(x):.3f}mm", f"{-pcbnew.ToMM(y):.3f}mm", "Top",
                    f"{(fp.GetOrientationDegrees() + turn) % 360:.0f}"])

print("wrote", out)
print("footprints", len(board.GetFootprints()), "fitted", len(PARTS), "tracks+vias", len(board.GetTracks()), "nets", board.GetNetCount())
