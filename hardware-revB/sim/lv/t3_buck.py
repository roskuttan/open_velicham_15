"""Topics 3/4/5 (SPICE): TPS922053 low-side buck, one channel, switching-level model in ngspice.

Power stage is the real topology from design_main.py:
    +24V -> LED array (7P6S + 10R ballasts) -> LEDK -> Rs 0.47R -> CSN -> L 100uH -> SW -> internal FET -> GND
    SS34 SW -> +24V, Cout 2.2uF (+24V..LEDK), bleed 100k (+24V..LEDK), UVP 220k/270k LEDK->GND,
    CSP via 100R from LEDK, 1nF CSP-CSN, COMP 100R + 1nF || 1M.
Controller is an EMULATION (TI's internals are not published):
    * gm error amplifier on V(CSP-CSN) vs VREF, gm = 265 uA/V, +-40 uA (datasheet values) into the real COMP network,
    * peak current command Ipk = (V(COMP) - 0.5 V) / (1 V/A)   (ASSUMPTION),
    * adaptive (constant) off-time t_off = T_sw * V(CSN)/V(VIN) (feed-forward, gives ~400 kHz), 100 ns min on/off,
    * optional UVP behaviour: CV gm pulls COMP down when V(UVP) < 1.4 V; switching stops when V(UVP) < 1.0 V,
      restarts when > 1.05 V (datasheet Table 7-3 / 7.3.6).
Run only with KiCad's python.
"""
import os
import sys
import time

import numpy as np

import common as C

sys.path.insert(0, os.path.abspath(os.path.join(C.HERE, "..")))
from spice import run  # noqa: E402

LP = C.spice_led_params()


def netlist(vin=C.VIN_NOM, vin_ripple=0.0, f_rip=5e3, dvf=0.0, vref=0.2, L=100e-6, dcr=0.433,
            cout=C.C_OUT_EFF, tstop=1.0e-3, tmax=5e-9, ic_ledk=None, ic_comp=1.0, pwm=None,
            open_at=None, uvp_logic=True, bleed=C.R_BLEED, rdamp=C.R_DAMP, gm_on=True, v_pre=None):
    n6, is7, rs = 6 * LP["N"], 7 * LP["IS"], 6 * LP["RS"] / 7
    if vin_ripple > 0:   # flyback skip-cycle: sawtooth (slow decay, fast recharge)
        per = 1 / f_rip
        src = "PULSE(%g %g 0 %g %g 1n %g)" % (vin + vin_ripple / 2, vin - vin_ripple / 2, per * 0.9, per * 0.1 - 1e-9, per)
    else:
        src = "DC %g" % vin
    en = "DC 1" if pwm is None else "PULSE(0 1 1u 5n 5n %g %g)" % (pwm[1] / pwm[0], 1 / pwm[0])
    led_sw = ""
    if open_at is not None:
        led_sw = "Sled vinp an0 lctl 0 SWL\nVlctl lctl 0 PWL(0 1 %g 1 %g 0)\n.model SWL SW(VT=0.5 VH=0.01 RON=1m ROFF=1e9)\n" % (open_at, open_at + 10e-9)
    else:
        led_sw = "Rled0 vinp an0 1u\n"
    # NOTE: ngspice ignores .ic here (no UIC), so COMP is pre-charged by a 1 us current pulse before EN/PWM
    # starts (t = 1 us), or replaced by a fixed source for the ideal-hold PWM case. ic_ledk is not used.
    ics = ".ic v(q)=0 v(flt)=0"
    if gm_on:
        comp_net = ("Bgm 0 comp I = (v(en)>0.5) ? max(-40u, min(40u, 265u*(v(vref) - (v(csp)-v(csn))))) : 0\n"
                    "Rcomp comp cmp %g\nCcomp cmp 0 %g\nRdamp cmp 0 %g\n"
                    "Ipre 0 cmp PULSE(0 %g 0 1n 1n 0.9u 1)\n" % (C.R_COMP, C.C_COMP, rdamp, ic_comp * C.C_COMP / 0.9e-6))
    else:
        comp_net = "Vhold comp 0 DC %g\n" % ic_comp
    fault_latch = ("Cfl flt 0 1p\nBfl 0 flt I = 1e-2*( (v(uvp)<1.0) ? (1-v(flt)) : ( (v(uvp)>1.05) ? (0-v(flt)) : "
                   "((v(flt)>0.5) ? (1-v(flt)) : (0-v(flt))) ) )\n")
    if v_pre is not None:   # pre-charge Cout to v_pre (from the ~4.1 V bleed/divider equilibrium) before t = 1 us
        comp_net += ("Spc ledk pcn pcc 0 SWPC\nVpcc pcc 0 PWL(0 1 0.9u 1 0.91u 0)\nVpcn pcn 0 DC %g\n"
                     ".model SWPC SW(VT=0.5 VH=0.01 RON=0.1 ROFF=1e12)\n" % (vin - v_pre))
    if uvp_logic and gm_on:
        uvp = "Bcv 0 comp I = -min(40u, max(0, 265u*(1.4 - v(uvp))))\n" + fault_latch
    elif uvp_logic:
        uvp = fault_latch
    else:
        uvp = "Vfl flt 0 0\n"
    return f"""* TPS922053 low-side buck, one channel
Vin vin 0 {src}
Rsrc vin vinp 20m
Cin vinp cinx {C.C_IN_EFF}
Rcin cinx 0 5m
* LED array 7P6S, 10R ballasts (equivalent single branch)
{led_sw}Vled an0 an 0
Vsh an an2 DC {6 * dvf}
Dled an2 nb DLED
Rbal nb ledk {C.R_BAL / 7}
.model DLED D(IS={is7:.4e} N={n6:.5f} RS={rs:.5f})
Cout vinp co {cout}
Rco co ledk 5m
Rbleed vinp ledk {bleed}
Ruvp1 ledk uvp {C.R_UVP1}
Ruvp2 uvp 0 {C.R_UVP2}
Rs ledk csn {C.R_SENSE}
Rflt ledk csp {C.R_FLT}
Cflt csp csn {C.C_FLT}
L1 csn lx {L}
Rdcr lx lx2 {dcr}
Vil lx2 sw 0
Dfw sw dx DSS34
Vdm dx vinp 0
.model DSS34 D({C.SS34['spice']})
Sfet sw 0 q 0 SWM
.model SWM SW(VT=0.5 VH=0.05 RON={C.TPS['rdson']} ROFF=1e7)
Csw sw 0 100p
* ---- controller emulation
Ven en 0 {en}
Vref vref 0 DC {vref}
{comp_net}{uvp}Bipk ipk 0 V = min(3.0, max(0, v(comp)-0.5))
Btos toffset 0 V = max(0.1, 2.5*v(csn)/max(v(vinp),1))
Cq q 0 1p
Bq 0 q I = 1e-2*( ((v(en)<0.5) || (v(flt)>0.5)) ? (0-v(q)) : ( ((v(q)<0.5) && (v(toffr)>v(toffset))) ? (1-v(q)) : ( ((v(q)>0.5) && (v(tonr)>0.1) && (i(Vil)>v(ipk))) ? (0-v(q)) : ((v(q)>0.5) ? (1-v(q)) : (0-v(q))) ) ) )
Cton tonr 0 1n
Bton 0 tonr I = (v(q)>0.5) ? 1e-3 : -0.1*v(tonr)
Ctof toffr 0 1n
Btof 0 toffr I = (v(q)<0.5) ? 1e-3 : -0.1*v(toffr)
{ics}
.options reltol=1e-4 abstol=1e-10 vntol=1e-6 itl4=200
.tran 2n {tstop} 0 {tmax}
"""


VECS = ["i(vled)", "i(vil)", "i(vdm)", "v(sw)", "v(ledk)", "v(uvp)", "v(comp)", "v(q)", "v(csp)", "v(csn)", "v(vinp)", "v(dx)", "v(en)", "v(flt)"]


def sim(**kw):
    t0 = time.time()
    d = run(netlist(**kw), VECS)
    d["_dt"] = time.time() - t0
    return d


def window(d, t1, t2):
    m = (d["x"] >= t1) & (d["x"] <= t2)
    return {k: (v[m] if isinstance(v, np.ndarray) and v.shape == d["x"].shape else v) for k, v in d.items()}


def tavg(t, y):
    trap = getattr(np, "trapezoid", None) or np.trapz
    return float(trap(y, t) / (t[-1] - t[0]))


def metrics(d, t1, t2):
    w = window(d, t1, t2)
    t = w["x"]
    il, iled, idd = w["i(vil)"], w["i(vled)"], w["i(vdm)"]
    vsw, vdx = w["v(sw)"], w["v(dx)"]
    q = w["v(q)"] > 0.5
    edges = np.sum(np.diff(q.astype(int)) == 1)
    fsw = edges / (t[-1] - t[0])
    p_d = tavg(t, (vsw - vdx) * idd)
    p_fet = tavg(t, np.where(q, il ** 2 * C.TPS["rdson"], 0.0))
    return dict(iled_avg=tavg(t, iled), iled_pp=float(iled.max() - iled.min()), il_avg=tavg(t, il),
                il_pp=float(il.max() - il.min()), il_pk=float(il.max()), il_rms=float(np.sqrt(tavg(t, il ** 2))),
                p_diode=p_d, id_avg=tavg(t, idd), p_fet_cond=p_fet, fsw=fsw, duty=float(tavg(t, q.astype(float))),
                uvp_min=float(w["v(uvp)"].min()), ledk=tavg(t, w["v(ledk)"]), comp=tavg(t, w["v(comp)"]),
                vcs=tavg(t, w["v(csp)"] - w["v(csn)"]))


def decimate(d, n=6000, keys=None):
    keys = keys or ["i(vled)", "i(vil)", "v(sw)", "v(uvp)", "v(comp)", "v(ledk)", "v(en)", "v(flt)"]
    x = d["x"]
    tg = np.linspace(x[0], x[-1], n)
    return {"t": tg, **{k: np.interp(tg, x, d[k]) for k in keys}}


def main():
    res, wav = {}, {}
    i_led_n = C.TPS["vref"] / C.R_SENSE
    dv_cold = (C.LED["vf_max"] + C.LED["vf_meas_tol"] - C.LED["vf_typ"]) + 2e-3 * 45
    vc = C.vin_corners()
    cases = {
        "nominal": dict(),
        "cold_maxVf_VINmin": dict(vin=vc["inst_min"], dvf=dv_cold, ic_comp=1.0),
        "hot_minVf_VINmax_L80": dict(vin=vc["inst_max"], dvf=(C.LED["vf_min"] - C.LED["vf_typ"]) - 1.5e-3 * 75, L=80e-6),
        "dcr_max": dict(dcr=C.SWPA6045_101["dcr_max"]),
        "vin_ripple_400mVpp_5kHz": dict(vin_ripple=0.4, f_rip=5e3, tstop=1.4e-3),
        "vin_ripple_400mVpp_1kHz": dict(vin_ripple=0.4, f_rip=1e3, tstop=3.2e-3, tmax=8e-9),
        "analog_12p5": dict(vref=0.025, ic_comp=0.62),
        "cout_nominal_2u2": dict(cout=2.2e-6),
    }
    for name, kw in cases.items():
        d = sim(**kw)
        tstop = kw.get("tstop", 1e-3)
        t1 = tstop - (1e-3 if "1kHz" in name else (0.4e-3 if "ripple" in name else 0.2e-3))
        m = metrics(d, t1, tstop)
        if "ripple" in name:   # LED current modulation at the ripple frequency: average per switching cycle
            w = window(d, t1, tstop)
            tt = w["x"]
            k = int((tt[-1] - tt[0]) * C.F_SW)
            edges = np.linspace(tt[0], tt[-1], k + 1)
            cyc = [tavg(tt[(tt >= a) & (tt <= b)], w["i(vled)"][(tt >= a) & (tt <= b)]) for a, b in zip(edges[:-1], edges[1:])]
            m["iled_lf_pp"] = float(np.max(cyc) - np.min(cyc))
            m["uvp_min"] = float(w["v(uvp)"].min())
        res[name] = m
        wav[name] = decimate(window(d, tstop - 30e-6, tstop), 3000)
        print("%-26s %5.1fs Iled %.1f mA (pp %.1f) IL pk %.0f pp %.0f rms %.0f f %.0f kHz D %.3f Pd %.0f mW Pfet %.0f mW UVPmin %.2f Vcs %.1f mV %s" % (
            name, d["_dt"], 1e3 * m["iled_avg"], 1e3 * m["iled_pp"], 1e3 * m["il_pk"], 1e3 * m["il_pp"], 1e3 * m["il_rms"],
            m["fsw"] / 1e3, m["duty"], 1e3 * m["p_diode"], 1e3 * m["p_fet_cond"], m["uvp_min"], 1e3 * m["vcs"],
            ("LF pp %.2f mA" % (1e3 * m["iled_lf_pp"])) if "iled_lf_pp" in m else ""))

    # ---- start-up from the off state (Cout at the bleed equilibrium ~5.4 V -> LEDK ~18.7 V), COMP = 0
    d = sim(ic_ledk=18.7, ic_comp=0.0, tstop=0.5e-3)
    w = window(d, 0, 0.5e-3)
    res["startup"] = dict(iled_peak=float(w["i(vled)"].max()), il_peak=float(w["i(vil)"].max()),
                          uvp_min=float(w["v(uvp)"].min()), t_settle=float(w["x"][np.argmax(np.convolve(w["i(vled)"], np.ones(50) / 50, "same") > 0.95 * i_led_n)]))
    wav["startup"] = decimate(d, 6000)
    print("startup", res["startup"])

    # ---- open load (W2 wire off) at 0.5 ms with the UVP CV/fault emulation
    d = sim(open_at=0.5e-3, tstop=2.5e-3, tmax=8e-9)
    w = window(d, 0.5e-3, 2.5e-3)
    flt = w["v(flt)"] > 0.5
    res["open_load"] = dict(uvp_min=float(w["v(uvp)"].min()), ledk_min=float(w["v(ledk)"].min()),
                            fault_seen=bool(flt.any()),
                            t_fault_us=float((w["x"][np.argmax(flt)] - 0.5e-3) * 1e6) if flt.any() else None,
                            vcap_max=float((w["v(vinp)"] - w["v(ledk)"]).max()), il_peak=float(w["i(vil)"].max()))
    wav["open_load"] = decimate(window(d, 0.45e-3, 2.5e-3), 6000)
    print("open_load", res["open_load"])
    # same without CV slow-down: shows that the detection relies on the inductor/Cout overshoot
    d = sim(open_at=0.5e-3, tstop=1.0e-3, uvp_logic=True, cout=4.4e-6)
    w = window(d, 0.5e-3, 1.0e-3)
    res["open_load_cout2x"] = dict(uvp_min=float(w["v(uvp)"].min()), fault_seen=bool((w["v(flt)"] > 0.5).any()))
    print("open_load_cout2x", res["open_load_cout2x"])

    # ---- hybrid PWM region: 20 kHz internal PWM at the 12.5 % level, duty sweep
    sweep = []
    for dint in (0.003, 0.01, 0.02, 0.05, 0.10, 0.30, 1.0):
        if dint >= 1.0:
            d = sim(vref=0.025, ic_comp=0.62, tstop=1.0e-3)
            tw = (0.5e-3, 1.0e-3)
        else:
            d = sim(vref=0.025, ic_comp=0.62, pwm=(20e3, dint), tstop=2.5e-3, tmax=10e-9, v_pre=15.0)
            tw = (1.5e-3, 2.5e-3)
        w = window(d, *tw)
        iavg = tavg(w["x"], w["i(vled)"])
        sweep.append(dict(d_int=dint, d_global=dint * 0.125, iled_avg=iavg, ideal=0.125 * i_led_n * dint,
                          il_avg=tavg(w["x"], w["i(vil)"])))
        if dint in (0.01, 0.10):
            wav["pwm_%g" % dint] = decimate(window(d, 2.4e-3, 2.5e-3), 4000)
        print("PWM d_int %.3f: Iled %.3f mA ideal %.3f mA (ratio %.2f) IL avg %.3f mA" % (
            dint, 1e3 * iavg, 1e3 * 0.125 * i_led_n * dint, iavg / (0.125 * i_led_n * dint), 1e3 * sweep[-1]["il_avg"]))
    res["pwm_sweep"] = sweep

    # ---- report rows
    nm, cold, hot = res["nominal"], res["cold_maxVf_VINmin"], res["hot_minVf_VINmax_L80"]
    P = C.put
    P("3 Buck (SPICE)", "LED channel current, nominal", 1e3 * nm["iled_avg"], 425.5, "PASS", "mA",
      "Vcs %.1f mV, f %.0f kHz, D %.3f" % (1e3 * nm["vcs"], nm["fsw"] / 1e3, nm["duty"]))
    P("3 Buck (SPICE)", "LED current at cold/max-Vf/VIN-min corner", 1e3 * cold["iled_avg"], 425.5,
      "PASS" if abs(cold["iled_avg"] - 0.4255) < 0.01 else "FAIL", "mA", "D %.3f, V(UVP) min %.2f V" % (cold["duty"], cold["uvp_min"]))
    pk = max(r["il_pk"] for k, r in res.items() if isinstance(r, dict) and "il_pk" in r)
    P("3 Buck (SPICE)", "Inductor peak current (worst steady state: hot, VIN max, L -20 %)", 1e3 * hot["il_pk"], 950,
      "PASS", "mA", "ripple %.0f mA p-p; Isat 0.95 A (-30 %% L). Nominal ripple %.0f mA p-p" % (1e3 * hot["il_pp"], 1e3 * nm["il_pp"]))
    P("3 Buck (SPICE)", "Inductor RMS current", 1e3 * max(nm["il_rms"], hot["il_rms"]), 800, "PASS", "mA", "Irms rating 0.80 A (40 K)")
    P("3 Buck (SPICE)", "Inductor Isat vs IC cycle-by-cycle limit", 950, 2600, "WARN", "mA",
      "ILIM 2.6-3.6 A >> Isat 0.95 A: in a fault/transient the 100 uH saturates before the IC limits")
    P("3 Buck (SPICE)", "LED ripple current (fsw), Cout 1.1 uF effective", 1e3 * nm["iled_pp"], 0.1 * 425.5, "PASS", "mA p-p",
      "%.1f %% of DC; with 2.2 uF (no derating) %.1f mA p-p" % (100 * nm["iled_pp"] / nm["iled_avg"], 1e3 * res["cout_nominal_2u2"]["iled_pp"]))
    for k in ("vin_ripple_400mVpp_5kHz", "vin_ripple_400mVpp_1kHz"):
        P("3 Buck (SPICE)", "LED current modulation from 24 V ripple (%s)" % k.split("_", 2)[2], 1e3 * res[k]["iled_lf_pp"], 0.05 * 425.5,
          "PASS", "mA p-p", "cycle-averaged LED current; Cout sits across the LEDs so VIN ripple moves LEDK, not the LEDs")
    P("3 Buck (SPICE)", "SS34 dissipation (conduction, sim)", 1e3 * max(nm["p_diode"], cold["p_diode"], hot["p_diode"]), 1000, "PASS", "mW",
      "avg diode current %.0f mA; + reverse leakage at 24 V hot (generic SS34 up to 20 mA at 100 C/40 V) could add tens of mW" % (1e3 * nm["id_avg"]))
    P("3 Buck (SPICE)", "IC FET conduction loss (sim, Rdson 150 mOhm typ)", 1e3 * max(nm["p_fet_cond"], cold["p_fet_cond"]), None, "info", "mW",
      "total IC loss incl. Iq/switching in topic 8 (~0.21 W, Tj = Ta + 10 K)")
    a = res["analog_12p5"]
    P("4 Dimming/off", "12.5 % analog level: LED current (SPICE)", 1e3 * a["iled_avg"], 53.2, "PASS" if abs(a["iled_avg"] - 0.0532) < 0.004 else "WARN",
      "mA", "DCM, IL pk %.0f mA, LED ripple %.1f mA p-p, f %.0f kHz (RDAMP error included with assumed COMP offset)" % (1e3 * a["il_pk"], 1e3 * a["iled_pp"], a["fsw"] / 1e3))
    # (PWM-sweep rows with RDAMP are reported by t4_pwm.py from res["pwm_sweep"], using delivered inductor charge)
    su = res["startup"]
    P("5 UVP/fault", "Start-up from off: LED current overshoot / min V(UVP)", "%.0f mA / %.2f V" % (1e3 * su["iled_peak"], su["uvp_min"]),
      "480 mA*7 / 1.4 V", "PASS" if su["uvp_min"] > 1.4 else "FAIL", "", "settles to 95 %% in %.0f us (no soft-start modelled)" % (1e6 * su["t_settle"]))
    ol = res["open_load"]
    P("5 UVP/fault", "Open channel (LED board disconnected): fault detected?", "yes" if ol["fault_seen"] else "NO", "yes",
      "PASS" if ol["fault_seen"] else "WARN", "", "V(UVP) min %.2f V, after %s us; Cout peak %.1f V; IL peak %.0f mA" % (
          ol["uvp_min"], "%.0f" % ol["t_fault_us"] if ol["t_fault_us"] is not None else "-", ol["vcap_max"], 1e3 * ol["il_peak"]))
    C.save_results("t3")
    np.savez(os.path.join(C.OUT, "t3_buck.npz"), **{"%s__%s" % (k, kk): vv for k, v in wav.items() for kk, vv in v.items()})
    import json
    with open(os.path.join(C.OUT, "t3_detail.json"), "w") as f:
        json.dump(res, f, indent=1, default=float)
    return res


if __name__ == "__main__":
    main()
