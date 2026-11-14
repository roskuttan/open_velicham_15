"""Differential-mode conducted-emission estimate (CISPR 15, mains terminals), SPICE AC + Fourier.

1. SPICE .ac: transfer impedance Zt(f) = V(LISN receiver, 50 ohm) / I_sw(f), where I_sw is the TNY290
   drain current injected between P_BUS and P_GND at T1/U1.  The bridge is taken as conducting
   (2 x 0.5 ohm) - DM noise only reaches the LISN while the bridge conducts.  Two L1 cases: full
   2.2 mH, and 0.5 mH (drum partly saturated by the 0.4-0.8 A charging peaks it carries).
2. I_sw harmonics: periodic triangular drain-current pulses (Ipk, t_on from the flyback SPICE runs),
   every clock cycle enabled (conservative: real full-load operation skips ~30 % of cycles).
3. Detector approximations: peak = |Zt| x I_n.  QP ~ peak - 2 dB (100 Hz gating by the bridge)
   - 10log(8n kHz / 9 kHz) jitter spreading.  AV ~ peak + 20log(bridge duty) - 20log(8n/9).
   These corrections are rough; treat the peak column as the safe bound.
Also: pi-filter resonance (output impedance seen by the converter, damping) and Middlebrook check.
"""
import json

import numpy as np

import common as cm

D, A, DS = cm.D, cm.A, cm.DS


def filt_netlist(l1, analysis, src):
    return f"""* DM EMI path
* LISNs (50 ohm / 50 uH), mains side shorted for AC
Lls_l ml aclf 50u
Cms_l ml 0 1u
Clr_l aclf rl 0.1u
Rrx_l rl 0 50
Lls_n mn acn 50u
Cms_n mn 0 1u
Clr_n acn rn 0.1u
Rrx_n rn 0 50
Vmains ml mn 0
Rfuse aclf a1 {DS['fuse392_2a']['r_cold']}
CX1 a1 cxa {D['CX1']}
Rcx cxa cxb {A['cx1_esr']}
Lcx cxb acn {A['cx1_esl']}
Rbl a1 acn {D['R1'] + D['R2']}
* bridge conducting
Rd1 a1 busin 0.5
Rd4 pgnd acn 0.5
C1 busin c1a {D['C1']}
Rc1 c1a c1b {A['esr_c1']}
Lc1 c1b pgnd {A['esl_c1']}
L1 busin l1a {l1}
Rl1 l1a pbus {A['l1_rdc']}
Cl1 busin pbus {A['l1_cpar']}
C23 pbus c2a {cm.C_BULK}
Rc23 c2a c2b {A['esr_c23'] / 2}
Lc23 c2b pgnd {A['esl_c23'] / 2}
* bulk -> T1/U1 trace (both rails), C15 at T1
Ltp pbus pb2 30n
Ltn pgnd pg2 30n
C15 pb2 c15a {A['c15_eff']}
R15 c15a c15b 0.02
L15 c15b pg2 2n
{src}
{analysis}
.end
"""


def transfer(l1):
    spice = cm.spice_init()
    net = filt_netlist(l1, ".ac dec 200 1k 30Meg", "Isw pb2 pg2 DC 0 AC 1")
    d = spice.run(net, ["v(rl)", "v(rn)"])
    return d["x"].real, np.abs(d["v(rl)"]), np.abs(d["v(rn)"])


def filter_output_impedance(l1):
    """Impedance looking into the filter from the converter (P_BUS), line side = LISN."""
    spice = cm.spice_init()
    net = filt_netlist(l1, ".ac dec 400 100 1Meg", "Iz pbus pgnd DC 0 AC 1")
    d = spice.run(net, ["v(pbus,pgnd)"])
    return d["x"].real, np.abs(d["v(pbus,pgnd)"])


def pulse_harmonics(ipk, ton, f0, nmax=230):
    """RMS amplitude of harmonics of a periodic triangular current pulse (0 -> ipk over ton)."""
    T = 1.0 / f0
    N = 1 << 16
    t = np.arange(N) * T / N
    i = np.where(t < ton, ipk * t / ton, 0.0)
    X = np.fft.rfft(i) / N
    amp = 2 * np.abs(X[1:nmax + 1]) / np.sqrt(2)
    return np.arange(1, nmax + 1) * f0, amp


def cispr15(f):
    """CISPR 15 mains-terminal limits (QP, AV) in dBuV; None where not defined."""
    if f < 9e3:
        return None, None
    if f < 50e3:
        return 110.0, None
    if f < 150e3:
        return 90 - 10 * np.log10(f / 50e3) / np.log10(3), None
    if f < 500e3:
        q = 66 - 10 * np.log10(f / 150e3) / np.log10(500 / 150)
        return q, q - 10
    if f < 5e6:
        return 56.0, 46.0
    if f <= 30e6:
        return 60.0, 50.0
    return None, None


def dbuv(v):
    return 20 * np.log10(np.maximum(v, 1e-12) / 1e-6)


def estimate(fr, line, l1tag, bridge_duty):
    f, zl, zn = transfer({"full": D["L1"], "sat": 0.5e-3}[l1tag])
    z = np.maximum(zl, zn)
    ipk, ton, f0 = fr["ipk"], fr["ton_mean"], fr["fosc"]
    fh, ih = pulse_harmonics(ipk, ton, f0)
    rows = []
    for n, (fn, In) in enumerate(zip(fh, ih), start=1):
        if fn > 30e6:
            break
        zt = float(np.interp(np.log(fn), np.log(f), z))
        pk = dbuv(zt * In)
        spread = max(1.0, 8e3 * n / 9e3)
        qp = pk - 2.0 - 10 * np.log10(spread)
        av = pk + 20 * np.log10(bridge_duty) - 20 * np.log10(spread)
        lq, la = cispr15(fn)
        rows.append(dict(n=n, f=float(fn), i_rms=float(In), zt=zt, peak=float(pk), qp=float(qp), av=float(av),
                         lim_qp=lq, lim_av=la,
                         m_qp=(lq - qp) if lq is not None else None,
                         m_av=(la - av) if la is not None else None,
                         m_pk_vs_qp=(lq - pk) if lq is not None else None))
    return dict(line=line, l1=l1tag, ipk=ipk, ton=ton, f0=f0, bridge_duty=bridge_duty, rows=rows,
                f=f.tolist()[::4], zt=z.tolist()[::4])


def bridge_duty(vac):
    d = np.load(cm.os.path.join(cm.OUT, "input_%d.npz" % vac))
    i = np.abs(d["iline"])
    t = d["t"]
    on = i > 0.02 * i.max()
    return float(np.sum(np.diff(t)[on[:-1]]) / (t[-1] - t[0]))


if __name__ == "__main__":
    fb = {n: dict(m=json.load(open(cm.os.path.join(cm.OUT, "cases", n + ".json")))) for n in ("nom_180_full", "nom_230_full", "nom_265_full")}
    res = dict(est=[], filt={})
    for line, case in ((180, "nom_180_full"), (230, "nom_230_full"), (265, "nom_265_full")):
        m = fb[case]["m"]
        bd = bridge_duty(line)
        for l1tag in ("full", "sat"):
            e = estimate(m, line, l1tag, bd)
            res["est"].append(e)
            worst = min((r for r in e["rows"] if r["f"] >= 150e3 and r["m_qp"] is not None), key=lambda r: r["m_qp"])
            worstav = min((r for r in e["rows"] if r["f"] >= 150e3 and r["m_av"] is not None), key=lambda r: r["m_av"])
            r1 = e["rows"][0]
            print(line, l1tag, "duty %.2f" % bd, "fund %.0f kHz pk %.1f dBuV (lim %.1f)" % (r1["f"] / 1e3, r1["peak"], r1["lim_qp"]),
                  "| worst QP n=%d %.0f kHz qp %.1f lim %.1f margin %.1f | worst AV n=%d av %.1f lim %.1f margin %.1f" % (
                      worst["n"], worst["f"] / 1e3, worst["qp"], worst["lim_qp"], worst["m_qp"],
                      worstav["n"], worstav["av"], worstav["lim_av"], worstav["m_av"]))
    for l1tag, l1 in (("full", D["L1"]), ("sat", 0.5e-3)):
        f, z = filter_output_impedance(l1)
        k = int(np.argmax(z[f < 20e3]))
        fz = f[f < 20e3]
        res["filt"][l1tag] = dict(f_res=float(fz[k]), z_pk=float(z[f < 20e3][k]),
                                  z0=float(np.sqrt(l1 / (D["C1"] * cm.C_BULK / (D["C1"] + cm.C_BULK)))),
                                  f=f.tolist()[::2], z=z.tolist()[::2])
        print("filter", l1tag, "resonance %.0f Hz |Zout| peak %.1f ohm" % (fz[k], z[f < 20e3][k]))
    pin = A["pout_full"] / 0.84
    res["middlebrook"] = {str(v): v ** 2 / pin for v in (226.0, 302.0, 374.0)}
    cm.save_json("emi.json", res)
