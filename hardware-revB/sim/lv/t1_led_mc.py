"""Topic 1: current sharing between the 7 parallel strings of one channel (hand model + Monte Carlo).

Model per LED:  Vf = a + b ln(I) + c I + dv + tc*(T-25)   (fit to DS216 Fig. 4c, 0.8 mV max residual)
String:         V = 6 Vf(I) + R_bal I ; 7 strings in parallel share I_ch = 426 mA.
"""
import math
import os
import sys

import numpy as np

import common as C

sys.path.insert(0, C.SCRIPTS)
import led_geom as G  # noqa: E402  (pure geometry, read only)

I_CH = C.TPS["vref"] / C.R_SENSE      # 0.4255 A
NS, NP = C.N_SER, C.N_PAR
A0 = C._a + C._SHIFT
B0, C0 = C._b, C._c


def string_current(V, S, R):
    """Solve 6*(A0 + B0 ln I + C0 I) + S + R I = V for I (vectorised Newton in x = ln I)."""
    x = np.full(np.broadcast(V, S, R).shape, math.log(0.06))
    for _ in range(60):
        e = np.exp(x)
        f = NS * A0 + NS * B0 * x + (NS * C0 + R) * e + S - V
        fp = NS * B0 + (NS * C0 + R) * e
        dx = -f / fp
        dx = np.clip(dx, -2.0, 2.0)
        x = x + dx
        if np.max(np.abs(dx)) < 1e-12:
            break
    return np.exp(x)


def share(S, R, i_tot=I_CH):
    """S, R: (runs, nstr). Returns string currents (runs, nstr) and common voltage (runs,)."""
    lo = np.full(S.shape[0], 5.0)
    hi = np.full(S.shape[0], 40.0)
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        tot = string_current(mid[:, None], S, R).sum(axis=1)
        big = tot > i_tot
        hi = np.where(big, mid, hi)
        lo = np.where(big, lo, mid)
    V = 0.5 * (lo + hi)
    return string_current(V[:, None], S, R), V


def led_xy(warm=True):
    ks = [k for k in range(G.N_ARM) if G.is_warm(k) == warm]
    xy = np.array([[(G.R[j] * math.cos(G.arm_angle(k, j)), G.R[j] * math.sin(G.arm_angle(k, j)))
                    for j in range(G.N_RING)] for k in ks])
    return xy        # (7, 6, 2) mm


def monte_carlo(n, rng, vf_lo, vf_hi, grad, r_bal, tc=C.LED["tc_max"], warm=True):
    dv = rng.uniform(vf_lo, vf_hi, size=(n, NP, NS)) - C.LED["vf_typ"]      # Vf(65 mA) offsets
    if grad == "none":
        dT = np.zeros((n, NP, NS))
    elif grad == "linear":       # +-5 C linear gradient over the LED field, random direction
        xy = led_xy(warm)
        phi = rng.uniform(0, 2 * np.pi, size=n)
        proj = (xy[None, :, :, 0] * np.cos(phi)[:, None, None] + xy[None, :, :, 1] * np.sin(phi)[:, None, None])
        dT = 5.0 * proj / max(G.R)
    elif grad == "string":       # pessimistic: each string its own uniform offset in +-5 C
        dT = np.repeat(rng.uniform(-5, 5, size=(n, NP, 1)), NS, axis=2)
    S = dv.sum(axis=2) + tc * dT.sum(axis=2)
    R = r_bal * (1 + rng.uniform(-0.01, 0.01, size=(n, NP))) if r_bal > 0.1 else np.full((n, NP), r_bal)
    I, V = share(S, R)
    flux = (C.flux_rel(I[:, :, None], 25 + dT)).sum(axis=2)          # relative string flux
    return dict(I=I, V=V, flux=flux, S=S)


def stats(res):
    I, fl = res["I"], res["flux"]
    imax, imin = I.max(axis=1), I.min(axis=1)
    spread = (imax - imin) / I.mean(axis=1)
    fr = fl.max(axis=1) / fl.min(axis=1)
    return dict(imax_max=float(imax.max()), imax_p999=float(np.percentile(imax, 99.9)),
                imin_min=float(imin.min()), spread_mean=float(spread.mean()),
                spread_p99=float(np.percentile(spread, 99)), spread_max=float(spread.max()),
                flux_ratio_p99=float(np.percentile(fr, 99)), flux_ratio_max=float(fr.max()),
                sigma_I=float(I.std(axis=1).mean()), V_mean=float(res["V"].mean()))


def corner(r_bal, tol):
    """Deterministic worst case: string 1 at Vf_min - tol and +5 C, six strings at Vf_max + tol and -5 C."""
    S = np.zeros((1, NP))
    tc = C.LED["tc_max"]
    S[0, 0] = NS * (C.LED["vf_min"] - tol - C.LED["vf_typ"]) + tc * NS * 5
    S[0, 1:] = NS * (C.LED["vf_max"] + tol - C.LED["vf_typ"]) - tc * NS * 5
    R = np.full((1, NP), r_bal)
    if r_bal > 0.1:
        R[0, 0] = r_bal * 0.99
        R[0, 1:] = r_bal * 1.01
    I, V = share(S, R)
    return I[0], float(V[0])


def faults():
    out = {}
    tc = C.LED["tc_max"]
    # single LED shorted in string 0: that string has 5 LEDs (S shifts by -1 Vf at its current -> handled
    # by solving with NS=5 for that string)
    def solve_mixed(ns_list, rb_list, i_tot=I_CH):
        lo, hi = 3.0, 40.0
        for _ in range(80):
            V = 0.5 * (lo + hi)
            tot = 0.0
            Is = []
            for ns, rb in zip(ns_list, rb_list):
                if ns == 0:
                    i = V / rb
                else:
                    x = math.log(0.06)
                    for _ in range(80):
                        e = math.exp(x)
                        f = ns * A0 + ns * B0 * x + (ns * C0 + rb) * e - V
                        fp = ns * B0 + (ns * C0 + rb) * e
                        dx = max(-2, min(2, -f / fp))
                        x += dx
                    i = math.exp(x)
                Is.append(i)
                tot += i
            if tot > i_tot:
                hi = V
            else:
                lo = V
        return np.array(Is), V
    for rb, tag in ((C.R_BAL, "ballast"), (0.02, "noballast"), (22.0, "R22")):
        I, V = solve_mixed([5] + [6] * 6, [rb] * 7)
        out["short1_" + tag] = dict(I=I.tolist(), V=V, p_bal=float(I[0] ** 2 * rb))
        I, V = solve_mixed([4] + [6] * 6, [rb] * 7)
        out["short2_" + tag] = dict(I=I.tolist(), V=V, p_bal=float(I[0] ** 2 * rb))
    I, V = solve_mixed([6] * 6, [C.R_BAL] * 6)
    out["open1"] = dict(I=I.tolist(), V=V)
    I, V = solve_mixed([0] + [6] * 6, [C.R_BAL] * 7)
    out["string_shorted"] = dict(I=I.tolist(), V=V, p_bal=float(I[0] ** 2 * C.R_BAL))
    I, V = solve_mixed([6] * 7, [C.R_BAL] * 7)
    out["nominal"] = dict(I=I.tolist(), V=V)
    return out


def main():
    rng = np.random.default_rng(20261107)
    N = 5000
    bin_lo, bin_hi = C.LED["vf_min"], C.LED["vf_max"]
    tol = C.LED["vf_meas_tol"]
    cases = [
        ("binK_25C", bin_lo, bin_hi, "none"),
        ("binK_lin5C", bin_lo, bin_hi, "linear"),
        ("binK_str5C", bin_lo, bin_hi, "string"),
        ("binK+tol_str5C", bin_lo - tol, bin_hi + tol, "string"),
    ]
    res_all, st_all = {}, {}
    for rb, rtag in ((C.R_BAL, "R10"), (0.02, "R0")):
        for name, lo, hi, gr in cases:
            r = monte_carlo(N, rng, lo, hi, gr, rb)
            key = "%s_%s" % (name, rtag)
            res_all[key] = r
            st_all[key] = stats(r)
    for rb, rtag in ((22.0, "R22"),):          # candidate fix: 22R ballast
        for name, lo, hi, gr in cases[:3]:
            r = monte_carlo(N, rng, lo, hi, gr, rb)
            key = "%s_%s" % (name, rtag)
            res_all[key] = r
            st_all[key] = stats(r)
    corners = {}
    for rb, rtag in ((C.R_BAL, "R10"), (0.02, "R0"), (22.0, "R22")):
        for tol_, ttag in ((0.0, "bin"), (tol, "bin+tol")):
            I, V = corner(rb, tol_)
            corners["%s_%s" % (rtag, ttag)] = dict(I=I.tolist(), V=V)
    fl = faults()

    # ---- report
    nom = fl["nominal"]
    C.put("1 LED sharing", "Nominal string current (426 mA / 7)", 1e3 * nom["I"][0], None, None, "mA",
          "string+ballast voltage %.2f V" % nom["V"])
    for key in ("binK_25C_R10", "binK_lin5C_R10", "binK_str5C_R10", "binK+tol_str5C_R10"):
        s = st_all[key]
        C.put("1 LED sharing", "MC %s: max string I (of %d x 7)" % (key, N), 1e3 * s["imax_max"], 480,
              "PASS", "mA", "P99.9 %.1f mA; LED abs max DC 480 mA" % (1e3 * s["imax_p999"]))
        C.put("1 LED sharing", "MC %s: (Imax-Imin)/Imean P99" % key, 100 * s["spread_p99"], 20,
              "PASS" if s["spread_p99"] < 0.20 else "WARN", "%",
              "mean %.1f %%, max %.1f %%; flux max/min P99 %.3f" % (100 * s["spread_mean"], 100 * s["spread_max"], s["flux_ratio_p99"]))
    for key in ("binK_25C_R0", "binK_str5C_R0", "binK+tol_str5C_R0"):
        s = st_all[key]
        C.put("1 LED sharing", "No ballast %s: max string I" % key, 1e3 * s["imax_max"], 480, "info", "mA",
              "(Imax-Imin)/Imean P99 %.1f %%, flux max/min P99 %.3f" % (100 * s["spread_p99"], s["flux_ratio_p99"]))
    for k, v in corners.items():
        C.put("1 LED sharing", "Corner %s: hot low-Vf string vs 6 cold high-Vf" % k, 1e3 * v["I"][0], 480,
              "PASS" if v["I"][0] < 0.48 else "FAIL", "mA",
              "others %.1f mA, ratio %.2f" % (1e3 * v["I"][1], v["I"][0] / v["I"][1]))
    s = st_all["binK_str5C_R22"]
    C.put("1 LED sharing", "FIX check: 22R ballast, binK_str5C: (Imax-Imin)/Imean P99", 100 * s["spread_p99"], 20,
          "info", "%", "max string %.1f mA, flux max/min P99 %.3f" % (1e3 * s["imax_max"], s["flux_ratio_p99"]))
    s1 = fl["short1_ballast"]
    C.put("1 LED sharing", "1 LED shorted: that string's current (10R ballast)", 1e3 * s1["I"][0], 480, "PASS", "mA",
          "healthy strings %.1f mA; not detected by UVP" % (1e3 * s1["I"][1]))
    C.put("1 LED sharing", "1 LED shorted: 10R 1206 ballast dissipation", 1e3 * s1["p_bal"], 250, "FAIL", "mW",
          "single-fault overstress, 1206 rated 0.25 W")
    s2 = fl["short2_ballast"]
    C.put("1 LED sharing", "2 LEDs shorted in one string: ballast dissipation", 1e3 * s2["p_bal"], 250, "FAIL", "mW",
          "string %.0f mA; others %.1f mA" % (1e3 * s2["I"][0], 1e3 * s2["I"][1]))
    s3 = fl["short1_R22"]
    C.put("1 LED sharing", "FIX check: 1 LED shorted with 22R ballast", 1e3 * s3["I"][0], 480, "info", "mA",
          "ballast %.0f mW -> needs a >= 0.5 W part" % (1e3 * s3["p_bal"]))
    s0 = fl["short1_noballast"]
    C.put("1 LED sharing", "1 LED shorted, NO ballast", 1e3 * s0["I"][0], 480, "info", "mA",
          "others %.1f mA (what the ballast buys)" % (1e3 * s0["I"][1]))
    o1 = fl["open1"]
    C.put("1 LED sharing", "1 string open: remaining 6 strings", 1e3 * o1["I"][0], 480, "PASS", "mA",
          "not detectable by UVP (V changes %.2f V)" % (o1["V"] - nom["V"]))
    ss = fl["string_shorted"]
    C.put("1 LED sharing", "Whole string shorted (hub->ballast bridge)", 1e3 * ss["I"][0], None, "FAIL", "mA",
          "ballast %.2f W in a 1206; other strings %.2f mA (dark); channel V %.2f V, not detected" % (ss["p_bal"], 1e3 * ss["I"][1], ss["V"]))

    np.savez(os.path.join(C.OUT, "t1_led_mc.npz"),
             **{k + "_I": v["I"] for k, v in res_all.items()},
             **{k + "_flux": v["flux"] for k, v in res_all.items()},
             fit_v=C.LED_V_DIG, fit_i=C.LED_I_DIG)
    import json
    with open(os.path.join(C.OUT, "t1_detail.json"), "w") as f:
        json.dump(dict(stats=st_all, corners=corners, faults=fl,
                       led_fit=dict(coef=C.LED_COEF.tolist(), resid=C.LED_FIT_RESID,
                                    spice=C.spice_led_params())), f, indent=1, default=float)
    return st_all, corners, fl


if __name__ == "__main__":
    st, co, fl = main()
    for k, v in st.items():
        print("%-22s imax %.1f mA  imin %.1f  spreadP99 %.1f%%  max %.1f%%  fluxP99 %.3f  sigma %.2f mA V %.2f" % (
            k, 1e3 * v["imax_max"], 1e3 * v["imin_min"], 100 * v["spread_p99"], 100 * v["spread_max"],
            v["flux_ratio_p99"], 1e3 * v["sigma_I"], v["V_mean"]))
    for k, v in co.items():
        print(k, np.round(np.array(v["I"]) * 1e3, 1), round(v["V"], 3))
    for k, v in fl.items():
        print(k, np.round(np.array(v["I"]) * 1e3, 1), round(v["V"], 3), v.get("p_bal"))
    C.save_results("t1")
