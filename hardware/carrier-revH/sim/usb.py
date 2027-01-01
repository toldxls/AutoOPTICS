#!/usr/bin/env python3
"""The way in from USB on carrier rev H: everything between the Feather's USB
pin and the step-down converter.

    USB port -- cable -- Feather -- USB pin -- fuse -- [TVS, 100 nF] -- current-limited switch
        -- Ca -- L2 -- Cb (ceramic, and an aluminium capacitor for damping) -- step-down

run.py calls checks(). Three things are worked out here:

1. Arithmetic: what the board draws from the port, what voltage is left at the
   step-down after every drop on the way, how the input capacitors charge, and
   what the heater can get if two parts fail at once.
2. The filter Ca - L2 - Cb in ngspice: the impedance the step-down sees looking
   back into it has to stay far below the step-down's own (negative) input
   resistance or the two can oscillate, and the filter has to keep the
   converter's switching ripple off the cable and the Feather's 5 V.
"""
import itertools, math, os, re, subprocess, tempfile

# ---- the parts, with the spread their datasheets give -------------------------------
V_RAIL, I_FULL, I_CEILING = 1.8, 0.78, 0.854      # the heater rail; the firmware's full current; the board's own ceiling
EFF = (0.85, 0.91)                                # step-down at 5 V in, 1.8 V out, 0.5 to 1 A: an estimate (TI gives no curve below 6 V in)
I_LOGIC = 0.10                                    # Feather and the carrier's 3.3 V parts, from the port
F_SW = 638e3
R_FUSE = (0.04, 0.20)                             # the resettable fuse: taken as this much at the most, an hour after a trip
R_SWITCH = (0.085, 0.135)                         # TPS2553: typical, and the most over temperature
R_L2 = (0.045, 0.059)                             # SWPA4018S2R2MT: typical and most
R_TRACKS = (0.05, 0.12)                           # Feather's own track (about 0.04 ohm), the two socket pins, the run across the carrier
I_LIMIT = (0.47, 0.52, 0.57)                      # TPS2553 with 49.9 k 1 %: TI's tested 475 / 520 / 565 mA, and the resistor's 1 %
V_MIN_STEPDOWN = 3.8                              # TI's recommended minimum input (it starts by 3.8 V at the latest)
V_UVLO_FALLING = 3.5                              # and once running it carries on down to this, at the worst

FILTER = dict(CA=10e-6, L2=2.2e-6, CB=10e-6, CE=47e-6, RE=0.36, RSRC=0.3, LSRC=1e-6, RL2=0.05, CIN=0.1e-6)


def netlist(p):
    q = dict(FILTER); q.update(p)
    return f"""* rev H input filter, small signal
V1 port 0 DC 5 AC 0
Rsrc port a {q['RSRC']}
Lsrc a usb {q['LSRC']}
Cin usb 0 {q['CIN']}
Rsw usb sw 0.25
Ca sw ca1 {q['CA']}
Rca ca1 0 0.005
L2 sw l2a {q['L2']}
Rl2 l2a vinf {q['RL2']}
Cb vinf cb1 {q['CB']}
Rcb cb1 0 0.005
Ce vinf ce1 {q['CE']}
Re ce1 0 {q['RE']}
I1 vinf 0 DC 0 AC 1
.control
ac dec 200 1k 5meg
meas ac zpk max vm(vinf)
meas ac fpk max_at vm(vinf)
meas ac zsw find vm(vinf) at={F_SW}
meas ac va find vm(a) at={F_SW}
meas ac vusb find vm(usb) at={F_SW}
.endc
.end
"""


def run(p=None):
    with tempfile.TemporaryDirectory() as d:
        cir = os.path.join(d, 'in.cir')
        open(cir, 'w').write(netlist(p or {}))
        out = subprocess.run(['ngspice', '-b', cir], capture_output=True, text=True, timeout=60).stdout
    got = {m.group(1): float(m.group(2)) for m in re.finditer(r'^(\w+)\s*=\s*([-+0-9.eE]+)', out, re.M)}
    if not {'zpk', 'fpk', 'zsw', 'va', 'vusb'} <= set(got):
        raise RuntimeError('ngspice gave no answer:\n' + out[-2000:])
    got['isrc'] = got['va'] / (dict(FILTER, **(p or {}))['RSRC'])     # the port is an AC ground, so this is the cable's current
    return got


def checks(check, quick=False):
    print('the way in from USB')
    # What the step-down takes from 5 V, and what is left for it after the drops.
    def i_in(i_heater, v_in, eff): return V_RAIL * i_heater / eff / v_in
    drop_r = R_FUSE[1] + R_SWITCH[1] + R_L2[1] + R_TRACKS[1]
    def v_left(v_pin, i_heater):
        v = v_pin
        for _ in range(20): v = v_pin - drop_r * i_in(i_heater, v, EFF[0])
        return v
    typical = i_in(I_FULL, 5.0, EFF[1]) + I_LOGIC
    worst_full = i_in(I_FULL, v_left(4.4, I_FULL), EFF[0]) + I_LOGIC
    worst_ceiling = i_in(I_CEILING, v_left(4.4, I_CEILING), EFF[0])
    check(typical < 0.45, f'at the firmware\'s full heater current the board takes {typical:.2f} A from a 5.0 V port, Feather included')
    check(worst_full <= 0.50, f'with 4.4 V at the Feather, the worst efficiency and every resistance at its most, that is {worst_full:.3f} A: inside the 0.5 A of the weakest kind of port')
    check(worst_ceiling < I_LIMIT[0], f'the heater side alone, at the board\'s own ceiling of {I_CEILING*1e3:.0f} mA and 4.4 V, takes {worst_ceiling:.2f} A: under the switch\'s limit at its lowest ({I_LIMIT[0]:.2f} A), so the switch never cuts in on a healthy board')
    low = v_left(4.2, I_CEILING)
    check(low >= V_MIN_STEPDOWN, f'with only 4.2 V at the Feather\'s USB pin the step-down still has {low:.2f} V ({V_MIN_STEPDOWN} V is the least TI recommends)')
    lower = v_left(4.0, I_CEILING)
    check(lower >= V_UVLO_FALLING + 0.2, f'and with 4.0 V there, {lower:.2f} V: still {lower - V_UVLO_FALLING:.2f} V above where a running step-down gives up')
    # Charging the input capacitors when the switch turns on: the switch's limit is the inrush.
    c_total = FILTER['CA'] + FILTER['CB'] + FILTER['CE'] * 1.2
    t = c_total * 5.25 / I_LIMIT[0]
    check(I_LIMIT[2] + I_LOGIC < 0.75 and t < 2e-3, f'switching on, the {c_total*1e6:.0f} uF behind the switch charges at no more than the limit: at most {I_LIMIT[2]:.2f} A for {t*1e3:.1f} ms, and not when the cable is plugged in (the switch is off until the firmware sets the latch)')
    check(FILTER['CIN'] <= 10e-6, f'what the port sees the moment the cable goes in is the Feather and {FILTER["CIN"]*1e6:.1f} uF (USB allows 10 uF)')
    # Two failures at once: the step-down's switch shorted (5 V on the rail) and the pass transistor shorted.
    r_heater = 1.27
    p_double = I_LIMIT[2] ** 2 * r_heater
    p_normal = I_FULL ** 2 * r_heater
    check(p_double < p_normal, f'step-down shorted and pass transistor shorted together: the switch holds the heater to {I_LIMIT[2]:.2f} A, {p_double:.2f} W, less than the {p_normal:.2f} W of ordinary full power (and the over-voltage trip opens the switch as well)')
    if quick: return
    # The filter. Smallest step-down input resistance: V^2 / P at the least voltage and the most power.
    r_neg = V_MIN_STEPDOWN ** 2 / (V_RAIL * I_CEILING / EFF[0])
    spread = dict(CA=(5e-6, 10e-6), CB=(6e-6, 10e-6), CE=(38e-6, 56e-6), RE=(0.2, 0.36, 0.8), L2=(1.76e-6, 2.64e-6),
                  RSRC=(0.1, 0.3, 0.6), LSRC=(0.2e-6, 1e-6, 3e-6), RL2=R_L2)
    names = list(spread)
    res = [(dict(zip(names, combo)), run(dict(zip(names, combo)))) for combo in itertools.product(*[spread[n] for n in names])]
    zworst = max(res, key=lambda x: x[1]['zpk'])
    check(zworst[1]['zpk'] < r_neg / 3, f'the filter never shows the step-down more than {zworst[1]["zpk"]:.2f} ohm, at {zworst[1]["fpk"]/1e3:.0f} kHz, over {len(res)} combinations of part spread and cable; the step-down\'s input looks like -{r_neg:.1f} ohm at the least, and a third of that is the usual limit')
    # Ripple: the step-down draws its input current in pulses. Per ampere of that at the switching
    # frequency, how much gets back into the cable, and how much voltage appears on the Feather's USB pin.
    i_ripple = 0.45 * I_CEILING                   # fundamental of a 0.85 A pulse train at about 40 % duty
    back = max(r['isrc'] for _, r in res)
    vpin = max(r['vusb'] for _, r in res)
    check(back < 0.01, f'of the step-down\'s ripple current at 638 kHz, at most {100*back:.2f} % reaches the cable')
    check(vpin * i_ripple < 0.5e-3, f'which leaves at most {1e6*vpin*i_ripple:.0f} uV of ripple at 638 kHz on the Feather\'s 5 V (with no filter it would be about {1e3*i_ripple*0.025:.0f} mV)')


if __name__ == '__main__':
    bad = []
    def check(ok, text):
        print(('  ok    ' if ok else '  FAIL  ') + text)
        if not ok: bad.append(text)
    checks(check)
    raise SystemExit(1 if bad else 0)
