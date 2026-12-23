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
  positive), 5 V to 12 V. A two-way screw terminal marked `DC IN` is wired in
  parallel with the jack for a supply that has bare leads.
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
  adapter's voltage. It switches at 638 kHz, a frequency chosen to sit midway
  between two multiples of the temperature ADC's 256 kHz, where that ADC
  rejects interference least.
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

The latch, once tripped, disables the step-down and clamps the pass
transistor's gate to ground. Either alone stops the heater current. It stays
tripped until the firmware resets it, and a reset does nothing while a trip is
still present. The latch powers up tripped.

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

Revision G needs firmware 0.4.0 or later. That firmware runs on every board
and tells them apart by pin 11.

One rule of the firmware belongs with the board. The DAC is at zero whenever
the heater supply is disabled, and for the first 20 ms after it is enabled.
The current regulator is an integrator: asked for current while the supply is
down, it winds its output up to the rail, and when the supply arrives the pass
transistor is fully on until the loop has unwound. Simulated, that is 1.1 A
for some milliseconds, enough to trip the over-current comparator. Nothing on
the board enforces the rule.

## Connections

- **Adapter:** 5 V at 1 A or more is enough. 9 V and 12 V adapters work as
  well. The barrel's centre is positive.
- **`DC IN`:** `+` and `−` as marked, in parallel with the jack. One or the
  other is used, not both.
- **`HEATER`:** the heater's two leads, either way round.
- **`NTC BLOCK`, `NTC OIL`:** as on revision F.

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
- The heater's own resistance has not been measured. The rail is 1.8 V to
  leave room for it, and can come down once it is known, which lowers the heat
  in the pass transistor.
