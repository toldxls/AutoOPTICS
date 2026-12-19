# Carrier board

A board that the three purchased boards mount on, so the stage can be built
with almost no soldering and without the flying-wire network of the first
build.

![The carrier board](carrier_render.png)

**Status: laid out and passing KiCad's design-rule check. Not yet ordered,
built or tested.** Read "Before ordering" below.

## Files

| File | What it is |
|---|---|
| `make_board.py` | The design. Every part position, net and track is written out in this script, which generates the board with KiCad's Python module. Change the board by changing the script. |
| `make_fab.sh` | Runs the script, runs the design-rule check, and writes the manufacturing files into `fab/` |
| `carrier.kicad_pcb`, `carrier.kicad_pro` | The generated board, for opening in KiCad |
| `fab/carrier_gerbers.zip` | Gerber and drill files |
| `fab/bom.csv`, `fab/placement.csv` | Parts list and placement list for assembly |
| `carrier_1to1.pdf` | The board at full size, for a paper fit check |

There is no drawn schematic. The connection list in this file and the nets in
`make_board.py` are the definition of the circuit.

## What it does

- Holds all three boards: the Feather and the MOSFET driver breakout on
  standoffs, the ADS122C04 breakout plugged into two sockets.
- Carries the sensor network that was hand-wired before: the 100 Ω and 10 µF
  excitation filter, the 100 kΩ 0.1 % divider resistors, and the Ref− to ground
  link. All fitted by the board house.
- Gives each NTC, the supply and the heater a labelled terminal.
- Adds what the first build lacked: a measured heater current, a place for a
  hardware thermal cutoff, and a fuse.

## How the three boards connect

| From | To | By |
|---|---|---|
| Feather | ADC breakout | Qwiic cable (as now) |
| ADC breakout, both 6-pin headers | Carrier | Two 6-pin sockets on the carrier. The analog header carries Ref−, A3, A2, A1, A0, Ref+; the other carries 3.3 V, ground and I²C to the carrier. The breakout is held by the sockets, with its mounting holes available for screws. |
| MOSFET driver, 4-pin header on its long edge | Carrier | A 4-way socket on the carrier: ground, supply +, gate signal (the fourth pin, the switched output, is not used). The far end of the driver is screwed to two standoffs. |
| MOSFET driver output | Heater | The driver's own push-in terminals |
| Feather pin 6 | Carrier GATE terminal | One wire (the joint already on the Feather) |
| NTCs | Carrier | Screw terminals, one pair per sensor |

Soldering left for the builder: two 6-pin header strips on the ADC breakout and
one 4-pin header strip on the MOSFET driver (16 joints in all), and the pin 6
wire on the Feather, which already exists.

### NTC leads

The NTCs end in a few centimetres of bare, very thin wire (about 0.2 mm). That
decides two things:

- **Terminals are small screw terminals**, not push-in ones, which will not
  grip wire that thin. Fold the last few millimetres of the lead back on itself
  before clamping.
- **The carrier has to sit within lead reach of the block**, or the leads have
  to be extended. The NTC terminals are along one edge so that edge can face the
  stage. If the board has to sit further away, a two-wire extension from a
  small screw terminal strip beside the stage is fine electrically: the
  measurement is a 10 kΩ against 100 kΩ ratio, so a metre of wire adds nothing
  that matters. Keep each pair twisted and away from the heater leads, and
  sleeve the bare leads so they cannot touch the block or each other.

## Circuit

```
ADC 3.3V pin --[100 Ω]--+-- Ref+ pin    (10 µF from this node to GND)
                        +--[100 kΩ 0.1%]-- A0 pin -- NTC BLOCK terminal -- GND
                        +--[100 kΩ 0.1%]-- A1 pin -- NTC OIL terminal ---- GND
Ref- pin -> GND        A2 and A3 pins: spare, each brought to a test pad

SUPPLY + --[fuse]--[current monitor shunt]--[THERMAL CUTOFF terminals]-- driver V+
SUPPLY - ------------------------------------------------------------- driver GND
GATE terminal --[330 Ω]-- driver signal     (100 kΩ from GATE to GND)

I²C: current monitor at 0x41 (the ADC uses 0x40)
```

Sensor ground (the ADC's GND pin) and power ground (supply −) join at one
point on the board, a net tie between the two ground pours on the back.

The thermal cutoff terminals take a normally-closed thermal switch mounted on
the block, in series with the heater supply; a wire link is fitted until one is
installed. It works whatever the firmware is doing.

## Measured from Adafruit's board files

Both breakouts are 25.40 × 17.78 mm. Coordinates in mm from a corner.

**ADS122C04 breakout (PID 6432)**

- Mounting holes, 2.5 mm: (2.54, 2.54), (22.86, 2.54), (2.54, 15.24), (22.86, 15.24)
- Analog header along y = 15.24, 2.54 mm pitch, 1.0 mm holes:
  Ref+ 6.35, A0 8.89, A1 11.43, A2 13.97, A3 16.51, Ref− 19.05
- Power / I²C header along y = 2.54: VIN 6.35, GND 8.89, SCL 11.43, SDA 13.97,
  DRDY 16.51, RST 19.05
- Qwiic sockets on the two short edges

**MOSFET driver breakout (PID 5648)**

- Mounting holes, 2.5 mm, on one short edge only: (22.86, 2.54), (22.86, 15.24).
  The other end rests on a plain post.
- 4-pin header along one long edge, 1.91 mm in from it: GND 8.89, V+ 11.43,
  signal 13.97, switched output 16.51. This is the one the carrier's socket
  takes.
- JST PH 3-pin socket and a 3-pin header at the end opposite the holes (not
  used here)
- Output: push-in terminal block (`+` is the supply, `−` is the switched side)

**Feather**: 50.8 × 22.86 mm, four 2.5 mm holes 2.54 mm in from each corner
(taken from the Feather specification, not measured from a file).

## Before ordering

1. **Paper check.** Print `carrier_1to1.pdf` at 100 % (no scaling) and lay the
   three boards on it. The ADC and MOSFET driver positions come from Adafruit's
   board files; the Feather's mounting holes come from the Feather
   specification and have not been checked against a real board.
2. **Part numbers.** `fab/bom.csv` names each part but leaves the board house's
   own part number blank. Match them in the order form, and check the preview
   of where each part will sit, especially the rotation of U1.
3. **The MOSFET driver's header.** The socket takes the 4-pin row along the
   driver's long edge. Check on the real board that the printed labels on that
   row read ground, supply, signal, output in the same order as the carrier's
   `GND V+ SIG OUT` marking.

Board: 92 × 66 mm, two layers, 1.6 mm. Smallest track and gap 0.15 mm, smallest
hole 0.3 mm, which any board house can make.

## Assembly by the builder

- Solder a 6-pin header to each row of the ADC breakout, pins pointing down
  from the printed side, and plug it in with its analog pins toward the NTC
  terminals.
- Solder a 4-pin header to the row along the MOSFET driver's long edge, pins
  pointing down, plug it into its socket and screw its other end to two M2.5
  standoffs. A socket and header together stand about 11 mm tall, so use
  standoffs of that height.
- Screw the Feather to M2.5 standoffs of any height.
- Qwiic cable from the Feather to the ADC breakout.
- Feather pin 6 wire into `GATE PIN6`. Leave `GATE GND` empty: ground already
  arrives through the Qwiic cable.
- Nichrome leads into the MOSFET driver's own terminal block, as now.
- NTC leads and the supply into their labelled terminals. Fit a wire link
  across `THERMAL CUTOFF` until a thermal switch is installed.

## Firmware still to write

The carrier adds hardware the firmware does not use yet: the heater current
monitor (INA226 at I²C address 0x41, 50 mΩ shunt). Settings memory needs no part: the Feather can keep them in its own
flash.

## Why there is no room-temperature sensor

A third NTC in free air was considered, to let the controller react to the
room before the block does, and left off. Simulated on the measured stage, the
block loop alone already holds the block within about 0.03 °C through a 0.5 °C
room change, and a room sensor only improves that to about 0.01 °C. What a room
change really moves is the oil, which sits partly in the room's air: about
0.2 °C for that same 0.5 °C, and no amount of holding the block fixes it. The
cure for that is to trim the block setpoint from the oil sensor that is already
there, which needs no extra hardware. A2 and A3 are on test pads if a third
sensor is ever wanted.

## What it does not change

The heater is still switched on and off once a second by the MOSFET breakout.
A smoother heater drive would mean replacing that breakout with a regulator on
the carrier, which is a larger step.
