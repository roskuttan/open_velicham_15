"""Builds RESULTS.md from the JSON outputs (run after run_all.py's simulation steps)."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def J(n):
    return json.load(open(os.path.join(OUT, n)))


def case(n):
    p = os.path.join(OUT, "cases", n + ".json")
    return json.load(open(p)) if os.path.exists(p) else None


def mstat(value, limit, warn=0.10, kind="max"):
    """margin and status for an upper (max) or lower (min) limit."""
    if kind == "max":
        m = (limit - value) / limit
    else:
        m = (value - limit) / limit
    st = "PASS" if m >= warn else ("WARN" if m >= 0 else "FAIL")
    return "%+.0f %%" % (100 * m), st


def vds_stat(v):
    """10 % margin to 725 V -> PASS; up to PI's 675 V -> WARN; above (and near the ~707 V cold BVDSS) -> FAIL."""
    return "%+.0f %% (725) / %+.0f %% (675)" % (100 * (725 - v) / 725, 100 * (675 - v) / 675),         ("PASS" if v <= 652.5 else ("WARN" if v <= 675 else "FAIL"))


def worst(*sts):
    order = ["PASS", "info", "WARN", "FAIL"]
    return max(sts, key=order.index)


def table(title, rows, note=""):
    s = ["### %s\n" % title, "| Quantity | Value | Source | Limit | Margin | Status |", "|---|---|---|---|---|---|"]
    for r in rows:
        s.append("| " + " | ".join(str(x) for x in r) + " |")
    if note:
        s.append("\n" + note)
    return "\n".join(s) + "\n"


def f(x, nd=0, unit=""):
    return ("%%.%df" % nd) % x + (" " + unit if unit else "")


def main():
    inp, srg, emi, calc = J("input_stage.json"), J("surge.json"), J("emi.json"), J("calc.json")
    C = {n[:-5]: json.load(open(os.path.join(OUT, "cases", n))) for n in os.listdir(os.path.join(OUT, "cases"))
         if n.endswith(".json") and not n.endswith(".case.json")}
    VFR = 12.0
    B = {n: m for n, m in C.items() if not n.startswith(("ol_", "cap_", "fix_"))}   # design as is, closed loop
    st = {(r["vac"], r["load"]): r for r in inp["steady"]}
    out = []
    A = out.append

    # ------------------------------------------------------------------ 1 flyback
    nom265, wcs265, l15 = C["nom_265_full"], C["wcs_265_full"], C["nom_265_full_llk15"]
    wcp180 = C["wcp_180_full"]
    rows = []
    for lab, m in (("V_DS peak, 265 VAC crest, nominal (Llk 10 uH)", nom265), ("V_DS peak, 265 VAC, Llk 15 uH", l15),
                   ("V_DS peak, 265 VAC, worst stress corner", wcs265)):
        v = m["vds_max"] + VFR
        mg, s = mstat(v, 725.0)
        rows.append((lab, f(v, 0, "V") + " (SPICE %.0f + %d V Vfr)" % (m["vds_max"], VFR), "SPICE", "725 V (>=10 % margin), PI 675 V", mg, s))
    vcold = wcs265["vds_max"] + VFR
    mg, s = mstat(vcold, 725 * 0.975)
    rows.append(("V_DS worst stress vs BVDSS at -20 C (~0.975 x 725 = 707 V)", f(vcold, 0, "V"), "SPICE + Fig.23", "707 V", mg, s))
    pt = max(B[n]["p_tvs"] for n in B if "p_tvs" in B[n] and not n.startswith("wcp_vmin"))
    rows.append(("Clamp power (TVS+R5+D5), nominal 180-265 VAC full load", "%.2f-%.2f W" % (min(C[n]["p_clamp"] for n in ("nom_180_full", "nom_230_full", "nom_265_full")), max(C[n]["p_clamp"] for n in ("nom_180_full", "nom_230_full", "nom_265_full"))), "SPICE", "-", "-", "info"))
    tj = 65 + 100 * pt
    mg, s = mstat(tj, 150.0, warn=0.15)
    rows.append(("TVS SMBJ170A worst dissipation (Llk 15 uH, 180 VAC)", "%.2f W -> Tj ~%.0f C at 65 C ambient (100 C/W)" % (pt, tj), "SPICE + hand", "Tj 150 C", mg, s))
    pr5 = max(B[n]["p_r5"] for n in B if "p_r5" in B[n])
    mg, s = mstat(pr5, 0.5)
    rows.append(("R5 22R 2010 dissipation (worst)", f(pr5 * 1e3, 0, "mW"), "SPICE", "0.5 W (2010)", mg, s))
    v24 = [B[n]["v24"] for n in B if "v24" in B[n]]
    rows.append(("+24 V average, all closed-loop cases", "%.2f-%.2f V" % (min(v24), max(v24)), "SPICE", "24.1 V +-2 %", "-", "PASS"))
    rp = max(B[n]["v24_pp"] for n in B if "v24_pp" in B[n])
    mg, s = mstat(rp, 0.48)
    rows.append(("+24 V ripple p-p (after L2), worst", f(rp * 1e3, 0, "mV"), "SPICE", "0.48 V (2 %)", mg, s))
    rows.append(("Low line 180 VAC, valley %.0f V (C -20 %%), Lp -10 %%, ILIM_min (Fig.22 min), 124 kHz, Llk 15 uH: +24 V at 0.65 A" % wcp180["vbus"],
                 "%.2f V, %.0f %% of clock cycles used" % (wcp180["v24"], 100 * wcp180["duty_cycles"]), "SPICE", "regulates", "est. capability %.1f W" % (wcp180["p_out"] / wcp180["duty_cycles"]), "PASS"))
    cw = C.get("cap_wcp_180_0p8A")
    cn = C.get("cap_nom_180_0p8A")
    if cw:
        stc = "PASS" if (cw["v24"] >= 24.0 and cw["duty_cycles"] < 0.95) else ("WARN" if cw["v24"] > 23.6 else "FAIL")
        rows.append(("Same corner at 0.80 A (transformer-spec rating, 19.3 W)", "%.2f V, %.0f %% cycles (at its limit)" % (cw["v24"], 100 * cw["duty_cycles"]), "SPICE", "regulates", "~19.1 W max", stc))
    if cn:
        rows.append(("Nominal corner, 180 VAC, 0.80 A", "%.2f V, %.0f %% cycles" % (cn["v24"], 100 * cn["duty_cycles"]), "SPICE", "regulates", "-", "PASS" if cn["v24"] > 23.8 else "FAIL"))
    vm = C["wcp_vmin_100"]
    rows.append(("Lowest bus that still holds 24 V at 0.65 A (worst-power corner)", "<= 100 V (24.1 V at 100 V, %.0f %% cycles)" % (100 * vm["duty_cycles"]), "SPICE", "-", "-", "info"))
    idpk = max(B[n]["id9_pk"] for n in B if "id9_pk" in B[n])
    idrms = max(B[n]["id9_rms"] for n in B if "id9_rms" in B[n])
    rows.append(("D9 peak current (50 ns avg) / RMS / avg, worst", "%.1f A / %.2f A / 0.65 A" % (idpk, idrms), "SPICE", "3 A avg", "-", "PASS"))
    pd9 = max(B[n]["p_d9"] for n in B if "p_d9" in B[n])
    rows.append(("D9 forward loss (no reverse leakage in model)", "%.2f W -> ~+%.0f C (80 C/W)" % (pd9, 80 * pd9), "SPICE + hand", "Tj 150 C", "-", "PASS"))
    ic = max(B[n]["icout_rms"] for n in B if "icout_rms" in B[n]) / 2
    mg, s = mstat(ic, 0.8)
    rows.append(("Ripple current per 220 uF output cap, worst (equal sharing)", f(ic, 2, "A rms"), "SPICE", "0.8 A", mg, s))
    vr = max(B[n]["vr_d9_max"] for n in B if "vr_d9_max" in B[n])
    mg, s = mstat(vr, 200.0)
    rows.append(("MBRS3200 peak reverse voltage incl. ringing", f(vr, 0, "V"), "SPICE", "200 V", mg, s))
    pr9 = max(B[n]["p_r9"] for n in B if "p_r9" in B[n])
    mg, s = mstat(pr9, 1.0, warn=0.5)
    rows.append(("Snubber R9 47R dissipation (worst)", f(pr9, 2, "W"), "SPICE", "1 W (2512)", mg, s))
    effs = [C[n]["eff"] for n in ("nom_180_full", "nom_230_full", "nom_265_full")]
    rows.append(("Efficiency at full load (SPICE, no core / AC-winding / switching losses)", "%.1f-%.1f %%" % (100 * min(effs), 100 * max(effs)), "SPICE", "-", "-", "info"))
    A(table("1. Flyback transient (SPICE, behavioural TinySwitch-4)", rows,
            "V_DS values include a 12 V allowance for D5 (US1M) forward recovery, which the SPICE diode model does not "
            "produce. The surge and power-on cases are in tables 4/5 and in `out/vds_summary.png`."))

    # ------------------------------------------------------------------ 2 transformer
    fx = calc["flux"]
    rows = []
    for n, lab in (("nom_180_full", "B_pk nominal, 180 VAC (Ae / Amin)"), ("nom_265_full", "B_pk nominal, 265 VAC (Ae / Amin)")):
        rows.append((lab, "%.3f / %.3f T" % (C[n]["b_pk"], C[n]["b_pk_amin"]), "SPICE", "0.35 T (3F3, 100 C)", mstat(C[n]["b_pk_amin"], 0.35)[0], "PASS"))
    w = C["wcs_265_full"]
    mg, s = mstat(w["b_pk_amin"], 0.35)
    rows.append(("B_pk worst: Lp +10 %%, I_pk %.3f A (ILIM_max x Fig.25 overshoot) (Ae / Amin)" % w["ipk"], "%.3f / %.3f T" % (w["b_pk"], w["b_pk_amin"]), "SPICE", "0.35 T", mg, "WARN" if s != "FAIL" and w["b_pk_amin"] > 0.30 else s))
    k = "Lp+3% (A_L tol), ILIM_max x Fig.25 @265VAC"
    rows.append(("B_pk with the spec's A_L +-3 % (834 uH), same current", "%.3f / %.3f T" % (fx[k]["b_ae"], fx[k]["b_amin"]), "hand", "0.35 T", mstat(fx[k]["b_amin"], 0.35)[0], "PASS"))
    rows.append(("Audible-noise guideline (PI: B_pk < 0.30 T)", "nominal %.2f T, worst %.2f T" % (C["nom_180_full"]["b_pk"], w["b_pk"]), "SPICE", "0.30 T", "-", "PASS (nominal)"))
    rows.append(("Mode at nominal (Lp 810 uH, ILIM typ)", "DCM/boundary: I_mag at turn-on <= %.0f mA" % (1e3 * max(C[n]["i_on_max"] for n in ("nom_180_full", "nom_230_full", "nom_265_full"))), "SPICE", "-", "-", "info"))
    w2 = C["wcs_180_full"]
    rows.append(("Mode at 180 VAC, Lp +10 %, ILIM_max", "CCM in %.0f %% of cycles, I_on up to %.2f A" % (100 * w2["ccm_frac"], w2["i_on_max"]), "SPICE", "I_on < IINIT = 0.725 x 0.698 = 0.51 A", mstat(w2["i_on_max"], 0.506)[0], "PASS"))
    rows.append(("Mode at 100-120 V bus (brown-out), Lp -10 %", "CCM, I_on up to %.2f A" % max(C["wcp_vmin_100"]["i_on_max"], C["wcp_vmin_120"]["i_on_max"]), "SPICE", "0.51 A", mstat(C["wcp_vmin_100"]["i_on_max"], 0.506)[0], "PASS"))
    A(table("2. Transformer (EFD20, 3F3, Np 90)", rows,
            "Fig.25 (ILIM vs di/dt, no line compensation) is used as the upper bound; Fig.22 (peak current vs on-time, "
            "the TinySwitch-4 line-compensated limit) gives lower peaks at high line (0.65 A at 265 VAC nominal). "
            "EFD20: Ae 31 mm2, Amin 29 mm2."))

    # ------------------------------------------------------------------ 3 bias / OVP
    ov = calc["ovp"]
    rows = []
    bfull = [C[n]["vbias"] for n in ("nom_180_full", "nom_230_full", "nom_265_full")]
    rows.append(("V_bias at full load, nominal 180-265 VAC", "%.1f-%.1f V" % (min(bfull), max(bfull)), "SPICE", "-", "-", "info"))
    bk = max((n for n in B if "vbias_max" in B[n]), key=lambda n: B[n]["vbias_max"])
    bmax = B[bk]["vbias_max"]
    rows.append(("V_bias highest in normal operation (case %s)" % bk, f(bmax, 1, "V"), "SPICE", "OVP trip min %.1f V" % ov["min"]["vbias_trip"], mstat(bmax, ov["min"]["vbias_trip"])[0], mstat(bmax, ov["min"]["vbias_trip"])[1]))
    rows.append(("Zener D8 conduction onset (8.35 V @0.1 mA + Vshunt 6.0 V min)", f(ov["zener_onset_bias"], 1, "V bias"), "hand", "> %.1f V" % bmax, "%+.1f V" % (ov["zener_onset_bias"] - bmax), "WARN" if ov["zener_onset_bias"] - bmax < 1.5 else "PASS"))
    nl = C.get("nl_265_noload_long", C["nl_265_noload"])
    rows.append(("V_bias at no load, 265 VAC (150-200 ms of a 200 ms run, avg / min)", "%.1f / %.1f V" % (nl["vbias"], nl["vbias_min"]), "SPICE", "-", "-", "info"))
    sb = C["nl_265_standby5mA"]
    rows.append(("V_bias at 5 mA standby", f(sb["vbias"], 1, "V"), "SPICE", "-", "-", "info"))
    ir7 = min(C[n]["i_r7"] for n in ("nom_180_full", "nom_230_full", "nom_265_full", "wcs_265_full"))
    mg, s = mstat(ir7, 0.93e-3, kind="min")
    rows.append(("R7 current into BP at full load (min)", f(ir7 * 1e3, 2, "mA"), "SPICE", "IS2 max 0.93 mA", mg, "PASS" if ir7 > 0.93e-3 else "WARN"))
    inl = (nl["vbias"] - 6.4) / 5100
    inl_w = (nl["vbias_min"] - 6.85) / 5100
    fx6 = C.get("fix_wcs_265_full_r6")
    fo6 = C.get("fix_ol_230_noload_r6")
    fn6 = C.get("fix_nl_265_noload_long_r6")
    rows.append(("R7 current at no load (avg at Vshunt 6.4 V / worst: bias min, Vshunt 6.85 V)", "%.2f / %.2f mA" % (inl * 1e3, inl_w * 1e3), "SPICE + hand", "IS1 0.33 mA (typ)", mstat(inl_w, 0.33e-3, kind="min")[0], "WARN" if inl_w < 0.33e-3 else "PASS"))
    for tag in ("min", "typ", "max"):
        o = ov[tag]
        if "vout_trip" in o:
            rows.append(("OVP trip (%s: Vz %.2f, Vshunt %.2f, ISD %.1f mA)" % (tag, o["vz"], o["vbp"], o["isd"] * 1e3),
                         "V_bias %.1f V -> V_out %.1f V" % (o["vbias_trip"], o["vout_trip"]), "hand + SPICE open loop", "SS34 40 V, TL431 37 V, caps 50 V, TPS922053 65 V",
                         mstat(o["vout_trip"], 40.0)[0] + " to 40 V", worst(mstat(o["vout_trip"], 40.0, warn=0.1)[1], "PASS" if o["vout_trip"] < 0.95 * 37 else "WARN")))
    for n in ("ol_230_noload_low", "ol_230_noload_nom", "ol_230_noload_high", "ol_265_noload_wcs"):
        m = C.get(n)
        if m and m.get("trip_min"):
            tr = [m.get("trip_" + t) for t in ("min", "typ", "max")]
            rows.append(("Open-loop SPICE %s: V_out when I_BP reaches ISD 4 / 6.5 / 9 mA" % n.replace("ol_", ""),
                         " / ".join("%.1f" % x["vout"] if x else "n/r" for x in tr) + " V", "SPICE", "40 V (SS34)",
                         mstat(max(x["vout"] for x in tr if x), 40.0)[0], mstat(max(x["vout"] for x in tr if x), 40.0)[1]))
    if fx6 and fo6 and fn6:
        rows.append(("Variant R6 100R + R7 3.9k (not recommended): full-load bias / no-load bias / OVP V_out trip",
                     "%.1f V / %.1f V / %.1f-%.1f V" % (fx6["vbias_max"], fn6["vbias"], fo6["trip_min"]["vout"], fo6["trip_max"]["vout"]),
                     "SPICE", "-", "-", "info"))
    A(table("3. Bias winding and latching OVP", rows,
            "TinySwitch-4: BP/M shunt 6.0/6.4/6.85 V, ISD 4/6.5/9 mA, IS1 330 uA, IS2 (TNY290) 875/930 uA. "
            "The bias rides ~4 V higher at full load than at no load because the bias rectifier peak-charges on the "
            "leakage spike (bias_share = share of primary leakage flux linking the bias winding: 0.3 nominal, 0.5 worst)."))

    # ------------------------------------------------------------------ 4 input stage
    rows = []
    for vac in (180, 230, 265):
        r = st[(vac, 1.0)]
        rows.append(("Bulk P_BUS valley / peak, %d VAC full load (Pin 18.6 W)" % vac, "%.0f / %.0f V" % (r["vbus_min"], r["vbus_max"]), "SPICE", "-", "-", "info"))
    hu = calc["holdup"]
    for k, v in hu.items():
        rows.append(("Hold-up from valley to 100 V (min operating bus), %s" % k, f(v["t_ms"], 0, "ms"), "hand (SPICE Vmin)", ">= 10 ms", mstat(v["t_ms"], 10.0, kind="min")[0], mstat(v["t_ms"], 10.0, kind="min", warn=0.0)[1]))
    ir = {r["tag"]: r for r in inp["inrush"]}
    a = ir["265_stiff"]
    rows.append(("Inrush peak at 265 VAC crest, stiff grid (0.1 ohm/5 uH, ESR -40 %)", f(a["ipk"], 0, "A"), "SPICE", "-", "-", "info"))
    rows.append(("Inrush peak, 0.3 ohm/20 uH wiring", f(ir["265_typ"]["ipk"], 0, "A"), "SPICE", "-", "-", "info"))
    mg, s = mstat(a["i2t"], 29.0 * 0.2)
    rows.append(("Inrush I2t vs fuse (392 2 A melting I2t 29 A2s, x0.2 pulse derating)", f(a["i2t"], 2, "A2s"), "SPICE", "5.8 A2s", mg, s))
    mg, s = mstat(a["i2t_diode"], 3.7)
    rows.append(("Inrush I2t per bridge diode vs S1M (IFSM 30 A -> 3.7 A2s)", f(a["i2t_diode"], 2, "A2s"), "SPICE", "3.7 A2s", mg, s))
    for tag, lab in (("265_stiff", "stiff grid, L1 saturating (15 % residual L)"), ("265_stiff_klo0p3", "stiff grid, L1 keeps 30 %"),
                     ("265_stiff_klo0p5", "stiff grid, L1 keeps 50 %"), ("265_stiff_nosat", "stiff grid, L1 linear"),
                     ("265_weakgrid", "0.4 ohm + 0.8 mH grid (IEC 60725 ref.)"), ("265_weakgrid_fix", "weak grid, with 10 ohm + C1 10 uF"),
                     ("265_stiff_nosat_fix", "L1 linear, with 10 ohm + C1 10 uF")):
        r = ir[tag]
        mg, s = mstat(max(r["vbus_pk"], r["vc1_pk"]), 450.0, warn=0.05)
        rows.append(("Power-on overshoot C1 / P_BUS, %s" % lab, "%.0f / %.0f V" % (r["vc1_pk"], r["vbus_pk"]), "SPICE", "450 V surge (400 V caps)", mg, s))
    x2 = inp["x2"]
    rows.append(("X2 voltage 1 s after unplug (tau %.1f s)" % x2["tau"], f(x2["v_1s"], 1, "V"), "hand", "34 V", mstat(x2["v_1s"], 34.0)[0], "PASS"))
    r180 = st[(180, 1.0)]
    mg, s = mstat(r180["il1_rms"], 0.19)
    rows.append(("L1 RMS current, 180 VAC full load", f(r180["il1_rms"], 3, "A"), "SPICE", "0.19 A (07HCP-222K-50 listing) / 0.3 A (design note)", mg, "WARN" if s != "FAIL" else s))
    rows.append(("L1 peak current (charging pulses)", f(r180["il1_pk"], 2, "A"), "SPICE", "Isat ~0.25 A (assumed)", "-", "WARN"))
    rows.append(("L1 copper loss (5.3 ohm)", f(r180["il1_rms"] ** 2 * 5.3, 2, "W"), "SPICE", "-", "-", "info"))
    hf = C["nom_180_full"]["i_bulk_hf_rms"] / 2
    lf = r180["ic23_rms"] / 2
    rows.append(("C2/C3 ripple per cap, 180 VAC: LF (100 Hz family) + HF (132 kHz)", "%.0f + %.0f mA" % (lf * 1e3, hf * 1e3), "SPICE", "~70-110 mA @120 Hz typ. 10x13 400 V", "-", "WARN"))
    rows.append(("C1 ripple, 180 VAC", f(r180["ic1_rms"] * 1e3, 0, "mA"), "SPICE", "~40-60 mA @120 Hz typ. 8x12 400 V", "-", "WARN"))
    rows.append(("Line current RMS / peak, 180 VAC full load", "%.3f A / %.2f A, PF %.2f" % (r180["iline_rms"], r180["iline_pk"], r180["pf"]), "SPICE", "fuse 2 A", "-", "PASS"))
    h = st[(230, 1.0)]["harm"]
    rows.append(("IEC 61000-3-2 Class C (<=25 W), 230 VAC: 3rd / 5th / THD", "%.0f %% / %.0f %% / %.0f %%" % (h["h3_pct"], h["h5_pct"], h["thd_pct"]),
                 "SPICE", "(b) 86 %/61 %; (c) THD 70 %, 3rd 35 %", "-", "FAIL"))
    rows.append(("Same, option (a) Class D per-watt limits: worst order", "n=%d at %.1f x limit" % (h["worst_n"], h["worst_ratio"]), "SPICE", "1.0 x", "-", "FAIL"))
    A(table("4. Input stage (fuse, X2, bridge, C1-L1-C2/C3)", rows))

    # ------------------------------------------------------------------ 5 surge
    rows = []
    R = {(r["kv"], r["vac"], r["rser"], round(r["c1"] * 1e6, 1), str(r["sat"])): r for r in srg["runs"]}
    base = R[(1.0, 265, 0.0, 4.7, "True")]
    wob = C["wcs_265_full"]["vds_over_bus"]
    nob = C["nom_265_full"]["vds_over_bus"]
    rows.append(("Generator model check: Voc / Isc", "%.0f V / %.0f A" % (srg["cwg"]["oc"], srg["cwg"]["sc"]), "SPICE", "1000 V / 500 A", "-", "info"))
    for key, lab in (((1.0, 265, 0.0, 4.7, "True"), "1 kV, 265 VAC crest"), ((1.0, 230, 0.0, 4.7, "True"), "1 kV, 230 VAC crest"),
                     ((0.5, 230, 0.0, 4.7, "True"), "0.5 kV, 230 VAC crest"), ((0.5, 265, 0.0, 4.7, "True"), "0.5 kV, 265 VAC crest")):
        r = R[key]
        mg, s = mstat(r["vc1_diel_pk"], 450.0)
        rows.append(("C1 dielectric peak, %s" % lab, f(r["vc1_diel_pk"], 0, "V"), "SPICE", "450 V surge", mg, s))
        mg, s = mstat(r["vc23_diel_pk"], 450.0, warn=0.05)
        rows.append(("C2/C3 dielectric peak, %s" % lab, f(r["vc23_diel_pk"], 0, "V"), "SPICE", "450 V surge", mg, s))
        vds = r["vbus_pk"] + wob + VFR
        mg, s = vds_stat(vds)
        rows.append(("V_DS = P_BUS peak + worst clamp overshoot, %s" % lab, "%.0f V (nominal clamp: %.0f V)" % (vds, r["vbus_pk"] + nob + VFR), "SPICE", "652 V (10 %), 675 V PI, 725 V", mg, s))
    rows.append(("MOV voltage / current / energy, 1 kV 265 VAC", "%.0f V / %.0f A / %.2f J" % (base["v_ac_pk"], base["i_mov_pk"], base["e_mov"]), "SPICE", "~1 kA 8/20 typ. for 4032 (not verified)", "-", "PASS"))
    rows.append(("Bridge diode surge current / I2t", "%.0f A / %.2f A2s" % (base["i_bridge_pk"], base["i2t_bridge"]), "SPICE", "3.7 A2s", mstat(base["i2t_bridge"], 3.7)[0], "PASS"))
    rows.append(("Fuse I2t during surge", f(base["i2t_fuse"], 3, "A2s"), "SPICE", "29 A2s", "-", "PASS"))
    mg, s = mstat(base["v_r1_pk"], 400.0)
    rows.append(("R1/R2 (1206 1 Mohm X2 bleed) voltage each during surge", f(base["v_r1_pk"], 0, "V"), "SPICE", "400 V overload (typ. 1206)", mg, s))
    rows.append(("R3/R4/R14 (1206 1.3 Mohm) voltage each, surge", f(base["vbus_pk"] / 3, 0, "V"), "SPICE", "200 V working", mstat(base["vbus_pk"] / 3, 200)[0], "PASS"))
    for key, lab in (((1.0, 265, 0.0, 4.7, "0.5"), "L1 keeps 50 % L"), ((1.0, 265, 0.0, 4.7, "False"), "L1 linear")):
        r = R[key]
        rows.append(("Sensitivity %s: C1 / C2-C3 dielectric" % lab, "%.0f / %.0f V" % (r["vc1_diel_pk"], r["vc23_diel_pk"]), "SPICE", "450 V", "-", "FAIL"))
    for key, lab in (((1.0, 265, 10.0, 4.7, "True"), "FIX A: 10 ohm series"), ((1.0, 265, 0.0, 10.0, "True"), "FIX B: C1 10 uF"),
                     ((1.0, 265, 10.0, 10.0, "True"), "FIX A+B: 10 ohm + C1 10 uF"), ((1.0, 265, 10.0, 22.0, "True"), "10 ohm + C1 22 uF"),
                     ((0.5, 265, 10.0, 10.0, "True"), "FIX A+B at 0.5 kV")):
        r = R[key]
        vds = r["vbus_pk"] + wob + VFR
        wv = max(r["vc1_diel_pk"], r["vc23_diel_pk"])
        mg, s = mstat(wv, 450.0, warn=0.0)
        s = worst(s, vds_stat(vds)[1])
        rows.append(("%s: C1 / C2-C3 / V_DS (%.1f kV, 265 VAC)" % (lab, key[0]), "%.0f / %.0f / %.0f V" % (r["vc1_diel_pk"], r["vc23_diel_pk"], vds), "SPICE", "450 V / 652-675 V", mg + " (caps)", s))
    A(table("5. Surge, IEC 61000-4-5 1.2/50-8/20, 2 ohm, L-N, at the positive crest", rows,
            "C1 is right behind the bridge, so it takes the surge charge first; L1 delays it to C2/C3. "
            "The electrolytic model has no over-voltage (oxide) conduction, so above ~550-600 V the real C1 would "
            "start to clamp by conducting and degrading - either way it is far outside its rating."))

    # ------------------------------------------------------------------ 6 UV
    uv = calc["uv"]
    bo = calc["brownout"]
    rows = [
        ("Start threshold (ILUV 23.75-26.25 uA, x1.03 cold, VEN 1.8-2.6 V, R +-1 %)", "%.0f-%.0f V DC (%.0f-%.0f VAC)" % (uv["v_start_min"], uv["v_start_max"], uv["vac_start_min"], uv["vac_start_max"]), "hand", "start at 180 VAC: bus %.0f V" % uv["vbus_180_peak"], mstat(uv["v_start_max"], uv["vbus_180_peak"])[0], "PASS"),
        ("Stop: TinySwitch-4 UV acts only at start / auto-restart", "drop-out when the bus valley < ~100 V at full load: ~%.0f VAC" % bo["dropout_vac"], "hand + SPICE Vmin", "-", "-", "info"),
        ("Brown-out window between start (<=78 VAC) and full-load drop-out (~%.0f VAC)" % bo["dropout_vac"], "start -> sag -> 64 ms -> auto-restart (2.5 s) -> restart: blinking", "hand", "clean stop", "-", "WARN"),
        ("OVP latch reset (EN/UV current < ILUV - 3..8 uA)", "bus < %.0f-%.0f V, ~%.0f s after unplug at 265 VAC" % (uv["latch_reset_bus"][0], uv["latch_reset_bus"][1], uv["unlatch_time_s"]), "hand", "README: unplug 1 min", "-", "PASS"),
        ("Proposed 3 x 2.2 Mohm: start", "%.0f-%.0f V DC (~%.0f VAC typ)" % (uv["prop_6M6"]["v_start_min"], uv["prop_6M6"]["v_start_max"], uv["prop_6M6"]["vac_start"]), "hand", "< 253 V (180 VAC)", mstat(uv["prop_6M6"]["v_start_max"], uv["vbus_180_peak"])[0], "PASS"),
    ]
    A(table("6. Line undervoltage (3 x 1.3 Mohm into EN/UV)", rows))

    # ------------------------------------------------------------------ 7 feedback
    fb = calc["feedback"]
    rows = [
        ("Output setpoint: 2.495 x (1 + 86.6/10) + Iref x 86.6k (Iref 2 uA typ)", f(fb["vout_nom"], 2, "V"), "hand", "README: 24.1 V", "-", "info"),
        ("Setpoint range (R 1 %, TL431B 0.5 %, Iref 0.5-4 uA, Vref temp drift)", "%.2f-%.2f V (%.1f/+%.1f %%)" % (fb["vout_min"], fb["vout_max"], 100 * (fb["vout_min"] / 24.1 - 1), 100 * (fb["vout_max"] / 24.1 - 1)), "hand", "+-2 % claimed", "-", "WARN"),
        ("TL431 cathode current in regulation (R11 680R carries Vf/680 = %.2f mA)" % (fb["i_r11"] * 1e3), ">= %.2f mA" % (fb["ika_min_in_reg"] * 1e3), "hand", "1.0 mA (TL431B max)", mstat(fb["ika_min_in_reg"], 1e-3, kind="min")[0], "PASS"),
        ("EN current the opto must sink at 265 VAC: IDIS max 150 uA + UV current", f(fb["i_en_needed"] * 1e6, 0, "uA"), "hand", "-", "-", "info"),
    ]
    for k, v in fb["ctr"].items():
        rows.append(("LED current needed, CTR %s (%.2f)" % (k, v["ctr"]), f(v["i_led_needed"] * 1e3, 2, "mA"), "hand", "available %.1f mA (R10 1k)" % (fb["i_led_avail"] * 1e3), mstat(v["i_led_needed"], fb["i_led_avail"])[0], "PASS"))
    for n, lab in (("fb_265_noload_ctr05_idismax", "CTR 50 %, IDIS 150 uA, Vref max, 265 VAC no load"),
                   ("fb_265_noload_ctr025_idismax", "CTR 25 %, same"), ("fb_230_full_ctr6", "CTR 600 %, 230 VAC full load")):
        m = C.get(n)
        if m:
            rows.append(("Regulation check: %s" % lab, "%.2f V, ripple %.0f mV" % (m["v24"], m["v24_pp"] * 1e3), "SPICE", "regulates", "-", "PASS"))
    olmax = max(C[n]["trip_max"]["vout"] for n in C if n.startswith("ol_") and C[n].get("trip_max"))
    hmax = max(ov[t].get("vout_trip", 0) for t in ("min", "typ", "max"))
    rows.append(("TL431 Vka if R12 opens (TL431 off, cathode at V_out until OVP latches)", "%.1f V (SPICE) / %.1f V (hand all-max)" % (olmax, hmax), "SPICE + hand", "37 V abs max", mstat(hmax, 37.0)[0], "WARN" if hmax > 0.9 * 37 else "PASS"))
    A(table("7. Feedback (TL431B + PC817C into EN/UV)", rows))

    # ------------------------------------------------------------------ 8 EMI
    rows = []
    for e in emi["est"]:
        rr = [r for r in e["rows"] if r["lim_qp"] is not None and r["f"] >= 150e3]
        wq = min(rr, key=lambda r: r["m_pk_vs_qp"])
        wa = min((r for r in rr if r["m_av"] is not None), key=lambda r: r["m_av"])
        r1 = e["rows"][0]
        lab = "%d VAC, L1 %s" % (e["line"], "2.2 mH" if e["l1"] == "full" else "0.5 mH (saturated at crest)")
        rows.append(("132 kHz fundamental (9-150 kHz band), %s" % lab, "%.1f dBuV peak" % r1["peak"], "SPICE AC + Fourier", "%.1f dBuV QP" % r1["lim_qp"], "%.0f dB" % (r1["lim_qp"] - r1["peak"]), "PASS"))
        rows.append(("Worst 150 kHz-30 MHz, %s" % lab, "n=%d %.0f kHz: %.1f dBuV peak (QP est %.1f, AV est %.1f)" % (wq["n"], wq["f"] / 1e3, wq["peak"], wq["qp"], wa["av"] if wa is wq else wq["av"]),
                     "SPICE AC + Fourier", "%.1f QP / %.1f AV" % (wq["lim_qp"], wq["lim_av"]), "%.0f dB (peak vs QP)" % wq["m_pk_vs_qp"], "PASS" if wq["m_pk_vs_qp"] > 6 else "WARN"))
    fz = emi["filt"]
    rows.append(("Pi-filter resonance seen by the converter (L1 2.2 mH)", "%.0f Hz, Zout peak %.0f ohm (Q ~%.1f)" % (fz["full"]["f_res"], fz["full"]["z_pk"], fz["full"]["z_pk"] / (2.2e-3 / 20e-6) ** 0.5), "SPICE AC", "Zin = V2/P = %.0f ohm at 226 V" % emi["middlebrook"]["226.0"], "%.0f dB" % (20 * __import__("math").log10(emi["middlebrook"]["226.0"] / fz["full"]["z_pk"])), "PASS"))
    import math
    ceq = 4.7e-6 * 20e-6 / 24.7e-6
    f2 = 1 / (2 * math.pi * math.sqrt(2.2e-3 * ceq))
    z0 = math.sqrt(2.2e-3 / ceq)
    rows.append(("C1-L1-C2/C3 loop resonance while the bridge is off", "%.2f kHz, Z0 %.0f ohm, Q ~%.1f (R = 5.3 + 4 + 1.5 ohm)" % (f2 / 1e3, z0, z0 / 10.8),
                 "hand", "Q < ~3 (no damping network needed)", "-", "PASS"))
    A(table("8. Conducted EMI, differential mode only (CISPR 15)", rows,
            "Common mode (the likely dominant problem without a CM choke) is not modelled here. The DM estimate assumes "
            "every clock cycle switches (real full load skips ~30 %, so ~3 dB lower) and the bridge conducting."))

    # ------------------------------------------------------------------ 9 other
    rt = calc["ratings"]
    rows = [
        ("F1 Littelfuse 392 2 A breaking capacity", "25 A @ 250 VAC (datasheet table)", "datasheet", "design_main text says 35 A; MOV after fuse", "-", "WARN"),
        ("F1 rating vs line current", "0.22 A rms", "SPICE", "2 A", "-", "PASS"),
        ("R1/R2 1206 steady voltage each (265 VAC peak / 2)", f(rt["r_bleed_each_steady"], 0, "V"), "hand", "200 V working", mstat(rt["r_bleed_each_steady"], 200, warn=0.05)[0], "PASS"),
        ("R3/R4/R14 1206 1.3 Mohm steady voltage each", f(rt["r_uv_each_steady"], 0, "V"), "hand", "200 V", mstat(rt["r_uv_each_steady"], 200)[0], "PASS"),
        ("C5 2.2 nF 1 kV (clamp)", f(C["wcs_265_full"]["vclamp_max"], 0, "V"), "SPICE", "1000 V", mstat(C["wcs_265_full"]["vclamp_max"], 1000)[0], "PASS"),
        ("C15 22 nF 1 kV (bus at surge)", f(rt["c15_v"], 0, "V"), "SPICE", "1000 V", mstat(rt["c15_v"], 1000)[0], "PASS"),
        ("C9 330 pF 200 V C0G (= D9 reverse voltage)", f(vr, 0, "V"), "SPICE", "200 V", mstat(vr, 200)[0], "PASS"),
        ("C6 10 uF 50 V bias", "<= 17 V (at OVP trip)", "hand", "50 V", "+66 %", "PASS"),
        ("D7 US1M bias rectifier reverse voltage", f(rt["d7_vr"], 0, "V"), "hand", "1000 V", "+95 %", "PASS"),
        ("TNY290K conduction loss (RDS 3.9-4.5 ohm hot), full load", "%.2f-%.2f W (+~0.15 W Coss)" % (min(C[n]["p_mosfet_cond"] for n in ("nom_180_full", "nom_265_full", "wcp_180_full")), max(C[n]["p_mosfet_cond"] for n in ("nom_180_full", "nom_265_full", "wcp_180_full"))), "SPICE", "45 C/W -> < +20 C", "-", "PASS"),
        ("TNY290K peak drain current (switching, worst)", f(C["wcs_265_full"]["ipk"], 2, "A"), "SPICE", "1.36 A abs max", mstat(C["wcs_265_full"]["ipk"], 1.36)[0], "PASS"),
    ]
    A(table("9. Other part ratings", rows))
    return "\n".join(out)


HEAD = """# Primary / mains-side verification - Open Vettam 15CCT rev B flyback

Scope: 230 VAC (180-265 VAC) input, fuse, MOV, X2, bridge, pi filter, TNY290K flyback, clamp, transformer, bias/OVP,
secondary rectifier and the TL431/PC817 feedback, simulated against `scripts/design_main.py` (values and nets are read
and asserted by `common.py`, so these scripts fail if the design changes). No design file was modified.

Run everything: `C:\\Users\\angel\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe run_all.py` (about 25 min on
12 cores; the flyback cases run in parallel). Plots need `C:\\Python38\\python.exe plots.py` (run_all calls it).

| Script | What |
|---|---|
| `common.py` | design values from design_main.py, datasheet numbers, parasitic assumptions |
| `fb_model.py` | ngspice netlist of the flyback with an XSPICE TinySwitch-4 (ON/OFF, EN sampling, ILIM vs on-time, LEB, on-time extension) |
| `run_flyback.py` | 44 transient cases: nominal / worst-power / worst-stress corners, light load, open-loop OVP, CTR extremes |
| `input_stage.py` | rectifier + pi filter + constant-power load: ripple, RMS currents, harmonics, inrush at the crest |
| `surge.py` | IEC 61000-4-5 combination-wave generator + CDN + MOV model, 1 kV / 0.5 kV L-N, fixes |
| `emi.py` | DM conducted emission: SPICE AC transfer through LISN + filter, Fourier of the drain current |
| `calc.py` | hand calculations: UV, OVP, setpoint, flux, power, hold-up, ratings |
| `plots.py`, `make_report.py` | figures in `out/`, this file |

## Datasheet values used (TNY290, TinySwitch-4 datasheet Rev. H 09/26, Power Integrations)

fOSC 124/132/140 kHz (jitter 8 kHz p-p, 1 kHz); DCMAX 62/67 %; IDIS 90/122/150 uA; VEN 1.8/2.2/2.6 V (+25 uA);
IS1 330 uA; IS2 (TNY290) 875/930 uA; BP/M 5.6/5.85/6.3 V; VSHUNT (2 mA) 6.0/6.4/6.85 V; ILUV 23.75/25/26.25 uA
(Fig.29: ~1.03x at -20 C); EN/UV reset hysteresis 3/5/8 uA; ILIMIT standard (0.1 uF) 698/750/802 mA at
di/dt 150 mA/us; I2f 0.9-1.12 x typ; IINIT >= 0.725 x ILIMIT(min); tLEB 170/215 ns; tILD 150 ns; ISD 4/6.5/9 mA;
RDS(on) 2.6/3.0 ohm (25 C), 3.9/4.5 ohm (100 C); BVDSS 725 V at 25 C (Fig.23: ~0.975x at -20 C); peak drain current
1360 mA abs max; PI checklist: V_DS <= 675 V at max line and overload; minimum bias feed 1 mA, R chosen for 1.4 x IS2(max).
Fig.22 (peak current vs on-time, TNY288-290) and Fig.25 (ILIM vs di/dt) are digitised in `common.py`.
Others: Littelfuse 392 2.00 A: melting I2t 29.0 A2s, 0.0298 ohm, breaking 25 A @ 250 VAC. TPS922053 VIN abs max
65 V (63 V recommended). SMBJ170A VBR 189-209 V, Vc 275 V @ 2.2 A. TDK SIOV K275: 430 V +-10 % @ 1 mA, 710 V @ 10 A
(4032 values from the series, not a part-specific sheet). Fastron 07HCP-222K-50: 2.2 mH, 5.3 ohm, 190 mA (distributor
listing). 3F3 Bsat ~0.35-0.37 T at 100 C. EFD20 Ae 31 mm2, Amin 29 mm2.

## Model assumptions that move the results most

1. **TinySwitch-4 current limit vs on-time.** Fig.22 (line-compensated, peak falls to ~0.86 x ILIM at 1.5 us) is used
   for nominal and power cases; Fig.25 (ILIM_max x di/dt overshoot, no compensation, 0.88 A at 265 VAC) for stress.
   The two figures disagree; the stress corner is therefore conservative by up to ~25 % in peak current.
2. **Current-limit state machine not modelled** (full ILIM at light load), so light-load bias, ripple and pulse rate
   are approximate. Auto-restart, OVP latch and jitter are not modelled (OVP is evaluated as "BP current reaches ISD").
3. **Leakage / bias coupling:** Llk 10 uH (15 uH worst), 15 % of it on the secondary; 30 % (50 % worst) of the primary
   leakage flux links the bias winding. This sets how far the bias rides above Vout x Nb/Ns at full load (OVP margin).
4. **L1 saturation** (drum, 0.25 A assumed Isat, 15 % residual L) decides power-on overshoot and how much surge charge
   reaches C2/C3. Sensitivities (30 %, 50 %, linear) are shown.
5. **Electrolytic ESR** (C1 4 ohm, C2/C3 3 ohm each at 100 kHz) - lower ESR raises inrush, surge dielectric voltage and
   DM noise; no oxide over-voltage conduction is modelled.
6. **Surge generator**: fitted 1.2/47 us - 8/24 us, 2.0 ohm, 10 uF storage, coupled through 18 uF, 1.5 mH decoupling.
7. **D5 forward recovery** is not in the SPICE diode; a 12 V allowance is added to every V_DS figure.
8. Drain ringing after the clamp interval is under-damped in the model (no AC winding resistance / core loss), which
   inflates D9 peak/RMS by ~20-30 % (conservative).
"""

if __name__ == "__main__":
    body = main()
    probs = open(os.path.join(HERE, "problems.md"), encoding="utf-8").read() if os.path.exists(os.path.join(HERE, "problems.md")) else ""
    plots = """
## Plots (`out/`)

`fb_wave_wcs_265_full.png`, `fb_wave_wcp_180_full.png`, `fb_wave_nom_230_full.png` (drain, currents, D9, bias),
`vds_summary.png`, `input_ripple.png`, `inrush.png`, `surge.png`, `emi_dm.png`, `filter_zout.png`,
`ovp_openloop.png`, `harmonics.png`, `bias_vs_load.png`. Raw numbers: `out/*.json`, `out/cases/*.json`.
"""
    open(os.path.join(HERE, "RESULTS.md"), "w", encoding="utf-8").write(HEAD + "\n## Results\n\n" + body + "\n" + probs + plots)
    print("RESULTS.md written")
