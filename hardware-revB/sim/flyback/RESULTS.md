# Primary / mains-side verification - Open Vettam 15CCT rev B flyback

Scope: 230 VAC (180-265 VAC) input, fuse, MOV, X2, bridge, pi filter, TNY290K flyback, clamp, transformer, bias/OVP,
secondary rectifier and the TL431/PC817 feedback, simulated against `scripts/design_main.py` (values and nets are read
and asserted by `common.py`, so these scripts fail if the design changes). No design file was modified.

Run everything: `C:\Users\angel\AppData\Local\Programs\KiCad\10.0\bin\python.exe run_all.py` (about 25 min on
12 cores; the flyback cases run in parallel). Plots need `C:\Python38\python.exe plots.py` (run_all calls it).

| Script | What |
|---|---|
| `common.py` | design values from design_main.py, datasheet numbers, parasitic assumptions |
| `fb_model.py` | ngspice netlist of the flyback with an XSPICE TinySwitch-4 (ON/OFF, EN sampling, ILIM vs on-time, LEB, on-time extension) |
| `run_flyback.py` | 44 transient cases: nominal / worst-power / worst-stress corners, light load, open-loop OVP, CTR extremes |
| `input_stage.py` | rectifier + pi filter + constant-power load: ripple, RMS currents, harmonics, inrush at the crest |
| `surge.py` | IEC 61000-4-5 combination-wave generator + CDN + MOV model, 1 kV / 0.5 kV L-N, fixes |
| `emi.py` | DM conducted emission: SPICE AC transfer through LISN + filter, Fourier of the drain current |
| `calc.py` | hand calculations: UV, OVP, setpoint, flux, power, hold-up, ratings |
| `plots.py`, `make_report.py` | figures in `out/`, this file |

## Datasheet values used (TNY290, TinySwitch-4 datasheet Rev. H 09/26, Power Integrations)

fOSC 124/132/140 kHz (jitter 8 kHz p-p, 1 kHz); DCMAX 62/67 %; IDIS 90/122/150 uA; VEN 1.8/2.2/2.6 V (+25 uA);
IS1 330 uA; IS2 (TNY290) 875/930 uA; BP/M 5.6/5.85/6.3 V; VSHUNT (2 mA) 6.0/6.4/6.85 V; ILUV 23.75/25/26.25 uA
(Fig.29: ~1.03x at -20 C); EN/UV reset hysteresis 3/5/8 uA; ILIMIT standard (0.1 uF) 698/750/802 mA at
di/dt 150 mA/us; I2f 0.9-1.12 x typ; IINIT >= 0.725 x ILIMIT(min); tLEB 170/215 ns; tILD 150 ns; ISD 4/6.5/9 mA;
RDS(on) 2.6/3.0 ohm (25 C), 3.9/4.5 ohm (100 C); BVDSS 725 V at 25 C (Fig.23: ~0.975x at -20 C); peak drain current
1360 mA abs max; PI checklist: V_DS <= 675 V at max line and overload; minimum bias feed 1 mA, R chosen for 1.4 x IS2(max).
Fig.22 (peak current vs on-time, TNY288-290) and Fig.25 (ILIM vs di/dt) are digitised in `common.py`.
Others: Littelfuse 392 2.00 A: melting I2t 29.0 A2s, 0.0298 ohm, breaking 25 A @ 250 VAC. TPS922053 VIN abs max
65 V (63 V recommended). SMBJ170A VBR 189-209 V, Vc 275 V @ 2.2 A. TDK SIOV K275: 430 V +-10 % @ 1 mA, 710 V @ 10 A
(4032 values from the series, not a part-specific sheet). Fastron 07HCP-222K-50: 2.2 mH, 5.3 ohm, 190 mA (distributor
listing). 3F3 Bsat ~0.35-0.37 T at 100 C. EFD20 Ae 31 mm2, Amin 29 mm2.

## Model assumptions that move the results most

1. **TinySwitch-4 current limit vs on-time.** Fig.22 (line-compensated, peak falls to ~0.86 x ILIM at 1.5 us) is used
   for nominal and power cases; Fig.25 (ILIM_max x di/dt overshoot, no compensation, 0.88 A at 265 VAC) for stress.
   The two figures disagree; the stress corner is therefore conservative by up to ~25 % in peak current.
2. **Current-limit state machine not modelled** (full ILIM at light load), so light-load bias, ripple and pulse rate
   are approximate. Auto-restart, OVP latch and jitter are not modelled (OVP is evaluated as "BP current reaches ISD").
3. **Leakage / bias coupling:** Llk 10 uH (15 uH worst), 15 % of it on the secondary; 30 % (50 % worst) of the primary
   leakage flux links the bias winding. This sets how far the bias rides above Vout x Nb/Ns at full load (OVP margin).
4. **L1 saturation** (drum, 0.25 A assumed Isat, 15 % residual L) decides power-on overshoot and how much surge charge
   reaches C2/C3. Sensitivities (30 %, 50 %, linear) are shown.
5. **Electrolytic ESR** (C1 4 ohm, C2/C3 3 ohm each at 100 kHz) - lower ESR raises inrush, surge dielectric voltage and
   DM noise; no oxide over-voltage conduction is modelled.
6. **Surge generator**: fitted 1.2/47 us - 8/24 us, 2.0 ohm, 10 uF storage, coupled through 18 uF, 1.5 mH decoupling.
7. **D5 forward recovery** is not in the SPICE diode; a 12 V allowance is added to every V_DS figure.
8. Drain ringing after the clamp interval is under-damped in the model (no AC winding resistance / core loss), which
   inflates D9 peak/RMS by ~20-30 % (conservative).

## Results

### 1. Flyback transient (SPICE, behavioural TinySwitch-4)

| Quantity | Value | Source | Limit | Margin | Status |
|---|---|---|---|---|---|
| V_DS peak, 265 VAC crest, nominal (Llk 10 uH) | 598 V (SPICE 586 + 12 V Vfr) | SPICE | 725 V (>=10 % margin), PI 675 V | +17 % | PASS |
| V_DS peak, 265 VAC, Llk 15 uH | 599 V (SPICE 587 + 12 V Vfr) | SPICE | 725 V (>=10 % margin), PI 675 V | +17 % | PASS |
| V_DS peak, 265 VAC, worst stress corner | 629 V (SPICE 617 + 12 V Vfr) | SPICE | 725 V (>=10 % margin), PI 675 V | +13 % | PASS |
| V_DS worst stress vs BVDSS at -20 C (~0.975 x 725 = 707 V) | 629 V | SPICE + Fig.23 | 707 V | +11 % | PASS |
| Clamp power (TVS+R5+D5), nominal 180-265 VAC full load | 0.21-0.24 W | SPICE | - | - | info |
| TVS SMBJ170A worst dissipation (Llk 15 uH, 180 VAC) | 0.41 W -> Tj ~106 C at 65 C ambient (100 C/W) | SPICE + hand | Tj 150 C | +29 % | PASS |
| R5 22R 2010 dissipation (worst) | 22 mW | SPICE | 0.5 W (2010) | +96 % | PASS |
| +24 V average, all closed-loop cases | 23.99-24.21 V | SPICE | 24.1 V +-2 % | - | PASS |
| +24 V ripple p-p (after L2), worst | 350 mV | SPICE | 0.48 V (2 %) | +27 % | PASS |
| Low line 180 VAC, valley 219 V (C -20 %), Lp -10 %, ILIM_min (Fig.22 min), 124 kHz, Llk 15 uH: +24 V at 0.65 A | 24.05 V, 84 % of clock cycles used | SPICE | regulates | est. capability 18.6 W | PASS |
| Same corner at 0.80 A (transformer-spec rating, 19.3 W) | 23.88 V, 99 % cycles (at its limit) | SPICE | regulates | ~19.1 W max | WARN |
| Nominal corner, 180 VAC, 0.80 A | 24.03 V, 73 % cycles | SPICE | regulates | - | PASS |
| Lowest bus that still holds 24 V at 0.65 A (worst-power corner) | <= 100 V (24.1 V at 100 V, 83 % cycles) | SPICE | - | - | info |
| D9 peak current (50 ns avg) / RMS / avg, worst | 5.6 A / 1.42 A / 0.65 A | SPICE | 3 A avg | - | PASS |
| D9 forward loss (no reverse leakage in model) | 0.49 W -> ~+39 C (80 C/W) | SPICE + hand | Tj 150 C | - | PASS |
| Ripple current per 220 uF output cap, worst (equal sharing) | 0.56 A rms | SPICE | 0.8 A | +30 % | PASS |
| MBRS3200 peak reverse voltage incl. ringing | 133 V | SPICE | 200 V | +34 % | PASS |
| Snubber R9 47R dissipation (worst) | 0.18 W | SPICE | 1 W (2512) | +82 % | PASS |
| Efficiency at full load (SPICE, no core / AC-winding / switching losses) | 89.6-90.1 % | SPICE | - | - | info |

V_DS values include a 12 V allowance for D5 (US1M) forward recovery, which the SPICE diode model does not produce. The surge and power-on cases are in tables 4/5 and in `out/vds_summary.png`.

### 2. Transformer (EFD20, 3F3, Np 90)

| Quantity | Value | Source | Limit | Margin | Status |
|---|---|---|---|---|---|
| B_pk nominal, 180 VAC (Ae / Amin) | 0.211 / 0.226 T | SPICE | 0.35 T (3F3, 100 C) | +35 % | PASS |
| B_pk nominal, 265 VAC (Ae / Amin) | 0.196 / 0.209 T | SPICE | 0.35 T (3F3, 100 C) | +40 % | PASS |
| B_pk worst: Lp +10 %, I_pk 0.877 A (ILIM_max x Fig.25 overshoot) (Ae / Amin) | 0.288 / 0.308 T | SPICE | 0.35 T | +12 % | WARN |
| B_pk with the spec's A_L +-3 % (834 uH), same current | 0.264 / 0.282 T | hand | 0.35 T | +19 % | PASS |
| Audible-noise guideline (PI: B_pk < 0.30 T) | nominal 0.21 T, worst 0.29 T | SPICE | 0.30 T | - | PASS (nominal) |
| Mode at nominal (Lp 810 uH, ILIM typ) | DCM/boundary: I_mag at turn-on <= 22 mA | SPICE | - | - | info |
| Mode at 180 VAC, Lp +10 %, ILIM_max | CCM in 65 % of cycles, I_on up to 0.32 A | SPICE | I_on < IINIT = 0.725 x 0.698 = 0.51 A | +36 % | PASS |
| Mode at 100-120 V bus (brown-out), Lp -10 % | CCM, I_on up to 0.27 A | SPICE | 0.51 A | +46 % | PASS |

Fig.25 (ILIM vs di/dt, no line compensation) is used as the upper bound; Fig.22 (peak current vs on-time, the TinySwitch-4 line-compensated limit) gives lower peaks at high line (0.65 A at 265 VAC nominal). EFD20: Ae 31 mm2, Amin 29 mm2.

### 3. Bias winding and latching OVP

| Quantity | Value | Source | Limit | Margin | Status |
|---|---|---|---|---|---|
| V_bias at full load, nominal 180-265 VAC | 12.5-12.6 V | SPICE | - | - | info |
| V_bias highest in normal operation (case wcs_180_full) | 13.4 V | SPICE | OVP trip min 14.5 V | +7 % | WARN |
| Zener D8 conduction onset (8.35 V @0.1 mA + Vshunt 6.0 V min) | 13.9 V bias | hand | > 13.4 V | +0.5 V | WARN |
| V_bias at no load, 265 VAC (150-200 ms of a 200 ms run, avg / min) | 8.2 / 8.0 V | SPICE | - | - | info |
| V_bias at 5 mA standby | 9.5 V | SPICE | - | - | info |
| R7 current into BP at full load (min) | 1.21 mA | SPICE | IS2 max 0.93 mA | +30 % | PASS |
| R7 current at no load (avg at Vshunt 6.4 V / worst: bias min, Vshunt 6.85 V) | 0.34 / 0.23 mA | SPICE + hand | IS1 0.33 mA (typ) | -30 % | WARN |
| OVP trip (min: Vz 8.35, Vshunt 6.00, ISD 4.0 mA) | V_bias 14.5 V -> V_out 29.7 V | hand + SPICE open loop | SS34 40 V, TL431 37 V, caps 50 V, TPS922053 65 V | +26 % to 40 V | PASS |
| OVP trip (typ: Vz 9.10, Vshunt 6.40, ISD 6.5 mA) | V_bias 15.8 V -> V_out 33.1 V | hand + SPICE open loop | SS34 40 V, TL431 37 V, caps 50 V, TPS922053 65 V | +17 % to 40 V | PASS |
| OVP trip (max: Vz 9.60, Vshunt 6.85, ISD 9.0 mA) | V_bias 16.9 V -> V_out 37.2 V | hand + SPICE open loop | SS34 40 V, TL431 37 V, caps 50 V, TPS922053 65 V | +7 % to 40 V | WARN |
| Open-loop SPICE 230_noload_low: V_out when I_BP reaches ISD 4 / 6.5 / 9 mA | 30.2 / 31.1 / 31.7 V | SPICE | 40 V (SS34) | +21 % | PASS |
| Open-loop SPICE 230_noload_nom: V_out when I_BP reaches ISD 4 / 6.5 / 9 mA | 32.3 / 33.1 / 33.9 V | SPICE | 40 V (SS34) | +15 % | PASS |
| Open-loop SPICE 230_noload_high: V_out when I_BP reaches ISD 4 / 6.5 / 9 mA | 34.2 / 35.1 / 35.8 V | SPICE | 40 V (SS34) | +10 % | PASS |
| Open-loop SPICE 265_noload_wcs: V_out when I_BP reaches ISD 4 / 6.5 / 9 mA | 29.3 / 30.1 / 30.9 V | SPICE | 40 V (SS34) | +23 % | PASS |
| Variant R6 100R + R7 3.9k (not recommended): full-load bias / no-load bias / OVP V_out trip | 11.9 V / 6.5 V / 34.5-37.5 V | SPICE | - | - | info |

TinySwitch-4: BP/M shunt 6.0/6.4/6.85 V, ISD 4/6.5/9 mA, IS1 330 uA, IS2 (TNY290) 875/930 uA. The bias rides ~4 V higher at full load than at no load because the bias rectifier peak-charges on the leakage spike (bias_share = share of primary leakage flux linking the bias winding: 0.3 nominal, 0.5 worst).

### 4. Input stage (fuse, X2, bridge, C1-L1-C2/C3)

| Quantity | Value | Source | Limit | Margin | Status |
|---|---|---|---|---|---|
| Bulk P_BUS valley / peak, 180 VAC full load (Pin 18.6 W) | 226 / 253 V | SPICE | - | - | info |
| Bulk P_BUS valley / peak, 230 VAC full load (Pin 18.6 W) | 303 / 324 V | SPICE | - | - | info |
| Bulk P_BUS valley / peak, 265 VAC full load (Pin 18.6 W) | 355 / 373 V | SPICE | - | - | info |
| Hold-up from valley to 100 V (min operating bus), 180 VAC, C x1.0 | 27 ms | hand (SPICE Vmin) | >= 10 ms | +173 % | PASS |
| Hold-up from valley to 100 V (min operating bus), 180 VAC, C x0.8 | 20 ms | hand (SPICE Vmin) | >= 10 ms | +102 % | PASS |
| Hold-up from valley to 100 V (min operating bus), 230 VAC, C x1.0 | 54 ms | hand (SPICE Vmin) | >= 10 ms | +440 % | PASS |
| Hold-up from valley to 100 V (min operating bus), 230 VAC, C x0.8 | 41 ms | hand (SPICE Vmin) | >= 10 ms | +314 % | PASS |
| Hold-up from valley to 100 V (min operating bus), 265 VAC, C x1.0 | 77 ms | hand (SPICE Vmin) | >= 10 ms | +667 % | PASS |
| Hold-up from valley to 100 V (min operating bus), 265 VAC, C x0.8 | 60 ms | hand (SPICE Vmin) | >= 10 ms | +496 % | PASS |
| Inrush peak at 265 VAC crest, stiff grid (0.1 ohm/5 uH, ESR -40 %) | 119 A | SPICE | - | - | info |
| Inrush peak, 0.3 ohm/20 uH wiring | 68 A | SPICE | - | - | info |
| Inrush I2t vs fuse (392 2 A melting I2t 29 A2s, x0.2 pulse derating) | 0.38 A2s | SPICE | 5.8 A2s | +93 % | PASS |
| Inrush I2t per bridge diode vs S1M (IFSM 30 A -> 3.7 A2s) | 0.37 A2s | SPICE | 3.7 A2s | +90 % | PASS |
| Power-on overshoot C1 / P_BUS, stiff grid, L1 saturating (15 % residual L) | 387 / 379 V | SPICE | 450 V surge (400 V caps) | +14 % | PASS |
| Power-on overshoot C1 / P_BUS, stiff grid, L1 keeps 30 % | 421 / 417 V | SPICE | 450 V surge (400 V caps) | +6 % | PASS |
| Power-on overshoot C1 / P_BUS, stiff grid, L1 keeps 50 % | 467 / 454 V | SPICE | 450 V surge (400 V caps) | -4 % | FAIL |
| Power-on overshoot C1 / P_BUS, stiff grid, L1 linear | 542 / 505 V | SPICE | 450 V surge (400 V caps) | -20 % | FAIL |
| Power-on overshoot C1 / P_BUS, 0.4 ohm + 0.8 mH grid (IEC 60725 ref.) | 468 / 458 V | SPICE | 450 V surge (400 V caps) | -4 % | FAIL |
| Power-on overshoot C1 / P_BUS, weak grid, with 10 ohm + C1 10 uF | 371 / 371 V | SPICE | 450 V surge (400 V caps) | +18 % | PASS |
| Power-on overshoot C1 / P_BUS, L1 linear, with 10 ohm + C1 10 uF | 370 / 371 V | SPICE | 450 V surge (400 V caps) | +18 % | PASS |
| X2 voltage 1 s after unplug (tau 0.2 s) | 2.5 V | hand | 34 V | +93 % | PASS |
| L1 RMS current, 180 VAC full load | 0.185 A | SPICE | 0.19 A (07HCP-222K-50 listing) / 0.3 A (design note) | +3 % | WARN |
| L1 peak current (charging pulses) | 0.78 A | SPICE | Isat ~0.25 A (assumed) | - | WARN |
| L1 copper loss (5.3 ohm) | 0.18 W | SPICE | - | - | info |
| C2/C3 ripple per cap, 180 VAC: LF (100 Hz family) + HF (132 kHz) | 84 + 36 mA | SPICE | ~70-110 mA @120 Hz typ. 10x13 400 V | - | WARN |
| C1 ripple, 180 VAC | 39 mA | SPICE | ~40-60 mA @120 Hz typ. 8x12 400 V | - | WARN |
| Line current RMS / peak, 180 VAC full load | 0.218 A / 0.92 A, PF 0.49 | SPICE | fuse 2 A | - | PASS |
| IEC 61000-3-2 Class C (<=25 W), 230 VAC: 3rd / 5th / THD | 95 % / 88 % / 195 % | SPICE | (b) 86 %/61 %; (c) THD 70 %, 3rd 35 % | - | FAIL |
| Same, option (a) Class D per-watt limits: worst order | n=11 at 7.4 x limit | SPICE | 1.0 x | - | FAIL |

### 5. Surge, IEC 61000-4-5 1.2/50-8/20, 2 ohm, L-N, at the positive crest

| Quantity | Value | Source | Limit | Margin | Status |
|---|---|---|---|---|---|
| Generator model check: Voc / Isc | 1000 V / 500 A | SPICE | 1000 V / 500 A | - | info |
| C1 dielectric peak, 1 kV, 265 VAC crest | 668 V | SPICE | 450 V surge | -48 % | FAIL |
| C2/C3 dielectric peak, 1 kV, 265 VAC crest | 457 V | SPICE | 450 V surge | -2 % | FAIL |
| V_DS = P_BUS peak + worst clamp overshoot, 1 kV, 265 VAC crest | 719 V (nominal clamp: 688 V) | SPICE | 652 V (10 %), 675 V PI, 725 V | +1 % (725) / -7 % (675) | FAIL |
| C1 dielectric peak, 1 kV, 230 VAC crest | 637 V | SPICE | 450 V surge | -41 % | FAIL |
| C2/C3 dielectric peak, 1 kV, 230 VAC crest | 414 V | SPICE | 450 V surge | +8 % | PASS |
| V_DS = P_BUS peak + worst clamp overshoot, 1 kV, 230 VAC crest | 677 V (nominal clamp: 646 V) | SPICE | 652 V (10 %), 675 V PI, 725 V | +7 % (725) / -0 % (675) | FAIL |
| C1 dielectric peak, 0.5 kV, 230 VAC crest | 514 V | SPICE | 450 V surge | -14 % | FAIL |
| C2/C3 dielectric peak, 0.5 kV, 230 VAC crest | 382 V | SPICE | 450 V surge | +15 % | PASS |
| V_DS = P_BUS peak + worst clamp overshoot, 0.5 kV, 230 VAC crest | 642 V (nominal clamp: 611 V) | SPICE | 652 V (10 %), 675 V PI, 725 V | +11 % (725) / +5 % (675) | PASS |
| C1 dielectric peak, 0.5 kV, 265 VAC crest | 560 V | SPICE | 450 V surge | -24 % | FAIL |
| C2/C3 dielectric peak, 0.5 kV, 265 VAC crest | 430 V | SPICE | 450 V surge | +4 % | WARN |
| V_DS = P_BUS peak + worst clamp overshoot, 0.5 kV, 265 VAC crest | 690 V (nominal clamp: 659 V) | SPICE | 652 V (10 %), 675 V PI, 725 V | +5 % (725) / -2 % (675) | FAIL |
| MOV voltage / current / energy, 1 kV 265 VAC | 881 V / 125 A / 1.35 J | SPICE | ~1 kA 8/20 typ. for 4032 (not verified) | - | PASS |
| Bridge diode surge current / I2t | 103 A / 0.14 A2s | SPICE | 3.7 A2s | +96 % | PASS |
| Fuse I2t during surge | 0.049 A2s | SPICE | 29 A2s | - | PASS |
| R1/R2 (1206 1 Mohm X2 bleed) voltage each during surge | 441 V | SPICE | 400 V overload (typ. 1206) | -10 % | FAIL |
| R3/R4/R14 (1206 1.3 Mohm) voltage each, surge | 154 V | SPICE | 200 V working | +23 % | PASS |
| Sensitivity L1 keeps 50 % L: C1 / C2-C3 dielectric | 676 / 459 V | SPICE | 450 V | - | FAIL |
| Sensitivity L1 linear: C1 / C2-C3 dielectric | 677 / 464 V | SPICE | 450 V | - | FAIL |
| FIX A: 10 ohm series: C1 / C2-C3 / V_DS (1.0 kV, 265 VAC) | 499 / 411 / 669 V | SPICE | 450 V / 652-675 V | -11 % (caps) | FAIL |
| FIX B: C1 10 uF: C1 / C2-C3 / V_DS (1.0 kV, 265 VAC) | 555 / 457 / 715 V | SPICE | 450 V / 652-675 V | -23 % (caps) | FAIL |
| FIX A+B: 10 ohm + C1 10 uF: C1 / C2-C3 / V_DS (1.0 kV, 265 VAC) | 442 / 405 / 661 V | SPICE | 450 V / 652-675 V | +2 % (caps) | WARN |
| 10 ohm + C1 22 uF: C1 / C2-C3 / V_DS (1.0 kV, 265 VAC) | 405 / 396 / 652 V | SPICE | 450 V / 652-675 V | +10 % (caps) | PASS |
| FIX A+B at 0.5 kV: C1 / C2-C3 / V_DS (0.5 kV, 265 VAC) | 422 / 397 / 653 V | SPICE | 450 V / 652-675 V | +6 % (caps) | WARN |

C1 is right behind the bridge, so it takes the surge charge first; L1 delays it to C2/C3. The electrolytic model has no over-voltage (oxide) conduction, so above ~550-600 V the real C1 would start to clamp by conducting and degrading - either way it is far outside its rating.

### 6. Line undervoltage (3 x 1.3 Mohm into EN/UV)

| Quantity | Value | Source | Limit | Margin | Status |
|---|---|---|---|---|---|
| Start threshold (ILUV 23.75-26.25 uA, x1.03 cold, VEN 1.8-2.6 V, R +-1 %) | 93-109 V DC (67-78 VAC) | hand | start at 180 VAC: bus 253 V | +57 % | PASS |
| Stop: TinySwitch-4 UV acts only at start / auto-restart | drop-out when the bus valley < ~100 V at full load: ~110 VAC | hand + SPICE Vmin | - | - | info |
| Brown-out window between start (<=78 VAC) and full-load drop-out (~110 VAC) | start -> sag -> 64 ms -> auto-restart (2.5 s) -> restart: blinking | hand | clean stop | - | WARN |
| OVP latch reset (EN/UV current < ILUV - 3..8 uA) | bus < 63-94 V, ~20 s after unplug at 265 VAC | hand | README: unplug 1 min | - | PASS |
| Proposed 3 x 2.2 Mohm: start | 157-183 V DC (~119 VAC typ) | hand | < 253 V (180 VAC) | +28 % | PASS |

### 7. Feedback (TL431B + PC817C into EN/UV)

| Quantity | Value | Source | Limit | Margin | Status |
|---|---|---|---|---|---|
| Output setpoint: 2.495 x (1 + 86.6/10) + Iref x 86.6k (Iref 2 uA typ) | 24.27 V | hand | README: 24.1 V | - | info |
| Setpoint range (R 1 %, TL431B 0.5 %, Iref 0.5-4 uA, Vref temp drift) | 23.43-25.18 V (-2.8/+4.5 %) | hand | +-2 % claimed | - | WARN |
| TL431 cathode current in regulation (R11 680R carries Vf/680 = 1.54 mA) | >= 1.54 mA | hand | 1.0 mA (TL431B max) | +54 % | PASS |
| EN current the opto must sink at 265 VAC: IDIS max 150 uA + UV current | 247 uA | hand | - | - | info |
| LED current needed, CTR PC817C min 200% @5mA (2.00) | 0.12 mA | hand | available 19.3 mA (R10 1k) | +99 % | PASS |
| LED current needed, CTR x0.6 low IF x0.75 hot x0.6 aged (0.54) | 0.46 mA | hand | available 19.3 mA (R10 1k) | +98 % | PASS |
| LED current needed, CTR generic 50% (0.50) | 0.49 mA | hand | available 19.3 mA (R10 1k) | +97 % | PASS |
| LED current needed, CTR generic 600% (6.00) | 0.04 mA | hand | available 19.3 mA (R10 1k) | +100 % | PASS |
| Regulation check: CTR 50 %, IDIS 150 uA, Vref max, 265 VAC no load | 24.21 V, ripple 95 mV | SPICE | regulates | - | PASS |
| Regulation check: CTR 25 %, same | 24.21 V, ripple 96 mV | SPICE | regulates | - | PASS |
| Regulation check: CTR 600 %, 230 VAC full load | 24.03 V, ripple 173 mV | SPICE | regulates | - | PASS |
| TL431 Vka if R12 opens (TL431 off, cathode at V_out until OVP latches) | 35.8 V (SPICE) / 37.2 V (hand all-max) | SPICE + hand | 37 V abs max | -1 % | WARN |

### 8. Conducted EMI, differential mode only (CISPR 15)

| Quantity | Value | Source | Limit | Margin | Status |
|---|---|---|---|---|---|
| 132 kHz fundamental (9-150 kHz band), 180 VAC, L1 2.2 mH | 46.5 dBuV peak | SPICE AC + Fourier | 81.2 dBuV QP | 35 dB | PASS |
| Worst 150 kHz-30 MHz, 180 VAC, L1 2.2 mH | n=2 264 kHz: 34.6 dBuV peak (QP est 30.1, AV est 14.5) | SPICE AC + Fourier | 61.3 QP / 51.3 AV | 27 dB (peak vs QP) | PASS |
| 132 kHz fundamental (9-150 kHz band), 180 VAC, L1 0.5 mH (saturated at crest) | 59.6 dBuV peak | SPICE AC + Fourier | 81.2 dBuV QP | 22 dB | PASS |
| Worst 150 kHz-30 MHz, 180 VAC, L1 0.5 mH (saturated at crest) | n=2 264 kHz: 48.4 dBuV peak (QP est 43.9, AV est 28.2) | SPICE AC + Fourier | 61.3 QP / 51.3 AV | 13 dB (peak vs QP) | PASS |
| 132 kHz fundamental (9-150 kHz band), 230 VAC, L1 2.2 mH | 43.1 dBuV peak | SPICE AC + Fourier | 81.2 dBuV QP | 38 dB | PASS |
| Worst 150 kHz-30 MHz, 230 VAC, L1 2.2 mH | n=2 264 kHz: 33.3 dBuV peak (QP est 28.8, AV est 11.2) | SPICE AC + Fourier | 61.3 QP / 51.3 AV | 28 dB (peak vs QP) | PASS |
| 132 kHz fundamental (9-150 kHz band), 230 VAC, L1 0.5 mH (saturated at crest) | 56.2 dBuV peak | SPICE AC + Fourier | 81.2 dBuV QP | 25 dB | PASS |
| Worst 150 kHz-30 MHz, 230 VAC, L1 0.5 mH (saturated at crest) | n=2 264 kHz: 47.0 dBuV peak (QP est 42.5, AV est 25.0) | SPICE AC + Fourier | 61.3 QP / 51.3 AV | 14 dB (peak vs QP) | PASS |
| 132 kHz fundamental (9-150 kHz band), 265 VAC, L1 2.2 mH | 41.3 dBuV peak | SPICE AC + Fourier | 81.2 dBuV QP | 40 dB | PASS |
| Worst 150 kHz-30 MHz, 265 VAC, L1 2.2 mH | n=2 264 kHz: 32.0 dBuV peak (QP est 27.5, AV est 8.8) | SPICE AC + Fourier | 61.3 QP / 51.3 AV | 29 dB (peak vs QP) | PASS |
| 132 kHz fundamental (9-150 kHz band), 265 VAC, L1 0.5 mH (saturated at crest) | 54.4 dBuV peak | SPICE AC + Fourier | 81.2 dBuV QP | 27 dB | PASS |
| Worst 150 kHz-30 MHz, 265 VAC, L1 0.5 mH (saturated at crest) | n=2 264 kHz: 45.8 dBuV peak (QP est 41.3, AV est 22.6) | SPICE AC + Fourier | 61.3 QP / 51.3 AV | 16 dB (peak vs QP) | PASS |
| Pi-filter resonance seen by the converter (L1 2.2 mH) | 716 Hz, Zout peak 17 ohm (Q ~1.6) | SPICE AC | Zin = V2/P = 2739 ohm at 226 V | 44 dB | PASS |
| C1-L1-C2/C3 loop resonance while the bridge is off | 1.74 kHz, Z0 24 ohm, Q ~2.2 (R = 5.3 + 4 + 1.5 ohm) | hand | Q < ~3 (no damping network needed) | - | PASS |

Common mode (the likely dominant problem without a CM choke) is not modelled here. The DM estimate assumes every clock cycle switches (real full load skips ~30 %, so ~3 dB lower) and the bridge conducting.

### 9. Other part ratings

| Quantity | Value | Source | Limit | Margin | Status |
|---|---|---|---|---|---|
| F1 Littelfuse 392 2 A breaking capacity | 25 A @ 250 VAC (datasheet table) | datasheet | design_main text says 35 A; MOV after fuse | - | WARN |
| F1 rating vs line current | 0.22 A rms | SPICE | 2 A | - | PASS |
| R1/R2 1206 steady voltage each (265 VAC peak / 2) | 187 V | hand | 200 V working | +6 % | PASS |
| R3/R4/R14 1206 1.3 Mohm steady voltage each | 125 V | hand | 200 V | +38 % | PASS |
| C5 2.2 nF 1 kV (clamp) | 233 V | SPICE | 1000 V | +77 % | PASS |
| C15 22 nF 1 kV (bus at surge) | 463 V | SPICE | 1000 V | +54 % | PASS |
| C9 330 pF 200 V C0G (= D9 reverse voltage) | 133 V | SPICE | 200 V | +34 % | PASS |
| C6 10 uF 50 V bias | <= 17 V (at OVP trip) | hand | 50 V | +66 % | PASS |
| D7 US1M bias rectifier reverse voltage | 51 V | hand | 1000 V | +95 % | PASS |
| TNY290K conduction loss (RDS 3.9-4.5 ohm hot), full load | 0.09-0.16 W (+~0.15 W Coss) | SPICE | 45 C/W -> < +20 C | - | PASS |
| TNY290K peak drain current (switching, worst) | 0.88 A | SPICE | 1.36 A abs max | +35 % | PASS |

## Problems found

Severity: **HIGH** = fails a rating or a mandatory standard, fix before ordering; **MEDIUM** = real risk on some
units or conditions; **LOW** = verify a part or take a cheap fix; **INFO** = documentation / small inaccuracy.

### P1 - HIGH - A differential surge overstresses C1, C2/C3 and the TNY290 drain (FAIL)
- Evidence (SPICE, `surge.py`, `out/surge.png`, `out/vds_summary.png`): 1 kV / 2 ohm L-N at the 265 VAC crest pumps
  **C1 to 668 V** (dielectric, 400 V part, 450 V surge rating) and **P_BUS to 457 V**. V_DS = P_BUS + clamp overshoot
  = **~688 V with the nominal clamp, ~719 V in the worst-stress corner** (725 V BVDSS at 25 C, ~707 V at -20 C,
  PI limit 675 V). After the surge the bus stays at ~446 V (seconds at no load, only the UV resistors and the IC
  discharge it), so every following switching pulse sees ~670-700 V. At 230 VAC: C1 637 V, bus 414 V.
  **Even 0.5 kV** (the lower IEC 61547 L-N level - check which level your edition/product class requires) gives C1 514 V (230 VAC) / 560 V (265 VAC) and
  V_DS ~690 V (265 VAC, worst clamp).
- Cause: C1 (4.7 uF) sits straight behind the bridge with nothing in series, so it takes the surge charge until the
  MOV (881 V) clamps; L1 then passes part of it to C2/C3.
- Fix (SPICE-verified): add a **10 ohm, 1-2 W fusible flameproof wirewound resistor** between the MOV/X2 node and the
  bridge, and raise **C1 to 10 uF / 450 V** (C2, C3 also 450 V rated). Result at 1 kV / 265 VAC: C1 442 V, P_BUS 405 V,
  V_DS ~661 V worst (~630 V nominal clamp); at 0.5 kV: C1 422 V, bus 397 V. Cost: 0.40 W in the resistor at 180 VAC
  full load (0.20 A rms), ~0.3 W at 230 VAC; the bus valley at 180 VAC rises to 229 V because of the larger C1.
  C1 22 uF would bring C1 to 405 V. Optional extra margin: SMBJ150A instead of SMBJ170A (VBR 167 V min, still
  1.35 x Vor) lowers V_DS by ~20 V (estimate, not simulated). The same resistor also fixes P3 and helps P8.

### P2 - HIGH (compliance) - Line-current harmonics fail IEC 61000-3-2 Class C (FAIL)
- Evidence (SPICE, `input_stage.json`, `out/harmonics.png`): 230 VAC, 19 W input: 3rd 95 %, 5th 88 % of the
  fundamental, THD ~195 %, PF 0.44. Every Class C option for <= 25 W lighting fails: (a) Class D per-watt limits are
  exceeded ~7x (worst at the 11th), (b) needs 3rd <= 86 % and 5th <= 61 % plus current flowing from <= 60 deg to
  >= 90 deg (the capacitor-input pulse flows only near the crest), (c) needs THD <= 70 %. The README calls this
  "borderline"; it is not.
- Fix: a power-factor-corrected front end. Options: a single-stage PFC flyback controller (e.g. PI LinkSwitch-PH /
  LYTSwitch-4 families or a TI UCC28810-class controller; the 24 V rail then carries 100 Hz ripple, which the
  TPS922053 bucks reject), or a passive valley-fill (2 caps + 3 diodes, PF ~0.9 typical) with the TNY290 kept - it already regulates
  down to a 100 V bus at full load in the worst-power corner (table 1). Whether a valley-fill meets option (c)
  (3rd <= 35 %) has to be simulated; it is not certain. Either change alters the input stage and its height;
  re-run this verification afterwards.

### P3 - MEDIUM - Power-on at the 265 VAC crest can overshoot the bus above 450 V
- Evidence (SPICE, `out/inrush.png`): with an IEC-60725-like supply impedance (0.4 ohm + 0.8 mH) P_BUS peaks at
  **458 V** (C1 468 V) and stays above 400 V for ~30 ms at full load (much longer at no load) -> V_DS ~714 V worst.
  On a stiff supply it is 379 V only because L1 saturates hard; if the real drum keeps 30 % / 50 % of its inductance
  during the 30-40 A inrush the overshoot is 417 / 454 V (linear L1: 505 V).
- Fix: the P1 resistor (10 ohm + C1 10 uF) removes the overshoot completely in SPICE (371 V on the weak grid and with a
  linear L1). Inrush then drops from 119 A to 60 A (stiff) / 21 A (weak grid).

### P4 - MEDIUM - OVP: small margin to false tripping at full load, bias does not track Vout
- Evidence (SPICE open-loop runs `ol_*`, `out/ovp_openloop.png`, hand calc in table 3): the latch trips at
  **V_out 29.3-35.8 V** in SPICE (Zener 8.5-9.6 V, Vshunt 6.0-6.85 V, ISD 4-9 mA; 230 and 265 VAC), and up to
  **37.2 V** in the all-max hand corner. That is safely below the 50 V caps and the TPS922053 (65 V), but only
  **7-10 % below the SS34 freewheel diodes (40 V)** and, for an open R12 (TL431 off, cathode pulled to V_out),
  **at the TL431 37 V absolute maximum**. Without the latch the output would run on to 42-50 V within 16 ms.
- On the other side, the bias rides on the leakage spike: highest normal-operation bias is **13.4 V** (180 VAC,
  Lp +10 %, ILIM_max, Llk 15 uH) against a worst-case trip of **14.5 V** and Zener conduction from ~13.9 V, i.e. only
  ~1.1 V (8 %) of margin against a false latch at full load. Measured as output voltage the margin looks large
  (24.1 V vs >= 29.3 V) because the bias does not track V_out: 12.5-13.4 V at full load, 8.2 V at no load
  (long SPICE run), ~11.5 V at the same V_out in the open-loop run.
- Tried in SPICE: R6 22 -> 100 ohm lowers the full-load bias to 11.9 V (good) but raises the OVP trip to
  34.5-37.5 V and drops the no-load bias to 6.5 V (bad) - **not recommended**.
- Fix: (1) **SS34 -> SS36 or SS310** (60 / 100 V, same SMA) so the OVP level has margin; (2) a 2 % Zener
  (**BZT52B9V1**) to narrow the trip spread by ~2 V on V_out; (3) bench-check the full-load bias at 265 VAC on the
  first transformer samples; if it exceeds ~13.5 V, move to BZT52B10 (only together with (1)). The TL431 37 V limit
  is reached only in a single fault (R12 open) at the all-max corner - acceptable, but do not raise the OVP level
  further without dealing with it. PI recommends a 15-30 V bias for good OVP tracking; with Nb = 9 (12 V) the bias is too close to the
  BP/M shunt for accurate OVP.

### P5 - MEDIUM - Brown-out: the light will blink between ~78 and ~105-110 VAC
- Evidence (hand calc + SPICE Vmin sweep, table 6): TinySwitch-4's EN/UV threshold only gates start-up / auto-restart.
  With 3 x 1.3 Mohm the start threshold is 93-109 V DC (67-78 VAC), but at full load the supply drops out when the bus
  valley falls below ~100 V, i.e. around 105-110 VAC. In between it starts, sags, auto-restarts after 64 ms and
  retries every ~2.5 s: visible flashing during a slow brown-out. Start at 180 VAC is guaranteed (253 V vs <= 109 V).
- Fix: **R3/R4/R14 = 3 x 2.2 Mohm** (6.6 Mohm, 1206, 125 V each): start at 157-183 V DC (~112-130 VAC), above the
  full-load drop-out, so it stops once and stays off. Side effects: opto must sink only 150 + 57 uA (was 246 uA),
  OVP latch resets below ~105-158 V (faster unlatch), still starts with margin at 180 VAC.

### P6 - LOW - L1 rating / saturation
- Evidence (SPICE): L1 carries **0.185 A rms** at 180 VAC full load (0.159 A at 230 VAC) with **0.78 A peaks** each
  half cycle. The named Fastron 07HCP-222K(-50) is listed at **190 mA, 5.3 ohm** (design note says 0.3 A); a drum of
  that size typically saturates around ~0.25 A (assumed - Isat is not in the listing), so it is saturated at every line peak, i.e. exactly when the bridge conducts
  and DM noise reaches the line (DM margin falls from ~28 dB to ~14 dB at 264 kHz, still a pass). 0.18 W copper loss.
- Fix: specify 2.2 mH, >= 0.3 A rms, saturation current >= 0.8 A, <= 5 ohm (a 10-12 mm drum, check height) - or
  accept the saturation (DM still passes in the estimate) but then do not count on L1 for surge/inrush damping.

### P7 - LOW - Bulk electrolytic ripple current
- Evidence (SPICE): C2/C3 each ~84 mA (100 Hz family) + ~36 mA (132 kHz) at 180 VAC full load; C1 ~39 mA.
  Typical 10 uF / 400 V 10x13 and 4.7 uF / 400 V 8x12 105 C parts are rated ~70-110 mA and ~40-60 mA at 120 Hz.
- Fix: pick parts with >= 100 mA @ 120 Hz (C2/C3) and >= 60 mA (C1), or check life with the vendor's ripple /
  frequency multipliers at the enclosure temperature. With P1 (C1 10 uF / 450 V) C1 is no longer marginal.

### P8 - LOW - Fuse breaking capacity
- Evidence: Littelfuse 392 datasheet, 2.00 A row: **breaking capacity 25 A @ 250 VAC** (design_main.py says 35 A),
  melting I2t 29 A2s. With the MOV after the fuse, a MOV that fails short on a stiff branch circuit (hundreds of A
  prospective) exceeds a 25 A breaking capacity. Inrush / surge I2t are fine (0.38 / 0.05 A2s).
- Fix: a time-lag fuse with >= 100 A @ 250 VAC breaking capacity (5x20 ceramic or a high-breaking TR5/TE5), and
  correct the text in design_main.py. The P1 fusible resistor sits after the MOV, so it limits a short in the
  bridge / bulk caps (<= ~27 A rms at 265 VAC, and it opens itself) but not a shorted MOV. A thermally protected
  MOV is another option.

### P9 - LOW - X2 bleed resistors see ~440 V each during a 1 kV surge
- Evidence (SPICE): MOV clamp 881 V -> 440 V across each 1206 1 Mohm (R1, R2); typical thick-film 1206 is 200 V
  working / 400 V overload. Steady state is fine (187 V peak at 265 VAC), X2 discharge 2.5 V after 1 s (34 V limit).
- Fix: three 1206 in series (e.g. 3 x 680 kohm -> 2.04 Mohm, tau 0.2 s) or a pulse-rated / high-voltage 1206 series.

### P10 - LOW - The 0.8 A rating in the transformer spec is not met in the worst-power corner
- Evidence (SPICE `cap_wcp_180_0p8A`): 180 VAC, bulk C -20 % (valley 219 V), Lp -10 %, ILIM per Fig.22 min curve,
  124 kHz, Llk 15 uH: 99.5 % of clock cycles used and +24 V sags to 23.88 V at 0.8 A (19.1 W). At the actual load
  (0.65 A, 15.7 W) the same corner regulates with 16 % of cycles to spare (~18.6 W capability), nominal 0.8 A is fine.
- Fix: none needed for this light; change the spec text to "0.65 A continuous, 0.8 A at >= 200 VAC" or similar.
  The spec's own capability line (19.8 W) ignores the on-time-dependent current limit of Fig.22.

### P11 - INFO - Output set point and tolerance
- 2.495 x (1 + 86.6/10) = 24.10 V, but the TL431 reference input current (2 uA typ, 4 uA max) through R12 adds
  +0.17 V (typ) -> **24.27 V typical, 23.4-25.2 V worst case** (1 % resistors, TL431B, Iref, temperature), not +-2 %.
  Harmless for the LED drivers; correct the README / design_main comment ("24.1 V +-2 %") to ~24.3 V, +4.5/-3 %.

### P12 - INFO - Bias at light load, BP feed
- At full load the 5.1 k feed gives 1.2-1.3 mA (> IS2 max 0.93 mA, internal HV source off). At no load the bias
  settles at **8.2 V** (200 ms SPICE run), so R7 delivers (8.2 - 6.4)/5.1k = **0.35 mA** - just IS1 (0.33 mA typ, no
  max given); with Vshunt at 6.85 V it is 0.26 mA and the IC tops up from the drain (a few tens of mW extra no-load
  input, no functional issue). PI's guideline (1.4 x IS2 max = 1.3 mA) is met only at full load.
- Optional: R7 5.1k -> 3.9k gives 0.45 mA at no load and 1.8 mA at full load; the OVP trip moves by < 0.1 V
  (I_R7 at trip 2.1 mA vs ISD 4 mA min).

### P13 - INFO - Transformer numbers in the spec are optimistic
- B_pk is 0.20-0.21 T nominal but **0.29 T (Ae) / 0.31 T (Amin)** with Lp +10 % and ILIM_max plus the di/dt overshoot
  (spec says 0.23 T); 12 % margin to 0.35 T, so acceptable, and 0.28 T with the specified A_L +-3 %. The supply is
  DCM only nominally: with Lp +10 % / ILIM_max at 180 VAC it runs CCM in ~65 % of cycles (I_on <= 0.32 A, below
  IINIT 0.51 A, so no premature turn-off).
- README "V_DS peak < 600 V at 265 VAC": SPICE nominal 587 V + ~12 V forward recovery ~ 599 V; worst corner 630 V.

## Plots (`out/`)

`fb_wave_wcs_265_full.png`, `fb_wave_wcp_180_full.png`, `fb_wave_nom_230_full.png` (drain, currents, D9, bias),
`vds_summary.png`, `input_ripple.png`, `inrush.png`, `surge.png`, `emi_dm.png`, `filter_zout.png`,
`ovp_openloop.png`, `harmonics.png`, `bias_vs_load.png`. Raw numbers: `out/*.json`, `out/cases/*.json`.
