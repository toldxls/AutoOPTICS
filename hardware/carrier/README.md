# Carrier board

This folder holds the design and manufacturing files for the AutoOPTICS
carrier board. The carrier holds the Feather, the ADC breakout and the MOSFET
driver on sockets and carries the sensing and heater wiring between them.

![The carrier board](carrier_render.png)

The board is at revision F and measures 73 × 66 mm. It passes KiCad's
design-rule check with no errors; the four warnings are for terminal-block
outlines that reach the board edge on purpose. No board has been built or
tested yet, which is what "Before ordering" below is for. The revision history
is at the end.

## Files

Here are the files for making the board.

| File | What it is |
|---|---|
| `make_board.py` | The design itself. Every part position, net and track is written out in this script, which generates the board with KiCad's Python module. Changes to the board are made in the script. |
| `make_fab.sh` | Runs the script and the design-rule check, then rewrites the generated files below. It stops if the script fails, if the check finds an error or if any pad is left unconnected. |
| `carrier.kicad_pcb`, `carrier.kicad_pro` | The generated board, for opening in KiCad |
| `fab/carrier_gerbers.zip` | Gerber and drill files |
| `fab/bom.csv` | Parts list for the factory, one line per distinct part: the surface-mount parts and the sockets and screw terminals, each with the board house's part number |
| `fab/placement.csv` | Where each of those parts goes, for assembly |
| `fab/JLCPCB_bom.xls` | The board house's own parts list for the order, as matched on their site: the same 16 lines and part numbers as `bom.csv` |
| `fab/drc_report.txt` | The design-rule report, errors and warnings |
| `carrier_1to1.pdf` | The board at full size, for a paper fit check |
| `carrier_render.png` | The picture above |

There's no drawn schematic. The connection list in this file and the nets in
`make_board.py` define the circuit.

`make_fab.sh` needs KiCad 9 or later. It looks in `~/Applications` and
`/Applications`, then for `kicad-cli` on the path. Another copy can be used by
setting `KICAD_CLI`, `KICAD_PYTHON` and `KICAD_FOOTPRINTS`.

## What it does

- Holds all three boards, and every one of them plugs in. The Feather sits in
  two sockets by its own header pins, the ADS122C04 breakout in two more, and
  the MOSFET driver breakout in one, with four posts to rest on. Nothing is
  screwed through any of them.
- Makes every connection between the three boards itself. There's no cable
  and no loose wire: power, ground, I²C and the heater signal all pass through
  the sockets.
- Carries the sensor network: the 100 Ω and 10 µF excitation filter and the
  100 kΩ 0.1 % divider resistors.
- Arrives finished. The board house fits every part on it, the sockets and
  screw terminals included, so there's nothing to solder on the carrier
  itself.
- Gives the sensors a ground of their own, with a sense wire back to the ADC,
  so that the readings don't depend on what else is flowing in the board's
  ground.
- Puts a 1 kΩ resistor and a small capacitor between each sensor lead and the
  ADC, which protects the inputs when the bare leads are handled and keeps
  radio pickup out of the readings.
- Gives each NTC and the heater supply a labelled screw terminal.
- Sends everything that goes to the stage out over one edge. The two sensor
  terminals, the driver's own terminal block for the heater wires and the
  terminals for the thermal cutoff all face the top edge, side by side, so
  those leads can run to the block together.
- Measures the heater current, has a place for a hardware thermal cutoff, and
  has a fuse.

## How the three boards connect

| From | To | By |
|---|---|---|
| Feather, both header rows | Carrier | A 12-way and a 16-way socket. Seven of the Feather's pins are used: 3V and GND power the carrier and, through it, the ADC breakout; SDA and SCL are the I²C lines to the ADC breakout and the current monitor; pin 6 is the heater signal; USB (the cable's 5 V) goes to two spare pads. The other pins land on contacts that go nowhere. |
| ADC breakout, both 6-pin headers | Carrier | Two 6-pin sockets on the carrier. The analog header carries Ref+, A0, A1, A2, A3, Ref−; the other takes 3.3 V, ground and I²C from the carrier. The sockets hold and support it; it needs no standoffs or screws. (Four M2.5 holes sit under the breakout's own in case props are ever wanted.) |
| MOSFET driver, 4-pin header on its long edge | Carrier | A 4-way socket on the carrier: ground, supply +, gate signal (the fourth pin, the switched output, isn't used). The driver stands on its short end beside the ADC breakout, with the end that takes the heater wires at the carrier's top edge, so the socket runs up and down the board. The driver also rests on four posts, one near each corner, so it doesn't rock or bend when its terminal block is used. No screws go through the driver. |
| MOSFET driver output | Heater | The driver's own push-in terminal block |
| NTCs | Carrier | Screw terminals, one pair per sensor |

> **The ADC breakout fits both ways round.** Its two headers and four holes are
> symmetrical, so nothing stops it going in turned end for end. It belongs with
> its analog pins (Ref+, A0 … A3, Ref−) on the row marked
> `ANALOG >`, which is the row nearer the NTC terminals; the names
> printed on the breakout should match the names printed beside each socket.
> If it does go in the wrong way round, the carrier's 3.3 V lands on the
> breakout's Ref− pin, and the breakout's own supply and ground pins land on
> the Ref− and A3 contacts, which the carrier joins to the sensors' ground
> through 1 kΩ each. The breakout ends up fed backwards through its Ref−
> input, with those two resistors holding the current to about 5 mA. The ADC's
> inputs are rated for 10 mA, so nothing should be damaged. The ADC doesn't
> answer or its readings are meaningless, and the cure is to take it out and
> turn it round. That's why the first power-up check at the end of this file
> comes before the heater supply is switched on. (Worked out from the two
> boards' files and the datasheet's limits, not tried.)

> **The Feather goes in with its USB socket toward the left-hand edge,** where
> the board says `USB THIS END`, parts facing up. Its two header rows are
> different lengths, but that doesn't stop it going in wrongly: a header
> will happily overhang the end of a socket. So it's worth knowing what
> happens if it does.
>
> - *Turned end for end.* It seats, with four pins of the long row hanging
>   past the short socket. The carrier gets no 3.3 V, the Feather's 3V pin
>   lands on the SCL contact and its pin 6 on the carrier's ground contact. A
>   milliamp or so trickles into the ADC breakout through its I²C pin, the
>   Feather can't reach the ADC, and the screen reports that the sensor board
>   isn't answering (or the Feather doesn't start at all, because its reset
>   pin lands on the SDA contact). The heater can't come on. Nothing is
>   damaged.
> - *One pin toward the USB end.* The Feather's ground lands on the carrier's
>   3.3 V contact and nothing powers the carrier. Nothing works; nothing is
>   damaged.
> - *One pin away from the USB end.* The carrier is powered but its ground
>   contact receives the Feather's second 3V pin, so the whole carrier sits at
>   3.3 V with nothing across it. Nothing works. The one way this can draw
>   current is if the heater supply's output and the computer are both
>   earthed: the Feather's regulator is then shorted through the earth wiring
>   and shuts itself down until the Feather is moved.
>
> The carrier connects only one of the Feather's two 3V pins, the one next to
> GND, on purpose. With both connected, the one-pin-toward-USB mistake would
> short the Feather's regulator outright. All of this is worked out pin by pin
> from the two boards' files, not tried on a bench.

### NTC leads

The NTCs end in a few centimetres of bare, very thin wire (about 0.2 mm). That
decides two things:

- The terminals are small screw terminals, because push-in ones won't grip
  wire that thin. Even so, the leads are far thinner than these terminals are
  made for: the terminal is listed for 24 to 18 AWG wire, and a 0.2 mm lead is
  about 32 AWG. A lead that's only pinched, not gripped, shows up later as a
  sensor fault that comes and goes. So each lead gets a leader: a short length
  of thicker wire, 24 to 18 AWG, soldered on, with a bit of sleeving over the
  joint. It's the leader that is clamped in the terminal.
- The carrier has to sit within reach of the leads, or the leads have to be
  extended. The NTC terminals are along one edge so that edge can face the
  stage. If the board has to sit further away, a two-wire extension from a
  small screw terminal strip beside the stage is fine electrically: the
  measurement is a 10 kΩ against 100 kΩ ratio, so a metre of wire adds nothing
  that matters. Each pair is best kept twisted, with the bare leads sleeved so
  they can't touch the block or each other.

## Circuit

```
Feather 3V pin -- 3.3 V -- ADC breakout VIN pin, current monitor
3.3 V --[100 Ω]---------+-- Ref+ pin          (10 µF from this node to GND)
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

SGND -- one link -- GND, beside the NTC OIL terminal           A2 pin: spare, on a test pad

SUPPLY + --[fuse]--[current monitor shunt]--[THERMAL CUTOFF terminals]-- driver V+
SUPPLY - ------------------------------------------------------------- driver GND
Feather pin 6 --[330 Ω]-- driver signal     (100 kΩ from pin 6 to GND)
Feather GND ---- GND          Feather USB pin ---- "5V" pad (not fitted, nothing else)

I²C: Feather SDA and SCL -- ADC breakout (0x40) -- current monitor (0x41)
```

There are three grounds on the board, and each meets the next at exactly one
place. Power ground (supply −) joins the board's ground through a link between
the two pours on the back. The sensors' ground, SGND, is a track of its own on
the top of the board; it joins the board's ground through a second link right
beside the oil sensor's terminal, and nowhere else. The sensors' current
therefore leaves SGND within a few millimetres of where it arrives, and the
run from there to the ADC's sense input carries none at all.

### The sense wire

Each NTC's second wire goes to SGND, and SGND is wired back to the ADC's A3
input. That lets the ADC measure each sensor between its own two wires (A0
against A3, and A1 against A3) and take its reference between Ref+ and the same
point. Any voltage between the sensors' ground and the ADC's own ground, from
heater current, the I²C lines or an earth loop through the USB cable, is then
common to both sides of the measurement and drops out. The only current in
SGND is the sensors' own, about 30 µA each.

Reading the sensors this way is a setting in firmware 0.3.1 and later, and the
board doesn't depend on it. With the setting off, or with older firmware, A0
and A1 are read against the ADC's ground, and because SGND is linked to that
ground the readings come out the same.

### The input resistors and capacitors

A 1 kΩ resistor stands between each sensor terminal and its ADC pin, and
another between SGND and A3. The ADC's inputs draw a few nanoamps, so each
resistor shifts its pin by a few microvolts, which is under a thousandth of a
degree and constant. What they buy is protection: the NTC leads are bare, and
if one takes a static discharge from a finger, the resistor limits what
reaches the ADC.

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

- **Where the wires go.** The two heater wires go into the driver's own
  terminal block, which sits at the top edge beside the sensor terminals. The
  thermal switch's two wires go into `THERMAL CUTOFF`, on the same edge just
  to the right. The bench supply goes into `SUPPLY`, on the right-hand edge,
  away from the leads to the stage.
- **Running the leads together.** The heater, sensor and cutoff leads all go
  to the same block, and it's fine to run them there as one bundle. The two
  heater wires are twisted together, and so is each sensor's pair: a twisted
  pair's field nearly cancels, so the heater's current doesn't induce
  anything in the sensor leads, and the sensor pairs pick up very little of
  anything else. The heater switches about a volt, once a second, which is a
  gentle thing to have next door in any case.
- **Supply voltage.** The supply's voltage limit is set to 1.0 V or more, so
  that it stays in current limit. The fuse, the shunt, the terminals and the
  tracks add an estimated 0.2 to 0.3 Ω in series with the heater. The heater
  with its leads and the MOSFET measures 0.70 V at 0.50 A without the carrier;
  through the carrier the same current needs about 0.85 V.
- **The supply's output stays floating.** Most bench supplies have a separate
  earth post beside the + and − posts, and it is left unlinked. Unless the
  sense-wire setting is on, the sensors are read against the ADC's own ground.
  If the supply's − is strapped to earth and the computer is earthed too, some
  of the heater's return current finds its way home through the USB cable and
  the board's ground, and shows up as an error of something like 0.05 to
  0.1 °C that comes and goes with the heater. (That figure is an estimate.)
  The sense-wire setting removes it, and so does a floating supply.
- **Fuse.** It's a resettable fuse that holds 1.5 A and trips at 3 A, rated
  24 V. That leaves room for the 0.9 A or so the stage needs to reach
  gallium's melting point. It's there for a wiring short on a supply that can
  deliver several amps. With a bench supply in current limit it never acts,
  and it does nothing about a heater that's stuck on, because that current is
  the normal current. For a heater that never runs above 0.5 A, a 0.75 A part
  in the same 1812 size is a closer fit.
- **Thermal cutoff.** This one is worth fitting. The `THERMAL CUTOFF` terminals
  are in series with the heater supply, and they're meant for a normally-closed
  thermal switch fastened to the block. The right switch opens above anything
  the stage is worked at and below what the oil and the potting epoxy
  tolerate, and is rated for at least the heater current. It's the only
  protection that works whatever the firmware and the MOSFET are doing. A wire
  link across the terminals lets the board work without one, but without that
  protection.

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

- Mounting holes, 2.5 mm, at one short end only: (22.86, 2.54), (22.86, 15.24).
  The other end has none.
- 4-pin header along one long edge, 1.91 mm in from it: GND 8.89, V+ 11.43,
  signal 13.97, switched output 16.51. This is the one the carrier's socket
  takes.
- JST PH 3-pin socket and a 3-pin header at the end opposite the holes (not
  used here)
- Output: push-in terminal block (`+` is the supply, `−` is the switched side).
  Its footprint runs from 11.2 to 24.3 mm along the board, between the two
  mounting holes. One end of it is 1.1 mm from the breakout's edge at the
  holed end; the other is in the middle of the board, facing the MOSFET and
  the JST socket. So the heater wires can only go in from the end with the
  holes. That's read from the board file, and it was confirmed on a real
  driver board in December 2026.
- On the carrier the driver stands on its short end, turned a quarter turn
  anticlockwise seen from above, so the holed end with the wire openings is at
  the carrier's top edge and the 4-pin header becomes a column down the
  driver's right-hand side: output at the top, then signal, supply and ground.
- Underside: nothing but two solder-jumper pads, at (8.3, 12.6) and
  (8.9, 6.2), and a few vias. Every part is surface-mount on the top face, and
  the 3-pin header's holes stay empty, so the corners at the end without
  holes, around (2.54, 2.54) and (2.54, 15.24), are bare board underneath.

**Feather STM32F405 Express** (from Adafruit's board file for that board)

- 50.80 × 22.86 mm, USB socket at one short end. Measuring along the board
  from the USB end:
- Short header, 12 pins, 1.27 mm in from one long edge, at 16.51 to 44.45 mm:
  BAT, EN, USB, 13, 12, 11, 10, 9, 6, 5, SCL, SDA
- Long header, 16 pins, 1.27 mm in from the other long edge, at 6.35 to
  44.45 mm: RST, 3V, 3V, GND, A0 … A5, SCK, MO, MI, RX, TX, B0
- The two rows are 20.32 mm apart. With the USB end to the left and the parts
  facing up, the short row is the upper one.
- SDA and SCL on the header are the same two nets as the Feather's STEMMA QT
  socket, each with a 10 kΩ pull-up on the Feather. In the Arduino core's
  variant for this board, pin 6 is PC6 and `Wire` is PB7 and PB6, which are
  the header's 6, SDA and SCL.
- Underside: the card socket (about 2 mm deep) and some test pads. Plugged
  in, the Feather's underside stands about 11 mm above the carrier, and the
  carrier has nothing but tracks beneath it.
- The four mounting holes, 2.54 mm in from each corner, aren't used.

## What to buy

| Qty | Item | Notes |
|---|---|---|
| 1 | Carrier board with all its parts fitted, sockets and screw terminals included | Board houses usually make five at a time. See "Ordering". |
| 1 | Adafruit Feather STM32F405 Express, with its header pins soldered on pointing down | |
| 1 | Adafruit ADS122C04 breakout (PID 6432) | |
| 1 | Adafruit MOSFET Driver STEMMA breakout (PID 5648) | |
| 2 | TDK B57541G1103F000 NTC | Block and oil |
| a little | Hook-up wire, 24 to 18 AWG, and thin sleeving | Leaders for the NTC leads: see "NTC leads" |
| 2 + 1 | Pin header strips, 6-pin and 4-pin | For the breakouts; the strip supplied with each breakout will do |
| 4 | M2.5 nylon standoff for the MOSFET driver, 10 or 11 mm, flat-topped (threaded both ends is fine) | These are posts the driver rests on, one near each corner. A socket and header stand 11 mm tall together, so 11 mm just touches and 10 mm leaves a 1 mm gap that closes under a finger. 12 mm is too tall: it would lift the driver out of its socket. Nylon, because two of them bear on the bare underside of the driver. |
| 4 | M2.5 screws, 5 or 6 mm | They hold the driver's posts to the carrier from underneath. Two more if the driver is to be screwed down. |
| 4 | M3 standoffs or feet, with screws | For the carrier's own corner holes |
| 1 | Normally-closed thermal switch | See "Heater supply". No particular part has been tried. |

There are no sockets or terminals on this list because the board house fits
them. If it turns out not to fit one of them (out of stock, say), that part is
what's left to buy and solder: the parts are named in `fab/bom.csv`, and any
2.54 mm socket strip 8.5 mm tall, or any 2-way 3.5 mm screw terminal with pins
3.5 mm apart, will do. The only soldering that's certain is the header pins
on the two breakouts and the leaders on the NTC leads.

Nothing is screwed through any of the three boards. Their soldered pins sit
in sockets, and that's all the fixing they need. The Feather and the ADC
breakout each have a socket under both long edges, so they don't need
standoffs either.

The driver has a socket under one long edge only, so it gets four posts to lie
on, one near each corner. Two of them sit under the driver's own mounting
holes, at the end where the heater wires go in. The driver has no holes at its
other end, so the other two posts sit under bare board there: the carrier marks
them `REST`. All four are fixed to the carrier from underneath and the driver
just lies on them. With a post near every corner, pressing down on the
terminal block can't tip the board.

Two things the posts don't do. A wire going into the terminal block is pushed
in sideways, along the board, and it's the four header pins in the socket that
take that push, so the driver wants steadying with a finger while a wire goes
in. And a driver that only rests on its posts can be levered up: a tug upward
on the heater wires could work its header out of the socket. Where the heater
leads are likely to get pulled about, a screw through each of the driver's two
holes into the posts beneath them prevents that. The carrier allows for
either.

The four holes under the ADC breakout are spare. If props are ever wanted
there, they need to be nylon and no wider than 4.5 mm, held by a nylon screw:
the socket's plastic starts 2.54 mm from each hole centre and the nearest
solder joint is 2.96 mm away, which is too close for metal.

Every mounting hole has a ring kept clear of copper on both sides of the board,
6 mm across at the M2.5 holes and 7 mm at the M3 holes, so metal hardware at the
other holes touches neither ground.

## Ordering

1. **The board.** `fab/carrier_gerbers.zip` is the upload for the board
   itself: 73 × 66 mm, two layers, 1.6 mm thick, 1 oz copper, any finish. The
   smallest track is 0.2 mm, the smallest gap 0.15 mm, the smallest hole
   0.3 mm and the thinnest printed line 0.15 mm, which any board house can
   make.
2. **Assembly.** Assembly is on the top side, from `fab/bom.csv` and
   `fab/placement.csv`. They cover all 26 parts on the board: 17 surface-mount
   parts, five socket strips and four screw terminals. The sockets and
   terminals are through-hole parts, which the board house solders by hand or
   by wave, so the form is likely to offer or require its hand-soldering or
   "standard" assembly service and to charge a little more for it.
3. **Part numbers.** `fab/bom.csv` carries the board house's part number for
   every part (looked up in December 2026). Stock comes and goes, so each line
   is worth checking in the order form. The screw terminal named is a Cixi
   Kefa KF350-3.5-2P; the board is drawn around a Phoenix Contact
   PT 1,5/2-3,5-H, which the board house doesn't stock, and the KF350 fits the
   same holes. If R2 or R3 (100 kΩ, 0.1 %, 10 ppm/°C thin film) is out of
   stock, Yageo RT0603BRD07100KL (C122538, 25 ppm/°C) is a fine stand-in. C2
   and C3 should stay C0G (also sold as NP0) whichever maker's part is used;
   the other parts can be any equivalent of the same value and size.
4. **U1 in the preview.** The order form shows a preview of where each part
   will sit, and U1 is the part to look at hardest, because it's the one that
   can go on the wrong way round. When it's right, its two columns of five
   leads run up and down the board, sitting on the pads to its left and right,
   and its pin-1 dot is at the top-left corner, the corner nearest the MOSFET
   driver, where the three long tracks arrive. A quarter turn out, the leads
   point up and down, off the pads altogether. Half a turn out, it sits on the
   pads and looks right except that the dot is at the bottom right, toward the
   fuse and the supply terminals. The preview allows it to be turned.

   `fab/placement.csv` gives U1 an angle of 270, not the 0 it has in the
   design. Assemblers measure a part's angle from the way it lies in their own
   library, and for chips of this shape JLCPCB's starting position is a
   quarter turn from KiCad's. The 270 is the correction KiCad users generally
   apply for JLCPCB; it isn't confirmed against JLCPCB's own picture of this
   part, which is why the preview matters. Another assembler may want 0.
5. **Terminals and sockets in the preview.** The same preview shows which way
   the four screw terminals face. This terminal's pins are nearly central in
   its body, so it fits either way round, and the angle in the placement file
   can't be relied on to say which (the terminals are listed with the angle
   they have in the design, uncorrected). Each one's wire opening has to face
   the nearest board edge: the two NTC terminals and the cutoff terminal
   toward the top edge, the supply terminal toward the right-hand edge. The
   board carries an arrow and the word `WIRE` beside each, pointing the way
   the wire goes in. The order remarks should say so as well, in so many
   words: "Screw terminals J3, J4, J6, J8: wire entry faces the board edge, as
   the WIRE arrows on the silkscreen show." The socket strips are the same
   either way round, but each should lie along its row of holes, not across
   it. JLCPCB draws a single-row socket strip a quarter turn from the way
   KiCad does, and the placement file corrects for that.
6. **If a through-hole part can't be fitted.** It's left off the order and
   soldered in by hand. The whole set is 52 joints: 44 for the five sockets
   and 8 for the four terminals.

## Before ordering

Four things are worth checking before any money is spent.

1. **A paper fit.** The check is to print `carrier_1to1.pdf` at 100 % (no
   scaling) and stand the three boards on it, pins on the printed holes. All
   three sets of positions come from Adafruit's own board files, but none has
   been tried against a real board, and the Feather's two rows are the ones to
   look at hardest: every pin should sit on a printed pad with the USB socket
   at the `USB THIS END` mark.
2. **Which end of the MOSFET driver takes the wires.** The carrier is laid
   out for a driver whose terminal block opens at the end with the two
   mounting holes, because that end is what faces the top edge. On the real
   board, the two holes the heater wires push into should be at the short end
   that has the mounting holes, not the end with the white JST socket. That's
   what Adafruit's board file says, and it was confirmed on a real driver
   board in December 2026. For a version of the driver that opens at the JST
   end, one word near the middle of `make_board.py` changes,
   `DRIVER_WIRES_ENTER = "holes"` to `"jst"`, and `make_fab.sh` is run again
   before ordering. The driver is then drawn turned end for end and its socket
   and tracks move to suit; that version passes the design-rule check too.
3. **The MOSFET driver's header.** The socket takes the 4-pin row along the
   driver's long edge. The labels for that row are printed on the driver's
   underside and read GND, V+, In, Out. With the driver standing the way the
   carrier's outline shows, holed end at the top, that row is on the right
   and the carrier names its contacts `OUT`, `SIG`, `V+`, `GND` from the top
   down. Each of the driver's pins should sit over its own name.
4. **The fuse.** The part named is Bourns MF-MSMF150/24X-2 (C78695), which the
   board house lists. Its hold, trip and voltage figures come from the
   distributor's listing, not from a part in hand, so the datasheet is worth a
   glance.

## Putting it together

1. The carrier gets a look over when it arrives. Each screw terminal's wire
   opening should face the nearest board edge, the way the `WIRE` arrows
   point. Any socket or terminal the board house left off is soldered in at
   this point; a socket goes in straightest with the board it's for plugged
   into it during soldering.
2. A 6-pin header is soldered to each row of the ADC breakout, with the pins
   pointing down from the printed side.
3. A 4-pin header is soldered to the row along the MOSFET driver's long edge,
   pins pointing down.
4. The four nylon posts for the MOSFET driver screw to the carrier from
   underneath.
5. The ADC breakout plugs in with its analog pins on the row marked
   `ANALOG >` (see the note above about it fitting both ways). It doesn't
   need screws.
6. The MOSFET driver plugs into its socket, standing on end inside its printed
   outline, with the end that has the mounting holes and the wire openings at
   the carrier's top edge. It lies on its four posts, so it doesn't need
   screws either.
7. The Feather plugs in with its USB socket at the `USB THIS END` mark and its
   parts facing up. Every pin should be in a socket hole, with none hanging
   past the end of either socket (see the note above about what happens if
   one does). There's no cable and no wire to add.
8. The nichrome leads push into the MOSFET driver's own push-in terminal
   block. They leave over the top edge, next to the sensor leads, and are
   twisted together on the way to the stage.
9. Each NTC lead gets a leader of thicker wire soldered on (see "NTC leads"),
   and the leaders are clamped in `NTC BLOCK` and `NTC OIL`. Either lead of a
   sensor can go in either screw of its pair. A gentle pull on each shows
   whether it's held.
10. The thermal switch is wired to `THERMAL CUTOFF`.
11. The supply connects to `SUPPLY`, + and − as marked, with its output off
    and its earth post left unlinked.
12. For the first power-up the heater supply stays off. With the screen open,
    **Check sensor wiring** under Tuning and limits should answer with two
    "Looks right." lines.

## The 5 V pads

Next to the bottom edge there are two pads marked `5V` and `GND`, with nothing
fitted. `5V` is the USB cable's 5 V, taken from the Feather's USB pin, and it
connects to nothing else on the carrier. It's there so that a small add-on
could be tried later without a new board: the obvious one is an isolated
supply for the heater that runs from USB, so the whole stage works from one
cable. The pads take a two-pin header or two wires.

Two cautions. The 5 V comes straight from the USB socket, with no fuse and no
switch, and it's live whenever the cable is in. And anything hung on it shares
the computer's USB budget with the Feather, typically half an amp in all.

## Firmware still to write

The carrier has two things the firmware doesn't use by default. One is the
heater current monitor (INA226 at I²C address 0x41, 50 mΩ shunt), which has no
firmware support yet. The other is the sense wire on A3: reading each sensor
against it is a setting in firmware 0.3.1, and with the setting off the
sensors are read against the ADC's ground. Remembering settings doesn't need a
part, because the Feather can keep them in its own flash.

## Left out on purpose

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
- **A smoother heater drive.** The heater is switched on and off once a second
  by the MOSFET breakout. A smoother drive would mean replacing that breakout
  with a regulator on the carrier, which is a larger step.
- **A shielding can over the driver.** It doesn't need one. What keeps the
  heater out of the readings is the ground arrangement: the heater's current
  has its own ground, joined to the measurement ground at one point, and the
  sensors have a ground of their own with a sense wire back to the ADC. The
  heater also switches slowly and at about a volt, which gives it very little
  to couple with.

## Why there is no room-temperature sensor

There's no third NTC in free air. One would let the controller react to the
room before the block does, but it buys very little. Simulated on the measured
stage, the block loop alone holds the block within about 0.03 °C through a
0.5 °C room change, and a room sensor only improves that to about 0.01 °C.
What a room change really moves is the oil, which sits partly in the room's
air: about 0.2 °C for that same 0.5 °C, and no amount of holding the block
fixes it. The cure for that is to trim the block setpoint from the oil sensor
that is already there, which needs no extra hardware. A2 is on a test pad if a
third sensor is ever wanted.

## What changed in revision F

The leads to the stage all leave the board together.

- The MOSFET driver stands on its short end beside the ADC breakout, with the
  end that takes the heater wires at the top edge, next to the two sensor
  terminals. On revision E it lay across the far corner and its wires left
  over the right-hand edge.
- The thermal cutoff terminals moved to the top edge too, just to the right of
  the driver, since the switch they're for lives on the block with the heater
  and the sensors. The supply terminals stay on the right-hand edge.
- The fuse, the shunt and the current monitor moved into the strip down the
  right-hand side, between the cutoff terminals above and the supply terminals
  below. The heater's current runs straight down that strip.
- The gate resistors moved up to sit just below the driver. The heater signal
  leaves the Feather's pin on the back of the board for 6 mm, to pass under
  the I²C lines, and is on the front the rest of the way.
- The boundary between the two grounds moved with the driver. The power
  ground is the copper under the driver and down the right-hand strip; it
  stops 2 mm short of the ADC breakout's outline, and the nearest sensor track
  is another 8 mm in. The two grounds still meet at one link.
- The board is 16 mm narrower: 73 × 66 mm, down from 89 × 66. What sets the
  width is the foot in the top right corner, which has to clear the cutoff
  terminal. The height is unchanged.
- The fuse is the 1.5 A part, Bourns MF-MSMF150/24X-2, in place of the 1.1 A
  one.
- The placement file turns the socket strips a quarter turn, the way JLCPCB
  draws them.
- The circuit is unchanged. Read back from the two boards, every pad is on
  the net it was on in revision E.
- Which end of the driver the heater wires go into was read from Adafruit's
  board file and confirmed on a real driver board in December 2026.

## What changed in revision E

The Feather plugs into the carrier, as the two breakouts do.

- Two sockets take the Feather's own header pins: a 12-way (J10) and a 16-way
  (J11). They replace its four standoffs, the Qwiic cable to the ADC breakout
  and the wire from pin 6.
- 3.3 V and ground reach the carrier from the Feather's 3V and GND pins, and
  reach the ADC breakout from the carrier. I²C runs from the Feather's SDA and
  SCL pins to the ADC breakout and the current monitor. On the bus that's the
  same wiring as on revision D: the same three devices, with the Feather's
  10 kΩ pull-ups and the ADC breakout's 10 kΩ pull-ups side by side, 5 kΩ a
  line.
- The heater signal comes from the Feather's pin 6 through the socket. The
  gate screw terminal (J9) is gone; the 330 Ω and 100 kΩ resistors are where
  they were.
- The Feather's USB pin is brought to two unfitted pads (see "The 5 V pads").
- The placement file gives U1 the angle JLCPCB is expected to want (see
  "Ordering").
- The board house fits the sockets and screw terminals too. The parts list
  and the placement list each cover everything, so there's one of each to
  upload, and the two separate through-hole lists are gone.
- The screw terminal is a Cixi Kefa KF350-3.5-2P, which the board house
  stocks, in the same holes. It takes 24 to 18 AWG wire. Because it can be
  fitted facing either way, the silkscreen has arrows marked `WIRE` showing
  which side the wire goes in.
- A turned-round ADC breakout passes about 5 mA through its Ref− input, where
  on revision D it was a milliamp or three, because the breakout takes its
  power from the carrier and not from the Qwiic cable.
- Everything else is revision D's: the sensing corner, the heater side and
  both grounds are untouched, pad for pad.

The board is the same size as revision D, 89 × 66 mm. Taking the gate terminal
off the bottom edge didn't free anything to trim, because that edge is set by
the foot in the bottom-left corner, which has to sit clear of the Feather to
be reached with a screwdriver.

What's left to solder is small: the header pins on the two breakouts, and a
leader on each NTC lead. The Feather needs nothing, since its pins are already
on. Had the carrier's through-hole parts been left to do by hand, it would
have been 52 joints, up from 26 on revision D, because of the Feather's two
sockets.

## What changed in revision D

Revision D is a tidying pass. The circuit is exactly revision C's: every pad
is on the same net, and no part the factory fits moved.

- The board is 3 mm narrower, 89 × 66 mm, trimmed from the left-hand edge. The
  two feet on that side moved in with it.
- The MOSFET driver rests on four posts, not two. The two new ones are at
  the end where the driver has no mounting holes, and are marked `REST`.
- The link between the sensors' ground and the board's ground moved from
  beside the ADC's ground pin to beside the oil sensor's terminal. That takes a
  30 mm run down the left-hand edge off the sensors' ground, which is 39 mm
  of track where it was 61 mm, and it means the run to the ADC's sense input
  carries no current.
- The heater supply track from the cutoff terminal to the driver moved to the
  top of the board. On the back it had left the power ground squeezed through a
  2 mm neck between the driver and the supply terminal; that ground is in one
  piece. The gate signal goes straight into the socket pin on the back, which
  saves a via.

## What changed in revision C

Revision C changed only the sensing corner of the board; the heater side, the
sockets, the terminals and the board's size stayed as they were.

- The sensors have their own ground, SGND, with one link to the board's
  ground. On revision B the NTCs' second wires went straight into the ground
  pour.
- A3 is the sense input, wired to SGND through 1 kΩ, and Ref− follows SGND
  too. A3's test pad has gone; A2 keeps its own.
- Each sensor input has a 1 kΩ resistor in series, and the input capacitors
  moved to the ADC's side of those resistors. They're 10 nF C0G parts across
  A0 to A3 and A1 to A3, where they were 100 nF from each input to ground.
- The 100 nF on Ref− sits across Ref+ and Ref−.
- Three resistors were added (R9, R10, R11), so the board house fitted 17
  parts, not 14. Nothing was added to the hand soldering.
- With firmware that reads against the ADC's own ground, the readings are the
  same as on revision B.
