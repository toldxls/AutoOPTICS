# Building and bringing up the stage

The parts, the wiring, getting the firmware onto the board, and the order to
bring a new stage up in. Once it holds a temperature, [Using
AutoOPTICS](using.md) takes over.

A carrier board that the three purchased boards plug into, so that almost
nothing has to be wired by hand, is designed but not yet built: see
[`hardware/carrier/`](../hardware/carrier/README.md).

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

[`heater_ntc_wiring.png`](heater_ntc_wiring.png) is the same circuit drawn as a schematic.

## Flash the firmware (macOS)

To build it yourself and flash it:

```bash
brew install arduino-cli dfu-util
arduino-cli core install STMicroelectronics:stm32 \
  --additional-urls https://github.com/stm32duino/BoardManagerFiles/raw/main/package_stmicroelectronics_index.json
firmware/flash.sh
```

To flash the ready-made firmware instead, download the `.bin` from the newest
release named **Firmware** on the
[releases page](https://github.com/toldxls/AutoOPTICS/releases?q=Firmware&expanded=true).
Its name carries its version, here 0.3.2, and only `dfu-util` is needed:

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

## Open the screen

See [Open the screen](using.md#open-the-screen) in the user guide.

## Bring it up in order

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
   follows are the numbers under Measured behaviour below.
5. **A hold.** Choose **Hold temperature**, set a setpoint a degree or two
   above the room and watch it arrive and settle. Stay with the stage whenever
   you try new gains.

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
