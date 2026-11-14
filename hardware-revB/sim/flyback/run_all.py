"""End-to-end: input stage -> flyback cases (parallel) -> surge -> EMI -> hand calcs -> plots -> RESULTS.md.

Run with KiCad's python:  C:\\Users\\angel\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe run_all.py
Plots are made with C:\\Python38\\python.exe (matplotlib).  Each step is a separate process because the
ngspice shared library is not re-entrant after heavy runs.
"""
import common as _cm
if _cm.FINAL:
    print("run_all.py is the PRE-FIX analysis of the capacitor-input front end. The design now has the
"
          "valley fill + surge capacitor: run fixes/run_all_fixes.py (configs.B = this design) and
"
          "fixes/check_design.py instead.")
    raise SystemExit(0)
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KPY = sys.executable
PY38 = r"C:\Python38\python.exe"

STEPS = [
    (KPY, "input_stage.py"),      # needs nothing; writes input_stage.json (bus voltages for the flyback cases)
    (KPY, "run_flyback.py"),      # ~20 min on 12 cores
    (KPY, "surge.py"),
    (KPY, "emi.py"),
    (KPY, "calc.py"),
    (PY38, "plots.py"),
    (KPY, "make_report.py"),
]

if __name__ == "__main__":
    t0 = time.time()
    for exe, script in STEPS:
        print("==>", script, flush=True)
        r = subprocess.run([exe, os.path.join(HERE, script)], cwd=HERE)
        if r.returncode != 0:
            sys.exit("step %s failed (%d)" % (script, r.returncode))
    print("all done in %.0f s" % (time.time() - t0))
