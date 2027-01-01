# Carrier board, revision H

Revision H is revision G with one cable. Everything comes in through the
Feather's own USB-C socket: the link to the computer, the power for the
sensing, and the power for the heater. The barrel jack and the `DC IN` terminal
of revision G are gone, and an on/off switch and four status lights are added.

**Status: designed and simulated, not built.** No revision H board exists. The
sensing network, the current regulator and the cutoff are revision G's,
unchanged; the way in from USB and the ground arrangement are new.
[Revision G's guide](../carrier-revG/README.md) describes the parts the two
share, and revision F, in [`../carrier/`](../carrier/), is the board that has
been ordered.

![The board, drawn from its design files](carrier_render.png)

`board_explorer.html` is the board as a model to turn round in a web browser:
every part and every connection can be clicked, to read what it is for and to
see its tracks and pins light up. It is one file and needs nothing else.

## What it does

- Holds the Feather STM32F405 and the ADS122C04 breakout in sockets, with the
  same sensing network under the breakout as revisions F and G.
- Takes all of its power from the Feather's USB-C socket. Any USB port on a
  computer runs it; the most it asks for is 0.5 A.
- Drives the heater with a steady current from 0 to 0.78 A, set by the
  firmware, and measures that current and the voltage across the heater.
- Cuts the heater supply by itself, and keeps it off, if the block passes
  about 38 °C, if the block sensor's lead opens or shorts, if the heater
  current goes over about 0.9 A, or if the heater supply misbehaves.
- Switches the whole instrument off at a push button on its right-hand edge.
- Shows its state on four lights beside the button: `POWER`, `LINK`, `HEAT`
  and `FAULT`.
- Sends everything that goes to the stage out over the top edge: the two
  sensor terminals and the `HEATER` terminal.

The board is 83 × 66 mm, two layers. The board house fits every part on it.

## Power from USB

```
Feather's USB pin ── fuse ── switch with a current limit ── filter ── step-down to 1.8 V
   ── current monitor ── HEATER terminal ── (heater) ── pass transistor ── 0.1 Ω ── ground
```

- **The feed.** The Feather's `USB` pin is wired straight to its socket. The
  carrier takes the heater's power from that pin, and the Feather powers the
  3.3 V side from the same socket through its own regulator, as before.
- **Fuse and clamp.** A resettable fuse (F1, 1.5 A hold) and a 5 V transient
  suppressor (D2) come first.
- **The switch.** A TPS2553 (U7) stands between the fuse and everything else.
  It limits what the heater side can draw to between 0.47 and 0.57 A, it
  brings its output up gently, and it is open unless the cutoff latch is set.
  Its fault output goes to the Feather.
- **The filter.** 10 µF, a 2.2 µH inductor (L2), then the step-down's own
  10 µF and a 47 µF aluminium capacitor whose resistance damps the filter.
  It keeps the step-down's switching ripple off the cable and off the
  Feather's 5 V.
- **From there on** the supply is revision G's: a TPS62933F step-down to
  1.8 V at 638 kHz, the current monitor, the heater, the pass transistor and
  the op-amp that holds the current at the level the Feather's DAC sets.

What the board takes from the port, Feather included:

| | From the port |
|---|---|
| Heater off | under 0.1 A |
| Holding a temperature a few degrees above the room | 0.15 to 0.25 A |
| The firmware's full power (0.78 A in the heater), port at 5.0 V | 0.41 A |
| The same with 4.4 V at the Feather and every tolerance against it | 0.49 A |
| The most it can take with something failed on the heater side | 0.67 A |

A bus-powered hub, which allows each of its ports 0.1 A, cannot run the
heater. The step-down's efficiency in these figures is an estimate (85 to
91 %); its maker publishes no curve for a 5 V input.

A port that sags badly is the other limit. The step-down is specified down to
3.8 V at its own input, which is about 4.0 V at the Feather's USB pin at full
power.

## The grounds

The point of the arrangement is that none of the current the heater supply
takes from USB flows through the ground the sensors are measured against.

- The Feather has one ground pin. It is the **power ground** (`PGND`):
  everything the board takes from USB returns through it, on copper of its own
  along the bottom edge of the board.
- The **quiet ground** (`GND`) carries the sensing network, the ADC breakout,
  the op-amp, the comparators and the latch. It meets the power ground at one
  point only, NT1, at the ground end of the current-sense resistor, so that the
  current regulator's reference is the resistor's own ground.
- The **sensors' ground** (`SGND`) meets the quiet ground at one point only,
  NT2, as on revision G.
- A 100 nF capacitor (C40) between the two grounds beside the Feather's ground
  pin gives fast edges a short way back. It passes no steady current.

The quiet ground therefore carries a few milliamps at most. It sits a few
millivolts away from the Feather's own ground, by an amount that moves with
the heater's power. The temperature measurement is a ratio taken entirely on
the carrier and does not see that. The heater's current setting sees about one
thirty-sixth of it, and the reading of the heater's − side sees all of it,
which is two or three per cent of the heater's voltage at full power.

## On and off

SW1 is a push-on, push-off switch lying on the board with its plunger out over
the right-hand edge. Pushed in and latched, the instrument is on. Out, it
holds the Feather's enable pin low through 100 Ω: the Feather's regulator
turns off, the 3.3 V rail is discharged, the latch loses its supply, and the
input switch and the step-down both go off with it. What is left is about
half a milliamp in the Feather's own pull-up resistor, up to about as much
again in the input clamp, and the Feather's battery charger, which is wired to
the socket and stays powered.

A 100 nF capacitor filters the enable line. It is no larger because it sits
directly on the enable pin of the Feather's regulator, and whatever it holds
goes into that pin if the cable is pulled out with the switch in.

## The lights

Four lights stand in a row beside the switch.

| Light | Colour | Lit by | Means |
|---|---|---|---|
| `POWER` | green | the 3.3 V rail | the instrument is switched on and has power |
| `LINK` | green | the firmware | the screen is talking to the board: a command within the link timeout |
| `HEAT` | yellow | the board itself | the heater supply is enabled: the cutoff latch is set and the Feather's pin 6 is high |
| `FAULT` | red | the firmware | steady: a fault has turned the heater off and has not been cleared. Flashing: a fault is present that has turned nothing off, such as a sensor unplugged with the heater off |

`HEAT` needs no firmware and cannot be wrong about the supply: its current
comes from pin 6 and returns through a transistor that the latch's own output
turns on, so it is lit exactly while the step-down is enabled. It shows that
the heater supply is on, not how much current is flowing; while a temperature
is held it stays lit.

With `POWER` lit and `LINK` dark, the board is running and no screen is
connected. With everything dark and the cable in, the switch is out.

## The cutoff

Revision G's cutoff is unchanged: four comparators (block too hot, sensor
lead, too much current, supply fault) and a latch that stays tripped until the
firmware resets it. [Revision G's guide](../carrier-revG/README.md#the-cutoff)
gives the thresholds.

A tripped latch now does three things, and any one of them stops the heater:

1. It opens the input switch, so the heater side has no supply at all.
2. It disables the step-down.
3. It clamps the pass transistor's gate to ground.

The latch comes up tripped when the instrument is switched on, so the input
switch stays open until the firmware first sets the latch.

The input switch also bounds the two-failure case. With the step-down's own
switch failed short and the pass transistor failed short together, the heater
is connected to 5 V; the switch then holds it to 0.57 A at most, which is less
heat than ordinary full power, and the supply-fault trip opens the switch.

The block sensor has to be wired to `NTC BLOCK`: the cutoff watches that
terminal and nothing in the firmware can point it at the other one.

## How the Feather connects

| Feather pin | Net | Use |
|---|---|---|
| USB | VUSB | 5 V from the socket, to the heater supply |
| GND | PGND | the one ground pin: the power ground |
| 3V | 3V3 | power for the sensing network, the op-amp, the comparators and the latch |
| EN | FEN | pulled low by the on/off switch |
| SDA, SCL | I²C | ADC breakout (0x40) and current monitor (0x41) |
| A0 | DAC | sets the heater current |
| A1 | DRAIN_DIV | the heater's − side, divided by 4.01 |
| A2 | VIN_DIV | the step-down's input voltage, divided by 3 (not used by the firmware yet) |
| A3 | SW_FLT | low while the input switch is limiting or too hot |
| A4 | FAULT_LED | high lights `FAULT` |
| A5 | LINK_N | low lights `LINK` |
| 6 | HEAT_EN | high to enable the step-down |
| 5 | LATCH_RST | a rising edge sets the latch |
| 9 | RUN_MCU | reads high while the latch is set; through 1 kΩ |
| 10 | INA_ALERT | the current monitor's alert output (not used by the firmware yet) |
| 11 | STRAP_G | to ground through 1 kΩ: steady current drive and a cutoff latch, as on revision G |
| 12 | STRAP_H | to ground through 1 kΩ: powered from USB |

The other pins land on contacts that go nowhere.

## Firmware

Revision H needs firmware 0.5.0 or later. That firmware runs on every board.
It tells revision H by pin 12 and drives it as it drives revision G: the
current drive, the latch, the wait for the heater rail and the heater check
are the same. What it adds for this board:

- the `LINK` and `FAULT` lights;
- its own words for a heater rail that stays away or keeps dropping out
  (fault 128): that the USB port is not holding its voltage, or, when the
  input switch has raised its flag, that the switch is limiting the current.

Firmware 0.4.1 also runs the board, as a revision G: the two lights stay dark
and a missing rail is blamed on an adapter.

The screen has not been changed for this board. Its own sentence for fault
128 mentions an adapter; the board's message appears beside it in the log.
Pin A2, the step-down's input voltage, is not read yet.

The firmware's rule for revision G holds here too: it asks for no current
until the heater rail is up, because the current regulator winds up if it is
asked for current with no rail.

## Connections

- **USB-C:** the Feather's own socket, to the computer, by a cable with a
  USB-C plug at each end where the computer has such a port. A port that
  gives 0.5 A is enough, and the firmware asks for exactly that.
- **`HEATER`:** the heater's two leads, either way round.
- **`NTC BLOCK`:** the sensor in the block, and only that one.
- **`NTC OIL`:** as on revision F.

Nothing else is connected. No supply of any kind goes on the heater terminal.

**No cable between the Feather's and the ADC breakout's small I²C sockets.**
Both boards have one, and on earlier revisions a cable between them did no
harm. Here it would join the power ground to the quiet ground a second time,
and about a tenth of an ampere of the supply's return current would take that
way at full power, through the ground the sensors are measured against.

## First power-up

Before the heater is connected:

1. **Switch out, cable in, and the board not used in the last ten seconds:
   the `VIN` and `VRAIL` test pads read 0 V** against the `GND` pad (which is
   on the power ground), and the carrier's four lights are dark. The Feather's
   own charge light is wired to the socket and may flicker.
2. **Switch in, screen connected, heater off:** `POWER` and `LINK` are lit,
   and `VIN`, `VRAIL` and `RUN` still read 0 V. The input switch stays open
   until the firmware sets the latch.
3. **Heater turned on at the screen with nothing on the `HEATER` terminal:**
   `HEAT` lights, `RUN` reads 3.3 V, `VIN` reads within 0.2 V of the port's
   voltage and `VRAIL` reads 1.8 V. Within a few seconds the firmware reports
   that no heater current flows and turns the heater off: `HEAT` goes dark
   and `FAULT` lights.
4. Pin 1 of every chip and transistor is where the silkscreen puts it, the
   electrolytic capacitor's stripe is away from its `+` mark, and each light's
   cathode mark is where the silkscreen puts it.

Nine test pads are labelled on the board: `VIN`, `VRAIL`, `GND`, `GATE`,
`SENSE`, `SET`, `FAULT_N`, `RUN` and `BUCK_EN`, besides `A2` under the ADC
breakout.

## Ordering

`fab/` holds the Gerber zip, the parts list (`bom.csv`) and the placement file
(`placement.csv`) for JLCPCB with assembly: 2 layers, 1.6 mm, 1 oz copper. 110
parts are fitted.

Things to look at in the order form's preview before paying:

- **Pin 1 of the parts whose library drawing is turned.** U1 to U7, Q2, Q3,
  Q4, D3, D4 and D5 carry a rotation correction for the board house's library.
  Each one's pin 1 should fall on the board's pin 1 mark. The corrections come
  from laying the library's own footprints over the board's pads, not from a
  preview.
- **The four lights.** The board house's library numbers a light's anode 1;
  on the board pad 1 is the cathode, and the placement angles allow for that.
  Each light's cathode mark should point away from the right-hand edge.
- **D2 and C39.** D2's band and C39's `+` end are where the silkscreen puts
  them.
- **The switch.** SW1 lies with its plunger out over the right-hand edge. It
  is a through-hole part, and the order form says whether the board house
  will fit it. Its stock was thin at one of the two sources on 31 December
  2026.

Stock of the new parts was checked on 31 December 2026 and changes.

## The case

`case/` holds a printed case in two halves. `base.stl` is a shallow tray the
board sits in, and `lid.stl` comes down over it. Closed, it measures
88 × 71 × 26.5 mm.

![The case with its lid lifted](case/case.png)

`case/case_view.html` is the case and the board as a model to turn round in a
web browser: the lid, the tray and the board can each be hidden, the halves
pulled apart, and the whole cut through across the middle or lengthwise
through the Feather's USB socket.

- **Screws.** Four M3 × 12 countersunk screws go in from underneath, through
  the tray and the board's four mounting holes, into posts in the lid, where
  they cut their own thread. The board is clamped between the two halves and
  no screw shows on top. M3 × 16 fits as well.
- **Openings.** The Feather's USB-C socket on the left. On the top edge, a
  slot for the two wires of each terminal: `NTC BLOCK`, `NTC OIL`, `HEATER`.
  On the right, the switch's plunger and a small hole for each of the four
  lights. The lid has each name engraved beside its opening.
- **The switch.** Its plunger stands 2.5 mm out of the case when the
  instrument is off and 1 mm when it is on. The slot it passes through is open
  at the bottom, so that the lid can come down past it, and a tab on the tray
  fills the gap below.
- **Wiring with the lid off.** The tray's wall stops below the board, so every
  terminal screw is in the open. The wire slots are open at the bottom: the
  lid lifts off and goes back on with the wires in place.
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
between the two boards. With the jack gone, the next tallest parts are the
terminals at 8.8 mm, so a Feather soldered straight to the carrier would bring
the case to about 18 mm.

`case/make_case.sh` rebuilds all of it, the turnable view included. `make_case.py` reads the board file
for the outline, the holes, the connectors and a box for every fitted part;
`case.scad` (OpenSCAD) is the case, with the numbers worth changing at its top.
The script then checks that nothing on the board comes within 0.3 mm of the
case, that the USB plug, the six wires, the switch's plunger and each light's
line of sight all pass through the walls, and that the lid can be lowered past
the plunger. It stops if any of those fails.

## The design files

- `circuit.py` is the circuit as data: every part, its value, its footprint,
  its part number, and the net on each of its pads.
- `make_board.py` draws the board with KiCad's `pcbnew` module, and
  `make_fab.sh` runs it, runs KiCad's design-rule check, runs
  `check_netlist.py` and writes `fab/`.
- `check_netlist.py` reads the drawn board back and stops if any pad's net
  differs from `circuit.py`, or if any silkscreen text is under 1.0 mm high.
- `explorer/make_explorer.py`, run with KiCad's Python, writes
  `board_explorer.html` from the drawn board. `explorer/explain.py` holds its
  words, one note for every part and every connection, and the page is not
  made if one is missing. `explorer/part_shapes.py` draws the parts.
- `sim/` holds the simulation of the current regulator and of the input
  filter (ngspice) and the arithmetic for the trips and for what the port is
  asked for: `sim/run.py` runs all of it.

## What the simulation covers

`sim/run.py` carries revision G's checks of the current regulator and the
trips over unchanged, and adds the way in from USB (`sim/usb.py`):

- What the board takes from the port, at the figures in the table above.
- The voltage left for the step-down after the fuse, the switch, the inductor
  and the tracks: 3.97 V with 4.2 V at the Feather's USB pin.
- The switch's limit at its lowest (0.47 A) is above what the heater side
  takes at the board's own current ceiling (0.43 A), so the switch never cuts
  in on a sound board.
- The input filter, over 864 combinations of part spread, cable resistance and
  cable inductance: it shows the step-down 0.9 Ω at most, against the −8 Ω the
  step-down's input looks like at its lowest, and it has no resonance.
- The step-down's switching ripple on the Feather's 5 V: about 0.1 mV at the
  most, against about 10 mV with no filter.

## What is not proven

- The board has not been built. Nothing in it has been measured.
- What is new on this board has been reviewed by someone who did not draw
  it, against the parts' datasheets, Adafruit's board file and the board
  house's own footprints. That review found nothing that would stop the board
  working; what it did find has been put right or is listed here.
- Everything revision G's guide lists as unproven applies here as well: the
  step-down is not simulated, the pass transistor's drive rests on typical
  curves, and the heater's resistance has not been measured.
- The switch's contacts are taken from its maker's drawing: pins 1 and 3
  joined with the plunger out. If a sample measures the other way, the
  instrument is on with the plunger out and off with it in, and nothing else
  changes.
- The input switch's behaviour with the step-down as its load is not
  simulated. Its limit is its maker's tested figure.
- Hot-plugging is not simulated. The capacitance the cable meets is the
  Feather's own and 100 nF.
- Firmware 0.5.0's support for this board has run only against the tests'
  model of it.
- The lights sit on the board behind holes in the case's wall. How well they
  show from above, through a 2 mm wall, has not been seen. The two green
  lights have only a few tenths of a volt to spare on a 3.3 V rail, so their
  brightness varies from part to part, and they are likely to be brighter
  than the yellow and the red.
- The latch's output (`RUN`) runs beside the Feather's pin 6 line for part of
  its length at the ordinary spacing. A solder bridge between the two would
  hold the input switch and the step-down on through a trip for as long as
  pin 6 was high. The clamp on the pass transistor's gate comes from the
  latch's other output and would still stop the heater.
- Firmware 0.5.0 describes the board to the computer as powered from the
  cable and asks for 500 mA. That has been read back out of the built image,
  not tried on a computer.
- The case has not been printed. The height it allows above the carrier is
  added up, not measured: the sockets and headers from their drawings, the
  Feather's battery socket taken as 6.0 mm, and the pins under the board taken
  as 2.6 mm at most. `feather_top`, `headroom` and `under` in `case/case.scad`
  are the numbers to change. How far the switch's plunger stands out is from
  its drawing.
