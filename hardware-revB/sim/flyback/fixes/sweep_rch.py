import itertools
import fe
PIN = fe.A["pout_full"] / 0.84
L1 = dict(l1=2.2e-3, l1_isat=1.0, l1_klo=0.3, l1_rdc=2.0, l1_cpar=15e-12)
for ca, rch in itertools.product((22e-6, 33e-6), (47.0, 68.0, 100.0)):
    cfg = fe.base_cfg(topo="b", rf=10.0, c1=0.1e-6, c1_esr=0.05, cbus=0.47e-6, ca=ca, ca_esr=2.0, rch=rch, cs=22e-6, r_uv=8.1e6, **L1)
    r = fe.steady(cfg, 230, PIN); cc = r["cc"]
    r1 = fe.steady(cfg, 180, PIN)
    rh = fe.steady(cfg, 230, PIN * 0.5)
    print("ca %2.0fu rch %3.0f: 230 full: b %s 3rd %.0f 5th %.0f crest/early %.2f peak %.0f | half: b %s crest/early %.2f | PF %.2f | bus 230 %.0f-%.0f 180 min %.0f | Prch %.2f W Vrch pk %.0f V | Ica rms %.0f mA" % (
        ca * 1e6, rch, cc["opt_b"]["ok"], cc["opt_b"]["h3"], cc["opt_b"]["h5"], cc["opt_b"]["wave"]["crest_over_early"], cc["opt_b"]["wave"]["peak"],
        rh["cc"]["opt_b"]["ok"], rh["cc"]["opt_b"]["wave"]["crest_over_early"], cc["pf"], r["vbus_min"], r["vbus_max"], r1["vbus_min"], r["p_rch"], r["vrch_pk"], r["ica_rms"] * 1e3), flush=True)
