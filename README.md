# AutoOPTICS

A temperature-controlled stage for high-refractive-index immersion oil, for
optical mineralogy. A nichrome heater potted in an aluminum block warms a cover
slip carrying the oil; holding the oil's temperature holds its refractive index.

High-index liquids change index by about 7 × 10⁻⁴ per °C, so holding index to
1 × 10⁻⁴ means holding the oil to ±0.14 °C. What matters there is that the
temperature stays put, not that its absolute value is known exactly.

![The stage screen running against its built-in simulator](docs/screen.png)

## Download

The [latest release](https://github.com/toldxls/AutoOPTICS/releases/latest) has
three files, each with its version in its name:

- **`AutoOPTICS-Stage-…-Mac.zip`** and **`AutoOPTICS-Stage-…-Windows.zip`**:
  the screen, for macOS and for Windows. Unzip the one for your computer and
  double-click **AutoOPTICS Stage**. `READ ME FIRST.txt` in the zip covers the
  security prompt the system shows the first time.
- **`autooptics-firmware-….bin`**: the firmware, already built, in case you'd
  rather not install the toolchain (see Getting started). The firmware has its
  own version number, separate from the screen's.

Once it's installed, the screen keeps itself up to date (see Updates below), so
the number on a zip is only the version it started as.

## Measure a grain

The method is temperature variation. Warming the oil lowers its refractive
index by about 0.0007 per °C, while the grain's index hardly changes. Warm the
oil until the grain disappears, and the oil's index at that temperature is the
grain's index.

1. Pick an oil whose index is just above what you expect for the grain.
   Heating only lowers the oil's index, and with the supply at 0.5 A only by
   0.002 or so, so start close.
2. Start the screen, click **Connect** and pick the Feather. In the **Oil
   index** box, type in the oil's index, the temperature it's quoted at, its
   change per °C and its ± tolerance, all from the bottle.
3. Mount the grain in a drop of the oil on the stage's cover slip, with the oil
   sensor's glass bead sitting in the drop. Find an extinction position under
   crossed polars, then take the analyser out; the grain now shows the index of
   one vibration direction. In the **Measurements** box, type a name for the
   grain and the direction.
4. Turn the heater on with the button at the top of **Heater control**, and
   raise the setpoint a few tenths of a degree at a time. The Becke line
   weakens as the oil's index comes down to the grain's, and reverses once it
   has passed.
5. Click **Match**, or press M, the moment the grain's outline disappears. The
   screen records the oil's temperature and index at that instant. Then lower
   the setpoint, let the oil cool back through the match, and click again.
   Matches taken while heating and while cooling are averaged, each side
   counting equally however many there are of it, which cancels most of the
   lag between the oil and its sensor. If a direction only has matches from
   one side, the screen says so.
6. Rotate the stage 90° to the other extinction position, change the
   direction, and do the same again. The table lists every match, and
   **Optical values** underneath gives each direction's mean index and the
   birefringence between the two. You can save the lot as a CSV.

Match in yellow light at 589 nm, the wavelength the bottle's index is quoted
for. See "The light" below for why it matters and which filter to use. If the
wavelength you type for a match isn't the one the oil's index is for, the
screen saves the temperature and no index, because the oil's index in another
colour can be a few hundredths away.

An index is shown like `1.8012(3)`: the value, then its uncertainty in the last
digit. For the oil, that bracket combines three things: the oil sensor's
accuracy (a 1 % NTC is good to ±0.26 °C, which is about ±0.0002 of index), the
tolerance printed on the bottle, and the noise on the reading. A match adds a
fourth: how closely you can tell by eye that the outline has gone, taken as
±0.0002 unless you change it under Preferences. So an index is good to the
fourth decimal, not the fifth.

The difference between two matches made in the same oil is another matter. The
sensor and bottle errors are the same for both and cancel, but the judging by
eye does not, so a birefringence from one match each way is still a
fourth-decimal number. Repeating the matches is what tightens it: four matches
of a direction halve its share. If repeated matches scatter by more than the
judging figure allows, the scatter is what the screen believes.

## The light

Match in single-colour light, not white light. An oil's index changes with
colour much faster than a mineral's does, so the two only agree at one
wavelength at a time. In white light the outline never quite disappears: near
the match you see a bluish fringe moving one way and an orange one moving the
other, and judging the match from those colours is good to about ±0.001 to
0.002. In light of one colour the outline does vanish, and the match is good
to ±0.0002 to 0.0005. Simply looking for least contrast in white light is
worse still, because the eye is most sensitive in the green and the match it
picks sits about 0.003 away from the 589 nm value on the bottle.

The simplest fix is a narrow bandpass filter over the lamp. The one chosen for
this stage:

| | |
|---|---|
| Filter | Edmund Optics #65-162, TECHSPEC hard-coated bandpass |
| Centre wavelength | 589 nm ± 2 |
| Bandwidth | 10 nm ± 2 |
| Blocking | OD 4 or better from 200 to 1200 nm |
| Transmission in band | 85 % or more |
| Size | 25 mm across in a 5 mm thick ring, 21 mm clear opening |

It has to be a bandpass, not a shortpass, and the blocking matters: with only
OD 2 the white light leaking through would be about a third as bright as the
yellow. Put the filter where the light is parallel, over the light port in the
microscope's base, and keep it flat; tilted, or in the converging light just
under the condenser, an interference filter passes a shorter wavelength. The
field will look dim, because the filter keeps only a few percent of the lamp's
output. Each nanometre of error in the centre wavelength is worth about 0.0001
of index in these oils, so the ±2 nm tolerance is small beside everything else.
The same filter comes in 12.5 mm and 50 mm sizes if the port needs it.

## Calibrating the oil sensor

Out of the box the oil sensor is a 1 % part, good to about ±0.26 °C, and that is
most of the uncertainty in an index. A fixed point takes it out. Gallium melts
at 29.7646 °C, which sits right in the range the stage works in.

![Two ways to calibrate on gallium; the screen uses the one on the right](docs/gallium-calibration.png)

Seal a speck of gallium in a glass capillary and lay it in the oil drop where
the grain normally sits, with the oil sensor beside it as usual. Keep gallium
itself well away from the aluminium block and the microscope: liquid gallium
ruins aluminium. Open **Calibrate the oil sensor** on the screen and warm the
stage slowly. Through the microscope the gallium goes from a faceted fragment
to a round drop as it melts; click **Gallium melted now**, or press G, at that
moment. The screen stores the difference between 29.7646 °C and what the sensor
read, and adds it to every oil reading from then on.

Because the gallium sits where the grain does, this corrects for the sensor and
for any small difference in temperature between the sensor and the grain. Use
the melt, not the freeze: gallium supercools and will stay liquid well below
its melting point. The stage has to reach nearly 30 °C, which at 0.5 A it can
only do in a warm room; from 23 °C it needs something like 0.9 A.

Once a correction is in place the screen treats the sensor as good to 0.03 °C
at the melting point, widening by 1 % of the distance from it (about 0.06 °C
five degrees away), and the index uncertainty shrinks to match. Those two
figures are estimates, not measurements. The correction is kept in the browser,
so it has to be typed into the **Correction** box on any other computer you
use. Only the oil sensor needs it: the block sensor just steers the heater and
never enters the index.

## Status

This is early bring-up, so it's worth reading this table before relying on
anything here.

| | |
|---|---|
| Sensing, USB, fault interlocks | Working on hardware (firmware 0.2.4) |
| Firmware 0.3.2 (this version) | Passes its simulated tests. **Not yet run on the real board**, which is still on 0.2.4 |
| Both temperature sensors | Reading on hardware. A0 is the block, A1 the oil |
| Screen on macOS (Chrome) | Working with the real board |
| Screen on Windows | Has been run on a Windows PC. The launcher is run on a Windows machine by the automated tests, with Edge, from folders with awkward names |
| Heater, open loop | Run at 60 % for a few minutes |
| Plant model | Measured twice: full power lifts the block about 5.6 °C with a time constant near 590 s (see Measured behaviour) |
| Closed-loop hold | Run for most of three hours with the gains that are now the firmware's defaults (Kp 4, Ki 0.016): moves of 1 to 2 °C arrive within 0.05 °C in three to five minutes, at most 0.02 °C over |
| Heater resistance | Calculated from the wire (1.27 Ω), not measured |
| Signed updates | From screen 0.4.0 on |
| Carrier board, rev F | Designed and checked against the parts' datasheets and Adafruit's board files; not yet built. All three boards plug in, and the board house fits every part |
| 589 nm filter for the lamp | Chosen (see "The light"); not yet tried |
| Oil sensor calibration on gallium | In the screen from 0.5.0. Tried against the test board only, not yet with real gallium |
| Index calibration (setpoint → refractive index) | Not started. Matches can be recorded |

**Safety.** This drives a heater under a flammable liquid, and the arsenic /
sulfur / selenium oils are toxic. The firmware has interlocks (described
below), but most of them have only been exercised in simulation so far, so
don't leave it running unattended. The software comes with no warranty; see
`LICENSE`.

## What is in here

```
firmware/autooptics/                 Feather STM32F405 firmware (Arduino / STM32duino)
firmware/flash.sh                    build, flash over USB DFU and check the result (macOS)
firmware/test/                       the firmware's logic run on a PC against a simulated ADC and stage
app/index.html                       the screen: readouts, plots, controls, CSV capture, measurements
Mac/AutoOPTICS Stage.app             macOS launcher for the screen
Windows/AutoOPTICS Stage.bat         Windows launcher for the screen
tools/screen.sh                      terminal launcher for the screen (macOS)
tests/                               static checks, and the screen's tests in headless Chrome
tools/test.sh                        run every test
tools/release.sh                     sign, test, package, tag and publish a release
tools/package.sh                     build the release downloads
hardware/carrier/                    carrier board that the three boards mount on (designed, not yet built)
docs/                                the wiring drawings and the other pictures
data/                                captured runs
```

The firmware is deliberately thin: it reads the sensors, runs the control loop,
switches the heater and enforces the safety cutoffs. Anything you'd want to
adjust (setpoint, mode, gains, limits) is changed live from the screen, so the
board rarely needs reflashing.

## Hardware

- Adafruit Feather STM32F405 Express
- Adafruit ADS122C04 24-bit ADC breakout (PID 6432), I²C address 0x40, on STEMMA QT
- Adafruit MOSFET Driver STEMMA breakout (PID 5648), gate on Feather pin 6 through 330 Ω
- 2 × TDK B57541G1103F000 glass-bead NTC, 10 kΩ at 25 °C. Glass, because these
  oils attack aluminum and most polymers.
- 2 × 100 kΩ 0.1 % (divider tops), 100 Ω and 10 µF (excitation filter), 330 Ω (gate)
- About 6 in of 26 AWG nichrome (≈1.3 Ω) potted in the block
- Bench supply, current-limited to 0.5 A

![Connection map](docs/heater_ntc_connection_map.png)

```
3.3V (VIN) --[100 Ω]-- Ref+ --[100 kΩ]-- A0 --[block NTC]-- GND
                         |   --[100 kΩ]-- A1 --[oil NTC]---- GND
                         +--[10 µF]------------------------- GND
Ref- -> GND
```

The reference is tied to the excitation node, so the measurement is
ratiometric and the exact value of the 3.3 V rail cancels. The lopsided
100 kΩ : 10 kΩ divider is deliberate: it keeps sensor self-heating near
0.01 °C, so don't be tempted to "balance" it.

A few things are easy to get wrong, and all of them happened on the first
build:

- The ADC breakout has **two separate headers**. The analog one runs
  Ref−, A3, A2, A1, A0, Ref+. VIN and GND are on the other one, so Ref− needs
  a wire across to GND.
- The Ref+ post carries only the 100 Ω feed, the 10 µF and the two 100 kΩ.
  The NTC return leads go to GND, never to Ref+.
- 100 Ω feeds Ref+ and 330 Ω is the gate resistor. Swapping in a 100 kΩ as the
  feed leaves the reference at 0.3 V and every reading saturates.
- On the MOSFET driver, the heater goes in the output terminal block, which is
  a push-in type: you just push the stripped wire in. Its `−` terminal is the
  switched side of the load, not a ground. Supply − goes to a GND pad.

`docs/heater_ntc_wiring.png` is the same circuit drawn as a schematic.

## Getting started

### 1. Flash the firmware (macOS)

To build it yourself and flash it:

```bash
brew install arduino-cli dfu-util
arduino-cli core install STMicroelectronics:stm32 \
  --additional-urls https://github.com/stm32duino/BoardManagerFiles/raw/main/package_stmicroelectronics_index.json
firmware/flash.sh
```

To flash the ready-made firmware from the release page instead (the file's
name carries its version, here 0.3.2), only `dfu-util` is needed:

```bash
brew install dfu-util
firmware/flash.sh --bin ~/Downloads/autooptics-firmware-0.3.2.bin
```

Either way the script finds the board by its USB ID, writes the firmware,
restarts the board and asks it which version it's running. It only says
`Flashed and checked` if the board answers with the new version. Close the
screen or click Disconnect first, because only one program can hold the board's
port at a time.

The first time, a blank board has to be put into its bootloader with a jumper:
connect **B0** to **3.3V**, press RESET, run the script, then take the jumper
off. After that the script asks the running firmware to enter the bootloader,
so the jumper isn't needed again.

If you'd rather not use the script, the same thing is one command on any system
that has `dfu-util`, with the board in its bootloader (B0 jumper, RESET):

```bash
dfu-util -a 0 --dfuse-address 0x08000000:leave -D autooptics-firmware-0.3.2.bin
```

`flash.sh` also has code for Linux (`/dev/ttyACM*`), but that hasn't been
tested. There's no flashing script for Windows. The board keeps its firmware,
so a PC only needs the screen. If you do need to flash from Windows, write the
`.bin` to address `0x08000000` with STM32CubeProgrammer over USB DFU; to build
it there, use `arduino-cli` with FQBN
`STMicroelectronics:stm32:GenF4:pnum=FEATHER_F405,usb=CDCgen`.

### 2. Open the screen

The screen is one web page that talks to the board over Web Serial, so it needs
Google Chrome or Microsoft Edge. Safari and Firefox won't work.

| | |
|---|---|
| **macOS** | Double-click `AutoOPTICS Stage.app` from the Mac download (in a copy of the repository it's in the `Mac` folder). |
| **Windows** | Double-click `AutoOPTICS Stage.bat` from the Windows download (in a copy of the repository it's in the `Windows` folder). Extract the zip first; it won't run from inside it. |
| **Anything else** | Open `app/index.html` in Chrome or Edge. |

The first time on macOS, the system blocks a downloaded app that isn't signed
by a registered developer. Try to open it once, then go to **System Settings >
Privacy & Security**, scroll down and click **Open Anyway**. On older versions
of macOS, right-click the app and choose Open instead. From a checkout,
`tools/screen.sh` in a terminal does the same job with no prompt.

The first time on Windows, you'll get a warning before a downloaded launcher
runs. Click **More info**, then **Run anyway** (or **Open**).

Once the screen is up, click **Connect** and pick the Feather. If you just want
to look around without any hardware, click **Try without the board**, which
runs the built-in simulator, or open `app/index.html?demo=hold`.

### 3. Bring it up in order

Each step is worth passing before the next, because in a thermal system the
faults pile up: a wiring mistake that goes unnoticed looks like a badly tuned
controller later.

1. **Sensing, with the heater supply off.** Connect and leave the heater off.
   Both sensors should read near 10 kΩ at room temperature and agree within a
   few tenths of a degree when they sit together. The block sensor should be
   quiet to a few thousandths of a degree; a bead in open air is noisier
   because it follows the air. If the readings look wrong, **Check sensor
   wiring** under **Tuning and limits** measures the voltages on A0, A1 and
   the reference and tells you in plain words what looks wrong.
2. **Which sensor is which.** Hold a fingertip near one bead, not touching,
   and see which trace moves. If they're the other way round, change **Block
   sensor is on** under Tuning and limits; nothing needs resoldering. It's
   worth being sure, because a swapped pair still appears to work, only
   sluggishly.
3. **Before the heater is powered.** Check that Ref− really reaches GND (the
   readings look plausible without it), that the supply's negative has only
   one path to ground, and that the bare ground wire isn't touching the A0 or
   A1 leads where they cross.
4. **A step test.** Limit the supply to 0.5 A, start recording, wait two
   minutes, then run **Manual** at 100 % for 20 minutes and record 20 minutes
   of cooling. At 0.5 A the block climbs only about 5.6 °C, far below the
   cutoff, but stay with it. The rise, the time it takes and how far the oil
   follows are the numbers under Measured behaviour.
5. **A hold.** Choose **Hold temperature**, set a setpoint a degree or two
   above the room and watch it arrive and settle. Stay with the stage whenever
   you try new gains.

## Using the screen

- **Turn heater on / off.** One button at the top of the **Heater control**
  box. Turning it on starts whichever mode is chosen: **Hold temperature** (the
  default) runs a PI loop on the block temperature, and the oil settles a
  little below it; **Manual** runs a fixed power for open-loop tests. You can
  switch mode while the heater is on.
- **Hover tips.** Every control and readout has a one-line explanation.
- **Tuning and limits.** Kp, Ki, the power limit, the over-temperature cutoff,
  the link timeout and which input is the block sensor. The board keeps these
  in RAM and forgets them when it loses power. The screen remembers Kp, Ki, the
  power limit, the cutoff and the sensor assignment, and sends them again each
  time the board connects. The link timeout isn't remembered: it goes back to
  10 s whenever the board restarts.
- **Capture.** Start recording, and when you stop and save you get a CSV with
  time, both temperatures and resistances, setpoint, heater power (the `duty`
  column), mode, fault, oil index and the two measurement errors. The last ten
  columns say how each row was made: Kp, Ki, the power limit and the cutoff on
  the board, the firmware and screen versions, and the oil's numbers the index
  was worked out with. They're on every row because any of them can change
  part-way through a file. A recording carries on if the screen is closed and
  opened again, with a gap for the time it was away.
- **Temperature error.** Temperatures are shown as `23.04(2)`: the value, then
  its standard error (one sigma) in units of the last digit. The error is the
  standard deviation of the last minute of readings about their own
  straight-line trend, so a steady ramp isn't counted but sensor noise and
  real short-term wander both are. The rounding of the display is combined in
  and the result is rounded up, so it's never less than 1. On the first runs
  it came out as about (1) for the block and (2) for an oil bead in open air
  during a hold. This is reading noise only; it doesn't include sensor
  calibration, and the NTC's 1 % tolerance puts the absolute scale within
  about ±0.3 °C. For a minute after a sudden change it reads high.
- **Oil index.** Type in the index, the temperature and the wavelength it's
  quoted at, the change per °C and the ± tolerance from the bottle, and the
  screen shows the oil's index at its present temperature, along with the oil
  temperature you'd need for a target index. The index is written like
  `1.8012(3)`. Its bracket combines the sensor's accuracy (±0.26 °C, about
  ±0.0002 of index), the ± on the bottle and the reading noise, which is why
  it has four decimals and not five. A number is taken up when you finish its
  box (Enter, or clicking away), not while you're still typing it. Numbers no
  immersion oil could have, such as a change per °C with a slipped decimal
  point, get a warning, and no index is shown until they're put right.
- **Measurements.** While you watch the grain, click **Match** (or press M)
  the moment its outline disappears. The oil temperature and index at that
  instant go into the table with the grain, direction, wavelength and note you
  typed, and whether the oil was warming or cooling. Under the table,
  **Optical values** works out what follows from the matches: the mean index
  for each direction, the birefringence between two directions (with the optic
  sign for ε − ω), and 2V with the optic sign once α, β and γ are all there. A
  difference between two matches in the same oil keeps the reading noise and
  the judging by eye, because the sensor and bottle errors cancel. Matches
  from the simulator are worked out on a line of their own and never mixed
  with real ones. Matches survive a restart and save to their own CSV, where
  `index_err` is the combined uncertainty and `index_noise`,
  `oil_label_tolerance`, `sensor_accuracy_C` and `match_judgement` give the
  parts. **Load matches from a file** reads such a CSV back in and skips the
  matches that are already there, so a saved file is a real backup: the
  browser's own storage is emptied if its site data is ever cleared.
- **Time to reach the setpoint.** While the block is heating or cooling to a
  new setpoint, the Heater tile says how long it should take: "Heating to
  25.00 °C · about 4 min". The screen learns three things about the stage from
  its own readings (the room temperature, how far full power lifts the block
  above it, and how sluggish the block is), then runs the board's control rule
  forward on those numbers to see when a reading lands within 0.05 °C. It
  starts from the figures measured on the first stage, scaled to the supply
  current under Preferences, and corrects them as readings come in.

  What the readings pin down quickly is how fast full power warms the block.
  How far it would finally go takes a warm-up and a cool-down to learn, and a
  setpoint near that ceiling is reached in five minutes or never depending on
  it. So the forecast is run for a slower and a quicker stage as well. Where
  they agree you get one time; where they don't you get a range ("10 to
  25 min") or "12 min or more", and "may not get there at this power" when
  it looks out of reach ("won't get there" once the screen has seen enough of
  the stage to be sure). The time shown counts down steadily and doesn't jump
  about with each reading. Replayed over a 73-minute run on the real stage,
  each move to a reachable setpoint counted down cleanly, and a 30 °C setpoint
  that the heater could not reach read "may not get there" throughout. It's
  the block's time. While the oil is being held, the time shown is the
  block's to the setpoint the screen has given it; the oil follows a quarter
  of a minute behind.
- **Holding the oil.** The oil's temperature is the one that matters, and it
  sits below the block's by an amount you would otherwise have to guess. Under
  the setpoint in **Heater control**, **Hold the: Block | Oil** chooses which
  thermometer the setpoint is for. On Oil, the board still holds the block
  (the oil sensor is too slow and too jittery to steer the heater by), and the
  screen moves the block's setpoint until the oil sits on target: first
  straight to where it expects the oil to land, then, each time things have
  settled, by half of what the oil is still off. Under **Index wanted**,
  **Hold the oil there** sets the oil setpoint that gives an index. On the
  first stage the oil settles at about 0.68 of the block's rise, a quarter of
  a minute behind, and its reading wanders by about ±0.06 °C; the hold brings
  its average onto the target within a few minutes but cannot take that
  wander out. The readings file records the oil target in its last column.

  Holding the oil trusts the oil sensor, so the screen turns the heater off,
  with a red notice saying why, if that trust looks misplaced:

  - the block has moved and the oil has not gone with it (under a quarter of
    what it should have, once the block has moved 0.6 °C). This is what
    catches a sensor that is not in the oil while the stage is still warming;
  - the oil had arrived and its 30-second average is now more than 0.3 °C
    from the setpoint, as when the slide is lifted or the oil changed;
  - before the oil has arrived, keeping it on course would take the block's
    setpoint more than 0.3 °C (or a quarter of its move) from where it was
    first sent;
  - after it has arrived, keeping it there has taken the block more than
    1.5 °C from where it settled. Following the room as it warms or cools is
    what the hold is for; more than that is not the room.

  Turn the heater off yourself before changing the slide or the oil all the
  same. Readings taken while the sensor was out of the oil are left out when
  the screen works out how the oil follows the block. The simulator has its
  own Block or Oil choice and its own oil setpoint, which are not kept. On the
  stage, a 21-minute hold at 25.00 °C averaged 24.987 °C, within 0.10 °C of
  target 97 % of the time.
- **Heater current and watts** on the Heater tile are estimates, worked out
  from the power setting (the fraction of each second the heater is on), the
  supply's current limit and the heater resistance, both of which you set
  under Preferences. Nothing measures them: the MOSFET driver is only a switch.
- **Preferences** (tab at the top). Light or dark theme, what the plot shows at
  start, how many hours of readings are kept, how closely a match is judged by
  eye, the heater estimate, and updates.
- **Kept readings.** Every reading from the stage is held for the plot and for
  saving, about 25 MB per day, and written to the browser's storage on this
  computer as it arrives. Closing the screen, a restart or a crash therefore
  loses nothing but the last second or so: the readings are back the next time
  the screen opens. Readings older than the chosen span (24 hours by default)
  are dropped, so the screen can be left running. Simulator readings are not
  kept. **Delete readings** removes the stored ones too.

### Updates

The screen asks GitHub for the latest release each time it starts, and every
six hours while it stays open.

- **Install automatically** (the default): a newer version is downloaded and
  the screen restarts into it straight away at start-up. If the heater is on or
  a recording is running it waits and offers **Install and restart** instead.
- **Ask me first**: a bar offers the new version; nothing is downloaded until
  you accept.
- **Check now** (under Preferences) pops up the new version, if there is one,
  with an **Install and restart** button.

If a restart into a new version doesn't take, the screen keeps the download and
loads it the next time it's opened.

**Updates are signed.** Each release is signed with this project's private key,
and the screen installs a version only if that signature checks out. A
download that was altered on the way, or made by anyone without the key, is
thrown away and the screen carries on with the version it has.

If a downloaded version fails to start, the screen falls back to the installed
copy the next time it's opened, and won't fetch that version again on its own.
Only the screen is updated this way, never the firmware.

A note on older copies. Anything older than 0.3.0 has no updater and stays as
it is, so replace it with a current download. Copies from 0.3.0 to 0.3.4 do
update themselves, but they were made before signing existed, so their step up
to 0.4 isn't checked. From 0.4.0 on, every update is. If you're on 0.3.x, it's
worth downloading the current zip once so the installed copy is a signed one.

#### For developers

- `app/index.html?builtin` runs the installed copy and ignores any downloaded
  update. `?demo` and `?demo=hold` start the built-in simulator.
- **Releasing.** Set `BUILT_IN` at the top of `app/index.html`, commit, write
  the release notes to a file, and run `tools/release.sh notes.md`. It signs
  the page, runs every test and builds the downloads into `dist/`, then stops.
  `tools/release.sh notes.md --publish` goes on to tag the release (`v` plus
  the version), push, and create the GitHub release. Running copies fetch
  `app/index.html` and `app/index.html.sig` at the release tag, and refuse the
  page unless the signature is good and the version inside matches the tag.
- **The signing key.** The private key is on the release machine only, at
  `~/.autooptics/update-signing-key.pem`. It is never in the repository; the
  screen carries the matching public key. Keep a backup somewhere safe: if
  it's lost, a new key has to be made, existing copies will refuse anything
  signed with it, and everyone will need to download the new version
  themselves.
- **CI.** GitHub runs the tests on every push and every tag. On a tag it also
  requires the tag to match the screen's version and the signature to verify,
  so a release that existing copies would refuse can't get through.

## What the firmware does to stay safe

- **Sensor faults.** An open or shorted NTC, or a reading outside 5–90 °C, on
  either sensor turns the heater off. An open NTC doesn't read as NaN: at
  gain 4 the ADC saturates at a value that computes to about −3 °C, so the
  firmware checks for saturation explicitly.
- **Over-temperature cutoff** on either sensor, 40 °C by default, adjustable up
  to a compiled-in 60 °C.
- **Block not responding to heat.** Every other cutoff trusts the block
  sensor, so the firmware checks that it's really on a heated block. If the
  heater has run at its limit for 5 minutes and the block has warmed less than
  0.3 °C, or the oil reads more than 2 °C hotter than the block for a minute
  while heating, the heater turns off. This catches a sensor that has come out
  of the block, and also a heater supply that is off or unplugged.
- **Link timeout.** If the screen stops talking for 10 s while the heater is
  enabled, the heater turns off. The time can be changed (3 s to 1 hour) but
  not switched off.
- **Latching.** Anything that trips the heater stays tripped until you click
  **Clear fault** on the screen.
- **Watchdog.** If the firmware hangs, the MCU resets and the driver's gate
  pulldown holds the heater off.

The heater is switched once per second with a variable on-fraction, not by fast
PWM; with a thermal time constant of minutes there's no need for anything
faster.

## Tests

```bash
tools/test.sh           # everything below
tools/test.sh --build   # and compile the firmware for the Feather (needs arduino-cli)
```

Nothing in it touches a board. It runs:

- **Static checks** (`tests/checks.sh`): every script parses, the versions are
  well-formed, the screen contacts nothing but this project's GitHub and has no
  code-injection openings, and the update signature verifies when one is
  required.
- **The firmware in simulation** (`firmware/test/run.sh`): the real sketch
  compiled against stand-ins for the Arduino core, with a register-level model
  of the ADS122C04 and a lumped thermal model of the stage, checking the
  control and safety behaviour.
- **The screen in headless Chrome** (`tests/screen/run.sh`).
- **The Mac launcher** (`tests/launchers/mac.sh`, on a Mac only): which
  screen it opens from the repository, from a download and when dragged
  elsewhere; which browser; what it does when its usual address is taken,
  when Python is slow to start and when there's no Python at all. Nothing is
  opened and the screen's real addresses are never touched.

CI runs the same on GitHub for every push and every tag, and it's worth running
`tools/test.sh` yourself after any change. CI also runs the one test that needs
Windows:

- **The Windows launcher** (`tests/launchers/windows.ps1`): the launcher as it
  ships, started the way a double-click starts it, from folders whose names
  have spaces, brackets, `#`, `%`, `!`, `&` and accents in them. It checks the
  address the browser is given, then starts the real Edge and waits for the
  window to take the page's title.

## Measured behaviour

From the first characterisation run (a 15-minute hold, then free cooling), with
the supply limited to 0.5 A:

| | |
|---|---|
| Time constant | about 380 s over that run; about 590 s over a longer one (below) |
| Rise at full power | about 3.5 °C above ambient from that run; about 5.6 °C from the longer one |
| Dead time | about 10 s |
| Sensor noise | block about 2 mK; oil bead in open air about 20 mK |

A second, longer session on 19 December (169 minutes: holds, a quarter of an
hour at full power, cool-downs; `data/autooptics_20261219_123648.csv`) showed
that the first run was too short to see how far the block finally goes. Fitted
as one lump over that session, full power lifts the block about **5.6 °C** above
the room with a time constant of about **590 s**. The rate of warming at full
power is the same in both, about 0.57 °C a minute. From a 23.7 °C room the
block was heading for about 29.3 °C, so 30 °C was out of reach. The same
session gave the oil at about 0.68 of the block's rise, 17 s behind, its
30-second average wandering by about ±0.05 °C.

Power goes as current squared, so a higher current limit raises the ceiling.
The firmware's default gains are **Kp 4, Ki 0.016**. They came from the fitted
model and were then used for the whole 19 December session: moves of 1 to 2 °C
arrived within 0.05 °C of the setpoint in three to five minutes, creeping the
last few hundredths, and never went more than 0.02 °C over. The first run used
Kp 0.5, Ki 0.004, which overshot by 0.27 °C and took about 12 minutes to
settle. Both can be changed under Tuning and limits.

## Serial protocol

The board sends one JSON object per line. Telemetry arrives once per second:

```
{"t":12.000,"oil":24.1234,"blk":24.2345,"ro":10380.1,"rb":10331.2,"sp":25.000,"duty":0.1720,"mode":"pi","fault":0,"live":0,"trip":0}
```

A reading from a faulted sensor (`oil`, `blk`, `ro`, `rb`) is `null`. Fault
bits: 1 oil sensor, 2 block sensor, 4 over-temperature, 8 ADC not answering,
16 host link lost, 32 block not responding to heat. `live` is what is present
now, `trip` is what latched because it shut the heater off, and `fault` is
either.

The board also sends `{"cfg":1,...}` after `get` or any accepted setting, and
`{"msg":"..."}` for refusals and notices. `cfg` carries the firmware version
(`fw`), every setting, and `wdt`, which is 1 if the board last restarted
because its watchdog fired (`clear` resets it).

The host sends one command per line:

| Command | Meaning |
|---|---|
| `mode off\|pi\|man` | heater off / hold the block setpoint / open-loop duty |
| `off` | same as `mode off` |
| `sp <°C>` | block setpoint, 0 to cutoff − 1 |
| `duty <0..1>` | manual duty; only honoured in `man` |
| `kp <0..100>` | proportional gain, duty/°C |
| `ki <0..10>` | integral gain, duty/°C·s |
| `maxduty <0..1>` | duty clamp |
| `tmax <°C>` | over-temperature cutoff, 20 to 60 |
| `link <3..3600>` | host-link timeout in seconds. It can't be turned off |
| `swap 0\|1` | 0 = A0 block, A1 oil; 1 = reversed. Only while off |
| `sense 0\|1` | 0 = read the sensors against the board's ground; 1 = against A3, the carrier's sense wire. Only while off, and 1 is refused unless A3 really is tied to the sensors' ground. From firmware 0.3.1. The screen doesn't offer this setting yet, because the stage in use has no sense wire |
| `clear` | clear a latched trip |
| `get` | report the configuration |
| `ping` | heartbeat |
| `diag` | measure A0–A3, the reference and the supply in volts. Only while off |
| `probe <r0> <r1> <r2> <r3>` | one conversion with these ADC register bytes (hex), raw code back. Only while off |
| `dfu` | reboot into the USB bootloader. Only while off |

Settings live in RAM and reset at power-up.

## License

MIT. See `LICENSE`.
