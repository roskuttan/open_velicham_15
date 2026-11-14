"""Mains input stage: fuse, X2 + bleed, bridge, C1 - L1 - C2/C3, constant-power flyback load.

SPICE (ngspice) for: bulk ripple / valley, RMS currents (C1, C2/C3, L1, line), inrush at the crest,
plus the 1 kV differential surge (combination-wave generator + MOV model) in surge.py.
L1 is modelled as a soft-saturating drum (flux integrator), because its rated current (0.19 A rms /
~0.25 A sat for the named Fastron part) is far below inrush and surge currents.
"""
import numpy as np

import common as cm

D, A, DS = cm.D, cm.A, cm.DS
_trapz = getattr(np, "trapezoid", None) or getattr(np, "trapz")

ETA = 0.84            # flyback efficiency assumed for the input-power load (SPICE gives ~0.89 w/o core loss)

MODELS = """
.model DS1M D(IS=5e-9 N=1.9 RS=0.04 TT=2u CJO=12p VJ=0.7 M=0.4 BV=1000 IBV=5u)
.subckt LSAT a b
* soft-saturating drum inductor: L0 below ISAT, KLO*L0 incremental above it; V(phi) = 1000*flux
Gphi 0 phi a c 1
Cphi phi 0 1m
Rphi phi 0 1e9
Bl a c I = (V(phi)*1e-3)/{L0} + ((V(phi)*1e-3) - {PS}*tanh((V(phi)*1e-3)/{PS}))*(1/({KLO}*{L0}) - 1/{L0})
Rdc c b {RDC}
Cp a b {CPAR}
.ends
"""


def l1_params(sat=True):
    """sat: True -> assumed drum saturation (A['l1_lsat_frac']), False -> linear, float -> residual L ratio."""
    klo = A["l1_lsat_frac"] if sat is True else (0.999 if sat is False else float(sat))
    return dict(L0=D["L1"], PS=D["L1"] * A["l1_isat"], KLO=klo,
                RDC=A["l1_rdc"], CPAR=A["l1_cpar"])


def front_end(vpk, phase_deg=0.0, rline=A["r_line"], lline=A["l_line"], esr_scale=1.0, sat=True,
              mov=False, ic_bus=None, cwg="", rser=0.0, c1=None):
    lp = l1_params(sat)
    sub = MODELS
    for k, v in lp.items():
        sub = sub.replace("{%s}" % k, "%g" % v)
    ic1 = "" if ic_bus is None else " IC=%g" % ic_bus
    movtxt = ""
    if mov:
        mv = DS["mov"]
        vv = mv["vv_nom"] * (1 + mv["vv_tol"])                 # upper-tolerance part (worst clamp)
        alpha = np.log(mv["ic"] / 1e-3) / np.log(mv["vc"] / vv)
        movtxt = (f"Vmovs aclf mv1 0\nBmov mv1 mv2 I = 1e-3*((abs(V(mv1,mv2))/{vv:.1f})^{alpha:.2f})*"
                  f"(V(mv1,mv2) > 0 ? 1 : -1)\nRmovb mv2 0 0.7\nCmov aclf 0 0.3n\n")
    return f"""* input stage
{sub}
Vac acs 0 SIN(0 {vpk} 50 0 0 {phase_deg})
Rline acs l1n {rline}
Lline l1n fz {lline}
Vfuse fz aclf0 0
Rfuse aclf0 aclf {DS['fuse392_2a']['r_cold']}
{cwg}
{movtxt}
CX1 aclf cxa {D['CX1']}
Rcx cxa cxb {A['cx1_esr']}
Lcx cxb 0 {A['cx1_esl']}
R1 aclf xb {D['R1']}
R2 xb 0 {D['R2']}
* neutral = node 0 here; bridge output floats on P_GND (pgnd)
Rser aclf acb {max(rser, 1e-4)}
D1 acb busin DS1M
D2 0 busin DS1M
D3 pgnd acb DS1M
D4 pgnd 0 DS1M
Vd1s busin bi 0
Vc1s bi c1a 0
C1 c1a c1b {c1 or D['C1']}{ic1}
Rc1 c1b pgnd {A['esr_c1'] * esr_scale}
XL1 bi l1o LSAT
Vl1s l1o pbus 0
Vc23s pbus c2a 0
C23 c2a c2b {cm.C_BULK}{ic1}
Rc23 c2b pgnd {A['esr_c23'] / 2 * esr_scale}
Ruv pbus pgnd {cm.R_UV}
Rpg pgnd 0 10Meg
"""


def _rms(t, y):
    return float(np.sqrt(_trapz(y * y, t) / (t[-1] - t[0])))


def _mean(t, y):
    return float(_trapz(y, t) / (t[-1] - t[0]))


def harmonics(t, il, vin, p_line):
    """Line-current harmonics over an integer number of cycles vs IEC 61000-3-2 Class C (<= 25 W) options."""
    tu = np.linspace(t[0], t[-1], 4000, endpoint=False)
    iu = np.interp(tu, t, il)
    ncyc = int(round((t[-1] - t[0]) * 50))
    X = np.fft.rfft(iu) / len(iu) * 2 / np.sqrt(2)          # rms per bin
    h = {n: float(abs(X[n * ncyc])) for n in range(1, 40, 2)}
    lim_d = {3: 3.4e-3, 5: 1.9e-3, 7: 1.0e-3, 9: 0.5e-3, 11: 0.35e-3}
    lim_a = {n: (lim_d[n] if n in lim_d else 3.85e-3 / n) * p_line for n in range(3, 40, 2)}
    worst = max(range(3, 40, 2), key=lambda n: h[n] / lim_a[n])
    thd = float(np.sqrt(sum(h[n] ** 2 for n in range(3, 40, 2))) / h[1])
    return dict(h=h, lim_classD_perW=lim_a, worst_n=worst, worst_ratio=h[worst] / lim_a[worst],
                h3_pct=100 * h[3] / h[1], h5_pct=100 * h[5] / h[1], thd_pct=100 * thd)


def steady(vac, pin, tstop=0.30, twin=0.04, tag=""):
    spice = cm.spice_init()
    vpk = vac * 2 ** 0.5
    net = front_end(vpk, ic_bus=vpk - 3) + f"""
Bload pbus pgnd I = {pin}/max(V(pbus,pgnd), 40)
.tran 2u {tstop} {tstop - twin} 20u uic
"""
    vec = ["v(pbus,pgnd)", "v(busin,pgnd)", "i(vfuse)", "i(vc1s)", "i(vc23s)", "i(vl1s)", "v(aclf)"]
    d = spice.run(net, vec)
    t = d["x"]
    vb = d["v(pbus,pgnd)"]
    il = d["i(vfuse)"]
    vin = d["v(aclf)"]
    p_real = _mean(t, vin * il)
    s_app = _rms(t, vin) * _rms(t, il)
    r = dict(vac=vac, pin=pin, vbus_min=float(vb.min()), vbus_max=float(vb.max()), vbus_mean=_mean(t, vb),
             vc1_max=float(d["v(busin,pgnd)"].max()), vc1_min=float(d["v(busin,pgnd)"].min()),
             iline_rms=_rms(t, il), iline_pk=float(np.abs(il).max()), pf=p_real / s_app,
             ic1_rms=_rms(t, d["i(vc1s)"]), ic23_rms=_rms(t, d["i(vc23s)"]), il1_rms=_rms(t, d["i(vl1s)"]),
             il1_pk=float(np.abs(d["i(vl1s)"]).max()), p_line=p_real)
    # bridge diode: each pair conducts on alternate half cycles
    r["idiode_avg"] = _mean(t, np.abs(il)) / 2
    r["harm"] = harmonics(t, il, vin, p_real)
    np.savez_compressed(cm.os.path.join(cm.OUT, "input_%d%s.npz" % (vac, tag)), t=t, vbus=vb, vc1=d["v(busin,pgnd)"],
                        iline=il, ic1=d["i(vc1s)"], ic23=d["i(vc23s)"], il1=d["i(vl1s)"], vin=vin)
    return r


def inrush(vac, rline, lline, esr_scale, sat=True, tag="", rser=0.0, c1=None):
    spice = cm.spice_init()
    vpk = vac * 2 ** 0.5
    pin = A["pout_full"] / ETA
    # switch-on at the 90 deg crest, all caps discharged; the flyback starts above ~100 V (UV) -> load
    net = front_end(vpk, phase_deg=90.0, rline=rline, lline=lline, esr_scale=esr_scale, sat=sat, ic_bus=0.0,
                    rser=rser, c1=c1) + f"""
Bload pbus pgnd I = {pin}/max(V(pbus,pgnd), 40)*0.5*(1+tanh((V(pbus,pgnd)-110)/5))
.tran 0.2u 40m 0 0.5u uic
"""
    vec = ["i(vfuse)", "i(vl1s)", "v(pbus,pgnd)", "v(busin,pgnd)", "i(vd1s)"]
    d = spice.run(net, vec)
    t = d["x"]
    il = d["i(vfuse)"]
    w = t < 0.01
    r = dict(vac=vac, rline=rline, lline=lline, esr_scale=esr_scale, sat=sat, rser=rser, c1=c1 or D["C1"], tag=tag,
             ipk=float(np.abs(il).max()), i2t=float(_trapz(il[w] ** 2, t[w])),
             il1_pk=float(np.abs(d["i(vl1s)"]).max()), i2t_l1=float(_trapz(d["i(vl1s)"][w] ** 2, t[w])),
             vbus_pk=float(d["v(pbus,pgnd)"].max()), vc1_pk=float(d["v(busin,pgnd)"].max()),
             i2t_diode=float(_trapz(d["i(vd1s)"][w] ** 2, t[w])))
    if tag:
        np.savez_compressed(cm.os.path.join(cm.OUT, "inrush_%s.npz" % tag), t=t, iline=il, il1=d["i(vl1s)"],
                            vbus=d["v(pbus,pgnd)"], vc1=d["v(busin,pgnd)"])
    return r


def x2_bleed():
    tau = D["CX1"] * (D["R1"] + D["R2"])
    v0 = 265 * 2 ** 0.5
    v1 = v0 * np.exp(-1.0 / tau)
    return dict(tau=tau, v0=v0, v_1s=float(v1), limit=34.0)


if __name__ == "__main__":
    import json
    res = dict(steady=[], inrush=[])
    for vac in (180, 230, 265):
        for frac, eta in ((1.0, ETA), (0.5, 0.82)):
            pin = A["pout_full"] * frac / eta
            r = steady(vac, pin, tag="" if frac == 1.0 else "_half")
            r["load"] = frac
            res["steady"].append(r)
            print(json.dumps(r))
    for vac, rl, ll, es, sat, tag, rs, c1 in ((265, 0.1, 5e-6, 0.6, True, "265_stiff", 0, None),
                                      (265, A["r_line"], A["l_line"], 1.0, True, "265_typ", 0, None),
                                      (230, A["r_line"], A["l_line"], 1.0, True, "230_typ", 0, None),
                                      (265, 0.1, 5e-6, 0.6, 0.3, "265_stiff_klo0p3", 0, None),
                                      (265, 0.1, 5e-6, 0.6, 0.5, "265_stiff_klo0p5", 0, None),
                                      (265, 0.4, 0.8e-3, 1.0, True, "265_weakgrid", 0, None),
                                      (265, 0.1, 5e-6, 0.6, False, "265_stiff_nosat", 0, None),
                                      # proposed fix: 10 ohm fusible resistor + C1 10 uF
                                      (265, 0.4, 0.8e-3, 1.0, True, "265_weakgrid_fix", 10.0, 10e-6),
                                      (265, 0.1, 5e-6, 0.6, False, "265_stiff_nosat_fix", 10.0, 10e-6)):
        r = inrush(vac, rl, ll, es, sat, tag, rs, c1)
        res["inrush"].append(r)
        print(json.dumps(r))
    res["x2"] = x2_bleed()
    # proposed fix in steady state: 10 ohm series resistor loss and bus valley at 180 VAC
    spice = cm.spice_init()
    vpk = 180 * 2 ** 0.5
    pin = A["pout_full"] / ETA
    net = front_end(vpk, ic_bus=vpk - 3, rser=10.0, c1=10e-6) + f"""
Bload pbus pgnd I = {pin}/max(V(pbus,pgnd), 40)
.tran 2u 0.3 0.26 20u uic
"""
    d = spice.run(net, ["v(pbus,pgnd)", "i(vfuse)"])
    res["fix_180"] = dict(vbus_min=float(d["v(pbus,pgnd)"].min()), iline_rms=_rms(d["x"], d["i(vfuse)"]),
                          p_rser=_rms(d["x"], d["i(vfuse)"]) ** 2 * 10.0)
    print(res["fix_180"])
    cm.save_json("input_stage.json", res)
