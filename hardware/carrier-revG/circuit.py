"""The circuit of the AutoOPTICS carrier board, revision G, as data.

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
    "100R": "C22775", "1k": "C21190", "2.2k": "C4190", "2.80k": "C22947", "4.7k": "C23162", "10k": "C25804", "20.0k": "C4184",
    "22k": "C31850", "47k": "C25819",
    "24.9k": "C25962", "30.1k": "C23000", "33.2k": "C23003", "34.8k": "C23141", "43.2k": "C23053", "100k": "C25803",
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
    "GND": "GND",
    "SCL": "SCL", "SDA": "SDA",
    "A0": "DAC",            # PA4, the processor's DAC output 1
    "A1": "DRAIN_DIV",      # PA5, an ADC input: the heater's low side, divided by four
    "6": "HEAT_EN",         # PC6
    "5": "LATCH_RST",       # PC7
    "9": "RUN",             # PB8
    "10": "INA_ALERT",      # PB9
    "11": "GND",            # PC3, strapped to ground: "this is a revision G board"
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

    # ---------------------------------------------------------------- power in
    # HRO DC-005C-20A: 1 centre pin, 2 sleeve, 3 switch (joined to the sleeve)
    "J20": part("Barrel jack 5.5/2.0", "BarrelJack_HRO_DC-005C-20A", "C84007", {1: "VIN_RAW", 2: "PGND", 3: "PGND"}),
    "J6": part("Screw terminal 2-way", TERMINAL, N["terminal"], {1: "VIN_RAW", 2: "PGND"}),  # DC IN 5-12V: + and -
    # AO3407A P-MOSFET, SOT-23 (AOS datasheet): 1 gate, 2 source, 3 drain
    "Q1": part("AO3407A", SOT23, "C15155", {1: "RP_GATE", 2: "VIN_P", 3: "VIN_RAW"}),
    "R20": r("100k", "RP_GATE", "PGND"),
    # BZT52C10, SOD-123: 1 cathode, 2 anode
    "D1": part("BZT52C10", "D_SOD-123", "C155227", {1: "VIN_P", 2: "RP_GATE"}),
    "F1": two("PTC 1.5A", "Fuse_1812_4532Metric", "C78695", "VIN_P", "VIN_F"),
    # SMBJ18A, SMB: 1 cathode, 2 anode
    "D2": part("SMBJ18A", "D_SMB", "C151256", {1: "VIN_F", 2: "PGND"}),
    "C20": two("10uF 50V", C1206, "C13585", "VIN_F", "PGND"),
    "C21": c("100nF", "VIN_F", "PGND"),
    # bulk capacitor for long input leads (TI SLUSEA4, section 11). Panasonic EEE-FT1V470AR, aluminium,
    # 5 x 5.8 mm: pad 1 is the positive terminal
    "C39": part("47uF 35V", "CP_Elec_5x5.8", "C193627", {1: "VIN_F", 2: "PGND"}),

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
    # 25 V parts: if the converter's switch fails short this node goes to the adapter's voltage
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
    "TP7": tp("FAULT_N"), "TP8": tp("RUN"), "TP9": tp("BUCK_EN"), "TP10": tp("PGND"),
    # (a mounting hole is one unplated, unnumbered pad on no net)
    "H1": unfitted("MountingHole_3.2mm_M3", {"": None}), "H2": unfitted("MountingHole_3.2mm_M3", {"": None}),
    "H3": unfitted("MountingHole_3.2mm_M3", {"": None}), "H4": unfitted("MountingHole_3.2mm_M3", {"": None}),
    "H11": unfitted("MountingHole_2.7mm_M2.5", {"": None}), "H12": unfitted("MountingHole_2.7mm_M2.5", {"": None}),
    "H13": unfitted("MountingHole_2.7mm_M2.5", {"": None}), "H14": unfitted("MountingHole_2.7mm_M2.5", {"": None}),
}

# Nets that must keep 0.5 mm from all other copper (a solder bridge would
# defeat a protection), and the nets that may have no via at all.
PROTECTED_NETS = ("DRAIN", "GATE", "VIN_RAW", "VIN_P", "VIN_F")
NO_VIA_NETS = ("SGND", "GATE", "NTC0", "NTC1")
# The only two places where two nets are joined by copper.
NET_TIES = {"NT1": {"GND", "PGND"}, "NT2": {"SGND", "GND"}}
# Nets that may have only the pads listed: nothing else may be joined to them.
EXACT_PADS = {"NTC0": {"J3.1", "R2", "R9", "R54"}}
MIN_SILK_HEIGHT = 1.0
MIN_SILK_STROKE = 0.15
