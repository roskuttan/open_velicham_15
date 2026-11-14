"""Shared constants for the primary-side verification of the Open Vettam rev B flyback.

Every part value used by the simulations is read from scripts/design_main.py (the single source of
truth) and checked here, so a change in the design makes these scripts fail loudly instead of
silently simulating an old circuit.  Datasheet numbers that are not in design_main.py are collected
in DS below, with their source.

Run with KiCad's python (numpy, ngspice).  Plots are made separately with C:\\Python38 (matplotlib).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
HWB = os.path.dirname(SIM)
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, SIM)
sys.path.insert(0, os.path.join(HWB, "scripts"))

import design_main as dm  # noqa: E402  (read-only import, no side effects)

_SI = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6, "R": 1.0}


def parse_value(s):
    """'4.7uF 400V' -> 4.7e-6 ; '86.6k' -> 86600 ; '47R 1W' -> 47 ; '2.2mH' -> 2.2e-3."""
    tok = s.split()[0]
    m = re.match(r"^([0-9]*\.?[0-9]+)([pnumkMR]?)", tok)
    if not m:
        raise ValueError(s)
    return float(m.group(1)) * _SI.get(m.group(2), 1.0)


P = dm.PART


def val(ref):
    return parse_value(P[ref]["value"])


def nets_of(ref):
    return P[ref]["pins"]


# ------------------------------------------------------------------ design values (from design_main)
D = dict(
    CX1=val("CX1"), R1=val("R1"), R2=val("R2"),
    C1=val("C1"), L1=val("L1"), C2=val("C2"), C3=val("C3"),
    C4=val("C4"), R3=val("R3"), R4=val("R4"), R14=val("R14"),
    R5=val("R5"), C5=val("C5"), R6=val("R6"), C6=val("C6"), R7=val("R7"), R8=val("R8"),
    C7=val("C7"), C8=val("C8"), C15=val("C15"),
    R9=val("R9"), C9=val("C9"), C10=val("C10"), C11=val("C11"), L2=val("L2"),
    C12=val("C12"), C13=val("C13"), R10=val("R10"), R11=val("R11"), R12=val("R12"), R13=val("R13"),
)
# parts identified by part number rather than a numeric value
assert P["U1"]["value"] == "TNY290K", P["U1"]["value"]
# FINAL = the rev B design after the surge / harmonics fix (valley fill + Cs, sim/flyback/fixes)
FINAL = "D15" in P
assert P["D6"]["value"] == ("SMBJ150A" if FINAL else "SMBJ170A")
assert P["D8"]["value"] == ("BZT52H-B9V1" if FINAL else "BZT52C9V1")
assert P["D9"]["value"] == "MBRS3200"
assert P["D5"]["value"] == P["D7"]["value"] == "US1M"
assert all(P[r]["value"] == "S1M" for r in ("D1", "D2", "D3", "D4"))
assert P["RV1"]["value"] == "275VAC" and "CU4032K275G2" in P["RV1"]["mpn"]
assert P["F1"]["value"].startswith("T2A")
assert P["U2"]["value"] == "PC817C"

# transformer from the T1 MPN string "Np 90 (45+45 split) / Ns 18 TIW / Nb 9"
_t = P["T1"]["mpn"]
NP = int(re.search(r"Np (\d+)", _t).group(1))
NS = int(re.search(r"Ns (\d+)", _t).group(1))
NB = int(re.search(r"Nb (\d+)", _t).group(1))
AL = float(re.search(r"AL=(\d+)nH", _t).group(1)) * 1e-9
LP_NOM = NP ** 2 * AL
assert (NP, NS, NB) == (90, 18, 9) and abs(LP_NOM - 810e-6) < 1e-9

# topology checks that the netlists below rely on (pin 1 = K for diodes)
assert nets_of("D5") == {"1": "P_CLR", "2": "P_DRAIN"}
assert nets_of("R5")["1"] == "P_CLR" and nets_of("R5")["2"] == "P_CLAMP"
assert nets_of("D6") == {"1": "P_CLAMP", "2": "P_BUS"}
assert nets_of("C5") == {"1": "P_CLAMP", "2": "P_BUS"}
assert nets_of("D8") == {"1": "P_BIAS", "2": "P_OVP"} and nets_of("R8") == {"1": "P_OVP", "2": "P_BP"}
assert nets_of("R7") == {"1": "P_BIAS", "2": "P_BP"}
assert nets_of("L1") == {"1": "P_BUSIN", "2": "P_BUS"}
assert nets_of("C1")["1"] == "P_BUSIN" and nets_of("C2")["1"] == "P_BUS"
assert nets_of("R14")["2"] == "P_EN" and nets_of("R3")["1"] == ("P_PK" if FINAL else "P_BUS")
assert nets_of("U2")["4"] == "P_EN" and nets_of("U2")["3"] == "P_GND"
assert nets_of("T1")["1"] == "P_BUS" and nets_of("T1")["3"] == "P_DRAIN"
assert nets_of("D9") == {"1": "VOUT", "2": "S_A"}
assert nets_of("C7")["1"] == "P_BUS" and nets_of("C8")["2"] == "GND"

R_UV = D["R3"] + D["R4"] + D["R14"]
C_BULK = D["C2"] + D["C3"]
C_OUT = D["C10"] + D["C11"]

# ------------------------------------------------------------------ datasheet data (sources in RESULTS.md)
DS = dict(
    # Power Integrations TNY284-290 (TinySwitch-4) datasheet Rev. H 09/26, TNY290 column
    fosc=(124e3, 132e3, 140e3),          # Hz min/typ/max, jitter 8 kHz p-p at 1 kHz rate
    dcmax=(0.62, 0.67),
    idis=(90e-6, 122e-6, 150e-6),        # EN/UV turn-off threshold current (magnitude)
    ven_in=(1.8, 2.2, 2.6),              # EN/UV voltage with +25 uA into the pin
    ven_out=(0.8, 1.2, 1.6),             # EN/UV voltage with -25 uA out of the pin
    is1=330e-6, is2=(875e-6, 930e-6),    # drain supply current not switching / switching (typ,max)
    vbp=(5.6, 5.85, 6.3), vshunt=(6.0, 6.4, 6.85),
    iluv=(23.75e-6, 25e-6, 26.25e-6),    # line UV start threshold (TJ 25 C), Fig.29: x1.03 at -20 C
    uv_reset_hyst=(3e-6, 5e-6, 8e-6),    # EN/UV reset hysteresis after OVP latch
    ilim=(0.698, 0.750, 0.802),          # standard ILIM (0.1 uF), di/dt = 150 mA/us, TJ 25 C
    ilim_didt_ref=150e3,                 # A/s
    i2f_tol=(0.9, 1.12),                 # I2f = ILIM_typ^2 * fosc_typ * (0.9 .. 1.12)
    iinit_min_frac=0.725,                # IINIT >= 0.725 * ILIM(min)  (TNY288-290)
    tleb=(170e-9, 215e-9), tild=150e-9,
    isd=(4e-3, 6.5e-3, 9e-3),            # BP/M shutdown (OVP latch) threshold current
    rds_on=(2.6, 3.0, 3.9, 4.5),         # 25 C typ/max, 100 C typ/max  [ohm]
    bvdss=725.0, vds_pi_guideline=675.0, # PI checklist: VDS <= 675 V at max line and overload
    bvdss_m20C=0.975,                    # Fig.23: BVDSS normalised ~0.975 at -20 C (read from plot)
    tsd=142.0,
    # Fig.22 (TNY288-290) peak current vs on-time, normalised to ILIM typ: (ton_us, min, typ, max)
    fig22=[(0.5, 0.72, 0.78, 0.83), (1.0, 0.72, 0.78, 0.83), (1.5, 0.81, 0.86, 0.93),
           (2.0, 0.845, 0.905, 0.985), (2.5, 0.87, 0.94, 1.015), (3.0, 0.89, 0.96, 1.035),
           (4.0, 0.915, 0.99, 1.055), (5.0, 0.925, 1.00, 1.065)],
    # Fig.25: normalised ILIM vs normalised di/dt: 1.0 at 1x, ~1.15 at 4x (linear)
    fig25_slope=0.05,
    # ---- others
    smbj170a=dict(vrwm=170.0, vbr=(189.0, 199.0, 209.0), vc=275.0, ipp=2.2, tc=0.001, rth_ja=75.0),
    bzt52c9v1=dict(vz=(8.5, 9.1, 9.6), rz=10.0),
    pc817c_ctr=(2.0, 4.0),               # IF = 5 mA, VCE = 5 V (rank C)
    tl431b=dict(vref=(2.4825, 2.495, 2.5075), ika_min=1e-3, vka_max=37.0),
    s1m=dict(ifsm=30.0, if_av=1.0, vrrm=1000.0),
    us1m=dict(ifsm=30.0, if_av=1.0, trr=75e-9),
    mbrs3200=dict(vrrm=200.0, if_av=3.0),
    fuse392_2a=dict(i2t=29.0, r_cold=0.0298, breaking=25.0),   # Littelfuse 392 2.00 A row
    mov=dict(vv_nom=430.0, vv_tol=0.10, vc=710.0, ic=10.0),    # SIOV K275: VV(1 mA), Vc @ 10 A 8/20
    tps922053_vin_absmax=65.0, tps922053_vin_rec=63.0,
    ss34_vrrm=40.0,
    e_cap_400v_surge=450.0,
    efd20=dict(ae=31e-6, amin=29e-6, le=47e-3),
    f3f3_bsat_100c=0.35,                 # 3F3 at 100 C, ~0.35-0.37 T (Ferroxcube); use the low end
    l1_rating=dict(irms=0.19, isat=0.25, rdc=5.3),   # Fastron 07HCP-222K-50 distributor listing
)


def fig22(ton_us, col):
    """Normalised (to ILIM typ) peak drain current vs on-time from datasheet Fig.22; col 1=min 2=typ 3=max."""
    t = [r[0] for r in DS["fig22"]]
    v = [r[col] for r in DS["fig22"]]
    if ton_us <= t[0]:
        return v[0]
    if ton_us >= t[-1]:
        return v[-1]
    for i in range(len(t) - 1):
        if t[i] <= ton_us <= t[i + 1]:
            return v[i] + (v[i + 1] - v[i]) * (ton_us - t[i]) / (t[i + 1] - t[i])


# ------------------------------------------------------------------ parasitics / model assumptions
A = dict(
    esr_c1=4.0, esl_c1=15e-9,            # 4.7 uF 400 V 8x12 at 100 kHz (no part number given)
    esr_c23=3.0, esl_c23=15e-9,          # each 10 uF 400 V 10x13 at 100 kHz
    c15_eff=12e-9,                       # 22 nF 1 kV X7R 1210 at ~350 V DC bias
    c5_eff=1.8e-9,                       # 2.2 nF 1 kV X7R at ~200 V
    c6_eff=5e-6,                         # 10 uF 50 V X7R 1206 at 12 V
    c24_eff=20e-6,                       # 2x10 uF (C12/13) + 2x10 uF driver inputs + 4.7 uF, X7R 50 V at 24 V
    esr_cout=0.10,                       # each 220 uF 50 V low-ESR (10x12.5) at 100 kHz, 20 C
    l1_rdc=5.3, l1_cpar=20e-12,          # drum, SRF ~ 0.8 MHz (assumed)
    l1_isat=0.25, l1_lsat_frac=0.15,     # soft saturation of the drum core (assumed)
    cx1_esr=0.05, cx1_esl=20e-9,
    rp=1.3, rs=0.12, rb=0.6,             # winding DC+AC resistances
    cw_pri=25e-12, coss=20e-12,          # primary winding capacitance, TNY290 Coss at >100 V (Fig.27)
    l_clamp_loop=25e-9,
    llk_sec_frac=0.15,                   # share of measured leakage sitting on the secondary side
    vfr_us1m=12.0,                       # forward-recovery allowance for D5 (not in SPICE diode model)
    r_line=0.3, l_line=20e-6,            # mains wiring impedance used for inrush
    pout_full=0.65 * 24.1,               # 2 drivers + 3.3 V rail at full brightness, user figure
)


def save_json(name, obj):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(obj, f, indent=1, default=float)


def load_json(name):
    with open(os.path.join(OUT, name)) as f:
        return json.load(f)


_SPICE = []


def spice_init():
    """Import the KiCad ngspice driver and load the XSPICE code models once per process."""
    import spice
    if not _SPICE:
        base = os.path.join(os.path.dirname(spice.KICAD_BIN), "lib", "ngspice")
        for cm in ("analog.cm", "digital.cm"):
            spice.cmd("codemodel " + os.path.join(base, cm).replace("\\", "/"))
        _SPICE.append(spice)
    return spice


if __name__ == "__main__":
    print(json.dumps(D, indent=1))
    print("Np/Ns/Nb", NP, NS, NB, "Lp", LP_NOM, "R_UV", R_UV)
