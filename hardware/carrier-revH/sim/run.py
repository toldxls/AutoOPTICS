#!/usr/bin/env python3
"""Checks on carrier rev H's heater supply that need no hardware.

    hardware/carrier-revH/sim/run.py          everything (a minute or two; needs ngspice)
    hardware/carrier-revH/sim/run.py quick    the arithmetic only

1. The current loop (loop.py, in ngspice) over the spread of part values the
   datasheets allow: is it stable, does it overshoot, does it reach full
   current with the weakest MOSFET and the most heater resistance, is zero
   really zero, and what is the most the firmware could ever ask for.
2. Where the over-temperature trip really sits once every tolerance is counted.
3. The over-current and over-voltage trips, and the step-down's enable line.
4. How warm the pass transistor runs at each current.
5. The way in from USB (usb.py): what the port is asked for, what voltage
   reaches the step-down, and the input filter.
"""
import concurrent.futures as cf, math, random, sys
import loop, usb

bad = []
def check(ok, text):
    print(('  ok    ' if ok else '  FAIL  ') + text)
    if not ok: bad.append(text)

# ---- 1. the current loop ----------------------------------------------------------
SPREAD = dict(
    VDAC=[0.30, 0.6, 1.5, 3.1],                # 14 mA, 0.1 A, 0.35 A, 0.8 A
    VTO=[1.0, 1.3, 2.0],                       # DMN3032LE threshold: datasheet min, typical, max
    KP=[7, 14, 28],                            # how hard it turns on: half and twice typical
    CAPS=[0.5, 1, 2],                          # its capacitances, half to twice
    LH=[0.2e-6, 1e-6, 5e-6, 20e-6],            # heater lead inductance: short twisted pair to a loose coil
    GBW=[250e3, 350e3, 500e3], ZO=[1e3, 2e3, 4e3], FP2=[0.7e6, 2e6],      # the op-amp
    RHEAT=[1.07, 1.27, 1.57],                  # the heater itself: not yet measured
)
def expand(c):
    p = {k: v for k, v in c.items() if k != 'CAPS'}
    s = c.get('CAPS', 1)
    p.update(CGS=450e-12 * s, CGDMAX=320e-12 * s, CGDMIN=40e-12 * s)
    return p
def cases():
    rnd = random.Random(7)
    out = [{k: rnd.choice(v) for k, v in SPREAD.items()} for _ in range(160)]
    nom = dict(VDAC=1.5, VTO=1.3, KP=14, CAPS=1, LH=1e-6, GBW=350e3, ZO=2e3, FP2=1e6, RHEAT=1.27)
    for k, vs in SPREAD.items():
        for v in vs:
            for vd in SPREAD['VDAC']:
                c = dict(nom); c[k] = v; c['VDAC'] = v if k == 'VDAC' else vd; out.append(c)
    return out
def one(c):
    p = expand(c)
    return c, loop.run(p, 'loop'), loop.run(p, 'step')

def loop_checks():
    print('the current loop, over the spread of part values')
    with cf.ThreadPoolExecutor(8) as ex: res = list(ex.map(one, cases()))
    pms = [(l['pm'], l['fc'], c) for c, l, s in res if 'pm' in l]
    check(len(pms) == len(res), f'every one of {len(res)} cases gives a loop gain to measure')
    worst = min(pms, key=lambda x: x[0])
    check(worst[0] >= 50, f'phase margin is never under 50 degrees (worst {worst[0]:.0f} at {worst[1]/1e3:.0f} kHz; 45 is the usual floor)')
    over = max(res, key=lambda x: x[2]['ipk'] - x[2]['ifin'])
    mA = 1e3 * (over[2]['ipk'] - over[2]['ifin'])
    check(mA <= 8, f'a step in the current asked for never overshoots by more than 8 mA, 1 % of full scale (worst {mA:.1f} mA)')
    for vd, want in ((0.6, 0.03), (1.5, 0.015), (3.1, 0.01)):
        rs = [s for c, l, s in res if c['VDAC'] == vd]
        slow = max(s.get('settle', 9) for s in rs)
        check(slow <= want, f'at {1e3*rs[0]["ifin"]:.0f} mA a step settles to 2 % within {1e3*want:.0f} ms (slowest {1e3*slow:.1f} ms)')
    # reaching full scale with the weakest transistor, the most heater resistance, a rail 5 % low
    d = loop.run(dict(VTO=2.0, KP=7, RHEAT=1.57, VRAIL=1.71, VDAC=3.1), 'dc')
    check(abs(d['ih'] - 0.7975) < 0.004 and d['v(out)'] < 3.1, f'full current is reached with the weakest transistor, 1.7 ohm of heater and leads, and the rail 5 % low ({1e3*d["ih"]:.0f} mA, op-amp at {d["v(out)"]:.2f} V of the 3.27 V it can reach)')
    z = [loop.run(dict(VDAC=v), 'dc')['ih'] for v in (0.0, 0.2, 0.25)]
    check(max(z) < 20e-6, f'with the DAC anywhere from 0 to 0.25 V the heater current is zero ({1e6*max(z):.1f} uA at most): the DAC cannot be relied on below 0.2 V')
    top = loop.run(dict(VDAC=3.3), 'dc')['ih']
    check(0.80 <= top <= 0.90, f'the most the firmware can ask for, with the DAC flat out at 3.3 V, is {1e3*top:.0f} mA')
    # The supply arriving. If the DAC is already asking for current while the supply is down, the loop has
    # wound itself up and the transistor is fully on when the rail appears. The firmware therefore keeps the
    # DAC at zero until 20 ms after it enables the supply.
    good = [loop.run(dict(VDAC=v, DACAT=0.025, VTO=vt, KP=kp), 'railup') for v in (0.6, 1.5, 3.1) for vt, kp in ((1.0, 28), (1.3, 14), (2.0, 7))]
    worst = max(g['ipk'] - g['ifin'] for g in good)
    check(worst <= 0.008, f'with the DAC held at zero until 20 ms after the supply is enabled, the current comes up without overshoot (worst {1e3*worst:.1f} mA over)')
    bad = [loop.run(dict(VDAC=v, DACAT=-0.29), 'railup') for v in (0.6, 1.5, 3.1)]
    check(min(b['ipk'] for b in bad) > 0.95, 'asked for current while the supply was still down, the loop winds up and the current peaks at '
          + ', '.join(f'{b["ipk"]:.2f} A' for b in bad) + ' (for 98, 350 and 798 mA asked) as the supply arrives, over the 0.86 A trip: which is why the firmware waits')
    r = loop.run(dict(RIPPLE=0.005, FRIPPLE=640e3, VDAC=1.5), 'ripple')
    check(r['ipp'] < 0.01, f'5 mV of ripple on the rail at 640 kHz puts {1e3*r["ipp"]:.1f} mA p-p through the transistor (it circulates in the capacitor across the heater terminals, not in the heater leads)')

# ---- 2. the over-temperature trip -------------------------------------------------
B, R25, T25 = 3435.0, 10e3, 298.15
ntc = lambda tC, r25=R25, b=B: r25 * math.exp(b * (1 / (tC + 273.15) - 1 / T25))
def temp_of(r, r25=R25, b=B): return 1 / (math.log(r / r25) / b + 1 / T25) - 273.15
def trip_checks():
    print('the over-temperature trip (block sensor against a 100 k / 6.19 k divider off the same reference)')
    RTOP, RTH, VREF = 100e3, 6.19e3, 3.29
    nominal = temp_of(RTH)
    lo, hi = nominal, nominal
    # Every tolerance at either end, in every combination: the sensor's 100 k and the threshold's two
    # resistors (0.1 % each), the comparator's offset (2 mV over temperature), the sensor itself (1 % at
    # 25 degC, 1 % on B) and the 0.06 degC by which a single-B curve misses TDK's table near 38 degC.
    import itertools
    for a, b, c, d, e, f, g in itertools.product((-1, 1), repeat=7):
        rtop_n, rtop_t, rth = RTOP * (1 + a * 0.001), RTOP * (1 + b * 0.001), RTH * (1 + c * 0.001)
        vth = VREF * rth / (rth + rtop_t) + d * 0.002
        r_trip = vth * rtop_n / (VREF - vth)                      # the sensor resistance at which the node crosses it
        t = temp_of(r_trip, R25 * (1 + e * 0.01), B * (1 + f * 0.01)) + g * 0.06
        lo, hi = min(lo, t), max(hi, t)
    check(abs(nominal - 38.0) < 0.1, f'nominal trip is at {nominal:.2f} degC')
    check(hi < 40.0, f'with every tolerance against it, it has still tripped by {hi:.2f} degC (the limit asked for is 40)')
    check(lo > 35.5, f'and it never trips below {lo:.2f} degC (gallium work needs the block at about 33)')
    r_open = 33.2e3
    check(temp_of(r_open) < 0, f'the open-lead trip (sensor over 33.2 k) corresponds to {temp_of(r_open):.1f} degC, colder than the stage is ever used')

# ---- 3. heat in the pass transistor -----------------------------------------------
def heat_checks():
    print('heat in the pass transistor (rail 1.8 V; 0.1 ohm sense, 0.05 ohm monitor shunt)')
    worst = 0
    for rh in (1.2, 1.4, 1.7):
        row = []
        for i in (0.2, 0.3, 0.4, 0.55, 0.7, 0.8):
            p = max(0.0, (1.8 - i * (rh + 0.15)) * i); worst = max(worst, p); row.append(f'{i:.2f} A {p:.2f} W')
        print(f'        heater and leads {rh} ohm: ' + ', '.join(row))
    check(worst <= 0.60, f'never more than {worst:.2f} W (SOT-223: about 60 degC above the board on a small copper area, 150 degC allowed)')

# ---- 4. the other trips, and the enable line ---------------------------------------
def spread(f, **tol):
    """Smallest and largest f(**values) with each named value at either end of its range."""
    import itertools
    names = list(tol)
    vals = [f(**dict(zip(names, combo))) for combo in itertools.product(*[tol[n] for n in names])]
    return min(vals), max(vals)
def other_checks():
    print('the over-current and over-voltage trips')
    pm = lambda v, pct: (v * (1 - pct / 100), v * (1 + pct / 100))
    # Over-current: sense voltage against 3.3 V x 2.80k / (100k + 2.80k). Both it and the DAC hang off the
    # same 3.3 V, so that rail's own tolerance cancels between them; resistors 1 %, comparator 2 mV.
    oc = lambda r49, r50, off: (3.3 * r50 / (r49 + r50) + off) / 0.1
    oc_lo, oc_hi = spread(oc, r49=pm(100e3, 1), r50=pm(2.80e3, 1), off=(-0.002, 0.002))
    ask = lambda v, rt, rb, bias: (v * rb / (rt + rb) - 3.3 * 10e3 / (10e3 + bias)) / 0.1
    most = spread(ask, v=(3.1,), rt=pm(34.8e3, 1), rb=pm(1e3, 1), bias=pm(4.7e6, 5))[1]
    check(most < oc_lo, f'the most the firmware asks for (DAC at 3.1 V: {1e3*most:.0f} mA with every tolerance against it) stays under the over-current trip ({1e3*oc_lo:.0f} to {1e3*oc_hi:.0f} mA)')
    # A pass transistor stuck fully on: the 1.8 V rail is all that drives the heater, so the current is
    # only what the heater's own resistance lets through. With a low or ordinary heater that is over the
    # trip. With a high one it is not, but then it is also barely over the ceiling, and it is the
    # over-temperature trip that acts.
    stuck = lambda rh: 1.8 * 0.98 / (rh + 0.05 + 0.1 + 0.06)
    check(stuck(1.4) > oc_hi, f'a pass transistor stuck fully on draws {stuck(1.4):.2f} A through the heater as measured so far (1.4 ohm with leads), over the trip; {stuck(1.2):.2f} A at 1.2 ohm')
    edge = 1.8 * 0.98 / oc_hi - 0.21
    check(stuck(1.7) < 1.0, f'above about {edge:.2f} ohm of heater and leads it can stay under the trip, at {stuck(1.7):.2f} A or less: 15 % over the ceiling, left to the over-temperature trip')
    ov = lambda r44, r45, r46, r47, v33, off: (v33 * r47 / (r46 + r47) + off) * (r44 + r45) / r45
    ov_lo, ov_hi = spread(ov, r44=pm(30.1e3, 1), r45=pm(10e3, 1), r46=pm(43.2e3, 1), r47=pm(10e3, 1), v33=pm(3.3, 3), off=(-0.002, 0.002))
    check(ov_lo > 1.8 * 1.03 + 0.1 and ov_hi < 3.0, f'the rail over-voltage trip sits between {ov_lo:.2f} and {ov_hi:.2f} V: clear of the 1.8 V rail at its highest (1.85 V), far under the 5 V a failed step-down would put there')
    check(5.5 * 10e3 / (30.1e3 + 10e3) < 5.5, f'with a failed step-down and USB at its highest the comparator input sees {5.5*10/40.1:.1f} V (5.5 V allowed, powered or not)')

    print('the step-down\'s enable line (on above 1.28 V at the most, off below 1.10 V at the least)')
    # RUN (latch) --22k-- EN --47k-- ground;  EN --Schottky--> pin 6 --2.2k-- ground.  EN has its own 0.7 uA
    # pull-up, and the Schottky leaks backwards when pin 6 is high: `leak`, taken as 20 uA, ten times the
    # BAT54A's limit at room temperature. (With 100k and 220k, as first drawn, that leakage alone reached 1.4 V.)
    def en(run, pin6, vf, ipu=0.7e-6, r34=22e3, r35=47e3, r36=2.2e3, leak=0.0):
        # pin6: a voltage if the Feather drives it, None if it is floating (in reset)
        lo, hi = 0.0, 3.3
        for _ in range(60):                         # solve the node by bisection
            v = (lo + hi) / 2
            i_in = ((run - v) / r34 if run is not None else 0.0) + ipu + leak
            i_out = v / r35
            if pin6 is None: i_out += max(0.0, (v - vf) / r36)
            elif v - pin6 > vf: i_out += (v - pin6 - vf) / 50.0
            lo, hi = (v, hi) if i_in > i_out else (lo, v)
        return v
    on = min(en(3.3 * 0.97, 3.3 * 0.97, vf, 0.0, r34 * 1.01, 47e3 * 0.99) for vf in (0.15, 0.45) for r34 in (22e3,))
    check(on > 1.28 + 0.3, f'latch set and pin 6 high: {on:.2f} V, on')
    cases = {'latch set, Feather in reset (pin 6 floating)': max(en(3.3 * 1.03, None, vf, 2e-6) for vf in (0.15, 0.45)),
             'latch set, pin 6 driven low': max(en(3.3 * 1.03, 0.0, vf, 2e-6) for vf in (0.15, 0.45)),
             'latch tripped, pin 6 high, with 20 uA leaking back through the diode': max(en(0.0, 3.3, vf, 2e-6, leak=20e-6) for vf in (0.15, 0.45)),
             'no 3.3 V at all (switched off at the button)': max(en(None, None, vf, 2e-6) for vf in (0.15, 0.45))}
    for what, v in cases.items(): check(v < 1.10 - 0.3, f'{what}: {v:.2f} V, off')

if __name__ == '__main__':
    if 'quick' not in sys.argv: loop_checks()
    trip_checks(); other_checks(); heat_checks(); usb.checks(check, quick='quick' in sys.argv)
    print()
    print('all rev H supply checks passed' if not bad else f'{len(bad)} FAILED')
    sys.exit(1 if bad else 0)
