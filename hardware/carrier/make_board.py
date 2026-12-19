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

Coordinates are millimetres from the board's top-left corner, y downwards.
"""
import os
import sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
REV = "C"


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
W, H = 92.0, 66.0             # board size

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
box(pcbnew.Edge_Cuts, 0, 0, W, H, 0.1)
for i, (x, y) in enumerate(((4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4)), 1):
    hole(f"H{i}", x, y, m3=True)

# ---------------------------------------------------------------- ADC breakout, on two sockets
# Breakout corner at (AX, AY). Its analog header is the row nearer the top edge.
AX, AY = 12.0, 14.0
ANALOG_Y, DIGITAL_Y = AY + 2.54, AY + 15.24
COL = [AX + 6.35 + 2.54 * i for i in range(6)]
X_REFP, X_A0, X_A1, X_A2, X_A3, X_REFN = COL
X_3V3, X_GND, X_SCL, X_SDA, X_DRDY, X_RST = COL

SOCKET6 = "1x6 socket strip, 2.54 mm pitch, 8.5 mm tall, through-hole"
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
# ground plane and meets it at one point only (NT2, further down).
TERM2 = ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal")
T2 = "Phoenix Contact PT 1,5/2-3,5-H (1984617), 2-way screw terminal, 3.5 mm pitch, through-hole"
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
# the sensors' ground: the two return terminals joined above their pads, then
# east to R11 and R8 (the sense taps, which carry no current), and down the
# left-hand edge to its one tie to the ground plane beside the ADC's ground pin
SG_Y = 2.4
SG_X = 10.8
track("SGND", [(12.5, TY), (12.5, SG_Y), (21.5, SG_Y), (21.5, TY)])
track("SGND", [(21.5, SG_Y), (GAP_X, SG_Y), (GAP_X, 11.2)])
track("SGND", [r11t, (r11t[0], 11.2), (r8t[0], 11.2), r8t])
NT2 = place("NetTie", "NetTie-2_SMD_Pad0.5mm", "NT2", "SGND-GND", 15.6, 23.5, 0, {1: "SGND", 2: "GND"})
track("SGND", [(12.5, TY), (SG_X, TY), (SG_X, 23.5), pad_xy(NT2, 1)])
track("GND", [pad_xy(NT2, 2), (17.2, 23.5)]); via("GND", 17.2, 23.5)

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

# ---------------------------------------------------------------- I2C and 3.3 V run east to the current monitor
# 3.3 V leaves its pin on the back of the board to get past the two I2C lines.
Y_3V3, Y_SDA, Y_SCL = 33.0, 34.2, 35.4            # clear of the ADC's and the Feather's standoffs
X_SCLR, X_SDAR, X_3V3R = 59.1, 60.3, 61.5          # where each turns down toward U1, clear of the Feather's standoff
track("3V3", [(X_3V3, DIGITAL_Y), (X_3V3, Y_3V3), (28.0, Y_3V3)], SIG, B)
via("3V3", 28.0, Y_3V3)
track("3V3", [(28.0, Y_3V3), (X_3V3R, Y_3V3)])
track("SDA", [(X_SDA, DIGITAL_Y), (X_SDA, Y_SDA), (X_SDAR, Y_SDA)])
track("SCL", [(X_SCL, DIGITAL_Y), (X_SCL, Y_SCL), (X_SCLR, Y_SCL)])

# ---------------------------------------------------------------- current monitor (INA226) on the heater supply
# Pins: 1 A1, 2 A0, 3 ALERT, 4 SDA, 5 SCL, 6 VS, 7 GND, 8 VBUS, 9 IN-, 10 IN+.
# A1 low and A0 high make its address 0x41; the ADC already has 0x40.
U1 = place("Package_SO", "MSOP-10_3x3mm_P0.5mm", "U1", "INA226", 66.0, 38.0, 0,
           {1: "GND", 2: "3V3", 4: "SDA", 5: "SCL", 6: "3V3", 7: "GND", 8: "VSENSE", 9: "VSENSE", 10: "VFUSE"},
           part="Texas Instruments INA226AIDGSR")
u = {n: pad_xy(U1, n) for n in range(1, 11)}
assert u[1][0] < u[10][0] and u[1][1] < u[5][1], "U1 is not oriented as the routing expects"
track("3V3", [(X_3V3R, Y_3V3), (X_3V3R, u[2][1]), u[2]], KELVIN)
track("SDA", [(X_SDAR, Y_SDA), (X_SDAR, u[4][1]), u[4]], KELVIN)
track("SCL", [(X_SCLR, Y_SCL), (X_SCLR, u[5][1]), u[5]], KELVIN)
track("GND", [u[1], (u[1][0], u[1][1] - 1.4)], KELVIN); via("GND", u[1][0], u[1][1] - 1.4)
track("GND", [u[7], (66.0, u[7][1])], KELVIN); via("GND", 66.0, u[7][1])
# 3.3 V to the supply pin on the far side, by way of the back of the board
C5 = place(*C0603, "C5", "100nF", u[6][0] - 0.82, 42.0, 0, {1: "GND", 2: "3V3"}, part=CAP)
c5v, c5g = pad_xy(C5, 2), pad_xy(C5, 1)
track("3V3", [u[6], (u[6][0], 43.4)], KELVIN)
via("3V3", u[6][0], 43.4)
via("3V3", X_3V3R, 35.5)
track("3V3", [(X_3V3R, 35.5), (X_3V3R, 43.4), (u[6][0], 43.4)], SIG, B)
track("GND", [c5g, (c5g[0] - 1.2, c5g[1])]); via("GND", c5g[0] - 1.2, c5g[1])

# ---------------------------------------------------------------- heater supply path, right-hand side
# SUPPLY + -> fuse -> shunt -> CUTOFF terminals -> driver V+.   SUPPLY - is the power ground.
J6 = place(*TERM2, "J6", TV, 86.8, 36.0, 90, {1: "SUP+", 2: "PGND"}, part=T2, function="SUPPLY")
J8 = place(*TERM2, "J8", TV, 86.8, 46.5, 90, {1: "VHEAT", 2: "VSENSE"}, part=T2, function="CUTOFF")
# The fuse is there for a wiring short on a stiff supply. It holds 1.25 A, which
# leaves room to run the heater at about 1 A, and trips at 2.5 A. It does not
# protect against a MOSFET stuck on (that current is the normal current): the
# thermal cutoff does.
F1 = place("Fuse", "Fuse_1812_4532Metric", "F1", "PTC 1.1A", 79.0, 36.0, 0, {1: "VFUSE", 2: "SUP+"},
           part="Bourns MF-MSMF110/16-2 (resettable fuse, 1.1 A hold, 2.2 A trip, 16 V, 1812)")
RS = place("Resistor_SMD", "R_1206_3216Metric", "R7", "0R05 1%", 73.0, 36.0, 0, {1: "VSENSE", 2: "VFUSE"},
           part="TA-I RLM12FTCMR050 (50 milliohm, 1 %, 1 W, 1206 current-sense resistor)")
j6p, j6n = pad_xy(J6, 1), pad_xy(J6, 2)
j8out, j8in = pad_xy(J8, 1), pad_xy(J8, 2)
assert j6n[1] < j6p[1] and j8in[1] < j8out[1], "right-edge terminals are not oriented as expected"
track("SUP+", [j6p, pad_xy(F1, 2)], PWR)
track("VFUSE", [pad_xy(F1, 1), pad_xy(RS, 2)], PWR)
rs_load, rs_src = pad_xy(RS, 1), pad_xy(RS, 2)
track("VSENSE", [rs_load, (rs_load[0], 40.5), (84.0, 40.5), (84.0, j8in[1]), j8in], PWR)
# Kelvin sense lines from the shunt pads to the monitor
track("VFUSE", [u[10], (u[10][0] + 1.6, u[10][1]), (u[10][0] + 1.6, 34.2), (rs_src[0], 34.2), rs_src], KELVIN)
track("VSENSE", [u[9], (u[9][0] + 2.6, u[9][1]), (u[9][0] + 2.6, 36.0), rs_load], KELVIN)
track("VSENSE", [u[8], (rs_load[0], u[8][1])], KELVIN)

# ---------------------------------------------------------------- MOSFET driver socket and the gate terminal
# The driver breakout plugs into a 4-way socket by the header along its long
# edge (GND, V+, signal, switched output) and is screwed down at its far end.
# From Adafruit's board file that header is 1.91 mm in from the edge, with pins
# at 8.89, 11.43, 13.97 and 16.51 mm along it.
MX, MY = 63.0, 8.0                                   # driver breakout corner
DRV_Y = MY + 17.78 - 1.91
X_DGND, X_DVIN, X_DSIG, X_DOUT = (MX + 8.89 + 2.54 * i for i in range(4))
J7 = place("Connector_PinSocket_2.54mm", "PinSocket_1x04_P2.54mm_Vertical", "J7", "Socket 1x4", X_DGND, DRV_Y, 90,
           part="1x4 socket strip, 2.54 mm pitch, 8.5 mm tall, through-hole", function="MOSFET driver")
assign_by_position(J7, [(X_DGND, "PGND"), (X_DVIN, "VHEAT"), (X_DSIG, "GATE_OUT"), (X_DOUT, "")])
BY = 60.8
J9 = place(*TERM2, "J9", TV, 61.5, BY, 0, {1: "GATE_IN", 2: "GND"}, part=T2, function="GATE")
R5 = place(*R0603, "R5", "330R", 67.5, 53.6, 0, {1: "GATE_IN", 2: "GATE_OUT"}, part="Uniroyal 0603WAF3300T5E (330 ohm, 1 %, 0603)")
R6 = place(*R0603, "R6", "100k", 60.68, 52.6, 0, {1: "GND", 2: "GATE_IN"}, part="Uniroyal 0603WAF1003T5E (100 k, 1 %, 0603)")
# Heater supply from the cutoff terminal up to the driver socket, on the back
# of the board: up the right-hand edge, then in under the driver.
track("VHEAT", [j8out, (89.8, j8out[1]), (89.8, 28.0), (X_DVIN, 28.0), (X_DVIN, DRV_Y)], PWR, B)
gate_in = pad_xy(J9, 1)
track("GATE_IN", [gate_in, (gate_in[0], 52.6)])
track("GATE_IN", [(gate_in[0], 53.6), pad_xy(R5, 1)])
track("GATE_IN", [pad_xy(R6, 2), (gate_in[0], 52.6)])
# Gate signal: along the front, under the supply parts on the back, then up to the socket.
track("GATE_OUT", [pad_xy(R5, 2), (X_DSIG, 53.6)])
via("GATE_OUT", X_DSIG, 53.6)
track("GATE_OUT", [(X_DSIG, 53.6), (X_DSIG, 31.5)], SIG, B)
via("GATE_OUT", X_DSIG, 31.5)
track("GATE_OUT", [(X_DSIG, 31.5), (X_DSIG, DRV_Y)])
r6g = pad_xy(R6, 1)
track("GND", [r6g, (r6g[0], r6g[1] - 1.3)]); via("GND", r6g[0], r6g[1] - 1.3)

# ---------------------------------------------------------------- the one place the two grounds meet
SPLIT = 70.0
NT1 = place("NetTie", "NetTie-2_SMD_Pad0.5mm", "NT1", "GND-PGND", SPLIT, 50.0, 0, {1: "GND", 2: "PGND"})
track("GND", [pad_xy(NT1, 1), (SPLIT - 1.3, 50.0)]); via("GND", SPLIT - 1.3, 50.0)
track("PGND", [pad_xy(NT1, 2), (SPLIT + 1.3, 50.0)]); via("PGND", SPLIT + 1.3, 50.0)
zone("GND", B, 0.6, 0.6, SPLIT - 0.5, H - 0.6)
zone("PGND", B, SPLIT + 0.5, 0.6, W - 0.6, H - 0.6, solid=True)

# ---------------------------------------------------------------- mounting for the other two boards
# The two breakouts are held by their soldered pins in the sockets; nothing is
# screwed through them. The driver's two holes take standoffs that only prop
# its far end (one screw each, from under the carrier). The Feather has no
# socket, so it is screwed to its four.
for i, (dx, dy) in enumerate(((22.86, 2.54), (22.86, 15.24)), 5):
    hole(f"H{i}", MX + dx, MY + dy)
FX, FY = 7.0, 36.5                                   # Feather corner, USB end at the left
for i, (dx, dy) in enumerate(((2.54, 2.54), (48.26, 2.54), (2.54, 20.32), (48.26, 20.32)), 7):
    hole(f"H{i}", FX + dx, FY + dy)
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
text("< ANALOG PINS THIS EDGE", 50.0, ANALOG_Y, 1.0)       # these two stay visible with the breakout fitted
text("< POWER AND I2C PINS", 49.0, DIGITAL_Y, 1.0)
for x, name in zip(COL, ("R+", "A0", "A1", "A2", "A3", "R-")):
    text(name, x, 18.5, 0.8)
for x, name in zip(COL, ("VIN", "GND", "SCL", "SDA", "DR", "RST")):
    text(name, x, 27.2, 0.8)
# Where the breakout's two Qwiic sockets sit, on its short edges.
for qx, qy in ((3.17, 17.78 - 8.64), (22.23, 17.78 - 8.89)):
    box(SILK, AX + qx - 2.4, AY + qy - 3.0, AX + qx + 2.4, AY + qy + 3.0)
box(SILK, MX, MY, MX + 25.4, MY + 17.78)
text("MOSFET DRIVER", MX + 10.5, MY + 6.4, 1.0)
text("rests on 2 posts >", MX + 10.5, MY + 8.6, 0.8)
text("GND V+ SIG OUT", MX + 12.7, MY + 12.6, 0.8)
box(SILK, FX, FY, FX + 50.8, FY + 22.86)
text("FEATHER", FX + 25.4, FY + 11.4, 1.2)
text("USB", FX + 2.0, FY + 11.4, 0.8, rot=90)
text("NTC BLOCK", 12.9, 9.9, 0.8)
text("NTC OIL", 23.4, 9.3, 0.8)
text("SUPPLY", 79.6, 30.4, 0.9)
text("-", 82.5, j6n[1], 1.2, bold=True)          # each sign beside its own screw
text("+", 82.6, j6p[1], 1.2, bold=True)
text("THERMAL CUTOFF", 76.2, 43.9, 0.8)
text("link if unused", 76.2, 45.4, 0.8)
text("GATE", 63.2, 50.6, 0.8)
text("PIN6", 60.4, 56.5, 0.8)
text("GND", 65.4, 56.5, 0.8)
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


# Board-house (LCSC / JLCPCB) numbers for the surface-mount parts, looked up on
# 2026-12-18. Stock changes, so check each one on the quote page. The sockets
# and terminals are fitted by hand and are left blank.
LCSC = {
    "C1": "C3039694", "C2": "C20042067", "C3": "C20042067", "C5": "C14663", "C6": "C14663",
    "F1": "C210834", "R1": "C22775", "R2": "C394537", "R3": "C394537", "R5": "C23138",
    "R6": "C25803", "R7": "C912768", "R8": "C21190", "R9": "C21190", "R10": "C21190", "R11": "C21190",
    "U1": "C49851",
}
through_hole = {fp.GetReference() for fp in board.GetFootprints() if fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE}
groups = {}
for ref, (value, footprint, part, function) in PARTS.items():
    groups.setdefault((part, footprint), {"value": value, "refs": []})["refs"].append(ref)
with open(os.path.join(HERE, "fab", "bom.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Part", "Mounting", "Used for"])
    for (part, footprint), g in sorted(groups.items(), key=lambda item: ref_order(sorted(item[1]["refs"], key=ref_order)[0])):
        refs = sorted(g["refs"], key=ref_order)
        used = "; ".join(f"{r} {PARTS[r][3]}" for r in refs if PARTS[r][3])
        w.writerow([g["value"], ",".join(refs), footprint, LCSC.get(refs[0], ""), part,
                    "through-hole" if refs[0] in through_hole else "surface-mount", used])


def write_placement(name, wanted):
    with open(os.path.join(HERE, "fab", name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for fp in sorted(board.GetFootprints(), key=lambda fp: ref_order(fp.GetReference())):
            ref = fp.GetReference()
            if ref not in PARTS or (ref in through_hole) != wanted:
                continue
            c = fp.GetBoundingBox(False).GetCenter() if ref in through_hole else fp.GetPosition()
            w.writerow([ref, f"{pcbnew.ToMM(c.x):.3f}mm", f"{-pcbnew.ToMM(c.y):.3f}mm", "Top",
                        f"{fp.GetOrientationDegrees() % 360:.0f}"])


write_placement("placement.csv", False)                 # surface-mount parts: machine placed
write_placement("placement_through_hole.csv", True)     # sockets and terminals: fitted by hand or wave
print("wrote", out)
print("footprints", len(board.GetFootprints()), "tracks+vias", len(board.GetTracks()), "nets", board.GetNetCount())
