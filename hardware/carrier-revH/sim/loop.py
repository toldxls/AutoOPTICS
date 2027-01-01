#!/usr/bin/env python3
"""The heater's current loop on carrier rev G and rev H (the same circuit), in ngspice.

    heater rail (1.8 V) -- shunt -- heater + leads -- pass MOSFET -- 0.1 ohm sense -- ground
    an op-amp holds the sense resistor's voltage at the level set by the Feather's DAC

This builds the circuit for one set of part values, runs it, and returns what
matters: how stable the loop is (phase margin, and overshoot on a step) and
whether it reaches the current asked for. run.py sweeps it over the spread the
datasheets allow.

The op-amp is a model built from the TLV333's datasheet figures, not TI's own
model: 130 dB gain, 350 kHz gain-bandwidth, a second pole, 0.16 V/us slew,
2 kohm open-loop output impedance, output within 30 mV of each rail. The
MOSFET is ngspice's VDMOS model fitted to the DMN3032LE's curves.
"""
import math, os, re, subprocess, tempfile

NOMINAL = dict(
    # the design
    RG=4700.0, RF=10e3, CF=10e-9, RS=0.1, RT=34.8e3, RBOT=1e3, CSET=100e-9, RB=4.7e6,
    VRAIL=1.8, RSHUNT=0.05,
    # the load
    RHEAT=1.27, RLEAD=0.13, LH=1e-6, CL=10e-6, RCL=0.01,
    # the MOSFET (DMN3032LE, typical)
    VTO=1.3, KP=14.0, CGS=450e-12, CGDMAX=320e-12, CGDMIN=40e-12,
    # the op-amp (TLV333)
    GBW=350e3, FP2=1e6, ZO=2e3, SR=0.16e6,
    # what is asked of it
    VDAC=1.5, VDAC0=0.25, RIPPLE=0.0, FRIPPLE=640e3,
)

def netlist(p, mode):
    """mode: 'loop' (loop gain), 'step' (DAC step), 'dc', 'ripple', 'railup' (the supply arriving)."""
    q = dict(NOMINAL); q.update(p)
    gm = 1e-3; c1 = gm / (2 * math.pi * q['GBW']); r1 = 10 ** (130 / 20) / gm
    c2 = 1 / (2 * math.pi * 1e3 * q['FP2']); imax = q['SR'] * c1
    acbrk = 1 if mode == 'loop' else 0
    if mode == 'step':
        vdac = f"PULSE({q['VDAC0']} {q['VDAC']} 2m 1u 1u 1 2)"
    else:
        vdac = f"DC {q['VDAC']}"
    rail = f"DC {q['VRAIL']}"
    if mode == 'ripple':
        rail = f"SIN({q['VRAIL']} {q['RIPPLE']/2} {q['FRIPPLE']})"
    if mode == 'railup':
        # The step-down is enabled at 0.3 s and soft-starts in 1.3 ms. The DAC asks for its current DACAT
        # seconds after that; a negative DACAT is "already asking while the supply was down", for long
        # enough to wind the loop right up, which is what the firmware must not do.
        rail = f"PWL(0 0 0.3 0 0.3013 {q['VRAIL']})"
        vdac = f"PULSE(0 {q['VDAC']} {0.3 + q.get('DACAT', 0)} 1u 1u 2 4)"
    cl = f"Cl hp cl1 {q['CL']}\nRcl cl1 d {q['RCL']}" if q['CL'] > 0 else '* no capacitor across the heater terminals'
    lines = f"""* carrier rev G: heater current loop ({mode})
V33 v33 0 3.3
Vrail rail 0 {rail}
Rshunt rail hp {q['RSHUNT']}
Lh hp h1 {q['LH']}
Rh h1 d {q['RHEAT'] + q['RLEAD']}
{cl}
M1 d g s PASS
.model PASS VDMOS (Vto={q['VTO']} Kp={q['KP']} Cgs={q['CGS']} Cgdmax={q['CGDMAX']} Cgdmin={q['CGDMIN']} a=0.5 Rd=8m Rs=4m Rg=2 Lambda=0.03 Cjo=150p Is=1e-11 Rb=20m)
Rs s 0 {q['RS']}
Rpd g 0 100k
Rg out g {q['RG']}
Rf s inn {q['RF']}
Cf out inn {q['CF']}
Rb v33 inn {q['RB']}
Vdac dac 0 {vdac} AC {0 if mode == 'loop' else 1}
Rt dac set {q['RT']}
Rbot set 0 {q['RBOT']}
Cset set 0 {q['CSET']}
* op-amp: set = +input, inn = -input, out = output
B1 0 n1 I = {imax} * tanh({gm} * (V(set) - V(inn)) / {imax})
R1 n1 0 {r1}
C1 n1 0 {c1}
D1 n1 hi DCL
D2 lo n1 DCL
Vhi hi 0 3.5
Vlo lo 0 -0.2
.model DCL D (Is=1e-12 N=0.5)
E2 n2a 0 n1 0 1
R2 n2a n2 1k
C2 n2 0 {c2}
E3 x 0 n2 0 1
Vbrk x y DC 0 AC {acbrk}
Bo o1 0 V = min(max(V(y), 0.03), 3.27)
Ro o1 out {q['ZO']}
"""
    if mode == 'loop':
        ctl = """.control
set noaskquit
op
print v(s) v(g) v(d) v(out)
ac dec 60 1 20meg
let T = -v(x)/v(y)
let tdb = db(T)
let tph = 180/PI*cph(T)
meas ac fc when tdb=0 fall=1
meas ac pm find tph when tdb=0 fall=1
meas ac gmf when tph=-180 cross=1
meas ac gmdb find tdb when tph=-180 cross=1
quit
.endc
"""
    elif mode == 'step':
        ctl = """.control
set noaskquit
tran 2u 40m 0 4u
let ih = v(s)/%g
meas tran i0 avg ih from=1m to=1.9m
meas tran ifin avg ih from=36m to=40m
meas tran ipk max ih from=2m to=40m
meas tran imin min i from=4m to=12m
meas tran t10 when i=%s rise=1
meas tran t90 when i=%s rise=1
quit
.endc
""" % (q['RS'], "'i0+0.1*(ifin-i0)'", "'i0+0.9*(ifin-i0)'")
        # ngspice can't use measured values inside a later meas expression: do rise time in python instead
        ctl = """.control
set noaskquit
tran 2u 40m 0 4u
let ih = v(s)/%g
meas tran i0 avg ih from=1m to=1.9m
meas tran ifin avg ih from=36m to=40m
meas tran ipk max ih from=2m to=40m
wrdata %s ih
quit
.endc
""" % (q['RS'], '{WR}')
    elif mode == 'ripple':
        ctl = """.control
set noaskquit
tran 20n 3m 2.9m 20n
let ih = v(s)/%g
meas tran ipp pp ih from=2.9m to=3m
meas tran iavg avg ih from=2.9m to=3m
quit
.endc
""" % q['RS']
    elif mode == 'railup':
        ctl = """.control
set noaskquit
tran 5u 380m 0 10u
let ih = v(s)/%g
meas tran ifin avg ih from=370m to=380m
meas tran ipk max ih from=0 to=380m
meas tran tover trig ih val=0.86 rise=1 targ ih val=0.86 fall=1
quit
.endc
""" % q['RS']
    else:
        ctl = """.control
set noaskquit
op
let ih = v(s)/%g
let pfet = (v(d)-v(s))*ih
print ih v(g) v(d) v(s) v(out) pfet
quit
.endc
""" % q['RS']
    return lines + ctl + ".end\n"

def run(p=None, mode='loop'):
    p = p or {}
    with tempfile.TemporaryDirectory() as d:
        wr = os.path.join(d, 'i.txt')
        cir = os.path.join(d, 'c.cir')
        open(cir, 'w').write(netlist(p, mode).replace('{WR}', wr))
        out = subprocess.run(['ngspice', '-b', cir], capture_output=True, text=True, timeout=120)
        text = out.stdout + out.stderr
        res = {}
        for m in re.finditer(r'^\s*(?:[a-z0-9]+\.)?([a-z][a-z0-9_()]*)\s*=\s*([-+0-9.eE]+)', text, re.M):
            res[m.group(1)] = float(m.group(2))
        if mode == 'step' and os.path.exists(wr):
            rows = [tuple(map(float, l.split()[:2])) for l in open(wr) if l.strip()]
            i0, ifin = res.get('i0'), res.get('ifin')
            if i0 is not None and ifin is not None and abs(ifin - i0) > 1e-6:
                lo, hi = i0 + 0.1 * (ifin - i0), i0 + 0.9 * (ifin - i0)
                t10 = next((t for t, v in rows if t > 2e-3 and v >= lo), None)
                t90 = next((t for t, v in rows if t > 2e-3 and v >= hi), None)
                res['rise'] = (t90 - t10) if t10 and t90 else float('nan')
                res['over'] = (res['ipk'] - ifin) / (ifin - i0)
                # last time it is more than 2 % of the step from where it ends up
                band = 0.02 * abs(ifin - i0)
                late = [t for t, v in rows if t > 2e-3 and abs(v - ifin) > band]
                res['settle'] = (late[-1] - 2e-3) if late else 0.0
        if mode == 'loop' and 'pm' in res: res['pm'] = 180 + res['pm']          # the phase left before the loop would sing
        res['_text'] = text
        return res

if __name__ == '__main__':
    for mode in ('dc', 'loop', 'step'):
        r = run({}, mode); t = r.pop('_text')
        print(mode, {k: (round(v, 6) if abs(v) < 1e3 else v) for k, v in r.items()})
        if not r: print(t[-1500:])
