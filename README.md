# AutoOPTICS

A temperature-controlled stage for high-refractive-index immersion oil, for
optical mineralogy. A nichrome heater potted in an aluminum block warms a cover
slip carrying the oil; holding the oil's temperature holds its refractive index.

High-index liquids change index by about 7 × 10⁻⁴ per °C, so holding index to
1 × 10⁻⁴ means holding the oil to ±0.14 °C. That is a stability requirement, not
an absolute-accuracy one.

![The stage screen running against its built-in simulator](docs/screen.png)

## Download

The [latest release](https://github.com/toldxls/AutoOPTICS/releases/latest) has
two files:

- **`AutoOPTICS-Stage.zip`**: the screen with its macOS and Windows launchers.
  Unzip it and double-click the launcher for your computer.
- **`autooptics-firmware.bin`**: the firmware, already built, for anyone
  who does not want to install the toolchain.

Once installed, the screen keeps itself up to date (see Updates below).

## Status

Early bring-up. Read this before relying on anything here.

| | |
|---|---|
| Firmware on the board, USB, ADC, fault interlock | Working on hardware |
| Both temperature sensors | Reading on hardware |
| Screen on macOS (Chrome) | Working with the real board |
| Heater, open loop | Powered once, briefly |
| Closed-loop hold | Run once: held ±0.03 °C after a 0.27 °C overshoot. The default gains are still placeholders |
| Windows launcher | Written, **not yet tested on a Windows PC** |
| Index calibration (setpoint → refractive index) | Not started |

**Safety.** This drives a heater under flammable liquid, and the arsenic /
sulfur / selenium oils are toxic. The firmware has interlocks (below), but they
have mostly been exercised in simulation. Do not leave it running unattended.
The software comes with no warranty; see `LICENSE`.

## What is in here

```
firmware/autooptics/autooptics.ino   Feather STM32F405 firmware (Arduino / STM32duino)
firmware/flash.sh                    build and flash over USB DFU (macOS, Linux)
firmware/test/                       the firmware's logic run on a PC against a simulated ADC and plant
app/index.html                       the screen: readouts, plots, controls, CSV capture
AutoOPTICS Stage.app                 macOS launcher for the screen
AutoOPTICS Stage.bat                 Windows launcher for the screen
screen.sh                            terminal launcher for the screen (macOS)
tools/package.sh                     build the release downloads
hardware/carrier/                    carrier board that the three boards mount on (designed, not yet built)
data/                                captured runs
PLAN.md                              staged bring-up plan with an acceptance test per stage
```

The firmware is deliberately thin: it reads the sensors, runs the control loop,
switches the heater and enforces the safety cutoffs. Everything a person would
want to adjust (setpoint, mode, gains, limits) is changed live from the screen,
so the board is rarely reflashed.

## Hardware

- Adafruit Feather STM32F405 Express
- Adafruit ADS122C04 24-bit ADC breakout (PID 6432), I²C address 0x40, on STEMMA QT
- Adafruit MOSFET Driver STEMMA breakout (PID 5648), gate on Feather pin 6 through 330 Ω
- 2 × TDK B57541G1103F000 glass-bead NTC, 10 kΩ at 25 °C. Glass, because these
  oils attack aluminum and most polymers.
- 2 × 100 kΩ 0.1 % (divider tops), 100 Ω and 10 µF (excitation filter), 330 Ω (gate)
- About 6 in of 26 AWG nichrome (≈1.3 Ω) potted in the block
- Bench supply, current-limited to 0.5 A

![Connection map](heater_ntc_connection_map.png)

```
3.3V (VIN) --[100 Ω]-- Ref+ --[100 kΩ]-- A0 --[block NTC]-- GND
                         |   --[100 kΩ]-- A1 --[oil NTC]---- GND
                         +--[10 µF]------------------------- GND
Ref- -> GND
```

The reference is tied to the excitation node, so the measurement is
ratiometric and the exact value of the 3.3 V rail cancels. The lopsided
100 kΩ : 10 kΩ divider keeps sensor self-heating near 0.01 °C; do not
"balance" it.

Things that are easy to get wrong, all of which happened on the first build:

- The ADC breakout has **two separate headers**. The analog one runs
  Ref−, A3, A2, A1, A0, Ref+. VIN and GND are on the other one, so Ref− needs
  a wire across to GND.
- The Ref+ post carries only the 100 Ω feed, the 10 µF and the two 100 kΩ.
  The NTC return leads go to GND, never to Ref+.
- 100 Ω feeds Ref+ and 330 Ω is the gate resistor. Swapping in a 100 kΩ as the
  feed leaves the reference at 0.3 V and every reading saturates.
- On the MOSFET driver, the `−` screw terminal is the switched side of the
  load, not a ground. Supply − goes to a GND pad.

`heater_ntc_wiring.png` is the same circuit drawn as a schematic.

## Getting started

### 1. Flash the firmware (macOS or Linux)

```bash
brew install arduino-cli dfu-util
arduino-cli core install STMicroelectronics:stm32 \
  --additional-urls https://github.com/stm32duino/BoardManagerFiles/raw/main/package_stmicroelectronics_index.json
firmware/flash.sh
```

A blank board has to be put in its bootloader by hand the first time: jumper
**B0** to **3.3V**, press RESET, run `firmware/flash.sh`, then remove the
jumper. After that the script asks the running firmware to enter the bootloader
itself and no jumper is needed.

There is no flashing script for Windows yet. The board keeps its firmware, so a
PC only needs the screen. To flash from Windows, build with `arduino-cli`
(FQBN `STMicroelectronics:stm32:GenF4:pnum=FEATHER_F405,usb=CDCgen`) and write
the `.bin` to address `0x08000000` with STM32CubeProgrammer over USB DFU.

### 2. Open the screen

The screen is one web page that talks to the board over Web Serial, so it needs
Google Chrome or Microsoft Edge. Safari and Firefox will not work.

| | |
|---|---|
| **macOS** | Double-click `AutoOPTICS Stage.app`. If macOS refuses to open it because it was downloaded, right-click it and choose Open, or run `./screen.sh`. |
| **Windows** | Double-click `AutoOPTICS Stage.bat`. |
| **Anything else** | Open `app/index.html` in Chrome or Edge. |

Click **Connect** and pick the Feather. To look around with no hardware, click
**Try without the board**, or open `app/index.html?demo=hold`.

### 3. Bring it up in order

Follow `PLAN.md`: sensing with the heater supply off, then confirm which sensor
is which, then an open-loop step test, then closed-loop tuning. Under
**Tuning and limits**, **Check sensor wiring** measures the voltages on A0, A1
and the reference and says in plain words what looks wrong.

## Using the screen

- **Turn heater on / off.** One button. On starts whichever mode is selected
  under it: **Hold setpoint** (the default) runs a PI loop on the block
  temperature, and the oil settles somewhat below it; **Manual** runs a fixed
  duty for open-loop tests. The mode can be switched while the heater is on.
- **Hover tips.** Every control and readout has a one-line explanation.
- **Tuning and limits.** Kp, Ki, the duty clamp, the over-temperature cutoff,
  the link timeout and which input is the block sensor. The board keeps these
  in RAM; the screen remembers them and sends them again on connect.
- **Capture.** Start recording, then Stop and save writes a CSV with time, both
  temperatures and resistances, setpoint, duty, mode, fault, oil index and the
  two measurement errors.
- **Measurement error.** Temperatures are shown as `23.04(2)`: the value, then
  its standard error (one sigma) in units of the last digit. The error is the
  standard deviation of the last minute of readings about their own
  straight-line trend, so a steady ramp is not counted but sensor noise and
  real short-term wander both are. The rounding of the display is combined in
  and the result is rounded up, so it is never less than 1. On the first runs
  it came out as about (1) for the block and (2) for an oil bead in open air
  during a hold. It does not include sensor calibration: the NTC's 1 %
  tolerance puts the absolute scale within about ±0.3 °C. For a minute after a
  sudden change it reads high.
- **Oil index.** Enter the index and temperature coefficient from the bottle
  and the screen shows the index at the present oil temperature in the same
  bracket notation, and the oil temperature needed to reach a target index.
- **Measurements.** Watching the grain, click **Match** (or press M) the moment
  its outline disappears. The oil temperature and index at that instant are
  logged with the grain, direction, light and note you typed, and whether the
  oil was heating or cooling. Matches of the same grain and direction are
  averaged, and the difference between directions is shown. Results survive a
  restart and save to their own CSV.
- **Heater current and power** on the Heater tile are estimates from the duty,
  the supply's current limit and the heater resistance (both set under
  Preferences). Nothing measures them: the MOSFET driver is only a switch.
- **Preferences** (tab at the top). Light or dark theme, what the plot shows at
  start, how many hours of readings are kept in memory, the heater estimate,
  and updates.
- **Memory.** Every reading since connecting is held in memory for the plot and
  for saving, about 25 MB per day. Readings older than the chosen span (24
  hours by default) are dropped, so the screen can be left running.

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

If a downloaded version fails to start, the screen goes back to the copy on the
computer the next time it is opened and does not fetch that version again by
itself. Opening `app/index.html?builtin` forces the copy on the computer at any
time. Only the screen is updated this way, never the firmware. A copy older
than 0.3.0 has no updater and stays as it is; replace it with a current
download.

To publish a version, set `BUILT_IN` at the top of `app/index.html`, run
`tools/package.sh`, and tag the release `v` plus that number. The updater
fetches `app/index.html` at the release tag and refuses it unless the version
inside matches.

## What the firmware does to stay safe

- **Sensor faults.** An open or shorted NTC, or a reading outside 5–90 °C, on
  either sensor turns the heater off. An open NTC does not read as NaN: at
  gain 4 the ADC saturates at a value that computes to about −3 °C, so the
  firmware checks for saturation explicitly.
- **Over-temperature cutoff** on either sensor, 40 °C by default, adjustable up
  to a compiled-in 60 °C.
- **Link timeout.** If the screen stops talking for 10 s while the heater is
  enabled, the heater turns off.
- **Latching.** Anything that trips the heater stays tripped until cleared from
  the screen.
- **Watchdog.** If the firmware hangs, the MCU resets and the driver's gate
  pulldown holds the heater off.

The heater is switched once per second with a variable on-fraction rather than
by fast PWM; the thermal time constant is minutes.

## Tests

```bash
firmware/test/run.sh
```

compiles the real sketch against stand-ins for the Arduino core, with a
register-level model of the ADS122C04 and a lumped thermal plant, and checks
the control and safety behaviour. Run it after any firmware change.

## Measured behaviour

From the first characterisation run (a 15-minute hold, then free cooling), with
the supply limited to 0.5 A:

| | |
|---|---|
| Time constant | about 380 s |
| Rise at full duty | about 3.5 °C above ambient, which is the ceiling at 0.5 A |
| Dead time | about 10 s |
| Sensor noise | block about 2 mK; oil bead in open air about 20 mK |

Power goes as current squared, so a higher current limit raises the ceiling.
With the default gains (Kp 0.5, Ki 0.004) the hold overshoots and takes about
12 minutes to settle. The fitted model suggests **Kp 4, Ki 0.016**, which is
not yet confirmed on the hardware; set them under Tuning and limits.

## Serial protocol

The board sends one JSON object per line. Telemetry arrives once per second:

```
{"t":12.000,"oil":24.1234,"blk":24.2345,"ro":10380.1,"rb":10331.2,"sp":25.000,"duty":0.1720,"mode":"pi","fault":0,"live":0,"trip":0}
```

`oil` and `blk` are `null` when that sensor is faulted. Fault bits: 1 oil
sensor, 2 block sensor, 4 over-temperature, 8 ADC not answering, 16 host link
lost. `live` is what is present now, `trip` is what latched because it shut the
heater off, and `fault` is either. The board also sends `{"cfg":1,...}` after
`get` or any accepted setting, and `{"msg":"..."}` for refusals and notices.

The host sends one command per line:

| Command | Meaning |
|---|---|
| `mode off\|pi\|man` | heater off / hold the block setpoint / open-loop duty |
| `off` | same as `mode off` |
| `sp <°C>` | block setpoint, 0 to cutoff − 1 |
| `duty <0..1>` | manual duty; only honoured in `man` |
| `kp <v>`, `ki <v>` | PI gains, in duty/°C and duty/°C·s |
| `maxduty <0..1>` | duty clamp |
| `tmax <°C>` | over-temperature cutoff, 20 to 60 |
| `link <s>` | host-link timeout; 0 disables it |
| `swap 0\|1` | 0 = A0 block, A1 oil; 1 = reversed. Only while off |
| `clear` | clear a latched trip |
| `get` | report the configuration |
| `ping` | heartbeat |
| `diag` | measure A0–A3, the reference and the supply in volts. Only while off |
| `probe <r0> <r1> <r2> <r3>` | one conversion with these ADC register bytes (hex), raw code back. Only while off |
| `dfu` | reboot into the USB bootloader. Only while off |

Settings live in RAM and reset at power-up.

## License

MIT. See `LICENSE`.
