# Carrier board, revision G

Revision G keeps everything about revision F's sensing and adds a heater supply
of its own. The stage no longer needs a bench supply: a wall adapter plugs into
the board, the board sets a steady heater current that the screen controls, and
a cutoff on the board turns the heater off without the firmware's help.

**Status: designed, simulated and reviewed, not built.** No revision G board
exists. The circuit has been simulated and checked against the parts'
datasheets, and the layout has been reviewed by someone who did not draw it,
but nothing here has carried a current. Revision F, in
[`../carrier/`](../carrier/), is the board that has been ordered.

![The board, drawn from its design files](carrier_render.png)

## What it does

- Holds the Feather STM32F405 and the ADS122C04 breakout in sockets, as
  revision F does, with the same sensing network under the breakout. The
  [revision F guide](../carrier/README.md) describes that side; nothing in it
  has changed, pad for pad.
- Takes a wall adapter on a barrel jack (5.5 mm barrel, 2.0 mm pin, centre
  positive), 5 V to 12 V. The common 5.5 × 2.1 mm plug fits it. A two-way
  screw terminal marked `DC IN` is wired in parallel with the jack for a
  supply that has bare leads.
- Drives the heater with a steady current from 0 to 0.78 A, set by the
  firmware. The Adafruit MOSFET driver breakout of earlier revisions is gone;
  its job is done on the board.
- Measures the heater's current and the voltage across it.
- Cuts the heater supply by itself, and keeps it off, if the block passes
  about 38 °C, if the block sensor's lead opens or shorts, if the heater
  current goes over about 0.9 A, or if the heater supply misbehaves.
- Sends everything that goes to the stage out over the top edge: the two
  sensor terminals and the `HEATER` terminal.

The board is 83 × 66 mm, two layers. The board house fits every part on it.

## The heater supply

```
jack / DC IN ── reverse-polarity switch ── fuse ── step-down to 1.8 V
   ── current monitor ── HEATER terminal ── (heater) ── pass transistor ── 0.1 Ω ── ground
```

- **Reverse polarity.** A P-channel MOSFET (Q1) stands in the positive lead.
  An adapter wired backwards turns nothing on and damages nothing.
- **Input.** A resettable fuse (1.5 A hold), a transient suppressor, and
  ceramic and electrolytic capacitors follow it.
- **Step-down.** A TPS62933F converter (U2) makes a 1.8 V rail from the
  adapter's voltage. It switches at 638 kHz. The temperature ADC rejects
  interference least at multiples of its own 256 kHz, and 638 kHz sits midway
  between two of them (512 and 768 kHz).
- **Current regulator.** The heater sits between the rail and a MOSFET (Q2)
  that is held partly on. An op-amp (U3) compares the voltage across a 0.1 Ω
  resistor under the MOSFET with a level set by the Feather's DAC, and turns
  the MOSFET until the two agree. The heater current is therefore steady, not
  switched, and follows the DAC from zero to full scale.
- **Full scale.** The firmware's 100 % power is 0.78 A. With the DAC at the
  top of its range the board cannot pass more than 0.85 A, whatever the
  firmware asks.
- **Zero.** A small fixed offset makes any DAC output below 0.25 V mean no
  current at all, because the DAC cannot be relied on to reach 0 V.
- **Heat.** The pass transistor turns between 0.3 and 0.6 W into heat,
  depending on the current. It stands on a copper area in the top right
  corner, the corner furthest from the sensing network.

The current monitor (INA226, at I²C address 0x41) reads the heater current
through a 0.05 Ω shunt and the voltage on the heater's + side. The heater's −
side reaches the Feather's A1 pin through a divider, so the firmware has the
voltage across the heater and its leads as well.

## The cutoff

Four comparators watch the board, and any one of them trips a latch:

| Trip | Acts when | Where it sits |
|---|---|---|
| Block too hot | the block sensor reads above 37.1 to 38.8 °C (37.95 °C nominal) | fixed by two 0.1 % resistors |
| Sensor lead | the block sensor reads open circuit; a short reads as too hot | above 33 kΩ |
| Too much current | the heater current passes 0.86 to 0.94 A | |
| Supply fault | the 1.8 V rail rises above 2.3 to 2.7 V | what a failed step-down does |

The ranges are every tolerance at its worst, added up. The first two watch the
block sensor's own divider, the node the ADC reads, through a 10 kΩ resistor.
That node is the `NTC BLOCK` terminal, and nothing in the firmware can point
the cutoff at the other one: the sensor in the block has to be wired to
`NTC BLOCK`.

The latch, once tripped, disables the step-down and clamps the pass
transistor's gate to ground. Either alone stops the heater current. It stays
tripped until the firmware resets it, and a reset does nothing while a trip is
still present.

A 100 nF capacitor on the latch's fault line holds it tripped while the 3.3 V
rail comes up, as long as that rail rises in a few milliseconds. The
comparators' datasheet no longer promises a known output at power-up, so
nothing else does. A latch that came up set would still heat nothing: the
supply also needs pin 6 high, and the current setting rests at zero.

The step-down's enable needs two things at once: the latch set, and the
Feather's pin 6 high. A Feather that is in reset, absent or unpowered holds the
supply off. With the adapter plugged in and no USB power, the supply stays off.

With the over-temperature trip at about 38 °C, the firmware limits its own
cutoff to 37 °C on this board, and the highest setpoint is therefore 36 °C.

## How the Feather connects

| Feather pin | Net | Use |
|---|---|---|
| 3V, GND | 3V3, GND | power for the sensing network, the op-amp, the comparators and the latch |
| SDA, SCL | I²C | ADC breakout (0x40) and current monitor (0x41) |
| A0 | DAC | sets the heater current |
| A1 | DRAIN_DIV | the heater's − side, divided by 4.01 |
| 6 | HEAT_EN | high to enable the heater supply |
| 5 | LATCH_RST | a rising edge sets the latch |
| 9 | RUN | reads high while the latch is set |
| 10 | INA_ALERT | the current monitor's alert output (not used by the firmware yet) |
| 11 | GND | tied to ground: this is how the firmware knows the board is revision G |

The other pins land on contacts that go nowhere. A Feather plugged in one
position off, or turned end for end, leaves the carrier unpowered: in none of
those positions does a supply pin meet anything but an empty contact.

## Firmware

Revision G needs firmware 0.4.1 or later. That firmware runs on every board
and tells them apart by pin 11.

Two rules of the firmware belong with the board.

**No current is asked for until the heater rail is up.** The DAC is at zero
whenever the heater supply is disabled, for the first 20 ms after it is
enabled, and from then until the current monitor reads at least 1.5 V on the
rail. Enabling the supply does not make a rail: the adapter may not be plugged
in. The current regulator is an integrator. Asked for current while the rail
is down, it winds its output up to its own supply, and when the rail arrives
the pass transistor is fully on until the loop has unwound. Simulated, that is
up to 1.3 A for about a millisecond, which with most parts is enough to trip
the over-current comparator. With the DAC at zero the loop is back at rest
within 50 ms. A rail that stays away for three seconds, or keeps dropping out
under load, is fault 128, and the message names the adapter. Nothing on the
board enforces this rule, and a constant in the firmware (`RAIL_UP_V`) has to
follow the rail if its voltage is ever changed.

**`swap 1` is refused.** On earlier boards that command tells the firmware
that the block sensor is on the other input. Here it would leave the board's
cutoff watching the oil sensor, which runs well below the block.

## Connections

- **Adapter:** 5 V at 1 A or more is enough. 9 V and 12 V adapters work as
  well. The barrel's centre is positive, and the plug is 5.5 × 2.1 mm; a
  5.5 × 2.5 mm plug goes in but does not grip the pin.
- **No more than 18 V.** The transient suppressor across the input (D2)
  starts to conduct at 20 V. A 19 V laptop supply is at its edge, and a 24 V
  adapter drives it hard until it fails or the fuse opens.
- **`DC IN`:** `+` and `−` as marked, in parallel with the jack. One or the
  other is used, not both. The fuse can interrupt 20 A at most, which any wall
  adapter stays under; a battery or a large bench supply on these terminals
  needs a fuse of its own.
- **`HEATER`:** the heater's two leads, either way round.
- **`NTC BLOCK`:** the sensor in the block, and only that one: the board's
  cutoff watches this terminal.
- **`NTC OIL`:** as on revision F.

## First power-up

Before the heater is connected:

1. **With the Feather out of its sockets and the adapter plugged in, the
   `VRAIL` test pad reads 0 V** against the `GND` pad beside it. Any voltage
   there means the step-down is running with nothing asking it to, and the
   likeliest cause is a solder bridge between two neighbouring pins of U2. The
   Feather has to be out for this check, because such a bridge would put the
   adapter's voltage on one of its pins.
2. With the Feather in, USB connected, the adapter plugged in and the heater
   off on the screen, `VRAIL` still reads 0 V and `RUN` reads 0 V.
3. Pin 1 of every chip and transistor is where the silkscreen puts it, and the
   electrolytic capacitor's stripe is away from its `+` mark.

Eight test pads are labelled on the board: `VRAIL`, `GND`, `GATE`, `SENSE`,
`SET`, `FAULT_N`, `RUN` and `BUCK_EN`, besides `A2` under the ADC breakout.

## Ordering

`fab/` holds the Gerber zip, the parts list (`bom.csv`) and the placement file
(`placement.csv`) for JLCPCB with assembly: 2 layers, 1.6 mm, 1 oz copper. 90
parts are fitted.

Three things need a look in the order form's preview before paying:

- **Rotation of eleven parts.** U2, U3, U4, U5, U6, Q1, Q2, Q3, D3, D4 and D5
  carry a rotation correction for the board house's library. Each one's pin 1
  should fall on the board's pin 1 mark. The corrections come from laying the
  library's own footprints over the board's pads, not from a preview.
- **C39's polarity.** Its `+` end is toward D2.
- **The barrel jack.** The board house lists it as hand-soldered; the order
  form says whether they will fit it.

Stock was checked on 22 and 23 December 2026 and changes. The thinnest then
were the comparators (TLV9032DGKR, about 1,000) and the fuse.

## The case

`case/` holds a printed case in two halves. `base.stl` is a shallow tray the
board sits in, and `lid.stl` comes down over it. Closed, it measures
88 × 71 × 26.5 mm.

![The case with its lid lifted](case/case.png)

- **Screws.** Four M3 × 12 countersunk screws go in from underneath, through
  the tray and the board's four mounting holes, into posts in the lid, where
  they cut their own thread. The board is clamped between the two halves and
  no screw shows on top. M3 × 16 fits as well.
- **Openings.** The Feather's USB-C socket on the left. On the top edge, a
  slot for the two wires of each terminal: `NTC BLOCK`, `NTC OIL`, `HEATER`.
  On the right, a slot for `DC IN` and a window for the barrel jack, wide
  enough for a plug's moulding to reach it. The lid has each name engraved
  beside its opening, and `+` and `–` beside the two `DC IN` screws.
- **Wiring with the lid off.** The tray's wall stops below the board, so every
  terminal screw is in the open. The slots in the lid are open at the bottom:
  the lid lifts off and goes back on with the wires in place.
- **Air.** Slots high in the walls at the power end let warm air out. They are
  in the walls and not in the top, so nothing dripped on the lid runs in.
- **Printing.** Both files lie the way they go on the bed, the lid upside
  down. Neither needs supports. 0.2 mm layers; about 12 g for the tray and
  29 g for the lid. PETG suits it better than PLA, because the pass transistor
  runs warm.

The thickness adds up like this:

| | mm |
|---|---|
| Floor of the tray | 1.2 |
| Room for the pins under the board | 3.0 |
| The board | 1.6 |
| The Feather on its sockets, to the top of its battery socket | 18.6 |
| Air above it | 0.9 |
| Top of the lid | 1.2 |

The Feather standing on 8.5 mm sockets is most of it: 11 mm is the space
between the two boards. The barrel jack is 11 mm tall and the terminals 8.8 mm,
so a Feather soldered straight to the carrier would bring the case to about
19 mm and no lower.

`case/make_case.sh` rebuilds all of it. `make_case.py` reads the board file
for the outline, the holes, the connectors and a box for every fitted part;
`case.scad` (OpenSCAD) is the case, with the numbers worth changing at its top.
The script then checks that nothing on the board comes within 0.3 mm of the
case, and that both plugs and all eight wires reach their connectors, and stops
if either fails.

## The design files

- `circuit.py` is the circuit as data: every part, its value, its footprint,
  its part number, and the net on each of its pads.
- `make_board.py` draws the board with KiCad's `pcbnew` module, and
  `make_fab.sh` runs it, runs KiCad's design-rule check, runs
  `check_netlist.py` and writes `fab/`.
- `check_netlist.py` reads the drawn board back and stops if any pad's net
  differs from `circuit.py`, or if any silkscreen text is under 1.0 mm high.
- `sim/` holds the simulation of the current regulator (ngspice) and the
  arithmetic for the trips: `sim/run.py` runs all of it.

## What the simulation covers

`sim/run.py` sweeps the current regulator over 272 combinations of the spread
the datasheets allow in the pass transistor, the op-amp, the heater's
resistance and the inductance of its leads.

- Phase margin is 61° at the least.
- A step in the current asked for does not overshoot, and settles within 6 to
  27 ms.
- Full current is reached with the weakest transistor, 1.7 Ω of heater and
  leads, and the rail 5 % low.
- The four trips sit where the table above puts them.
- The step-down's enable is off in every state in which it has to be.

The op-amp and the MOSFET are modelled from datasheet figures, not from their
makers' own models.

## What is not proven

- The board has not been built. Nothing in it has been measured.
- The step-down converter itself is not simulated. Its values follow TI's
  datasheet equations, and its output capacitance sits between the minimum and
  the typical figures scaled from TI's table, which has no row for 1.8 V.
- The pass transistor passes 1 A at 3 V of gate drive by its typical curves.
  Its datasheet guarantees a figure only at 4.5 V.
- A shorted heater is not noticed by the board itself: the regulator holds
  the current and the pass transistor takes the extra heat. The firmware
  catches it within three seconds from the heater's voltage and current
  (fault 128), along with a heater that is unplugged and a current that is
  more than was asked for. That check has only run in simulation.
- A supply that dips for less than about 50 ms is over before the firmware
  can take the current setting to zero. The regulator overshoots as the rail
  returns, and the over-current trip is what answers it.
- The case has not been printed. The height it allows above the carrier is
  added up, not measured: the sockets and headers from their drawings, the
  Feather's battery socket taken as 6.0 mm, and the pins under the board taken
  as 2.6 mm at most. `feather_top`, `headroom` and `under` in `case/case.scad`
  are the numbers to change.
- The heater's own resistance has not been measured. The rail is 1.8 V to
  leave room for it, and can come down once it is known, which lowers the heat
  in the pass transistor.
