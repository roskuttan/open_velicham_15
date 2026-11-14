"""Plots for RESULTS.md.  Run with C:\\Python38\\python.exe (matplotlib); reads out/*.npz and out/*.json."""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
# reference palette (fixed categorical order) + status colours for limits
S1, S2, S3, S4 = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
CRIT, SERIOUS, GOOD = "#d03b3b", "#ec835a", "#0ca30c"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({"figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "axes.edgecolor": INK2,
                     "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "lines.linewidth": 1.4, "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False})


def J(name):
    p = os.path.join(OUT, name)
    return json.load(open(p)) if os.path.exists(p) else None


def L(name):
    p = os.path.join(OUT, name)
    return np.load(p) if os.path.exists(p) else None


def hline(ax, y, txt, color):
    ax.axhline(y, color=color, lw=1.0, ls="--")
    ax.text(ax.get_xlim()[1], y, " " + txt, color=INK2, va="center", ha="left", fontsize=8, clip_on=False)


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=130, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


def fb_wave(case, title):
    d = L("fb_%s.npz" % case)
    if d is None:
        return
    t = (d["t"] - d["t"][0]) * 1e6
    on = np.flatnonzero(np.diff((d["v_gate_a"] > 0.5).astype(int)) == 1)
    on = [k for k in on if t[k] < t[-1] - 18]
    t0 = t[on[-1]] - 2 if on else t[-1] - 25
    w = (t >= t0) & (t <= t0 + 20)
    t = t[w] - t[w][0]
    fig, ax = plt.subplots(4, 1, figsize=(8, 8.5), sharex=True)
    ax[0].plot(t, d["v_drain"][w], color=S1, label="V(drain)")
    ax[0].plot(t, d["v_pbus"][w], color=S2, label="V(P_BUS)")
    ax[0].set_ylabel("V")
    ax[0].set_xlim(t[0], t[-1])
    hline(ax[0], 675, "675 V PI guideline", SERIOUS)
    hline(ax[0], 725, "725 V BVDSS", CRIT)
    ax[0].legend(loc="lower left", ncol=2)
    ax[0].set_title(title, loc="left", color=INK)
    ax[1].plot(t, d["i_vsense"][w], color=S1, label="I(drain)")
    ax[1].plot(t, -d["i_vlm"][w], color=S2, label="I(magnetising)")
    ax[1].plot(t, d["i_vd5"][w], color=S3, label="I(clamp D5)")
    ax[1].set_ylabel("A")
    ax[1].set_ylim(-0.2, 1.1)
    ax[1].legend(loc="upper right", ncol=3)
    ax[2].plot(t, d["i_vd9"][w], color=S1, label="I(D9) secondary rectifier")
    ax[2].set_ylabel("A")
    ax[2].legend(loc="upper right")
    ax[3].plot(t, d["v_vout"][w] - d["v_sa"][w], color=S1, label="V(R) across D9")
    ax[3].plot(t, d["v_bias"][w], color=S2, label="V(bias)")
    ax[3].set_ylabel("V")
    ax[3].set_xlabel("time (us), around the last complete switching cycle")
    ax[3].legend(loc="upper right", ncol=2)
    save(fig, "fb_wave_%s.png" % case)


def vds_summary():
    calc, fb = J("calc.json"), J("flyback_results.json")
    if not calc or not fb:
        return
    vfr = 12.0
    rows = []
    for name, lab in (("nom_265_full", "265 VAC nominal"), ("nom_265_full_llk15", "265 VAC, Llk 15 uH"),
                      ("wcs_265_full", "265 VAC worst stress")):
        if name in fb:
            rows.append((lab, fb[name]["m"]["vds_max"] + vfr))
    r = calc["ratings"]
    rows.append(("Power-on at crest, weak grid (bus 458 V) + worst clamp", r["vds_inrush_weakgrid"]))
    rows.append(("1 kV DM surge at 265 VAC crest + worst clamp", r["vds_surge_1kv_265"]))
    sj = J("surge.json")
    if sj:
        fix = next((x for x in sj["runs"] if x["rser"] > 0 and x["c1"] > 9e-6 and x["c1"] < 11e-6), None)
        if fix and "wcs_265_full" in fb:
            rows.append(("Surge with fix (10 ohm + C1 10 uF)", fix["vbus_pk"] + fb["wcs_265_full"]["m"]["vds_over_bus"] + vfr))
    fig, ax = plt.subplots(figsize=(8, 3.4))
    y = np.arange(len(rows))[::-1]
    cols = [S1 if v < 652.5 else (S2 if v < 707 else CRIT) for _, v in rows]
    ax.barh(y, [v for _, v in rows], color=cols, height=0.55)
    for yi, (_, v) in zip(y, rows):
        ax.text(v + 4, yi, "%.0f V" % v, va="center", color=INK, fontsize=8)
    ax.set_yticks(y)
    ax.set_yticklabels([lab for lab, _ in rows])
    ax.set_xlim(400, 780)
    for x, txt, c in ((652.5, "652 V = 725 V - 10 %", GOOD), (675, "675 V PI checklist limit", SERIOUS),
                      (725, "725 V BVDSS (25 C; ~707 V at -20 C)", CRIT)):
        ax.axvline(x, color=c, ls="--", lw=1, label=txt)
    ax.legend(fontsize=7, loc="lower right", framealpha=0.9, frameon=True)
    ax.set_xlabel("peak V_DS incl. 12 V D5 forward-recovery allowance (V)")
    ax.grid(axis="y", visible=False)
    save(fig, "vds_summary.png")


def input_ripple():
    fig, ax = plt.subplots(2, 1, figsize=(8, 5.5), sharex=True)
    for vac, c in ((180, S1), (230, S2), (265, S3)):
        d = L("input_%d.npz" % vac)
        if d is None:
            continue
        t = (d["t"] - d["t"][0]) * 1e3
        ax[0].plot(t, d["vbus"], color=c, label="P_BUS %d VAC" % vac)
        ax[1].plot(t, d["iline"], color=c, label="%d VAC" % vac)
    ax[0].set_ylabel("V")
    ax[0].legend(ncol=3, loc="lower right")
    ax[0].set_title("Bulk voltage and line current at full load (SPICE, Pin 18.6 W)", loc="left")
    ax[1].set_ylabel("line current (A)")
    ax[1].set_xlabel("time (ms)")
    ax[1].legend(ncol=3)
    save(fig, "input_ripple.png")


def inrush():
    fig, ax = plt.subplots(2, 1, figsize=(8, 5.5))
    for tag, lab, c in (("265_stiff", "stiff grid 0.1 ohm/5 uH", S1), ("265_typ", "0.3 ohm/20 uH", S2),
                        ("265_weakgrid", "0.4 ohm/0.8 mH (IEC ref.)", S3), ("265_stiff_nosat", "stiff, L1 not saturating", S4)):
        d = L("inrush_%s.npz" % tag)
        if d is None:
            continue
        t = d["t"] * 1e3
        ax[0].plot(t, np.abs(d["iline"]), color=c, label=lab)
        ax[1].plot(t, d["vbus"], color=c, label=lab)
    ax[0].set_xlim(0, 1.0)
    ax[0].set_ylabel("|line current| (A)")
    ax[0].set_title("Switch-on at the 265 VAC crest (SPICE)", loc="left")
    ax[0].legend()
    ax[1].set_xlim(0, 20)
    ax[1].set_ylabel("V(P_BUS) (V)")
    ax[1].set_xlabel("time (ms)")
    hline(ax[1], 450, "450 V e-cap surge rating", CRIT)
    ax[1].legend(loc="lower right")
    save(fig, "inrush.png")


def surge():
    fig, ax = plt.subplots(3, 1, figsize=(8, 7.5), sharex=True)
    for tag, lab, c in (("1kv_265", "as designed", S1), ("1kv_265_rser10", "+10 ohm series", S2),
                        ("1kv_265_rser10_c1_10u", "+10 ohm, C1 10 uF", S3)):
        d = L("surge_%s.npz" % tag)
        if d is None:
            continue
        t = d["t"] * 1e6
        ax[0].plot(t, d["vac"], color=c, label=lab)
        ax[1].plot(t, d["vc1d"], color=c, label=lab)
        ax[2].plot(t, d["vc23d"], color=c, label=lab)
    ax[0].set_xlim(-20, 300)
    ax[0].set_ylabel("V across MOV (V)")
    ax[0].set_title("1 kV / 2 ohm DM surge at the 265 VAC crest (SPICE)", loc="left")
    ax[0].legend()
    ax[1].set_ylabel("C1 dielectric (V)")
    hline(ax[1], 450, "450 V surge rating", CRIT)
    ax[2].set_ylabel("C2/C3 dielectric (V)")
    hline(ax[2], 450, "450 V surge rating", CRIT)
    ax[2].set_xlabel("time after surge trigger (us)")
    save(fig, "surge.png")


def emi():
    e = J("emi.json")
    if not e:
        return
    fig, ax = plt.subplots(2, 1, figsize=(8, 6.5), sharex=True)
    ff = np.logspace(np.log10(9e3), np.log10(30e6), 400)
    sys_ = __import__("sys")
    sys_.path.insert(0, HERE)
    lims = []
    for f in ff:
        q, a = _cispr15(f)
        lims.append((q, a))
    ax[0].plot(ff, [x[0] for x in lims], color=CRIT, ls="--", lw=1, label="CISPR 15 QP limit")
    ax[1].plot(ff, [x[1] if x[1] is not None else np.nan for x in lims], color=CRIT, ls="--", lw=1, label="CISPR 15 AV limit")
    for est in e["est"]:
        if est["line"] != 230:
            continue
        c = S1 if est["l1"] == "full" else S2
        lab = "L1 2.2 mH" if est["l1"] == "full" else "L1 0.5 mH (partly saturated)"
        f = [r["f"] for r in est["rows"]]
        ax[0].plot(f, [r["peak"] for r in est["rows"]], "o", color=c, ms=4, label=lab + ", peak (no detector credit)")
        ax[0].plot(f, [r["qp"] for r in est["rows"]], "-", color=c, lw=1, label=lab + ", QP estimate")
        ax[1].plot(f, [r["av"] for r in est["rows"]], "-", color=c, lw=1, label=lab + ", AV estimate")
    for a in ax:
        a.set_xscale("log")
        a.set_ylim(-20, 120)
        a.set_ylabel("dBuV")
        a.legend(fontsize=7, loc="upper right")
    ax[0].set_title("DM conducted emission estimate, 230 VAC full load (harmonics of 132 kHz)", loc="left")
    ax[1].set_xlabel("frequency (Hz)")
    save(fig, "emi_dm.png")


def _cispr15(f):
    if f < 50e3:
        return 110.0, None
    if f < 150e3:
        return 90 - 10 * np.log10(f / 50e3) / np.log10(3), None
    if f < 500e3:
        q = 66 - 10 * np.log10(f / 150e3) / np.log10(500 / 150)
        return q, q - 10
    if f < 5e6:
        return 56.0, 46.0
    return 60.0, 50.0


def filter_z():
    e = J("emi.json")
    if not e:
        return
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for tag, c, lab in (("full", S1, "L1 2.2 mH"), ("sat", S2, "L1 0.5 mH")):
        z = e["filt"][tag]
        ax.loglog(z["f"], z["z"], color=c, label="|Zout| pi filter, " + lab)
    zin = e["middlebrook"]["226.0"]
    ax.axhline(zin, color=S3, lw=1.4, label="|Zin| flyback at 226 V, 18.6 W (negative resistance)")
    ax.set_xlabel("frequency (Hz)")
    ax.set_ylabel("ohm")
    ax.set_title("Input filter output impedance vs converter input impedance (Middlebrook)", loc="left")
    ax.legend(fontsize=8)
    save(fig, "filter_zout.png")


def ovp():
    fig, ax = plt.subplots(3, 1, figsize=(8, 7), sharex=True)
    for tag, lab, c in (("ol_230_noload_nom", "nominal Vz 9.1, Vshunt 6.4", S1),
                        ("ol_230_noload_low", "low: Vz 8.5, Vshunt 6.0", S2),
                        ("ol_230_noload_high", "high: Vz 9.6, Vshunt 6.85", S3),
                        ("ol_265_noload_wcs", "265 VAC worst stress, low Vz", S4)):
        d = L("fb_%s.npz" % tag)
        if d is None:
            continue
        t = d["t"] * 1e3
        k = t > 0.05
        ax[0].plot(t[k], d["v_vout"][k], color=c, label=lab)
        ax[1].plot(t[k], d["v_bias"][k], color=c, label=lab)
        ax[2].plot(t[k], (d["i_vr7"] + d["i_vr8"])[k] * 1e3, color=c, label=lab)
    ax[0].set_ylabel("V_out (V)")
    ax[0].set_title("Open feedback loop, no load (latch not modelled: trip = BP/M current reaches ISD)", loc="left")
    ax[0].legend(fontsize=7)
    ax[1].set_ylabel("V_bias (V)")
    ax[2].set_ylabel("I into BP/M (mA)")
    ax[2].set_xlabel("time (ms)")
    for v, txt, c in ((4, "ISD min 4 mA", SERIOUS), (6.5, "ISD typ 6.5 mA", INK2), (9, "ISD max 9 mA", CRIT)):
        ax[2].axhline(v, color=c, ls="--", lw=1, label=txt)
    ax[2].set_ylim(0, 15)
    ax[2].legend(fontsize=7, loc="upper left", ncol=2)
    save(fig, "ovp_openloop.png")


def harmonics():
    inp = J("input_stage.json")
    if not inp:
        return
    r = next(x for x in inp["steady"] if x["vac"] == 230 and x["load"] == 1.0)
    h = r["harm"]["h"]
    lim = r["harm"]["lim_classD_perW"]
    n = [k for k in range(3, 40, 2)]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    x = np.arange(len(n))
    ax.bar(x - 0.2, [h[str(k)] * 1e3 for k in n], width=0.38, color=S1, label="line current harmonic (SPICE)")
    ax.bar(x + 0.2, [lim[str(k)] * 1e3 for k in n], width=0.38, color=S2, label="limit, Class C <=25 W option (a)")
    ax.set_xticks(x)
    ax.set_xticklabels(n)
    ax.set_xlabel("harmonic order")
    ax.set_ylabel("mA rms")
    ax.set_title("IEC 61000-3-2 at 230 VAC, 19 W input: 3rd %.0f %% / 5th %.0f %% of fundamental" % (r["harm"]["h3_pct"], r["harm"]["h5_pct"]), loc="left")
    ax.legend()
    ax.grid(axis="x", visible=False)
    save(fig, "harmonics.png")


def bias_load():
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for tag, lab, c in (("nl_265_noload_long", "no load, 150-200 ms of the run", S1),
                        ("fix_nl_265_noload_long_r6", "no load, R6 100R / R7 3.9k", S4),
                        ("nl_265_standby5mA", "5 mA standby, 15-40 ms", S2)):
        d = L("fb_%s.npz" % tag)
        if d is None:
            continue
        ax.plot((d["t"] - d["t"][0]) * 1e3, d["v_bias"], color=c, label=lab)
    d = L("fb_nom_265_full.npz")
    if d is not None:
        ax.axhline(float(np.mean(d["Lv_bias"])), color=S3, lw=1.4, label="full load 0.65 A (mean)")
    hline(ax, 6.4 + 0.875e-3 * 5100, "bias needed for IS2 typ via 5.1k", SERIOUS)
    ax.set_xlabel("time (ms)")
    ax.set_ylabel("V(bias) (V)")
    ax.set_title("Bias winding voltage vs load at 265 VAC (SPICE)", loc="left")
    ax.legend(fontsize=8, loc="lower right")
    save(fig, "bias_vs_load.png")


if __name__ == "__main__":
    fb_wave("wcs_265_full", "Worst-case stress, 265 VAC crest, full load (Lp +10 %, Llk 15 uH, ILIM_max x Fig.25, hot TVS)")
    fb_wave("wcp_180_full", "Worst-case power, 180 VAC valley 219 V, full load (Lp -10 %, Llk 15 uH, ILIM_min Fig.22, 124 kHz)")
    fb_wave("nom_230_full", "Nominal, 230 VAC valley, full load")
    vds_summary()
    input_ripple()
    inrush()
    surge()
    emi()
    filter_z()
    ovp()
    harmonics()
    bias_load()
