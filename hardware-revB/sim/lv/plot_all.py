"""Plots for sim/lv (run with C:\\Python38\\python.exe: numpy + matplotlib). Reads out/*.npz / *.json."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
S1, S2, S3, S4 = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"     # categorical slots 1-4 (fixed order)
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
REF = "#8a8984"                                                 # reference/limit lines (neutral)

plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "font.size": 9, "axes.titlesize": 10, "axes.titlecolor": INK,
    "legend.frameon": False, "lines.linewidth": 1.5, "text.color": INK,
})


def load(name):
    return np.load(os.path.join(OUT, name), allow_pickle=True)


def jload(name):
    with open(os.path.join(OUT, name)) as f:
        return json.load(f)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name), dpi=130)
    plt.close(fig)
    print("wrote", name)


def limit(ax, y, text, horiz=True):
    if horiz:
        ax.axhline(y, color=REF, lw=1, ls="--")
        ax.annotate(text, (1.0, y), xycoords=("axes fraction", "data"), ha="right", va="bottom", color=INK2, fontsize=8)
    else:
        ax.axvline(y, color=REF, lw=1, ls="--")
        ax.annotate(text, (y, 1.0), xycoords=("data", "axes fraction"), ha="left", va="top", color=INK2, fontsize=8, rotation=90)


def led_fit():
    import sys
    sys.path.insert(0, HERE)
    import common as C
    d = load("t1_led_mc.npz")
    i = np.logspace(-3, np.log10(0.5), 300)
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.plot(d["fit_v"], 1e3 * d["fit_i"], "o", ms=4, color=S1, label="DS216 Fig. 4c (digitized)")
    ax.plot(C.vf_led(i, tc=0), 1e3 * i, color=S2, label="model a + b ln I + c I")
    ax.set_xlabel("Vf per LED (V), Tj 25 C")
    ax.set_ylabel("I (mA)")
    ax.set_yscale("log")
    limit(ax, 60.8, "61 mA design point")
    limit(ax, 480, "480 mA abs max DC")
    ax.legend(loc="upper left")
    ax.set_title("LUXEON 2835 HE I-V model (fit residual < 1 mV)")
    save(fig, "led_iv_model.png")


def led_mc():
    d = load("t1_led_mc.npz")
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.6))
    ax = axs[0]
    bins = np.linspace(55, 150, 96)
    for key, col, lab in (("binK_str5C_R10", S1, "10 R ballast (design)"), ("binK_str5C_R22", S2, "22 R ballast"),
                          ("binK_str5C_R0", S3, "no ballast")):
        imax = 1e3 * d[key + "_I"].max(axis=1)
        ax.hist(imax, bins=bins, histtype="step", lw=1.5, color=col, label=lab)
    ax.set_xlabel("highest string current in the channel (mA)")
    ax.set_ylabel("runs (of 5000)")
    ax.set_title("Max string current, Vf bin K, +-5 C per string")
    ax.axvline(60.8, color=REF, lw=1, ls="--")
    ax.legend()
    ax = axs[1]
    bins = np.linspace(1.0, 2.2, 61)
    for key, col, lab in (("binK_str5C_R10", S1, "10 R ballast (design)"), ("binK_str5C_R22", S2, "22 R ballast"),
                          ("binK_str5C_R0", S3, "no ballast")):
        fl = d[key + "_flux"]
        ax.hist(fl.max(axis=1) / fl.min(axis=1), bins=bins, histtype="step", lw=1.5, color=col, label=lab)
    ax.set_xlabel("brightest / dimmest string flux")
    ax.set_ylabel("runs")
    ax.set_title("String-to-string brightness ratio")
    save(fig, "led_mc_sharing.png")


def buck():
    d = load("t3_buck.npz")
    fig, axs = plt.subplots(2, 1, figsize=(7, 5), sharex=True)
    t = 1e6 * (d["nominal__t"] - d["nominal__t"][0])
    axs[0].plot(t, 1e3 * d["nominal__i(vil)"], color=S1, label="inductor")
    axs[0].plot(t, 1e3 * d["nominal__i(vled)"], color=S2, label="LED array (7 strings)")
    axs[0].set_ylabel("current (mA)")
    axs[0].legend(loc="lower right", ncol=2)
    axs[0].set_title("Nominal 24.1 V, 426 mA set point: steady state (SPICE)")
    axs[1].plot(t, d["nominal__v(sw)"], color=S1)
    axs[1].set_ylabel("V(SW) (V)")
    axs[1].set_xlabel("time (us)")
    save(fig, "buck_steady_state.png")


def open_load():
    d = load("t3_buck.npz")
    t = 1e6 * d["open_load__t"]
    fig, axs = plt.subplots(2, 1, figsize=(7, 5), sharex=True)
    axs[0].plot(t, d["open_load__v(uvp)"], color=S1, label="V(UVP)")
    limit(axs[0], 1.4, "1.4 V CV mode")
    limit(axs[0], 1.0, "1.0 V fault/stop")
    axs[0].set_ylabel("V")
    axs[0].set_ylim(0, 5)
    axs[0].set_title("LED board disconnected at 500 us (CV + fault emulation)")
    axs[1].plot(t, 1e3 * d["open_load__i(vil)"], color=S1, label="inductor current")
    axs[1].set_ylabel("mA")
    axs[1].set_xlabel("time (us)")
    ax2 = axs[1]
    ax2.fill_between(t, 0, 500 * d["open_load__v(flt)"], color=S2, alpha=0.25, lw=0, label="FAULT asserted")
    ax2.legend(loc="upper right")
    save(fig, "uvp_open_load.png")


def pwm():
    p = jload("t4_detail.json")
    t3 = jload("t3_detail.json")
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    for tag, col, lab in (("bleed100k", S1, "ideal COMP hold, 100 k bleed (design)"), ("nobleed", S2, "ideal COMP hold, no bleed")):
        rows = [r for r in p["sweep"] if r["tag"] == tag]
        ax.plot([100 * r["d_global"] for r in rows], [r["ratio"] for r in rows], "o-", color=col, label=lab, ms=5)
    rows = [r for r in t3["pwm_sweep"] if r["d_int"] < 1]
    ax.plot([100 * r["d_global"] for r in rows], [r["il_avg"] / r["ideal"] for r in rows], "s--", color=S3, ms=5,
            label="RDAMP 1M drains held COMP (pessimistic)")
    ax.set_xscale("log")
    ax.set_xlabel("brightness setting, % of full (hybrid PWM region < 12.5 %)")
    ax.set_ylabel("LED average current / ideal")
    ax.set_ylim(-0.05, 1.8)
    limit(ax, 1.0, "ideal")
    ax.legend(loc="upper left", fontsize=8)
    ax.set_title("Deep dimming linearity, 20 kHz PWM (SPICE)")
    save(fig, "dim_pwm_linearity.png")


def lmr():
    d = load("t6_lmr.npz")
    f = d["f"]
    keys = [k for k in d.files if k.endswith("350mA") and not k.startswith("tr_")]
    fig, axs = plt.subplots(2, 1, figsize=(6.5, 5), sharex=True)
    pick = [("TI_ref_8.2uH-7uF_eff_@350mA", S1, "TI Table 8-1 filter (calibration)"),
            ("design_10uH-17uF_eff_@350mA", S2, "design 10 uH / 17 uF eff"),
            ("design_10uH-32uF_(no_derating)_@350mA", S3, "design, 32 uF no derating")]
    for k, col, lab in pick:
        if k not in d.files:
            continue
        T = d[k]
        axs[0].semilogx(f, 20 * np.log10(np.abs(T)), color=col, label=lab)
        axs[1].semilogx(f, 180 + np.degrees(np.unwrap(np.angle(T))), color=col)
    axs[0].axhline(0, color=REF, lw=1, ls="--")
    axs[0].set_ylabel("loop gain (dB)")
    axs[0].legend(fontsize=8)
    axs[0].set_title("LMR51610Y loop gain at 350 mA (assumed internal comp.)")
    axs[1].set_ylabel("phase margin (deg)")
    axs[1].set_xlabel("frequency (Hz)")
    axs[1].axhline(45, color=REF, lw=1, ls="--")
    save(fig, "lmr_loop_gain.png")
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for name, col, lab in (("ti_ref", S1, "TI ref filter (7 uF eff), 5 mA idle"), ("design", S2, "design (17 uF eff), 5 mA idle"),
                           ("design_deepPFM", S3, "design, 0.5 mA idle (deep PFM)")):
        t = 1e6 * d["tr_%s_t" % name]
        ax.plot(t, d["tr_%s_v" % name], color=col, label=lab)
    j = jload("t6_detail.json")
    ax.axhline(3.0, color=REF, ls="--", lw=1)
    ax.annotate("ESP32-C6 min 3.0 V", (1.0, 3.0), xycoords=("axes fraction", "data"), ha="right", va="bottom", color=INK2, fontsize=8)
    ax.set_xlabel("time (us)  (5 -> 350 mA at 200 us, back at 400 us)")
    ax.set_ylabel("3V3 (V), nominal set point")
    ax.legend(loc="lower right", fontsize=8)
    ax.set_title("3V3 load step, SPICE (PFM-like light load, assumed comp.)")
    save(fig, "lmr_load_step.png")
    fig, axs = plt.subplots(2, 1, figsize=(6.5, 4.6), sharex=True, gridspec_kw=dict(height_ratios=[1, 2]))
    t = 1e3 * d["pu_t"]
    axs[0].plot(t, d["pu_vin"], color=S1)
    axs[0].set_ylabel("+24V (V)")
    axs[1].plot(t, d["pu_v33"], color=S1, label="3V3")
    axs[1].plot(t, d["pu_en"], color=S2, label="ESP32 EN (10k/1uF)")
    axs[1].axhline(0.75 * 3.3, color=REF, lw=1, ls="--")
    axs[1].set_ylabel("V")
    axs[1].set_xlabel("time (ms)")
    axs[1].legend(loc="lower right")
    axs[0].set_title("Power-up: 24 V ramp (assumed 10 ms), LMR soft start 2.3 ms")
    save(fig, "lmr_powerup.png")


def adc():
    j = jload("t2_detail.json")["adc"]
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.6))
    for key, col, lab in (("10k", S1, "R73 = 10 k (design)"), ("5k", S2, "R73 = 4.7 k"), ("3k", S3, "R73 = 3.3 k")):
        if key not in j:
            continue
        r = j[key]
        axs[0].plot(r["t"], r["v"], color=col, label=lab)
        axs[1].plot(r["t"], r["err"], color=col, label=lab)
    axs[0].axhspan(0.1, 2.9, color=GRID, alpha=0.35, lw=0)
    axs[0].set_xlabel("LED board temperature (C)")
    axs[0].set_ylabel("ADC input (V)")
    axs[0].set_title("NTC divider output (shaded: usable ADC range)")
    axs[0].legend(fontsize=8)
    axs[1].set_xlabel("temperature (C)")
    axs[1].set_ylabel("worst-case error (K)")
    axs[1].set_title("Error: ADC +-20 mV, 3V3 +-3 %, R/NTC/B 1 %")
    axs[1].axvspan(70, 110, color=GRID, alpha=0.35, lw=0)
    save(fig, "adc_ntc.png")


if __name__ == "__main__":
    for fn in (led_fit, led_mc, buck, open_load, pwm, lmr, adc):
        try:
            fn()
        except Exception as e:  # keep going, report
            print("plot %s failed: %r" % (fn.__name__, e))
