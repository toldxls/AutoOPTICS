# Development plan

Read `README.md` first for the hardware and the wiring.

Each stage has an acceptance test. Do not advance past a stage whose test
fails: in a thermal system the failures compound, and a bad plant model
produces a controller that looks like a wiring fault.

Where things stand (2026-12-18):

| Stage | | Status |
|---|---|---|
| 0 | Sensing bring-up | Done. Noise measured |
| 1 | Channel identification | Done. A0 = block, A1 = oil |
| 2 | Open-loop characterisation | Measured once, from a hold and a cool-down. A full step test is still worth running |
| 3 | Control loop | Run once with placeholder gains. Suggested gains not yet confirmed on the hardware |
| 4 | Index calibration | Not started. The screen has the tools for it |

---

## Stage 0: Sensing bring-up (heater supply OFF)

Open the screen, connect, and leave the heater off. The heater supply stays off
for this whole stage.

Checks, in order:

1. **The screen shows readings and no "ADC not answering" fault.** If it does:
   STEMMA cable, or the ADC is not powered, or someone moved the A0/A1 address
   jumpers on the *back* of the ADC board (the firmware expects `0x40`).
2. **Both channels read plausible resistance**: near 10 kΩ at room temperature,
   so a ratio near 0.0909. If not, **Check sensor wiring** under Tuning and
   limits measures the voltages and says what looks wrong.
3. **Both channels agree.** With both NTCs sitting together at room temperature
   they should read within a few tenths of a °C. Disagreement of several degrees
   means a wiring error, not a sensor tolerance.
4. **Noise floor.** Leave it a few minutes at steady temperature and read the
   bracketed error after each temperature on the screen (`23.04(2)` means
   ±0.02 °C). If the block shows more than a few hundredths, suspect the ground
   star or a missing Ref− connection before suspecting the chip.

**Acceptance:** two stable, agreeing channels. The block sensor, which sits on
the aluminium, should be quiet to a few millikelvin. A bead in open air is
noisier because it follows air currents.

**Status: done 2026-12-18**, after two wiring fixes (see the wiring pitfalls in
`README.md`). Measured:

- Noise: block about 2 mK; oil bead in open air about 20 mK.
- Agreement at rest: about 0.25 °C apart, with the oil bead hanging in air and
  the block bead on the aluminium, so they are not expected to match exactly.
  The check should be repeated with both beads at the same place.

**Pre-power checks before Stage 2:**
- Ref− is genuinely connected to GND (easy to leave off; the readings look
  plausible but are not ratiometric)
- Continuity along the sensor-ground link wire
- No second ground path from the supply negative
- The bare ground bus is not touching the A0/A1 leads where the diagram shows
  wire crossings; those "hops" must be physically non-touching
- **Heater resistance.** Not yet measured with a meter (the MOSFET driver has
  to be disconnected to do it). The working figure is **1.27 Ω, calculated**
  from the wire: 0.016 in diameter, about 6 in long. Measure it when the heater
  is next disconnected and put the value in Preferences on the screen.

---

## Stage 1: Channel identification

Warm one NTC slightly (a fingertip *near* it, not touching) and confirm which
trace on the screen moves. If they are the other way round, change "Block sensor
is on" under Tuning and limits rather than resoldering. Getting A0 and A1
backwards is both easy and invisible later: the controller would regulate the
oil sensor while reporting it as the block, and the loop would be mysteriously
sluggish.

**Acceptance:** you know with certainty which channel is the block and which is
the cover slip. Record it.

**Status: done 2026-12-18.** A0 = block, A1 = oil, matching the firmware default.

---

## Stage 2: Open-loop step response (the characterisation)

This is the measurement everything else depends on. It replaces every
calculated thermal figure with a measured one.

The stage is slow: the measured time constant is about **380 s**. A step test
therefore needs 15 to 20 minutes of heating (about three time constants, to get
within 5 % of the final temperature) and as long again to cool. A one-minute
pulse, as first planned, shows almost nothing.

**Protocol:**
- Bench supply current-limited to **0.5 A**
- Draft shield or lid in place, and nobody leaning over the stage
- On the screen: start recording and wait 2 minutes for a baseline
- Choose Manual, set the power to 100 %, turn the heater on, and leave it
  **20 minutes**
- Turn the heater off and keep recording for another **20 minutes** of free
  cooling
- Stop and save into `data/`

At 0.5 A the block only climbs about 3.5 °C at full power, far below the
over-temperature cutoff, so the full 20 minutes is safe. Stay with it anyway.

**Extract:**

| Quantity | From |
|---|---|
| Thermal resistance `R_th` | steady-state block rise ÷ electrical power |
| Time constant `τ` | exponential fit to the rise or the cooling (or the 63 % point) |
| Heat capacity `C` | `τ / R_th` |
| Coupling ratio | cover-slip rise ÷ block rise at steady state |
| Dead time | delay before the block sensor starts moving after the heater switches |

Electrical power is `I² × R`, with the current the supply actually delivers.

**Acceptance:** a clean exponential, and a coupling ratio in the 0.3–0.6
range. If the block barely warms, check the driver and the supply's actual
delivered current. If τ is only a few seconds, the NTC is probably reading the
heater rather than the block.

**Status: measured once, 2026-12-18, but not with the protocol above.** What
was actually run (all in `data/`):

1. Seven minutes at rest with the heater off.
2. A 73 s baseline, then Manual at 60 % for 3.5 minutes. Far too short to
   reach steady state: the block had risen 0.66 °C and was still climbing.
3. A 15-minute hold at a 25.00 °C setpoint, then 6.5 minutes of free cooling.

The plant model was fitted to run 3:

| Quantity | Measured | Predicted beforehand |
|---|---|---|
| Time constant τ | about 380 s | tens of seconds |
| Rise at 100 % power, 0.5 A (0.32 W) | about 3.5 °C | |
| Thermal resistance R_th | about 11 K/W | |
| Heat capacity C | about 34 J/K | 8.4 to 8.7 J/K |
| Dead time | about 10 s | |
| Coupling ratio | not measured in oil (see below) | 0.3 to 0.4 bare, about 0.6 with a lid |

The stage is about four times heavier, thermally, than the first estimate, so
everything happens more slowly than first assumed. The coupling ratio has not
been measured properly: the oil bead was hanging in air beside the block, not
sitting in oil on a cover slip. There it rose 0.6 to 0.7 of what the block did.

Still to do: one clean 20-minute step as written above, with oil on the slip,
once bare and once with a lid. The lid is predicted to roughly double the
coupling ratio and may be the cheapest accuracy win available. A higher current
limit raises the ceiling (power goes as current squared).

---

## Stage 3: Control loop

### Output: time-proportioned switching, not hardware PWM

The MOSFET is switched on and off within a fixed cycle of 1 s, varying the
on-fraction. Three reasons:

- The thermal time constant is about 380 s, so a 1 s cycle is hundreds of times
  faster than the plant can respond. The block smooths it into an average.
- The MOSFET switches once per second, so gate-drive charge, switching losses
  and EMI all become irrelevant.
- It needs no timer peripheral: `digitalWrite` against `millis()` is enough.

This is what commercial PID temperature controllers do, for the same reasons.

### Control on the block, read out on the oil

The loop is closed on the **block** sensor. It is tightly coupled to the
heater. The oil sensor is the one that matters physically, but it sits behind a
lag and a transport delay, and closing a loop around that forces the gain so low
the system becomes useless, or, if the gain is not lowered, it oscillates.

Instead: regulate the block, and use the Stage 2 coupling ratio to choose the
block setpoint that puts the oil where it is wanted. Cascade control (an outer
slow oil loop trimming the block setpoint) is a later refinement, only if the
mapping drifts.

### PI, not PID

Derivative action on a plant this slow (minutes, with about 10 s of dead time)
buys nothing and amplifies noise. Proportional gain comes from the Stage 2
model; integral removes the steady-state offset.

Integral windup matters because the heater saturates at 100 % during any ramp,
and at 0.5 A the heater can only lift the block about 3.5 °C. The integrator
must be clamped, or held while the output is saturated.

### Non-negotiable, present from the first version

- Sensor-fault interlock: heater off on an open, shorted or out-of-range sensor
  (see "What the firmware does to stay safe" in `README.md`; this is the failure
  that destroys the stage)
- Independent over-temperature cutoff
- Power clamp

**Acceptance:** holds a setpoint within ±0.05 °C on the block, with no
oscillation, through a deliberate disturbance (lift the lid, then replace it).

**Status: run once, 2026-12-18, with the placeholder gains** (Kp 0.5,
Ki 0.004, still the firmware defaults). The 15-minute hold at 25.00 °C
overshot by 0.27 °C, took about 12 minutes to settle, and then held within
±0.03 °C. The fitted model suggests **Kp 4, Ki 0.016**. Those have **not been
tried on the hardware**. Next: set them under Tuning and limits, repeat the
hold, then do the disturbance test. Stay with the stage while trying new gains.

---

## Stage 4: Index calibration

Map block setpoint → steady-state oil temperature → refractive index through
the oil's dn/dT. The end product is a setpoint-to-index table or formula for
the specific oil in use.

Once Stage 3 holds the block to ±0.05 °C and the coupling ratio is known, the
oil should sit comfortably inside the ±0.14 °C that 1 × 10⁻⁴ of index requires.

**Status: not started.** The screen already has what the work needs: the oil
index calculator (index and coefficient from the bottle, shown at the present
oil temperature), the temperature needed for a target index, and the Match
button, which logs the oil temperature and index at the instant a grain's
outline disappears.

---

## File layout

```
AutoOPTICS/
  README.md                     # what it is, how to build and use it
  PLAN.md                       # this file
  LICENSE
  heater_ntc_connection_map.png / .svg
  heater_ntc_wiring.png / .svg
  firmware/
    autooptics/                 # the firmware: sensing, PI loop, safety cutoffs, serial protocol
    flash.sh                    # build, flash over USB DFU, check the version
    test/                       # the firmware run on a PC against a simulated ADC and stage
  app/
    index.html                  # the screen: readouts, plots, controls, capture, matches
    index.html.sig              # its update signature (written by tools/release.sh)
    manifest.webmanifest, sw.js, icons   # for a future installable web app
  AutoOPTICS Stage.app          # macOS launcher for the screen
  AutoOPTICS Stage.bat          # Windows launcher for the screen
  screen.sh                     # terminal launcher for the screen (macOS)
  tests/
    checks.sh                   # static checks
    screen/                     # the screen's tests, run in headless Chrome
  tools/
    test.sh                     # run every test
    release.sh                  # sign, test, package, tag, publish
    package.sh                  # build the release downloads into dist/
    sign-update.mjs             # sign or verify the screen for self-update
    publish-site.sh             # publish the screen as a web app (not set up)
    release-readme.txt          # the read-me that goes in the download
  .github/workflows/ci.yml      # the same tests on every push and tag
  hardware/
    carrier/                    # carrier board the three boards mount on (designed, not built)
  docs/
    screen.png                  # the picture in the README
  data/
    *.csv                       # captured runs
```

The original CircuitPython bring-up script is no longer used and is not part
of the repository.
