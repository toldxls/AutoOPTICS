# Carrier board

A board that the three purchased boards mount on, so the stage can be built
with almost no soldering and without the flying-wire network of the first
build.

![The carrier board](carrier_render.png)

This is revision C. It's laid out and passes KiCad's design-rule check with no
errors (there are five warnings, all for terminal-block outlines that reach the
board edge on purpose). It hasn't been ordered, built or tested yet, so "Before
ordering" below is worth reading first. "What changed in revision C", near the
end, says how it differs from revision B.

## Files

| File | What it is |
|---|---|
| `make_board.py` | The design itself. Every part position, net and track is written out in this script, which generates the board with KiCad's Python module. To change the board, change the script. |
| `make_fab.sh` | Runs the script and the design-rule check, then rewrites every file below. It stops if the script fails, if the check finds an error or if any pad is left unconnected. |
| `carrier.kicad_pcb`, `carrier.kicad_pro` | The generated board, for opening in KiCad |
| `fab/carrier_gerbers.zip` | Gerber and drill files |
| `fab/bom.csv` | Parts list, one line per distinct part |
| `fab/placement.csv` | Positions of the surface-mount parts, for machine assembly |
| `fab/placement_through_hole.csv` | Positions of the sockets and terminals, which are soldered in separately |
| `fab/drc_report.txt` | The design-rule report, errors and warnings |
| `carrier_1to1.pdf` | The board at full size, for a paper fit check |
| `carrier_render.png` | The picture above |

There's no drawn schematic. The connection list in this file and the nets in
`make_board.py` define the circuit.

`make_fab.sh` needs KiCad 9 or later. It looks in `~/Applications` and
`/Applications`, then for `kicad-cli` on the path. To use another copy, set
`KICAD_CLI`, `KICAD_PYTHON` and `KICAD_FOOTPRINTS`.

## What it does

- Holds all three boards. The ADS122C04 breakout plugs into two sockets, the
  MOSFET driver breakout into one socket with its far end resting on two
  standoffs, and the Feather is screwed to four standoffs. The two breakouts
  are held by their soldered pins, so nothing is screwed through them.
- Carries the sensor network that was hand-wired before: the 100 Ω and 10 µF
  excitation filter and the 100 kΩ 0.1 % divider resistors. The board house
  fits all of it.
- Gives the sensors a ground of their own, with a sense wire back to the ADC,
  so that the readings don't depend on what else is flowing in the board's
  ground.
- Puts a 1 kΩ resistor and a small capacitor between each sensor lead and the
  ADC, which protects the inputs when the bare leads are handled and keeps
  radio pickup out of the readings.
- Gives each NTC, the supply and the gate signal a labelled screw terminal.
- Adds what the first build lacked: a measured heater current, a place for a
  hardware thermal cutoff, and a fuse.

## How the three boards connect

| From | To | By |
|---|---|---|
| Feather | ADC breakout | Qwiic cable (as now) |
| ADC breakout, both 6-pin headers | Carrier | Two 6-pin sockets on the carrier. The analog header carries Ref+, A0, A1, A2, A3, Ref−; the other carries 3.3 V, ground and I²C to the carrier. The sockets hold and support it; it needs no standoffs or screws. (Four M2.5 holes sit under the breakout's own in case props are ever wanted.) |
| MOSFET driver, 4-pin header on its long edge | Carrier | A 4-way socket on the carrier: ground, supply +, gate signal (the fourth pin, the switched output, isn't used). The far end of the driver rests on two standoffs, so it doesn't bend when heater wires are pushed into its terminal block. No screws go through the driver. |
| MOSFET driver output | Heater | The driver's own push-in terminal block |
| Feather pin 6 | Carrier GATE terminal | One wire (the joint already on the Feather) |
| NTCs | Carrier | Screw terminals, one pair per sensor |

> **The ADC breakout fits both ways round.** Its two headers and four holes are
> symmetrical, so nothing stops it going in turned end for end. It belongs with
> its analog pins (Ref+, A0 … A3, Ref−) on the row marked
> `ANALOG PINS THIS EDGE`, which is the row nearer the NTC terminals; the names
> printed on the breakout should match the names printed beside each socket.
> If it does go in the wrong way round, the breakout's 3.3 V pin lands on the
> Ref− contact and its ground pin on the A3 contact. The carrier joins each of
> those to the sensors' ground through 1 kΩ, so a milliamp or three flows and
> nothing is damaged, but the readings are meaningless and can still look
> plausible. That's why the first power-up check at the end of this file comes
> before the heater supply is switched on.

### NTC leads

The NTCs end in a few centimetres of bare, very thin wire (about 0.2 mm). That
decides two things:

- The terminals are small screw terminals, because push-in ones won't grip
  wire that thin. It helps to fold the last few millimetres of the lead back on
  itself before clamping.
- The carrier has to sit within reach of the leads, or the leads have to be
  extended. The NTC terminals are along one edge so that edge can face the
  stage. If the board has to sit further away, a two-wire extension from a
  small screw terminal strip beside the stage is fine electrically: the
  measurement is a 10 kΩ against 100 kΩ ratio, so a metre of wire adds nothing
  that matters. Keep each pair twisted and away from the heater leads, and
  sleeve the bare leads so they can't touch the block or each other.

## Circuit

```
ADC 3.3V pin --[100 Ω]--+-- Ref+ pin          (10 µF from this node to GND)
                        |
                        +--[100 kΩ 0.1%]--+--[1 kΩ]-- A0 pin --+
                        |                 |                    [10 nF]
                        |          NTC BLOCK terminal          |
                        |                 |                    |
                        +--[100 kΩ 0.1%]--+--[1 kΩ]-- A1 pin --[10 nF]--+-- A3 pin --[1 kΩ]-- SGND
                        |                 |
                        |           NTC OIL terminal           Ref- pin --[1 kΩ]-- SGND
                        |                 |
                        +--[100 nF]-- Ref- pin         both sensors' other wires -- SGND

SGND -- one link -- GND, beside the ADC's ground pin          A2 pin: spare, on a test pad

SUPPLY + --[fuse]--[current monitor shunt]--[THERMAL CUTOFF terminals]-- driver V+
SUPPLY - ------------------------------------------------------------- driver GND
GATE terminal --[330 Ω]-- driver signal     (100 kΩ from GATE to GND)

I²C: current monitor at 0x41 (the ADC uses 0x40)
```

There are three grounds on the board, and each meets the next at exactly one
place. Power ground (supply −) joins the board's ground through a link between
the two pours on the back, as before. The sensors' ground, SGND, is a track of
its own on the top of the board; it joins the board's ground through a second
link close to the ADC's ground pin, and nowhere else.

### The sense wire

Each NTC's second wire goes to SGND, and SGND is wired back to the ADC's A3
input. That lets the ADC measure each sensor between its own two wires (A0
against A3, and A1 against A3) and take its reference between Ref+ and the same
point. Any voltage between the sensors' ground and the ADC's own ground, from
heater current, the I²C lines or an earth loop through the USB cable, is then
common to both sides of the measurement and drops out. The only current in
SGND is the sensors' own, about 30 µA each.

Reading the sensors this way is a firmware setting that arrives in firmware
0.3.1. The board doesn't depend on it. Older firmware reads A0 and A1 against
the ADC's ground, and because SGND is linked to that ground the readings come
out the same as on revision B.

### The input resistors and capacitors

A 1 kΩ resistor stands between each sensor terminal and its ADC pin, and
another between SGND and A3. The ADC's inputs draw a few nanoamps, so each
resistor shifts its pin by a few microvolts, which is under a thousandth of a
degree and constant. What they buy is protection: the NTC leads are bare, and if one takes
a static discharge from a finger, the resistor limits what reaches the ADC.

On the ADC's side of those resistors, a 10 nF capacitor sits straight across
each pair of inputs being measured (A0 to A3, A1 to A3). With the resistors
they form a filter that keeps radio pickup on the leads out of the conversion.
They're C0G parts, a kind of ceramic that doesn't drift with age or turn
vibration into voltage. A 100 nF capacitor across Ref+ and Ref− does the same
job for the reference.

The 1 kΩ on Ref− is what makes a turned-round breakout harmless, as described
above. The reference input draws about 10 nA (datasheet figure, not measured
here), so in normal use it shifts Ref− by about 10 µV, which is about
0.0001 °C and constant.

### Heater supply

- **Supply voltage.** Set the supply's voltage limit to 1.0 V or more, so that
  it stays in current limit. The fuse, the shunt, the terminals and the tracks
  add an estimated 0.2 to 0.3 Ω in series with the heater. The first build
  measured 0.70 V at 0.50 A; through the carrier the same current needs about
  0.85 V.
- **Fuse.** It's a resettable fuse that holds 1.1 A and trips at 2.2 A, rated
  16 V. That's comfortable at 0.5 A; if the heater is ever run near 1 A in a
  warm room it's close to its limit, and the next size up would suit better. It's there for
  a wiring short on a supply that can deliver several amps. With a bench supply
  in current limit it never acts, and it does nothing about a heater that's
  stuck on, because that current is the normal current. If the heater will
  never run above 0.5 A, a 0.75 A part in the same 1812 size is a closer fit.
- **Thermal cutoff.** This one is worth fitting. The `THERMAL CUTOFF` terminals
  are in series with the heater supply, and they're meant for a normally-closed
  thermal switch fastened to the block. Choose one that opens above anything
  the stage will be worked at and below what the oil and the potting epoxy
  tolerate, rated for at least the heater current. It's the only protection
  that works whatever the firmware and the MOSFET are doing. A wire link across
  the terminals lets the board work without one, but you lose that protection.

## Measured from Adafruit's board files

Both breakouts are 25.40 × 17.78 mm. Coordinates in mm from a corner.

**ADS122C04 breakout (PID 6432)**

- Mounting holes, 2.5 mm: (2.54, 2.54), (22.86, 2.54), (2.54, 15.24), (22.86, 15.24)
- Analog header along y = 15.24, 2.54 mm pitch, 1.0 mm holes:
  Ref+ 6.35, A0 8.89, A1 11.43, A2 13.97, A3 16.51, Ref− 19.05
- Power / I²C header along y = 2.54: VIN 6.35, GND 8.89, SCL 11.43, SDA 13.97,
  DRDY 16.51, RST 19.05
- Qwiic sockets on the two short edges
- Each hole is in line with a header and 3.81 mm from its end pin, which is
  why standoffs aren't used there: see "What to buy".

**MOSFET driver breakout (PID 5648)**

- Mounting holes, 2.5 mm, on one short edge only: (22.86, 2.54), (22.86, 15.24).
  The other end is held by the 4-way socket.
- 4-pin header along one long edge, 1.91 mm in from it: GND 8.89, V+ 11.43,
  signal 13.97, switched output 16.51. This is the one the carrier's socket
  takes.
- JST PH 3-pin socket and a 3-pin header at the end opposite the holes (not
  used here)
- Output: push-in terminal block (`+` is the supply, `−` is the switched side)

**Feather**: 50.8 × 22.86 mm, four 2.5 mm holes 2.54 mm in from each corner
(taken from the Feather specification, not measured from a file).

## What to buy

| Qty | Item | Notes |
|---|---|---|
| 1 | Carrier board with its surface-mount parts fitted | Board houses usually make five at a time. See "Ordering". |
| 1 | Adafruit Feather STM32F405 Express | |
| 1 | Adafruit ADS122C04 breakout (PID 6432) | |
| 1 | Adafruit MOSFET Driver STEMMA breakout (PID 5648) | |
| 1 | Qwiic (STEMMA QT) cable, 50 to 100 mm | Feather to ADC breakout |
| 2 | TDK B57541G1103F000 NTC | Block and oil |
| 2 | 1×6 socket strip, 2.54 mm, 8.5 mm tall | J1, J2 |
| 1 | 1×4 socket strip, 2.54 mm, 8.5 mm tall | J7 |
| 5 | Phoenix Contact PT 1,5/2-3,5-H (1984617) screw terminal | J3, J4, J6, J8, J9 |
| 2 + 1 | Pin header strips, 6-pin and 4-pin | For the breakouts; the strip supplied with each breakout will do |
| 2 | M2.5 standoff for the MOSFET driver, 10 or 11 mm | These only prop the driver; it rests on them. A socket and header stand 11 mm tall together, so 10 mm leaves a 1 mm gap that closes when a wire is pushed in. 12 mm is too tall: it would lift the driver out of its socket. |
| 4 | M2.5 standoff for the Feather, 10 mm or taller | 10 mm clears header pins soldered to the Feather pointing down, and its card socket. |
| 10 | M2.5 screws, 5 or 6 mm | Eight for the Feather (two per standoff) and two that hold the driver's props to the carrier from underneath |
| 4 | M3 standoffs or feet, with screws | For the carrier's own corner holes |
| 1 | Normally-closed thermal switch | See "Heater supply". No particular part has been tried. |

Nothing is screwed through the ADC breakout or the MOSFET driver. Their
soldered pins sit in sockets, and that's all the fixing they need. The ADC
breakout has a socket under each long edge, so it doesn't need standoffs
either. The driver has a socket under one edge only, which is why two standoffs
prop its far end.

The four holes under the ADC breakout are spare. If you ever do want props
there, they need to be nylon and no wider than 4.5 mm, held by a nylon screw:
the socket's plastic starts 2.54 mm from each hole centre and the nearest
solder joint is 2.96 mm away, which is too close for metal.

Every mounting hole has a ring kept clear of copper on both sides of the board,
6 mm across at the M2.5 holes and 7 mm at the M3 holes, so metal hardware at the
other holes touches neither ground.

## Ordering

1. Upload `fab/carrier_gerbers.zip`. Board: 92 × 66 mm, two layers, 1.6 mm
   thick, 1 oz copper, any finish. Smallest track 0.2 mm, smallest gap 0.15 mm,
   smallest hole 0.3 mm, thinnest printed line 0.15 mm, which any board house
   can make.
2. For assembly, choose the top side and upload `fab/bom.csv` and
   `fab/placement.csv`. These cover the 17 surface-mount parts.
3. `fab/bom.csv` carries the board house's part number for every
   surface-mount part (looked up in December 2026). Stock comes and goes, so
   check each line in the order form. If R2 or R3 (100 kΩ, 0.1 %, 10 ppm/°C
   thin film) is out of stock, Yageo RT0603BRD07100KL (C122538, 25 ppm/°C) is
   a fine stand-in. C2 and C3 should stay C0G (also sold as NP0) whichever
   maker's part is used; the other parts can be any equivalent of the same
   value and size.
4. Look over the preview of where each part will sit, especially the rotation
   of U1: its pin 1 is at the top left, nearest the three long tracks.
5. The sockets and screw terminals are through-hole parts, so they aren't in
   the placement list. You can ask the board house to fit them
   (`fab/placement_through_hole.csv` gives their positions) or solder them
   yourself, which is 26 joints.

## Before ordering

Three things are worth checking before any money is spent.

1. **A paper fit.** Print `carrier_1to1.pdf` at 100 % (no scaling) and lay the
   three boards on it. The ADC and MOSFET driver positions come from Adafruit's
   board files, but the Feather's mounting holes come from the Feather
   specification and haven't been checked against a real board.
2. **The MOSFET driver's header.** The socket takes the 4-pin row along the
   driver's long edge. On the real board, the printed labels on that row should
   read ground, supply, signal, output in the same order as the carrier's
   `GND V+ SIG OUT` marking.
3. **The fuse.** The part named is Bourns MF-MSMF110/16-2, chosen because the
   board house stocks it. Its hold, trip and voltage figures come from the
   distributor's listing, not from a part in hand, so it's worth a glance at
   the datasheet.

## Putting it together

1. If the board house didn't fit them, solder the three sockets and five screw
   terminals to the carrier, with each terminal's wire entry facing the nearest
   board edge.
2. Solder a 6-pin header to each row of the ADC breakout, with the pins
   pointing down from the printed side.
3. Solder a 4-pin header to the row along the MOSFET driver's long edge, pins
   pointing down.
4. Screw the standoffs to the carrier from underneath: two for the MOSFET
   driver and four for the Feather.
5. Plug in the ADC breakout with its analog pins on the row marked
   `ANALOG PINS THIS EDGE` (see the note above about it fitting both ways). It
   doesn't need screws.
6. Plug the MOSFET driver into its socket. Its other end just rests on its two
   standoffs, so it doesn't need screws either.
7. Screw the Feather to its standoffs, with its USB socket toward the `USB`
   mark.
8. Connect the Qwiic cable from the Feather to the ADC breakout.
9. Put the Feather's pin 6 wire into `GATE PIN6`. `GATE GND` stays empty,
   because ground already arrives through the Qwiic cable.
10. Push the nichrome leads into the MOSFET driver's own push-in terminal
    block, the same as on the first build.
11. Clamp the NTC leads in `NTC BLOCK` and `NTC OIL`. Either lead of a sensor
    can go in either screw of its pair.
12. Wire the thermal switch to `THERMAL CUTOFF`.
13. Connect the supply to `SUPPLY`, + and − as marked, with its output off.
14. For the first power-up, leave the heater supply off, open the screen and
    click **Check sensor wiring** under Tuning and limits. You're looking for
    two "Looks right." lines.

## Firmware still to write

The carrier has two things the firmware doesn't use yet. One is the heater
current monitor (INA226 at I²C address 0x41, 50 mΩ shunt). The other is the
sense wire on A3: reading each sensor against it is a setting that comes with
firmware 0.3.1, and until then the board behaves like revision B. Remembering
settings doesn't need a part, because the Feather can keep them in its own
flash.

## Considered and not done

- **Four-wire connection to the shunt.** The monitor's sense tracks join the
  shunt's pads at their centres, not at their inner edges. The solder joints'
  resistance is therefore inside the measurement, an estimated error of a
  percent or two that one comparison against the supply's ammeter removes.
- **Buffer amplifiers in front of the ADC.** The ADC's input current through
  the divider shifts each reading by a few thousandths of a degree, and it's
  constant. An amplifier would remove that and add its own offset and noise.
- **A connector that only fits one way for the ADC breakout.** Its pin
  positions are fixed by Adafruit's board, which is symmetrical, so the carrier
  relies on its markings and on the 1 kΩ that makes a wrong fit harmless.

## Why there is no room-temperature sensor

A third NTC in free air was considered, to let the controller react to the
room before the block does, and left off. Simulated on the measured stage, the
block loop alone already holds the block within about 0.03 °C through a 0.5 °C
room change, and a room sensor only improves that to about 0.01 °C. What a room
change really moves is the oil, which sits partly in the room's air: about
0.2 °C for that same 0.5 °C, and no amount of holding the block fixes it. The
cure for that is to trim the block setpoint from the oil sensor that is already
there, which needs no extra hardware. A2 is on a test pad if a third sensor is
ever wanted.

## What changed in revision C

Revision C changes only the sensing corner of the board; the heater side, the
sockets, the terminals and the board's size are as they were.

- The sensors have their own ground, SGND, with one link to the board's ground
  beside the ADC's ground pin. On revision B the NTCs' second wires went
  straight into the ground pour.
- A3 is now the sense input, wired to SGND through 1 kΩ, and Ref− follows SGND
  too. A3's test pad has gone; A2 keeps its own.
- Each sensor input has a 1 kΩ resistor in series, and the input capacitors
  moved to the ADC's side of those resistors. They're now 10 nF C0G parts
  across A0 to A3 and A1 to A3, where they were 100 nF from each input to
  ground.
- The 100 nF on Ref− now sits across Ref+ and Ref−.
- Three resistors were added (R9, R10, R11), so the board house fits 17 parts,
  not 14. Nothing was added to what you solder.

The board works as it is with the firmware of today. The sense wire starts to
matter once firmware 0.3.1 is on the Feather and its setting is switched on.

## What it doesn't change

The heater is still switched on and off once a second by the MOSFET breakout.
A smoother heater drive would mean replacing that breakout with a regulator on
the carrier, which is a larger step.
