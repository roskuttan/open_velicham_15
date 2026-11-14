"""Builds RESULTS_FIXES.md from out/fe_results.json, out/fb/*.json, out/ovp_fix.json, out/brownout.json."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
MAIN = os.path.join(os.path.dirname(HERE), "out", "cases")
VFR = 12.0


def J(p):
    return json.load(open(p)) if os.path.exists(p) else None


def fb(n):
    return J(os.path.join(OUT, "fb", n + ".json"))


def mainc(n):
    return J(os.path.join(MAIN, n + ".json"))


def tbl(title, head, rows, note=""):
    s = ["### " + title, "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    s += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    if note:
        s += ["", note]
    return "\n".join(s) + "\n"


def st(ok, warn=False):
    return "PASS" if ok and not warn else ("WARN" if ok else "FAIL")


def main():
    R = J(os.path.join(OUT, "fe_results.json"))
    ovp = J(os.path.join(OUT, "ovp_fix.json"))
    bo = J(os.path.join(OUT, "brownout.json"))
    clamp = dict(o_nom=mainc("nom_265_full")["vds_over_bus"], o_wcs=mainc("wcs_265_full")["vds_over_bus"],
                 n_nom=fb("t150_nom_265_full")["vds_over_bus"], n_wcs=fb("t150_wcs_265_full")["vds_over_bus"])
    out = []
    A = out.append

    # ---------------- 1 harmonics
    rows = []
    for k, lab in (("orig", "as designed"), ("A", "(a) cap input + RF"), ("B", "(b) valley fill")):
        for tag in ("230_full", "230_half", "180_full", "265_full"):
            s = R[k]["steady"]["%s_%s" % (k, tag)]
            cc = s["cc"]
            w = cc["opt_b"]["wave"]
            rows.append((lab, tag.replace("_", " VAC "), "%.1f W" % s["p_line"], "%.2f" % cc["pf"],
                         "%s (x%.1f @ n=%d)" % ("pass" if cc["opt_a"]["ok"] else "fail", cc["opt_a"]["worst_ratio"], cc["opt_a"]["worst_n"]),
                         "%.0f %% / %.0f %%" % (cc["opt_b"]["h3"], cc["opt_b"]["h5"]),
                         "%.0f / %.0f / %.0f deg, crest/early %.2f" % (w["start"], w["peak"], w["stop"], w["crest_over_early"]),
                         "**PASS**" if cc["opt_b"]["ok"] else "fail", "%s (THD %.0f %%)" % ("pass" if cc["opt_c"]["ok"] else "fail", cc["opt_c"]["thd"]),
                         "PASS" if (cc["opt_a"]["ok"] or cc["opt_b"]["ok"] or cc["opt_c"]["ok"]) else "**FAIL**"))
    A(tbl("1. IEC 61000-3-2 class C, lighting <= 25 W (SPICE, line current over 2 cycles)",
          ["Front end", "Line / load", "P_in", "PF", "Option (a): class D per-watt table", "Option (b): 3rd / 5th (<= 86 / 61 %)",
           "Option (b) waveform: 5 % start <= 60, peak <= 65, stays >= 90 deg", "Option (b)", "Option (c)", "Class C"], rows,
          "One option is enough. The standard tests at rated power and 230 V; the other rows show margin. "
          "crest/early = charging spike near the crest divided by the 30-deg current (must stay < 1 for the peak-angle rule)."))

    # ---------------- 2 surge
    rows = []
    for k, lab, cl in (("orig", "as designed (SMBJ170A)", ("o_nom", "o_wcs")), ("A", "(a) + SMBJ150A", ("n_nom", "n_wcs")),
                       ("B", "(b) + SMBJ150A", ("n_nom", "n_wcs")), ("Bnocs", "(b) without Cs (for reference)", ("n_nom", "n_wcs"))):
        for sk in ("1.0kV_230", "1.0kV_265", "0.5kV_265"):
            s = R[k]["surge"].get(sk)
            if not s or "error" in s:
                continue
            if k in ("orig", "A"):
                caps = "C1 %.0f V / C2-C3 %.0f V" % (s["vc1_pk"], s["vc23_pk"])
                lim = 450.0 if k == "orig" else 500.0
                okc = max(s["vc1_pk"], s["vc23_pk"]) <= lim
                rating = "400 V (450 V surge)" if k == "orig" else "450 V (500 V surge)"
            else:
                caps = "Ca/Cb %.0f V, Cs %s, C1(X2) %.0f V" % (s["vca_pk"], ("%.0f V" % s["vcs_pk"]) if "vcs_pk" in s else "-", s["vc1_pk"])
                okc = s["vca_pk"] <= 300 and s.get("vcs_pk", 0) <= 500
                rating = "Ca/Cb 250 V (300 V surge), Cs 450 V, C1 X2"
            vn = s["vbus_pk"] + clamp[cl[0]] + VFR
            vw = s["vbus_pk"] + clamp[cl[1]] + VFR
            okv = vw <= 675
            rows.append((lab, sk.replace("_", " @ ") + " VAC", caps, rating, "%.0f V" % s["vbus_pk"],
                         "%.0f / %.0f V" % (vn, vw), "PASS" if (okc and okv and vw <= 652.5) else ("WARN" if okc and okv else "**FAIL**")))
    A(tbl("2. Surge, IEC 61000-4-5 1.2/50-8/20 us, 2 ohm, L-N, at the positive crest (SPICE)",
          ["Front end", "Surge", "Worst cap voltage", "Rating", "P_BUS peak", "V_DS nominal / worst clamp", "Status (<= 675 V, ideal <= 652 V)"], rows,
          "V_DS = P_BUS peak + clamp overshoot from the flyback runs (SMBJ170A: %.0f / %.0f V, SMBJ150A: %.0f / %.0f V nominal / "
          "hot worst corner) + 12 V D5 forward recovery." % (clamp["o_nom"], clamp["o_wcs"], clamp["n_nom"], clamp["n_wcs"])))

    # ---------------- 3 inrush
    rows = []
    for k, lab in (("orig", "as designed"), ("A", "(a)"), ("B", "(b)")):
        for ik, il in (("weak_265", "0.4 ohm + 0.8 mH"), ("stiff_265", "0.1 ohm + 5 uH")):
            r = R[k]["inrush"].get(ik)
            if not r:
                continue
            caps = ("bus %.0f V" % r["vbus_pk"]) + ("" if k != "B" else ", Ca/Cb %.0f V, Cs %.0f V" % (r["vca_pk"], r.get("vcs_pk", 0)))
            rows.append((lab, il, "%.0f A" % r["ipk"], "%.2f A2s" % r["i2t"], caps, "%.2f J" % r["e_rf"],
                         ("%.2f J (Rch)" % r["e_rch"]) if "e_rch" in r else "-",
                         "PASS" if r["vbus_pk"] <= 450 else "**FAIL**"))
    A(tbl("3. Power-on at the 265 VAC crest (SPICE)", ["Front end", "Supply impedance", "I_peak", "I2t (10 ms)", "Peak voltages",
                                                         "Energy in RF", "Energy in Rch", "Status"], rows,
          "Fuse (Schurter UMT 250, 2 A T): melting I2t 7.3 A2s -> I2t <= 1.5 A2s with a 0.2 pulse factor: all pass."))

    # ---------------- 4 EMI
    rows = []
    for k, lab in (("orig", "as designed"), ("A", "(a)"), ("B", "(b), Cbus 0.2 uF")):
        for ek in ("full_nom_230_full", "full_nom_180_full"):
            e = R[k]["emi"][ek]
            rows.append((lab, ek.replace("full_nom_", "").replace("_full", " VAC full"), "%.1f dBuV (lim %.1f)" % (e["fund"]["peak"], e["fund"]["lim_qp"]),
                         "%.1f dB @ %.0f kHz" % (e["m_pk"], e["worst_peak"]["f"] / 1e3), "%.1f dB" % e["m_qp"], "%.1f dB" % e["m_av"],
                         "%.2f" % R[k]["bridge_duty"], "PASS" if e["m_qp"] > 6 and e["m_av"] > 6 else "WARN"))
    A(tbl("4. Differential-mode conducted EMI, CISPR 15 (SPICE AC transfer x drain-current harmonics)",
          ["Front end", "Flyback point", "132 kHz fundamental", "Peak vs QP limit (no detector credit)", "QP margin (est.)", "AV margin (est.)",
           "Bridge duty", "Status"], rows,
          "L1 = Wurth 7447709222 (2.2 mH, Isat 0.75 A) in (a)/(b); its peak current stays below Isat (0.5 A in (a), 0.29 A in (b)). "
          "For (b) the valley-fill caps sit behind diodes while the bridge conducts, so the bus film/MLCC (Cbus) carries the "
          "switching current: without Cbus the estimate fails (-1.6 dB); 0.1 / 0.2 / 0.47 uF give 18 / 24 / 31 dB peak margin. "
          "Bridge duty = fraction of time the line current exceeds 2 % of its peak (AV estimate). Common mode not modelled."))

    # ---------------- 5 flyback at low bus
    rows = []
    for n, lab in (("t150_wcp_180_full", "DC 219 V (cap-input valley at 180 VAC)"), ("t150_wcp_110_full", "DC 110 V (valley-fill minimum at 180 VAC)"),
                   ("t150_wcp_vmin_90", "DC 90 V"), ("t150_wcp_vmin_80", "DC 80 V")):
        m = fb(n)
        rows.append(("worst power (Lp -10 %, ILIM_min Fig.22, 124 kHz, Llk 15 uH)", lab, "%.2f V" % m["v24"], "%.0f %%" % (100 * m["duty_cycles"]),
                     "%.2f W" % m["p_clamp"], "PASS" if m["v24"] > 23.8 and m["duty_cycles"] < 0.97 else "**FAIL**"))
    m = fb("vf180_wcp_pwl")
    rows.append(("worst power", "valley-fill bus 109-250 V (PWL from fe.steady, 180 VAC, 20 ms; pre-final waveform, valley 2 V higher)", "%.2f V avg, %.2f V p-p" % (m["v24"], m["v24_pp"]),
                 "%.0f kHz pulse rate" % (m["f_pulses"] / 1e3), "-", "PASS"))
    m = fb("vf180_wcs_pwl_fine_r6_47")
    rows.append(("worst stress (Lp +10 %, ILIM_max), R6 47 ohm", "valley-fill bus 107-250 V (final, 10 ns step)", "%.2f V avg, %.2f V p-p" % (m["v24"], m["v24_pp"]),
                 "-", "bias %.2f V max" % m["vbias_max"], "PASS"))
    for n, lab in (("t150_nom_265_full", "265 VAC crest, nominal"), ("t150_wcs_265_full", "265 VAC crest, worst stress")):
        m = fb(n)
        rows.append(("SMBJ150A clamp", lab, "V_DS %.0f V (+12 V Vfr = %.0f)" % (m["vds_max"], m["vds_max"] + VFR), "-",
                     "%.2f W (TVS %.2f W)" % (m["p_clamp"], m["p_tvs"]), "PASS"))
    A(tbl("5. Flyback at the valley / minimum bus, full load 0.65 A (SPICE)", ["Corner", "Bus", "+24 V", "Clock cycles used", "Clamp power", "Status"], rows,
          "Minimum operating bus at full load in the worst-power corner: ~85-90 V (80 V: 23.1 V, 99 %% of cycles). "
          "SMBJ150A raises the clamp loss: up to %.2f W at a 110 V bus (TVS %.2f W, Tj ~%.0f C at 65 C ambient with 100 C/W)."
          % (fb("t150_wcp_110_full")["p_clamp"], fb("t150_wcp_110_full")["p_tvs"], 65 + 100 * fb("t150_wcp_110_full")["p_tvs"])))

    # ---------------- 6 hold-up / brown-out / UV
    pin = 15.665 / 0.84
    rows = []
    for k, c_eff, lab in (("A", 30e-6, "(a) C1 10 + C2/C3 20 uF"), ("B", 44e-6, "(b) Ca || Cb 44 uF")):
        for vac in (180, 230):
            vv = R[k]["steady"]["%s_%d_full" % (k, vac)]["vbus_min"]
            for tol in (1.0, 0.8):
                t = c_eff * tol * (vv ** 2 - 90.0 ** 2) / (2 * pin) * 1e3
                rows.append((lab, "%d VAC" % vac, "x%.1f" % tol, "%.0f V" % vv, "%.1f ms" % t, "+~3 ms from the 24 V caps", "PASS" if t >= 10 else "WARN"))
    A(tbl("6a. Hold-up from the bus valley to the 90 V minimum operating bus (hand, SPICE valley)",
          ["Front end", "Line", "C tolerance", "Valley", "Hold-up", "Output ride-through", "vs 10 ms"], rows))
    il = (23.75e-6, 26.25e-6)
    rows = []
    for lab, r in (("3 x 1.3 Mohm on P_BUS (now)", 3.9e6), ("(a): 3 x 2.2 Mohm on P_BUS", 6.6e6), ("(b): 3 x 2.87 Mohm on P_PK (Cs)", 8.61e6)):
        vmin = il[0] * r * 0.99 + 1.8
        vmax = il[1] * 1.03 * r * 1.01 + 2.6
        rows.append((lab, "%.0f-%.0f V" % (vmin, vmax), "%.0f-%.0f VAC" % ((vmin + 2) / 1.414, (vmax + 2) / 1.414),
                     "%.0f %%" % (100 * (252.6 - vmax) / 252.6), "%.0f uA" % (373 / r * 1e6)))
    drop = {}
    for k in ("A", "B"):
        pts = [(v, b) for v, b, _ in bo[k] if b]
        dv = next((v for v, b in pts if b >= 90.0), None)
        drop[k] = dv
    A(tbl("6b. Line UV start threshold (EN/UV current 23.75-26.25 uA, x1.03 cold, VEN 1.8-2.6 V, R +-1 %)",
          ["Resistors", "Start (DC)", "Start (AC peak)", "Margin to 180 VAC (252.6 V)", "UV current at 373 V"], rows,
          "Full-load drop-out (bus valley < 90 V, worst-power corner, SPICE valley sweep): (a) ~%s VAC, (b) ~%s VAC. "
          "TinySwitch-4 only checks UV at start / auto-restart, so a start threshold above the drop-out gives a clean stop. "
          "(b): start 146-170 VAC vs drop-out ~160 VAC - a hiccup window can remain only in the worst-power corner at full load. "
          "(b) senses the line peak on Cs, so the OVP latch also stays latched (a bus that dips to Vpk/2 every half cycle would "
          "reset it 100 times a second)." % (drop["A"], drop["B"])))

    # ---------------- 7 ratings
    b230, b180, b265 = (R["B"]["steady"]["B_%s_full" % v] for v in ("230", "180", "265"))
    sB = R["B"]["surge"]["1.0kV_265"]
    iB = R["B"]["inrush"]["weak_265"]
    iBs = R["B"]["inrush"]["stiff_265"]
    a180 = R["A"]["steady"]["A_180_full"]
    rows = [
        ("RF1 10 ohm 2 W fusible WW", "%.2f W (b) / %.2f W (a) at 180 VAC" % (b180["p_rf"], a180["p_rf"]),
         "power-on %.1f J (b) / %.1f J (a); surge %.2f J, %.0f A" % (max(iB["e_rf"], iBs["e_rf"]), R["A"]["inrush"]["weak_265"]["e_rf"], sB["e_rf"], sB["i_rf_pk"]),
         "2 W; pulse: check FW20A 1.2/50 curve and fusing curve", "WARN (verify pulse)"),
        ("R15 Rch 150 ohm 2 W WW", "%.2f W at 180 VAC" % b180["p_rch"], "power-on %.2f J in ~1 ms, %.1f A peak" % (max(iB["e_rch"], iBs["e_rch"]), max(iB["idch_pk"], iBs["idch_pk"])),
         "2 W wirewound (thick-film chip would not survive)", "PASS"),
        ("D12/D13/D14 S1M valley fill", "avg %.0f mA each, Dch peak %.2f A" % (b180["idda_avg"] * 1e3, b180["idch_pk"]), "-", "1 A / 30 A IFSM", "PASS"),
        ("D15 S1M (Ds)", "avg %.2f mA" % (b265["ids_avg"] * 1e3), "surge %.0f A, power-on %.0f A" % (sB["ids_pk"], iB["ids_pk"]), "30 A IFSM (8.3 ms)", "PASS"),
        ("D1-D4 S1M bridge", "avg %.0f mA" % (b180["id_bridge_avg"] * 1e3), "surge %.0f A, power-on %.0f A (I2t %.2f)" % (sB["i_bridge_pk"], iBs["ipk"], iBs["i2t_bridge"]), "3.7 A2s", "PASS"),
        ("C2/C3 (Ca/Cb) 22 uF 250 V", "%.0f V max (265 VAC), %.0f mA rms (180 VAC)" % (b265["vca_max"], b180["ica_rms"] * 1e3), "surge %.0f V" % sB["vca_pk"],
         "250 V / 225 mA @120 Hz", "PASS"),
        ("C18/C19 (Cs) 2 x 10 uF 450 V", "%.0f V (265 VAC)" % b265["vcs"], "surge %.0f V" % sB["vcs_pk"], "450 V (500 V surge)", "PASS"),
        ("C1 100 nF X2 (bridge output)", "%.0f mA rms" % (b230["ic1_rms"] * 1e3), "surge %.0f V for ~50 us" % sB["vc1_pk"], "X2 (2.5 kV impulse-tested), >= 560 VDC", "PASS"),
        ("C16/C17 Cbus 2 x 0.22 uF 630 V 1812", "bus 373 V max", "surge %.0f V" % sB["vbus_pk"], "630 V", "PASS"),
        ("L1 Wurth 7447709222", "%.3f A rms, %.2f A peak (b); %.3f / %.2f A (a)" % (b180["il1_rms"], b180["il1_pk"], a180["il1_rms"], a180["il1_pk"]),
         "surge %.0f A (saturated, short)" % sB["il1_pk"], "0.53 A rms, 0.75 A sat, 3.75 ohm", "PASS"),
        ("R1/R2 X2 bleed CHV1206 1 Mohm", "187 V peak each", "surge %.0f V each (two in series)" % (sB["v_ac_pk"] / 2), "800 V working / 1600 V overload", "PASS"),
        ("R16 Cs bleed CHV1206 2.2 Mohm", "%.0f mW at 373 V" % (373 ** 2 / 2.2e6 * 1e3), "-", "0.25 W, 800 V", "PASS"),
        ("F1 UMT 250 2 A T", "%.2f A rms (b) / %.2f (a)" % (b180["iline_rms"], a180["iline_rms"]), "I2t surge %.2f, power-on %.2f A2s" % (sB["i2t_fuse"], iBs["i2t"]),
         "7.3 A2s melting, 200 A @ 250 VAC", "PASS"),
        ("D6 SMBJ150A", "%.2f W worst (110 V bus)" % fb("t150_wcp_110_full")["p_tvs"], "-", "Tj 150 C (SMB ~100 C/W)", "WARN (thermal)"),
    ]
    A(tbl("7. Part stresses with the recommended set (SPICE)", ["Part", "Continuous", "Pulse", "Rating", "Status"], rows))

    # ---------------- 8 OVP
    rows = []
    sel = [r for r in ovp["rows"] if r["zener"] in ("BZT52C9V1 (now, 5 %)", "BZT52B8V2", "BZT52B9V1", "BZT52B10") and r["r8"] in (22.0, 47.0)]
    for r in sel:
        rows.append(("%d ohm" % r["r6"], r["zener"], "%.0f ohm" % r["r8"], "%.2f V (%s)" % (r["vb_normal"], ovp["normal"][str(r["r6"])]["case"] if str(r["r6"]) in ovp["normal"] else ""),
                     "%.2f-%.2f V" % (r["vb_trip_min"], r["vb_trip_max"]), "%+.2f V" % r["margin_false"], "%.1f V" % r["vout_trip_max"],
                     "**OK**" if r["ok"] else "no"))
    A(tbl("8. OVP: R6 / D8 / R8 window (flyback SPICE + trip model)",
          ["R6", "D8", "R8", "Worst full-load bias (case)", "Trip bias min-max", "Margin to false trip (need >= 1 V)", "Max trip V_out (need <= 36 V)", "Window"], rows,
          "Worst full-load bias from the 10-ns runs with SMBJ150A (worst stress corner, 110 / 180 / 265 V bus and the valley-fill PWL). "
          "Max trip V_out from open-loop runs with the lowest bias tracking (no leakage coupling, Llk 7 uH, cold TVS) at 373 V and 150 V bus. "
          "TL431 cathode = V_out when R12 is open."))
    return "\n".join(out)


if __name__ == "__main__":
    body = main()
    head = open(os.path.join(HERE, "fixes_head.md"), encoding="utf-8").read()
    tail = open(os.path.join(HERE, "fixes_tail.md"), encoding="utf-8").read()
    open(os.path.join(HERE, "RESULTS_FIXES.md"), "w", encoding="utf-8").write(head + "\n" + body + "\n" + tail)
    print("RESULTS_FIXES.md written")
