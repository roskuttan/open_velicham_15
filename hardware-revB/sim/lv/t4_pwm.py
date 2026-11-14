"""Topic 4 (SPICE): hybrid-dimming PWM region (below 12.5 %) with an IDEAL COMP hold.

The TPS922053's inductive-fast-dimming internals are unpublished, so the PWM-region current command is
modelled as a perfect sample/hold of the steady 12.5 % COMP level (no RDAMP droop, EA frozen). This isolates
what the power stage does: 100 uH current rise time, 2.2 uF charge/discharge through the LEDs, bleed loss.
A second set keeps the real RDAMP = 1 MOhm with the EA active only during PWM-on (see t3) for comparison.
"""
import json
import os

import numpy as np

import common as C
import t3_buck as B


def main():
    i_full = C.TPS["vref"] / C.R_SENSE
    # steady 12.5 % operating point without RDAMP static error
    d = B.sim(vref=0.025, ic_comp=0.62, rdamp=1e12)
    m = B.metrics(d, 0.8e-3, 1e-3)
    comp0 = m["comp"]
    print("analog 12.5 %% without RDAMP: Iled %.2f mA, COMP %.3f V" % (1e3 * m["iled_avg"], comp0))
    out = dict(analog_norDAMP=m, sweep=[])
    for bleed, tag in ((C.R_BLEED, "bleed100k"), (1e12, "nobleed")):
        for dint in (0.003, 0.01, 0.03, 0.10, 0.30):
            if tag == "nobleed" and dint > 0.03:
                continue
            d = B.sim(vref=0.025, ic_comp=comp0, rdamp=1e12, gm_on=False, pwm=(20e3, dint), tstop=3.0e-3,
                      tmax=10e-9, v_pre=15.0, bleed=bleed)
            w = B.window(d, 1.5e-3, 3.0e-3)
            iled_sim = B.tavg(w["x"], w["i(vled)"])
            il = B.tavg(w["x"], w["i(vil)"])
            vstr = B.tavg(w["x"], w["v(vinp)"] - w["v(ledk)"]) if "v(vinp)" in w else 14.4
            net_bleed = vstr / bleed - (C.VIN_NOM - vstr) / (C.R_UVP1 + C.R_UVP2)
            iled = max(0.0, il - net_bleed)          # steady-state charge balance (LED tail at uA settles slowly)
            ideal = dint * m["iled_avg"]
            row = dict(tag=tag, d_int=dint, d_global=0.125 * dint, iled=iled, iled_sim=iled_sim, ideal=ideal,
                       ratio=iled / ideal, il=il, net_bleed=net_bleed, vstr=vstr, iled_pk=float(w["i(vled)"].max()))
            out["sweep"].append(row)
            print("%-10s d_int %5.1f %%  Iled_ss %.3f mA (sim %.3f)  ideal %.3f mA  ratio %.2f  IL %.3f mA  bleed-div %.3f mA  Vstr %.2f" % (
                tag, 100 * dint, 1e3 * iled, 1e3 * iled_sim, 1e3 * ideal, iled / ideal, 1e3 * il, 1e3 * net_bleed, vstr))
            if tag == "bleed100k" and dint in (0.01, 0.10):
                out.setdefault("wav", {})["%g" % dint] = B.decimate(B.window(d, 2.9e-3, 3.0e-3), 4000)
    for r in out["sweep"]:
        st = "PASS" if 0.85 < r["ratio"] < 1.15 else "WARN"
        C.put("4 Dimming/off", "Hybrid PWM (ideal COMP hold, %s), internal duty %.1f %% = %.3f %% of full: LED avg / ideal" % (
            r["tag"], 100 * r["d_int"], 100 * r["d_global"]), r["ratio"], 1.0, st, "",
            "LED %.3f mA vs %.3f mA ideal; inductor delivers %.3f mA, bleed-divider take %.3f mA" % (
                1e3 * r["iled"], 1e3 * r["ideal"], 1e3 * r["il"], 1e3 * r["net_bleed"]))
    t3 = json.load(open(os.path.join(C.OUT, "t3_detail.json")))
    for s in t3["pwm_sweep"]:
        if s["d_int"] in (0.01, 0.1, 0.3):
            C.put("4 Dimming/off", "Hybrid PWM with RDAMP 1M draining a held COMP (pessimistic emulation), internal duty %.0f %%" % (100 * s["d_int"]),
                  s["il_avg"] / s["ideal"], 1.0, "WARN", "", "inductor delivers %.2f mA vs %.2f mA ideal: COMP droop tau = 1 nF x 1 MOhm = 1 ms" % (
                      1e3 * s["il_avg"], 1e3 * s["ideal"]))
    a = t3["analog_12p5"]
    C.put("4 Dimming/off", "Static current error from RDAMP 1M (emulation, COMP offset 0.5 V assumed): 100 % / 12.5 %",
          "%.1f / %.1f" % (100 * (t3["nominal"]["vcs"] / 0.2 - 1), 100 * (a["vcs"] / 0.025 - 1)), None, "WARN", "%",
          "gm 265 uA/V x 1 MOhm = 48 dB DC gain; error = V(COMP)/(gm*RDAMP); without RDAMP the 12.5 %% level is %.1f mA" % (1e3 * m["iled_avg"]))
    C.save_results("t4")
    np.savez(os.path.join(C.OUT, "t4_pwm.npz"), **{"w%s__%s" % (k, kk): vv for k, v in out.get("wav", {}).items() for kk, vv in v.items()})
    out.pop("wav", None)
    with open(os.path.join(C.OUT, "t4_detail.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)


if __name__ == "__main__":
    main()
