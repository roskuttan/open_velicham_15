"""Shared parameters and device models for the low-voltage verification (sim/lv).

Every number here is either read from scripts/design_main.py / scripts/led_geom.py, or from a
datasheet (source given in the comment), or is an explicit ASSUMPTION (marked as such).
Pure numpy so it runs under KiCad's python and under C:\\Python38.
"""
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
SCRIPTS = os.path.abspath(os.path.join(HERE, "..", "..", "scripts"))

# ----------------------------------------------------------------------------- design values
# (scripts/design_main.py, section 3 / 4, and scripts/led_geom.py)
N_SER, N_PAR = 6, 7                 # 7P6S per channel
R_BAL = 15.0                        # 1206 15R 1 % 0.66 W anti-surge per string (rev B after sim)
R_SENSE = 0.47                      # 1206 0.47R 1 % 0.25 W
L_BUCK = 100e-6                     # Sunlord SWPA6045S101MT
C_OUT_NOM = 2.2e-6                  # 1206 50 V X7R across the string (+24V -> LEDK)
R_BLEED = 100e3                     # +24V -> LEDK
R_UVP1, R_UVP2 = 220e3, 270e3       # LEDK -> UVP -> GND
R_FLT, C_FLT = 100.0, 1e-9          # sense filter
R_COMP, C_COMP, R_DAMP = 100.0, 1e-9, 1e6
F_SW = 400e3                        # RFSET 59k -> 400 kHz (TPS922053 DS Table 7-1)
VIN_NOM = 2.495 * (1 + 86.6 / 10.0)  # TL431 divider R12/R13 -> 24.10 V

# ----------------------------------------------------------------------------- TPS922053 (TI SLVSGG9B, Feb 2025)
TPS = dict(
    vref=0.200, vref_min=0.194, vref_max=0.206,      # V(CSP-CSN), ADIM 100 %
    hd_ratio=0.125, hd_min=0.11875, hd_max=0.13125,  # 12.5 % analog floor (hybrid)
    gm=265e-6, gm_min=205e-6, gm_max=325e-6, icomp=40e-6,
    rdson=0.150,                                      # typ, no max given
    ton_min=100e-9, toff_min=100e-9, pwm_out_on_min=150e-9,
    ilim_min=2.6, ilim_typ=3.0, ilim_max=3.6,
    leak_off_max=15e-6, leak_off_min=10e-6,           # CSP+CSN leakage, VIN=60 V, EN=0
    leak_on_max=31e-6,                                # EN=5 V
    uvp_cv=1.4, uvp_fault=1.0, uvp_recover=1.05,      # V(UVP) thresholds (no tolerance given)
    short_vin_csn=0.75,                               # LED+/LED- short: VIN-VCSN < 750 mV
    csx_fault=0.300,                                  # VCSP-VCSN > 300 mV
    iop=4.6e-3,                                       # operating current at 400 kHz
    theta_ja_wson=47.4,                               # WSON-12, JEDEC 4-layer
    tth_40k=110.0, ttsd=165.0,
    ss_pct=0.07,                                      # spread spectrum +-7 %
)

# ----------------------------------------------------------------------------- LUXEON 2835 HE (DS216 2024-05-13)
LED = dict(
    i_test=0.065, vf_min=2.66, vf_typ=2.71, vf_max=2.76,  # HA35000x1 @65 mA, Tj 25 C (bin K)
    vf_meas_tol=0.10,                                     # Lumileds tester tolerance +-0.1 V
    tc_typ=-1.5e-3, tc_min=-1.0e-3, tc_max=-2.0e-3,      # V/K (25..85 C)
    rth_jsp=10.0,                                         # K/W
    i_max_dc=0.480, i_max_pulse=0.600, tj_max=125.0,
    flux_typ_ww=33.4, flux_min_ww=31.4,                   # L128-3090HA35000K1
    flux_typ_cw=35.0, flux_min_cw=33.0,                   # L128-5090HA35000K1
    eff_ww=189.6, eff_cw=198.7,                           # lm/W at 65 mA, 25 C
)
# relative flux vs current (DS216 table under Fig. 3) and vs Tj (Fig. 2, HE curve, read off)
_FLUX_I = np.array([0.0, 0.030, 0.065, 0.100, 0.150, 0.200])
_FLUX_R = np.array([0.0, 0.47, 1.00, 1.52, 2.23, 2.92])
_FLUX_T = np.array([25.0, 40, 60, 80, 100, 125])
_FLUX_TR = np.array([1.0, 0.985, 0.960, 0.930, 0.898, 0.848])


def flux_rel(i, tj=25.0):
    return np.interp(i, _FLUX_I, _FLUX_R) * np.interp(tj, _FLUX_T, _FLUX_TR)


def _fit_led():
    """Fit Vf = a + b*ln(I) + c*I (one LED, 25 C) to the digitized DS216 Fig. 4c HE curve."""
    d = np.loadtxt(os.path.join(HERE, "he_iv_digitized.csv"), delimiter=",", skiprows=1)
    v, i = d[:, 0], d[:, 1] * 1e-3
    A = np.vstack([np.ones_like(i), np.log(i), i]).T
    coef, *_ = np.linalg.lstsq(A, v, rcond=None)
    resid = v - A @ coef
    return coef, float(np.max(np.abs(resid))), v, i


LED_COEF, LED_FIT_RESID, LED_V_DIG, LED_I_DIG = _fit_led()
_a, _b, _c = LED_COEF
# shift so the model hits exactly Vf_typ at 65 mA (digitizing error is a few mV)
_SHIFT = LED["vf_typ"] - (_a + _b * math.log(0.065) + _c * 0.065)
VT = 0.025852


def vf_led(i, dv=0.0, dT=0.0, tc=LED["tc_max"]):
    """Forward voltage of one LED at current i (A), bin offset dv (V), temperature offset dT (K vs 25 C)."""
    i = np.maximum(i, 1e-12)
    return _a + _SHIFT + _b * np.log(i) + _c * i + dv + tc * dT


def rd_led(i):
    return _b / i + _c


def spice_led_params():
    """Equivalent SPICE diode for ONE LED in the operating range: V = n*Vt*ln(I/Is) + Rs*I."""
    n = _b / VT
    Is = math.exp(-(_a + _SHIFT) / _b)
    return dict(N=n, IS=Is, RS=_c)


# Low-current LED model for the ghost-glow question (ASSUMPTION, not in DS216):
# Vf(1 mA) = 2.48 V (extrapolated from the 48 mA end of Fig. 4c), 119 mV/decade (n = 2) below 1 mA.
LOWI = dict(v1m=2.48, mv_per_dec=0.119)


def i_led_lowcurrent(v):
    return 1e-3 * 10 ** ((np.asarray(v) - LOWI["v1m"]) / LOWI["mv_per_dec"])


# ----------------------------------------------------------------------------- inductor / diode / caps
SWPA6045_101 = dict(L=100e-6, dcr_typ=0.433, dcr_max=0.563, isat=0.95, isat_typ=1.00,
                    irms=0.80, irms_typ=0.88, srf=4.2e6)    # Sunlord spec (dI/L -30 %, dT 40 K)
SWPA4030_100 = dict(L=10e-6, dcr_max=0.130, isat=1.5, irms=1.5)  # distributor data, ASSUMPTION-grade
SS34 = dict(spice="IS=5e-6 RS=0.03 N=1.05 CJO=250p M=0.5 VJ=0.4 BV=40 IBV=1e-3",
            ir25_40v=0.5e-3, ir100_40v=20e-3)   # generic SS34 (onsemi/Vishay class) max leakage
# ceramic DC-bias derating (ASSUMPTION, typical Murata/Samsung curves)
C_OUT_EFF = 1.1e-6                  # 2.2 uF 50 V X7R 1206 at ~17 V
C_IN_EFF = 4.0e-6                   # 10 uF 50 V X7R 1210 at 24 V

# ----------------------------------------------------------------------------- 24 V rail
def vin_corners():
    """24 V rail limits: TL431B (+-0.5 % at 25 C, +-0.75 % over temp incl. drift),
    R12/R13 1 %, opto-loop load regulation (ASSUMPTION 0.5 %), flyback skip-cycle ripple
    (ASSUMPTION 400 mV p-p) and 50 mV harness/plane drop."""
    vref_lo, vref_hi = 2.495 * (1 - 0.0075), 2.495 * (1 + 0.0075)
    r_lo = 86.6 * 0.99 / (10.0 * 1.01)
    r_hi = 86.6 * 1.01 / (10.0 * 0.99)
    v_lo = vref_lo * (1 + r_lo)
    v_hi = vref_hi * (1 + r_hi)
    ripple = 0.400
    return dict(nom=VIN_NOM, dc_min=v_lo, dc_max=v_hi,
                inst_min=v_lo * (1 - 0.005) - ripple / 2 - 0.05,
                inst_max=v_hi + ripple / 2, ripple_pp=ripple)


# ----------------------------------------------------------------------------- NTC Murata NCP18XH103F03RB
# R/R25 table from Murata's NCP18XH103 R-T data (B25/50 = 3380 K, B25/85 = 3435 K)
NTC_T = np.arange(-40, 130, 5.0)
NTC_R = np.array([195.652, 148.171, 113.347, 87.559, 68.237, 53.650, 42.506, 33.892, 27.219,
                  22.021, 17.926, 14.674, 12.081, 10.000, 8.315, 6.948, 5.834, 4.917, 4.161,
                  3.535, 3.014, 2.586, 2.228, 1.925, 1.669, 1.452, 1.268, 1.110, 0.974, 0.858,
                  0.758, 0.672, 0.596, 0.531]) * 1e3


def r_ntc(t):
    return np.exp(np.interp(t, NTC_T, np.log(NTC_R)))


# ----------------------------------------------------------------------------- results bookkeeping
RESULTS = {}


def put(topic, key, value, limit=None, status=None, unit="", note=""):
    RESULTS.setdefault(topic, []).append(dict(key=key, value=value, limit=limit, status=status,
                                              unit=unit, note=note))


def save_results(name):
    with open(os.path.join(OUT, name + ".json"), "w") as f:
        json.dump(RESULTS, f, indent=1, default=float)


def fmt(x, nd=3):
    if isinstance(x, (float, np.floating)):
        return ("%." + str(nd) + "g") % x
    return str(x)
