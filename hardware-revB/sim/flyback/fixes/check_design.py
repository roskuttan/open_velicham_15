"""Check that scripts/design_main.py is exactly the configuration simulated as candidate (b) in configs.B."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import common as cm  # noqa: E402
import configs  # noqa: E402

B, v = configs.B, cm.val
checks = [
    ("RF1 (rf)", v("RF1"), B["rf"]), ("C1 (c1)", v("C1"), B["c1"]), ("CX1 (cx1)", v("CX1"), B["cx1"]),
    ("R15 (rch)", v("R15"), B["rch"]), ("C2 (ca)", v("C2"), B["ca"]), ("C3 (ca)", v("C3"), B["ca"]),
    ("C18+C19 (cs)", v("C18") + v("C19"), B["cs"]), ("R16 (rcs)", v("R16"), B["rcs"]),
    ("R3+R4+R14 (r_uv)", v("R3") + v("R4") + v("R14"), B["r_uv"]), ("R1+R2 (r_bleed)", v("R1") + v("R2"), B["r_bleed"]),
    ("L1 (l1)", v("L1"), B["l1"]), ("R6", v("R6"), 47.0), ("R8", v("R8"), 22.0),
    ("C16+C17 nominal >= cbus eff.", v("C16") + v("C17"), max(B["cbus"], v("C16") + v("C17"))),
]
bad = 0
for name, got, want in checks:
    ok = abs(got - want) <= 0.011 * abs(want)
    bad += not ok
    print("%-30s design %-10.4g simulated %-10.4g %s" % (name, got, want, "ok" if ok else "MISMATCH"))
assert cm.P["D6"]["value"] == "SMBJ150A" and cm.P["D8"]["value"] == "BZT52H-B9V1"
print("design matches the simulated fix" if not bad else "%d MISMATCHES" % bad)
sys.exit(1 if bad else 0)
