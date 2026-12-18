# AutoOPTICS — temperature-controlled immersion-oil stage

## What this is

A heated stage for high-refractive-index immersion oil used in optical mineralogy.
A potted nichrome heater in an aluminum block warms a nested cover slip carrying
the oil. Controlling oil temperature controls its refractive index, which is the
actual experimental goal.

**Why the precision matters.** High-index liquids have very large thermo-optic
coefficients:

| Oil family | n range | dn/dT |
|---|---|---|
| Diiodomethane-based | 1.70–1.80 | −6 to −7 ×10⁻⁴ /°C |
| As/S/Se-based | 1.81–2.11 | −8 ×10⁻⁴ to −1 ×10⁻³ /°C |

So 1 °C ≈ 7 ×10⁻⁴ of index. To hold index to 1 ×10⁻⁴ the oil must be held to
**±0.14 °C**. That is a *stability* requirement, not an absolute-accuracy one —
which is why a beta-approximation thermistor curve is adequate and NIST-traceable
calibration is not needed.

## Hardware

### Heater
- ~15 cm of 26 AWG nichrome 80, potted in an aluminum block with high-temp epoxy
- d = 0.405 mm, A = 0.1288 mm², ρ ≈ 1.08 µΩ·m → 8.4 Ω/m
- Builder's own figures (2026-12-18): 0.016" diameter, roughly 6" long →
  0.406 mm × 152 mm → **1.27 Ω**, in agreement with the line above.
- **Calculated R ≈ 1.26–1.27 Ω — NOT YET MEASURED.** The builder chose to
  proceed on the calculated value; the real one will be read as V ÷ I off the
  supply during the Stage 2 step test. Record it here then. Every power figure in this project scales off this one number, and
  nichrome 60 vs 80 plus real wire length both shift it.

### Controller
- **Adafruit Feather STM32F405 Express**
- Heater PWM on **pin 6**
- I²C to the ADC over STEMMA QT

### ADC
- **Adafruit ADS122C04 24-bit ADC breakout** (PID 6432), I²C address **0x40**
- Silkscreen inputs are labelled **A0–A3** (not AIN0–AIN3). The A0/A1 *jumpers on
  the back* are I²C address selects — do not confuse them with the analog inputs.
- **Two separate 6-pin headers**, confirmed from the Eagle schematic in
  `adafruit/Adafruit-ADS122C04-24-Bit-ADC-PCB`:
  - analog (JP1), pins 1→6: **Ref−, A3, A2, A1, A0, Ref+**
  - digital (JP2), pins 1→6: **VIN, GND, SCL, SDA, DRDY, RESET**
- **There is no GND pin on the analog header.** Ref− has to be wired across to
  GND on the other header (or to the sensor ground bus). Ref+ and Ref− go
  straight to the chip with nothing in between — no jumper, no default tie.

### Heater driver
- **Adafruit MOSFET Driver STEMMA breakout** (PID 5648)
- From the Eagle netlist: every pad marked GND (both headers and the JST) is one
  net, tied to the MOSFET source. V+ is the same net as the **`+`** screw
  terminal. The **`−`** screw terminal is the MOSFET drain — the switched side,
  **not a ground**. Supply − goes to GND, never to `−`.
- Input header: `V+` / `GND` / `In`. Outputs: `+` / `−` screw terminals.
- Confirmed from the Eagle netlist in
  `adafruit/Adafruit-MOSFET-Driver-STEMMA-PCB`: **R2 (10 kΩ) is the gate
  pulldown**, and `SIGNAL` ties straight to `Q1.G` — there is **no gate series
  resistor on the board**, which is why an external 330 Ω is used.

### Sensors
- 2× **TDK B57541G1103F000** glass-encapsulated NTC, 10 kΩ at 25 °C, B25/85 ≈ 3435 K
- Glass encapsulation chosen because high-index liquids attack aluminum and most
  polymers. (An MA200-style probe was rejected: Lexan shaft + aluminum tip, both
  of which fail in these oils.)
- One NTC reads the **block** (on **A0**), one reads the **oil / cover slip**
  (on **A1**) — as built, per the builder, 2026-12-18

### Passives
- 2× PTF56100K00BZEB — 100 kΩ 0.1 % metal film (divider top legs)
- 3× CF14JT330R — 330 Ω (gate series)
- 3× CF14JT100R — 100 Ω (excitation RC)
- 2× C322C106K3R5TA — 10 µF (excitation RC / reference bypass)

### Power
Bench supply in CC mode, ~0.7 V for the hold current. **No ballast resistor is
needed with a bench supply.** If the project ever moves to a 5 V wall wart, use a
10 Ω 5 W series resistor (8.2 Ω is not stocked at DigiKey; 10 Ω gives
5 ÷ (10 + 1.26) = 0.44 A at full duty vs the 0.21 A needed to hold).

## Wiring

See `heater_ntc_connection_map.png` (physical, lead-by-lead) and
`heater_ntc_wiring.png` (schematic).

```
3.3V --[100 ohm]--+-- Ref+   (and 10uF from this node to GND)
                  |
                  +--[100k 0.1%]-- A0 --[NTC block]-- GND
                  +--[100k 0.1%]-- A1 --[NTC oil]  -- GND
Ref- -> GND
```

Two design decisions encoded in that network:

**Ratiometric reference.** Ref+ is tied to the excitation node *after* the RC,
Ref− to ground. The excitation voltage therefore cancels exactly in the ADC
result, so the absolute value of the 3.3 V rail never enters the math. The raw
ADC code gives the divider ratio directly.

**Self-heating budget.** The 100 kΩ : 10 kΩ ratio is deliberately lopsided. It
holds excitation to ~30 µA → ~9 µW in the bead → ~0.01 °C of self-heating. A
10 kΩ top leg would give 165 µA / 0.27 mW / ~0.3 °C — twice the entire error
budget, from the sensor alone. **Do not "balance" this divider.**

**Star ground.** Sensor ground and power ground meet at exactly one point.
0.5 A through 10 mΩ of shared ground return is 5 mV, which looks like ~5 °C of
apparent temperature error.

## Toolchain: Arduino firmware + a browser screen

CircuitPython was the original plan and has been dropped (decided 2026-12-18).
The split is now:

- **`firmware/autooptics/autooptics.ino`** — STM32duino sketch. Reads both
  NTCs, runs the PI loop, switches the heater, and enforces every safety cutoff
  on the board. Deliberately thin and stable.
- **`app/index.html`** — the screen. One self-contained page that talks to the
  board over Web Serial (Chrome or Edge only): live readouts and plots, setpoint
  and mode controls, tuning, CSV capture. Start it by double-clicking
  **`AutoOPTICS Stage.app`** in this folder (or `./screen.sh` from a terminal).
  Both serve `app/` at `http://127.0.0.1:8765/`; the app opens it in its own
  Chrome window and leaves that small local server running afterwards.
  On Windows, `AutoOPTICS Stage.bat` opens the page straight from disk
  (`file:///…`) in Edge or Chrome with no server — Chrome exposes Web Serial to
  local files. **The .bat has not been run on a Windows machine yet.**
  `index.html?demo` starts the built-in simulator; `?demo=hold` also starts a
  hold.

The STM32F405 Feather has **no auto-reset into its bootloader**; a blank board
needs the B0 pin jumpered to 3.3V and a manual reset. That was the argument
against Arduino, and it is answered two ways. Setpoint, mode, gains and limits
are all changed live from the screen, so the firmware is flashed rarely. And
from firmware 0.2.0 the `dfu` command reboots into the ROM bootloader (verified
on the board), so `flash.sh` needs no jumper once that firmware is on it.
**Keep it that way — a value someone will want to tune belongs in the serial
protocol, not in a recompile.**

```bash
firmware/flash.sh --build-only   # compile (no board needed)
firmware/flash.sh                # compile + flash; board must be in DFU mode
firmware/test/run.sh             # run the sketch's logic on the Mac
./screen.sh                      # open the screen
```

- Toolchain: `arduino-cli` + `dfu-util` (Homebrew), core
  `STMicroelectronics:stm32`, FQBN
  `STMicroelectronics:stm32:GenF4:pnum=FEATHER_F405,usb=CDCgen`.
- Flashing goes through `dfu-util`, not the core's upload method, which would
  need STM32CubeProgrammer installed.
- On this variant Arduino pin `6` is PC6, `Wire` is PB7/PB6 (the STEMMA QT bus),
  and `Serial` is USB CDC. The core **drops all serial output until the host
  asserts DTR**, so a silent port usually means DTR, not a dead board.
- `firmware/test/` compiles the real sketch against stubs with a register-level
  ADS122C04 model and a lumped thermal plant. Run it after any firmware change;
  it is the only check on the safety logic that needs no hardware.

### Serial protocol

Board → host: one JSON object per line. Telemetry once per second:

```
{"t":12.000,"oil":24.1234,"blk":24.2345,"ro":10380.1,"rb":10331.2,
 "sp":25.000,"duty":0.1720,"mode":"pi","fault":0,"live":0,"trip":0}
```

`oil`/`blk` are `null` when that sensor is faulted. Fault bits: 1 oil sensor,
2 block sensor, 4 over-temperature, 8 ADC not answering, 16 host link lost.
`live` = present now, `trip` = latched because it shut the heater off,
`fault` = either. Also `{"cfg":1,...}` after `get` or any accepted setting, and
`{"msg":"..."}` for refusals and notices. `diag` answers with
`{"diag":1,"ok":1,"a0_v":…,"a1_v":…,"a2_v":…,"a3_v":…,"vref_v":…,"vref_push_v":…,"avdd_v":…,"c0":[min,avg,max],"c1":[…]}`:
voltages measured against the chip's internal 2.048 V reference (so an input
reading 2.048 is at or above it), and the last cycle's raw ratiometric codes.
Healthy values are about 0.3 V on A0/A1 and 3.3 V on reference and supply.
`vref_push_v` is the reference re-measured with 50 µA sourced into Ref+: if it
jumps by volts, Ref+ is floating; if `vref_v` is wrong and it does not move,
Ref+ is driven and the fault is on the Ref− side.

Host → board, one command per line:

| Command | Meaning |
|---|---|
| `mode off\|pi\|man` | heater off / hold block setpoint / open-loop duty |
| `off` | same as `mode off` |
| `sp <°C>` | block setpoint, 0 … cutoff − 1 |
| `duty <0..1>` | manual duty; only honoured in `man` |
| `kp <v>`, `ki <v>` | PI gains, duty/°C and duty/°C·s |
| `maxduty <0..1>` | duty clamp |
| `tmax <°C>` | over-temperature cutoff, 20 … 60 (60 is compiled in) |
| `link <s>` | host-link timeout; 0 disables |
| `swap 0\|1` | 0 = as built (A0 block, A1 oil), 1 = reversed; only while off |
| `diag` | measure A0, A1, reference and supply in volts; only while off |
| `dfu` | reboot into the USB bootloader; only while off |
| `probe <r0> <r1> <r2> <r3>` | bring-up: one conversion with these config register bytes (hex), raw code back as `{"probe":n,"ok":1,"code":…}`; up to 16 sent together run back to back; only while off |
| `clear` | clear a latched trip |
| `get` | report config |
| `ping` | heartbeat |

Settings live in RAM and reset on power-up. The screen remembers kp, ki,
maxduty, tmax and swap and re-sends them on connect.

## ADS122C04, as the firmware drives it

The firmware talks to the chip directly over `Wire` (no library). Commands:
RESET `0x06`, START/SYNC `0x08`, RDATA `0x10`, RREG `0x20 | reg<<2`,
WREG `0x40 | reg<<2`. Data is 3 bytes, MSB first, two's complement. DRDY is
bit 7 of register 2.

### Settings this project requires

| Register | Value | Meaning |
|---|---|---|
| 0 | `0x85` / `0x95` | A0 / A1 vs AVSS, gain 4, **PGA bypassed** |
| 1 | `0x02` | 20 SPS, normal mode, single-shot, **external reference** |
| 2, 3 | `0x00` | no CRC, no burn-out sources, IDACs off |

PGA bypass and gain ≤ 4 are a **datasheet constraint**, not a preference: the
ADS122C04's PGA cannot be used for single-ended measurements referenced to AVSS.
External reference is the whole point of the ratiometric design.

### The ratiometric math

```
ratio = code / (2^23 * 4)
r_ntc = R_SERIES * ratio / (1 - ratio)
```

Resolution at gain 4 works out to ~107,000 counts/°C, and noise-limited
resolution is well under a millikelvin — roughly 1000× margin against the
±0.14 °C requirement. There is no need to chase precision here.

**Gain 4 limits the readable range.** The ADC saturates at Vin = Vref/4, i.e. a
ratio of 0.25 → 33.3 kΩ → about −3 °C. Nothing colder can be read, and an open
NTC reads as positive full scale. See safety constraint 1.

## Thermal model (calculated, pending measurement)

| Quantity | Value | Status |
|---|---|---|
| Lumped heat capacity C | ≈ 8.4–8.7 J/K (aluminum-dominated, 0.90 J/g·K) | calculated |
| Steady hold at +1 °C | ≈ 18 mW → 0.12 A | calculated |
| Steady hold at +3 °C | ≈ 55 mW → 0.21 A | calculated |
| Ramp current | 0.5 A | chosen |
| Block → cover slip coupling | 30–40 % of block rise | calculated |
| Coupling with a lid (h 10 → 3) | ~60 % | calculated |
| Thermal τ | tens of seconds | estimated — **contradicted**: see below |

Conduction into the slip ≈ 4 mW/K vs loss to still air ≈ 8 mW/K — which is why
the slip only reaches a fraction of the block's rise, and why a lid helps a lot.

**All of these are predictions.** Stage 2 of `PLAN.md` measures them.

First real data (`data/autooptics_20261218_145017.csv`, 7 min at rest, heater
never powered, block cooling after handling): the block's free-cooling time
constant is **roughly 450 s** (anything from 300 to 900 s fits about equally
well), which agrees with C × R_th from the table (8.5 J/K × 55 K/W ≈ 470 s),
not with "tens of seconds". Plan step tests and tuning around minutes.
Sample-to-sample noise: block ≈ 2.4 mK, oil bead in open air ≈ 21 mK.

First powered run (`data/autooptics_20261218_150544.csv`, 74 s baseline then
Manual 60 % for 219 s; recording stopped while still heating, so no cooling
curve): the block rose only 0.65 °C. Heating rate works out to **≈0.55–0.6
°C/min at 100 % duty**, i.e. an effective heat capacity of **≈30–35 J/K, about
4× the calculated 8.5 J/K** (assuming 0.32 W in the nichrome). The steady-state
rise at 100 % is poorly constrained by this run: 3–8 °C depending on τ
(300–900 s). The oil bead (in air) rose about 0.7× as much as the block.
Supply read 0.70 V at 0.50 A with the MOSFET on → **1.4 Ω for heater + leads +
MOSFET**, consistent with ≈1.27 Ω of nichrome; it idles at its 0.99 V limit when
the MOSFET is off.

Lead conduction was checked and is not a problem: glass-bead NTC leads at 20 mm
≈ 0.19 mW/K, about 1.6 % of the budget. Leave ~20 mm of free lead to the anchor
point.

## Hard safety constraints for any control code

1. **Sensor-fault interlock, from the very first controller.** If an NTC lead
   breaks, the input rails and the ADC saturates. At gain 4 that is a ratio of
   0.25, which computes to about **−3 °C — a plausible-looking number, not NaN**.
   (A `ratio >= 1` test can never fire.) A naive controller responds with 100 %
   duty forever and cooks the stage, the potting epoxy, and the oil. The
   firmware treats any sample within 3 % of full scale, any code ≤ 0, and any
   temperature outside 5–90 °C as a fault, on either sensor, and forces duty to
   zero. The trip latches until cleared from the screen.
2. **Over-temperature cutoff** on the block sensor, independent of the control
   loop.
3. **Duty clamp** below 100 % once the plant model is known.
4. Oil is flammable and the As/S/Se oils are nasty. Do not let an untested loop
   run unattended. The firmware backs this up: if the screen stops talking for
   longer than the link timeout (default 10 s) while the heater is enabled, it
   shuts the heater off. An independent watchdog resets the MCU if the firmware
   hangs, and the driver board's gate pulldown holds the heater off during reset.

## Known unknowns

- Nichrome resistance has not been measured.
- `heater_ntc_connection_map.png` and `heater_ntc_wiring.png` were corrected
  on 2026-12-18 (two-header ADC pinout, A0 = block, A1 = oil, supply as a
  current limit). The headers are drawn schematically: the physical position of
  the two headers on the breakout has not been checked against the drawing.
- A0 = block, A1 = oil: as built, the firmware default, and **confirmed on the
  screen by the builder (Stage 1 done, 2026-12-18)**. The connection-map and
  wiring PNGs may show the opposite; the text here wins.
- Hardware bring-up log, 2026-12-18 (heater supply never connected):
  - As first built, a 100 kΩ was fitted as the VIN → Ref+ feed and the 100 Ω
    was on pin 6 as the gate resistor. Ref+ sat at 0.31 V, so every ratiometric
    conversion saturated and both sensors faulted. Builder has swapped these.
  - The NTC return leads were also on the Ref+ post instead of on ground, so
    A0/A1 sat at the full Ref+ voltage with no current in either NTC. Builder
    moved them to the ADC's GND pad.
  - With both fixed, sensing works: `diag` gives Ref+ − Ref− = 3.290 V,
    AVDD 3.296 V, A0 0.278 V, A1 0.298 V, and telemetry reads real
    temperatures with no fault (block ≈ 26.8 °C, oil ≈ 24.5 °C, both still
    settling after handling). Stage 0's agreement and noise checks have not
    been done at rest yet.
- ADS122C04 quirks found the hard way: the reference monitor (mux `1100`)
  reports whichever reference REG1 selects, so REG1 must select the external
  reference (`0x02`) to see Ref+/Ref−; with the internal reference selected it
  returns meaningless values. The first monitor conversion after a mux change
  is unsettled. The IDACs cannot source into a pin already near AVDD.
- The default gains (kp 0.5, ki 0.004) are placeholders derived from the
  calculated thermal table. Replace them after Stage 2.
- Firmware 0.2.4 is flashed and running: USB, I²C to the ADC, the fault
  interlock, `diag`, `probe` and `dfu` all behave on the real board, and both
  temperatures read. The heater has never been powered, the control loop has
  never run on hardware. The screen (`AutoOPTICS Stage.app`) connects to the
  real board over Web Serial and shows both sensors.
