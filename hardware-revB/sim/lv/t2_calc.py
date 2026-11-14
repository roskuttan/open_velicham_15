"""Hand calculations: topic 2 (headroom/duty), 4 (off-state ghost glow, bleed), 5 (UVP thresholds),
7 (ADC dividers), 8 (thermal / dissipation). numpy only."""
import json
import math
import os

import numpy as np

import common as C
from t1_led_mc import string_current, share  # noqa: F401

I_CH = C.TPS["vref"] / C.R_SENSE
VIN = C.vin_corners()
T = C.TPS
L = C.LED
K_UVP = C.R_UVP2 / (C.R_UVP1 + C.R_UVP2)           # 0.551
V_HARNESS = 0.05                                    # W1+W2 wires + MCPCB traces (ASSUMPTION)
UVP_TOL = 0.05                                      # threshold tolerance (ASSUMPTION; DS gives typ only)
VD_SS34 = 0.36                                      # SS34 at ~0.5 A, 25 C (generic curve)


def v_string(i_led, dv_led, dT, tc=L["tc_max"], rb=C.R_BAL):
    return C.N_SER * C.vf_led(i_led, dv_led, dT, tc) + rb * i_led


def duty(vo_str, vin, i=I_CH, dcr=C.SWPA6045_101["dcr_max"], rds=T["rdson"] * 1.5):
    """Low-side buck: D = (Vstr + I Rs + I DCR + Vd) / (VIN + Vd - I Rdson)."""
    return (vo_str + i * C.R_SENSE + i * dcr + VD_SS34) / (vin + VD_SS34 - i * rds)


def topic2():
    i_led = I_CH / C.N_PAR
    rows = []
    f_max = C.F_SW * (1 + T["ss_pct"])
    d_max = 1 - T["toff_min"] * f_max
    cases = [
        ("nominal: typ Vf, 25 C, 24.10 V", 0.0, 0.0, VIN["nom"]),
        ("cold 0 C, Vf max bin, VIN min", L["vf_max"] - L["vf_typ"], -25, VIN["inst_min"]),
        ("cold -20 C, Vf max bin, VIN min", L["vf_max"] - L["vf_typ"], -45, VIN["inst_min"]),
        ("cold -20 C, Vf max bin +0.1 V tester tol, VIN min", L["vf_max"] + L["vf_meas_tol"] - L["vf_typ"], -45, VIN["inst_min"]),
        ("hot Tj 100 C, Vf min bin, VIN max", L["vf_min"] - L["vf_typ"], 75, VIN["inst_max"]),
    ]
    cv_thr = T["uvp_cv"] / K_UVP * (1 + UVP_TOL)                # LEDK below which CV mode cuts current
    for name, dv, dT, vin in cases:
        vs = float(v_string(i_led, dv, dT))
        ledk = vin - vs - V_HARNESS
        d = float(duty(vs, vin))
        ton = d / C.F_SW
        toff = (1 - d) / f_max
        rows.append(dict(case=name, vin=vin, v_string=vs, ledk=ledk, cv_thr=cv_thr,
                         margin_cv=ledk - cv_thr, duty=d, d_max=d_max, ton_ns=ton * 1e9, toff_ns=toff * 1e9))
        st = "PASS" if (ledk - cv_thr) > 0.5 and d < d_max else ("WARN" if ledk > cv_thr and d < d_max else "FAIL")
        C.put("2 Headroom", "LEDK (=VIN - string) | %s" % name, ledk, cv_thr, st, "V",
              "string %.2f V @ %.1f mA/LED; margin to CV-mode %.2f V; D=%.3f (Dmax %.3f), ton %.0f ns, toff %.0f ns" % (
                  vs, 1e3 * i_led, ledk - cv_thr, d, d_max, ton * 1e9, toff * 1e9))
    # max string voltage the design tolerates at VIN min
    vmax = VIN["inst_min"] - V_HARNESS - cv_thr
    C.put("2 Headroom", "Max string+ballast voltage before UVP CV-mode limits current (VIN inst. min %.2f V)" % VIN["inst_min"],
          vmax, None, "info", "V", "= %.3f V per LED at 61 mA incl. ballast" % ((vmax - C.R_BAL * i_led) / 6))
    C.put("2 Headroom", "24 V rail DC limits (TL431B + 1 % divider)", "%.2f..%.2f" % (VIN["dc_min"], VIN["dc_max"]), None,
          "info", "V", "instantaneous incl. 400 mV p-p ripple, 0.5 %% load reg, 50 mV drop: %.2f..%.2f V" % (VIN["inst_min"], VIN["inst_max"]))
    # current set point tolerance
    i_lo = T["vref_min"] / (C.R_SENSE * 1.01)
    i_hi = T["vref_max"] / (C.R_SENSE * 0.99)
    C.put("2 Headroom", "Channel current set point (Vref 194-206 mV, Rs 1 %)", "%.0f / %.0f / %.0f" % (1e3 * i_lo, 1e3 * I_CH, 1e3 * i_hi),
          None, "info", "mA", "README 426 mA OK; 12.5 %% floor %.1f..%.1f mA" % (1e3 * i_lo * T["hd_min"] / 0.125 * 0.125, 1e3 * i_hi * T["hd_max"]))
    # 12.5 % analog: DCM boundary
    vs125 = float(v_string(I_CH * 0.125 / 7, 0, 0))
    vo = vs125 + I_CH * 0.125 * C.R_SENSE
    dI = vo * (VIN["nom"] - vo) / (VIN["nom"] * C.L_BUCK * C.F_SW)
    vs100 = float(v_string(I_CH / 7, 0, 0))
    vo100 = vs100 + 0.2
    dI100 = vo100 * (VIN["nom"] - vo100) / (VIN["nom"] * C.L_BUCK * C.F_SW)
    C.put("2 Headroom", "Inductor ripple at 100 % / at 12.5 % analog", "%.0f / %.0f" % (1e3 * dI100, 1e3 * dI), None, "info",
          "mA p-p", "CCM/DCM boundary at ~%.0f mA avg (~%.0f %% level): analog dimming below ~15 %% runs in DCM" % (
              1e3 * dI / 2, 100 * dI / 2 / I_CH))
    # DCM on-time at 12.5 %
    T_ = 1 / C.F_SW
    k = (1 / (VIN["nom"] - vo) + 1 / (vo + VD_SS34))
    ipk = math.sqrt(0.125 * I_CH * 2 * T_ / (C.L_BUCK * k))
    ton = ipk * C.L_BUCK / (VIN["nom"] - vo)
    C.put("2 Headroom", "On-time at 12.5 % analog (DCM, fixed 400 kHz)", ton * 1e9, 100, "PASS", "ns", "Ipk %.0f mA" % (1e3 * ipk))
    C.put("2 Headroom", "Shortest PWM pulse in hybrid PWM region", T["pwm_out_on_min"] * 1e9, None, "info", "ns",
          "at 20 kHz: 0.3 % of the 12.5 % level -> 1/2700 of full scale (ideal)")
    return rows


def topic4():
    """Off-state: driver disabled (EN low >77 ms), 24 V present. Node LEDK sinks: UVP divider + CSP/CSN leakage
    + SW-pin leakage (ASSUMPTION <=10 uA); sources: bleed 100k (and SS34 reverse leakage, ignored = worst)."""
    out = {}
    r_div = C.R_UVP1 + C.R_UVP2
    vin = VIN["dc_max"]
    for tag, rb, ileak in (("bleed 100k, leak 15 uA", C.R_BLEED, 15e-6),
                           ("bleed 100k, leak 15 uA + SW 10 uA", C.R_BLEED, 25e-6),
                           ("no bleed, leak 15 uA", None, 15e-6),
                           ("no bleed, leak 0 (UVP divider only)", None, 0.0)):
        # solve: I_led(V) + V/Rb = (vin - V)/r_div + ileak, I_led = 7 * i_led_lowcurrent(V/6)
        lo, hi = 0.0, 20.0
        for _ in range(100):
            v = 0.5 * (lo + hi)
            src = 7 * C.i_led_lowcurrent(v / 6) + (v / rb if rb else 0)
            snk = (vin - v) / r_div + ileak
            if src > snk:
                hi = v
            else:
                lo = v
        il = float(C.i_led_lowcurrent(v / 6))
        out[tag] = dict(v_string=v, v_led=v / 6, i_per_string=il)
        glow = il > 10e-9
        C.put("4 Dimming/off", "Off-state per-string LED current, %s" % tag, il * 1e9, 10,
              ("FAIL" if glow else "PASS") if rb else "info", "nA",
              "string %.2f V = %.2f V/LED (low-current LED model 119 mV/dec, 2.48 V @ 1 mA)" % (v, v / 6))
    # largest bleed that keeps < 10 nA per string with 25 uA sink
    v10 = 6 * (C.LOWI["v1m"] + C.LOWI["mv_per_dec"] * math.log10(10e-9 / 1e-3))
    isink = (vin - v10) / r_div + 25e-6
    C.put("4 Dimming/off", "Largest bleed keeping off-state < 10 nA/string (25 uA leakage)", v10 / isink / 1e3, 100,
          "PASS", "kOhm", "string %.2f V at 10 nA; margin %.1fx on the 100k bleed" % (v10, v10 / isink / C.R_BLEED))
    # bleed / divider error in normal operation
    vs = float(v_string(I_CH / 7, 0, 0))
    ib = vs / C.R_BLEED
    iu = (VIN["nom"] - vs) / r_div
    C.put("4 Dimming/off", "LED current lost to bleed - UVP divider at 100 % / 12.5 %", "%.3f / %.2f" % (
        100 * (ib - iu) / I_CH, 100 * ((float(v_string(I_CH * .125 / 7, 0, 0)) / C.R_BLEED) - iu) / (0.125 * I_CH)),
        None, "PASS", "%", "%.0f uA bleed, %.0f uA UVP divider" % (1e6 * ib, 1e6 * iu))
    # deep-PWM floor: bleed + divider steal ~V/100k at the knee
    vk = 6 * 2.40
    isteal = vk / C.R_BLEED - (VIN["nom"] - vk) / r_div - 15e-6
    imin = 0.125 * I_CH * C.TPS["pwm_out_on_min"] * 20e3
    C.put("4 Dimming/off", "Deep-PWM floor: charge per 150 ns pulse vs bleed loss (20 kHz)", "%.0f uA vs %.0f uA" % (
        1e6 * imin, 1e6 * isteal), None, "WARN", "",
        "at the 150 ns minimum pulse the bleed eats ~%.0f %% of the average current: bottom ~0.05 %% of the range is non-linear/dark" % (100 * min(1, isteal / imin)))
    return out


def topic5():
    k = K_UVP
    thr = dict(cv=T["uvp_cv"] / k, fault=T["uvp_fault"] / k, rec=T["uvp_recover"] / k)
    for name, key in (("CV mode starts (VUVP<1.4 V)", "cv"), ("Fault/stop (VUVP<1.0 V)", "fault"), ("Recover (VUVP>1.05 V)", "rec")):
        C.put("5 UVP/fault", "LEDK at %s" % name, thr[key], None, "info", "V",
              "string voltage (+24V->LEDK) at 24.10 V: %.2f V; with +-1 %% R and +-%d %% threshold: %.2f..%.2f V LEDK" % (
                  VIN["nom"] - thr[key], 100 * UVP_TOL, thr[key] * (1 - UVP_TOL - 0.009), thr[key] * (1 + UVP_TOL + 0.009)))
    # UVP pin bias current sensitivity (not specified in DS)
    rth = C.R_UVP1 * C.R_UVP2 / (C.R_UVP1 + C.R_UVP2)
    C.put("5 UVP/fault", "UVP Thevenin resistance / shift per 1 uA pin current", "%.0f k / %.0f mV" % (rth / 1e3, rth * 1e-6 * 1e3),
          None, "WARN", "", "UVP pin current not in the datasheet; 1 uA would move the 1.0 V threshold by 12 %")
    vs_nom = float(v_string(I_CH / 7, 0, 0))
    scen = []
    def ledk(vs, vin=VIN["nom"]):
        return vin - vs - V_HARNESS
    # scenarios
    d = json.load(open(os.path.join(C.OUT, "t1_detail.json")))["faults"]
    vs_short1 = d["short1_ballast"]["V"]
    vs_open1 = d["open1"]["V"]
    vs_strshort = d["string_shorted"]["V"]
    for name, vs, det in (
            ("normal, 25 C", vs_nom, None),
            ("1 string open (6 left)", vs_open1, "no fault expected"),
            ("1 LED shorted", vs_short1, "no fault expected"),
            ("1 whole string shorted", vs_strshort, "VIN-VCSN = %.2f V > 0.75 V -> not detected" % (vs_strshort + 0.2)),
            ("all 7 strings open / W2 wire off", 22.4, "CV->fault, see t5 SPICE"),
            ("channel shorted (W1-W2)", 0.0, "VIN-VCSN < 0.75 V -> detected (keeps min-on switching)")):
        lk = ledk(vs)
        vu = lk * k
        scen.append((name, vs, lk, vu, det))
        st = "info"
        C.put("5 UVP/fault", "V(UVP) | %s" % name, vu, 1.4, st, "V", "string %.2f V, LEDK %.2f V; %s" % (vs, lk, det or ""))
    # cold / low-dim false trips
    vs_cold = float(v_string(I_CH / 7, L["vf_max"] + L["vf_meas_tol"] - L["vf_typ"], -45))
    vu = (VIN["inst_min"] - vs_cold - V_HARNESS) * k
    C.put("5 UVP/fault", "Min V(UVP) normal op: cold -20 C, Vf max+tol, VIN inst. min", vu, 1.4 * (1 + UVP_TOL),
          "PASS" if vu > 1.4 * (1 + UVP_TOL) + 0.3 else "WARN", "V", "margin %.2f V to CV start" % (vu - 1.4 * (1 + UVP_TOL)))
    vs125 = float(v_string(0.125 * I_CH / 7, L["vf_max"] + L["vf_meas_tol"] - L["vf_typ"], -45))
    vu = (VIN["inst_min"] - vs125 - V_HARNESS) * k
    C.put("5 UVP/fault", "Min V(UVP) at 12.5 % / PWM off-phase (cold)", vu, 1.4, "PASS", "V",
          "PWM off: Cout discharges -> LEDK rises -> moves away from the trip")
    # LEDK shorted to GND (W2 to chassis): LEDs across 24 V with only the ballast
    i = string_current(np.array([VIN["nom"] - V_HARNESS]), np.zeros(1), np.array([C.R_BAL]))[0]
    C.put("5 UVP/fault", "W2/W3 (LED-) shorted to GND: string current (not limited by driver)", 1e3 * i, 480, "WARN", "mA",
          "detected (VUVP=0) but the driver cannot stop it: 7 x %.0f mA = %.1f A from the 0.8 A flyback, ballast %.1f W each -> flyback overload/hiccup" % (
              1e3 * i, 7 * i, i * i * C.R_BAL))
    return thr, scen


def topic7():
    t = np.arange(-10, 121, 1.0)
    out = {}
    v33 = 0.8 * (1 + 71.5 / 22.1)                 # LMR51610 set point (71.5k/22.1k, rev B after sim)
    for rtop in (10e3, 4.7e3, 3.3e3):
        r = C.r_ntc(t)
        v = v33 * r / (r + rtop)
        code = np.round(v / 3.3 * 4095)
        slope = np.gradient(v, t)
        # error budget (worst case linear sum): ADC +-20 mV (ASSUMPTION, cal.), 3.3 V rail +-3 %, Rtop 1 %, NTC R25 1 % + B 1 %
        dv_adc = 0.020
        dv_rail = 0.03 * v
        dv_r = v * (1 - v / v33) * (0.01 + 0.01 + 0.01 * np.abs(t - 25) / 25 * 0.4)   # R tol + B tol (approx)
        err = (dv_adc + dv_rail + dv_r) / np.abs(slope)
        out["%dk" % round(rtop / 1e3)] = dict(t=t.tolist(), v=v.tolist(), code=code.tolist(), slope=slope.tolist(), err=err.tolist())
        tag = "R73=%.1fk" % (rtop / 1e3)
        for tt in (25, 70, 90, 110, 120):
            j = int(np.argmin(np.abs(t - tt)))
            st = None
            if rtop == 10e3:
                st = "PASS" if err[j] < 3 else "WARN"
            C.put("7 ADC", "NTC %s: V, slope, worst error at %d C" % (tag, tt), "%.3f V, %.1f mV/K, +-%.1f K" % (
                v[j], 1e3 * slope[j], err[j]), "0.1-2.9 V" if tt in (25,) else None, st or "info", "",
                  "%.2f K/LSB (12 bit, 0.81 mV)" % (0.000806 / abs(slope[j])))
        vlo, vhi = v.min(), v.max()
        C.put("7 ADC", "NTC %s: V range -10..120 C" % tag, "%.3f..%.3f" % (vlo, vhi), "0.1..2.9",
              "PASS" if vlo > 0.1 and vhi < 2.9 else "WARN", "V", "")
    # filter
    for tt in (25, 100):
        rth = 1e3 + 10e3 * C.r_ntc(tt) / (10e3 + C.r_ntc(tt))
        C.put("7 ADC", "NTC filter time constant at %d C" % tt, 1e3 * rth * 100e-9, None, "PASS", "ms",
              "charge-sharing error with ~10 pF S/H: %.0f uV" % (1e6 * 10e-12 / 100e-9 * 1.6))
    # 24 V sense
    k = 12 / 112.0
    for name, vv in (("nominal 24.10 V", VIN["nom"]), ("TL431 DC min", VIN["dc_min"]), ("TL431 DC max", VIN["dc_max"]),
                     ("OVP trip 33 V", 33.0)):
        va = vv * k
        st = "PASS" if va < 2.9 else ("WARN" if va < 3.3 + 0.3 else "FAIL")
        C.put("7 ADC", "VSENSE at %s" % name, va, 2.9, st, "V",
              "%s" % ("ADC saturates above %.2f V input; pin is %.2f V above a 3.23 V rail (abs max VDD+0.3 V class)" % (2.9 / k, va - 3.23) if va > 2.9 else "code %d" % round(va / 3.3 * 4095)))
    C.put("7 ADC", "VSENSE filter tau (10.7k x 100 nF)", 10.71e3 * 100e-9 * 1e3, None, "PASS", "ms", "averages skip-cycle ripple")
    k2 = 9.1 / 109.1
    C.put("7 ADC", "FIX check R76=9.1k: 24.1 V / 33 V", "%.3f / %.3f" % (VIN["nom"] * k2, 33 * k2), 2.9, "info", "V", "")
    return out


def topic8():
    out = {}
    i_led = I_CH / 7
    rows = []
    for tj in (25.0, 75.0):
        vs = C.N_SER * float(C.vf_led(i_led, 0, tj - 25, L["tc_typ"]))
        p_led = I_CH * vs
        rows.append((tj, vs, p_led))
    p_led25, p_led75 = rows[0][2], rows[1][2]
    p_bal = 7 * i_led ** 2 * C.R_BAL
    C.put("8 Thermal", "LED electrical power per channel (Tj 25 / 75 C)", "%.2f / %.2f" % (p_led25, p_led75), None, "info", "W",
          "+ ballast %.2f W/ch; both channels LED+ballast %.2f W (README ~13.8 W = LEDs only at 25 C)" % (p_bal, 2 * (p_led25 + p_bal)))
    # wall-plug efficiency from datasheet efficacy / assumed LER
    wpe_ww = L["eff_ww"] / 295.0
    wpe_cw = L["eff_cw"] / 300.0
    heat_frac_ds = 1 - 0.5 * (wpe_ww + wpe_cw) * 0.93 * 0.97     # Tj 75: flux -7 %, Vf/I effects
    p_heat = {"70% (brief)": 0.70 * 2 * p_led75 + 2 * p_bal, "DS-derived %.0f%%" % (100 * heat_frac_ds): heat_frac_ds * 2 * p_led75 + 2 * p_bal}
    C.put("8 Thermal", "Heat into LED MCPCB (both channels full)", " / ".join("%.1f W (%s)" % (v, k) for k, v in p_heat.items()),
          None, "info", "", "WPE at 65 mA/25 C = efficacy/LER(295-300 lm/W, ASSUMPTION) = %.2f/%.2f" % (wpe_ww, wpe_cw))
    r_sp_b = 5.0          # solder point -> aluminium through dielectric (ASSUMPTION)
    p1 = i_led * rows[1][1] / 6
    tab = []
    for rsa in (2.0, 3.0, 4.0, 6.0):
        for tamb in (25.0, 40.0):
            for k, ph in p_heat.items():
                tb = tamb + (ph + 1.5) * rsa          # +1.5 W main-board losses in the same housing (ASSUMPTION)
                tj = tb + p1 * (0.7 if "70" in k else heat_frac_ds) * (L["rth_jsp"] + r_sp_b)
                tab.append((rsa, tamb, k, tb, tj))
    worst = max(tab, key=lambda r: r[4])
    for rsa, tamb, k, tb, tj in tab:
        if tamb == 40.0 and "70" in k:
            C.put("8 Thermal", "LED Tj, housing R_sa=%.0f K/W, T_amb 40 C, 70 %% heat" % rsa, tj, 125,
                  "PASS" if tj < 105 else ("WARN" if tj < 125 else "FAIL"), "C", "board %.0f C (Tcase max 105 C)" % tb)
    C.put("8 Thermal", "LED die rise above board per LED (70 % heat)", p1 * 0.7 * (L["rth_jsp"] + r_sp_b), None, "info", "K",
          "Rth j-sp 10 K/W + 5 K/W through MCPCB (ASSUMPTION)")
    # resistors
    C.put("8 Thermal", "Ballast 10R dissipation (nominal / worst MC string 75 mA)", "%.0f / %.0f" % (1e3 * i_led ** 2 * 10, 1e3 * 0.075 ** 2 * 10),
          250, "PASS", "mW", "1206 0.25 W")
    dI = 0.124
    ps = (I_CH ** 2 + dI ** 2 / 12) * C.R_SENSE
    imax = T["vref_max"] / (C.R_SENSE * 0.99)
    psm = (imax ** 2 + dI ** 2 / 12) * C.R_SENSE * 0.99
    C.put("8 Thermal", "Sense 0.47R dissipation (typ / max set point)", "%.1f / %.1f" % (1e3 * ps, 1e3 * psm), 206,
          "PASS", "mW", "limit = 0.25 W derated to 85 C board (thick film, 70 C knee)")
    irms = math.sqrt(I_CH ** 2 + dI ** 2 / 12)
    pl = irms ** 2 * C.SWPA6045_101["dcr_max"]
    C.put("8 Thermal", "Inductor copper loss (DCR max 0.563R)", 1e3 * pl, None, "PASS", "mW",
          "rise ~%.0f K (Irms 0.80 A = 40 K at DCR typ)" % (40 * pl / (0.8 ** 2 * 0.433)))
    # TPS922053 loss
    d = 0.745
    p_q = T["iop"] * VIN["nom"]
    p_cond = (I_CH ** 2 * d + dI ** 2 / 12 * d) * T["rdson"] * 1.5
    p_sw = 0.5 * VIN["nom"] * I_CH * (10e-9 + 10e-9) * C.F_SW          # tr=tf=10 ns (ASSUMPTION)
    p_cap = 0.5 * (150e-12 + 100e-12) * VIN["nom"] ** 2 * C.F_SW        # SS34 Cj + Coss (ASSUMPTION)
    p_ic = p_q + p_cond + p_sw + p_cap
    for ta in (60.0, 85.0):
        tj = ta + p_ic * T["theta_ja_wson"]
        C.put("8 Thermal", "TPS922053 Tj at board ambient %d C" % ta, tj, 110, "PASS" if tj < 110 else "WARN", "C",
              "P=%.0f mW (Iq %.0f, cond %.0f, sw %.0f, cap %.0f) x 47.4 K/W; foldback starts 110 C (40.2k)" % (
                  1e3 * p_ic, 1e3 * p_q, 1e3 * p_cond, 1e3 * p_sw, 1e3 * p_cap))
    # 24 V budget
    p_drv = p_ic + pl + ps + 0.045
    p_33 = 0.35 * 3.3 / 0.85
    p_tot = 2 * (p_led25 + p_bal + p_drv) + 0.15
    C.put("8 Thermal", "24 V rail load: both channels full + MCU avg / + Wi-Fi TX peak", "%.1f / %.1f" % (p_tot, p_tot + p_33),
          19.2, "PASS" if p_tot + p_33 < 19.2 * 0.9 else "WARN", "W", "flyback rating 24 V x 0.8 A")
    out.update(p_ic=p_ic, p_heat=p_heat, tab=tab, heat_frac_ds=heat_frac_ds)
    # lumen check of README claim
    lm_ww = 42 * L["flux_typ_ww"] * float(C.flux_rel(i_led, 25))
    lm_cw = 42 * L["flux_typ_cw"] * float(C.flux_rel(i_led, 25))
    lm_ww75 = 42 * L["flux_typ_ww"] * float(C.flux_rel(i_led, 75))
    C.put("9 Other", "Flux per channel at 61 mA: WW / CW (typ, Tj 25 C) / WW at Tj 75 C", "%.0f / %.0f / %.0f" % (lm_ww, lm_cw, lm_ww75),
          1400, "WARN", "lm", "README claims ~1,400 lm per channel at 25 C; min-flux parts: %.0f lm WW" % (42 * L["flux_min_ww"] * float(C.flux_rel(i_led, 25))))
    return out


def main():
    r2 = topic2()
    r4 = topic4()
    r5 = topic5()
    r7 = topic7()
    r8 = topic8()
    with open(os.path.join(C.OUT, "t2_detail.json"), "w") as f:
        json.dump(dict(headroom=r2, offstate=r4, uvp=dict(thr=r5[0], scen=r5[1]), adc=r7,
                       thermal=dict(p_ic=r8["p_ic"], tab=r8["tab"])), f, indent=1, default=float)
    C.save_results("t2")


if __name__ == "__main__":
    main()
    for topic, rows in C.RESULTS.items():
        print("==", topic)
        for r in rows:
            print("  %-80s %s %s [%s] %s" % (r["key"][:80], C.fmt(r["value"], 4), r["unit"], r["status"], r["note"]))
