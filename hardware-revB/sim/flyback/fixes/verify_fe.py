"""Front-end verification of the two candidates (a) and (b) from configs.py, plus the original design.

Writes out/fe_results.json.  SPICE: harmonics (IEC 61000-3-2 class C), bus/caps/RMS currents, 1 kV / 0.5 kV
surge at the 230 / 265 VAC crest, power-on at the 265 VAC crest on the 0.4 ohm + 0.8 mH reference impedance,
DM conducted-EMI transfer impedance (AC analysis) x drain-current harmonics.
"""
import json
import os
import sys

import numpy as np

import configs
import fe

sys.path.insert(0, os.path.dirname(fe.HERE))
import emi as emi0  # noqa: E402

cm, D, A, DS = fe.cm, fe.D, fe.A, fe.DS
PIN = configs.PIN
ORIG = fe.base_cfg(topo="a")         # the design as it is (no RF, 4.7 uF, drum L1)


def emi_net(c, l1, analysis):
    """DM path with the bridge conducting.  For (b) the valley-fill caps are behind reverse-biased diodes
    while the bridge conducts (line-follow interval), so only C1 film, Cbus film and C15 filter."""
    bulk = (f"Cbk pbus cba {c['c23']}\nRbk cba cbl {c['c23_esr']}\nLbk cbl pgnd 7.5n\n" if c["topo"] == "a" else
            f"Cbk pbus cba {c['cbus']}\nRbk cba cbl {c['cbus_esr']}\nLbk cbl pgnd 10n\n")
    return f"""* DM EMI {c['topo']}
Lls_l ml aclf 50u
Cms_l ml 0 1u
Clr_l aclf rl 0.1u
Rrx_l rl 0 50
Lls_n mn acn 50u
Cms_n mn 0 1u
Clr_n acn rn 0.1u
Rrx_n rn 0 50
Vmains ml mn 0
Rfuse aclf a1 0.05
CX1 a1 cxa {c['cx1']}
Rcx cxa cxb {A['cx1_esr']}
Lcx cxb acn {A['cx1_esl']}
Rrf a1 a2 {max(c['rf'], 1e-3)}
Rd1 a2 busin 0.5
Rd4 pgnd acn 0.5
C1 busin c1a {c['c1']}
Rc1 c1a c1b {c['c1_esr']}
Lc1 c1b pgnd 15n
L1 busin l1a {l1}
Rl1 l1a pbus {c['l1_rdc']}
Cl1 busin pbus {c['l1_cpar']}
{bulk}
Ltp pbus pb2 30n
Ltn pgnd pg2 30n
C15 pb2 c15a {A['c15_eff']}
R15 c15a c15b 0.02
L15 c15b pg2 2n
Isw pb2 pg2 DC 0 AC 1
{analysis}
.end
"""


def emi_estimate(c, l1, fb_case, duty):
    spice = cm.spice_init()
    d = spice.run(emi_net(c, l1, ".ac dec 200 1k 30Meg"), ["v(rl)", "v(rn)"])
    f = d["x"].real
    z = np.maximum(np.abs(d["v(rl)"]), np.abs(d["v(rn)"]))
    m = json.load(open(os.path.join(os.path.dirname(fe.HERE), "out", "cases", fb_case + ".json")))
    fh, ih = emi0.pulse_harmonics(m["ipk"], m["ton_mean"], m["fosc"])
    rows = []
    for n, (fn, In) in enumerate(zip(fh, ih), start=1):
        if fn > 30e6:
            break
        zt = float(np.interp(np.log(fn), np.log(f), z))
        pk = emi0.dbuv(zt * In)
        spread = max(1.0, 8e3 * n / 9e3)
        qp = pk - 2.0 - 10 * np.log10(spread)
        av = pk + 20 * np.log10(duty) - 20 * np.log10(spread)
        lq, la = emi0.cispr15(fn)
        rows.append(dict(n=n, f=float(fn), peak=float(pk), qp=float(qp), av=float(av), lim_qp=lq, lim_av=la))
    band = [r for r in rows if r["f"] >= 150e3]
    wq = min(band, key=lambda r: r["lim_qp"] - r["qp"])
    wa = min((r for r in band if r["lim_av"] is not None), key=lambda r: r["lim_av"] - r["av"])
    wp = min(band, key=lambda r: r["lim_qp"] - r["peak"])
    return dict(l1=l1, fb_case=fb_case, duty=duty, fund=rows[0], worst_qp=wq, worst_av=wa, worst_peak=wp,
                m_qp=wq["lim_qp"] - wq["qp"], m_av=wa["lim_av"] - wa["av"], m_pk=wp["lim_qp"] - wp["peak"],
                rows=rows[:40])


def bridge_duty(tag):
    d = np.load(os.path.join(fe.OUT, "steady_%s.npz" % tag))
    i = np.abs(d["iline"])
    on = i > 0.02 * i.max()
    return float(np.mean(on))


def run_candidate(name, c):
    res = dict(cfg={k: v for k, v in c.items()}, steady={}, surge={}, inrush={}, emi={})
    for vac, frac in ((230, 1.0), (230, 0.5), (180, 1.0), (265, 1.0), (265, 0.0)):
        tag = "%s_%d_%s" % (name, vac, {1.0: "full", 0.5: "half", 0.0: "nl"}[frac])
        pin = PIN * frac if frac > 0 else 0.3
        r = fe.steady(c, vac, pin, tag=tag)
        res["steady"][tag] = r
        print(name, tag, "bus %.0f-%.0f PF %.2f optA %s optB %s optC %s" % (r["vbus_min"], r["vbus_max"], r["cc"]["pf"],
              r["cc"]["opt_a"]["ok"], r["cc"]["opt_b"]["ok"], r["cc"]["opt_c"]["ok"]), flush=True)
    for kv, vac in ((1.0, 230), (1.0, 265), (0.5, 265)):
        try:
            s = fe.surge(c, kv, vac, PIN, tag="%s_%.1fkv_%d" % (name, kv, vac))
        except RuntimeError as e:
            s = dict(error=str(e))
        res["surge"]["%.1fkV_%d" % (kv, vac)] = s
        print(name, "surge", kv, vac, {k: round(v, 1) for k, v in s.items() if isinstance(v, float)}, flush=True)
    try:
        res["inrush"]["weak_265"] = fe.inrush(c, 265, PIN, tag="%s_weak" % name)
        res["inrush"]["stiff_265"] = fe.inrush(c, 265, PIN, rline=0.1, lline=5e-6, tag="%s_stiff" % name)
    except RuntimeError as e:
        res["inrush"]["error"] = str(e)
    print(name, "inrush", res["inrush"], flush=True)
    duty = bridge_duty("%s_230_full" % name)
    for l1tag, l1 in (("full", c["l1"]), ("sat", 0.5e-3)):
        for case in ("nom_230_full", "nom_180_full"):
            res["emi"]["%s_%s" % (l1tag, case)] = emi_estimate(c, l1, case, duty)
    res["bridge_duty"] = duty
    return res


if __name__ == "__main__":
    which = sys.argv[1:] or ["A", "B", "Bnocs", "orig"]
    out = {}
    p = os.path.join(fe.OUT, "fe_results.json")
    if os.path.exists(p):
        out = json.load(open(p))
    cands = dict(A=configs.A, B=configs.B, Bnocs=dict(configs.B, cs=0.0, r_uv=8.1e6), orig=ORIG)
    for k in which:
        out[k] = run_candidate(k, cands[k])
        json.dump(out, open(p, "w"), indent=1, default=float)
    print("written", p)
