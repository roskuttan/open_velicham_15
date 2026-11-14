"""Flyback transient runs for the fix study (uses ../fb_model.py), in parallel processes.

  - SMBJ150A clamp instead of SMBJ170A: V_DS, clamp loss (nominal / worst stress / low bus)
  - minimum operating bus at full load (worst-power corner)
  - flyback on the valley-fill bus (PWL from fe.steady, 180 VAC full load), worst power and worst stress
  - bias at full load for R6 = 22 / 47 ohm (worst stress, incl. the 110 V valley-fill minimum)
  - open loop with the LOWEST bias tracking (no bias coupling to the primary leakage, Llk 7 uH, cold TVS):
    bias-vs-Vout map for the maximum OVP trip (Zener disabled so it does not load the bias)
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
KPY = sys.executable
OUTC = os.path.join(HERE, "out", "fb")
os.makedirs(OUTC, exist_ok=True)

NOM = dict(lp=810e-6, llk=10e-6, ilim_mode="fig22typ", fosc=132e3, rds=3.9, bias_share=0.3)
WCP = dict(lp=729e-6, llk=15e-6, ilim_mode="fig22min", fosc=124e3, rds=4.5, bias_share=0.3)
WCS = dict(lp=891e-6, llk=15e-6, ilim_mode="fig25", ilim=0.802, fosc=140e3, rds=3.9, bias_share=0.5)
T150_NOM = dict(tvs_vbr=176.0, tvs_rd=20.0)                 # SMBJ150A: VBR 167-185 V, Vc 243 V @ 2.5 A
T150_HOT = dict(tvs_vbr=185.0 * 1.075, tvs_rd=23.0)
T150_COLD = dict(tvs_vbr=167.0, tvs_rd=20.0)
PWL180 = os.path.join(HERE, "out", "steady_Bfinal_180.npz")   # final (b) config, 180 VAC full load
FULL = 0.65
CASES = []


def add(name, *dicts, **kw):
    c = {}
    for d in dicts:
        c.update(d)
    c.update(kw)
    c["name"] = name
    CASES.append(c)


add("t150_nom_265_full", NOM, T150_NOM, vbus=373.5, iload=FULL)
add("t150_wcs_265_full", WCS, T150_HOT, vbus=373.5, iload=FULL)
add("t150_wcp_180_full", WCP, T150_NOM, vbus=219.2, iload=FULL)
add("t150_wcp_110_full", WCP, T150_NOM, vbus=110.0, iload=FULL)
add("t150_wcp_vmin_90", WCP, T150_NOM, vbus=90.0, iload=FULL)
add("t150_wcp_vmin_80", WCP, T150_NOM, vbus=80.0, iload=FULL)
add("t150_wcs_110_full_r6_22", WCS, T150_HOT, vbus=110.0, iload=FULL)
add("t150_wcs_180_full_r6_22", WCS, T150_HOT, vbus=226.3, iload=FULL)
add("t150_wcs_265_full_r6_47", WCS, T150_HOT, vbus=373.5, iload=FULL, r6=47.0)
add("t150_wcs_110_full_r6_47", WCS, T150_HOT, vbus=110.0, iload=FULL, r6=47.0)
add("t150_wcs_180_full_r6_47", WCS, T150_HOT, vbus=226.3, iload=FULL, r6=47.0)
LIGHT = dict(light=True, tstop=25e-3, tsave=5e-3)
add("vf180_wcp_pwl", WCP, T150_NOM, LIGHT, vbus=219.2, iload=FULL, bus_pwl_file=PWL180)
add("vf180_wcs_pwl", WCS, T150_HOT, LIGHT, vbus=250.0, iload=FULL, bus_pwl_file=PWL180)
# time-step check: same DC cases in light mode (50 ns max step) to compare with the 10 ns runs
add("chk_light_wcs_110", WCS, T150_HOT, dict(light=True, tstop=6e-3, tsave=3e-3), vbus=110.0, iload=FULL)
add("chk_light_wcs_250", WCS, T150_HOT, dict(light=True, tstop=6e-3, tsave=3e-3), vbus=250.0, iload=FULL)
add("chk_fine_wcs_250", WCS, T150_HOT, vbus=250.0, iload=FULL)
# valley-fill bus, worst stress, 10 ns max step (light-mode 50 ns over-estimates the bias by ~0.5 V)
FINE = dict(light=True, fine=True, tstop=14e-3, tsave=3.5e-3)
add("vf180_wcs_pwl_fine_r6_22", WCS, T150_HOT, FINE, vbus=250.0, iload=FULL, bus_pwl_file=PWL180)
add("vf180_wcs_pwl_fine_r6_47", WCS, T150_HOT, FINE, vbus=250.0, iload=FULL, bus_pwl_file=PWL180, r6=47.0)
OL = dict(open_loop=True, tstop=16e-3, tsave=0.0, vz=100.0, bias_share=0.0, llk=7e-6)
add("olmax_265_r6_22", NOM, T150_COLD, OL, vbus=373.5, iload=0.0)
add("olmax_265_r6_47", NOM, T150_COLD, OL, vbus=373.5, iload=0.0, r6=47.0)
add("olmax_150_r6_22", NOM, T150_COLD, OL, vbus=150.0, iload=0.0)
add("olmax_150_r6_47", NOM, T150_COLD, OL, vbus=150.0, iload=0.0, r6=47.0)

if __name__ == "__main__":
    only = sys.argv[1:]
    todo = [c for c in CASES if not only or any(o in c["name"] for o in only)]
    procs, pending, t0 = [], list(todo), time.time()
    while pending or procs:
        while pending and len(procs) < 6:
            c = pending.pop(0)
            cj = os.path.join(OUTC, c["name"] + ".case.json")
            json.dump(c, open(cj, "w"))
            p = subprocess.Popen([KPY, os.path.join(os.path.dirname(HERE), "fb_model.py"), cj,
                                  os.path.join(OUTC, c["name"] + ".json"), os.path.join(OUTC, c["name"] + ".npz")],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            procs.append((c, p))
        time.sleep(2)
        for c, p in list(procs):
            if p.poll() is not None:
                err = p.stderr.read().decode(errors="replace")
                print("%-28s %s %.0f s" % (c["name"], "ok" if p.returncode == 0 else "FAILED", time.time() - t0), flush=True)
                if p.returncode:
                    print(err[-1200:])
                procs.remove((c, p))
    print("done")
