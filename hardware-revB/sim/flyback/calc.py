"""Hand calculations (no SPICE): line UV, feedback / setpoint tolerance, OVP thresholds, flux, power
capability, hold-up, part voltage / power ratings.  Uses the SPICE results where it needs operating points.
Writes out/calc.json.
"""
import json
import os

import numpy as np

import common as cm

D, A, DS = cm.D, cm.A, cm.DS


def load_case(name):
    f = os.path.join(cm.OUT, "cases", name + ".json")
    return json.load(open(f)) if os.path.exists(f) else None


def uv():
    r_lo, r_hi = cm.R_UV * 0.99, cm.R_UV * 1.01
    il = DS["iluv"]
    cold = 1.03                                   # Fig.29: ILUV x ~1.03 at -20 C
    v_lo = il[0] * r_lo + DS["ven_in"][0]
    v_typ = il[1] * cm.R_UV + DS["ven_in"][1]
    v_hi = il[2] * cold * r_hi + DS["ven_in"][2]
    # OVP-latch reset: EN/UV current below ILUV - hysteresis (3/5/8 uA)
    rst_lo = (il[0] - DS["uv_reset_hyst"][2]) * r_lo + DS["ven_in"][0]
    rst_hi = (il[2] - DS["uv_reset_hyst"][0]) * r_hi + DS["ven_in"][2]
    # time to unlatch after unplugging at 265 VAC: bulk discharged by IS1 (~330 uA, IC alive in latch) + R_UV
    c = cm.C_BULK + D["C1"]
    v, t, dt = 374.0, 0.0, 0.01
    while v > rst_lo:
        i = DS["is1"] + v / cm.R_UV
        v -= i * dt / c
        t += dt
    # proposed 3 x 2.2 Mohm
    r2 = 3 * 2.2e6
    return dict(r_uv=cm.R_UV, v_start_min=v_lo, v_start_typ=v_typ, v_start_max=v_hi,
                vac_start_max=(v_hi + 1.6) / 2 ** 0.5, vac_start_min=(v_lo + 1.6) / 2 ** 0.5,
                vbus_180_peak=180 * 2 ** 0.5 - 1.6, latch_reset_bus=(rst_lo, rst_hi), unlatch_time_s=t,
                i_uv_375=(374 - 1.2) / (cm.R_UV * 0.99),
                prop_6M6=dict(v_start_min=il[0] * r2 * 0.99 + DS["ven_in"][0],
                              v_start_max=il[2] * cold * r2 * 1.01 + DS["ven_in"][2],
                              vac_start=(il[1] * r2 + 2.2 + 1.6) / 2 ** 0.5, i_uv_375=(374 - 1.2) / r2))


def brownout(vmin_op=100.0):
    """AC voltage at which the full-load bus valley falls to vmin_op (input-stage scaling, 20 % low C)."""
    pin = A["pout_full"] / 0.84
    c = (cm.C_BULK + D["C1"]) * 0.8
    out = []
    for vac in np.arange(70, 141, 5):
        vpk = vac * 2 ** 0.5 - 2.0
        # energy drawn between peaks ~ pin * 8 ms (conduction ~2 ms of the 10 ms half cycle)
        v2 = vpk ** 2 - 2 * pin * 8e-3 / c
        out.append((float(vac), float(np.sqrt(v2)) if v2 > 0 else 0.0))
    drop = next((v for v, vv in reversed(out) if vv < vmin_op), None)
    return dict(valley_vs_vac=out, dropout_vac=drop, vmin_op=vmin_op)


def feedback():
    vr = DS["tl431b"]["vref"]
    iref = (0.5e-6, 2e-6, 4e-6)                  # TL431B Iref min(est)/typ/max
    r12, r13 = D["R12"], D["R13"]
    nom = vr[1] * (1 + r12 / r13) + iref[1] * r12
    vmin = vr[0] * (1 + r12 * 0.99 / (r13 * 1.01)) + iref[0] * r12 * 0.99
    vmax = vr[2] * (1 + r12 * 1.01 / (r13 * 0.99)) + iref[2] * r12 * 1.01
    # temperature deviation of Vref (TL431B, 0..70 C typ 4 mV / -40..85 C ~ 17 mV max) -> add +-17 mV
    dv_t = 0.017 * (1 + r12 / r13)
    # opto current needed to disable switching at max line: IDIS(max) + UV current flowing into EN
    i_uv = (374 - 1.2) / (cm.R_UV * 0.99)
    i_need = DS["idis"][2] + i_uv
    ctr_cases = {}
    for tag, ctr in (("PC817C min 200% @5mA", 2.0), ("x0.6 low IF x0.75 hot x0.6 aged", 2.0 * 0.6 * 0.75 * 0.6),
                     ("generic 50%", 0.5), ("generic 600%", 6.0)):
        ctr_cases[tag] = dict(ctr=ctr, i_led_needed=i_need / ctr)
    vled = 1.05
    i_r11 = vled / D["R11"]
    i_led_avail = (24.1 - 1.15 - 2.0) / D["R10"] - 1.15 / D["R11"]
    return dict(vout_nom=nom, vout_min=vmin - dv_t, vout_max=vmax + dv_t, i_uv_375=i_uv, i_en_needed=i_need,
                ctr=ctr_cases, i_r11=i_r11, ika_min_in_reg=i_r11, ika_req=DS["tl431b"]["ika_min"],
                i_led_avail=i_led_avail, vka_max_at_ovp=36.0 - 0.9)


def ovp(ol):
    """BP/M current = (Vb - Vbp)/R7 + (Vb - Vbp - Vz)/(R8 + rz) reaches ISD -> latch."""
    r7, r8, rz = D["R7"], D["R8"], DS["bzt52c9v1"]["rz"]
    res = {}
    for tag, vz, vbp, isd in (("min", DS["bzt52c9v1"]["vz"][0] - 0.15, DS["vshunt"][0], DS["isd"][0]),
                              ("typ", DS["bzt52c9v1"]["vz"][1], DS["vshunt"][1], DS["isd"][1]),
                              ("max", DS["bzt52c9v1"]["vz"][2], DS["vshunt"][2], DS["isd"][2])):
        # solve for Vb
        vb = np.linspace(10, 25, 15001)
        ibp = (vb - vbp) / r7 + np.clip(vb - vbp - vz, 0, None) / (r8 + rz)
        k = int(np.argmax(ibp >= isd))
        res[tag] = dict(vz=vz, vbp=vbp, isd=isd, vbias_trip=float(vb[k]))
    # map bias -> output using the open-loop SPICE runs (bias tracks output during the run-away)
    if ol:
        pts = np.array(ol["vbias_vs_vout"])
        vo, vbias = pts[:, 0], pts[:, 1]
        o = np.argsort(vbias)
        for tag in res:
            res[tag]["vout_trip"] = float(np.interp(res[tag]["vbias_trip"], vbias[o], vo[o]))
    res["zener_onset_bias"] = DS["bzt52c9v1"]["vz"][0] - 0.6 + DS["vshunt"][0]   # ~0.1 mA conduction
    return res


def flux():
    ae, amin = DS["efd20"]["ae"], DS["efd20"]["amin"]
    out = {}
    for tag, lp, ipk in (("spec claim (810uH, 802mA)", 810e-6, 0.802),
                         ("Lp+3% (A_L tol), ILIM_max x Fig.25 @265VAC", 834e-6, 0.802 * (1 + 0.05 * (374 / 834e-6 / 150e3 - 1))),
                         ("Lp+10%, ILIM_max x Fig.25 @265VAC", 891e-6, 0.802 * (1 + 0.05 * (374 / 891e-6 / 150e3 - 1))),
                         ("Lp+10%, Fig.22 max @ton 3us (180VAC)", 891e-6, 0.75 * 1.035)):
        out[tag] = dict(lp=lp, ipk=ipk, b_ae=lp * ipk / (cm.NP * ae), b_amin=lp * ipk / (cm.NP * amin))
    return out


def power_capability():
    """DCM energy per cycle x f, before secondary losses (hand check of the SPICE wcp runs)."""
    out = {}
    for tag, lp, ipk, f in (("spec claim", 770e-6, 0.698, 124e3),
                            ("Lp-10%, Fig.22 min @2.1us, 124kHz", 729e-6, 0.75 * cm.fig22(2.1, 1), 124e3),
                            ("Lp-10%, I2f min (0.9 x typ), Fig.22 typ shape", 729e-6, 0.75 * 0.9 ** 0.5 * cm.fig22(2.1, 2), 132e3)):
        out[tag] = dict(lp=lp, ipk=ipk, f=f, p_core=0.5 * lp * ipk ** 2 * f)
    return out


def holdup(vmin_op):
    pin = A["pout_full"] / 0.84
    inp = cm.load_json("input_stage.json")
    out = {}
    for r in inp["steady"]:
        if r["load"] != 1.0:
            continue
        for ctol in (1.0, 0.8):
            c = (cm.C_BULK + D["C1"]) * ctol
            v0 = r["vbus_min"] if ctol == 1.0 else np.sqrt(r["vbus_max"] ** 2 - (r["vbus_max"] ** 2 - r["vbus_min"] ** 2) / 0.8)
            out["%d VAC, C x%.1f" % (r["vac"], ctol)] = dict(v_valley=float(v0), t_ms=1e3 * c * (v0 ** 2 - vmin_op ** 2) / (2 * pin))
    return out


def ratings(surge, fb):
    s1 = next(r for r in surge["runs"] if r["kv"] == 1.0 and r["vac"] == 265 and r["rser"] == 0 and r["sat"] is True
              and abs(r["c1"] - D["C1"]) < 1e-9)
    wcs = fb.get("wcs_265_full")
    vds_ob = wcs["vds_over_bus"] if wcs else 245.0
    out = dict(
        r_uv_each_steady=374 / 3, r_uv_each_surge=s1["vbus_pk"] / 3, r1206_working=200.0, r1206_overload=400.0,
        r_bleed_each_steady=265 * 2 ** 0.5 / 2, r_bleed_each_surge=s1["v_r1_pk"],
        c5_v=wcs["vclamp_max"] if wcs else None, c5_rating=1000.0,
        c15_v=s1["vbus_pk"], c15_rating=1000.0,
        d7_vr=374 * cm.NB / cm.NP + 13.5, d7_rating=1000.0,
        vds_surge_1kv_265=s1["vbus_pk"] + vds_ob + A["vfr_us1m"],
        vds_inrush_weakgrid=None,
    )
    inp = cm.load_json("input_stage.json")
    wg = next((r for r in inp["inrush"] if r["lline"] > 1e-4), None)
    if wg:
        out["vds_inrush_weakgrid"] = wg["vbus_pk"] + vds_ob + A["vfr_us1m"]
        out["vbus_inrush_weakgrid"] = wg["vbus_pk"]
    return out


if __name__ == "__main__":
    fb = {}
    for n in os.listdir(os.path.join(cm.OUT, "cases")):
        if n.endswith(".json") and not n.endswith(".case.json"):
            fb[n[:-5]] = json.load(open(os.path.join(cm.OUT, "cases", n)))
    vm = 100.0
    res = dict(uv=uv(), brownout=brownout(vm), feedback=feedback(), ovp=ovp(fb.get("ol_230_noload_nom")),
               flux=flux(), power=power_capability(), holdup=holdup(vm),
               ratings=ratings(cm.load_json("surge.json"), fb))
    cm.save_json("calc.json", res)
    print(json.dumps(res, indent=1, default=float)[:6000])
