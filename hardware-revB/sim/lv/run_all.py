"""Run the whole low-voltage verification end to end.

    "C:\\Users\\angel\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe" run_all.py [--skip-spice]

Steps (each a separate process so the ngspice DLL starts clean):
  t1_led_mc.py   LED Vf model + Monte Carlo current sharing          (KiCad python, numpy)
  t2_calc.py     headroom, off-state/bleed, UVP thresholds, ADC, thermal (hand calc)
  t3_buck.py     TPS922053 switching model: steady state, ripple, 12.5 %, start-up, open load (ngspice)
  t4_pwm.py      hybrid-PWM deep-dimming sweep (ngspice)
  t6_lmr.py      LMR51610Y loop gain, load step, power-up (numpy + ngspice)
  plot_all.py    PNGs into out/                                      (C:\\Python38 with matplotlib)
then writes out/tables.md from the out/t*.json result rows. ~10 min total.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
KPY = r"C:\Users\angel\AppData\Local\Programs\KiCad\10.0\bin\python.exe"
PY38 = r"C:\Python38\python.exe"


def step(py, script):
    t0 = time.time()
    with open(os.path.join(OUT, script.replace(".py", "_log.txt")), "w") as log:
        r = subprocess.run([py, os.path.join(HERE, script)], cwd=HERE, stdout=log, stderr=subprocess.STDOUT)
    print("%-12s exit %d  %.0f s" % (script, r.returncode, time.time() - t0))
    return r.returncode


def tables():
    order = ["t1", "t2", "t3", "t4", "t6"]
    topics = {}
    for name in order:
        p = os.path.join(OUT, name + ".json")
        if not os.path.exists(p):
            continue
        for topic, rows in json.load(open(p)).items():
            topics.setdefault(topic, []).extend(rows)
    lines = []
    for topic in sorted(topics):
        lines.append("\n### %s\n" % topic)
        lines.append("| quantity | value | limit | status | note |")
        lines.append("|---|---|---|---|---|")
        for r in topics[topic]:
            v = r["value"]
            if isinstance(v, float):
                v = "%.4g" % v
            lim = r["limit"]
            if isinstance(lim, float):
                lim = "%.4g" % lim
            lines.append("| %s | %s %s | %s | %s | %s |" % (r["key"], v, r["unit"], lim if lim is not None else "",
                                                            r["status"] or "", r["note"].replace("|", "/")))
    with open(os.path.join(OUT, "tables.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote out/tables.md")


def main():
    os.makedirs(OUT, exist_ok=True)
    skip = "--skip-spice" in sys.argv
    step(KPY, "t1_led_mc.py")
    step(KPY, "t2_calc.py")
    if not skip:
        step(KPY, "t3_buck.py")
        step(KPY, "t4_pwm.py")
        step(KPY, "t6_lmr.py")
    step(PY38, "plot_all.py")
    tables()


if __name__ == "__main__":
    main()
