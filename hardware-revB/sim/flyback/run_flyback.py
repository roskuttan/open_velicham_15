"""Runs the flyback transient case matrix (fb_model.py) in parallel processes.

Bus voltages come from input_stage.json (SPICE of the rectifier + pi filter at full / half load).
Corners:
  nom : Lp 810 uH, Llk 10 uH, ILIM per Fig.22 typ, 132 kHz, TVS VBR 199 V (nominal)
  wcp : worst case for POWER   - Lp -10 % (729 uH), Llk 15 uH, Fig.22 MIN curve (ILIM_min), 124 kHz
  wcs : worst case for STRESS  - Lp +10 % (891 uH), Llk 15 uH, ILIM_max 802 mA x Fig.25 di/dt overshoot
        (no line compensation), 140 kHz, hot TVS (VBR 209 V x 1.075 = 225 V, 30 ohm), bias_share 0.5
"""
import json
import os
import subprocess
import sys
import time

import common as cm

KPY = sys.executable
inp = cm.load_json("input_stage.json")
VB = {}
for r in inp["steady"]:
    VB[(r["vac"], r["load"])] = (r["vbus_min"], r["vbus_max"])
v180f = VB[(180, 1.0)][0]
v180h = VB[(180, 0.5)][0]
v230f = VB[(230, 1.0)][0]
v230h = VB[(230, 0.5)][0]
v265pk = VB[(265, 0.5)][1]
# bulk capacitance at -20 % tolerance -> deeper valley at 180 VAC full load (energy scaling)
vpk = VB[(180, 1.0)][1]
v180f_ctol = (vpk ** 2 - (vpk ** 2 - v180f ** 2) / 0.8) ** 0.5
v230nl = 230 * 2 ** 0.5 - 1.6
v180nl = 180 * 2 ** 0.5 - 1.6
FULL, HALF = 0.65, 0.325

NOM = dict(lp=810e-6, llk=10e-6, ilim_mode="fig22typ", fosc=132e3, rds=3.9, tvs_vbr=199.0, tvs_rd=20.0,
           bias_share=0.3)
WCP = dict(lp=729e-6, llk=15e-6, ilim_mode="fig22min", fosc=124e3, rds=4.5, tvs_vbr=199.0, tvs_rd=20.0,
           bias_share=0.3)
WCS = dict(lp=891e-6, llk=15e-6, ilim_mode="fig25", ilim=0.802, fosc=140e3, rds=3.9, tvs_vbr=209.0 * 1.075,
           tvs_rd=30.0, bias_share=0.5)

CASES = []


def add(name, corner, vbus, iload, **kw):
    c = dict(corner)
    c.update(name=name, vbus=round(vbus, 1), iload=iload)
    c.update(kw)
    CASES.append(c)


add("nom_180_full", NOM, v180f, FULL)
add("nom_180_half", NOM, v180h, HALF)
add("nom_230_full", NOM, v230f, FULL)
add("nom_230_half", NOM, v230h, HALF)
add("nom_230_noload", NOM, v230nl, 0.0)
add("nom_265_full", NOM, v265pk, FULL)
add("nom_265_half", NOM, v265pk, HALF)
add("nom_265_noload", NOM, v265pk, 0.0)
add("nom_265_full_llk15", NOM, v265pk, FULL, llk=15e-6)
add("nom_265_full_bias0", NOM, v265pk, FULL, bias_share=0.0)
add("nom_265_full_bias06", NOM, v265pk, FULL, bias_share=0.6)
add("wcp_180_full", WCP, v180f_ctol, FULL)
add("wcp_180_full_vnom", WCP, v180f, FULL)
add("wcp_180_noload", WCP, v180nl, 0.0)
# transformer spec claims 0.8 A continuous: check it at the worst power corner and nominal
add("cap_wcp_180_0p8A", WCP, v180f_ctol, 0.80)
add("cap_nom_180_0p8A", NOM, v180f, 0.80)
for vb in (180, 160, 140, 120, 100):
    add("wcp_vmin_%d" % vb, WCP, vb, FULL)
add("wcs_265_full", WCS, v265pk, FULL)
add("wcs_265_half", WCS, v265pk, HALF)
add("wcs_265_noload", WCS, v265pk, 0.0)
add("wcs_180_full", WCS, v180f, FULL)
LIGHT = dict(light=True, tstop=40e-3, tsave=15e-3)
add("nl_230_noload", NOM, v230nl, 0.0, **LIGHT)
add("nl_265_noload", NOM, v265pk, 0.0, **LIGHT)
add("nl_180_noload_wcp", WCP, v180nl, 0.0, **LIGHT)
add("nl_265_standby5mA", NOM, v265pk, 0.005, **LIGHT)
add("nl_265_noload_vshmax", NOM, v265pk, 0.0, vshunt=6.85, **LIGHT)
add("nl_265_noload_long", NOM, v265pk, 0.0, light=True, tstop=0.20, tsave=0.15)
add("fix_nl_265_noload_long_r6", NOM, v265pk, 0.0, r6=100.0, r7=3900.0, light=True, tstop=0.20, tsave=0.15)
add("fb_265_noload_ctr05_idismax", NOM, v265pk, 0.0, ctr=0.5, idis=150e-6, vref=2.5075, **LIGHT)
add("fb_265_noload_ctr025_idismax", NOM, v265pk, 0.0, ctr=0.25, idis=150e-6, vref=2.5075, **LIGHT)
add("fb_230_full_ctr6", NOM, v230f, FULL, ctr=6.0)
add("nom_180_full_coldesr", NOM, v180f, FULL, esr_cout=0.35)
# candidate bias fix: R6 22 -> 100 ohm (filters the leakage spike), R7 5.1k -> 3.9k (more BP feed at no load)
add("fix_wcs_265_full_r6", WCS, v265pk, FULL, r6=100.0, r7=3900.0)
add("fix_wcp_180_full_r6", WCP, v180f_ctol, FULL, r6=100.0, r7=3900.0)
add("fix_nl_265_noload_r6", NOM, v265pk, 0.0, r6=100.0, r7=3900.0, light=True, tstop=40e-3, tsave=15e-3)
OL = dict(open_loop=True, tstop=16e-3, tsave=0.0)
add("ol_230_noload_nom", NOM, v230nl, 0.0, **OL)
add("ol_230_noload_low", NOM, v230nl, 0.0, vz=8.5, vshunt=6.0, **OL)
add("ol_230_noload_high", NOM, v230nl, 0.0, vz=9.6, vshunt=6.85, **OL)
add("ol_265_noload_wcs", WCS, v265pk, 0.0, vz=8.5, vshunt=6.0, **OL)
add("fix_ol_230_noload_r6", NOM, v230nl, 0.0, r6=100.0, r7=3900.0, **OL)

if __name__ == "__main__":
    only = sys.argv[1:]
    todo = [c for c in CASES if not only or any(o in c["name"] for o in only)]
    tmp = os.path.join(cm.OUT, "cases")
    os.makedirs(tmp, exist_ok=True)
    procs = []
    t0 = time.time()
    pending = list(todo)
    NPAR = 6
    while pending or procs:
        while pending and len(procs) < NPAR:
            c = pending.pop(0)
            cj = os.path.join(tmp, c["name"] + ".case.json")
            json.dump(c, open(cj, "w"))
            out = os.path.join(tmp, c["name"] + ".json")
            wave = os.path.join(cm.OUT, "fb_" + c["name"] + ".npz")
            p = subprocess.Popen([KPY, os.path.join(cm.HERE, "fb_model.py"), cj, out, wave],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            procs.append((c, p))
        time.sleep(2)
        for c, p in list(procs):
            if p.poll() is not None:
                err = p.stderr.read().decode(errors="replace")
                ok = p.returncode == 0
                print("%-32s %s  %.0f s" % (c["name"], "ok" if ok else "FAILED", time.time() - t0), flush=True)
                if not ok:
                    print(err[-1500:])
                procs.remove((c, p))
    res = {}
    for c in CASES:
        f = os.path.join(tmp, c["name"] + ".json")
        if os.path.exists(f):
            res[c["name"]] = dict(case=c, m=json.load(open(f)))
    cm.save_json("flyback_results.json", res)
    print("done", len(res), "cases")
