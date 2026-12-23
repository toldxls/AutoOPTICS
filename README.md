# AutoOPTICS

A temperature-controlled stage for high-refractive-index immersion oil, for
optical mineralogy. A nichrome heater potted in an aluminum block warms a cover
slip carrying the oil; holding the oil's temperature holds its refractive index.

High-index liquids change index by about 7 × 10⁻⁴ per °C, so holding index to
1 × 10⁻⁴ means holding the oil to ±0.14 °C. What matters there is that the
temperature stays put, not that its absolute value is known exactly.

![The stage screen running against its built-in simulator](docs/screen.png)

## Download

**The screen.** The [latest release](https://github.com/toldxls/AutoOPTICS/releases/latest)
has two zips, each with its version in its name:
`AutoOPTICS-Stage-…-Mac.zip` and `AutoOPTICS-Stage-…-Windows.zip`. Unzip the one
for your computer and double-click **AutoOPTICS Stage**. `READ ME FIRST.txt` in
the zip covers the security prompt the system shows the first time. Once it's
installed the screen keeps itself up to date, so the number on a zip is only
the version it started as.

**The firmware.** It has its own version number and its own releases: take
`autooptics-firmware-….bin` from the newest release named **Firmware** on the
[releases page](https://github.com/toldxls/AutoOPTICS/releases?q=Firmware&expanded=true).
You only need it to put the firmware on a board; the
[build guide](docs/building.md#flash-the-firmware-macos) says how.

## Guides

- **[Using AutoOPTICS](docs/using.md)**: opening the screen, measuring a grain,
  the light, calibrating the oil sensor, and what each part of the screen does.
- **[Building and bringing up the stage](docs/building.md)**: the parts and
  wiring, flashing the firmware, the order to bring a new stage up in, what the
  firmware does to stay safe, and how the stage has measured so far.
- **[The carrier board](hardware/carrier/README.md)**: a board the three
  purchased boards plug into. Designed, not yet built.
- **[Serial protocol](docs/protocol.md)**: every command and every line the
  board sends.
- **[Working on AutoOPTICS](docs/developing.md)**: where things are, the tests,
  and how releases are made.
- **[Release notes](CHANGELOG.md)** for every version, and the
  **[recordings](data/README.md)** made on the real stage.

## Status

This is early bring-up, so it's worth reading this table before relying on
anything here.

| | |
|---|---|
| Sensing, USB, fault interlocks | Working on hardware (firmware 0.2.4) |
| Firmware 0.4.0 (this version) | Passes its simulated tests. **Not yet run on a real board**: the first one is still on 0.2.4 |
| Both temperature sensors | Reading on hardware. A0 is the block, A1 the oil |
| Screen on macOS (Chrome) | Working with the real board |
| Screen on Windows | Has been run on a Windows PC. The launcher is run on a Windows machine by the automated tests, with Edge, from folders with awkward names and from the real download |
| Heater, open loop | Run at 60 % for a few minutes |
| Plant model | Measured twice: full power lifts the block about 5.6 °C with a time constant near 590 s (see [Measured behaviour](docs/building.md#measured-behaviour)) |
| Closed-loop hold | Run for most of three hours with the gains that are now the firmware's defaults (Kp 4, Ki 0.016): moves of 1 to 2 °C arrive within 0.05 °C in three to five minutes, at most 0.02 °C over |
| Heater resistance | Calculated from the wire (1.27 Ω), not measured |
| Signed updates | From screen 0.4.0 on |
| Carrier board, rev F | Designed and checked against the parts' datasheets and Adafruit's board files; not yet built. All three boards plug in, and the board house fits every part |
| 589 nm filter for the lamp | Chosen (see [The light](docs/using.md#the-light)); not yet tried |
| Oil sensor calibration on gallium | In the screen from 0.5.0. Tried against the test board only, not yet with real gallium |
| Index calibration (setpoint → refractive index) | Not started. Matches can be recorded |

**Safety.** This drives a heater under a flammable liquid, and the arsenic /
sulfur / selenium oils are toxic. The firmware has interlocks (described in
[the build guide](docs/building.md#what-the-firmware-does-to-stay-safe)), but most of them have only been exercised in simulation so far, so
don't leave it running unattended. The software comes with no warranty; see
`LICENSE`.

## License

MIT. See `LICENSE`.
