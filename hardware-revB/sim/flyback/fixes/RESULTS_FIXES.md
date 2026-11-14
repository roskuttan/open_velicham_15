# Mains-side fix study - Open Vettam 15CCT rev B

All numbers come from the models already used for `../RESULTS.md` (ngspice via KiCad: the TinySwitch-4 flyback model,
the surge generator and MOV model, the saturating-L1 model). Nothing outside `sim/` was changed.

Re-run: `KiCad python: verify_fe.py` (front ends), `run_fb_fix.py` (flyback cases), `brownout.py`, `ovp_fix.py`,
then `make_fix_report.py`. Scripts: `fe.py` (parametric front end), `configs.py` (the two candidates), `make_bus.py`
(valley-fill bus waveform for the flyback PWL runs).

## Recommendation: candidate (b), passive valley fill + RF + diode-coupled surge capacitor

| | (a) cap input + RF | (b) valley fill (recommended) |
|---|---|---|
| IEC 61000-3-2 class C (<= 25 W) | **FAIL** all three options (3rd 94 %, 5th 86 %, PF 0.49) | **PASS** option (b) at 180/230/265 VAC, full and half load (3rd 17-34 %, 5th 9-13 %, peak at 28-30 deg) |
| 1 kV L-N surge, 265 VAC crest: worst cap / P_BUS / V_DS nominal - worst clamp | C1 446 V (450 V part) / 419 V / 622-650 V | Ca,Cb 182 V (250 V parts), Cs 433 V (450 V parts) / 434 V / 636-664 V |
| Power-on, 265 VAC crest, 0.4 ohm + 0.8 mH | bus 371 V, 22 A, 0.16 A2s | bus 370 V, 19 A, 0.10 A2s |
| DM EMI, worst harmonic (264 kHz): peak vs QP limit / QP est. / AV est. margin | 35 / 39 / 46 dB | 20 / 24 / 15 dB (needs the 0.2 uF bus MLCC) |
| Full power at 180 VAC | valley 229 V, regulates | bus 107-250 V, regulates through the valley (SPICE, PWL) |
| Hold-up at 180 / 230 VAC (valley to 90 V bus) | 36 / 68 ms | 4 / 15 ms (+~3 ms from the 24 V caps) |
| Full-load drop-out (worst-power corner) / UV start | ~100 VAC / 112-131 VAC (3 x 2.2 Mohm) | ~160 VAC / 146-170 VAC (3 x 2.87 Mohm on the line-peak node) |
| Extra parts | RF1 | RF1, 4 x S1M, R15, R16, 2 x MLCC, 2 x e-cap (C2/C3 become 22 uF / 250 V, C1 becomes an X2 film) |

(a) is simpler and stronger on surge, hold-up and EMI, but it cannot meet IEC 61000-3-2 class C; the margin is
5-8x, not a tuning issue. (b) meets class C with margin and, with the diode-coupled surge capacitor Cs, also meets the
surge target. **Without Cs, (b) is unusable**: the 1 kV surge drives P_BUS to ~1000 V (the charge resistor sits
in the only path into the valley-fill caps). Cs also gives a line-peak node for the UV resistors, which keeps the OVP
latched (a bus that dips to Vpk/2 every half cycle would reset the latch 100 times a second) and lets the UV threshold
sit above the valley-fill drop-out.

Both candidates need the SMBJ150A clamp to stay under 675 V in the worst-stress corner during a surge
(SMBJ170A: 434 + 244 + 12 = 690 V for (b), 675 V for (a)).

### 1. IEC 61000-3-2 class C, lighting <= 25 W (SPICE, line current over 2 cycles)

| Front end | Line / load | P_in | PF | Option (a): class D per-watt table | Option (b): 3rd / 5th (<= 86 / 61 %) | Option (b) waveform: 5 % start <= 60, peak <= 65, stays >= 90 deg | Option (b) | Option (c) | Class C |
|---|---|---|---|---|---|---|---|---|---|
| as designed | 230 VAC full | 19.0 W | 0.44 | fail (x7.4 @ n=11) | 95 % / 88 % | 69 / 76 / 94 deg, crest/early 85.18 | fail | fail (THD 195 %) | **FAIL** |
| as designed | 230 VAC half | 9.5 W | 0.38 | fail (x10.2 @ n=15) | 95 % / 91 % | 75 / 82 / 93 deg, crest/early 54.93 | fail | fail (THD 229 %) | **FAIL** |
| as designed | 180 VAC full | 19.1 W | 0.49 | fail (x6.7 @ n=11) | 93 % / 83 % | 64 / 70 / 94 deg, crest/early 4.37 | fail | fail (THD 169 %) | **FAIL** |
| as designed | 265 VAC full | 19.0 W | 0.41 | fail (x7.3 @ n=13) | 95 % / 90 % | 72 / 78 / 93 deg, crest/early 71.49 | fail | fail (THD 209 %) | **FAIL** |
| (a) cap input + RF | 230 VAC full | 19.2 W | 0.49 | fail (x6.0 @ n=11) | 94 % / 86 % | 70 / 80 / 98 deg, crest/early 63.29 | fail | fail (THD 173 %) | **FAIL** |
| (a) cap input + RF | 230 VAC half | 9.5 W | 0.44 | fail (x8.1 @ n=11) | 94 % / 89 % | 76 / 85 / 97 deg, crest/early 39.46 | fail | fail (THD 198 %) | **FAIL** |
| (a) cap input + RF | 180 VAC full | 19.3 W | 0.53 | fail (x5.5 @ n=9) | 92 % / 81 % | 65 / 76 / 98 deg, crest/early 86.89 | fail | fail (THD 153 %) | **FAIL** |
| (a) cap input + RF | 265 VAC full | 19.1 W | 0.47 | fail (x6.0 @ n=11) | 95 % / 88 % | 73 / 82 / 97 deg, crest/early 52.51 | fail | fail (THD 184 %) | **FAIL** |
| (b) valley fill | 230 VAC full | 19.3 W | 0.90 | fail (x1.5 @ n=19) | 21 % / 10 % | 27 / 29 / 152 deg, crest/early 0.91 | **PASS** | fail (THD 44 %) | PASS |
| (b) valley fill | 230 VAC half | 9.6 W | 0.83 | fail (x2.0 @ n=13) | 29 % / 12 % | 28 / 30 / 152 deg, crest/early 0.86 | **PASS** | fail (THD 54 %) | PASS |
| (b) valley fill | 180 VAC full | 19.5 W | 0.92 | fail (x2.0 @ n=21) | 17 % / 9 % | 26 / 28 / 153 deg, crest/early 0.89 | **PASS** | pass (THD 39 %) | PASS |
| (b) valley fill | 265 VAC full | 19.2 W | 0.88 | fail (x1.4 @ n=25) | 24 % / 10 % | 27 / 29 / 152 deg, crest/early 0.89 | **PASS** | fail (THD 48 %) | PASS |

One option is enough. The standard tests at rated power and 230 V; the other rows show margin. crest/early = charging spike near the crest divided by the 30-deg current (must stay < 1 for the peak-angle rule).

### 2. Surge, IEC 61000-4-5 1.2/50-8/20 us, 2 ohm, L-N, at the positive crest (SPICE)

| Front end | Surge | Worst cap voltage | Rating | P_BUS peak | V_DS nominal / worst clamp | Status (<= 675 V, ideal <= 652 V) |
|---|---|---|---|---|---|---|
| as designed (SMBJ170A) | 1.0kV @ 230 VAC | C1 637 V / C2-C3 414 V | 400 V (450 V surge) | 421 V | 646 / 676 V | **FAIL** |
| as designed (SMBJ170A) | 1.0kV @ 265 VAC | C1 668 V / C2-C3 457 V | 400 V (450 V surge) | 463 V | 688 / 719 V | **FAIL** |
| as designed (SMBJ170A) | 0.5kV @ 265 VAC | C1 560 V / C2-C3 430 V | 400 V (450 V surge) | 434 V | 659 / 690 V | **FAIL** |
| (a) + SMBJ150A | 1.0kV @ 230 VAC | C1 403 V / C2-C3 367 V | 450 V (500 V surge) | 372 V | 574 / 602 V | PASS |
| (a) + SMBJ150A | 1.0kV @ 265 VAC | C1 446 V / C2-C3 415 V | 450 V (500 V surge) | 419 V | 622 / 650 V | PASS |
| (a) + SMBJ150A | 0.5kV @ 265 VAC | C1 426 V / C2-C3 401 V | 450 V (500 V surge) | 402 V | 604 / 632 V | PASS |
| (b) + SMBJ150A | 1.0kV @ 230 VAC | Ca/Cb 154 V, Cs 383 V, C1(X2) 869 V | Ca/Cb 250 V (300 V surge), Cs 450 V, C1 X2 | 384 V | 587 / 615 V | PASS |
| (b) + SMBJ150A | 1.0kV @ 265 VAC | Ca/Cb 182 V, Cs 433 V, C1(X2) 886 V | Ca/Cb 250 V (300 V surge), Cs 450 V, C1 X2 | 434 V | 636 / 664 V | WARN |
| (b) + SMBJ150A | 0.5kV @ 265 VAC | Ca/Cb 181 V, Cs 413 V, C1(X2) 759 V | Ca/Cb 250 V (300 V surge), Cs 450 V, C1 X2 | 415 V | 617 / 645 V | PASS |
| (b) without Cs (for reference) | 1.0kV @ 230 VAC | Ca/Cb 166 V, Cs -, C1(X2) 869 V | Ca/Cb 250 V (300 V surge), Cs 450 V, C1 X2 | 1003 V | 1205 / 1233 V | **FAIL** |
| (b) without Cs (for reference) | 1.0kV @ 265 VAC | Ca/Cb 190 V, Cs -, C1(X2) 886 V | Ca/Cb 250 V (300 V surge), Cs 450 V, C1 X2 | 1007 V | 1210 / 1238 V | **FAIL** |
| (b) without Cs (for reference) | 0.5kV @ 265 VAC | Ca/Cb 185 V, Cs -, C1(X2) 759 V | Ca/Cb 250 V (300 V surge), Cs 450 V, C1 X2 | 813 V | 1016 / 1044 V | **FAIL** |

V_DS = P_BUS peak + clamp overshoot from the flyback runs (SMBJ170A: 213 / 244 V, SMBJ150A: 190 / 218 V nominal / hot worst corner) + 12 V D5 forward recovery.

### 3. Power-on at the 265 VAC crest (SPICE)

| Front end | Supply impedance | I_peak | I2t (10 ms) | Peak voltages | Energy in RF | Energy in Rch | Status |
|---|---|---|---|---|---|---|---|
| as designed | 0.4 ohm + 0.8 mH | 35 A | 0.31 A2s | bus 458 V | 0.00 J | - | **FAIL** |
| as designed | 0.1 ohm + 5 uH | 86 A | 0.33 A2s | bus 373 V | 0.00 J | - | PASS |
| (a) | 0.4 ohm + 0.8 mH | 22 A | 0.16 A2s | bus 371 V | 1.60 J | - | PASS |
| (a) | 0.1 ohm + 5 uH | 59 A | 0.16 A2s | bus 371 V | 1.62 J | - | PASS |
| (b) | 0.4 ohm + 0.8 mH | 19 A | 0.10 A2s | bus 370 V, Ca/Cb 178 V, Cs 370 V | 1.03 J | 0.53 J (Rch) | PASS |
| (b) | 0.1 ohm + 5 uH | 43 A | 0.11 A2s | bus 370 V, Ca/Cb 178 V, Cs 370 V | 1.07 J | 0.52 J (Rch) | PASS |

Fuse (Schurter UMT 250, 2 A T): melting I2t 7.3 A2s -> I2t <= 1.5 A2s with a 0.2 pulse factor: all pass.

### 4. Differential-mode conducted EMI, CISPR 15 (SPICE AC transfer x drain-current harmonics)

| Front end | Flyback point | 132 kHz fundamental | Peak vs QP limit (no detector credit) | QP margin (est.) | AV margin (est.) | Bridge duty | Status |
|---|---|---|---|---|---|---|---|
| as designed | 230 VAC full | 43.1 dBuV (lim 81.2) | 28.0 dB @ 264 kHz | 32.5 dB | 40.2 dB | 0.14 | PASS |
| as designed | 180 VAC full | 46.5 dBuV (lim 81.2) | 26.7 dB @ 264 kHz | 31.2 dB | 38.8 dB | 0.14 | PASS |
| (a) | 230 VAC full | 38.0 dBuV (lim 81.2) | 35.8 dB @ 264 kHz | 40.3 dB | 47.0 dB | 0.15 | PASS |
| (a) | 180 VAC full | 41.4 dBuV (lim 81.2) | 34.5 dB @ 264 kHz | 39.0 dB | 45.7 dB | 0.15 | PASS |
| (b), Cbus 0.2 uF | 230 VAC full | 62.1 dBuV (lim 81.2) | 20.8 dB @ 264 kHz | 25.3 dB | 16.5 dB | 0.93 | PASS |
| (b), Cbus 0.2 uF | 180 VAC full | 65.5 dBuV (lim 81.2) | 19.5 dB @ 264 kHz | 24.0 dB | 15.2 dB | 0.93 | PASS |

L1 = Wurth 7447709222 (2.2 mH, Isat 0.75 A) in (a)/(b); its peak current stays below Isat (0.5 A in (a), 0.29 A in (b)). For (b) the valley-fill caps sit behind diodes while the bridge conducts, so the bus film/MLCC (Cbus) carries the switching current: without Cbus the estimate fails (-1.6 dB); 0.1 / 0.2 / 0.47 uF give 18 / 24 / 31 dB peak margin. Bridge duty = fraction of time the line current exceeds 2 % of its peak (AV estimate). Common mode not modelled.

### 5. Flyback at the valley / minimum bus, full load 0.65 A (SPICE)

| Corner | Bus | +24 V | Clock cycles used | Clamp power | Status |
|---|---|---|---|---|---|
| worst power (Lp -10 %, ILIM_min Fig.22, 124 kHz, Llk 15 uH) | DC 219 V (cap-input valley at 180 VAC) | 24.06 V | 84 % | 0.56 W | PASS |
| worst power (Lp -10 %, ILIM_min Fig.22, 124 kHz, Llk 15 uH) | DC 110 V (valley-fill minimum at 180 VAC) | 24.05 V | 81 % | 0.67 W | PASS |
| worst power (Lp -10 %, ILIM_min Fig.22, 124 kHz, Llk 15 uH) | DC 90 V | 24.05 V | 89 % | 0.73 W | PASS |
| worst power (Lp -10 %, ILIM_min Fig.22, 124 kHz, Llk 15 uH) | DC 80 V | 23.07 V | 99 % | 0.62 W | **FAIL** |
| worst power | valley-fill bus 109-250 V (PWL from fe.steady, 180 VAC, 20 ms; pre-final waveform, valley 2 V higher) | 24.05 V avg, 0.16 V p-p | 102 kHz pulse rate | - | PASS |
| worst stress (Lp +10 %, ILIM_max), R6 47 ohm | valley-fill bus 107-250 V (final, 10 ns step) | 24.07 V avg, 0.33 V p-p | - | bias 13.36 V max | PASS |
| SMBJ150A clamp | 265 VAC crest, nominal | V_DS 564 V (+12 V Vfr = 576) | - | 0.29 W (TVS 0.28 W) | PASS |
| SMBJ150A clamp | 265 VAC crest, worst stress | V_DS 592 V (+12 V Vfr = 604) | - | 0.36 W (TVS 0.34 W) | PASS |

Minimum operating bus at full load in the worst-power corner: ~85-90 V (80 V: 23.1 V, 99 % of cycles). SMBJ150A raises the clamp loss: up to 0.67 W at a 110 V bus (TVS 0.64 W, Tj ~129 C at 65 C ambient with 100 C/W).

### 6a. Hold-up from the bus valley to the 90 V minimum operating bus (hand, SPICE valley)

| Front end | Line | C tolerance | Valley | Hold-up | Output ride-through | vs 10 ms |
|---|---|---|---|---|---|---|
| (a) C1 10 + C2/C3 20 uF | 180 VAC | x1.0 | 229 V | 35.7 ms | +~3 ms from the 24 V caps | PASS |
| (a) C1 10 + C2/C3 20 uF | 180 VAC | x0.8 | 229 V | 28.6 ms | +~3 ms from the 24 V caps | PASS |
| (a) C1 10 + C2/C3 20 uF | 230 VAC | x1.0 | 304 V | 67.9 ms | +~3 ms from the 24 V caps | PASS |
| (a) C1 10 + C2/C3 20 uF | 230 VAC | x0.8 | 304 V | 54.3 ms | +~3 ms from the 24 V caps | PASS |
| (b) Ca || Cb 44 uF | 180 VAC | x1.0 | 107 V | 3.9 ms | +~3 ms from the 24 V caps | WARN |
| (b) Ca || Cb 44 uF | 180 VAC | x0.8 | 107 V | 3.1 ms | +~3 ms from the 24 V caps | WARN |
| (b) Ca || Cb 44 uF | 230 VAC | x1.0 | 145 V | 15.1 ms | +~3 ms from the 24 V caps | PASS |
| (b) Ca || Cb 44 uF | 230 VAC | x0.8 | 145 V | 12.1 ms | +~3 ms from the 24 V caps | PASS |

### 6b. Line UV start threshold (EN/UV current 23.75-26.25 uA, x1.03 cold, VEN 1.8-2.6 V, R +-1 %)

| Resistors | Start (DC) | Start (AC peak) | Margin to 180 VAC (252.6 V) | UV current at 373 V |
|---|---|---|---|---|
| 3 x 1.3 Mohm on P_BUS (now) | 93-109 V | 68-79 VAC | 57 % | 96 uA |
| (a): 3 x 2.2 Mohm on P_BUS | 157-183 V | 112-131 VAC | 28 % | 57 uA |
| (b): 3 x 2.87 Mohm on P_PK (Cs) | 204-238 V | 146-170 VAC | 6 % | 43 uA |

Full-load drop-out (bus valley < 90 V, worst-power corner, SPICE valley sweep): (a) ~100 VAC, (b) ~160 VAC. TinySwitch-4 only checks UV at start / auto-restart, so a start threshold above the drop-out gives a clean stop. (b): start 146-170 VAC vs drop-out ~160 VAC - a hiccup window can remain only in the worst-power corner at full load. (b) senses the line peak on Cs, so the OVP latch also stays latched (a bus that dips to Vpk/2 every half cycle would reset it 100 times a second).

### 7. Part stresses with the recommended set (SPICE)

| Part | Continuous | Pulse | Rating | Status |
|---|---|---|---|---|
| RF1 10 ohm 2 W fusible WW | 0.14 W (b) / 0.40 W (a) at 180 VAC | power-on 1.1 J (b) / 1.6 J (a); surge 0.15 J, 26 A | 2 W; pulse: check FW20A 1.2/50 curve and fusing curve | WARN (verify pulse) |
| R15 Rch 150 ohm 2 W WW | 0.40 W at 180 VAC | power-on 0.53 J in ~1 ms, 1.7 A peak | 2 W wirewound (thick-film chip would not survive) | PASS |
| D12/D13/D14 S1M valley fill | avg 25 mA each, Dch peak 0.14 A | - | 1 A / 30 A IFSM | PASS |
| D15 S1M (Ds) | avg 0.21 mA | surge 23 A, power-on 19 A | 30 A IFSM (8.3 ms) | PASS |
| D1-D4 S1M bridge | avg 47 mA | surge 26 A, power-on 43 A (I2t 0.10) | 3.7 A2s | PASS |
| C2/C3 (Ca/Cb) 22 uF 250 V | 179 V max (265 VAC), 69 mA rms (180 VAC) | surge 182 V | 250 V / 225 mA @120 Hz | PASS |
| C18/C19 (Cs) 2 x 10 uF 450 V | 370 V (265 VAC) | surge 433 V | 450 V (500 V surge) | PASS |
| C1 100 nF X2 (bridge output) | 7 mA rms | surge 886 V for ~50 us | X2 (2.5 kV impulse-tested), >= 560 VDC | PASS |
| C16/C17 Cbus 2 x 0.22 uF 630 V 1812 | bus 373 V max | surge 434 V | 630 V | PASS |
| L1 Wurth 7447709222 | 0.117 A rms, 0.24 A peak (b); 0.150 / 0.52 A (a) | surge 24 A (saturated, short) | 0.53 A rms, 0.75 A sat, 3.75 ohm | PASS |
| R1/R2 X2 bleed CHV1206 1 Mohm | 187 V peak each | surge 469 V each (two in series) | 800 V working / 1600 V overload | PASS |
| R16 Cs bleed CHV1206 2.2 Mohm | 63 mW at 373 V | - | 0.25 W, 800 V | PASS |
| F1 UMT 250 2 A T | 0.12 A rms (b) / 0.20 (a) | I2t surge 0.09, power-on 0.11 A2s | 7.3 A2s melting, 200 A @ 250 VAC | PASS |
| D6 SMBJ150A | 0.64 W worst (110 V bus) | - | Tj 150 C (SMB ~100 C/W) | WARN (thermal) |

### 8. OVP: R6 / D8 / R8 window (flyback SPICE + trip model)

| R6 | D8 | R8 | Worst full-load bias (case) | Trip bias min-max | Margin to false trip (need >= 1 V) | Max trip V_out (need <= 36 V) | Window |
|---|---|---|---|---|---|---|---|
| 22 ohm | BZT52B8V2 | 22 ohm | 14.22 V (vf180_wcs_pwl_fine_r6_22) | 13.97-15.48 V | -0.25 V | 32.3 V | no |
| 22 ohm | BZT52B8V2 | 47 ohm | 14.22 V (vf180_wcs_pwl_fine_r6_22) | 14.03-15.66 V | -0.19 V | 32.7 V | no |
| 22 ohm | BZT52B9V1 | 22 ohm | 14.22 V (vf180_wcs_pwl_fine_r6_22) | 14.84-16.39 V | +0.62 V | 34.1 V | no |
| 22 ohm | BZT52B9V1 | 47 ohm | 14.22 V (vf180_wcs_pwl_fine_r6_22) | 14.90-16.57 V | +0.68 V | 34.5 V | no |
| 22 ohm | BZT52B10 | 22 ohm | 14.22 V (vf180_wcs_pwl_fine_r6_22) | 15.72-17.31 V | +1.50 V | 36.2 V | no |
| 22 ohm | BZT52B10 | 47 ohm | 14.22 V (vf180_wcs_pwl_fine_r6_22) | 15.77-17.48 V | +1.55 V | 36.7 V | no |
| 22 ohm | BZT52C9V1 (now, 5 %) | 22 ohm | 14.22 V (vf180_wcs_pwl_fine_r6_22) | 14.43-16.71 V | +0.21 V | 34.9 V | no |
| 22 ohm | BZT52C9V1 (now, 5 %) | 47 ohm | 14.22 V (vf180_wcs_pwl_fine_r6_22) | 14.48-16.89 V | +0.27 V | 35.2 V | no |
| 47 ohm | BZT52B8V2 | 22 ohm | 13.36 V (vf180_wcs_pwl_fine_r6_47) | 13.97-15.48 V | +0.61 V | 33.0 V | no |
| 47 ohm | BZT52B8V2 | 47 ohm | 13.36 V (vf180_wcs_pwl_fine_r6_47) | 14.03-15.66 V | +0.67 V | 33.3 V | no |
| 47 ohm | BZT52B9V1 | 22 ohm | 13.36 V (vf180_wcs_pwl_fine_r6_47) | 14.84-16.39 V | +1.49 V | 34.7 V | **OK** |
| 47 ohm | BZT52B9V1 | 47 ohm | 13.36 V (vf180_wcs_pwl_fine_r6_47) | 14.90-16.57 V | +1.54 V | 35.1 V | **OK** |
| 47 ohm | BZT52B10 | 22 ohm | 13.36 V (vf180_wcs_pwl_fine_r6_47) | 15.72-17.31 V | +2.36 V | 37.0 V | no |
| 47 ohm | BZT52B10 | 47 ohm | 13.36 V (vf180_wcs_pwl_fine_r6_47) | 15.77-17.48 V | +2.41 V | 37.2 V | no |
| 47 ohm | BZT52C9V1 (now, 5 %) | 22 ohm | 13.36 V (vf180_wcs_pwl_fine_r6_47) | 14.43-16.71 V | +1.07 V | 35.4 V | **OK** |
| 47 ohm | BZT52C9V1 (now, 5 %) | 47 ohm | 13.36 V (vf180_wcs_pwl_fine_r6_47) | 14.48-16.89 V | +1.13 V | 35.8 V | **OK** |

Worst full-load bias from the 10-ns runs with SMBJ150A (worst stress corner, 110 / 180 / 265 V bus and the valley-fill PWL). Max trip V_out from open-loop runs with the lowest bias tracking (no leakage coupling, Llk 7 uH, cold TVS) at 373 V and 150 V bus. TL431 cathode = V_out when R12 is open.

## OVP choice (with SS36 / B360A freewheel diodes)

**R6 47 ohm, D8 BZT52H-B9V1 (2 %), R8 22 ohm** (R7 stays 5.1 k; 3.9 k optional for a little more no-load BP feed).
- Worst full-load bias (worst-stress corner on the valley-fill bus, 10 ns step): 13.36 V, against a minimum trip of
  14.84 V -> **1.48 V margin** (needs >= 1 V).
- Maximum trip: bias 16.39 V -> **V_out 34.7 V** with the lowest-tracking open-loop map -> TL431 cathode <= 34.7 V when
  R12 opens (target <= 36 V, abs max 37 V). 50 V caps, SS36 (60 V) and TPS922053 (65 V) all have margin.
- With R6 22 ohm no 2 % Zener fits: the valley-fill bus raises the worst full-load bias to 14.22 V (13.40 V on a DC bus).
  The present BZT52C9V1 (5 %) with R6 47 ohm would just pass (1.04 V margin, 35.4 V max) - the 2 % part buys margin.
- Light-mode (50 ns) runs over-estimate the bias by ~0.5 V; all OVP numbers use 10 ns runs.

## Real parts

| Ref | Part | MPN | Size / height | Key ratings (source) |
|---|---|---|---|---|
| F1 | Fuse, 2 A time-lag, SMD | Schurter UMT 250 3403.0169.11 | 10.1 x 3 mm SMD, low profile | 250 VAC, 200 A @ 250 VAC breaking, melting I2t 7.3 A2s (Schurter datasheet) |
| RF1 | Fusible wirewound 10 ohm 2 W | Bourns FW20A10R0JA (alt. TT Welwyn WHS2UL-10RJA25) | axial 6 x 12 mm, lying flat ~6 mm | fusible, 240 V; check the 1.2/50 us pulse curve and that 1.0 J (b) / 1.6 J (a) per power-on is inside the pulse/fusing curve |
| L1 | 2.2 mH shielded SMD | Wurth 7447709222 (WE-PD 1210) | 12 x 12 x 10 mm | Irms 0.53 A, Isat 0.75 A, Rdc 3.75 ohm max (distributor data) |
| C1 | 100 nF X2 MKP (b) | X2 310 VAC MKP, P10, rated >= 560 VDC, e.g. KEMET R46KI310000M1M (check DC rating) | 13 x 4 x 9-10 mm | surge 885 V for ~50 us -> needs the X2 impulse rating |
| CX1 | 47 nF X2 MKP (b) | X2 310 VAC, P10, e.g. KEMET R46KI247000M1M (check) | 13 x 4 x 9 mm | reactive current 5.5 mA at 265 VAC (< 5 % of 0.26 A) |
| C2, C3 | Valley-fill caps 22 uF / 250 V | Nichicon UCY2E220MPD | 10 x 16 mm, lying flat ~10 mm | 225 mA @ 120 Hz, 105 C 10-12 kh (DigiKey) |
| C18, C19 | Cs 10 uF / 450 V (x2) | Nichicon UCY2W100MPD | 10 x 20 mm, lying flat ~10 mm | 135 mA @ 120 Hz, 105 C 12 kh (DigiKey) |
| C16, C17 | Cbus 0.22 uF 630 V X7R | Murata GRM43DR72J224KW01L | 1812, ~2 mm | ~0.1 uF each at 320 V DC (assumed), 630 V |
| R15 | Rch 150 ohm 2 W wirewound | Bourns FW20A series 150 ohm (or a non-fusible 2 W pulse WW) | axial 6 x 12 mm | 0.4 W continuous (180 VAC), ~0.5 J per power-on in ~2 ms |
| R1, R2 | X2 bleed 1 Mohm | Bourns CHV1206AJW-105ELF | 1206 | 800 V working (CHV 1206 datasheet) -> 470 V/surge each is fine |
| R16 | Cs bleed 2.2 Mohm | Bourns CHV1206AJW-225ELF (check code) | 1206 | 64 mW at 373 V, 800 V |
| R3, R4, R14 | Line UV 2.87 Mohm 1 % | any 1206 1 % (125 V each) | 1206 | 200 V working |
| D12-D15 | Valley fill + Ds | S1M (same as D1-D4) | SMA | 1 kV, 1 A, IFSM 30 A |
| D6 | Clamp TVS | Littelfuse SMBJ150A (option SMCJ150A for cooler running) | SMB / SMC | VBR 167-185 V, Vc 243 V @ 2.5 A |
| D8 | OVP Zener 9.1 V 2 % | Nexperia BZT52H-B9V1 | SOD-123F (fits SOD-123 land) | 8.92-9.28 V |
| D10, D11 | LED-driver freewheel | SS36 / B360A (as you assumed) | SMA | 60 V, 3 A |

Fuse alternative if a TR5 is preferred: any TR5/TE5 time-lag 2 A with >= 100 A @ 250 VAC breaking capacity; the
Littelfuse 392 is only 25 A. I did not verify a specific TR5 part number.

## Remaining risks / not verified

1. **Pulse ratings of RF1 and R15** (1.0-1.6 J and ~0.5 J per power-on, a few ms) are from SPICE energies; the
   FW20A pulse and fusing curves were not readable online - check them, or run a power-on cycling test (e.g. 10 000
   cycles at 265 VAC crest).
2. **Valley-fill hold-up is short** at low line (4 ms at 180 VAC full load + ~3 ms from the 24 V caps). A half-cycle
   dropout at 180 VAC can blink the LEDs; at 230 VAC hold-up is ~15 ms. IEC 61547 dip/interruption criteria allow
   temporary light change for short interruptions, but check the level that applies.
3. **Brown-out window** of (b): full-load drop-out ~160 VAC (worst-power corner) vs UV start 146-170 VAC; with typical
   parts the drop-out is lower and the stop is clean. 33 uF / 250 V valley-fill caps would close it (if a 10 mm-diameter
   part is available).
4. **SMBJ150A runs warm**: up to 0.64 W at a 110 V bus (valley-fill minimum), Tj ~130 C at 65 C ambient with an SMB on
   minimal copper. Give the P_CLAMP pad copper or use SMCJ150A.
5. The **class C waveform rule** is sensitive to the X2 reactive current near the zero crossing (5 % threshold of a
   0.26 A peak = 13 mA). CX1 must stay <= ~47 nF in (b); do not add other line-side capacitance.
6. **MLCC bus capacitance** (C16/C17) depends on DC bias; below ~0.1 uF effective the DM margin falls to ~18 dB and
   without it the estimate fails. MLCCs on a 100 Hz-swinging bus can also sing audibly.
7. Common-mode EMI is still not modelled (no CM choke).
8. **Option (a) is not compliant with IEC 61000-3-2**; choose it only for markets where that does not apply.

## Design delta for candidate (b) (apply in scripts/design_main.py)

New nets: **P_ACR** (RF1 to bridge), **P_VFA**, **P_VFR**, **P_VFB** (valley fill), **P_PK** (line-peak / surge cap).

| Ref | Old | New | MPN | Footprint / size | Nets |
|---|---|---|---|---|---|
| F1 | T2A Littelfuse 392 (25 A breaking) | 2 A T, 200 A @ 250 VAC | Schurter UMT 250 3403.0169.11 | SMD 10.1 x 3 mm | P_ACL - P_ACLF |
| CX1 | 100 nF X2 | 47 nF X2 310 VAC | e.g. KEMET R46KI247000M1M (check) | P10 box 13 x 4 x 9 | P_ACLF - P_ACN |
| R1, R2 | 1 M 1206 generic | 1 M, 800 V HV chip | Bourns CHV1206AJW-105ELF | 1206 | unchanged |
| **RF1** (new) | - | 10 ohm 2 W fusible WW | Bourns FW20A10R0JA | axial 6 x 12 mm, lying flat | P_ACLF - P_ACR |
| D1, D3 | pin on P_ACLF | pin on **P_ACR** | S1M | SMA | D1: A=P_ACR K=P_BUSIN; D3: A=P_GND K=P_ACR |
| C1 | 4.7 uF 400 V e-cap | 100 nF X2 MKP (>= 560 VDC) | e.g. KEMET R46KI310000M1M (check DC rating) | P10 box 13 x 4 x 9-10 | P_BUSIN - P_GND |
| L1 | 2.2 mH drum 0.19 A | 2.2 mH shielded, Isat 0.75 A | Wurth 7447709222 | SMD 12 x 12 x 10 mm | P_BUSIN - P_BUS |
| C2 | 10 uF 400 V | 22 uF 250 V (valley fill, top) | Nichicon UCY2E220MPD | 10 x 16 radial, lying flat | + P_BUS, - P_VFA |
| C3 | 10 uF 400 V | 22 uF 250 V (valley fill, bottom) | Nichicon UCY2E220MPD | 10 x 16 radial, lying flat | + P_VFB, - P_GND |
| **D12** (new) | - | S1M (series charge) | S1M | SMA | A=P_VFA, K=P_VFR |
| **R15** (new) | - | 150 ohm 2 W wirewound | Bourns FW20A series 150 ohm (or 2 W pulse WW) | axial 6 x 12 mm | P_VFR - P_VFB |
| **D13** (new) | - | S1M (top cap discharge) | S1M | SMA | A=P_GND, K=P_VFA |
| **D14** (new) | - | S1M (bottom cap discharge) | S1M | SMA | A=P_VFB, K=P_BUS |
| **C16, C17** (new) | - | 0.22 uF 630 V X7R, next to C15 at T1/U1 | Murata GRM43DR72J224KW01L | 1812 | P_BUS - P_GND |
| **D15** (new) | - | S1M (peak / surge diode) | S1M | SMA | A=P_BUS, K=P_PK |
| **C18, C19** (new) | - | 10 uF 450 V (surge + peak hold) | Nichicon UCY2W100MPD | 10 x 20 radial, lying flat | + P_PK, - P_GND |
| **R16** (new) | - | 2.2 M, 800 V HV chip (Cs bleed) | Bourns CHV1206AJW-225ELF (check) | 1206 | P_PK - P_GND |
| R3 | pin 1 on P_BUS, 1.3 M | pin 1 on **P_PK**, 2.87 M 1 % | 1206 1 % | 1206 | P_PK - P_UVM |
| R4, R14 | 1.3 M | 2.87 M 1 % | 1206 1 % | 1206 | unchanged |
| D6 | SMBJ170A | SMBJ150A (SMCJ150A if it runs too hot) | Littelfuse SMBJ150A | SMB (SMC) | P_CLAMP - P_BUS |
| R6 | 22 ohm | 47 ohm | 0603 1 % | 0603 | P_BIASD - P_BIAS |
| D8 | BZT52C9V1 (5 %) | 9.1 V 2 % | Nexperia BZT52H-B9V1 | SOD-123F | P_BIAS - P_OVP |
| R8 | 47 ohm | 22 ohm | 0603 | 0603 | P_OVP - P_BP |
| D10, D11 | SS34 | SS36 / B360A (60 V) | as assumed | SMA | unchanged |

Unchanged: RV1, D2, D4, C15, C4, R5, C5, D5, D7, C6, R7 (5.1 k; 3.9 k optional), the transformer and the secondary.
Layout: keep C16/C17 and C15 in the tight T1/U1 loop; C18/C19 + D15 close to P_BUS; RF1 and R15 away from the
electrolytics (they get hot at power-on); give D6 copper.

Plots: `out/fix_line_current.png` (line current and bus, 230 VAC), `out/fix_surge_bus.png` (P_BUS during the 1 kV surge).
