"""Re-runs the whole fix study (KiCad python). ~1 h on 12 cores, most of it in run_fb_fix.py."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for exe, script in ((sys.executable, "make_bus.py"), (sys.executable, "verify_fe.py"), (sys.executable, "brownout.py"),
                    (sys.executable, "run_fb_fix.py"), (sys.executable, "ovp_fix.py"),
                    (r"C:\Python38\python.exe", "plots_fixes.py"), (sys.executable, "make_fix_report.py")):
    print("==>", script, flush=True)
    if subprocess.run([exe, os.path.join(HERE, script)], cwd=HERE).returncode:
        sys.exit("failed: " + script)
