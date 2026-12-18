# Development plan

Read `CLAUDE.md` first for the hardware, the wiring, and the verified ADC API.

Each stage has an acceptance test. Don't advance past a stage whose test fails —
in a thermal system the failures compound, and a bad plant model produces a
controller that looks like a wiring fault.

---

## Stage 0 — Sensing bring-up (heater supply OFF)

**Status: sensing works on hardware (2026-12-18) after two wiring fixes logged
in `CLAUDE.md`; checks 3 and 4 below have not yet been read at rest.** Open
`AutoOPTICS Stage.app`, connect, and leave the mode on Off. The heater supply
stays off for this whole stage.

Checks, in order:

1. **The screen shows readings and no "ADC not answering" fault.** If it does:
   STEMMA cable, or the ADC isn't powered, or someone moved the A0/A1 address
   jumpers on the *back* of the ADC board (the firmware expects `0x40`).
2. **Both channels read plausible resistance** — near 10 kΩ at room temperature,
   so a ratio near 0.0909.
3. **Both channels agree.** With both NTCs sitting together at room temperature
   they should read within a few tenths of a °C. Disagreement of several degrees
   means a wiring error, not a sensor tolerance.
4. **Noise floor.** Leave it 5 minutes at steady temperature and read "σ over
   5 min" under each temperature on the screen. Expect millikelvin. If it is tens of millikelvin or worse, suspect
   the ground star or a missing Ref− connection before suspecting the chip.

**Acceptance:** two stable, agreeing channels with sub-millikelvin noise.

**Pre-power checks to do before Stage 2 ever runs:**
- Ref− is genuinely connected to the GND post (easy to leave off; the readings
  will look plausible but not be ratiometric)
- Continuity along the sensor-ground link wire
- No second ground path from the supply negative
- The bare ground bus is not touching the A0/A1 leads where the diagram shows
  wire crossings — those "hops" must be physically non-touching
- **Measure the nichrome resistance with a DMM and write it into `CLAUDE.md`**

---

## Stage 1 — Channel identification

Warm one NTC slightly — a fingertip *near* it, not touching — and confirm which
trace on the screen moves. If they are the other way round, change "Block sensor
is on" under Tuning and limits rather than resoldering. Getting A0 and A1 backwards is both easy and invisible
later: the controller would regulate the oil sensor while reporting it as the
block, and the loop would be mysteriously sluggish.

**Acceptance:** you know with certainty which channel is the block and which is
the cover slip. Write it into `CLAUDE.md`.

**Status: done 2026-12-18.** A0 = block, A1 = oil, matching the firmware default.

---

## Stage 2 — Open-loop step response (the characterization)

This is the measurement everything else depends on. It replaces every calculated
number in `CLAUDE.md`'s thermal table with a real one.

**Protocol:**
- Bench supply in **CC mode at 0.5 A**
- Log both channels at 1 Hz
- 60 s baseline → 60 s at 100 % duty → free cooling for ~10 minutes
- On the screen: Start recording, wait 60 s, Manual at 100 %, wait 60 s,
  Heater off, wait ~10 min, Stop and save into `data/`

**Extract:**

| Quantity | From |
|---|---|
| Thermal resistance `R_th` | steady-state block rise ÷ electrical power |
| Time constant `τ` | exponential fit to the rise (or the 63 % point) |
| Heat capacity `C` | `τ / R_th` |
| Coupling ratio | cover-slip rise ÷ block rise at steady state |
| Transport lag | delay before the oil sensor starts moving |

Electrical power is `I² × R_measured` — use the DMM value, not the calculated
1.26 Ω.

**Acceptance:** a clean exponential with a plausible τ, and a coupling ratio in
the 0.3–0.6 range. If the block barely warms, check the driver and the supply's
actual delivered current. If τ is only a few seconds, the NTC is probably
reading the heater rather than the block.

Worth running twice — once bare, once with a lid — since the lid is predicted to
roughly double the coupling ratio and may be the cheapest accuracy win available.

---

## Stage 3 — Control loop

### Output: time-proportioned switching, not hardware PWM

Switch the MOSFET on and off within a fixed cycle time of ~1 s, varying the
on-fraction. Three reasons:

- Thermal τ is tens of seconds, so a 1 s cycle is already ~30× faster than the
  plant can respond — the block integrates it into a smooth average.
- The MOSFET switches once per second, so gate-drive charge, switching losses,
  and EMI all become irrelevant.
- It needs no timer peripheral: `digitalWrite` against `millis()` is enough.

This is what commercial PID temperature controllers do, for exactly these
reasons.

### Control on the block, read out on the oil

Close the loop on the **block** sensor. It is fast and tightly coupled to the
heater. The oil sensor is the one that matters physically, but it sits behind a
lag and a transport delay, and closing a loop around that forces the gain so low
the system becomes useless — or, if you don't lower the gain, it oscillates.

Instead: regulate the block, and use the Stage 2 coupling ratio to choose the
block setpoint that puts the oil where you want it. Cascade control (an outer
slow oil loop trimming the block setpoint) is a later refinement, only if the
feedforward mapping drifts.

### PI, not PID

Derivative action on a thermal sensor with a 30 s τ buys nothing and amplifies
noise. Start with proportional gain derived from the Stage 2 model, then add
integral to kill the steady-state offset.

Integral windup matters here because the heater saturates at 100 % duty during
any ramp — clamp the integrator, or hold it while the output is saturated.

**Status: implemented in the firmware with placeholder gains; tune from the
screen once Stage 2 has produced a plant model.**

### Non-negotiable, present in the first version

- Sensor-fault interlock → duty 0 on NaN / open / out-of-range
  (see `CLAUDE.md`, constraint 1 — this is the failure mode that destroys the
  stage)
- Independent over-temperature cutoff on the block
- Duty clamp

**Acceptance:** holds a setpoint within ±0.05 °C on the block, with no
oscillation, through a deliberate disturbance (lift the lid, then replace it).

---

## Stage 4 — Index calibration

Map block setpoint → steady-state oil temperature → refractive index via the
oil's dn/dT. The end product is a setpoint-to-index table or formula for the
specific oil in use.

Once Stage 3 holds the block to ±0.05 °C and the coupling ratio is known, the
oil should sit comfortably inside the ±0.14 °C that 1 ×10⁻⁴ of index requires.

---

## File layout

```
AutoOPTICS/
  CLAUDE.md
  PLAN.md
  heater_ntc_connection_map.png / .svg
  heater_ntc_wiring.png / .svg
  firmware/
    autooptics/autooptics.ino   # sensing, PI loop, safety cutoffs, serial protocol
    flash.sh                    # compile + DFU flash
    test/                       # the sketch run on the Mac against a simulated ADC and plant
  app/
    index.html                  # the screen: readouts, plots, controls, capture
  AutoOPTICS Stage.app          # macOS launcher for the screen
  AutoOPTICS Stage.bat          # Windows launcher for the screen
  screen.sh                     # terminal launcher for the screen (macOS)
  data/
    *.csv                       # captured runs
```

The original CircuitPython bring-up script (`src/stage0_sense.py`, `sync.sh`)
is no longer used and is not part of the repository.

Worth doing early: `git init` in this folder. Control-loop tuning is exactly the
kind of work where you want to get back to the gains that worked two hours ago.
Init here rather than in `~/Documents/Arduino`, which holds large PDFs and a
64 MB git bundle.
