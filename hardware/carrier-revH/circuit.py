"""The circuit of the AutoOPTICS carrier board, revision H, as data.

Revision H is revision G with one way in: the Feather's own USB-C socket.
The barrel jack, the DC IN terminal and the reverse-polarity switch are gone.
The heater supply comes from the Feather's USB pin through a fuse, a
current-limited switch that only the cutoff latch can turn on, and a filter.
Everything after the step-down converter's input is as on revision G.

This file says what the board is meant to be: every part with its value, its
footprint, the board house's part number, and the net on every one of its
pads. It is written from the design brief and the parts' datasheets, not read
back from the layout. make_board.py draws the board; check_netlist.py reads
the drawn board back and stops if any pad there disagrees with this file.

Pin numbers are the manufacturers' own (the datasheet is named beside each
part that has more than two pins).

A part is one of:
    two(value, footprint, lcsc, net_a, net_b)   two pads that may be either way round (resistors, capacitors, the inductor, the fuse)
    part(value, footprint, lcsc, {pad: net})    every pad named; None means the pad connects to nothing
    unfitted(footprint, {pad: net})             copper only: test pads, the two ground links, mounting holes
"""


def two(value, footprint, lcsc, net_a, net_b):
    return {"value": value, "footprint": footprint, "lcsc": lcsc, "either_way": True, "pads": {"1": net_a, "2": net_b}}


def part(value, footprint, lcsc, pads):
    return {"value": value, "footprint": footprint, "lcsc": lcsc, "either_way": False,
            "pads": {str(k): v for k, v in pads.items()}}


def unfitted(footprint, pads=None):
    return {"value": None, "footprint": footprint, "lcsc": None, "either_way": False,
            "pads": {str(k): v for k, v in (pads or {}).items()}}


R0603, C0603 = "R_0603_1608Metric", "C_0603_1608Metric"
C0805, C1206 = "C_0805_2012Metric", "C_1206_3216Metric"
SOT23, MSOP8 = "SOT-23", "MSOP-8_3x3mm_P0.65mm"
TERMINAL = "TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal"
TESTPAD = "TestPoint_Pad_D1.5mm"

# board-house (LCSC / JLCPCB) part numbers
N = {
    "100R": "C22775", "470R": "C23179", "1k": "C21190", "2.2k": "C4190", "2.80k": "C22947", "4.7k": "C23162", "10k": "C25804", "20.0k": "C4184",
    "22k": "C31850", "47k": "C25819",
    "24.9k": "C25962", "49.9k": "C23184", "30.1k": "C23000", "33.2k": "C23003", "34.8k": "C23141", "43.2k": "C23053", "100k": "C25803",
    "4.7M": "C23163", "100k 0.1%": "C394537", "6.19k 0.1%": "C861530",
    "100nF": "C14663", "10nF C0G": "C20042067", "10nF": "C57112", "10uF": "C237493", "22uF 25V": "C12891",
    "terminal": "C474892", "BAT54A": "C130910", "TLV9032": "C3658717",
}


def r(value, a, b):
    return two(value, R0603, N[value], a, b)


def c(value, a, b):
    return two(value, C0603, N[value], a, b)


def tp(netname):
    return unfitted(TESTPAD, {1: netname})


# The Feather's two header rows, in socket-pad order (pad 1 first). From
# Adafruit's board and schematic files for the Feather STM32F405 Express:
# short row JP3 pins 1..12, long row JP1 pins 16..1.
FEATHER_SHORT = ("BAT", "EN", "USB", "13", "12", "11", "10", "9", "6", "5", "SCL", "SDA")
FEATHER_LONG = ("RST", "3V(a)", "3V", "GND", "A0", "A1", "A2", "A3", "A4", "A5", "SCK", "MO", "MI", "RX", "TX", "B0")
FEATHER_USES = {
    "3V": "3V3",            # one 3V pin only: see make_board.py
    # The Feather's one ground pin is the power ground: everything the board
    # takes from USB goes back through it. The quiet ground (GND) reaches it
    # only through NT1, so none of the supply's current crosses GND.
    "GND": "PGND",
    "USB": "VUSB",          # 5 V straight from the Feather's USB-C socket
    "EN": "FEN",            # the Feather's regulator enable: low turns the whole instrument off
    "A2": "VIN_DIV",        # PA6, an ADC input: the step-down's input voltage, divided by three
    "A3": "SW_FLT",         # PA7: low while the input switch is limiting or too hot
    "A4": "FAULT_LED",      # PC4: high lights the FAULT light
    "A5": "LINK_N",         # PC5: low lights the LINK light
    "SCL": "SCL", "SDA": "SDA",
    "A0": "DAC",            # PA4, the processor's DAC output 1
    "A1": "DRAIN_DIV",      # PA5, an ADC input: the heater's low side, divided by four
    "6": "HEAT_EN",         # PC6
    "5": "LATCH_RST",       # PC7
    "9": "RUN_MCU",         # PB8, the latch's state through 1 k
    "10": "INA_ALERT",      # PB9
    "11": "STRAP_G",        # PC3, to ground through 1 k: "steady current drive and a cutoff latch", as on revision G
    "12": "STRAP_H",        # PC2, to ground through 1 k: "powered from USB", new on revision H
}

PARTS = {
    # ---------------------------------------------------------------- unchanged from revision F
    # ADC breakout (ADS122C04), analog header: Ref+, A0, A1, A2, A3, Ref-
    "J1": part("Socket 1x6", "PinSocket_1x06_P2.54mm_Vertical", "C40877",
               {1: "REFP", 2: "A0", 3: "A1", 4: "A2", 5: "A3", 6: "REFN"}),
    # ADC breakout, digital header: VIN, GND, SCL, SDA, DRDY, RESET
    "J2": part("Socket 1x6", "PinSocket_1x06_P2.54mm_Vertical", "C40877",
               {1: "3V3", 2: "GND", 3: "SCL", 4: "SDA", 5: None, 6: None}),
    "J3": part("Screw terminal 2-way", TERMINAL, N["terminal"], {1: "NTC0", 2: "SGND"}),     # NTC BLOCK
    "J4": part("Screw terminal 2-way", TERMINAL, N["terminal"], {1: "NTC1", 2: "SGND"}),     # NTC OIL
    "J10": part("Socket 1x12", "PinSocket_1x12_P2.54mm_Vertical", "C2897375",
                {i + 1: FEATHER_USES.get(name) for i, name in enumerate(FEATHER_SHORT)}),
    "J11": part("Socket 1x16", "PinSocket_1x16_P2.54mm_Vertical", "C2897379",
                {i + 1: FEATHER_USES.get(name) for i, name in enumerate(FEATHER_LONG)}),
    "R1": r("100R", "3V3", "REFP"),
    "C1": two("10uF", C0805, N["10uF"], "REFP", "GND"),
    "R2": r("100k 0.1%", "REFP", "NTC0"),
    "R3": r("100k 0.1%", "REFP", "NTC1"),
    "R9": r("1k", "NTC0", "A0"),
    "R10": r("1k", "NTC1", "A1"),
    "R11": r("1k", "A3", "SGND"),
    "R8": r("1k", "REFN", "SGND"),
    "C2": c("10nF C0G", "A0", "A3"),
    "C3": c("10nF C0G", "A1", "A3"),
    "C6": c("100nF", "REFP", "REFN"),
    "NT2": unfitted("NetTie-2_SMD_Pad0.5mm", {1: "SGND", 2: "GND"}),      # the sensors' ground meets ground here only
    "TP2": tp("A2"),
    # current monitor, TI INA226 (SBOS547), VSSOP-10:
    # 1 A1, 2 A0, 3 ALERT, 4 SDA, 5 SCL, 6 VS, 7 GND, 8 VBUS, 9 IN-, 10 IN+.  A1 low, A0 high: address 0x41
    "U1": part("INA226", "MSOP-10_3x3mm_P0.5mm", "C49851",
               {1: "GND", 2: "3V3", 3: "INA_ALERT", 4: "SDA", 5: "SCL", 6: "3V3", 7: "GND", 8: "HEAT_P", 9: "HEAT_P", 10: "VRAIL"}),
    "C5": c("100nF", "3V3", "GND"),
    "R7": two("0R05 1%", "R_1206_3216Metric", "C912768", "VRAIL", "HEAT_P"),
    "R51": r("10k", "INA_ALERT", "3V3"),

    # ---------------------------------------------------------------- power in, from the Feather's USB pin
    #   VUSB --[F1]-- VUSB_F --|U7 switch|-- VIN_SW --[L2]-- VIN_F -- step-down converter
    #                  |  |          |          |               |
    #                 D2 C42     EN = RUN      C41         C20 C21 C39
    "F1": two("PTC 1.5A", "Fuse_1812_4532Metric", "C78695", "VUSB", "VUSB_F"),
    # Littelfuse SMF5.0A, SOD-123FL: 1 cathode, 2 anode
    "D2": part("SMF5.0A", "D_SOD-123F", "C151296", {1: "VUSB_F", 2: "PGND"}),
    "C42": c("100nF", "VUSB_F", "PGND"),
    # TI TPS2553DBVR, SOT-23-6 (SLVS841, figure 5-1): 1 IN, 2 GND, 3 EN, 4 FAULT, 5 ILIM, 6 OUT.
    # Enable is the latch's own output: the switch is open until the firmware sets the latch, and any trip opens it.
    "U7": part("TPS2553", "SOT-23-6", "C55266",
               {1: "VUSB_F", 2: "PGND", 3: "RUN", 4: "SW_FLT", 5: "ILIM", 6: "VIN_SW"}),
    "R61": r("49.9k", "ILIM", "PGND"),              # limit 475 / 520 / 565 mA (TI's tested point)
    "R62": r("10k", "SW_FLT", "3V3"),
    "C41": two("10uF", C0805, N["10uF"], "VIN_SW", "PGND"),
    # Sunlord SWPA4018S2R2MT, 2.2 uH, 59 milliohm at most, 2.7 A saturation
    "L2": two("2.2uH", "L_Sunlord_SWPA4018S", "C50543", "VIN_SW", "VIN_F"),
    "C20": two("10uF 50V", C1206, "C13585", "VIN_F", "PGND"),
    "C21": c("100nF", "VIN_F", "PGND"),
    # Panasonic EEE-FT1V470AR, aluminium, 5 x 5.8 mm: pad 1 is the positive terminal. Its 0.36 ohm damps the filter.
    "C39": part("47uF 35V", "CP_Elec_5x5.8", "C193627", {1: "VIN_F", 2: "PGND"}),
    # the step-down's input voltage, for the Feather to read: one third of it
    "R59": r("20.0k", "VIN_F", "VIN_DIV"),
    "R60": r("10k", "VIN_DIV", "PGND"),
    "C43": c("100nF", "VIN_DIV", "PGND"),

    # ---------------------------------------------------------------- on/off
    # XKB5858-Z-E, a push-on push-off switch lying on the board, plunger out over the edge (XKB's drawing):
    # pins 1 and 3 are joined while the plunger is out, 2 and 4 while it is latched in; 5 is tied to 2 and 6 to 4.
    # Out: the Feather's enable is held low through 100 ohm, and the instrument is off. In: it is released.
    "SW1": part("XKB5858-Z-E", "SW_XKB5858-Z-E", "C780038", {1: "SW_EN", 2: None, 3: "PGND", 4: None, 5: None, 6: None}),
    "R63": r("100R", "FEN", "SW_EN"),
    # 100 nF and no more: it sits straight on the Feather regulator's enable pin, and whatever it holds is
    # dumped into that pin's protection if the cable is pulled with the switch in.
    "C44": c("100nF", "FEN", "PGND"),
    # ---------------------------------------------------------------- lights, in a row beside the switch
    # In KiCad's LED footprints pad 1 is the cathode.
    # POWER: green (Hubei KENTO KT-0805G), lit from the 3.3 V rail.
    "LED1": part("green", "LED_0805_2012Metric", "C2297", {1: "PGND", 2: "LED_A"}),
    "R58": r("470R", "3V3", "LED_A"),
    # LINK: green, lit by the firmware pulling its pin low while the screen is talking to it.
    "LED2": part("green", "LED_0805_2012Metric", "C2297", {1: "LINK_N", 2: "LINK_A"}),
    "R64": r("470R", "3V3", "LINK_A"),
    # HEAT: yellow (KT-0805Y), lit by the board itself while the step-down is enabled: its anode is fed
    # from pin 6 and its cathode reaches ground through Q4, which the latch's output turns on.
    "LED3": part("yellow", "LED_0805_2012Metric", "C2296", {1: "HEAT_K", 2: "HEAT_A"}),
    "R65": r("470R", "HEAT_EN", "HEAT_A"),
    # AO3400A N-MOSFET, SOT-23: 1 gate, 2 source, 3 drain
    "Q4": part("AO3400A", SOT23, "C20917", {1: "RUN", 2: "PGND", 3: "HEAT_K"}),
    # FAULT: red (KT-0603R), lit by the firmware driving its pin high.
    "LED4": part("red", "LED_0603_1608Metric", "C2286", {1: "PGND", 2: "FAULT_A"}),
    "R66": r("470R", "FAULT_LED", "FAULT_A"),

    # ---------------------------------------------------------------- step-down converter
    # TPS62933F, SOT-583 (TI SLUSEA4, table 7-1): 1 RT, 2 EN, 3 VIN, 4 GND, 5 SW, 6 BST, 7 SS, 8 FB
    "U2": part("TPS62933F", "SOT-583-8", "C5219272",
               {1: "RT", 2: "BUCK_EN", 3: "VIN_F", 4: "PGND", 5: "SW", 6: "BST", 7: "SS", 8: "FB"}),
    "L1": two("4.7uH", "L_Sunlord_MWSA0603S", "C408447", "SW", "VRAIL"),
    "C33": c("100nF", "BST", "SW"),
    "R21": r("24.9k", "VRAIL", "FB"),
    "R22": r("20.0k", "FB", "PGND"),
    "C34": c("10nF", "SS", "PGND"),
    "R23": r("33.2k", "RT", "PGND"),               # 638 kHz by TI's equation 2
    # 25 V parts, as on revision G (where a failed converter put the adapter's voltage here; now it is 5 V at most)
    "C22": two("22uF 25V", C1206, N["22uF 25V"], "VRAIL", "PGND"),
    "C23": two("22uF 25V", C1206, N["22uF 25V"], "VRAIL", "PGND"),
    "C37": two("22uF 25V", C1206, N["22uF 25V"], "VRAIL", "PGND"),

    # ---------------------------------------------------------------- heater path
    "J5": part("Screw terminal 2-way", TERMINAL, N["terminal"], {1: "HEAT_P", 2: "DRAIN"}),   # HEATER
    "C24": two("10uF", C0805, N["10uF"], "HEAT_P", "DRAIN"),
    # DMN3032LE, SOT-223 (Diodes Inc. DS36695): 1 gate, 2 drain, 3 source; the tab is the drain
    "Q2": part("DMN3032LE", "SOT-223-3_TabPin2", "C156338", {1: "GATE", 2: "DRAIN", 3: "SENSE"}),
    "R24": two("0R1 1%", "R_2512_6332Metric", "C844904", "SENSE", "PGND"),
    "NT1": unfitted("NetTie-2_SMD_Pad0.5mm", {1: "GND", 2: "PGND"}),      # the two grounds meet here only
    # ... for steady current. This capacitor, beside the Feather's ground pin, gives fast edges a short way home.
    "C40": c("100nF", "GND", "PGND"),
    "R52": r("30.1k", "DRAIN", "DRAIN_DIV"),
    "R53": r("10k", "DRAIN_DIV", "GND"),
    "C31": c("100nF", "DRAIN_DIV", "GND"),

    # ---------------------------------------------------------------- current loop
    # TLV333, SOT-23-5 (TI SBOS751): 1 OUT, 2 V-, 3 +IN, 4 -IN, 5 V+
    "U3": part("TLV333", "SOT-23-5", "C473369", {1: "OA", 2: "GND", 3: "SET", 4: "INN", 5: "3V3"}),
    "C26": c("100nF", "3V3", "GND"),
    "R25": r("4.7k", "OA", "GATE"),
    "R26": r("100k", "GATE", "PGND"),
    "R27": r("10k", "SENSE", "INN"),
    "C25": c("10nF C0G", "OA", "INN"),
    "R28": r("4.7M", "3V3", "INN"),
    "R29": r("100k", "DAC", "GND"),
    "R30": r("34.8k", "DAC", "SET"),
    "R31": r("1k", "SET", "GND"),
    "C27": c("100nF", "SET", "GND"),
    # AO3400A N-MOSFET, SOT-23 (AOS datasheet): 1 gate, 2 source, 3 drain
    "Q3": part("AO3400A", SOT23, "C20917", {1: "TRIPPED", 2: "PGND", 3: "GATE"}),

    # ---------------------------------------------------------------- latch and enable
    # 74LVC1G74, VSSOP-8 SOT765-1 (Nexperia, table 3): 1 CP, 2 D, 3 Q-bar, 4 GND, 5 Q, 6 RD-bar, 7 SD-bar, 8 VCC
    "U4": part("74LVC1G74", "VSSOP-8_2.3x2mm_P0.5mm", "C503431",
               {1: "LATCH_RST", 2: "3V3", 3: "TRIPPED", 4: "GND", 5: "RUN", 6: "FAULT_N", 7: "3V3", 8: "3V3"}),
    "C29": c("100nF", "3V3", "GND"),
    "R33": r("100k", "FAULT_N", "3V3"),
    "C28": c("100nF", "FAULT_N", "GND"),
    "R32": r("100k", "LATCH_RST", "GND"),
    "R55": r("1k", "RUN", "RUN_MCU"),               # the latch's output reaches the Feather through 1 k
    "R56": r("1k", "STRAP_G", "GND"),
    "R57": r("1k", "STRAP_H", "GND"),
    "R34": r("22k", "RUN", "BUCK_EN"),
    "R35": r("47k", "BUCK_EN", "PGND"),
    "C38": c("10nF", "BUCK_EN", "PGND"),            # at U2's EN pin
    # BAT54A, SOT-23 (Nexperia, table 2): 1 cathode, 2 cathode, 3 common anode
    "D3": part("BAT54A", SOT23, N["BAT54A"], {1: "HEAT_EN", 2: "HEAT_EN", 3: "BUCK_EN"}),
    "R36": r("2.2k", "HEAT_EN", "GND"),

    # ---------------------------------------------------------------- trips
    # TLV9032, VSSOP-8 (TI SNOSDA3, table 4-2): 1 OUT1, 2 IN1-, 3 IN1+, 4 V-, 5 IN2+, 6 IN2-, 7 OUT2, 8 V+
    # U5 A: block too hot.  B: sensor open.
    "U5": part("TLV9032", MSOP8, N["TLV9032"],
               {1: "TRIP_HOT", 2: "TH_HOT", 3: "NTC0_F", 4: "GND", 5: "TH_OPEN", 6: "NTC0_F", 7: "TRIP_OPEN", 8: "3V3"}),
    # the comparators see the block sensor's node through 10 k and 10 nF: protection for their inputs, and a filter
    "R54": r("10k", "NTC0", "NTC0_F"),
    "C36": c("10nF C0G", "NTC0_F", "SGND"),
    "C32": c("100nF", "3V3", "GND"),
    "R40": r("100k 0.1%", "REFP", "TH_HOT"),
    "R41": r("6.19k 0.1%", "TH_HOT", "SGND"),
    "R42": r("100k", "REFP", "TH_OPEN"),
    "R43": r("33.2k", "TH_OPEN", "SGND"),
    "D4": part("BAT54A", SOT23, N["BAT54A"], {1: "TRIP_HOT", 2: "TRIP_OPEN", 3: "FAULT_N"}),
    # U6 A: rail too high.  B: too much current.
    "U6": part("TLV9032", MSOP8, N["TLV9032"],
               {1: "TRIP_OV", 2: "RAIL_DIV", 3: "REF_OV", 4: "GND", 5: "REF_OC", 6: "SENSE_F", 7: "TRIP_OC", 8: "3V3"}),
    "C35": c("100nF", "3V3", "GND"),
    "R44": r("30.1k", "VRAIL", "RAIL_DIV"),
    "R45": r("10k", "RAIL_DIV", "GND"),
    "R46": r("43.2k", "3V3", "REF_OV"),
    "R47": r("10k", "REF_OV", "GND"),
    "R48": r("10k", "SENSE", "SENSE_F"),
    "C30": c("100nF", "SENSE_F", "GND"),
    "R49": r("100k", "3V3", "REF_OC"),
    "R50": r("2.80k", "REF_OC", "GND"),
    "D5": part("BAT54A", SOT23, N["BAT54A"], {1: "TRIP_OV", 2: "TRIP_OC", 3: "FAULT_N"}),

    # ---------------------------------------------------------------- test pads and holes
    "TP3": tp("VRAIL"), "TP4": tp("GATE"), "TP5": tp("SENSE"), "TP6": tp("SET"),
    "TP7": tp("FAULT_N"), "TP8": tp("RUN"), "TP9": tp("BUCK_EN"), "TP10": tp("PGND"), "TP11": tp("VIN_F"),
    # (a mounting hole is one unplated, unnumbered pad on no net)
    "H1": unfitted("MountingHole_3.2mm_M3", {"": None}), "H2": unfitted("MountingHole_3.2mm_M3", {"": None}),
    "H3": unfitted("MountingHole_3.2mm_M3", {"": None}), "H4": unfitted("MountingHole_3.2mm_M3", {"": None}),
    "H11": unfitted("MountingHole_2.7mm_M2.5", {"": None}), "H12": unfitted("MountingHole_2.7mm_M2.5", {"": None}),
    "H13": unfitted("MountingHole_2.7mm_M2.5", {"": None}), "H14": unfitted("MountingHole_2.7mm_M2.5", {"": None}),
}

# Nets that must keep 0.5 mm from all other copper (a solder bridge would
# defeat a protection), and the nets that may have no via at all.
PROTECTED_NETS = ("DRAIN", "GATE", "VUSB", "VUSB_F", "VIN_SW", "VIN_F")
NO_VIA_NETS = ("SGND", "GATE", "NTC0", "NTC1")
# The only two places where two nets are joined by copper.
NET_TIES = {"NT1": {"GND", "PGND"}, "NT2": {"SGND", "GND"}}
# Nets that may have only the pads listed: nothing else may be joined to them.
EXACT_PADS = {"NTC0": {"J3.1", "R2", "R9", "R54"}}
MIN_SILK_HEIGHT = 1.0
MIN_SILK_STROKE = 0.15
