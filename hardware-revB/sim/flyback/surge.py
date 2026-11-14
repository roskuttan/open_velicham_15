"""IEC 61000-4-5 differential-mode surge (1.2/50 us - 8/20 us, 2 ohm) into the mains input, SPICE.

Combination-wave generator: Cc 10 uF charged to Uc, Rs1 8.66 ohm, Rm 1.206 ohm, Lr 9.88 uH, Rs2 23.18 ohm
(fitted: open circuit 1.2/47 us, short circuit 8/24 us, Voc/Isc = 2.0 ohm, 8 % undershoot), coupled L->N
through the CDN's 18 uF capacitor; the mains comes in through 1.5 mH decoupling inductance.
Surge fired at the positive crest, same polarity (worst for the DC bus).
MOV: SIOV K275 at the +10 % varistor-voltage tolerance (473 V at 1 mA, 710 V at 10 A, 0.7 ohm bulk).
The flyback is a constant-power load; drain stress = bus peak + clamp overshoot from the flyback runs.
"""
import json

import numpy as np

import common as cm
import input_stage as ins

D, A, DS = cm.D, cm.A, cm.DS
_trapz = ins._trapz
UC_PER_KV = 1085.0


def cwg(kv, t_s):
    return f"""
* combination wave generator, triggered at t_s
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


def run(kv, vac, sat=True, rser=0.0, tag="", c1=None):
    spice = cm.spice_init()
    vpk = vac * 2 ** 0.5
    t_s = 25e-3                       # positive crest of the 2nd cycle
    pin = A["pout_full"] / ins.ETA
    # decoupling network 1.5 mH between the mains source and the EUT
    net = ins.front_end(vpk, rline=0.1, lline=1.5e-3, sat=sat, mov=True, ic_bus=vpk - 3, cwg=cwg(kv, t_s),
                        rser=rser, c1=c1) + f"""
Bload pbus pgnd I = {pin}/max(V(pbus,pgnd), 40)
.tran 20n {t_s + 400e-6} {t_s - 50e-6} 50n uic
"""
    vec = ["v(aclf)", "v(pbus,pgnd)", "v(busin,pgnd)", "i(vsg)", "i(vmovs)", "i(vfuse)", "i(vd1s)",
           "i(vl1s)", "v(c1a,c1b)", "v(c2a,c2b)"]
    d = spice.run(net, vec)
    t = d["x"]
    w = t >= t_s
    imov = d["i(vmovs)"]
    vmov = d["v(aclf)"]
    r = dict(kv=kv, vac=vac, sat=sat, rser=rser, c1=c1 or D["C1"],
             v_ac_pk=float(np.abs(vmov[w]).max()),
             vbus_pk=float(d["v(pbus,pgnd)"][w].max()), vbus_pre=float(d["v(pbus,pgnd)"][~w][-1]),
             vc1_pk=float(d["v(busin,pgnd)"][w].max()),
             vc1_diel_pk=float(d["v(c1a,c1b)"][w].max()), vc23_diel_pk=float(d["v(c2a,c2b)"][w].max()),
             vbus_end=float(d["v(pbus,pgnd)"][-1]),
             i_gen_pk=float(np.abs(d["i(vsg)"][w]).max()),
             i_mov_pk=float(np.abs(imov[w]).max()),
             e_mov=float(_trapz(np.abs(imov[w] * vmov[w]), t[w])),
             i_bridge_pk=float(d["i(vd1s)"][w].max()),
             i2t_bridge=float(_trapz(d["i(vd1s)"][w] ** 2, t[w])),
             i2t_fuse=float(_trapz(d["i(vfuse)"][w] ** 2, t[w])),
             il1_pk=float(np.abs(d["i(vl1s)"][w]).max()),
             v_r1_pk=float(np.abs(vmov[w]).max()) / 2)
    if tag:
        np.savez_compressed(cm.os.path.join(cm.OUT, "surge_%s.npz" % tag), t=t - t_s, vac=vmov,
                            vbus=d["v(pbus,pgnd)"], vc1=d["v(busin,pgnd)"], imov=imov, ibr=d["i(vd1s)"],
                            igen=d["i(vsg)"], il1=d["i(vl1s)"], vc1d=d["v(c1a,c1b)"], vc23d=d["v(c2a,c2b)"])
    return r


def cwg_check():
    """Open-circuit voltage and short-circuit current of the generator model (SPICE)."""
    spice = cm.spice_init()
    out = {}
    for mode, load in (("oc", "Rload n2 0 1e7"), ("sc", "Vload n2 0 0")):
        net = f"""cwg {mode}
Vtrg trg 0 PULSE(0 1 1u 10n 10n 1 2)
Ccwg cc 0 10u IC={UC_PER_KV}
Scwg cc n1 trg 0 SCWG
.model SCWG SW(VT=0.5 VH=0.1 RON=1m ROFF=1e12)
Rs1 n1 0 8.66
Rm n1 n1b 1.206
Lr n1b n2 9.88u
Rs2 n2 0 23.18
{load}
.tran 10n 150u 0 20n uic
"""
        d = spice.run(net, ["v(n2)"] if mode == "oc" else ["i(vload)"])
        y = d["v(n2)"] if mode == "oc" else -d["i(vload)"]
        out[mode] = float(np.abs(y).max())
        np.savez_compressed(cm.os.path.join(cm.OUT, "cwg_%s.npz" % mode), t=d["x"], y=y)
    return out


if __name__ == "__main__":
    res = dict(cwg=cwg_check(), runs=[])
    print(res["cwg"])
    for kv, vac, sat, rser, tag, c1 in ((1.0, 265, True, 0.0, "1kv_265", None),
                                        (1.0, 230, True, 0.0, "1kv_230", None),
                                        (0.5, 230, True, 0.0, "0p5kv_230", None),
                                        (0.5, 265, True, 0.0, "0p5kv_265", None),
                                        (0.5, 265, True, 10.0, "0p5kv_265_rser10_c1_10u", 10e-6),
                                        (1.0, 265, 0.5, 0.0, "1kv_265_klo0p5", None),
                                        (1.0, 265, False, 0.0, "1kv_265_nosat", None),
                                        (1.0, 265, True, 10.0, "1kv_265_rser10", None),
                                        (1.0, 265, True, 0.0, "1kv_265_c1_10u", 10e-6),
                                        (1.0, 265, True, 10.0, "1kv_265_rser10_c1_10u", 10e-6),
                                        (1.0, 265, True, 10.0, "1kv_265_rser10_c1_22u", 22e-6)):
        r = run(kv, vac, sat, rser, tag, c1)
        res["runs"].append(r)
        print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}))
    cm.save_json("surge.json", res)
