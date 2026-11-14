"""Behavioural transient model of the TNY290K flyback (primary + secondary + feedback).

Controller (XSPICE digital, mimics TinySwitch-4 ON/OFF control):
  * clock at fosc; at each rising edge the EN/UV pin is sampled. The cycle is skipped when the
    current pulled out of EN (opto transistor current minus the UV-resistor current flowing in)
    exceeds IDIS.  Otherwise the MOSFET turns on.
  * the MOSFET turns off when the drain current reaches the current limit.  Three limit models:
      'fig22min' / 'fig22typ' / 'fig22max' : peak current vs on-time from datasheet Fig.22
                                              (the TinySwitch-4 line-compensated limit),
      'fig25'                               : ILIM x (1 + 0.05 (didt/150mA/us - 1)), i.e. the
                                              di/dt overshoot of Fig.25 with no line compensation
                                              (conservative upper bound used for stress).
  * leading-edge blanking 215 ns; on-time extension (no DCMAX cut-off) as in TinySwitch-4.
  * not modelled: current-limit state machine (reduced ILIM at light load), frequency jitter,
    auto-restart, BP undervoltage, thermal shutdown.
Transformer: ideal controlled-source transformer on a magnetising inductance with explicit
primary / secondary / bias leakage; a share of the primary leakage flux links the bias winding
(bias_share) so the bias rectifier can peak-charge on the clamp spike.
"""
import numpy as np

_trapz = getattr(np, "trapezoid", None) or getattr(np, "trapz")

import common as cm

D, A, DS = cm.D, cm.A, cm.DS


def pwl_expr(var, pts):
    """Nested-ternary piecewise-linear B-source expression y(var) through pts [(x, y)], clamped."""
    e = "%g" % pts[-1][1]
    for i in range(len(pts) - 2, -1, -1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        seg = "(%g + %g*(%s-%g))" % (y0, (y1 - y0) / (x1 - x0), var, x0)
        e = "(%s < %g ? %s : %s)" % (var, x1, seg, e)
    return "(%s < %g ? %g : %s)" % (var, pts[0][0], pts[0][1], e)


def default_case(**kw):
    c = dict(
        name="nominal", vbus=300.0, lp=cm.LP_NOM, llk=10e-6, bias_share=0.3,
        ilim_mode="fig22typ", ilim=DS["ilim"][1], fosc=DS["fosc"][1], iload=0.65,
        rds=DS["rds_on"][2], tvs_vbr=DS["smbj170a"]["vbr"][1], tvs_rd=20.0,
        vz=9.1, vshunt=DS["vshunt"][1], ctr=1.5, vref=DS["tl431b"]["vref"][1],
        idis=DS["idis"][1], esr_cout=A["esr_cout"], tstop=3.0e-3, tsave=1.8e-3,
        c15=A["c15_eff"], open_loop=False,
    )
    c.update(kw)
    return c


def ilim_threshold_expr(c):
    if c["ilim_mode"].startswith("fig22"):
        col = {"fig22min": 1, "fig22typ": 2, "fig22max": 3}[c["ilim_mode"]]
        # scale so that the curve passes through the chosen ILIM at 5 us (table is normalised to typ)
        scale = DS["ilim"][1]
        pts = [(r[0], r[col] * scale) for r in DS["fig22"]]
        return pwl_expr("V(ton)", pts)
    didt = c["vbus"] / c["lp"]
    k = 1 + DS["fig25_slope"] * (didt / DS["ilim_didt_ref"] - 1)
    return "%g" % (c["ilim"] * k)


def netlist(c, save=None):
    n = cm.NP / cm.NS          # 5
    llk = c["llk"]
    llks = A["llk_sec_frac"] * llk / n ** 2
    llkp = (1 - A["llk_sec_frac"]) * llk
    llkb = max(c["bias_share"] * llkp, 1e-9)
    llka = max(llkp - llkb, 1e-9)
    vbr = c["tvs_vbr"]
    ld = c["iload"]
    vref_err = "0" if not c["open_loop"] else "-100"     # open loop: TL431 never conducts
    txt = f"""* TNY290K flyback {c['name']}
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-5 itl4=200
* ---------------- DC bus (bulk C2||C3 + feed from the rectifier) and C15 at T1
Vbus vs 0 DC {c['vbus']}
Rfeed vs bulk 1.0
Cbulk bulk bk1 {cm.C_BULK} IC={c['vbus']}
Rbesr bk1 bk2 {A['esr_c23'] / 2}
Lbesl bk2 bk3 {A['esl_c23'] / 2}
Vcb bk3 0 0
Lbt bulk bt1 30n
Rbt bt1 pbus 0.02
C15 pbus c15a {c['c15']} IC={c['vbus']}
R15 c15a 0 0.02
* secondary return tied to P_GND for this differential-mode model (Y caps not modelled here)
Vgs gs 0 0
* ---------------- transformer  (dots: drain, S_A, BIASA)
Cw drain pbus {A['cw_pri']}
Rpri drain d1 {A['rp']}
Llka d1 x {llka}
Llkb x m {llkb}
Vlm m m2 0
Lm m2 pbus {c['lp']}
Es s_i gs m pbus {1 / n}
Vsi s_i s_j 0
Fs m pbus Vsi {1 / n}
Rsw s_j s_k {A['rs']}
Llks s_k sa {llks}
Csw sa gs 30p
Eb b_i 0 x pbus {cm.NB / cm.NP}
Vbi b_i b_j 0
Fb x pbus Vbi {cm.NB / cm.NP}
Rbw b_j b_k {A['rb']}
Llkbw b_k biasa 0.3u
* ---------------- TNY290 MOSFET
* Coss discharges inside the die (not through the sense element); ~10 ns gate edges
Coss drain dsw {A['coss']}
Rg gate_a gate_s 1k
Cg gate_s 0 10p
Bsw drain dsw I = V(drain,dsw)*(V(gate_s)/{c['rds']} + 1e-8)
Vsense dsw 0 0
* ---------------- clamp: D5 US1M, R5 22R, (loop L), C5 || SMBJ170A to P_BUS
Vd5 drain d5a 0
D5 d5a clr DUS1M
R5 clr clr2 {D['R5']}
Lcl clr2 pclamp {A['l_clamp_loop']}
C5 pclamp pbus {A['c5_eff']} IC={0.97 * vbr}
Vtvs pclamp tv1 0
D6 pbus tv1 DTVS
.model DTVS D(IS=1e-12 N=1 BV={vbr} IBV=1m RS={c['tvs_rd']} CJO=60p)
.model DUS1M D(IS=1e-8 N=2.2 RS=0.15 TT=40n CJO=15p VJ=0.7 M=0.4 BV=1000 IBV=5u)
* ---------------- bias: D7 US1M, R6 22R, C6 10uF, R7 5.1k -> BP, OVP D8 + R8 47R
D7 biasa biasd DUS1M
R6 biasd bias {c.get('r6', D['R6'])}
C6 bias c6a {A['c6_eff']} IC=11.5
R6e c6a 0 5m
R7 bias r7n {c.get('r7', D['R7'])}
Vr7 r7n bp 0
D8 ovp bias DZ
R8 ovp r8n {D['R8']}
Vr8 r8n bp 0
.model DZ D(IS=1e-14 N=1 BV={c['vz']} IBV=5m NBV=6 RS={DS['bzt52c9v1']['rz']} CJO=50p)
C4 bp 0 {D['C4']} IC=6.3
Ibpl bp 0 DC {DS['is2'][0]}
Vshs bp bsh 0
Bsh bsh 0 I = 0.25*((V(bsh)-{c['vshunt']}) + sqrt((V(bsh)-{c['vshunt']})^2 + 1e-4))
Vhvs bhv bp 0
Bhv 0 bhv I = 1.4m*(1+tanh(({DS['vbp'][1]}-V(bp)-0.03)/0.015))
* ---------------- secondary: D9 MBRS3200, snubber R9/C9, C10||C11, L2, 24 V rail
Vd9 sa d9a 0
D9 d9a vout DMBR
.model DMBR D(IS=3.8e-9 N=1.1 RS=0.05 CJO=150p VJ=0.5 M=0.45 BV=200 IBV=50u)
Vr9 sa r9a 0
R9 r9a snb {D['R9']}
C9 snb vout {D['C9']}
Vco vout co1 0
Cout co1 co2 {cm.C_OUT} IC=24.1
Rco co2 co3 {c['esr_cout'] / 2}
Rlco co3 gs 1u
L2 vout l2a {D['L2']}
RL2 l2a p24 0.05
C24 p24 c24a {A['c24_eff']} IC=24.1
R24 c24a gs 5m
Iload p24 gs DC {ld}
* ---------------- feedback: R12/R13, TL431B, R10 1k, R11 680R, PC817 LED
R12 p24 ref {D['R12']}
R13 ref gs {D['R13']}
R10 p24 fbled {D['R10']}
R11 fbled fbk {D['R11']}
Vls fbled leda 0
Dled leda fbk DLED
.model DLED D(IS=6.2e-14 N=1.8 RS=2 CJO=20p)
Berr erri gs V = V(ref,gs) - {c['vref']} + {vref_err}
Rerr erri errf 1k
Cerr errf gs 0.5n
Btl fbk gs I = 20m*0.5*(1+tanh(V(errf,gs)/2m))*0.5*(1+tanh((V(fbk,gs)-1.9)/0.15))
* ---------------- opto transistor + EN/UV logic
Bopt iopt0 0 V = {c['ctr']}*I(Vls)
Ropt iopt0 iopt 1k
Copt iopt 0 3n
Bdis dis 0 V = (V(iopt) - (V(pbus)-1.2)/{cm.R_UV} - {c['idis']})*1e4
* ---------------- TinySwitch-4 controller (XSPICE)
Vclk clk 0 PULSE(0 1 0 2n 2n 40n {1 / c['fosc']})
Vone one 0 DC 1
Vzero zero 0 DC 0
Bton 0 ton I = V(gate_a)
Cton ton 0 1u
Bgn gate_n 0 V = 1 - V(gate_a)
Sres ton 0 gate_n 0 SRES
.model SRES SW(VT=0.5 VH=0.05 RON=0.01 ROFF=1e9)
Bcmp cmp 0 V = (I(Vsense) - {ilim_threshold_expr(c)})*100
Bleb leb 0 V = (V(ton) - {DS['tleb'][1] * 1e6})*10
Btmx tmx 0 V = (V(ton) - {2.0e6 / c['fosc']})*10
Aadc [clk one zero] [dclk done dzero] adcl
.model adcl adc_bridge(in_low=0.3 in_high=0.7 rise_delay=1n fall_delay=1n)
Aadcc [dis cmp leb tmx] [ddis dcmp dleb dtmx] adcc
.model adcc adc_bridge(in_low=0 in_high=0 rise_delay=1n fall_delay=1n)
Ainv ddis den inv1
.model inv1 d_inverter(rise_delay=1n fall_delay=1n)
Adff den dclk dzero dzero qen qenb dff1
.model dff1 d_dff(clk_delay=1n set_delay=1n reset_delay=1n ic=0)
Aset [qen dclk] dset and1
.model and1 d_and(rise_delay=1n fall_delay=1n)
Arst0 [dcmp dleb] drst0 and1
Arst [drst0 dtmx] drst or1
.model or1 d_or(rise_delay=1n fall_delay=1n)
* SR latch = D flip-flop that is never clocked, with asynchronous set (clock+enable) and reset (ILIM)
Alat dzero dzero dset drst dgate dgaten dff1
Adac [dgate] [gate_a] dacb
.model dacb dac_bridge(out_low=0 out_high=1 t_rise=2n t_fall=2n)
.tran 2n {c['tstop']} {c['tsave']} 10n uic
.end
"""
    if save:
        # store only the vectors we read back (ngspice keeps every node otherwise: GBs on long runs)
        txt = txt.replace(".tran 2n", ".save " + " ".join(save) + "\n.tran 2n")
    if c.get("bus_pwl_file"):
        # valley-fill study (fixes/): bus follows a PWL waveform from the front-end simulation; the local
        # bus capacitance is the 0.47 uF film (the valley-fill caps sit behind diodes in the PWL source)
        w = np.load(c["bus_pwl_file"])
        tb, vb = w["t"] - w["t"][0], w["vbus"]
        per = tb[-1]
        tt, vv = [], []
        k = 0
        while k * per < c["tstop"] + 1e-3:
            sel = np.arange(0, len(tb), max(1, len(tb) // 1500))
            tt += list(tb[sel] + k * per)
            vv += list(vb[sel])
            k += 1
        o = np.argsort(tt)
        tt, vv = np.array(tt)[o], np.array(vv)[o]
        keep = np.concatenate([[True], np.diff(tt) > 1e-9])
        pwl = " ".join("%.7g %.4g" % (a, b) for a, b in zip(tt[keep], vv[keep]))
        txt = txt.replace("Vbus vs 0 DC %s" % c["vbus"], "Vbus vs 0 PWL(%s)" % pwl)
        txt = txt.replace("Rfeed vs bulk 1.0", "Rfeed vs bulk 0.2")
        txt = txt.replace("Cbulk bulk bk1 %s IC=%s" % (cm.C_BULK, c["vbus"]), "Cbulk bulk bk1 0.47e-6 IC=%.4g" % vv[0])
        txt = txt.replace("Rbesr bk1 bk2 %s" % (A["esr_c23"] / 2), "Rbesr bk1 bk2 0.02")
        txt = txt.replace("IC=%s\nR15" % c["vbus"], "IC=%.4g\nR15" % vv[0])
    return txt


VECS = ["v(drain)", "v(pbus)", "v(pclamp)", "i(vsense)", "v(sa)", "v(vout)", "v(p24)", "v(bias)",
        "v(bp)", "i(vsi)", "i(vr7)", "i(vr8)", "i(vshs)", "i(vhvs)", "v(gate_a)", "i(vls)",
        "i(vbus)", "i(vd5)", "i(vtvs)", "i(vd9)", "i(vr9)", "i(vco)", "i(vlm)", "i(vcb)", "v(iopt)",
        "i(vbi)"]


def save_waves(c, t, d, path, span=60e-6):
    """Uniformly resampled snapshot (last `span`) plus a decimated view of the whole saved window."""
    t1 = t[-1]
    tu = np.arange(t1 - span, t1, 2e-9)
    out = {"t": tu}
    for k in ("v(drain)", "v(pbus)", "v(pclamp)", "i(vsense)", "v(sa)", "v(vout)", "v(p24)", "v(bias)",
              "i(vd9)", "i(vtvs)", "i(vd5)", "v(gate_a)", "i(vlm)", "i(vr9)", "i(vbi)"):
        out[k.replace("(", "_").replace(")", "")] = np.interp(tu, t, d[k]).astype(np.float32)
    tl = np.arange(t[0], t1, 0.2e-6)
    out["tl"] = tl
    for k in ("v(p24)", "v(vout)", "v(bias)", "v(gate_a)", "v(iopt)", "i(vr7)", "i(vr8)"):
        out["L" + k.replace("(", "_").replace(")", "")] = np.interp(tl, t, d[k]).astype(np.float32)
    np.savez_compressed(path, **out)


VECS_OL = ["v(vout)", "v(p24)", "v(bias)", "i(vr7)", "i(vr8)", "v(bp)"]


def run_open_loop(c, wave_path=None):
    """Feedback opened (TL431 forced off): output and bias run away until the BP/M current reaches ISD."""
    spice = cm.spice_init()
    d = spice.run(netlist(c, VECS_OL), VECS_OL)
    t = d["x"]
    ibp = d["i(vr7)"] + d["i(vr8)"]
    ibp = np.where(t > 50e-6, ibp, 0.0)          # ignore the uic start-up spike
    m = dict(name=c["name"], vz=c["vz"], vshunt=c["vshunt"], iload=c["iload"], vbus=c["vbus"],
             vout_end=float(d["v(vout)"][-1]), vbias_end=float(d["v(bias)"][-1]))
    # ISD from the datasheet (min/typ/max); the latch is not modelled so the run continues past it
    for tag, isd in zip(("min", "typ", "max"), DS["isd"]):
        k = np.flatnonzero(ibp >= isd)
        if len(k):
            m["trip_" + tag] = dict(t=float(t[k[0]]), vout=float(d["v(vout)"][k[0]]), vbias=float(d["v(bias)"][k[0]]))
        else:
            m["trip_" + tag] = None
    # bias/output relationship for the hand calculation
    m["vbias_vs_vout"] = [[float(np.interp(tt, t, d["v(vout)"])), float(np.interp(tt, t, d["v(bias)"])),
                           float(np.interp(tt, t, ibp))] for tt in np.linspace(t[0], t[-1], 60)]
    if wave_path:
        tl = np.arange(t[0], t[-1], 2e-6)
        np.savez_compressed(wave_path, t=tl, **{k.replace("(", "_").replace(")", ""): np.interp(tl, t, d[k])
                                               for k in VECS_OL})
    return m


VECS_LIGHT = ["v(p24)", "v(vout)", "v(bias)", "i(vr7)", "i(vr8)", "i(vhvs)", "v(gate_a)", "i(vsense)",
              "v(iopt)", "i(vls)", "v(drain)", "v(pbus)", "v(bp)"]


def run_light(c, wave_path=None):
    """Light / no-load: long run (pulses are ms apart), reduced vector set."""
    spice = cm.spice_init()
    net = netlist(c, VECS_LIGHT)
    if not c.get("fine"):
        net = net.replace(" 10n uic", " 50n uic")
    d = spice.run(net, VECS_LIGHT)
    t = d["x"]
    T = t[-1] - t[0]
    gate = d["v(gate_a)"] > 0.5
    on_edges = np.flatnonzero(np.diff(gate.astype(int)) == 1)
    off_edges = np.flatnonzero(np.diff(gate.astype(int)) == -1)
    v24 = d["v(p24)"]
    # TL431 cathode current = R11 current + LED current = (V(fbled)-V(fbk))/R11 + I_led; approximate with
    # the LED current and a 1.05 V LED drop across R11 (checked by hand in calc.py)
    m = dict(name=c["name"], vbus=c["vbus"], iload=c["iload"], light=True,
             f_pulses=len(on_edges) / T,
             ipk=float(np.max(d["i(vsense)"][off_edges])) if len(off_edges) else 0.0,
             v24=_mean(t, v24), v24_pp=float(v24.max() - v24.min()),
             vbias=_mean(t, d["v(bias)"]), vbias_min=float(d["v(bias)"].min()), vbias_max=float(d["v(bias)"].max()),
             i_r7=_mean(t, d["i(vr7)"]), i_r7_min=float(d["i(vr7)"].min()), i_zener=_mean(t, d["i(vr8)"]),
             i_hv=_mean(t, d["i(vhvs)"]), vbp_min=float(d["v(bp)"].min()),
             i_led=_mean(t, d["i(vls)"]), i_led_max=float(d["i(vls)"].max()),
             i_opto=_mean(t, d["v(iopt)"]), i_opto_max=float(d["v(iopt)"].max()),
             i_uv=float(np.mean((d["v(pbus)"] - 1.2) / cm.R_UV)),
             vds_max=float(d["v(drain)"].max()))
    if wave_path:
        tl = np.arange(t[0], t[-1], 0.5e-6)
        np.savez_compressed(wave_path, t=tl, **{k.replace("(", "_").replace(")", ""): np.interp(tl, t, d[k]).astype(np.float32)
                                               for k in ("v(p24)", "v(bias)", "v(gate_a)", "v(iopt)", "i(vls)")})
    return m


def run_case(c, keep=False, wave_path=None):
    if c.get("open_loop"):
        return run_open_loop(c, wave_path), None
    if c.get("light"):
        return run_light(c, wave_path), None
    spice = cm.spice_init()
    d = spice.run(netlist(c, VECS), VECS)
    t = d["x"]
    m = measure(c, t, d)
    if wave_path:
        save_waves(c, t, d, wave_path)
    if keep:
        return m, d
    return m, None


def _mean(t, y):
    return float(_trapz(y, t) / (t[-1] - t[0]))


def _rms(t, y):
    return float(np.sqrt(_trapz(y * y, t) / (t[-1] - t[0])))


def measure(c, t, d):
    vd = d["v(drain)"]
    pb = d["v(pbus)"]
    T = t[-1] - t[0]
    gate = d["v(gate_a)"] > 0.5
    on_edges = np.flatnonzero(np.diff(gate.astype(int)) == 1)
    n_on = len(on_edges)
    ncyc = T * c["fosc"]
    ilm = -d["i(vlm)"]                          # magnetising current, positive while storing energy
    # magnetising current at each turn-on edge -> CCM indicator
    i_at_on = ilm[on_edges] if n_on else np.array([0.0])
    isec = d["i(vsi)"]
    v24 = d["v(p24)"]
    off_edges = np.flatnonzero(np.diff(gate.astype(int)) == -1)
    isense = d["i(vsense)"]
    ipk = float(np.max(isense[off_edges])) if len(off_edges) else 0.0
    ipk_min = float(np.min(isense[off_edges])) if len(off_edges) else 0.0
    # uniform 5 ns grid, 50 ns moving average for the diode peak (removes Cj charge spikes)
    tu = np.arange(t[0], t[-1], 5e-9)
    id9u = np.convolve(np.interp(tu, t, d["i(vd9)"]), np.ones(10) / 10, mode="same")
    m = dict(
        name=c["name"], vbus=c["vbus"], iload=c["iload"], lp=c["lp"], llk=c["llk"], ilim_mode=c["ilim_mode"],
        fosc=c["fosc"],
        vds_max=float(np.max(vd)),
        vds_over_bus=float(np.max(vd - pb)),
        vclamp_max=float(np.max(d["v(pclamp)"] - pb)),
        ipk=ipk, ipk_min=ipk_min, i_spike=float(np.max(isense)),
        f_sw=n_on / T,
        ilm_max=float(np.max(ilm)),
        i_on_max=float(np.max(i_at_on)),
        ccm_frac=float(np.mean(i_at_on > 0.02)) if n_on else 0.0,
        duty_cycles=n_on / ncyc,
        ton_mean=float(np.sum(gate[:-1] * np.diff(t)) / max(n_on, 1)),
        p_tvs=_mean(t, d["i(vtvs)"] * (d["v(pclamp)"] - pb)),
        p_r5=_mean(t, d["i(vd5)"] ** 2 * D["R5"]),
        i_d5_rms=_rms(t, d["i(vd5)"]),
        p_clamp=_mean(t, d["i(vd5)"] * (vd - pb)),
        v24=_mean(t, v24), v24_pp=float(np.max(v24) - np.min(v24)),
        vout=_mean(t, d["v(vout)"]), vout_pp=float(np.max(d["v(vout)"]) - np.min(d["v(vout)"])),
        id9_pk=float(np.max(id9u)), id9_pk_raw=float(np.max(d["i(vd9)"])),
        p_d9=_mean(t, d["i(vd9)"] * (d["v(sa)"] - d["v(vout)"])), id9_rms=_rms(t, d["i(vd9)"]), id9_avg=_mean(t, d["i(vd9)"]),
        icout_rms=_rms(t, d["i(vco)"]),
        p_r9=_mean(t, d["i(vr9)"] ** 2 * D["R9"]),
        vr_d9_max=float(np.max(d["v(vout)"] - d["v(sa)"])),
        vbias=_mean(t, d["v(bias)"]), vbias_max=float(np.max(d["v(bias)"])),
        vbp=_mean(t, d["v(bp)"]),
        i_r7=_mean(t, d["i(vr7)"]), i_zener=_mean(t, d["i(vr8)"]), i_zener_pk=float(np.max(d["i(vr8)"])),
        i_bp_ext_pk=float(np.max(d["i(vr7)"] + d["i(vr8)"])),
        i_hv=_mean(t, d["i(vhvs)"]), i_shunt=_mean(t, d["i(vshs)"]),
        p_in=_mean(t, -d["i(vbus)"] * c["vbus"]),
        p_out=_mean(t, v24 * c["iload"]),
        i_pri_rms=_rms(t, d["i(vsense)"]),
        i_bulk_hf_rms=_rms(t, d["i(vcb)"] - _mean(t, d["i(vcb)"])),
        i_led=_mean(t, d["i(vls)"]), i_opto=_mean(t, d["v(iopt)"]),
        i_bias_pk=float(np.max(d["i(vbi)"])),
    )
    m["p_mosfet_cond"] = m["i_pri_rms"] ** 2 * c["rds"]
    m["b_pk"] = c["lp"] * m["ilm_max"] / (cm.NP * DS["efd20"]["ae"])
    m["b_pk_amin"] = c["lp"] * m["ilm_max"] / (cm.NP * DS["efd20"]["amin"])
    m["eff"] = m["p_out"] / m["p_in"] if m["p_in"] > 0 else 0
    return m


if __name__ == "__main__" and len(cm.sys.argv) > 1:
    import json
    import time
    case = json.loads(open(cm.sys.argv[1]).read())
    t0 = time.time()
    m, _ = run_case(default_case(**case), wave_path=cm.sys.argv[3] if len(cm.sys.argv) > 3 else None)
    m["runtime_s"] = time.time() - t0
    with open(cm.sys.argv[2], "w") as f:
        json.dump(m, f, indent=1)
elif __name__ == "__main__":
    import time
    t0 = time.time()
    c = default_case(name="smoke", vbus=300.0, tstop=1.5e-3, tsave=0.8e-3)
    m, d = run_case(c, keep=True)
    print("%.1f s" % (time.time() - t0))
    for k, v in m.items():
        print(k, v)
