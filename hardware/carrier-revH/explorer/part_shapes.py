"""What each part looks like in board_explorer.html.

make_explorer.py asks shapes_for() for every part and gets back a list of
simple solids (boxes, cylinders, tubes, domes, printed markings) that the page
puts together. They are drawn from the parts' datasheet dimensions, close
enough to recognise each part on the bench; they are for looking at, not for
checking clearances (make_board.py does that, from its own numbers).

Everything here is in the part's own frame, as its footprint is drawn before
it is turned: millimetres from the footprint's origin, x to the right, y down,
z up off the board. The page turns each part to where it sits.

A solid is a list. Its first item says what it is:
    "b"  box            x1, y1, x2, y2, z0, height, colour, finish
    "r"  box with rounded upright corners      ... the same, then the radius
    "c"  upright cylinder or cone   x, y, z0, height, bottom radius, top radius, colour, finish
    "h"  cylinder lying down        axis ("x" or "y"), from, to, the other coordinate, z of its centre,
                                    radius, colour, finish, radius of the hole down its middle
    "g"  flat-sided tube lying down (a USB-C shell)   axis, from, to, other, z centre, width, height,
                                    wall, colour, finish
    "s"  dome (an ellipsoid)        x, y, z, radius along x, along y, along z, colour, finish
    "t"  printing on a top face     x, y, z, width, height, the text, degrees turned, colour
"""
import math
import re

# finishes
PLASTIC, GLOSS, TIN, GOLD, LENS, CERAMIC = 0, 1, 2, 3, 4, 5
TINC, GOLDC, STEELC = 0xc9cdd3, 0xd6ab45, 0xb4b8bf
EPOXY, HOUSING, CREAM = 0x1c1c1f, 0x141416, 0xd9d3bf
INK = 0xbfc2c6                      # laser marking on a black package


def bx(x1, y1, x2, y2, z0, h, colour, finish=PLASTIC):
    return ["b", min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2), z0, h, colour, finish]


def rb(x1, y1, x2, y2, z0, h, colour, finish=PLASTIC, radius=0.3):
    return ["r", min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2), z0, h, colour, finish, radius]


def cyl(x, y, z0, h, r, colour, finish=TIN, r_top=None):
    return ["c", x, y, z0, h, r, r if r_top is None else r_top, colour, finish]


def lying(axis, a1, a2, other, z, r, colour, finish=TIN, bore=0.0):
    return ["h", axis, min(a1, a2), max(a1, a2), other, z, r, colour, finish, bore]


def shell(axis, a1, a2, other, z, w, h, wall, colour, finish=TIN):
    return ["g", axis, min(a1, a2), max(a1, a2), other, z, w, h, wall, colour, finish]


def dome(x, y, z, rx, ry, rz, colour, finish=LENS):
    return ["s", x, y, z, rx, ry, rz, colour, finish]


def printing(x, y, z, w, h, text, turned=0, colour=INK):
    return ["t", x, y, z, w, h, text, turned, colour]


def lead(axis, at, body, tip, w, z_out, t=0.14):
    """A gull-wing lead: out of the body's side at height z_out, down, and a
    foot along the pad. axis "x": it runs along x at y = at, from the body's
    side (x = body) to its tip (x = tip)."""
    mid = body + (tip - body) * 0.42

    def piece(a1, a2, z0, h):
        if axis == "x":
            return bx(a1, at - w / 2, a2, at + w / 2, z0, h, TINC, TIN)
        return bx(at - w / 2, a1, at + w / 2, a2, z0, h, TINC, TIN)
    return [piece(body, mid, z_out, t), piece(mid - t / 2, mid + t / 2, 0.04, z_out + t - 0.04), piece(mid, tip, 0.04, t)]


def pin1(x, y, z, r=0.16):
    return cyl(x, y, z, 0.012, r, 0x55565c, PLASTIC)


def chip(length, width, height, body, cap=0.3, glaze=None, mark=None):
    """A chip resistor, capacitor, fuse or LED base: a ceramic block with a
    tinned cap wrapped round each end, lying along x."""
    out = [bx(-length / 2 + cap, -width / 2, length / 2 - cap, width / 2, 0.03, height - 0.03, body, CERAMIC)]
    for s in (-1, 1):
        out.append(bx(s * length / 2, -width / 2 - 0.012, s * (length / 2 - cap), width / 2 + 0.012, 0.02, height + 0.012, TINC, TIN))
    if glaze is not None:
        out.append(bx(-length / 2 + cap + 0.02, -width / 2 + 0.04, length / 2 - cap - 0.02, width / 2 - 0.04,
                      height, 0.02, glaze, GLOSS))
    if mark:
        out.append(printing(0, 0, height + 0.03, (length - 2 * cap) * 0.86, width * 0.7, mark, 0, 0xe8e8e8))
    return out


def resistor_code(value):
    """The number printed on a chip resistor: 10k is 103, 0.15 ohm is R15."""
    m = re.match(r"(\d+)R(\d+)|([\d.]+)\s*([RkM]?)", value)
    if not m:
        return ""
    if m.group(1) is not None:
        ohms = float(m.group(1) + "." + m.group(2))
    else:
        ohms = float(m.group(3)) * {"": 1, "R": 1, "k": 1e3, "M": 1e6}[m.group(4)]
    if ohms < 1:
        return "R" + ("%.2f" % ohms)[2:]
    if ohms < 10:
        return ("%.1f" % ohms).replace(".", "R")
    e = int(math.floor(math.log10(ohms))) - 1
    return "%d%d" % (round(ohms / 10 ** e), e)


def two_lead_diode(length, width, height, tip, lead_w, flat_leads):
    """A moulded diode along x, cathode (pad 1) to the left, with its band."""
    out = [bx(-length / 2, -width / 2, length / 2, width / 2, 0.08, height - 0.08, EPOXY, GLOSS),
           bx(-length / 2 + length * 0.1, -width / 2 + 0.02, -length / 2 + length * 0.26, width / 2 - 0.02, height, 0.015, 0xb9bbc0)]
    for s in (-1, 1):
        if flat_leads:                                  # thin leads out of the ends, bent down to the board
            out += lead("x", 0, s * length / 2, s * tip, lead_w, height * 0.45, 0.12)
        else:                                           # a wide tab folded under each end
            out.append(bx(s * length / 2, -lead_w / 2, s * tip, lead_w / 2, 0.02, height * 0.55, TINC, TIN))
    return out


def strip_socket(n, high=8.5):
    """A row of n sockets for the Feather's pins: the black strip, a square
    funnel and a pair of contacts at each position, and the tails through the
    board."""
    out = [bx(-1.27, -1.27, 1.27, (n - 1) * 2.54 + 1.27, 0.0, high, HOUSING, PLASTIC)]
    for k in range(n):
        y = k * 2.54
        out.append(bx(-0.62, y - 0.62, 0.62, y + 0.62, high, 0.02, 0x050506, PLASTIC))         # the hole
        for s in (-1, 1):
            out.append(bx(s * 0.5, y - 0.36, s * 0.36, y + 0.36, high, 0.035, GOLDC, GOLD))     # contacts, down inside it
        out.append(cyl(0, y, -1.6 - 1.6, 1.6, 0.25, TINC, TIN))                                 # the tail, behind the board
        out.append(cyl(0, y, -1.6 - 0.75, 0.75, 0.3, TINC, TIN, 0.78))                          # and its solder
    return out


def pin_header(n):
    """One of the screen's two pin headers, soldered from this side: the
    plastic strip in the gap between the boards, and each square pin standing
    through this board in a cone of solder (at full length, as before trimming)."""
    out = []
    for k in range(n):
        y = k * 2.54
        out.append(bx(-1.22, y - 1.22, 1.22, y + 1.22, -1.6 - 2.5, 2.5, HOUSING, PLASTIC))
        # An ordinary header's pin is 3 mm on one side of its plastic and 6 mm on the other. Drawn with
        # the short end through the screen (1.4 mm proud on the glass side, under the case's bezel) and
        # the long end through this board, 4.4 mm proud until it is trimmed.
        out.append(bx(-0.32, y - 0.32, 0.32, y + 0.32, -1.6 - 2.5 - 3.0, 3.0 + 2.5 + 6.0, GOLDC, GOLD))
        out.append(cyl(0, y, 0.0, 0.85, 0.8, TINC, TIN, 0.36))
    return out


def shapes_for(ref, footprint, value, pads):
    """The solids for one part. pads: (number, x, y) in the part's own frame."""
    out = []
    # ---------------------------------------------------------------- nothing stands on the board
    if ref.startswith(("H", "TP", "JP", "NT")):
        return out

    # ---------------------------------------------------------------- chips
    if footprint.startswith("R_0603"):
        return chip(1.6, 0.8, 0.45, 0xe6e3da, 0.3, 0x17171a, resistor_code(value))
    if footprint.startswith("R_2512"):
        return chip(6.3, 3.2, 0.6, 0xe6e3da, 0.6, 0x17171a, resistor_code(value))
    if footprint.startswith("R_1206"):
        return chip(3.2, 1.6, 0.6, 0xe6e3da, 0.5, 0x17171a, resistor_code(value))
    if footprint.startswith("C_0603"):
        return chip(1.6, 0.8, 0.8, 0xb39a78, 0.35)
    if footprint.startswith("C_0805"):
        return chip(2.0, 1.25, 1.25, 0xb39a78, 0.45)
    if footprint.startswith("C_1206"):
        return chip(3.2, 1.6, 1.6, 0xb39a78, 0.55)
    if footprint.startswith("Fuse_1812"):
        return chip(4.5, 3.2, 1.1, 0x3a4636, 0.7, 0x2c3729, "150")
    if footprint.startswith(("LED_0603", "LED_0805")):   # a tinted dome on a white base
        tint = {"green": 0x2fbf4a, "yellow": 0xf2c416, "red": 0xe0352b}.get(value, 0xf6f3df)
        if footprint.startswith("LED_0603"):
            return chip(1.6, 0.8, 0.3, 0xeeeeea, 0.3) + [rb(-0.5, -0.38, 0.5, 0.38, 0.3, 0.32, tint, LENS, 0.2)]
        return chip(2.0, 1.25, 0.35, 0xeeeeea, 0.4) + [rb(-0.6, -0.6, 0.6, 0.6, 0.35, 0.45, tint, LENS, 0.25)]

    # ---------------------------------------------------------------- small moulded packages
    if footprint == "SOT-23":
        out = [bx(-0.65, -1.45, 0.65, 1.45, 0.1, 0.95, EPOXY, GLOSS)]
        for _, x, y in pads:
            out += lead("x", y, math.copysign(0.65, x), math.copysign(1.22, x), 0.4, 0.42)
        return out
    if footprint in ("SOT-23-6", "SOT-23-5"):
        out = [bx(-0.8, -1.45, 0.8, 1.45, 0.1, 1.0, EPOXY, GLOSS), pin1(-0.45, -1.05, 1.1, 0.13)]
        for _, x, y in pads:
            out += lead("x", y, math.copysign(0.8, x), math.copysign(1.42, x), 0.4, 0.45)
        return out
    if footprint.startswith("TSSOP-16"):                 # the I/O expander: leads down both long sides
        out = [bx(-2.2, -2.5, 2.2, 2.5, 0.1, 1.0, EPOXY, GLOSS), pin1(-1.6, -2.0, 1.1, 0.18),
               printing(0.0, 0.2, 1.12, 3.2, 1.0, "TCA9554", 90)]
        for _, x, y in pads:
            out += lead("x", y, math.copysign(2.2, x), math.copysign(3.2, x), 0.25, 0.5, 0.15)
        return out
    if footprint == "SOT-583-8":
        out = [bx(-0.6, -1.05, 0.6, 1.05, 0.06, 0.55, EPOXY, GLOSS), pin1(-0.33, -0.78, 0.61, 0.09)]
        for _, x, y in pads:
            out.append(bx(math.copysign(0.6, x), y - 0.12, math.copysign(0.92, x), y + 0.12, 0.04, 0.12, TINC, TIN))
        return out
    if footprint.startswith("ESSOP-10"):
        out = [bx(-2.45, -1.95, 2.45, 1.95, 0.1, 1.4, EPOXY, GLOSS), pin1(-1.95, 1.4, 1.5, 0.2),
               printing(0.15, -0.15, 1.52, 3.6, 1.3, "CH224A")]
        for n, x, y in pads:
            if abs(y) > 2:
                out += lead("y", x, math.copysign(1.95, y), math.copysign(3.05, y), 0.4, 0.7, 0.16)
        return out
    if footprint.startswith("TMC2209_QFN"):
        out = [bx(-2.5, -2.5, 2.5, 2.5, 0.03, 0.82, EPOXY, GLOSS), pin1(-2.0, 2.0, 0.85, 0.2),
               printing(0, -0.5, 0.87, 4.0, 1.1, "TMC2209"), printing(0.2, 0.75, 0.87, 2.4, 0.75, "-LA")]
        for n, x, y in pads:                              # the little terminals that show on its sides
            if max(abs(x), abs(y)) > 2.2:
                if abs(x) > abs(y):
                    out.append(bx(math.copysign(2.4, x), y - 0.12, math.copysign(2.52, x), y + 0.12, 0.03, 0.2, TINC, TIN))
                else:
                    out.append(bx(x - 0.12, math.copysign(2.4, y), x + 0.12, math.copysign(2.52, y), 0.03, 0.2, TINC, TIN))
        return out
    if footprint.startswith("SMDIP-4"):                  # the optocoupler
        out = [bx(-3.25, -2.3, 3.25, 2.3, 0.35, 3.15, EPOXY, GLOSS), pin1(-2.5, -1.6, 3.5, 0.28),
               printing(0.4, 0.2, 3.52, 4.0, 1.5, "EL817", 90)]
        for _, x, y in pads:
            out += lead("x", y, math.copysign(3.25, x), math.copysign(5.3, x), 0.9, 1.7, 0.25)
        return out
    if footprint == "D_SMA":
        return two_lead_diode(4.3, 2.6, 2.2, 2.55, 1.5, False)
    if footprint == "D_SMB":
        return two_lead_diode(4.3, 3.6, 2.3, 2.7, 2.0, False)
    if footprint == "D_SOD-123F":
        return two_lead_diode(2.8, 1.8, 1.0, 1.85, 0.9, False)
    if footprint.startswith("SOT-223"):                  # three leads on one side, the wide tab on the other
        out = [bx(-1.75, -3.25, 1.75, 3.25, 0.1, 1.6, EPOXY, GLOSS)]
        for _, x, y in pads:
            out += lead("x", y, math.copysign(1.75, x), math.copysign(3.5, x), 3.0 if x > 0 else 0.7, 0.8, 0.25)
        return out
    if footprint.startswith(("MSOP-", "VSSOP-")):        # small chips with a row of leads down each long side
        half_x = min(abs(x) for _, x, _ in pads) - 0.65
        half_y = max(abs(y) for _, _, y in pads) + 0.45
        out = [bx(-half_x, -half_y, half_x, half_y, 0.1, 0.85, EPOXY, GLOSS), pin1(-half_x + 0.4, -half_y + 0.4, 0.95, 0.13)]
        for _, x, y in pads:
            out += lead("x", y, math.copysign(half_x, x), math.copysign(half_x + 0.95, x), 0.22, 0.45, 0.13)
        return out
    if footprint == "D_SOD-123":
        return two_lead_diode(2.7, 1.6, 1.1, 1.85, 0.6, True)
    if footprint == "D_SOD-323":
        return two_lead_diode(1.7, 1.3, 0.95, 1.28, 0.32, True)

    # ---------------------------------------------------------------- the big passives
    if footprint.startswith("CP_Elec"):                  # the aluminium can, positive (pad 1) to the left
        volts = (re.search(r"(\d+)\s*V", value) or [None, ""])[1]
        farads = (re.search(r"(\d+)\s*uF", value) or [None, ""])[1]
        size = re.search(r"CP_Elec_([\d.]+)x([\d.]+)", footprint)
        dia, tall = (float(size.group(1)), float(size.group(2))) if size else (6.3, 7.7)
        r, half = dia / 2, dia / 2 + 0.15
        return [rb(-half, -half, half, half, 0.0, 0.55, 0x151517, PLASTIC, 0.5),
                cyl(0, 0, 0.55, 0.5, r, 0xbfc3c9, TIN, r - 0.15), cyl(0, 0, 1.05, tall - 1.25, r, 0xc4c8ce, TIN),
                cyl(0, 0, tall - 0.2, 0.2, r, 0xc4c8ce, TIN, r - 0.2),
                printing(0, 0, tall + 0.02, dia - 0.4, dia - 0.4, "@cap %s|%sV" % (farads, volts)),
                bx(-half - 0.4, -0.4, -half + 1.0, 0.4, 0.02, 0.14, TINC, TIN), bx(half - 1.0, -0.4, half + 0.4, 0.4, 0.02, 0.14, TINC, TIN)]
    if footprint.startswith("L_Sunlord"):                # a moulded power inductor
        mark = value.replace("uH", "").replace(".", "R") if "uH" in value else value
        if "SWPA4018" in footprint:                      # the small one: 4 x 4 x 1.8 mm
            return [rb(-2.0, -2.0, 2.0, 2.0, 0.05, 1.75, 0x4a4c51, CERAMIC, 0.5),
                    bx(-2.05, -1.6, -1.2, 1.6, 0.02, 0.5, TINC, TIN), bx(1.2, -1.6, 2.05, 1.6, 0.02, 0.5, TINC, TIN),
                    printing(0, 0, 1.82, 2.4, 1.2, mark, 0, 0xd8d8d8)]
        return [rb(-3.55, -3.3, 3.55, 3.3, 0.05, 2.95, 0x4a4c51, CERAMIC, 0.7),
                bx(-3.6, -1.5, -2.7, 1.5, 0.02, 0.9, TINC, TIN), bx(2.7, -1.5, 3.6, 1.5, 0.02, 0.9, TINC, TIN),
                printing(0, 0, 3.02, 3.6, 1.7, mark, 0, 0xd8d8d8)]

    # ---------------------------------------------------------------- lights and the infrared receiver
    if footprint == "LED_side_2106":                     # lens toward -y, cathode (pad 1) to the left
        colour = {"white": 0xf6f3df, "blue": 0x2f62f2, "red": 0xe0352b, "yellow": 0xf2c416}
        tint = next((c for name, c in colour.items() if name in value), 0xf6f3df)
        return [bx(-1.05, -0.76, 1.05, 0.24, 0.0, 0.55, 0xdddcd4, CERAMIC),
                dome(0, -0.76, 0.28, 0.72, 0.16, 0.23, tint, LENS),
                bx(-1.06, -0.3, -0.72, 0.25, 0.0, 0.56, TINC, TIN), bx(0.72, -0.3, 1.06, 0.25, 0.0, 0.56, TINC, TIN)]
    if footprint.startswith("Vishay_TSOP752"):           # looks out toward -y through two moulded lenses
        out = [bx(-3.4, -1.86, 3.4, 0.64, 0.0, 3.0, 0x16090a, GLOSS),
               dome(-1.7, -1.86, 1.75, 1.05, 0.72, 1.15, 0x2a0b0d, LENS), dome(1.7, -1.86, 1.75, 1.05, 0.72, 1.15, 0x2a0b0d, LENS)]
        for _, x, y in pads:
            out.append(bx(x - 0.38, 0.5, x + 0.38, 1.05, 0.0, 0.2, TINC, TIN))
        return out

    # ---------------------------------------------------------------- connectors
    if footprint.startswith("TerminalBlock_"):           # a two-way screw terminal: wires go in at +y, screws on top
        green = 0x2e9e4f
        out = [bx(-1.75, -3.15, 5.25, 4.55, 0.0, 5.6, green), bx(-1.75, -3.15, 5.25, 1.6, 5.6, 3.2, green)]
        for _, x, y in pads:
            out.append(cyl(x, -0.6, 8.8, 0.05, 1.3, 0xc9cdd3, TIN))                              # the screw's head
            out.append(bx(x - 0.9, -0.75, x + 0.9, -0.45, 8.85, 0.03, 0x3a3d42))                 # and its slot
            out.append(bx(x - 1.1, 4.5, x + 1.1, 4.58, 1.6, 2.6, 0x0c0c0e))                      # where the wire goes in
            out.append(cyl(x, y, -1.6 - 2.2, 2.2, 0.4, TINC, TIN))                               # the pin, behind the board
        return out
    if footprint.startswith("PinSocket_1x"):
        tall = re.search(r"([\d.]+) mm high", value)
        return strip_socket(len(pads), float(tall.group(1)) if tall else 8.5)
    if footprint.startswith("PinHeader_1x"):
        return pin_header(len(pads))
    if footprint.startswith("JST_SH"):                   # the QT socket: mouth toward +y, tails at the back
        out = [bx(-3.0, -1.05, 3.0, -0.2, 0.0, 2.9, CREAM), bx(-3.0, -0.2, 3.0, 3.2, 0.0, 0.5, CREAM),
               bx(-3.0, -0.2, 3.0, 3.2, 2.45, 0.45, CREAM), bx(-3.0, -0.2, -2.45, 3.2, 0.5, 1.95, CREAM),
               bx(2.45, -0.2, 3.0, 3.2, 0.5, 1.95, CREAM)]
        for k in (-1.5, -0.5, 0.5, 1.5):
            out.append(bx(k - 0.11, -0.2, k + 0.11, 2.6, 1.0, 0.22, TINC, TIN))                 # the contact inside
            out.append(bx(k - 0.15, -2.35, k + 0.15, -1.05, 0.03, 0.2, TINC, TIN))             # its tail
        for s in (-1, 1):
            out.append(bx(s * 2.2, 0.9, s * 3.4, 2.9, 0.02, 0.22, TINC, TIN))                   # the two hold-down tabs
            out.append(bx(s * 3.0, 0.9, s * 3.18, 2.9, 0.02, 1.6, TINC, TIN))
        return out
    if footprint.startswith("XH_4_side"):                # the motor socket: mouth toward +y, shrouded all round
        out = [bx(-6.2, -2.45, 6.2, -0.6, 0.0, 6.1, CREAM), bx(-6.2, -0.6, 6.2, 5.35, 0.0, 0.8, CREAM),
               bx(-6.2, -0.6, -5.4, 5.35, 0.8, 4.5, CREAM), bx(5.4, -0.6, 6.2, 5.35, 0.8, 4.5, CREAM)]
        # the roof, with the two slots the plug's latching ribs run in
        for x1, x2 in ((-6.2, -3.1), (-2.1, 2.1), (3.1, 6.2)):
            out.append(bx(x1, -0.6, x2, 5.35, 5.3, 0.8, CREAM))
        out.append(bx(-3.1, -0.6, -2.1, 2.2, 5.3, 0.8, CREAM))
        out.append(bx(2.1, -0.6, 3.1, 2.2, 5.3, 0.8, CREAM))
        for k in (-3.75, -1.25, 1.25, 3.75):
            out.append(bx(k - 0.32, -0.6, k + 0.32, 4.6, 2.7, 0.64, GOLDC, GOLD))               # the square pin
            out.append(bx(k - 0.35, -4.5, k + 0.35, -2.45, 0.03, 0.25, TINC, TIN))             # its tail on the pad
        for s in (-1, 1):
            out.append(bx(s * 6.2, -0.3, s * 7.6, 3.1, 0.02, 0.3, TINC, TIN))                   # the solder tabs at the sides
            out.append(bx(s * 6.2, -0.3, s * 6.45, 3.1, 0.02, 2.4, TINC, TIN))
        return out
    if footprint.startswith("Jack_3.5mm"):               # plug goes in from -x
        out = [bx(-6.35, -3.0, 5.75, 3.0, 0.0, 5.0, HOUSING, GLOSS),
               lying("x", -8.35, -6.35, 0, 2.5, 2.5, HOUSING, GLOSS, 1.8),                      # the collar
               lying("x", -6.3, -3.0, 0, 2.5, 1.78, 0x060607, PLASTIC),                         # the dark of the hole
               lying("x", -6.9, -6.2, 0, 2.5, 1.95, GOLDC, GOLD, 1.75)]                         # the sleeve contact's rim
        for n, x, y in pads:
            if n and abs(y) > 2.5:                       # a contact's tab: down the side and out along the pad
                side = math.copysign(1, y)
                out.append(bx(x - 0.45, side * 3.0, x + 0.45, side * 3.12, 0.0, 1.9, TINC, TIN))
                out.append(bx(x - 0.45, side * 3.0, x + 0.45, side * 4.2, 0.02, 0.2, TINC, TIN))
        return out
    if footprint.startswith("USB_C_Receptacle"):         # mouth toward +y
        out = [shell("y", -3.65, 3.7, 0, 1.63, 8.94, 3.26, 0.3, STEELC, TIN),
               bx(-4.1, -3.6, 4.1, -2.6, 0.35, 2.56, 0x101012, PLASTIC),                        # the moulding at the back
               bx(-3.35, -2.6, 3.35, 3.0, 1.28, 0.7, 0x101012, PLASTIC)]                        # the tongue
        for k in range(12):
            x = -2.75 + k * 0.5
            out.append(bx(x - 0.1, -1.6, x + 0.1, 2.8, 1.98, 0.02, GOLDC, GOLD))
        return out
    if footprint.startswith(("XKB5858", "SW_XKB5858")):  # the power button: plunger toward -y
        out = [bx(-2.9, -3.8, 2.9, 1.3, 0.25, 5.55, HOUSING, GLOSS),
               bx(-2.75, -3.65, 2.75, 1.15, 5.8, 0.06, 0x2a2a2e, PLASTIC),                      # the lid, a shade lighter
               bx(-2.2, -4.0, 2.2, -3.8, 0.9, 4.0, 0x242428, PLASTIC),                          # the collar the plunger runs in
               rb(-1.8, -6.3, 1.8, -4.0, 1.4, 3.0, 0xd6d6d0, GLOSS, 0.35)]                      # the plunger
        for _, x, y in pads:
            out.append(bx(x - 0.35, y - 0.12, x + 0.35, y + 0.12, -1.6 - 0.4, 0.4 + 1.6 + 0.25, TINC, TIN))    # a flat leg, 2 mm long
            out.append(cyl(x, y, -1.6 - 0.4, 0.4, 0.3, TINC, TIN, 0.75))                                     # its solder, behind
        return out

    # ---------------------------------------------------------------- anything not drawn specially: a plain block on its pads
    xs, ys = [p[1] for p in pads], [p[2] for p in pads]
    return [bx(min(xs) - 0.3, min(ys) - 0.3, max(xs) + 0.3, max(ys) + 0.3, 0.05, 1.0, EPOXY, GLOSS)]


def top_of(shapes):
    """How far the part stands off the board, for placing its name above it."""
    top = 0.0
    for s in shapes:
        if s[0] in ("b", "r"):
            top = max(top, s[5] + s[6])
        elif s[0] == "c":
            top = max(top, s[3] + s[4])
        elif s[0] == "h":
            top = max(top, s[5] + s[6])
        elif s[0] == "g":
            top = max(top, s[5] + s[7] / 2)
        elif s[0] == "s":
            top = max(top, s[3] + s[6])
    return round(top, 2)
