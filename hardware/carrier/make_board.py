"""Generate the AutoOPTICS carrier board (carrier.kicad_pcb).

The board is small and regular enough to be described in code: every part
position, net and track is written out below, so the layout can be reviewed
and changed as text. Run it with KiCad's own Python, then check the result:

    KICAD=~/Applications/KiCad/KiCad.app/Contents
    $KICAD/Frameworks/Python.framework/Versions/Current/bin/python3 make_board.py
    $KICAD/MacOS/kicad-cli pcb drc carrier.kicad_pcb

Coordinates are millimetres from the board's top-left corner, y downwards.
"""
import os
import sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
FPLIB = os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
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


PARTS = {}      # reference -> manufacturer part, for the parts list


def place(lib, name, ref, value, x, y, rot=0, pads=None, part=None):
    """Add a footprint. pads maps pad number -> net name. part=None means nothing is fitted there."""
    fp = pcbnew.FootprintLoad(os.path.join(FPLIB, lib + ".pretty"), name)
    if fp is None:
        sys.exit(f"footprint not found: {lib}:{name}")
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    fp.Reference().SetVisible(False)      # labels are placed by hand below
    if part is None:
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    else:
        PARTS[ref] = (value, name, part)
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


def text(s, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0, bold=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(P(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(size * (0.2 if bold else 0.15)))
    t.SetTextAngleDegrees(rot)
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    board.Add(t)


# ---------------------------------------------------------------- outline and holes
box(pcbnew.Edge_Cuts, 0, 0, W, H, 0.1)
for i, (x, y) in enumerate(((4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4)), 1):
    place("MountingHole", "MountingHole_3.2mm_M3", f"H{i}", "M3", x, y)

# ---------------------------------------------------------------- ADC breakout, on two sockets
# Breakout corner at (AX, AY). Its analog header is the row nearer the top edge.
AX, AY = 12.0, 14.0
ANALOG_Y, DIGITAL_Y = AY + 2.54, AY + 15.24
COL = [AX + 6.35 + 2.54 * i for i in range(6)]
X_REFP, X_A0, X_A1, X_A2, X_A3, X_REFN = COL
X_3V3, X_GND, X_SCL, X_SDA, X_DRDY, X_RST = COL

J1 = place("Connector_PinSocket_2.54mm", "PinSocket_1x06_P2.54mm_Vertical", "J1", "ADC analog", COL[0], ANALOG_Y, 90, part="1x6 socket strip, 2.54 mm, through-hole")
J2 = place("Connector_PinSocket_2.54mm", "PinSocket_1x06_P2.54mm_Vertical", "J2", "ADC power/I2C", COL[0], DIGITAL_Y, 90, part="1x6 socket strip, 2.54 mm, through-hole")


def assign_by_position(fp, wanted):
    """Give each pad the net listed for the x position it actually landed on."""
    for pad in fp.Pads():
        x = pcbnew.ToMM(pad.GetPosition().x) - OX
        match = [name for px, name in wanted if abs(px - x) < 0.05]
        if len(match) != 1:
            sys.exit(f"{fp.GetReference()}: pad at x={x:.2f} matches {match}")
        if match[0]:
            pad.SetNet(net(match[0]))


assign_by_position(J1, [(X_REFP, "REFP"), (X_A0, "A0"), (X_A1, "A1"), (X_A2, "A2"), (X_A3, "A3"), (X_REFN, "GND")])
assign_by_position(J2, [(X_3V3, "3V3"), (X_GND, "GND"), (X_SCL, "SCL"), (X_SDA, "SDA"), (X_DRDY, ""), (X_RST, "")])

# ---------------------------------------------------------------- NTC terminals, top edge, wire entry upward
TERM2 = ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal")
T2 = "Phoenix Contact PT 1,5/2-3,5-H (1984617), 2-way screw terminal, 3.5 mm"
TY = 5.2
J3 = place(*TERM2, "J3", "NTC block", 16.0, TY, 180, {1: "A0", 2: "GND"}, part=T2)
J4 = place(*TERM2, "J4", "NTC oil", 25.0, TY, 180, {1: "A1", 2: "GND"}, part=T2)

# ---------------------------------------------------------------- excitation network, under the breakout
R0603 = ("Resistor_SMD", "R_0603_1608Metric")
C0603 = ("Capacitor_SMD", "C_0603_1608Metric")
C0805 = ("Capacitor_SMD", "C_0805_2012Metric")
BUS_Y = 22.6                                      # the Ref+ node runs along here
PREC = "Yageo RT0603BRD07100KL (100 k, 0.1 %, 25 ppm/C, 0603)"
R2 = place(*R0603, "R2", "100k 0.1%", X_A0, 20.3, 90, {1: "REFP", 2: "A0"}, part=PREC)
R3 = place(*R0603, "R3", "100k 0.1%", X_A1, 20.3, 90, {1: "REFP", 2: "A1"}, part=PREC)
R1 = place(*R0603, "R1", "100R", X_REFP, 25.3, 90, {1: "3V3", 2: "REFP"}, part="100 ohm, 1 %, 0603")
C1 = place(*C0805, "C1", "10uF", 29.0, BUS_Y, 0, {1: "REFP", 2: "GND"}, part="10 uF, X7R, 10 V or more, 0805")
# A2 and A3 are spare inputs, each brought to a test pad.
TP1 = place("TestPoint", "TestPoint_Pad_D1.5mm", "TP1", "A3", X_A3, 19.75, 0, {1: "A3"})
TP2 = place("TestPoint", "TestPoint_Pad_D1.5mm", "TP2", "A2", X_A2, 19.75, 0, {1: "A2"})

for r, xa, name in ((R2, X_A0, "A0"), (R3, X_A1, "A1")):
    for n in (1, 2):
        px, py = pad_xy(r, n)
        if py < 20.3:                              # upper pad goes up to the header pin
            track(name, [(px, py), (xa, ANALOG_Y)])
            assert r.FindPadByNumber(str(n)).GetNetname() == name, f"{r.GetReference()} is upside down"
        else:                                      # lower pad joins the Ref+ node
            track("REFP", [(px, py), (px, BUS_Y)])
track("REFP", [(X_REFP, ANALOG_Y), (X_REFP, BUS_Y), (pad_xy(C1, 1)[0], BUS_Y)])
r1_top = min((pad_xy(R1, 1), pad_xy(R1, 2)), key=lambda p: p[1])
r1_bot = max((pad_xy(R1, 1), pad_xy(R1, 2)), key=lambda p: p[1])
assert R1.FindPadByNumber("2").GetPosition().y < R1.FindPadByNumber("1").GetPosition().y, "R1 is upside down"
track("REFP", [(X_REFP, BUS_Y), r1_top])
track("3V3", [r1_bot, (X_3V3, DIGITAL_Y)])
c1g = pad_xy(C1, 2)
track("GND", [c1g, (c1g[0] + 1.5, c1g[1])]); via("GND", c1g[0] + 1.5, c1g[1])
track("A3", [(X_A3, ANALOG_Y), (X_A3, 19.75)])

# ---------------------------------------------------------------- sensor inputs: header pin -> filter cap -> terminal
CAP = "100 nF, X7R, 16 V or more, 0603"
C2 = place(*C0603, "C2", "100nF", 18.2, 11.6, 90, {1: "A0", 2: "GND"}, part=CAP)
C3 = place(*C0603, "C3", "100nF", X_A1 - 0.82, 13.0, 0, {1: "GND", 2: "A1"}, part=CAP)
track("A0", [(X_A0, ANALOG_Y), (X_A0, 13.0), (16.0, 13.0), (16.0, TY)])
track("A1", [(X_A1, ANALOG_Y), (X_A1, 10.5), (25.0, 10.5), (25.0, TY)])
track("A2", [(X_A2, ANALOG_Y), (X_A2, 19.75)])
for cap, sig in ((C2, "A0"), (C3, "A1")):
    for n in (1, 2):
        px, py = pad_xy(cap, n)
        name = cap.FindPadByNumber(str(n)).GetNetname()
        if name == "GND":
            if cap is C2:
                track("GND", [(px, py), (px, py - 1.2)]); via("GND", px, py - 1.2)
            elif cap is C3:
                track("GND", [(px, py), (px, py - 1.3)]); via("GND", px, py - 1.3)
            else:
                track("GND", [(px, py), (px, py + 1.2)]); via("GND", px, py + 1.2)
        elif cap is C2:
            track("A0", [(px, py), (px, 13.0)])

# ---------------------------------------------------------------- I2C and 3.3 V run east to the current monitor
# 3.3 V leaves its pin on the back of the board to get past the two I2C lines.
Y_3V3, Y_SDA, Y_SCL = 32.1, 33.3, 34.5
X_SCLR, X_SDAR, X_3V3R = 58.6, 59.8, 61.0          # where each turns down toward U1
track("3V3", [(X_3V3, DIGITAL_Y), (X_3V3, 31.3), (33.5, 31.3)], SIG, B)
via("3V3", 33.5, 31.3)
track("3V3", [(33.5, 31.3), (33.5, Y_3V3), (X_3V3R, Y_3V3)])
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
J6 = place(*TERM2, "J6", "SUPPLY", 86.8, 36.0, 90, {1: "SUP+", 2: "PGND"}, part=T2)
J8 = place(*TERM2, "J8", "CUTOFF", 86.8, 46.5, 90, {1: "VHEAT", 2: "VSENSE"}, part=T2)
F1 = place("Fuse", "Fuse_1812_4532Metric", "F1", "PTC 1.5A", 80.0, 36.0, 0, {1: "VFUSE", 2: "SUP+"},
           part="Bourns MF-MSMF150-2 (resettable fuse, 1.5 A hold, 1812)")
RS = place("Resistor_SMD", "R_1206_3216Metric", "R7", "0R05 1%", 74.0, 36.0, 0, {1: "VSENSE", 2: "VFUSE"},
           part="50 milliohm, 1 %, 0.5 W or more, 1206 current-sense resistor")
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
J7 = place("Connector_PinSocket_2.54mm", "PinSocket_1x04_P2.54mm_Vertical", "J7", "MOSFET driver", X_DGND, DRV_Y, 90,
           part="1x4 socket strip, 2.54 mm, through-hole")
assign_by_position(J7, [(X_DGND, "PGND"), (X_DVIN, "VHEAT"), (X_DSIG, "GATE_OUT"), (X_DOUT, "")])
BY = 60.8
J9 = place(*TERM2, "J9", "GATE", 61.5, BY, 0, {1: "GATE_IN", 2: "GND"}, part=T2)
R5 = place(*R0603, "R5", "330R", 67.5, 53.6, 0, {1: "GATE_IN", 2: "GATE_OUT"}, part="330 ohm, 1 %, 0603")
R6 = place(*R0603, "R6", "100k", 60.68, 52.6, 0, {1: "GND", 2: "GATE_IN"}, part="100 k, 1 %, 0603")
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
M25 = ("MountingHole", "MountingHole_2.7mm_M2.5")
for i, (dx, dy) in enumerate(((22.86, 2.54), (22.86, 15.24)), 5):
    place(*M25, f"H{i}", "M2.5", MX + dx, MY + dy)
FX, FY = 7.0, 36.5                                   # Feather corner, USB end at the left
for i, (dx, dy) in enumerate(((2.54, 2.54), (48.26, 2.54), (2.54, 20.32), (48.26, 20.32)), 7):
    place(*M25, f"H{i}", "M2.5", FX + dx, FY + dy)

# ---------------------------------------------------------------- silkscreen
# Every label sits where it can still be read with the parts fitted.
SILK = pcbnew.F_SilkS
box(SILK, AX, AY, AX + 25.4, AY + 17.78)
text("ADC BREAKOUT", 25.6, 25.7, 1.0)
text("ANALOG", 6.6, ANALOG_Y, 0.8)
text("3V3 I2C", 6.6, DIGITAL_Y, 0.8)
box(SILK, MX, MY, MX + 25.4, MY + 17.78)
text("MOSFET DRIVER", MX + 10.5, MY + 6.4, 1.0)
text("screws this end >", MX + 10.5, MY + 8.6, 0.8)
text("GND V+ SIG OUT", MX + 12.7, MY + 12.6, 0.8)
box(SILK, FX, FY, FX + 50.8, FY + 22.86)
text("FEATHER", FX + 25.4, FY + 11.4, 1.2)
text("USB", FX + 2.0, FY + 11.4, 0.8, rot=90)
text("NTC BLOCK", 13.6, 9.8, 0.8)
text("NTC OIL", 23.4, 9.3, 0.8)
text("SUPPLY", 79.6, 31.2, 0.9)
text("-", 82.2, 32.5, 1.2, bold=True)
text("+", 82.4, 38.7, 1.2, bold=True)
text("THERMAL CUTOFF", 76.2, 43.9, 0.8)
text("link if unused", 76.2, 45.4, 0.8)
text("GATE", 63.2, 50.6, 0.8)
text("PIN6", 60.4, 56.5, 0.8)
text("GND", 65.4, 56.5, 0.8)
text("AutoOPTICS carrier rev A", 30.0, 63.6, 1.0)

# ---------------------------------------------------------------- finish
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
out = os.path.join(HERE, "carrier.kicad_pcb")
pcbnew.SaveBoard(out, board)
import json
project = {
    "board": {"design_settings": {"rules": {
        "min_clearance": 0.15, "min_track_width": 0.2, "min_via_diameter": 0.6,
        "min_through_hole_diameter": 0.3, "min_copper_edge_clearance": 0.4,
        "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25, "min_via_annular_width": 0.13,
        "min_text_height": 0.8, "min_text_thickness": 0.1}}},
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
# Parts list and placement list in the column layout JLCPCB's assembly service takes.
import csv
os.makedirs(os.path.join(HERE, "fab"), exist_ok=True)
groups = {}
for ref, (value, footprint, part) in PARTS.items():
    groups.setdefault((value, footprint, part), []).append(ref)
with open(os.path.join(HERE, "fab", "bom.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "Part", "LCSC Part #"])
    for (value, footprint, part), refs in sorted(groups.items(), key=lambda g: g[1][0]):
        w.writerow([value, ",".join(sorted(refs)), footprint, part, ""])
with open(os.path.join(HERE, "fab", "placement.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for fp in sorted(board.GetFootprints(), key=lambda fp: fp.GetReference()):
        if fp.GetReference() not in PARTS:
            continue
        c = fp.GetBoundingBox(False).GetCenter() if fp.GetReference().startswith("J") else fp.GetPosition()
        w.writerow([fp.GetReference(), f"{pcbnew.ToMM(c.x):.3f}mm", f"{-pcbnew.ToMM(c.y):.3f}mm", "Top",
                    f"{fp.GetOrientationDegrees() % 360:.0f}"])
print("wrote", out)
print("footprints", len(board.GetFootprints()), "tracks+vias", len(board.GetTracks()), "nets", board.GetNetCount())
