"""Parametric mains front end for the fix study (SPICE via KiCad ngspice).

Topology 'a' (capacitor input, as now + fixes):
    L -> F1 -> MOV/X2/bleed (node aclf) -> RF -> bridge -> C1 (busin) -> L1 -> P_BUS: C2||C3 (bulk)
Topology 'b' (passive valley-fill):
    ... RF -> bridge -> C1 small film (busin) -> L1 -> P_BUS: Cbus film + valley fill:
        Ca: P_BUS(+) .. VA(-)      Dch: VA -> Rch -> VB (series charge)     Cb: VB(+) .. P_GND(-)
        Dda: P_GND -> VA (Ca discharge)                                      Ddb: VB -> P_BUS (Cb discharge)
    Both caps charge in series to ~Vpk/2 near the crest and discharge in parallel when the line < Vpk/2.
    Optional (cs > 0): diode-coupled surge / peak-hold capacitor Cs (Ds from P_BUS), carrying the line-UV
    resistors and a bleed resistor.
The flyback is a constant-power load (Pin = Pout / eta).  Surge generator, MOV and L1 saturation are the
models validated in ../surge.py and ../input_stage.py.  Bridge-diode reverse recovery is omitted (it makes
ngspice fail with the valley fill + 1.5 mH CDN and is irrelevant for 50 Hz harmonics and the 20 us surge).
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import common as cm  # noqa: E402

D, A, DS = cm.D, cm.A, cm.DS
_trapz = getattr(np, "trapezoid", None) or getattr(np, "trapz")
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
UC_PER_KV = 1085.0

MODELS = """
.model DS1M D(IS=5e-9 N=1.9 RS=0.04 TT=0 CJO=12p VJ=0.7 M=0.4 BV=1000 IBV=5u)
.model DVF D(IS=5e-9 N=1.9 RS=0.04 TT=0.5u CJO=12p VJ=0.7 M=0.4 BV=1000 IBV=5u)
.subckt LSAT a b
Gphi 0 phi a c 1
Cphi phi 0 1m
Rphi phi 0 1e9
Bl a c I = (V(phi)*1e-3)/{L0} + ((V(phi)*1e-3) - {PS}*tanh((V(phi)*1e-3)/{PS}))*(1/({KLO}*{L0}) - 1/{L0})
Rdc c b {RDC}
Cp a b {CPAR}
.ends
"""


def base_cfg(**kw):
    c = dict(topo="a", rf=0.0, c1=D["C1"], c1_esr=A["esr_c1"], l1=D["L1"], l1_isat=A["l1_isat"],
             l1_klo=A["l1_lsat_frac"], l1_rdc=A["l1_rdc"], l1_cpar=A["l1_cpar"],
             c23=cm.C_BULK, c23_esr=A["esr_c23"] / 2,                      # topo a: both bulk caps
             cbus=0.47e-6, cbus_esr=0.02, ca=10e-6, ca_esr=3.0, rch=10.0,   # topo b
             r_bleed=D["R1"] + D["R2"], cx1=D["CX1"],
             cs=0.0, cs_esr=2.0, rcs=2.2e6, r_uv=cm.R_UV)                   # topo b: diode-coupled surge cap
    c.update(kw)
    return c


def netlist(c, vpk, phase=0.0, rline=0.1, lline=1.5e-3, ic=True, cwg="", mov=True, pin=None, tran=""):
    sub = MODELS
    for k, v in dict(L0=c["l1"], PS=c["l1"] * c["l1_isat"], KLO=c["l1_klo"], RDC=c["l1_rdc"], CPAR=c["l1_cpar"]).items():
        sub = sub.replace("{%s}" % k, "%g" % v)
    mv = DS["mov"]
    vv = mv["vv_nom"] * (1 + mv["vv_tol"])
    alpha = np.log(mv["ic"] / 1e-3) / np.log(mv["vc"] / vv)
    movtxt = (f"Vmovs aclf mv1 0\nBmov mv1 mv2 I = 1e-3*((abs(V(mv1,mv2))/{vv:.1f})^{alpha:.2f})*"
              f"(V(mv1,mv2) > 0 ? 1 : -1)\nRmovb mv2 0 0.7\nCmov aclf 0 0.3n\n") if mov else ""
    vb = vpk - 2.0
    icb = (" IC=%g" % vb) if ic else " IC=0"
    ich = (" IC=%g" % (vb / 2 - 1)) if ic else " IC=0"
    t = f"""* front end {c['topo']}
{sub}
Vac acs 0 SIN(0 {vpk} 50 0 0 {phase})
Rline acs l1n {rline}
Lline l1n fz {lline}
Vfuse fz aclf0 0
Rfuse aclf0 aclf {DS['fuse392_2a']['r_cold']}
{cwg}
{movtxt}
CX1 aclf cxa {c['cx1']}
Rcx cxa cxb {A['cx1_esr']}
Lcx cxb 0 {A['cx1_esl']}
Rbl1 aclf xb {c['r_bleed'] / 2}
Rbl2 xb 0 {c['r_bleed'] / 2}
Vrfs aclf rfa 0
Rrf rfa acb {max(c['rf'], 1e-4)}
Vd1s acb d1a 0
D1 d1a busin DS1M
D2 0 busin DS1M
D3 pgnd acb DS1M
D4 pgnd 0 DS1M
Rpg pgnd 0 10Meg
Vc1s busin c1a 0
C1 c1a c1b {c['c1']}{icb}
Rc1 c1b pgnd {c['c1_esr']}
XL1 busin l1o LSAT
Vl1s l1o pbus 0
"""
    if c["topo"] == "a":
        t += f"""Vc23s pbus c2a 0
C23 c2a c2b {c['c23']}{icb}
Rc23 c2b pgnd {c['c23_esr']}
Ruv pbus pgnd {c['r_uv']}
"""
    else:
        t += f"""Cbus pbus cbb {c['cbus']}{icb}
Rcbus cbb cbl {c['cbus_esr']}
Lcbus cbl pgnd 10n
* valley fill (10-20 nH of trace / ESL in every branch keeps the diode commutation well-posed)
Vcas pbus ca1 0
Ca ca1 ca2 {c['ca']}{ich}
Rca ca2 cal {c['ca_esr']}
Lca cal va 10n
Vdchs va dch1 0
Dch dch1 dch2 DVF
Rch dch2 vbb {c['rch']}
Cb vbb cb2 {c['ca']}{ich}
Rcb cb2 cbl2 {c['ca_esr']}
Lcb cbl2 cbn 10n
Vcbs cbn pgnd 0
Vddas pgnd dda1 0
Ldda dda1 dda2 20n
Dda dda2 va DVF
Vddbs vbb ddb1 0
Lddb ddb1 ddb2 20n
Ddb ddb2 pbus DVF
"""
        if c["cs"] > 0:
            t += f"""* surge / peak-hold capacitor with the line-UV resistors and a bleed resistor
Vdss pbus ds1 0
Lds ds1 ds2 20n
Ds ds2 csp DVF
Cs csp csa {c['cs']}{icb}
Rcs_esr csa pgnd {c['cs_esr']}
Rcs csp pgnd {c['rcs']}
Ruv csp pgnd {c['r_uv']}
"""
        else:
            t += f"Ruv pbus pgnd {c['r_uv']}\n"
    if pin:
        t += f"Bload pbus pgnd I = {pin}/max(V(pbus,pgnd), 40)\n"
    return t + tran


# ------------------------------------------------------------------ IEC 61000-3-2 class C (<= 25 W)
def class_c(t, i, p_in):
    """Harmonics over an integer number of 50 Hz cycles + option (b) waveform timing (source phase 0)."""
    tu = np.linspace(t[0], t[-1], 8000, endpoint=False)
    iu = np.interp(tu, t, i)
    ncyc = int(round((t[-1] - t[0]) * 50))
    X = np.fft.rfft(iu) / len(iu) * 2 / np.sqrt(2)
    h = {n: float(abs(X[n * ncyc])) for n in range(1, 40)}
    lim_d = {3: 3.4e-3, 5: 1.9e-3, 7: 1.0e-3, 9: 0.5e-3, 11: 0.35e-3}
    lim_a = {n: (lim_d[n] if n in lim_d else 3.85e-3 / n) * p_in for n in range(3, 40, 2)}
    ratio_a = {n: h[n] / lim_a[n] for n in range(3, 40, 2)}
    worst_a = max(ratio_a, key=ratio_a.get)
    thd = float(np.sqrt(sum(h[n] ** 2 for n in range(2, 40))) / h[1])
    ang = ((tu % 0.01) / 0.01) * 180.0
    thr = 0.05 * np.abs(iu).max()
    starts, peaks, stops, crest_ratio = [], [], [], []
    for k in range(int(round((tu[-1] - tu[0]) / 0.01))):
        w = (tu >= tu[0] + k * 0.01) & (tu < tu[0] + (k + 1) * 0.01)
        a, y = ang[w], np.abs(iu[w])
        o = np.argsort(a)
        a, y = a[o], y[o]
        above = y >= thr
        if not above.any():
            continue
        k0 = int(np.argmax(above))
        starts.append(float(a[k0]))
        peaks.append(float(a[int(np.argmax(y))]))
        rest = ~above[k0:]
        k1 = k0 + int(np.argmax(rest)) if rest.any() else len(a) - 1
        stops.append(float(a[k1]))
        m1, m2 = (a > 65) & (a < 115), a <= 65
        crest = y[m1].max() if m1.any() else 0.0
        early = y[m2].max() if m2.any() else 0.0
        crest_ratio.append(float(crest / early) if early > 0 else 99.0)
    wf = dict(start=max(starts), peak=max(peaks), stop=min(stops), crest_over_early=max(crest_ratio))
    opt_b = dict(h3=100 * h[3] / h[1], h5=100 * h[5] / h[1],
                 ok_h=bool(h[3] / h[1] <= 0.86 and h[5] / h[1] <= 0.61),
                 ok_wave=bool(wf["start"] <= 60 and wf["peak"] <= 65 and wf["stop"] >= 90), wave=wf)
    opt_b["ok"] = bool(opt_b["ok_h"] and opt_b["ok_wave"])
    c_lims = {2: 0.05, 3: 0.35, 5: 0.25, 7: 0.30, 9: 0.20, 11: 0.20}
    opt_c = dict(thd=100 * thd, ok=bool(thd <= 0.70 and all(h[n] / h[1] <= l for n, l in c_lims.items())),
                 rel={n: 100 * h[n] / h[1] for n in c_lims})
    return dict(h={n: h[n] for n in range(1, 40)}, lim_a=lim_a,
                opt_a=dict(ok=bool(max(ratio_a.values()) <= 1.0), worst_n=worst_a, worst_ratio=ratio_a[worst_a]),
                opt_b=opt_b, opt_c=opt_c)


def check_end(t, tstop, what):
    if t[-1] < 0.995 * tstop:
        raise RuntimeError("%s: simulation stopped at %.6g s (expected %.6g)" % (what, t[-1], tstop))


def _rms(t, y):
    return float(np.sqrt(_trapz(y * y, t) / (t[-1] - t[0])))


def _mean(t, y):
    return float(_trapz(y, t) / (t[-1] - t[0]))


def steady(c, vac, pin, tag=None, tstop=0.4, twin=0.04):
    spice = cm.spice_init()
    vpk = vac * 2 ** 0.5
    net = netlist(c, vpk, rline=A["r_line"], lline=A["l_line"], mov=False, pin=pin,
                  tran=f".tran 2u {tstop} {tstop - twin} 20u uic\n")
    vec = ["v(pbus,pgnd)", "i(vfuse)", "v(aclf)", "i(vrfs)", "i(vl1s)", "i(vc1s)", "i(vd1s)"]
    if c["topo"] == "a":
        vec += ["i(vc23s)"]
    else:
        vec += ["i(vcas)", "i(vcbs)", "i(vdchs)", "i(vddas)", "i(vddbs)", "v(ca1,va)", "v(vbb,pgnd)"]
        if c["cs"] > 0:
            vec += ["v(csp,pgnd)", "i(vdss)"]
    d = spice.run(net, vec)
    t = d["x"]
    check_end(t, tstop, "steady")
    il, vin, vb = d["i(vfuse)"], d["v(aclf)"], d["v(pbus,pgnd)"]
    p_line = _mean(t, vin * il)
    cc = class_c(t, il, p_line)
    cc["pf"] = p_line / (_rms(t, vin) * _rms(t, il))
    r = dict(vac=vac, pin=pin, p_line=p_line, vbus_min=float(vb.min()), vbus_max=float(vb.max()),
             iline_rms=_rms(t, il), iline_pk=float(np.abs(il).max()), p_rf=_rms(t, d["i(vrfs)"]) ** 2 * c["rf"],
             il1_rms=_rms(t, d["i(vl1s)"]), il1_pk=float(np.abs(d["i(vl1s)"]).max()),
             ic1_rms=_rms(t, d["i(vc1s)"]), id_bridge_avg=_mean(t, np.abs(il)) / 2,
             id_bridge_pk=float(d["i(vd1s)"].max()), cc=cc)
    if c["topo"] == "a":
        r["ic23_rms"] = _rms(t, d["i(vc23s)"])
    else:
        r.update(ica_rms=_rms(t, d["i(vcas)"]), icb_rms=_rms(t, d["i(vcbs)"]),
                 idch_pk=float(d["i(vdchs)"].max()), idch_avg=_mean(t, d["i(vdchs)"]),
                 idda_avg=_mean(t, d["i(vddas)"]), iddb_avg=_mean(t, d["i(vddbs)"]),
                 idda_pk=float(d["i(vddas)"].max()), iddb_pk=float(d["i(vddbs)"].max()),
                 p_rch=_rms(t, d["i(vdchs)"]) ** 2 * c["rch"], vrch_pk=float(d["i(vdchs)"].max()) * c["rch"],
                 vca_max=float(d["v(ca1,va)"].max()), vcb_max=float(d["v(vbb,pgnd)"].max()))
        if c["cs"] > 0:
            r.update(vcs=_mean(t, d["v(csp,pgnd)"]), ids_avg=_mean(t, d["i(vdss)"]))
    if tag:
        np.savez_compressed(os.path.join(OUT, "steady_%s.npz" % tag), t=t, vbus=vb, iline=il, vin=vin)
    return r


def cwg(kv, t_s):
    return f"""
Vtrg trg 0 PULSE(0 1 {t_s} 10n 10n 1 2)
Ccwg cc 0 10u IC={UC_PER_KV * kv:.1f}
Scwg cc n1 trg 0 SCWG
.model SCWG SW(VT=0.5 VH=0.1 RON=1m ROFF=1e12)
Rs1 n1 0 8.66
Rm n1 n1b 1.206
Lr n1b n2 9.88u
Rs2 n2 0 23.18
Ccpl n2 cpl 18u
Vsg cpl aclf 0
"""


def surge(c, kv, vac, pin, tag=None, t_s=45e-3, _retry=True):
    """Surge at the positive crest of the 3rd cycle (the valley fill needs two cycles to settle).
    ngspice occasionally stops on a bridge commutation before the surge; then the run is repeated with the
    surge fired one cycle later (same crest phase)."""
    if _retry:
        err = None
        for k in range(4):
            try:
                return surge(c, kv, vac, pin, tag, t_s + k * 20e-3, False)
            except RuntimeError as e:
                err = e
        raise err
    spice = cm.spice_init()
    vpk = vac * 2 ** 0.5
    nodes = "aclf pbus pgnd busin c1a c1b " + ("c2a c2b" if c["topo"] == "a" else "ca1 ca2 vbb cb2")
    cur = " i(vmovs) i(vrfs) i(vd1s) i(vl1s) i(vfuse)"
    vec = ["v(aclf)", "v(pbus,pgnd)", "v(busin,pgnd)", "i(vmovs)", "i(vrfs)", "i(vd1s)", "i(vl1s)", "i(vfuse)",
           "v(c1a,c1b)"]
    if c["topo"] == "a":
        vec += ["v(c2a,c2b)"]
    else:
        vec += ["v(ca1,ca2)", "v(vbb,cb2)", "i(vdchs)"]
        cur += " i(vdchs)"
        if c["cs"] > 0:
            nodes += " csp"
            vec += ["v(csp,pgnd)", "i(vdss)"]
            cur += " i(vdss)"
    save = ".save " + " ".join("v(%s)" % n for n in nodes.split()) + cur
    # no tstart (ngspice fails at t=0 with a tstart on this circuit); slice afterwards
    net = netlist(c, vpk, rline=0.1, lline=1.5e-3, cwg=cwg(kv, t_s), mov=True, pin=pin,
                  tran=save + f"\n.tran 20n {t_s + 600e-6} 0 50n uic\n")
    d = spice.run(net, vec)
    t = d["x"]
    check_end(t, t_s + 600e-6, "surge")
    keep = t >= t_s - 100e-6
    d = {k: v[keep] for k, v in d.items()}
    t = d["x"]
    w = t >= t_s
    irf = d["i(vrfs)"]
    vm = d["v(aclf)"]
    r = dict(kv=kv, vac=vac, vbus_pre=float(d["v(pbus,pgnd)"][~w][-1]), vbus_pk=float(d["v(pbus,pgnd)"][w].max()),
             vbus_end=float(d["v(pbus,pgnd)"][-1]),
             vbusin_pk=float(d["v(busin,pgnd)"][w].max()), v_ac_pk=float(np.abs(vm[w]).max()),
             i_mov_pk=float(np.abs(d["i(vmovs)"][w]).max()),
             e_mov=float(_trapz(np.abs(d["i(vmovs)"][w] * vm[w]), t[w])),
             i_rf_pk=float(np.abs(irf[w]).max()), e_rf=float(_trapz(irf[w] ** 2 * c["rf"], t[w])),
             i2t_rf=float(_trapz(irf[w] ** 2, t[w])), i_bridge_pk=float(d["i(vd1s)"][w].max()),
             i2t_bridge=float(_trapz(d["i(vd1s)"][w] ** 2, t[w])), il1_pk=float(np.abs(d["i(vl1s)"][w]).max()),
             i2t_fuse=float(_trapz(d["i(vfuse)"][w] ** 2, t[w])), v_bleed_each=float(np.abs(vm[w]).max()) / 3,
             vc1_pk=float(d["v(c1a,c1b)"][w].max()))
    if c["topo"] == "a":
        r["vc23_pk"] = float(d["v(c2a,c2b)"][w].max())
    else:
        r["vca_pk"] = float(d["v(ca1,ca2)"][w].max())
        r["vcb_pk"] = float(d["v(vbb,cb2)"][w].max())
        r["idch_pk"] = float(d["i(vdchs)"][w].max())
        r["e_rch"] = float(_trapz(d["i(vdchs)"][w] ** 2 * c["rch"], t[w]))
        r["vrch_pk"] = r["idch_pk"] * c["rch"]
        if c["cs"] > 0:
            r["vcs_pk"] = float(d["v(csp,pgnd)"][w].max())
            r["ids_pk"] = float(d["i(vdss)"][w].max())
            r["i2t_ds"] = float(_trapz(d["i(vdss)"][w] ** 2, t[w]))
    if tag:
        np.savez_compressed(os.path.join(OUT, "surge_%s.npz" % tag), t=t - t_s, vac=vm, vbus=d["v(pbus,pgnd)"],
                            vbusin=d["v(busin,pgnd)"], irf=irf)
    return r


def inrush(c, vac, pin, rline=0.4, lline=0.8e-3, tag=None):
    spice = cm.spice_init()
    vpk = vac * 2 ** 0.5
    load = f"Bload pbus pgnd I = {pin}/max(V(pbus,pgnd), 40)*0.5*(1+tanh((V(pbus,pgnd)-110)/5))\n"
    net = netlist(c, vpk, phase=90.0, rline=rline, lline=lline, ic=False, mov=True, pin=None,
                  tran=load + ".tran 0.2u 40m 0 0.5u uic\n")
    vec = ["i(vfuse)", "v(pbus,pgnd)", "v(busin,pgnd)", "i(vrfs)", "i(vl1s)", "i(vd1s)"]
    if c["topo"] == "b":
        vec += ["v(ca1,ca2)", "v(vbb,cb2)", "i(vdchs)"]
        if c["cs"] > 0:
            vec += ["v(csp,pgnd)", "i(vdss)"]
    else:
        vec += ["v(c1a,c1b)", "v(c2a,c2b)"]
    d = spice.run(net, vec)
    t = d["x"]
    check_end(t, 40e-3, "inrush")
    il = d["i(vfuse)"]
    w = t < 0.01
    r = dict(vac=vac, ipk=float(np.abs(il).max()), i2t=float(_trapz(il[w] ** 2, t[w])),
             vbus_pk=float(d["v(pbus,pgnd)"].max()), vbusin_pk=float(d["v(busin,pgnd)"].max()),
             e_rf=float(_trapz(d["i(vrfs)"] ** 2 * c["rf"], t)), i_rf_pk=float(np.abs(d["i(vrfs)"]).max()),
             i2t_bridge=float(_trapz(d["i(vd1s)"][w] ** 2, t[w])), il1_pk=float(np.abs(d["i(vl1s)"]).max()))
    if c["topo"] == "b":
        r["vca_pk"] = float(d["v(ca1,ca2)"].max())
        r["vcb_pk"] = float(d["v(vbb,cb2)"].max())
        r["e_rch"] = float(_trapz(d["i(vdchs)"] ** 2 * c["rch"], t))
        r["idch_pk"] = float(d["i(vdchs)"].max())
        if c["cs"] > 0:
            r["vcs_pk"] = float(d["v(csp,pgnd)"].max())
            r["ids_pk"] = float(d["i(vdss)"].max())
    else:
        r["vc1_pk"] = float(d["v(c1a,c1b)"].max())
        r["vc23_pk"] = float(d["v(c2a,c2b)"].max())
    if tag:
        np.savez_compressed(os.path.join(OUT, "inrush_%s.npz" % tag), t=t, iline=il, vbus=d["v(pbus,pgnd)"])
    return r
