"""Diffuser gap study for the chosen cavity (reflector cone r 52.4 -> 60.5 mm). Prints the table, saves two figures."""
import math
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import diffuser_sim as S

HERE = os.path.dirname(os.path.abspath(__file__))
R0, RA = 52.4, 60.5
GAPS = (6, 7, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26)
A = S.leds()
PALL = A[:, :2]
P1 = A[A[:, 2] == 1][:, :2]
OPAL = S.DIFFUSERS["opal"]


def zones(L, Rg):
    """worst azimuthal Michelson contrast (percent) inside r < 40 and in the outer zone, plus centre and rim level.
    Circles are sampled by interpolation, so the radial gradient does not leak into the azimuthal figure."""
    from scipy.ndimage import map_coordinates
    n0 = (L.shape[0] - 1) / 2.0
    th = np.linspace(0, 2 * math.pi, 1440, endpoint=False)

    def circ(r):
        v = map_coordinates(L, [n0 + r * np.sin(th) / S.STEP, n0 + r * np.cos(th) / S.STEP], order=3)
        return 100 * (v.max() - v.min()) / (v.max() + v.min()), v.mean()
    rr = np.arange(3.0, RA - 1.0, 1.0)
    c = np.array([circ(r) for r in rr])
    peak = c[:, 1].max()
    return (c[rr < 40, 0].max(), c[rr >= 40, 0].max(), L[Rg <= 2].mean() / peak, c[-1, 1] / peak)


def checker(pitch=14.2):
    """one colour of an ideal square checkerboard layout with the same LED count (42 inside r = 52)"""
    pts = [(i * pitch, j * pitch) for i in range(-6, 7) for j in range(-6, 7)]
    pts = [(x + pitch / 2, y + pitch / 2) for x, y in pts]
    return np.array([p for p in pts if math.hypot(*p) <= 52.5])


rows = []
print("opal diffuser, reflector cone r %.1f -> %.1f mm; ripple = worst contrast (max-min)/(max+min) on a circle, %%" % (R0, RA))
print(" gap | both colours: inside  outer | one colour: inside  outer | centre  rim | checkerboard one colour: inside")
PC = checker()
for h in GAPS:
    _, Lb, Rg = S.luminance(PALL, 84, PALL, h, R0, RA, OPAL)
    _, L1, _ = S.luminance(P1, 84, PALL, h, R0, RA, OPAL)
    _, Lc, _ = S.luminance(PC, 2 * len(PC), PALL, h, R0, RA, OPAL)
    b, o, c = zones(Lb, Rg), zones(L1, Rg), zones(Lc, Rg)
    rows.append((h, b, o, c))
    print(" %3d |               %5.1f  %5.1f |             %5.1f  %5.1f |  %4.2f  %4.2f |   %5.1f   (%d LEDs)" % (
        h, b[0], b[1], o[0], o[1], o[2], o[3], c[0], len(PC)))

# ---------------------------------------------------------------- figure 1: ripple against gap
INK, MUTED, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
C1, C2, C3 = "#2a78d6", "#eb6834", "#1baf7a"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})
fig, ax = plt.subplots(figsize=(8.6, 4.8), dpi=150, facecolor=SURF)
ax.set_facecolor(SURF)
hs = [r[0] for r in rows]
series = [("One colour lit, outer zone (r > 40 mm)", [r[2][1] for r in rows], C1),
          ("One colour lit, inside r < 40 mm", [r[2][0] for r in rows], C2),
          ("Both colours lit, worst anywhere", [max(r[1][0], r[1][1]) for r in rows], C3)]
for name, ys, col in series:
    ax.plot(hs, ys, color=col, lw=2, marker="o", ms=4, label=name)
ax.axvline(18, color=MUTED, lw=1, ls=(0, (4, 3)))
ax.text(18.3, 36, "design gap 18 mm", color=INK, fontsize=9, va="top")
ax.axvline(7, color=MUTED, lw=1, ls=(0, (1, 3)))
ax.text(7.3, 62, "rev A, about 7 mm", color=INK, fontsize=9, va="top")
ax.set_xlim(5.5, 26.5); ax.set_ylim(0, 65); ax.set_xticks(range(6, 27, 2))
ax.set_xlabel("Gap from LED top to diffuser (mm)")
ax.set_ylabel("Brightness ripple around a circle (%)")
ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.tick_params(length=0)
ax.legend(frameon=False, loc="upper right", fontsize=9, labelcolor=INK)
fig.suptitle("Opal diffuser: how the LED pattern fades as the gap grows", x=0.065, ha="left", fontsize=12, color=INK)
fig.tight_layout(rect=(0, 0, 1, 0.95))
fig.savefig(os.path.join(HERE, "diffuser_gap_curve.png"), facecolor=SURF)

# ---------------------------------------------------------------- figure 2: what the eye sees
cases = [("Clear frosted (25 deg satin), 18 mm gap", S.DIFFUSERS["g25"], 18),
         ("Opal, 7 mm gap (like rev A)", OPAL, 7),
         ("Opal, 18 mm gap (this design)", OPAL, 18)]
fig, axs = plt.subplots(2, 3, figsize=(10.5, 7.9), dpi=150, facecolor="#111111", gridspec_kw=dict(hspace=0.28))
for j, (title, dif, h) in enumerate(cases):
    for i, (mode, P) in enumerate((("both colours lit", PALL), ("one colour lit", P1))):
        xs, L, Rg = S.luminance(P, 84, PALL, h, R0, RA, dif)
        img = np.where(Rg <= RA, L / np.nanmax(L[Rg <= RA]), 0.0)
        a = axs[i, j]
        a.imshow(img, cmap="gray", vmin=0, vmax=1, extent=(-RA, RA, -RA, RA), origin="lower", interpolation="bilinear"); a.set_facecolor("#000000")
        a.set_xticks([]); a.set_yticks([])
        for s in a.spines.values():
            s.set_visible(False)
        a.set_title(title + "\n" + mode, color="#f0efec", fontsize=10)
fig.suptitle("Simulated view of the diffuser (each image scaled to its own brightest point)", color="#f0efec", fontsize=12)
fig.tight_layout(rect=(0, 0, 1, 0.95))
fig.savefig(os.path.join(HERE, "diffuser_views.png"), facecolor="#111111")
print("saved figures")
