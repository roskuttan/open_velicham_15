"""Quick sweep of the valley-fill parameters for IEC 61000-3-2 class C (230 VAC, full load) + 180 VAC bus minimum."""
import json, itertools
import fe
PIN = fe.A["pout_full"] / 0.84
rows = []
L1 = dict(l1=2.2e-3, l1_isat=1.0, l1_klo=0.3, l1_rdc=2.0, l1_cpar=15e-12)
ca_ = fe.base_cfg(topo="a", rf=10.0, c1=10e-6, c1_esr=3.0, **L1)
r = fe.steady(ca_, 230, PIN)
print("A rf10 c1 10u: optA %s worst n=%d x%.1f | 3rd %.0f%% 5th %.0f%% wave %s | PF %.2f" % (r["cc"]["opt_a"]["ok"], r["cc"]["opt_a"]["worst_n"], r["cc"]["opt_a"]["worst_ratio"], r["cc"]["opt_b"]["h3"], r["cc"]["opt_b"]["h5"], r["cc"]["opt_b"]["wave"], r["cc"]["pf"]))
for ca, rch, cbus, c1 in itertools.product((10e-6, 22e-6), (2.2, 10.0, 22.0, 47.0), (0.47e-6,), (0.1e-6,)):
    cfg = fe.base_cfg(topo="b", rf=10.0, c1=c1, c1_esr=0.05, cbus=cbus, ca=ca, ca_esr=3.0 if ca < 15e-6 else 2.0, rch=rch, **L1)
    r = fe.steady(cfg, 230, PIN)
    r1 = fe.steady(cfg, 180, PIN)
    cc = r["cc"]
    print("B ca %2.0fu rch %4.1f cbus %.2fu: A %s n=%d x%.2f | B h %s 3rd %.0f 5th %.0f wave %s %s | C %s thd %.0f | PF %.2f | bus230 %.0f-%.0f bus180 min %.0f | Prch %.2f W Prf %.2f W" % (
        ca * 1e6, rch, cbus * 1e6, cc["opt_a"]["ok"], cc["opt_a"]["worst_n"], cc["opt_a"]["worst_ratio"], cc["opt_b"]["ok_h"], cc["opt_b"]["h3"], cc["opt_b"]["h5"],
        {k: round(v) for k, v in cc["opt_b"]["wave"].items()}, cc["opt_b"]["ok_wave"], cc["opt_c"]["ok"], cc["opt_c"]["thd"], cc["pf"],
        r["vbus_min"], r["vbus_max"], r1["vbus_min"], r["p_rch"], r["p_rf"]), flush=True)
