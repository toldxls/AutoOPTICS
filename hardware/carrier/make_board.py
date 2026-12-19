"""Generate the AutoOPTICS carrier board (carrier.kicad_pcb).

The board is small and regular enough to be described in code: every part
position, net and track is written out below, so the layout can be reviewed
and changed as text. Run it with KiCad's own Python, then check the result:

    KICAD=~/Applications/KiCad/KiCad.app/Contents
    $KICAD/Frameworks/Python.framework/Versions/Current/bin/python3 make_board.py
    $KICAD/MacOS/kicad-cli pcb drc carrier.kicad_pcb

or simply ./make_fab.sh, which finds KiCad, runs this, checks the result and
writes the manufacturing files. The footprint library is taken from the
KICAD_FOOTPRINTS environment variable, or from a KiCad in ~/Applications or
/Applications.

Coordinates are millimetres, y downwards, measured from the top-left corner the
board had up to revision C. Revision D trimmed 3 mm off the left-hand edge and
left every part where it was, so the board starts at x = 3.
Revision E put the Feather on two sockets in place of four standoffs.
Revision F turned the MOSFET driver to stand beside the ADC breakout, with its
heater wires leaving over the top edge next to the sensor leads, and moved the
supply parts into the strip that freed up; the board now ends at x = 76.
"""
import os
import sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
REV = "F"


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
W, H = 76.0, 66.0             # right-hand and bottom edges
XL = 3.0                      # left-hand edge: the board is W - XL = 73 mm wide

F, B = pcbnew.F_Cu, pcbnew.B_Cu
SIG, KELVIN, PWR = 0.25, 0.2, 1.5     # track widths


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


PARTS = {}      # reference -> (value, footprint, part description, function), for the parts list
HOLES = []      # (reference, x, y, keep-out radius) for every mounting hole


def place(lib, name, ref, value, x, y, rot=0, pads=None, part=None, function=""):
    """Add a footprint. pads maps pad number -> net name. part=None means nothing is fitted there.

    value says what the part is (it goes in the parts list); function says what
    it is for on this board (it is what the fabrication drawing shows)."""
    fp = pcbnew.FootprintLoad(os.path.join(FPLIB, lib + ".pretty"), name)
    if fp is None:
        sys.exit(f"footprint not found: {lib}:{name}")
    fp.SetReference(ref)
    fp.SetValue(function or value)
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    fp.Reference().SetVisible(False)      # labels are placed by hand below
    if part is None:
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    else:
        PARTS[ref] = (value, name, part, function)
    board.Add(fp)
    for number, netname in (pads or {}).items():
        pad = fp.FindPadByNumber(str(number))
        if pad is None:
            sys.exit(f"{ref}: no pad {number}")
        pad.SetNet(net(netname))
    return fp


def pad_xy(fp, number):
    """Pad centre in board millimetres."""
    pos = fp.FindPadByNumber(str(number)).GetPosition()
    return pcbnew.ToMM(pos.x) - OX, pcbnew.ToMM(pos.y) - OY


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


def via(netname, x, y):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(P(x, y))
    v.SetDrill(mm(0.3))
    v.SetWidth(pcbnew.F_Cu, mm(0.6))
    v.SetLayerPair(F, B)
    v.SetNet(net(netname))
    board.Add(v)


def zone(netname, layer, x1, y1, x2, y2, solid=False):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net(netname))
    outline = z.Outline()
    outline.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        outline.Append(mm(OX + x), mm(OY + y))
    z.SetMinThickness(mm(0.25))
    z.SetLocalClearance(mm(0.3))
    # Heater current returns through the power-ground pour, so its pads join it solidly.
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.5))
    board.Add(z)
    return z


def zone_poly(netname, layer, points, solid=False):
    """A copper pour with any outline, given as its corner points."""
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net(netname))
    outline = z.Outline()
    outline.NewOutline()
    for x, y in points:
        outline.Append(mm(OX + x), mm(OY + y))
    z.SetMinThickness(mm(0.25))
    z.SetLocalClearance(mm(0.3))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.5))
    board.Add(z)
    return z


def line(layer, x1, y1, x2, y2, width=0.15):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(x1, y1))
    s.SetEnd(P(x2, y2))
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    board.Add(s)


def box(layer, x1, y1, x2, y2, width=0.15):
    for a, b in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
        line(layer, a[0], a[1], b[0], b[1], width)


MIN_STROKE = 0.15     # thinnest silkscreen line a board house prints reliably


def keepout(x, y, radius):
    """No tracks, vias or copper pour within radius of a mounting hole, on either
    side, so a screw head, nut or metal standoff cannot touch copper."""
    import math
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    layers = pcbnew.LSET()
    layers.AddLayer(F)
    layers.AddLayer(B)
    z.SetLayerSet(layers)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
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


def hole(ref, x, y, m3=False, spacer=None):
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
    HOLES.append((ref, x, y, radius))


def text(s, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0, bold=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(P(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(max(MIN_STROKE, size * (0.2 if bold else 0.15))))
    t.SetTextAngleDegrees(rot)
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    board.Add(t)


# ---------------------------------------------------------------- outline and holes
box(pcbnew.Edge_Cuts, XL, 0, W, H, 0.1)
# Four M3 holes for the carrier's own feet. The two on the left sit as near
# their corners as the block-sensor terminal (top) and the Feather's corner
# (bottom) allow: the bottom one has to stay clear of the Feather so that a
# screwdriver can reach it with the Feather plugged in. The top right one is
# what sets the board's width: it has to clear the cutoff terminal.
for i, (x, y) in enumerate(((XL + 3.6, 4), (W - 4, 4), (XL + 3.5, H - 3.3), (W - 4, H - 4)), 1):
    hole(f"H{i}", x, y, m3=True)

# ---------------------------------------------------------------- ADC breakout, on two sockets
# Breakout corner at (AX, AY). Its analog header is the row nearer the top edge.
AX, AY = 12.0, 14.0
ANALOG_Y, DIGITAL_Y = AY + 2.54, AY + 15.24
COL = [AX + 6.35 + 2.54 * i for i in range(6)]
X_REFP, X_A0, X_A1, X_A2, X_A3, X_REFN = COL
X_3V3, X_GND, X_SCL, X_SDA, X_DRDY, X_RST = COL

SOCKET6 = "BOOMELE 2.54-1*6P (1x6 socket strip, 2.54 mm pitch, 8.5 mm tall, through-hole)"
J1 = place("Connector_PinSocket_2.54mm", "PinSocket_1x06_P2.54mm_Vertical", "J1", "Socket 1x6", COL[0], ANALOG_Y, 90,
           part=SOCKET6, function="ADC analog")
J2 = place("Connector_PinSocket_2.54mm", "PinSocket_1x06_P2.54mm_Vertical", "J2", "Socket 1x6", COL[0], DIGITAL_Y, 90,
           part=SOCKET6, function="ADC power/I2C")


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

# ---------------------------------------------------------------- NTC terminals, top edge, wire entry upward
# Each sensor has two wires. One goes to its input node (NTC0, NTC1). The other
# goes to SGND, the sensors' own ground, which is separate copper from the
# ground plane and meets it at one point only (NT2, just below J4).
# The terminal fitted is a Cixi Kefa KF350-3.5-2P, which the board house
# stocks. The footprint is KiCad's for the Phoenix part the board was first
# drawn around, and is kept because the KF350 drops into it: same 3.50 mm
# pitch, 0.8 mm pins in these 1.2 mm holes (its drawing asks for 1.0 to 1.1,
# so they are a little loose), and a body 7.0 mm long and 6.9 mm deep against
# the footprint's 7.1 x 7.7 mm outline. Its pin row is almost central in the
# body (3.5 mm from one face, 3.4 from the other), where the Phoenix part's is
# well off centre, so the KF350's back overhangs the drawn outline by about a
# third of a millimetre; nothing is within a millimetre of it there. Being
# near-symmetrical also means it can be fitted facing either way, which is why
# each pair of terminals has an arrow and the word WIRE on the silkscreen.
TERM2 = ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal")
T2 = "Cixi Kefa KF350-3.5-2P (2-way screw terminal, 3.5 mm pitch, 24 to 18 AWG, through-hole)"
TV = "Screw terminal 2-way"
TY = 5.2
J3 = place(*TERM2, "J3", TV, 16.0, TY, 180, {1: "NTC0", 2: "SGND"}, part=T2, function="NTC block")
J4 = place(*TERM2, "J4", TV, 25.0, TY, 180, {1: "NTC1", 2: "SGND"}, part=T2, function="NTC oil")

# ---------------------------------------------------------------- sensing network, rev C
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
# Why it is arranged this way:
#  * A3 is the sense input. Firmware 0.3.1 can read A0 - A3 and A1 - A3, so any
#    voltage between the sensors' ground and the converter's own ground drops
#    out of the result. Ref- follows the same node, so the ratio is taken
#    entirely between Ref+ and SGND. Older firmware reads A0 and A1 against the
#    converter's ground and still works, because NT2 ties SGND to it.
#  * Only the excitation current (about 30 uA a sensor) flows in SGND, and it
#    leaves through NT2. Nothing else may connect SGND to ground: no vias.
#  * R9, R10 and R11 stand between the outside world and the converter's pins.
#    The inputs draw nanoamps, so 1 kohm costs microvolts; it limits the current
#    if a bare sensor lead takes a static discharge. C2 and C3 sit on the
#    converter's side of them, straight across the two inputs being measured,
#    and keep radio pickup on the leads out of the conversion. They are C0G, a
#    dielectric that neither ages nor turns vibration into voltage.
#
# Above the socket row: the terminals, the sensor nodes, the two dividers'
# upper ends and the series resistors. Below it, under the breakout: the
# reference filter, the input capacitors and the tie to ground. The sensor
# nodes never pass between socket pins.
R0603 = ("Resistor_SMD", "R_0603_1608Metric")
C0603 = ("Capacitor_SMD", "C_0603_1608Metric")
C0805 = ("Capacitor_SMD", "C_0805_2012Metric")
PREC = "RESI PTFR0603B100KN9 (100 k, 0.1 %, 10 ppm/C thin film, 0603)"
ONE_K = "Uniroyal 0603WAF1001T5E (1 k, 1 %, 0603)"
CAP = "Yageo CC0603KRX7R9BB104 (100 nF, X7R, 50 V, 0603)"
CIN = "Murata GCM1885C1H103GA16D (10 nF, C0G, 50 V, 2 %, 0603)"
BUS_Y = 23.1                                      # the Ref+ node runs along here, under the breakout
RS_Y = 13.1                                       # the row of upright resistors just above the socket
CAP_Y = 20.35                                     # the row of upright capacitors just below it
GAP_X = (X_A3 + X_REFN) / 2                       # Ref+ comes up between the A3 and Ref- pins


def upright(kind, ref, value, x, y, top, bottom, part):
    """An 0603 standing on a socket column; returns its (top, bottom) pad centres."""
    fp = place(*kind, ref, value, x, y, 90, {2: top, 1: bottom}, part=part)
    t, b = pad_xy(fp, 2), pad_xy(fp, 1)
    assert t[1] < b[1], f"{ref} is upside down"
    return t, b


# series resistors and the upper ends, above the row
r9t, r9b = upright(R0603, "R9", "1k", X_A0, RS_Y, "NTC0", "A0", ONE_K)
r10t, r10b = upright(R0603, "R10", "1k", X_A1, RS_Y, "NTC1", "A1", ONE_K)
r3t, r3b = upright(R0603, "R3", "100k 0.1%", X_A2, RS_Y, "NTC1", "REFP", PREC)
r11t, r11b = upright(R0603, "R11", "1k", X_A3, RS_Y, "SGND", "A3", ONE_K)
r8t, r8b = upright(R0603, "R8", "1k", X_REFN, RS_Y, "SGND", "REFN", ONE_K)
R2 = place(*R0603, "R2", "100k 0.1%", X_REFP - 0.825, 11.0, 0, {1: "NTC0", 2: "REFP"}, part=PREC)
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
# sensor's return pad, so the excitation current leaves SGND within a few
# millimetres of where it arrives. (Up to rev C the tie sat beside the ADC's
# ground pin, at the end of a 30 mm run down the left-hand edge.)
SG_Y = 2.4
track("SGND", [(12.5, TY), (12.5, SG_Y), (21.5, SG_Y), (21.5, TY)])
track("SGND", [(21.5, SG_Y), (GAP_X, SG_Y), (GAP_X, 11.2)])
track("SGND", [r11t, (r11t[0], 11.2), (r8t[0], 11.2), r8t])
NT2_Y = 7.4
NT2 = place("NetTie", "NetTie-2_SMD_Pad0.5mm", "NT2", "SGND-GND", 22.0, NT2_Y, 0, {1: "SGND", 2: "GND"})
nt2s, nt2g = pad_xy(NT2, 1), pad_xy(NT2, 2)
assert abs(nt2s[0] - 21.5) < 0.01 and nt2g[0] > nt2s[0], "NT2 is the wrong way round"
track("SGND", [(21.5, TY), nt2s])
track("GND", [nt2g, (23.6, NT2_Y)]); via("GND", 23.6, NT2_Y)

# under the breakout: input capacitors across A0 - A3 and A1 - A3
c2t, c2b = upright(C0603, "C2", "10nF C0G", X_A0, CAP_Y, "A0", "A3", CIN)
c3t, c3b = upright(C0603, "C3", "10nF C0G", X_A1, CAP_Y, "A1", "A3", CIN)
c6t, c6b = upright(C0603, "C6", "100nF", X_REFN, CAP_Y, "REFN", "REFP", CAP)
for (x, y), name in ((c2t, "A0"), (c3t, "A1"), (c6t, "REFN")):
    track(name, [(x, ANALOG_Y), (x, y)])
track("A3", [c2b, c3b, (X_A3, c3b[1]), (X_A3, ANALOG_Y)])
# A2 is a spare input, brought to a test pad.
TP2 = place("TestPoint", "TestPoint_Pad_D1.5mm", "TP2", "A2", X_A2, 20.0, 0, {1: "A2"})
track("A2", [(X_A2, ANALOG_Y), (X_A2, 20.0)])
# reference filter: 3.3 V -> R1 -> Ref+, 10 uF to ground, 100 nF straight across Ref+ and Ref-
R1 = place(*R0603, "R1", "100R", X_REFP, 25.3, 90, {1: "3V3", 2: "REFP"}, part="Uniroyal 0603WAF1000T5E (100 ohm, 1 %, 0603)")
C1 = place(*C0805, "C1", "10uF", 26.5, 24.9, 0, {1: "REFP", 2: "GND"}, part="Samsung CL21B106KAYQNNE (10 uF, X7R, 25 V, 0805)")
r1_top = min((pad_xy(R1, 1), pad_xy(R1, 2)), key=lambda p: p[1])
r1_bot = max((pad_xy(R1, 1), pad_xy(R1, 2)), key=lambda p: p[1])
assert R1.FindPadByNumber("2").GetPosition().y < R1.FindPadByNumber("1").GetPosition().y, "R1 is upside down"
c1p, c1g = pad_xy(C1, 1), pad_xy(C1, 2)
track("REFP", [(X_REFP, ANALOG_Y), (X_REFP, BUS_Y), r1_top])
track("REFP", [(X_REFP, BUS_Y), (GAP_X, BUS_Y)])
track("REFP", [(c1p[0], BUS_Y), c1p])
track("REFP", [(GAP_X, c6b[1]), c6b])
track("3V3", [r1_bot, (X_3V3, DIGITAL_Y)])
track("GND", [c1g, (c1g[0] + 1.5, c1g[1])]); via("GND", c1g[0] + 1.5, c1g[1])

# ---------------------------------------------------------------- the Feather, on two sockets (rev E)
# The Feather plugs in by its own header pins, USB end toward the left-hand
# edge, component side up. Positions are from Adafruit's board file for the
# Feather STM32F405 Express (50.80 x 22.86 mm; that file's y axis runs the
# other way, so its y = 21.59 row is the upper one here):
#   12-pin row, 1.27 mm in from the upper edge, pins at 16.51 ... 44.45 mm
#     from the USB end:  BAT EN USB 13 12 11 10 9 6 5 SCL SDA
#   16-pin row, 1.27 mm in from the lower edge, pins at 6.35 ... 44.45 mm:
#     RST 3V 3V GND A0 A1 A2 A3 A4 A5 SCK MO MI RX TX B0
# Arduino pin 6 is PC6 and Wire is PB7/PB6 in the core's FEATHER_F405 variant;
# in the board file those are the header's "6", "SDA" and "SCL", and SDA/SCL
# are the same two nets as the Feather's STEMMA QT socket.
#
# Seven contacts are used. Everything else on the Feather lands on a socket
# contact that goes nowhere.
#   3V  -> 3V3: the carrier's 3.3 V, which also feeds the ADC breakout through J2
#   GND -> GND
#   SDA, SCL -> the I2C lines that already ran from the ADC breakout to U1
#   6   -> GATE_IN: the heater signal, into R5 and R6 as before
#   USB -> VUSB: the cable's 5 V, brought to two unfitted pads (J12) and nothing else
# Only one of the Feather's two 3V pins is connected, the one beside GND. With
# both connected, a Feather plugged in one pin toward its USB end would put its
# ground pin on a contact joined to its own 3.3 V: a dead short of its
# regulator. With one, every one-pin misfit is harmless (see the README).
FX, FY = 7.0, 36.5                                   # Feather corner, USB end at the left
F_TOP_Y, F_BOT_Y = FY + 1.27, FY + 21.59
F_TOP = {name: FX + 16.51 + 2.54 * i for i, name in enumerate(
    ("BAT", "EN", "USB", "13", "12", "11", "10", "9", "6", "5", "SCL", "SDA"))}
F_BOT = {name: FX + 6.35 + 2.54 * i for i, name in enumerate(
    ("RST", "3Va", "3V", "GND", "A0", "A1", "A2", "A3", "A4", "A5", "SCK", "MO", "MI", "RX", "TX", "B0"))}
J10 = place("Connector_PinSocket_2.54mm", "PinSocket_1x12_P2.54mm_Vertical", "J10", "Socket 1x12", F_TOP["BAT"], F_TOP_Y, 90,
            part="HCTL PM254-1-12-Z-8.5 (1x12 socket strip, 2.54 mm pitch, 8.5 mm tall, through-hole)", function="Feather, short row")
J11 = place("Connector_PinSocket_2.54mm", "PinSocket_1x16_P2.54mm_Vertical", "J11", "Socket 1x16", F_BOT["RST"], F_BOT_Y, 90,
            part="HCTL PM254-1-16-Z-8.5 (1x16 socket strip, 2.54 mm pitch, 8.5 mm tall, through-hole)", function="Feather, long row")
F_NETS = {"USB": "VUSB", "6": "GATE_IN", "SCL": "SCL", "SDA": "SDA", "3V": "3V3", "GND": "GND"}
assign_by_position(J10, [(x, F_NETS.get(name, "")) for name, x in F_TOP.items()])
assign_by_position(J11, [(x, F_NETS.get(name, "")) for name, x in F_BOT.items()])

# ---------------------------------------------------------------- the MOSFET driver breakout: where it lies and which way it faces (rev F)
# The driver stands on its short end beside the ADC breakout, so that the two
# heater wires pushed into its terminal block leave over the carrier's top
# edge, alongside the sensor leads: everything that goes to the stage leaves
# the board together.
#
# Which end of the breakout the wires go in at is read from Adafruit's board
# file, not from a board in hand. The terminal block (a WAGO 2060-402) lies
# along the breakout's length between its two mounting holes, with one end
# 1.1 mm from the breakout's short edge at the holed end and the other end in
# the middle of the board, facing the MOSFET and the JST socket. A wire can
# only reach it from the holed end, so that end points at the top edge.
#
# If the real board turns out to take its wires at the other end (the end with
# the white JST socket), change the one word below from "holes" to "jst". The
# breakout is then drawn turned end for end, its socket moves to its other
# long edge, and every track that goes to it follows. Both ways round pass the
# design-rule check.
# Confirmed on the builder's own driver board, 2026-12-19: the wires go in at
# the end with the mounting holes.
DRIVER_WIRES_ENTER = "holes"
DX, DY = 41.0, 1.0                                   # top-left corner of the breakout as it lies here: 17.78 wide, 25.40 tall
DRV_W, DRV_H = 17.78, 25.40


def drv(ex, ey):
    """Where a point on the driver breakout lands on the carrier. (ex, ey) are
    Adafruit's board-file coordinates: millimetres from the breakout's corner,
    x along its 25.4 mm length (the mounting holes are at x = 22.86), y up.
    The breakout is seen from above, parts up, so it is turned, never mirrored."""
    if DRIVER_WIRES_ENTER == "holes":
        return DX + DRV_W - ey, DY + DRV_H - ex          # a quarter turn anticlockwise: the holed end at the top
    if DRIVER_WIRES_ENTER == "jst":
        return DX + ey, DY + ex                          # a quarter turn clockwise: the JST end at the top
    sys.exit('DRIVER_WIRES_ENTER must be "holes" or "jst"')


def assign_by_xy(fp, wanted):
    """Give each pad the net listed for the position it actually landed on."""
    for pad in fp.Pads():
        x, y = pcbnew.ToMM(pad.GetPosition().x) - OX, pcbnew.ToMM(pad.GetPosition().y) - OY
        match = [name for (px, py), name in wanted if abs(px - x) < 0.05 and abs(py - y) < 0.05]
        if len(match) != 1:
            sys.exit(f"{fp.GetReference()}: pad at ({x:.2f}, {y:.2f}) matches {match}")
        if match[0]:
            pad.SetNet(net(match[0]))


# The breakout's 4-pin header (JP3 in the board file) is 1.905 mm in from one
# long edge, with pins at 8.89, 11.43, 13.97 and 16.51 mm along it: ground,
# supply, signal, switched output. Stood on end, that row is a column.
D_GND, D_VIN, D_SIG, D_OUT = (drv(8.89 + 2.54 * i, 1.905) for i in range(4))
assert len({round(p[0], 3) for p in (D_GND, D_VIN, D_SIG, D_OUT)}) == 1, "the driver's header is not a column"
DRV_X = D_GND[0]
# The socket is turned so that its own pin 1 is the ground pin, whichever way
# up the column runs: the parts list and the netlist then read the same as before.
J7 = place("Connector_PinSocket_2.54mm", "PinSocket_1x04_P2.54mm_Vertical", "J7", "Socket 1x4", DRV_X, D_GND[1],
           0 if D_GND[1] < D_OUT[1] else 180,
           part="BOOMELE 2.54-1*4P (1x4 socket strip, 2.54 mm pitch, 8.5 mm tall, through-hole)", function="MOSFET driver")
assign_by_xy(J7, [(D_GND, "PGND"), (D_VIN, "VHEAT"), (D_SIG, "GATE_OUT"), (D_OUT, "")])
assert [J7.FindPadByNumber(str(n)).GetNetname() for n in (1, 2, 3, 4)] == ["PGND", "VHEAT", "GATE_OUT", ""], "J7's pins are out of order"

# ---------------------------------------------------------------- the strip down the right-hand side: cutoff, shunt, monitor, fuse, supply
# Heater current runs  SUPPLY + -> fuse -> shunt -> CUTOFF terminals -> driver V+
# and comes back through the power ground to SUPPLY -.
#
# The cutoff terminals are on the top edge beside the driver, because the
# thermal switch they are for sits on the stage with the heater and the
# sensors. The supply terminals are on the right-hand edge, lower down.
J8 = place(*TERM2, "J8", TV, 65.4, TY, 180, {1: "VHEAT", 2: "VSENSE"}, part=T2, function="CUTOFF")
J6 = place(*TERM2, "J6", TV, W - 5.2, 46.5, 90, {1: "SUP+", 2: "PGND"}, part=T2, function="SUPPLY")
j8out, j8in = pad_xy(J8, 1), pad_xy(J8, 2)
j6p, j6n = pad_xy(J6, 1), pad_xy(J6, 2)
assert j8in[0] < j8out[0] and j6n[1] < j6p[1], "the supply-side terminals are not oriented as expected"
# From the cutoff terminal to the driver: down, west past the terminal's other
# pad, and along the driver's supply pin's own row to the pin. On the front, so
# the power-ground pour on the back stays whole.
VH_X = 60.75                                         # between the driver's post and the cutoff terminal
track("VHEAT", [j8out, (j8out[0], 10.5), (VH_X, 10.5), (VH_X, D_VIN[1]), D_VIN], PWR)
# The fuse is there for a wiring short on a stiff supply. It holds 1.5 A and
# trips at 3 A, which leaves room for the 0.9 A or so the stage needs to reach
# gallium's melting point (the 1.1 A part fitted first was too close). It does not
# protect against a MOSFET stuck on (that current is the normal current): the
# thermal cutoff does.
LANE_X = 67.55                                       # the shunt's load side, straight down from the top edge
RS = place("Resistor_SMD", "R_1206_3216Metric", "R7", "0R05 1%", LANE_X + 1.4625, 32.75, 0, {1: "VSENSE", 2: "VFUSE"},
           part="TA-I RLM12FTCMR050 (50 milliohm, 1 %, 1 W, 1206 current-sense resistor)")
rs_load, rs_src = pad_xy(RS, 1), pad_xy(RS, 2)
assert rs_load[0] < rs_src[0] and abs(rs_load[0] - LANE_X) < 0.01, "R7 is the wrong way round"
F1 = place("Fuse", "Fuse_1812_4532Metric", "F1", "PTC 1.5A", 71.3, 37.3, 270, {1: "VFUSE", 2: "SUP+"},
           part="Bourns MF-MSMF150/24X-2 (resettable fuse, 1.5 A hold, 3 A trip, 24 V, 1812)")
f1in, f1out = pad_xy(F1, 1), pad_xy(F1, 2)
assert f1in[1] < f1out[1], "F1 is upside down"
# Load side of the shunt up to the cutoff terminal: over the top of the
# terminal's other pad and down its east side, so it never crosses the track to
# the driver.
track("VSENSE", [j8in, (j8in[0], 2.0), (LANE_X, 2.0), rs_load], PWR)
track("VFUSE", [rs_src, (rs_src[0], f1in[1]), f1in], PWR)
SUP_X = 73.9                                         # past the supply terminal's ground screw, on its outer side
track("SUP+", [f1out, (SUP_X, f1out[1]), (SUP_X, j6p[1]), j6p], PWR)

# ---------------------------------------------------------------- current monitor (INA226) on the heater supply
# Pins: 1 A1, 2 A0, 3 ALERT, 4 SDA, 5 SCL, 6 VS, 7 GND, 8 VBUS, 9 IN-, 10 IN+.
# A1 low and A0 high make its address 0x41; the ADC already has 0x40.
UX, UY = 63.2, 33.0
U1 = place("Package_SO", "MSOP-10_3x3mm_P0.5mm", "U1", "INA226", UX, UY, 0,
           {1: "GND", 2: "3V3", 4: "SDA", 5: "SCL", 6: "3V3", 7: "GND", 8: "VSENSE", 9: "VSENSE", 10: "VFUSE"},
           part="Texas Instruments INA226AIDGSR")
u = {n: pad_xy(U1, n) for n in range(1, 11)}
assert u[1][0] < u[10][0] and u[1][1] < u[5][1], "U1 is not oriented as the routing expects"
# Kelvin sense lines. The two for the load side go straight across into the
# shunt's near pad. The one for the supply side has to get past the heavy track
# that comes down onto that pad from the cutoff terminal, so it ducks under it
# on the back of the board for 4 mm and comes up above the shunt's far pad. It
# carries microamps.
KV_X, KV_Y = 66.0, 30.4
track("VSENSE", [u[9], (rs_load[0] - 0.25, u[9][1])], KELVIN)
track("VSENSE", [u[8], (rs_load[0] - 0.25, u[8][1])], KELVIN)
track("VFUSE", [u[10], (KV_X, u[10][1]), (KV_X, KV_Y)], KELVIN)
via("VFUSE", KV_X, KV_Y)
track("VFUSE", [(KV_X, KV_Y), (rs_src[0], KV_Y)], KELVIN, B)
via("VFUSE", rs_src[0], KV_Y)
track("VFUSE", [(rs_src[0], KV_Y), rs_src], KELVIN)
track("GND", [u[1], (u[1][0], u[1][1] - 1.4)], KELVIN); via("GND", u[1][0], u[1][1] - 1.4)
track("GND", [u[7], (UX, u[7][1])], KELVIN); via("GND", UX, u[7][1])

# ---------------------------------------------------------------- I2C and 3.3 V: ADC breakout, Feather, current monitor
# 3.3 V leaves the ADC's pin on the back of the board to get past the two I2C
# lines on its way east. The Feather's SCL and SDA pins sit just below those
# two lines, SCL to the west, so SCL comes down to its pin and carries on to
# the monitor from there, underneath the Feather; SDA then has a clear drop to
# its own pin and keeps its run east.
Y_3V3, Y_SDA, Y_SCL = 33.0, 34.2, 35.4            # clear of the ADC breakout's spare holes
X_3V3R, X_SDAR, X_SCLR = 57.0, 58.2, 59.4          # where each turns toward U1
Y_SCL_LOW = 40.2                                   # SCL's run east, below the Feather's upper socket
track("3V3", [(X_3V3, DIGITAL_Y), (X_3V3, Y_3V3), (28.0, Y_3V3)], SIG, B)
via("3V3", 28.0, Y_3V3)
track("3V3", [(28.0, Y_3V3), (X_3V3R, Y_3V3)])
track("3V3", [(X_3V3R, Y_3V3), (X_3V3R, u[2][1]), u[2]], KELVIN)
track("SDA", [(X_SDA, DIGITAL_Y), (X_SDA, Y_SDA), (X_SDAR, Y_SDA)])
track("SDA", [(X_SDAR, Y_SDA), (X_SDAR, u[4][1]), u[4]], KELVIN)
track("SDA", [(F_TOP["SDA"], Y_SDA), (F_TOP["SDA"], F_TOP_Y)])
track("SCL", [(X_SCL, DIGITAL_Y), (X_SCL, Y_SCL), (F_TOP["SCL"], Y_SCL), (F_TOP["SCL"], F_TOP_Y)])
track("SCL", [(F_TOP["SCL"], F_TOP_Y), (F_TOP["SCL"], Y_SCL_LOW), (X_SCLR, Y_SCL_LOW), (X_SCLR, u[5][1]), u[5]], KELVIN)
# 3.3 V from the Feather: straight up the front from its 3V pin to the ADC
# breakout's supply pin, west of everything else.
track("3V3", [(F_BOT["3V"], F_BOT_Y), (F_BOT["3V"], 44.0), (X_3V3, 44.0), (X_3V3, DIGITAL_Y)])
# 3.3 V to the monitor's supply pin on its far side, by way of the back of the board
C5 = place(*C0603, "C5", "100nF", u[6][0] - 0.82, UY + 4.0, 0, {1: "GND", 2: "3V3"}, part=CAP)
c5v, c5g = pad_xy(C5, 2), pad_xy(C5, 1)
TAP_X = 55.0                                       # where the hop leaves the 3.3 V line
track("3V3", [u[6], (u[6][0], UY + 5.4)], KELVIN)
via("3V3", u[6][0], UY + 5.4)
via("3V3", TAP_X, Y_3V3)
track("3V3", [(TAP_X, Y_3V3), (TAP_X, UY + 5.4), (u[6][0], UY + 5.4)], SIG, B)
track("GND", [c5g, (c5g[0] - 1.2, c5g[1])]); via("GND", c5g[0] - 1.2, c5g[1])

# ---------------------------------------------------------------- the gate signal
# From the Feather's pin 6 through R5 (330 ohm in series) to the driver's
# signal pin, with R6 (100 k) holding it low while the Feather is in reset.
# The I2C lines to the monitor run east-west between the Feather and the
# driver, so the signal leaves the Feather's own socket pin on the back of the
# board, passes under them, and comes up just below the driver. From there it
# is on the front all the way: up between the driver's two lower posts and
# along the signal pin's own row.
GATE_Y = 31.3
GATE_X = F_TOP["6"]
via("GATE_IN", GATE_X, GATE_Y)
track("GATE_IN", [(GATE_X, F_TOP_Y), (GATE_X, GATE_Y)], SIG, B)
R6 = place(*R0603, "R6", "100k", GATE_X, GATE_Y - 2.0, 270, {1: "GND", 2: "GATE_IN"}, part="Uniroyal 0603WAF1003T5E (100 k, 1 %, 0603)")
r6g, r6in = pad_xy(R6, 1), pad_xy(R6, 2)
assert r6g[1] < r6in[1], "R6 is upside down"
R5 = place(*R0603, "R5", "330R", GATE_X + 3.8, GATE_Y, 0, {1: "GATE_IN", 2: "GATE_OUT"}, part="Uniroyal 0603WAF3300T5E (330 ohm, 1 %, 0603)")
track("GATE_IN", [(GATE_X, GATE_Y), r6in])
track("GATE_IN", [(GATE_X, GATE_Y), pad_xy(R5, 1)])
track("GND", [r6g, (r6g[0] - 1.35, r6g[1])]); via("GND", r6g[0] - 1.35, r6g[1])
GATE_UP_X = DX + DRV_W / 2 + 1.0                     # between the two lower posts' keep-outs
track("GATE_OUT", [pad_xy(R5, 2), (GATE_UP_X, GATE_Y), (GATE_UP_X, D_SIG[1]), D_SIG])
# The USB cable's 5 V, for a possible add-on later (an isolated supply for the
# heater fed from USB, say). It goes to an unfitted two-pin header position by
# the bottom edge and connects to nothing else. It comes straight from the
# Feather's USB pin: no fuse, no switch.
J12 = place("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", "J12", "5V USB", 61.5, 61.5, 90)
assign_by_position(J12, [(61.5, "VUSB"), (64.04, "GND")])
J12.Models().clear()                                 # nothing is fitted there, so the 3D view shows bare pads
VUSB_Y = 55.5
track("VUSB", [(F_TOP["USB"], F_TOP_Y), (F_TOP["USB"], VUSB_Y), (61.5, VUSB_Y), (61.5, 61.5)], 0.5)

# ---------------------------------------------------------------- the two grounds, and the one place they meet
# The power ground (PGND) carries the heater's return current between the
# driver's ground pin and the supply terminal. It is the copper under the
# driver and down the right-hand strip. Everything else is the ground plane
# (GND): under the ADC breakout, the Feather and the monitor. The boundary
# runs down between the two breakouts, 2 mm clear of the ADC's outline, then
# along under the driver's lower edge and down beside the monitor. The two
# pours are joined by NT1 and nowhere else.
SPLIT_X, SPLIT_Y, STRIP_X = 39.35, 27.15, 66.65      # between the breakouts; below the driver; beside the monitor
NT1 = place("NetTie", "NetTie-2_SMD_Pad0.5mm", "NT1", "GND-PGND", STRIP_X, 52.0, 0, {1: "GND", 2: "PGND"})
track("GND", [pad_xy(NT1, 1), (STRIP_X - 1.3, 52.0)]); via("GND", STRIP_X - 1.3, 52.0)
track("PGND", [pad_xy(NT1, 2), (STRIP_X + 1.3, 52.0)]); via("PGND", STRIP_X + 1.3, 52.0)
G = 0.25                                             # half the gap between the two pours
zone_poly("GND", B, [(XL + 0.6, 0.6), (SPLIT_X - G, 0.6), (SPLIT_X - G, SPLIT_Y + G), (STRIP_X - G, SPLIT_Y + G),
                     (STRIP_X - G, H - 0.6), (XL + 0.6, H - 0.6)])
zone_poly("PGND", B, [(SPLIT_X + G, 0.6), (W - 0.6, 0.6), (W - 0.6, H - 0.6), (STRIP_X + G, H - 0.6),
                      (STRIP_X + G, SPLIT_Y - G), (SPLIT_X + G, SPLIT_Y - G)], solid=True)

# ---------------------------------------------------------------- mounting for the other two boards
# The two breakouts are held by their soldered pins in the sockets; nothing is
# screwed through them. The driver rests on four posts, one near each corner
# (one screw each, from under the carrier). H5 and H6 sit under the breakout's
# own two holes. H15 and H16 mirror them at the other end, where the breakout
# has no holes: from Adafruit's board file its underside there is bare board
# (the JST socket, the LEDs and their resistors are all surface-mount parts on
# the top face), so it simply lies on the posts. The Feather is held by its
# two sockets and has no posts.
DRV_HOLES = {"H5": drv(22.86, 2.54), "H6": drv(22.86, 15.24)}
DRV_RESTS = {"H15": drv(2.54, 2.54), "H16": drv(2.54, 15.24)}
for ref, (x, y) in {**DRV_HOLES, **DRV_RESTS}.items():
    hole(ref, x, y)
# Four spare holes under the ADC breakout's own; the sockets under both of its
# long edges already support it. Each is in line with a socket and
# only 3.81 mm from its end pin, so the socket's plastic starts 2.54 mm from the
# hole centre. A 4 mm round spacer clears it by 0.54 mm; a 4.5 mm hexagon clears
# by 0.29 mm with a flat toward the socket and touches with a corner toward it;
# 5 mm does not fit. The nearest socket pad is 2.96 mm from the hole centre, so
# the hardware here should be nylon.
ADC_SPACER = 4.0
for i, (dx, dy) in enumerate(((2.54, 2.54), (2.54, 15.24), (22.86, 2.54), (22.86, 15.24)), 11):
    hole(f"H{i}", AX + dx, AY + dy, spacer=ADC_SPACER)

# ---------------------------------------------------------------- silkscreen
# Terminal labels stay readable with everything fitted. The outlines, board
# names and socket pin names end up underneath the plugged-in boards: they are
# there for the moment of fitting, to be matched against the names printed on
# each breakout.
SILK = pcbnew.F_SilkS
# The breakout's outline. Its top edge is left open over the row of resistors
# that stand just above the analog socket, so no ink lands on their pads.
for a, b in (((AX, AY), (X_REFP - 0.9, AY)), ((X_REFN + 0.9, AY), (AX + 25.4, AY)),
             ((AX + 25.4, AY), (AX + 25.4, AY + 17.78)), ((AX + 25.4, AY + 17.78), (AX, AY + 17.78)), ((AX, AY + 17.78), (AX, AY))):
    line(SILK, a[0], a[1], b[0], b[1])
text("ADC BREAKOUT", 24.4, 22.15, 0.8)
text("ANALOG >", 7.7, ANALOG_Y, 0.9)                       # these two stay visible with the breakout fitted
text("POWER >", 7.7, DIGITAL_Y, 0.9)
for x, name in zip(COL, ("R+", "A0", "A1", "A2", "A3", "R-")):
    text(name, x, 18.5, 0.8)
for x, name in zip(COL, ("VIN", "GND", "SCL", "SDA", "DR", "RST")):
    text(name, x, 27.2, 0.8)
# Where the breakout's two Qwiic sockets sit, on its short edges.
for qx, qy in ((3.17, 17.78 - 8.64), (22.23, 17.78 - 8.89)):
    box(SILK, AX + qx - 2.4, AY + qy - 3.0, AX + qx + 2.4, AY + qy + 3.0)
# The driver's outline as it stands on the carrier, what it rests on, and the
# names of its four header pins beside the socket they go into.
box(SILK, DX, DY, DX + DRV_W, DY + DRV_H)
DRV_CX = DX + DRV_W / 2
text("MOSFET DRIVER", DRV_CX, DY + 6.9, 0.9)
text("4 posts, no screws", DRV_CX, DY + 19.4, 0.8)
name_x = DRV_X + (-2.9 if DRV_X > DRV_CX else 2.9)         # on the inner side of the socket
for (x, y), name in ((D_GND, "GND"), (D_VIN, "V+"), (D_SIG, "SIG"), (D_OUT, "OUT")):
    text(name, name_x, y, 0.8)
for x, y in DRV_RESTS.values():                             # beside each of the two posts that have no hole above them
    text("REST", x + (3.3 if x < DRV_CX else -3.3), y, 0.8)
# The Feather's outline. Its long edges are left open where the two sockets'
# own outlines run, which lie almost on top of them.
FR, FB = FX + 50.8, FY + 22.86
for a, b in (((FX, FY), (FX, FB)), ((FR, FY), (FR, FB)),
             ((FX, FY), (F_TOP["BAT"] - 1.9, FY)), ((F_TOP["SDA"] + 1.9, FY), (FR, FY)),
             ((FX, FB), (F_BOT["RST"] - 1.9, FB)), ((F_BOT["B0"] + 1.9, FB), (FR, FB))):
    line(SILK, a[0], a[1], b[0], b[1])
text("FEATHER", FX + 25.4, FY + 9.6, 1.2)
text("pins down, parts up", FX + 25.4, FY + 12.0, 0.8)
text("USB", FX + 2.0, FY + 11.4, 1.0, rot=90, bold=True)
text("USB THIS END", 5.0, FY + 11.4, 1.0, rot=90, bold=True)      # outside the outline: still readable with the Feather fitted
for name, label in (("USB", "5V"), ("6", "6"), ("SCL", "SCL"), ("SDA", "SDA")):
    text(label, F_TOP[name], F_TOP_Y + 2.4, 0.8)
for name, label in (("3V", "3V"), ("GND", "GND")):
    text(label, F_BOT[name], F_BOT_Y - 2.3, 0.8)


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
arrow(28.2, 7.6, 28.2, 1.2)                          # and to their right
text("WIRE", 29.8, 4.6, 0.8, rot=90)
arrow(DX - 1.4, 7.6, DX - 1.4, 1.2)                  # beside the driver: its heater wires leave over the top edge too
text("HEATER", DX - 2.9, 4.6, 0.8, rot=90)
arrow(68.75, 9.2, 68.75, 1.2)                        # beside the cutoff terminal
text("WIRE", 71.6, 9.4, 0.8)
arrow(69.0, 49.7, W - 0.9, 49.7)                     # below the supply terminal
text("WIRE", 72.3, 50.9, 0.8)
text("NTC BLOCK", 12.9, 9.9, 0.8)
text("NTC OIL", 23.4, 9.3, 0.8)
text("SUPPLY", 71.6, 52.5, 0.9)
text("-", 66.2, j6n[1], 1.2, bold=True)          # each sign beside its own screw
text("+", 66.3, j6p[1], 1.2, bold=True)
text("THERMAL CUTOFF", 65.2, 12.7, 0.8)
text("link if unused", 65.2, 14.2, 0.8)
text("5V", 61.5, 59.0, 0.8)                         # the unfitted pads for the USB cable's 5 V
text("GND", 64.04, 59.0, 0.8)
text("USB 5V, not fitted", 62.8, 64.3, 0.8)
text(f"AutoOPTICS carrier rev {REV}", 30.0, 63.6, 1.0)

# ---------------------------------------------------------------- finish
# Library footprints draw their outlines with a 0.12 mm line; bring them up to
# the same minimum as the labels.
for fp in board.GetFootprints():
    for item in fp.GraphicalItems():
        if item.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and isinstance(item, pcbnew.PCB_SHAPE):
            if item.GetWidth() < mm(MIN_STROKE):
                item.SetWidth(mm(MIN_STROKE))
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
out = os.path.join(HERE, "carrier.kicad_pcb")
pcbnew.SaveBoard(out, board)
import json
project = {
    "board": {"design_settings": {"rules": {
        "min_clearance": 0.15, "min_track_width": 0.2, "min_via_diameter": 0.6,
        "min_through_hole_diameter": 0.3, "min_copper_edge_clearance": 0.4,
        "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25, "min_via_annular_width": 0.13,
        "min_text_height": 0.8, "min_text_thickness": MIN_STROKE}}},
    "net_settings": {"classes": [{
        "name": "Default", "clearance": 0.15, "track_width": 0.25,
        "via_diameter": 0.6, "via_drill": 0.3,
        "bus_width": 12, "wire_width": 6, "diff_pair_gap": 0.25, "diff_pair_width": 0.2,
        "diff_pair_via_gap": 0.25, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
        "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}],
        "meta": {"version": 3}},
    "meta": {"filename": "carrier.kicad_pro", "version": 3},
}
with open(os.path.join(HERE, "carrier.kicad_pro"), "w") as f:
    json.dump(project, f, indent=2)
# Parts list and placement lists. The first four columns of the parts list and
# the five of the placement list are the layout board houses with an assembly
# service take. Identical parts share one line, whatever they are used for.
import csv
os.makedirs(os.path.join(HERE, "fab"), exist_ok=True)


def ref_order(ref):
    letters = ref.rstrip("0123456789")
    return letters, int(ref[len(letters):])


# Board-house (LCSC / JLCPCB) numbers, looked up on 2026-12-18 and 19. Stock
# changes, so check each one on the quote page. The factory fits everything on
# this list, the sockets and screw terminals included. C2897375 (the 12-way
# socket) was seen on jlcpcb.com only.
LCSC = {
    "C1": "C3039694", "C2": "C20042067", "C3": "C20042067", "C5": "C14663", "C6": "C14663",
    "F1": "C78695", "R1": "C22775", "R2": "C394537", "R3": "C394537", "R5": "C23138",
    "R6": "C25803", "R7": "C912768", "R8": "C21190", "R9": "C21190", "R10": "C21190", "R11": "C21190",
    "U1": "C49851",
    "J1": "C40877", "J2": "C40877", "J7": "C2718488", "J10": "C2897375", "J11": "C2897379",
    "J3": "C474892", "J4": "C474892", "J6": "C474892", "J8": "C474892",
}
through_hole = {fp.GetReference() for fp in board.GetFootprints() if fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE}
groups = {}
for ref, (value, footprint, part, function) in PARTS.items():
    groups.setdefault((part, footprint), {"value": value, "refs": []})["refs"].append(ref)
# One parts list and one placement list, covering everything the factory
# fits. They must list exactly the same parts: a part in one and not the other
# makes the board house's order form warn that it "won't be assembled".
def write_bom(name):
    with open(os.path.join(HERE, "fab", name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Part", "Mounting", "Used for"])
        for (part, footprint), g in sorted(groups.items(), key=lambda item: ref_order(sorted(item[1]["refs"], key=ref_order)[0])):
            refs = sorted(g["refs"], key=ref_order)
            used = "; ".join(f"{r} {PARTS[r][3]}" for r in refs if PARTS[r][3])
            w.writerow([g["value"], ",".join(refs), footprint, LCSC.get(refs[0], ""), part,
                        "through-hole" if refs[0] in through_hole else "surface-mount", used])


write_bom("bom.csv")


# Board-house rotation corrections. A placement file gives each part's angle,
# but the angle only means something relative to how the part lies in the
# assembler's own library, and for small-outline chips JLCPCB's zero is a
# quarter turn away from KiCad's. The table that KiCad users share for this
# (matthewlai/JLCKicadTools, cpl_rotations_db.csv) adds 270 degrees for
# VSSOP-10, SOIC, TSSOP and their relatives, which is the family U1's package
# belongs to (TI's DGS package is a VSSOP-10; KiCad draws it under the name
# MSOP-10). This changes only the number written to placement.csv, never the
# board. It is a correction taken from that table, not one confirmed against
# JLCPCB's own drawing of the part, so the order form's preview still has to
# be looked at: see "Ordering" in the README. Two-pad parts need nothing.
#
# The sockets and screw terminals are given at the middle of their bodies.
# JLCPCB draws a single-row socket strip a quarter turn from the way KiCad
# does: the builder's first preview (2026-12-19) showed every strip lying
# across its row of holes, in the right place but turned 90 degrees. So
# sockets get a quarter turn here too; a strip is the same either way round,
# so the sign does not matter. The screw terminals came out right in that
# preview (wire entry toward the board edge) and are left as KiCad has them.
# Their direction is still worth a look in the preview, since they will go in
# either way round.
BOARD_HOUSE_ROTATION = {"MSOP-10_3x3mm_P0.5mm": 270, "PinSocket_1x": 90}


def board_house_turn(footprint):
    for prefix, turn in BOARD_HOUSE_ROTATION.items():
        if footprint.startswith(prefix):
            return turn
    return 0


def write_placement(name):
    with open(os.path.join(HERE, "fab", name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for fp in sorted(board.GetFootprints(), key=lambda fp: ref_order(fp.GetReference())):
            ref = fp.GetReference()
            if ref not in PARTS:
                continue
            hand = ref in through_hole
            c = fp.GetBoundingBox(False).GetCenter() if hand else fp.GetPosition()
            turn = board_house_turn(PARTS[ref][1])
            w.writerow([ref, f"{pcbnew.ToMM(c.x):.3f}mm", f"{-pcbnew.ToMM(c.y):.3f}mm", "Top",
                        f"{(fp.GetOrientationDegrees() + turn) % 360:.0f}"])


write_placement("placement.csv")
print("wrote", out)
print("footprints", len(board.GetFootprints()), "tracks+vias", len(board.GetTracks()), "nets", board.GetNetCount())
