"""OVP component choice (R6, D8 2 % Zener, R8) from the flyback runs in out/fb.

Window to meet:
  (1) worst-case full-load bias + 1 V <= minimum trip bias (no false latch), and
  (2) maximum trip output voltage <= 36 V (TL431 cathode when R12 is open; abs max 37 V).
Trip model (TinySwitch-4): latch when I_BP = (Vb - Vbp)/R7 + (Vb - Vbp - Vz)/(R8 + rz) >= ISD,
  min corner: Vz_min - 0.15 V knee, Vbp 6.0 V, ISD 4 mA, rz 10 ohm
  max corner: Vz_max,               Vbp 6.85 V, ISD 9 mA, rz 15 ohm
Bias -> V_out map for the maximum trip: open-loop runs with the LOWEST bias tracking (no primary-leakage
coupling into the bias winding, Llk 7 uH, cold SMBJ150A), at 265 VAC crest (373.5 V) and 150 V bus.
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(HERE, "out", "fb")
R7 = 5100.0
ZENERS = {"BZT52B8V2": (8.04, 8.36), "BZT52B8V7": (8.53, 8.87), "BZT52B9V1": (8.92, 9.28), "BZT52B10": (9.80, 10.20),
          "BZT52C9V1 (now, 5 %)": (8.50, 9.60)}


def J(n):
    p = os.path.join(FB, n + ".json")
    return json.load(open(p)) if os.path.exists(p) else None


def trip_bias(vz, vbp, isd, r8, rz):
    vb = np.linspace(10, 25, 30001)
    ibp = (vb - vbp) / R7 + np.clip(vb - vbp - vz, 0, None) / (r8 + rz)
    return float(vb[int(np.argmax(ibp >= isd))])


def ol_map(names):
    """Return a function bias -> highest V_out among the given open-loop runs (lowest-tracking maps)."""
    maps = []
    for n in names:
        m = J(n)
        if m:
            pts = np.array(m["vbias_vs_vout"])
            o = np.argsort(pts[:, 1])
            maps.append((pts[o, 1], pts[o, 0]))

    def f(vb):
        return max(float(np.interp(vb, b, v)) for b, v in maps) if maps else float("nan")
    return f


def bias_normal_max(r6):
    names = {22: ["t150_wcs_110_full_r6_22", "t150_wcs_180_full_r6_22", "t150_wcs_265_full", "t150_wcp_110_full",
                  "t150_wcp_180_full", "vf180_wcs_pwl_fine_r6_22"],
             47: ["t150_wcs_110_full_r6_47", "t150_wcs_180_full_r6_47", "t150_wcs_265_full_r6_47",
                  "vf180_wcs_pwl_fine_r6_47"]}[r6]
    vals = {}
    for n in names:
        m = J(n)
        if m and "vbias_max" in m:
            vals[n] = m["vbias_max"]
    k = max(vals, key=vals.get)
    return vals[k], k, vals


if __name__ == "__main__":
    out = dict(rows=[], normal={}, maps={})
    for r6 in (22, 47):
        vbn, case, allv = bias_normal_max(r6)
        out["normal"][r6] = dict(vb=vbn, case=case, all=allv)
        fmap = ol_map(["olmax_265_r6_%d" % r6, "olmax_150_r6_%d" % r6])
        for z, (zmin, zmax) in ZENERS.items():
            for r8 in (22.0, 47.0, 100.0):
                bmin = trip_bias(zmin - 0.15, 6.0, 4e-3, r8, 10.0)
                bmax = trip_bias(zmax, 6.85, 9e-3, r8, 15.0)
                vmax = fmap(bmax)
                vmin_trip = fmap(bmin)
                ok1 = bmin - vbn >= 1.0
                ok2 = vmax <= 36.0
                out["rows"].append(dict(r6=r6, zener=z, r8=r8, vb_trip_min=bmin, vb_trip_max=bmax, vb_normal=vbn,
                                        margin_false=bmin - vbn, vout_trip_max=vmax, vout_trip_min_lowtrack=vmin_trip,
                                        ok_false=ok1, ok_tl431=ok2, ok=ok1 and ok2))
    for r in out["rows"]:
        print("R6 %3d %-22s R8 %5.0f | trip bias %.2f-%.2f V, normal max %.2f (margin %.2f V %s) | Vout trip max %.1f V %s" % (
            r["r6"], r["zener"], r["r8"], r["vb_trip_min"], r["vb_trip_max"], r["vb_normal"], r["margin_false"],
            "ok" if r["ok_false"] else "NO", r["vout_trip_max"], "ok" if r["ok_tl431"] else "NO"))
    json.dump(out, open(os.path.join(HERE, "out", "ovp_fix.json"), "w"), indent=1)
