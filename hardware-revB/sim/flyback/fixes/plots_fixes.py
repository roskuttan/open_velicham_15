"""Figures for RESULTS_FIXES.md (run with C:\Python38\python.exe)."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
S1, S2, S3 = "#2a78d6", "#eb6834", "#1baf7a"
CRIT, INK2, GRID = "#d03b3b", "#52514e", "#e4e3df"
plt.rcParams.update({"figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "axes.grid": True, "grid.color": GRID,
                     "axes.spines.top": False, "axes.spines.right": False, "font.size": 9, "legend.frameon": False,
                     "lines.linewidth": 1.4})

fig, ax = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
for tag, lab, c in (("orig_230_full", "as designed", S1), ("A_230_full", "(a) cap input + RF", S2), ("B_230_full", "(b) valley fill", S3)):
    p = os.path.join(OUT, "steady_%s.npz" % tag)
    if not os.path.exists(p):
        continue
    d = np.load(p)
    t = (d["t"] - d["t"][0]) * 1e3
    ax[0].plot(t, d["iline"], color=c, label=lab)
    ax[1].plot(t, d["vbus"], color=c, label=lab)
ax[0].set_ylabel("line current (A)")
ax[0].set_title("230 VAC, full load: line current and P_BUS (SPICE)", loc="left")
ax[0].legend(ncol=3, fontsize=8)
ax[1].set_ylabel("P_BUS (V)")
ax[1].set_xlabel("time (ms)")
fig.savefig(os.path.join(OUT, "fix_line_current.png"), dpi=130, bbox_inches="tight")
plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 3.6))
for tag, lab, c in (("orig_1.0kv_265", "as designed", S1), ("A_1.0kv_265", "(a)", S2), ("B_1.0kv_265", "(b) with Cs", S3),
                    ("Bnocs_1.0kv_265", "(b) without Cs", INK2)):
    p = os.path.join(OUT, "surge_%s.npz" % tag)
    if not os.path.exists(p):
        continue
    d = np.load(p)
    ax.plot(d["t"] * 1e6, d["vbus"], color=c, label=lab, ls="--" if "nocs" in tag else "-")
ax.axhline(675 - 218 - 12, color=CRIT, ls="--", lw=1, label="P_BUS that gives V_DS = 675 V (SMBJ150A worst)")
ax.set_xlim(-20, 400)
ax.set_ylim(300, 1050)
ax.set_xlabel("time after surge (us)")
ax.set_ylabel("P_BUS (V)")
ax.set_title("1 kV L-N surge at the 265 VAC crest (SPICE)", loc="left")
ax.legend(fontsize=8, ncol=2)
fig.savefig(os.path.join(OUT, "fix_surge_bus.png"), dpi=130, bbox_inches="tight")
plt.close(fig)
print("plots written")
