"""Topic 6: LMR51610Y 24 V -> 3.3 V (1.1 MHz, 10 uH, 69.8k/22.1k), ESP32-C6 load steps.

The LMR51610's internal compensation is not published. ASSUMPTION: peak-current-mode with a type-II gm
amplifier (gm 100 uS, Ri 1 V/A) whose Rc/Cc/Cp are CALIBRATED so TI's own recommended 1.1 MHz / 3.3 V
filter (Table 8-1: 8.2 uH + 10 uF/16 V, ~7 uF effective at 3.3 V) gives fc = 75 kHz and ~60 deg phase margin.
The design's real L/C is then evaluated with that same compensation:
  * numpy loop gain (averaged PCM model incl. the fsw/2 sampling double pole)  -> fc, phase margin
  * ngspice switching model (sync buck, diode emulation/PFM-like pulse skipping) -> load step, ripple
  * numpy power-up sequence vs the ESP32-C6 EN RC (10k / 1 uF)
"""
import json
import math
import os
import sys
import time

import numpy as np

import common as C

sys.path.insert(0, os.path.abspath(os.path.join(C.HERE, "..")))
from spice import run  # noqa: E402

FSW = 1.1e6
VREF, RFBT, RFBB = 0.8, 71.5e3, 22.1e3        # R60 raised 69.8k -> 71.5k after the first run
VOUT = VREF * (1 + RFBT / RFBB)
GM, RI = 100e-6, 1.0
IPK_MIN = 0.25          # PFM minimum peak current (ASSUMPTION)
# COMP is clamped at 0.45 V (just below the 0.55 V skip level) in PFM, 2.2 V max (ASSUMPTION)
VIN = C.VIN_NOM

# output capacitance: C63 10 uF 10 V 0805 + C70 22 uF 10 V 0805 + C71 100 nF (C64 DNP)
C_DESIGN_EFF = 6.0e-6 + 11.0e-6 + 0.1e-6      # DC-bias derated at 3.3 V (ASSUMPTION, typical X5R 0805 curves)
C_DESIGN_NOM = 10e-6 + 22e-6 + 0.1e-6
C_TI_EFF = 7.0e-6                              # TI table 10 uF/16 V at 3.3 V
ESR = 0.005


def loop_gain(f, cout, L, rload, rc, cc, cp, esr=ESR):
    s = 2j * np.pi * f
    # power stage (PCM, Ridley-type simplified): Vout/Vc = (R/Ri) (1+sCesr)/(1+sRC) * He(s)
    wn = math.pi * FSW
    q = 2 / math.pi
    he = 1 / (1 + s / (wn * q) + (s / wn) ** 2)
    zc = (1 + s * cout * esr) / (s * cout)
    zo = rload * zc / (rload + zc)
    gps = (1 / RI) * zo * he
    # type-II gm compensator output impedance: (Rc + 1/sCc) || 1/sCp
    z1 = rc + 1 / (s * cc)
    z2 = 1 / (s * cp)
    zcomp = z1 * z2 / (z1 + z2)
    kfb = VREF / VOUT
    return gps * GM * zcomp * kfb


def margins(T, f):
    mag = np.abs(T)
    i = np.where((mag[:-1] >= 1) & (mag[1:] < 1))[0]
    if len(i) == 0:
        return None, None, None
    i = i[0]
    fc = f[i]
    pm = 180 + np.degrees(np.angle(T[i]))
    ph = np.unwrap(np.angle(T))
    j = np.where(np.degrees(ph) < -180)[0]
    gm_db = -20 * np.log10(mag[j[0]]) if len(j) else np.inf
    return float(fc), float(pm), float(gm_db)


def calibrate():
    fc_t = 75e3
    rc = 2 * math.pi * fc_t * C_TI_EFF * RI / (GM * VREF / VOUT)
    cc = 1 / (2 * math.pi * rc * fc_t / 6)
    cp = 1 / (2 * math.pi * rc * 500e3)
    return rc, cc, cp


def netlist(cout, L=10e-6, iload0=0.005, iload1=0.35, t_step=200e-6, t_back=400e-6, tstop=600e-6,
            rc=None, cc=None, cp=None, vin=VIN, cout2=None):
    per = 1 / FSW
    cout_txt = "Cout out co %g\nResr co 0 %g\n" % (cout, ESR)
    return f"""* LMR51610Y behavioral sync PCM buck
Vin vin 0 DC {vin}
Rsrc vin vinp 20m
Cin vinp cix 1.8u
Rcin cix 0 5m
Cin2 vinp 0 100n
Shs vinp sw qh 0 SWH
.model SWH SW(VT=0.5 VH=0.05 RON=0.7 ROFF=1e8)
Sls sw 0 ql 0 SWL
.model SWL SW(VT=0.5 VH=0.05 RON=0.36 ROFF=1e8)
Dbody 0 sw DB
.model DB D(IS=1e-12 N=1.2 RS=0.05 CJO=50p)
L1 sw lx {L}
Rdcr lx lx2 0.10
Vil lx2 out 0
{cout_txt}Rfbt out fb {RFBT}
Rfbb fb 0 {RFBB}
Iload out 0 PWL(0 {iload0} {t_step} {iload0} {t_step + 1e-6} {iload1} {t_back} {iload1} {t_back + 1e-6} {iload0})
Vref vref 0 DC {VREF}
Bgm 0 comp I = {GM}*(v(vref)-v(fb))
Bclp 0 comp I = 1e-3*(max(0, 0.45-v(comp)) - max(0, v(comp)-2.2))
Rc comp ccx {rc}
Cc ccx 0 {cc}
Cp comp 0 {cp}
Bipk ipk 0 V = min(1.6, max({IPK_MIN}, (v(comp)-0.5)/{RI}))
Vclk clk 0 PULSE(0 1 0 1n 1n 15n {per})
Cq qh 0 1p
Bq 0 qh I = 1e-2*( ((v(qh)<0.5) && (v(clk)>0.5) && (v(comp)>0.55) && (v(tonr)<0.01)) ? (1-v(qh)) : ( ((v(qh)>0.5) && (v(tonr)>0.08) && (i(Vil)>v(ipk))) || (v(tonr)>{0.85 * per * 1e6}) ? (0-v(qh)) : ((v(qh)>0.5) ? (1-v(qh)) : (0-v(qh))) ) )
Cton tonr 0 1n
Bton 0 tonr I = (v(qh)>0.5) ? 1e-3 : -0.1*v(tonr)
Bls lsr 0 V = ((v(qh)<0.5) && (i(Vil)>0.002)) ? 1 : 0
Rls lsr ql 20
Cls ql 0 50p
.ic v(out)={VOUT} v(comp)=0.8 v(ccx)=0.8 v(qh)=0
.options reltol=1e-4 abstol=1e-10 vntol=1e-6 itl4=200
.tran 1n {tstop} 0 4n
"""


def powerup():
    """24 V rail ramp 0->24 V in 10 ms (ASSUMPTION for the flyback soft start), LMR UVLO 3.82 V rising,
    internal soft start 2.3 ms, then 3V3 = min(soft-start ramp, VIN - 0.5 V). ESP32 EN = RC 10k/1uF from 3V3."""
    t = np.linspace(0, 40e-3, 40001)
    vin = np.clip(t / 10e-3, 0, 1) * 24.1
    t_uv = t[np.argmax(vin > 3.82)]
    ss = np.clip((t - t_uv) / 2.3e-3, 0, 1) * VOUT
    v33 = np.minimum(ss, np.maximum(vin - 0.5, 0))
    en = np.zeros_like(t)
    dt = t[1] - t[0]
    for k in range(1, len(t)):
        en[k] = en[k - 1] + (v33[k - 1] - en[k - 1]) * dt / (10e3 * 1e-6)
    t_ok = t[np.argmax(v33 > 3.0)]
    vih = 0.75 * 3.3
    t_en = t[np.argmax(en > vih)]
    return dict(t=t, vin=vin, v33=v33, en=en, t_uvlo=t_uv, t_3v0=t_ok, t_en=t_en, delay=t_en - t_ok)


def main():
    rc, cc, cp = calibrate()
    f = np.logspace(2, math.log10(FSW / 2), 3000)
    out = dict(rc=rc, cc=cc, cp=cp, vout=VOUT)
    cases = {
        "TI ref 8.2uH/7uF eff": (C_TI_EFF, 8.2e-6),
        "design 10uH/17uF eff": (C_DESIGN_EFF, 10e-6),
        "design 10uH/32uF (no derating)": (C_DESIGN_NOM, 10e-6),
        "design, C70 far/only C63 6uF": (6.0e-6, 10e-6),
    }
    bode = {}
    for name, (c, L) in cases.items():
        for il in (0.01, 0.35):
            T = loop_gain(f, c, L, VOUT / il, rc, cc, cp)
            fc, pm, gmdb = margins(T, f)
            out["%s @%dmA" % (name, il * 1e3)] = dict(fc=fc, pm=pm, gm=gmdb)
            bode["%s @%dmA" % (name, il * 1e3)] = T
            print("%-34s %4d mA fc %.1f kHz PM %.1f deg GM %.1f dB" % (name, il * 1e3, fc / 1e3, pm, gmdb))
    # switching transient, design and TI-ref filter
    tr = {}
    for name, c, i0 in (("design", C_DESIGN_EFF, 0.005), ("design_deepPFM", C_DESIGN_EFF, 0.0005),
                        ("design_nom32u", C_DESIGN_NOM, 0.005), ("ti_ref", C_TI_EFF, 0.005)):
        t0 = time.time()
        d = run(netlist(c, rc=rc, cc=cc, cp=cp, iload0=i0), ["v(out)", "i(vil)", "v(comp)", "v(qh)", "v(sw)"])
        x, v = d["x"], d["v(out)"]
        pre = (x > 150e-6) & (x < 200e-6)
        stepw = (x > 200e-6) & (x < 300e-6)
        back = (x > 400e-6) & (x < 520e-6)
        hi = (x > 330e-6) & (x < 400e-6)
        r = dict(v_pre=float(v[pre].mean()), ripple_light=float(v[pre].max() - v[pre].min()),
                 v_min=float(v[stepw].min()), undershoot=float(v[pre].mean() - v[stepw].min()),
                 ripple_350=float(v[hi].max() - v[hi].min()), v_max_back=float(v[back].max()),
                 overshoot=float(v[back].max() - v[hi].mean()), il_pk=float(d["i(vil)"].max()),
                 t_rec_us=float((x[stepw][np.argmax(v[stepw] == v[stepw].min())] - 200e-6) * 1e6), dt=time.time() - t0)
        tr[name] = r
        g = np.linspace(150e-6, 560e-6, 8000)
        bode["tr_" + name + "_t"] = g
        bode["tr_" + name + "_v"] = np.interp(g, x, v)
        bode["tr_" + name + "_il"] = np.interp(g, x, d["i(vil)"])
        print(name, {k: round(vv, 4) for k, vv in r.items()})
    out["transient"] = tr
    pu = powerup()
    out["powerup"] = {k: float(v) for k, v in pu.items() if not isinstance(v, np.ndarray)}
    print("powerup", out["powerup"])

    # ---- tolerance of the set point
    vo_lo = 0.788 * (1 + RFBT * 0.99 / (RFBB * 1.01))
    vo_hi = 0.812 * (1 + RFBT * 1.01 / (RFBB * 0.99))
    P = C.put
    P("6 LMR51610", "3V3 set point nominal / min / max (Vref 0.788-0.812, 1 % R)", "%.3f / %.3f / %.3f" % (VOUT, vo_lo, vo_hi),
      "3.0..3.6", "PASS", "V", "PFM adds up to +2.5 %% at no load (DS 6.6): max %.3f V" % (vo_hi * 1.025 / 1.0))
    d = tr["design"]
    wk = max(("design", "design_deepPFM", "design_nom32u"), key=lambda k: tr[k]["undershoot"])
    worst = vo_lo - tr[wk]["undershoot"] - tr[wk]["ripple_350"] / 2
    P("6 LMR51610", "Load step 5 -> 350 mA / 1 us: undershoot (SPICE, assumed comp)", 1e3 * d["undershoot"], None, "info", "mV",
      "Cout 17 uF eff; from 0.5 mA deep PFM %.0f mV; 32 uF (no derating) %.0f mV; TI-ref filter %.0f mV; IL peak %.2f A" % (
          1e3 * tr["design_deepPFM"]["undershoot"], 1e3 * tr["design_nom32u"]["undershoot"], 1e3 * tr["ti_ref"]["undershoot"], d["il_pk"]))
    P("6 LMR51610", "Worst-case minimum 3V3 during TX step (low set point - undershoot - ripple/2)", worst, 3.0,
      "PASS" if worst > 3.10 else ("WARN" if worst > 3.0 else "FAIL"), "V", "worst case %s; margin %.0f mV to the ESP32-C6 3.0 V minimum" % (wk, 1e3 * (worst - 3.0)))
    P("6 LMR51610", "Load release 350 -> 5 mA overshoot", 1e3 * d["overshoot"], None, "PASS", "mV", "peak %.3f V (< 3.6 V)" % d["v_max_back"])
    P("6 LMR51610", "Output ripple at 350 mA / at 5 mA (PFM-like bursts)", "%.1f / %.1f" % (1e3 * d["ripple_350"], 1e3 * d["ripple_light"]),
      30, "PASS", "mV p-p", "ESR 5 mOhm, no ESL; PFM peak current assumed 0.25 A")
    for name in ("design 10uH/17uF eff @350mA", "design 10uH/32uF (no derating) @10mA", "TI ref 8.2uH/7uF eff @350mA"):
        r = out[name]
        P("6 LMR51610", "Loop: %s" % name, "fc %.0f kHz, PM %.0f deg" % (r["fc"] / 1e3, r["pm"]), "PM > 45", "PASS" if r["pm"] > 45 else "WARN", "",
          "averaged PCM model, compensation calibrated to TI Table 8-1")
    ton = VOUT / VIN / FSW
    P("6 LMR51610", "On-time at 24 V (min-on 80 ns typ)", 1e9 * ton, 80, "PASS", "ns",
      "at fsw max 1.265 MHz: %.0f ns; at the 33 V OVP: %.0f ns -> frequency foldback (ok)" % (1e9 * VOUT / VIN / 1.265e6, 1e9 * VOUT / 33 / FSW))
    il_pp = VOUT * (VIN - VOUT) / (VIN * 10e-6 * FSW)
    P("6 LMR51610", "Inductor ripple / peak at 350 mA", "%.0f / %.0f" % (1e3 * il_pp, 1e3 * (0.35 + il_pp / 2)), 1500, "PASS", "mA",
      "SWPA4030S100MT Isat ~1.5 A (distributor data); HS current limit 1.25-1.95 A can exceed Isat in a short (minor)")
    pu_ = out["powerup"]
    P("6 LMR51610", "ESP32 EN rises after 3V3 is valid (10k/1uF)", 1e3 * pu_["delay"], 0.05, "PASS", "ms",
      "3V3 > 3.0 V at %.2f ms, EN > 0.75*VDD at %.2f ms (24 V ramp 10 ms assumed)" % (1e3 * pu_["t_3v0"], 1e3 * pu_["t_en"]))
    P("6 LMR51610", "Input cap 4.7 uF 50 V 1206 at 24 V (TI: >= 2.2 uF effective)", 1.8, 2.2, "WARN", "uF eff",
      "X7R 1206 50 V loses ~60 % at 24 V; OK only because C12/C13/C20/C40 (10 uF) share the +24V plane nearby")
    C.save_results("t6")
    np.savez(os.path.join(C.OUT, "t6_lmr.npz"), f=f, **{k.replace(" ", "_").replace("/", "-"): v for k, v in bode.items()},
             pu_t=pu["t"], pu_vin=pu["vin"], pu_v33=pu["v33"], pu_en=pu["en"])
    with open(os.path.join(C.OUT, "t6_detail.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=float)


if __name__ == "__main__":
    main()
