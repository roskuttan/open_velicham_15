# Open Vettam 15CCT rev B: low-voltage side verification

Scope: the two TPS922053 LED buck drivers, the 7P6S LUXEON 2835 HE arrays, the LMR51610Y 3.3 V buck and the ESP32-C6
analog inputs. Source of truth: `scripts/design_main.py` (sections 3 and 4), `scripts/led_geom.py`. No design file was changed.

Reproduce everything (about 20-30 min, mostly ngspice):

```
"C:\Users\angel\AppData\Local\Programs\KiCad\10.0\bin\python.exe" sim\lv\run_all.py
```

Each topic script runs on its own too (`t1_led_mc.py`, `t2_calc.py`, `t3_buck.py`, `t4_pwm.py`, `t6_lmr.py`;
plots: `C:\Python38\python.exe sim\lv\plot_all.py`). Raw result rows: `out/tables.md` and `out/t*.json`.
Plots: `out/*.png`.

Source of each number. **[SPICE]** = ngspice switching simulation (KiCad 10 bundled). **[MC]** = numpy Monte Carlo.
**[calc]** = hand calculation in `t2_calc.py`. **[DS]** = datasheet value.

## Datasheet values used

| Part | Values used (source) |
|---|---|
| TPS922053 (TI SLVSGG9B, Feb 2025) | V(CSP-CSN) 194/200/206 mV; 12.5 % level 11.875-13.125 %; gm 205/265/325 uA/V, COMP +-40 uA; Rdson 150 mOhm typ; t_on,min = t_off,min = 100 ns; PWM output min on 150 ns; ILIM 2.6/3.0/3.6 A; CSP+CSN leakage 10-15 uA (EN = 0, VIN = 60 V), 22-31 uA (EN high); UVP: CV mode below 1.4 V, stop below 1.0 V, restart above 1.05 V; LED+/LED- short: VIN - VCSN < 750 mV; VCSP - VCSN > 300 mV fault; I_OP 4.6 mA at 400 kHz; RthJA WSON-12 47.4 K/W; RFSET 59k = 400 kHz; RTEMP 40k = 110 C; spread spectrum +-7 % at 2 kHz; EN/PWM: first pulse > 5 us, disable after 57-77 ms low, first falling edge needed to enter hybrid mode; ADIM 8-bit up to 39 kHz |
| LUXEON 2835 HE, L128-x090HA35000K1 (DS216, 2024-05-13) | Vf at 65 mA, Tj 25 C: 2.66 / 2.71 / 2.76 V (bin K), tester tolerance +-0.10 V; TC -1.0 to -2.0 mV/K (-2.0 used for worst case); Rth j-sp 10 K/W; abs max 480 mA DC, 600 mA pulsed, Tj 125 C, Tcase 105 C; I-V curve Fig. 4c (digitized, `he_iv_digitized.csv`); flux vs I: 30/65/100/150/200 mA = 0.47/1/1.52/2.23/2.92; flux vs Tj Fig. 2; 33.4 lm (WW 3000 K) / 35.0 lm (CW 5000 K) typ at 65 mA |
| Sunlord SWPA6045S101MT | 100 uH, DCR 0.433 typ / 0.563 max, Isat 0.95 A (-30 % L), Irms 0.80 A (dT 40 K), SRF 4.2 MHz |
| LMR51610Y (TI SLUSEY1B) | Vref 0.788/0.8/0.812 V; f 1.1 MHz (max 1.265); t_on,min 80 ns; HS limit 1.25-1.95 A; Rdson 0.7 / 0.36 Ohm; soft start 2.3 ms; UVLO 3.82 V rising; Table 8-1 at 1.1 MHz / 3.3 V: 8.2 uH + 10 uF |
| Murata NCP18XH103F03RB | R-T table (B25/50 3380 K, B25/85 3435 K), 1 % |

The brief's part number `L128-3090HA3500001` does not exist for the HE line. The design uses `L128-3090HA35000K1` /
`L128-5090HA35000K1`, which are valid and match the numbers above.

## Topology check

The design matches TI Fig. 8-1. The netlist was checked against the datasheet pin table and figure.

| Item | design_main.py | TPS922053 DRR | Result |
|---|---|---|---|
| Pins 1-12 | 1 VIN=+24V, 2 VCC, 3 GND, 4 EN, 5 FAULT, 6 TEMP, 7 FSET, 8 COMP, 9 UVP, 10 CSP, 11 CSN, 12 SW, EP GND | 1 VIN, 2 VCC, 3 ADIM/HD, 4 EN/PWM, 5 FAULT, 6 TEMP, 7 FSET, 8 COMP, 9 UVP, 10 CSP, 11 CSN, 12 SW, EP PGND/AGND | PASS (ADIM/HD = GND selects hybrid dimming) |
| Power stage | LED anode at +24V; LEDK -> 0.47R -> CSN -> 100 uH -> SW; SS34 SW -> +24V; 2.2 uF and 100k across the LEDs | Low-side NMOS at SW, diode SW -> VIN, L -> RSENSE -> LED-, COUT and RLK_COMP across the LEDs | PASS |
| Sense polarity | CSP via 100R at LEDK (LED side), CSN at inductor side | CSP at LED-, CSN at inductor | PASS |
| UVP divider | LEDK -> 220k -> UVP -> 270k -> GND | RUVP1/RUVP2 from LED- to GND | PASS |
| COMP | 100R + (1 nF parallel 1M) to GND | RCOMP + (CCOMP parallel RDAMP) | PASS (see problem P3 on RDAMP) |
| LMR51610 pins | 1 CB, 2 GND, 3 FB, 4 EN = VIN, 5 VIN, 6 SW | same | PASS |

---

## 1. LED string model and current sharing [MC, calc]

Model per LED: Vf = 2.7512 + 0.04108 ln(I) + 1.0944 I + dV_bin - 2.0 mV/K x (T - 25), with I in A.
The fit to DS216 Fig. 4c (48-474 mA) has a 0.8 mV max residual (`out/led_iv_model.png`).
SPICE equivalent per LED: N = 1.589, IS = 8.23e-30 A, RS = 1.094 Ohm.
Monte Carlo: 5000 channels x 7 strings. Each LED is uniform across its Vf bin, each ballast is 10R +-1 %, and the
total is held at 426 mA. Thermal cases: "linear" is a +-5 C gradient across the board in a random direction, using
the real LED positions from `led_geom.py`; "string" gives each string its own uniform +-5 C offset (pessimistic).
Plot: `out/led_mc_sharing.png`.

| Quantity | Value | Limit | Margin | Status |
|---|---|---|---|---|
| Nominal string current / string+ballast voltage | 60.8 mA / 16.82 V | - | - | info |
| Highest string current, bin K, +-5 C per string (10R) | 75.0 mA (P99.9 72.8) | 480 mA abs max | 84 % | PASS |
| (Imax - Imin)/Imean per channel, P99 (10R, bin K, +-5 C/string) | 29.6 % (mean 17 %, max 40 %) | 20 % (uniformity target) | -9.6 pts | WARN |
| Same, realistic linear +-5 C gradient | 29.3 % | 20 % | -9.3 pts | WARN |
| Brightest/dimmest string flux, P99 (10R) | 1.33 (max 1.48) | 1.20 | - | WARN |
| Bin K + tester tolerance (+-0.1 V), upper bound | 106.6 mA, spread P99 80 %, flux ratio P99 2.30 | 480 mA | 78 % | info |
| No ballast, bin K, +-5 C/string | 89.9 mA, spread P99 58 %, flux ratio 1.78 | - | - | info: the 10R halves the spread |
| 22R ballast (candidate fix), same case | 69.3 mA, spread P99 19 %, flux ratio 1.20 | 20 % | ok | info |
| Corner: one hot min-Vf string vs six cold max-Vf strings (bin) | 92.3 mA vs 55.5 mA (ratio 1.66) | 480 mA | 81 % | PASS |
| Same corner incl. +-0.1 V tester tolerance | 146.5 mA vs 46.5 mA (3.2 x) | 480 mA | 69 % | info |
| One string open: other 6 strings | 70.9 mA each | 480 mA | 85 % | PASS (not detectable, harmless) |
| One LED shorted: that string / others | 190 mA / 39 mA | 480 mA | 60 % | PASS (LED) |
| One LED shorted: its 10R 1206 ballast | **362 mW** | 250 mW | -45 % | **FAIL (single-fault overstress)** |
| Two LEDs shorted in one string | 339 mA; ballast **1.15 W** | 250 mW | -360 % | **FAIL (double fault)** |
| Whole string shorted (hub-to-ballast bridge) | 426 mA in one 10R = **1.81 W**, other strings dark, not detected | 250 mW | - | **FAIL (fault case)** |
| One LED shorted with 22R ballast | 138 mA, ballast 416 mW | 250 mW | - | info: a 22R still needs a 0.5 W part |

The uniform-over-the-whole-bin assumption is pessimistic. A single reel is usually tighter (sigma ~15 mV instead of
29 mV), which would roughly halve the spread. With mixed reels inside bin K, the 30 % figure is realistic.

## 2. Headroom and duty cycle [calc, SPICE cross-check]

24 V rail: TL431B (+-0.75 % over temp) plus 1 % divider gives 23.50-24.72 V DC. Instantaneous range is
23.13-24.92 V with 400 mV p-p ripple, 0.5 % load regulation and 50 mV drop.
CV-mode threshold on LEDK: 1.4 V x 490/270 = 2.54 V, budgeted at 2.67 V (+5 % threshold tolerance assumed).

| Case | String V | LEDK = VIN - string | Margin to CV (2.67 V) | Duty (Dmax 0.957) | t_on / t_off | Status |
|---|---|---|---|---|---|---|
| Nominal: typ Vf, 25 C, 24.10 V | 16.82 V | 7.23 V | 4.56 V | 0.723 [calc] / 0.712 [SPICE] | 1808 / 647 ns | PASS |
| 0 C, Vf max bin, VIN 23.13 V | 17.42 V | 5.66 V | 2.99 V | 0.779 | 1948 / 516 ns | PASS |
| -20 C, Vf max bin, VIN 23.13 V | 17.66 V | 5.42 V | 2.75 V | 0.789 | 1973 / 492 ns | PASS |
| -20 C, Vf max + 0.1 V tolerance, VIN 23.13 V | 18.26 V | 4.82 V | 2.15 V | 0.815 [calc] / 0.802 [SPICE, V(UVP) min 2.75 V] | 2037 / 432 ns | PASS |
| Tj 100 C, Vf min bin, VIN 24.92 V | 15.62 V | 9.25 V | 6.58 V | 0.652 | 1630 / 813 ns | PASS |
| Max string voltage before CV limits current (VIN 23.13 V) | 20.41 V = 3.30 V/LED | - | - | - | - | info |
| 12.5 % analog: on-time (DCM) | - | - | - | - | 1410 ns vs 100 ns min | PASS |
| Channel current set point (Vref and Rs tolerance) | 409 / 426 / 443 mA | - | - | - | - | info |

The binding constraint is the UVP CV threshold, not duty or minimum on/off time. Minimum off-time is never closer than
432 ns to the 100 ns limit. Below about 16 % of full current (12.5-16 % analog), the inductor runs in DCM:
ripple is 139 mA p-p at the 12.5 % level.

## 3. Buck switching [SPICE]

Model: `t3_buck.py`. It is the real power stage plus an emulated controller: gm EA with the datasheet gm and the real
COMP network, peak-current command (V(COMP) - 0.5 V)/(1 V/A) (ASSUMED), adaptive off-time with VIN/VOUT feed-forward
(about 385 kHz), and 100 ns minimum on/off time. Cout is 1.1 uF effective, i.e. 2.2 uF 50 V 1206 at 17 V DC bias.
Plot: `out/buck_steady_state.png`.

| Quantity | Value | Limit | Margin | Status |
|---|---|---|---|---|
| LED channel current, nominal | 417.5 mA (V_CS 196.2 mV) | 425.5 mA | -1.9 % | WARN, emulation of RDAMP: see P3 (without RDAMP: within 0.3 %) |
| Same at cold / max-Vf / VIN-min corner | 417.6 mA, D 0.802 | 425.5 mA | regulates | PASS |
| Inductor peak, worst steady state (hot, VIN max, L -20 %) | 510 mA (ripple 187 mA p-p); nominal 482 mA / 130 mA p-p | Isat 950 mA | 46 % | PASS |
| Inductor RMS | 421 mA | Irms 800 mA | 47 % | PASS |
| Inductor Isat vs IC cycle-by-cycle limit | 0.95 A | ILIM 2.6-3.6 A | - | WARN (faults only, P6) |
| LED ripple at f_sw, 1.1 uF effective | 13.1 mA p-p (3.1 %) | 10 % | ok | PASS (6.6 mA p-p with a full 2.2 uF) |
| LED ripple, hot / VIN max / L -20 % | 19.0 mA p-p (4.6 %) | 10 % | ok | PASS |
| LED current modulation from 400 mV p-p 24 V ripple, 5 kHz / 1 kHz | 1.80 / 1.22 mA p-p (0.4 %) | 5 % | ok | PASS (Cout is across the LEDs, so ripple moves LEDK, not the LEDs) |
| SS34 conduction loss | 46 mW nominal, 55 mW worst | ~1 W (SMA) | large | PASS (hot reverse leakage can add tens of mW, see P12) |
| FET conduction loss | 19-21 mW | - | - | info |
| TPS922053 total loss [calc] | 212 mW (I_q x VIN 111, cond 31, sw 41, C x V^2 x f 29; tr/tf 10 ns assumed) | - | - | info |
| TPS922053 Tj [calc] | Ta + 10 K: 70 C at Ta 60 C, 95 C at Ta 85 C | 110 C foldback | 15 K at Ta 85 C | PASS |

## 4. Dimming, off state, ghost glow [calc, SPICE]

Off state means the driver is disabled (EN low for more than 77 ms) with 24 V present. The LEDK node is pulled down
by the UVP divider (49 uA at 24 V) plus CSP/CSN leakage (15 uA max) plus an assumed 10 uA SW-pin leakage. Only the
100k bleed holds it up. The LED is modelled at uA levels as 2.48 V at 1 mA with 119 mV/decade (ASSUMPTION; the
fitted model gives 2.47 V at 1 mA, consistent). The glow criterion is more than 10 nA per string.

| Quantity | Value | Limit | Margin | Status |
|---|---|---|---|---|
| Off-state, 100k bleed, 15 uA leakage | 5.44 V string = 0.91 V/LED, about 1e-16 A | 10 nA | huge | PASS |
| Off-state, 100k bleed, 15 + 10 uA leakage | 6.27 V = 1.04 V/LED, about 1e-15 A | 10 nA | huge | PASS |
| Without bleed, IC leakage 15 uA | 13.27 V = 2.21 V/LED, **5.5 uA/string** | 10 nA | - | info: visible glow |
| Without bleed, zero IC leakage (UVP divider alone) | **3.4 uA/string** | 10 nA | - | info: the 490k UVP divider alone would make the LEDs glow |
| Largest bleed keeping < 10 nA/string | 216 kOhm | >= 100k fitted | 2.2 x | PASS |
| LED current lost to bleed minus UVP divider, 100 % / 12.5 % | 0.04 % / 0.26 % | - | - | PASS |
| 12.5 % analog level [SPICE] | 48.1 mA with RDAMP 1M (-9.6 %); 53.06 mA without RDAMP (-0.25 %) | 53.2 mA (DS 11.875-13.125 %) | - | WARN (P3) |
| Hybrid PWM, ideal COMP hold, 20 kHz, internal duty 30 % (3.75 % of full) | 0.98 of ideal | 0.85-1.15 | ok | PASS |
| Same, 10 % internal (1.25 % of full) | 0.95 | 0.85-1.15 | ok | PASS |
| Same, 3 % internal (0.375 % of full) | **1.52** (one whole DCM cycle per PWM pulse) | 0.85-1.15 | - | WARN |
| Same, 1 % internal (0.125 % of full) | **0.38** | 0.85-1.15 | - | WARN |
| Same, 0.3 % internal = 150 ns min pulse (0.0375 % of full) | **0 (dark)**: inductor delivers 0.107 mA, bleed minus divider takes 0.115 mA | - | - | WARN |
| Same, 0.3 % without bleed | 0.64 of ideal | - | - | info |
| Hybrid PWM with RDAMP 1M draining a held COMP (pessimistic emulation) | delivered charge 0.05-0.19 of ideal at 1-10 % internal duty | - | - | WARN (P3) |

Plot: `out/dim_pwm_linearity.png`. Below about 1.25 % brightness, 100 uH at the 12.5 % (DCM) level carries about
0.13 uC per switching cycle, which is 4.6 % of a 20 kHz PWM period. The deep-dim response is therefore quantized in
whole switching cycles. The lowest 150 ns step is dark because the 100k bleed takes more than the pulse delivers.
The real TPS922053 "IFD" control may shape this differently, but the 1.3 us it takes 100 uH to reach the 12.5 % peak
is physics.

## 5. UVP and fault detection [calc, SPICE]

| Quantity | Value | Limit | Margin | Status |
|---|---|---|---|---|
| LEDK where CV mode starts (V_UVP < 1.4 V) | 2.54 V (2.39-2.69 V with +-1 % R, +-5 % threshold) = string 21.56 V at 24.1 V | - | - | info |
| LEDK at fault/stop (V_UVP < 1.0 V) / restart (> 1.05 V) | 1.81 V / 1.91 V = string 22.29 / 22.20 V | - | - | info |
| Min V(UVP) in normal operation (-20 C, Vf max + tol, VIN 23.13 V) | 2.65 V [calc], 2.75 V [SPICE] | 1.47 V | 1.18 V | PASS (no false trip) |
| Min V(UVP) at 12.5 % / during PWM off | 3.42 V | 1.4 V | 2.0 V | PASS (PWM off raises LEDK) |
| Start-up from off state [SPICE] | V(UVP) min 4.08 V; no current overshoot (no soft start modelled) | 1.4 V | 2.7 V | PASS |
| Open channel (LED board unplugged at full current) [SPICE] | FAULT after 14 us; V(UVP) min **0.84 V**; Cout peak 22.6 V; IL peak 482 mA | trip 1.0 V | 0.16 V | WARN: detection relies on overshoot past the CV threshold (P7). With 2 x Cout: 0.91 V |
| One string open | V(UVP) 3.87 V, no fault | - | - | info: not detectable, 6 strings at 71 mA |
| One LED shorted | V(UVP) 4.24 V, no fault | - | - | info: not detectable (see P1) |
| Whole string shorted | V(UVP) 10.9 V; VIN - VCSN = 4.46 V > 0.75 V | - | - | not detected (P1) |
| Channel short (W1-W2) | VIN - VCSN < 0.75 V | - | - | detected by design (min on-time switching) |
| LED- (W2/W3) shorted to GND | V(UVP) = 0, so FAULT is flagged, but the LEDs sit directly across +24V: 7 x 467 mA = 3.3 A at a stiff 24 V (2.2 W per ballast). Only the flyback's current limit stops it | - | - | WARN (P8) |
| UVP divider Thevenin / shift per 1 uA pin current | 121 kOhm / 121 mV (12 % of the 1.0 V threshold) | - | - | WARN (pin current not specified) |

## 6. LMR51610Y 3.3 V [SPICE, calc]

The internal compensation is not published. ASSUMED: type-II gm EA (100 uS, Ri 1 V/A) with Rc 137k / Cc 93 pF /
Cp 2.3 pF, calibrated so TI's Table 8-1 filter (8.2 uH + 10 uF/16 V, about 7 uF effective) gives 73 kHz and 63 deg.
Design output: 10 uF 0805 + 22 uF 0805 + 100 nF, about 17 uF effective at 3.3 V (32 uF nominal); C64 is DNP.
The light-load behaviour is PFM-like: 0.25 A minimum peak (ASSUMED), pulse skipping, COMP clamped at 0.45 V.
Plots: `out/lmr_loop_gain.png`, `out/lmr_load_step.png`, `out/lmr_powerup.png`.

| Quantity | Value | Limit | Margin | Status |
|---|---|---|---|---|
| 3V3 set point nominal / min / max (Vref +-1.5 %, 1 % R) | 3.327 / 3.228 / 3.428 V (PFM up to +2.5 % at no load: 3.514 V) | 3.0-3.6 V | 228 / 86 mV | PASS |
| Loop gain, design (17 uF eff), 350 mA | fc 32 kHz, PM 63 deg, GM 25 dB | PM > 45 deg | 18 deg | PASS (model-dependent) |
| Loop gain, 32 uF (no derating) | fc 19 kHz, PM 53-54 deg | PM > 45 deg | 8 deg | PASS (model-dependent) |
| Loop gain, only C63 near the IC (6 uF) | fc 85 kHz, PM 59-61 deg | PM > 45 deg | - | PASS |
| Load step 5 -> 350 mA in 1 us, undershoot | 90 mV (from 5 mA); **143 mV from 0.5 mA deep PFM**; 109 mV with 32 uF; TI-ref filter 121 mV | - | - | info |
| Worst-case minimum 3V3 (low set point 3.228 V - 143 mV - ripple/2) | **3.083 V** | 3.0 V | **83 mV** | WARN (model-dependent, P9) |
| Load release 350 -> 5 mA | +100 mV, 3.43 V peak | 3.6 V | 170 mV | PASS |
| Output ripple at 350 mA / at 5 mA (PFM bursts) | 3 / 17 mV p-p | 30 mV | - | PASS |
| On-time at 24 V | 125 ns (109 ns at f max) | 80 ns min | 29 ns | PASS (at the 33 V OVP: 92 ns, frequency foldback) |
| Inductor ripple / peak at 350 mA | 261 / 480 mA | Isat ~1.5 A (distributor data) | 68 % | PASS (HS limit up to 1.95 A > Isat in a short; minor) |
| FB divider accuracy | +-1.5 % Vref + about +-1.5 % from the 1 % R ratio | - | - | info |
| Power-up: ESP32 EN (10k/1 uF) crosses 0.75 x VDD after 3V3 > 3.0 V | 3V3 valid at 3.66 ms, EN at 16.38 ms: **12.7 ms later** | > 50 us | large | PASS (24 V ramp of 10 ms assumed; UVLO 3.82 V at 1.59 ms) |
| Input cap 4.7 uF 50 V 1206 at 24 V | about 1.8 uF effective | TI >= 2.2 uF | - | WARN (minor: fine if C12/C13/C20/C40 are close on the +24V plane) |

## 7. ADC dividers [calc]

The NTC divider is not ratiometric: it runs from the 3.3 V rail while the ADC uses its own reference. Worst-case error
budget: ADC +-20 mV after calibration (ASSUMPTION; Espressif quotes up to +-40 mV), 3V3 +-3 %, R73 1 %, NTC R25 1 %,
B 1 %. 12-bit LSB = 0.81 mV. Plot: `out/adc_ntc.png`.

| Quantity | Value | Limit | Margin | Status |
|---|---|---|---|---|
| NTC voltage range, -10..120 C (R73 = 10k) | 2.693 .. 0.187 V | 0.1-2.9 V | 87 / 207 mV | PASS |
| At 25 C: V / slope / worst error | 1.663 V / -31.1 mV/K / +-2.8 K | - | - | PASS |
| At 70 C | 0.606 V / -14.6 mV/K / +-3.5 K | +-3 K target | - | WARN |
| At 90 C | 0.374 V / -8.9 mV/K / +-4.6 K | +-3 K | - | WARN |
| At 110 C | 0.234 V / -5.3 mV/K / +-6.5 K | +-3 K | - | WARN |
| At 120 C | 0.187 V / -4.3 mV/K / +-7.4 K (0.19 K/LSB) | +-3 K | - | WARN |
| R73 = 4.7k (fix check), at 90 / 110 / 120 C | 0.707 / 0.462 / 0.374 V; -15.0 / -9.7 / -8.0 mV/K; +-3.9 / 4.9 / 5.3 K | - | - | info (top of range 2.995 V at -10 C, 2.84 V at 0 C) |
| NTC filter time constant (1k + Thevenin, 100 nF) | 0.60 ms at 25 C, 0.19 ms at 100 C; S/H charge sharing about 0.2 mV | - | - | PASS |
| VSENSE at 24.10 V / TL431 DC min / max | 2.582 / 2.517 / 2.649 V | 2.9 V | 251 mV | PASS |
| VSENSE at the 33 V OVP trip | **3.536 V**; ADC saturates above 27.1 V input; pin 0.31 V above a 3.23 V rail | 2.9 V / VDD + 0.3 V | - | WARN (P10) |
| VSENSE filter time constant | 1.07 ms (averages the skip-cycle ripple) | - | - | PASS |

## 8. Thermal [calc]

The heat fraction is taken two ways. The brief's 70 % is conservative. A datasheet-derived value of 41 % uses
efficacy 189.6/198.7 lm/W divided by an ASSUMED LER of 295/300 lm/W, with Tj 75 C corrections. Other assumptions:
R(solder point to aluminium) 5 K/W; 1.5 W of main-board losses in the same housing; housing R_sa unknown, so it is
swept.

| Quantity | Value | Limit | Margin | Status |
|---|---|---|---|---|
| LED electrical power per channel (Tj 25 / 75 C) | 6.90 / 6.71 W, plus 0.26 W ballast | - | - | info: both channels 14.3 W incl. ballast (README's 13.8 W = LEDs only) |
| Heat into the MCPCB, both channels full | 9.9 W (70 %) / 6.0 W (41 %) | - | - | info |
| LED Tj, T_amb 40 C, 70 % heat, R_sa = 2 / 3 / 4 K/W | 64 / 76 / 87 C (board 63 / 74 / 86 C) | Tj 125 C, Tcase 105 C | >= 19 K on Tcase | PASS |
| Same, R_sa = 6 K/W | 110 C (board 108 C) | Tcase 105 C | -3 K | WARN: the housing needs R_sa <= ~4.8 K/W (70 % case) or <= ~7.3 K/W (41 % case) to keep the board <= 95 C at 40 C ambient |
| LED die rise above board | 1.7 K per LED | - | - | info |
| 10R ballast, nominal / worst MC string (75 mA) | 37 / 56 mW | 250 mW (1206) | 78 % | PASS |
| 0.47R sense (typ / max set point, incl. ripple) | 85.7 / 91.8 mW | 206 mW (0.25 W derated to 85 C) | 55 % | PASS |
| Inductor copper loss (DCR max) | 103 mW, about +15 K | Irms 0.8 A | - | PASS |
| SS34 | 46-55 mW [SPICE] | - | - | PASS |
| TPS922053 | 0.21 W, Tj = Ta + 10 K | 110 C foldback | - | PASS |
| 24 V rail: both channels full + MCU average / + Wi-Fi TX peak | 15.4 / 16.7 W | 19.2 W (24 V x 0.8 A) | 13 % at peak | PASS |

## 9. Other checks

| Quantity | Value | Limit | Status |
|---|---|---|---|
| Flux per channel at 61 mA, typ: WW / CW at Tj 25 C; WW at Tj 75 C | 1313 / 1376 / 1231 lm (min-flux parts: 1235 lm WW at 25 C) | README "~1,400 lm" | WARN (README 2-7 % high at Tj 25 C, about 14 % high for WW at Tj 75 C) |
| Firmware-visible TPS922053 rules | First EN/PWM pulse must be > 5 us. A falling edge is needed before hybrid mode starts, so do not start at 100 %. The device disables after 57-77 ms low, then re-enable takes 300 us. Analog region is 8-bit: one LSB = 3.1 % brightness step at the 12.5 % end. Keep PWM <= 39 kHz for 8-bit | - | info |
| Spread spectrum (TPS922053: +-7 % at 2 kHz) | TI recommends the non-SS TPS922052 (same pinout) for better low-brightness behaviour | - | info |
| Turn-on before the 24 V rail is up | The UVP would flag a fault if firmware enables the LEDs while +24V < string + 2.5 V | - | info: gate on VSENSE > 22 V |

---

## Problems found

Severity: **High** = rating exceeded or function lost in a plausible condition; **Medium** = performance or fault-case
issue worth a part change before ordering; **Low** = check on the bench / document / firmware.

**P1 - Medium. A single shorted LED overstresses its 10R ballast, and nothing detects it.**
Evidence [calc]: with one LED shorted, that string carries 190 mA (healthy strings 39 mA). Its 10R 1206 dissipates
362 mW, 145 % of the 250 mW rating. Two shorts in one string: 339 mA, 1.15 W. A whole-string bridge: 1.81 W.
V(UVP) rises (4.24 V), so the UVP cannot see it, and VIN - VCSN stays far above 0.75 V. The LED itself is fine
(abs max 480 mA). Fix: make the 14 ballasts at least 0.5 W in the same 1206 footprint, for example Panasonic
ERJ-P08J100V (10R, 0.66 W anti-surge 1206), or move to 2010 / 0.75 W. If you also take P2's 22R, the single-short
case is 138 mA / 0.42 W, which still needs the 0.5 W part.

**P2 - Medium. String-to-string brightness non-uniformity.**
Evidence [MC] (`led_mc_sharing.png`): with Vf uniform across bin K (2.66-2.76 V) and +-5 C, the per-channel current
spread (Imax - Imin)/Imean is 17 % on average and 30 % at P99. The worst string runs at 75 mA vs 61 mA, and the
brightest/dimmest string flux ratio is 1.33 (P99). Each string is a spiral arm, so this shows as a faint spiral
pattern if the diffuser is close. The ballast already halves the spread compared with none (58 %).
Fix: 22R ballasts (R1-R14). Spread P99 drops to 19 % and flux ratio to 1.20. Cost: +0.31 W per channel, and the
cold/max-Vf/min-VIN LEDK margin drops from 2.15 V to about 1.4 V (still PASS). Use 0.5 W parts (P1). Alternatively,
specify one reel per channel or a narrower Vf sub-bin.

**P3 - Medium (model-dependent). RDAMP = 1 M (R23/R43) adds a static current error and can starve the PWM region.**
Evidence [SPICE emulation]: gm 265 uA/V x 1 M gives only 48 dB of DC gain. The error is V(COMP)/(gm x RDAMP):
-1.9 % at full scale and -9.6 % at the 12.5 % level (48.1 mA vs 53.2 mA), assuming COMP = 0.5 V + 1 V/A. In the
hybrid-PWM region, RDAMP drains COMP with tau = 1 ms, and the EA can only restore about 6 mV/us during short on-times.
At 1-10 % internal duty the emulation delivered 5-19 % of the ideal charge (`dim_pwm_linearity.png`, green).
TI lists RDAMP as optional, for start-up overshoot. The real COMP operating voltage and IFD internals are not
published, so this needs a bench check. Fix: measure V(CSP-CSN) at the 12.5 % level and deep-dim linearity with and
without R23/R43. Plan to DNP them, or use 10 M, if the 12.5 % level reads more than 3 % low.

**P4 - Medium. Deep-dimming floor and quantization with 100 uH at 20 kHz PWM.**
Evidence [SPICE, ideal COMP hold]: at the 12.5 % level the converter is in DCM (peak 122 mA). One switching cycle
carries about 0.13 uC, which is 4.6 % of a 50 us PWM period. Output relative to ideal: 30 % internal duty 0.98,
10 % 0.95, 3 % 1.52, 1 % 0.38. The 150 ns minimum pulse is dark: the inductor delivers 0.107 mA, and the
bleed-minus-divider path takes 0.115 mA. Below about 1.25 % brightness the curve is coarse and non-linear.
Fix (firmware, no hardware change): run EN/PWM at about 4 kHz instead of 20 kHz. That is still above 3 kHz, the
"no flicker risk" zone, and within fADIM. It makes each cycle 0.9 % of the period (5x finer); TI quotes 10,000:1 at
4 kHz. Also put the dimming-curve floor at about 0.15 %. Optional: a 150k bleed cuts the bleed loss by a third and
still keeps a 1.4x ghost-glow margin.

**P5 - Medium. Housing thermal resistance is the real LED-temperature limit.**
Evidence [calc]: at 40 C ambient with 70 % of 14.3 W as heat, the board reaches 86 C at R_sa = 4 K/W but 108 C at
6 K/W, above the 105 C Tcase rating. Fix: confirm that the housing/heatsink gives R_sa <= 4.8 K/W (<= 7.3 K/W under
the datasheet-derived 41 % heat). Set the firmware NTC derating to start at about 85 C board temperature, allowing
for P10's NTC error.

**P6 - Low. Inductor Isat (0.95 A) is far below the TPS922053 current limit (2.6-3.6 A).**
Evidence [SPICE, DS]: in normal operation the worst peak is 510 mA (46 % margin). TI recommends Isat >= current limit,
because in the sense-short / COMP-high fault ("keeps switching under the cycle-by-cycle current limit") the 100 uH
saturates before the IC limits. Fix: accept, since the SS34 (3 A) and the FET survive 3 A. If you want strict
compliance, use a 100 uH part rated Isat >= 2.6 A (larger body). Do not drop L: that worsens P4.

**P7 - Low (model-dependent). Open-channel FAULT depends on overshooting the CV threshold.**
Evidence [SPICE] (`uvp_open_load.png`): with the LED board unplugged at full current, V(UVP) dips to 0.84 V and FAULT
asserts after 14 us. The margin is 0.16 V below the 1.0 V trip, and 0.91 V with doubled Cout. If the real CV loop
reduces current faster than the emulation (gm 265 uA/V, +-40 uA), the channel can sit in CV mode at LEDK about 2.5 V
with no FAULT. Fix: bench test (disconnect W2 at full brightness and check FAULT_WW). If FAULT does not assert, the
firmware cannot detect an open channel without an extra LEDK sense (an R divider to a spare ADC1 pin).

**P8 - Low. LED- wire (W2/W3) shorted to GND bypasses the driver completely (common-anode topology).**
Evidence [calc]: at a stiff 24 V this would be 467 mA per string, 3.3 A in total and 2.2 W per ballast. FAULT is
flagged (V(UVP) = 0), but the TPS922053 cannot stop current that does not flow through it. In practice the 0.8 A
flyback current-limits first: the rail collapses to roughly 18-19 V at about 1 A, giving about 140 mA per string,
or the TNY290 goes into auto-restart. The result is an uncontrollable, possibly blinking channel, not a fire.
A polyfuse would not help: any part that holds the normal 0.85 A when hot cannot trip below the flyback's own limit.
Fix: keep W2/W3 and the WW-/CW- copper insulated from the heatsink and screws, as the board already does. On the
bench, short W2 to GND and confirm the flyback's overload behaviour and that the 3V3 rail stays up.

**P9 - Low (model-dependent). 3V3 undershoot margin on a Wi-Fi TX burst from deep PFM is about 80 mV.**
Evidence [SPICE, assumed internal compensation] (`lmr_load_step.png`): a 0.5 mA -> 350 mA step in 1 us undershoots by
143 mV. From the worst-case low set point (3.228 V) the rail reaches 3.083 V, against the ESP32-C6's 3.0 V minimum.
The loop itself is fine: PM 63 deg at fc 32 kHz, 53 deg with no capacitor derating. Fitting C64 does not help in this
model, because a lower fc gives 109 mV with 32 uF. Fix: measure on the bench. If the dip exceeds about 150 mV, add a
22-47 pF feed-forward capacitor across R60, or use the FPWM variant LMR51610YFDBVR (pin compatible, no PFM-to-PWM
transition, about 10 mW more idle loss).

**P10 - Low. ADC range and accuracy.**
(a) VSENSE: at the 33 V OVP, 100k/12k gives 3.54 V. The ADC saturates above 27.1 V input, and the pin goes about
0.3 V above a low 3.23 V rail. Fix: R76 = 9.1k, which gives 2.01 V at 24.1 V and 2.75 V at 33 V
(1 LSB = 9.7 mV of rail).
(b) NTC: the worst-case error is +-4.6 K at 90 C and +-6.5 K at 110 C, dominated by the non-ratiometric 3V3
tolerance (+-3 %) plus the ADC (+-20 mV assumed). Fix: R73 = 4.7k gives 1.7x the slope in the 70-110 C window
(+-3.9 / +-4.9 K) while -10 C stays at 3.0 V. Keep a 5 K guard band in the derating thresholds.

**P11 - Low. Documentation and firmware.**
- README "~1,400 lm per channel" should be about 1,310 lm (WW) / 1,380 lm (CW) typical at 25 C, and about 1,230 lm
  WW at Tj 75 C.
- README "~13.8 W" is the LED power only; with ballasts it is 14.3 W, and about 15.4 W at the 24 V rail.
- Firmware rules for the TPS922053 are listed in topic 9: first pulse > 5 us, a falling edge before hybrid mode,
  re-enable after more than 57 ms off, 8-bit steps at the 12.5 % end (dither or fade slowly), and wait for
  VSENSE > 22 V before enabling the drivers.
- The UVP pin bias current is unspecified. With a 121 kOhm divider Thevenin, 1 uA would move the trip by 12 %.
  Verify with the P7 bench test.

**P12 - Info. SS34 reverse leakage when hot.**
A generic SS34 is specified at up to 20 mA leakage at 100 C / 40 V. At 24 V reverse for 72 % of the cycle, that can
add tens of mW, up to about 0.2 W worst case. It is harmless electrically, since it flows +24V -> LEDK and even helps
against ghost glow. If the main board runs hot, a lower-leakage 40-60 V Schottky (for example SS36 / B360-class
low-IR) costs nothing in footprint.

## Model assumptions that most affect the results

1. **TPS922053 control law** (t3/t4): peak-current command = V(COMP) - 0.5 V at 1 V/A, adaptive off-time = T x
   V(CSN)/V(VIN), CV mode as a second gm on COMP. This drives the RDAMP error (P3), the deep-PWM behaviour (P4) and
   the open-load overshoot margin (P7). The power-stage results (ripple, peak/RMS current, duty, losses, UVP levels)
   do not depend on it.
2. **LMR51610 internal compensation** (t6): calibrated so TI's recommended filter gives 73 kHz / 63 deg, with a
   0.25 A PFM peak and a COMP clamp at 0.45 V. The undershoot numbers (P9) scale with these.
3. **Vf distribution**: uniform over the full bin K for every LED. This is pessimistic for single-reel builds and
   sets the P2 numbers. The +-0.1 V tester tolerance case is shown only as an upper bound.
4. **Ceramic DC-bias derating**: Cout 2.2 uF -> 1.1 uF at 17 V; 3V3 output 32 -> 17 uF. LED ripple and the LMR loop
   depend on these.
5. **24 V rail**: 400 mV p-p skip-cycle ripple (sawtooth, 1-5 kHz), 0.5 % load regulation, and a 10 ms ramp at
   power-up. Not taken from the flyback sim.
6. **Low-current LED model** (ghost glow): 2.48 V at 1 mA, 119 mV/decade. The 100k bleed passes with a 2.2x
   resistance margin. Without the bleed the result (uA per string) is robust to this assumption.
7. **Thermal**: housing R_sa is unknown and swept; Rth sp-board is 5 K/W; heat fraction 70 % vs 41 %.
8. **ESP32-C6 ADC**: usable 0.1-2.9 V and +-20 mV calibrated error, from the brief / Espressif docs, not measured.

## Files

| File | Content |
|---|---|
| `common.py` | design values, datasheet constants, LED/NTC models, 24 V corners |
| `he_iv_digitized.csv` | DS216 Fig. 4c HE curve, digitized from the PDF figure pixels |
| `t1_led_mc.py` | topic 1 Monte Carlo and fault sharing |
| `t2_calc.py` | topics 2, 4 (off state), 5 (thresholds), 7, 8, 9 |
| `t3_buck.py` | TPS922053 switching model (topics 3, 4, 5) |
| `t4_pwm.py` | hybrid-PWM deep-dimming sweep |
| `t6_lmr.py` | LMR51610Y loop, load step, power-up |
| `plot_all.py`, `run_all.py` | plots and the full pipeline |
| `out/tables.md`, `out/t*.json`, `out/*_detail.json`, `out/*.npz`, `out/*_log.txt` | raw results |

## Not checked

EMI and conducted emissions from the drivers. The real IFD/soft-start behaviour of the TPS922053 (no vendor model).
Transient thermal. The ESP32-C6-MINI-1 pin-to-GPIO mapping (taken from the README's prior review: ADC on module
pins 5/6). The flyback itself (it is only a voltage source here).

## Rev B changes made after this report (re-run 2026-11-07, logs in `out/revB_rerun/`)

| Finding | Change in the design | Re-run result |
|---|---|---|
| FAIL: a shorted LED puts 362 mW into a 0.25 W ballast | Ballast 10 Ω 0.25 W → **15 Ω Panasonic ERJ-P08F15R0V (1206, 0.66 W anti-surge)**, same footprint | Shorted LED: 161 mA, **0.39 W in a 0.66 W part (59 %)**. Two shorts in one string: 1.14 W (still over; the resistor then opens that string, which is the safe direction) |
| WARN: string brightness spread 30 % (flux 1.33) | Same change (15 Ω) | Spread P99 23.8 %, flux ratio **1.26** (±5 °C gradient). 22 Ω would give 1.20 for +0.18 W more per channel |
| — headroom with the larger ballast | — | Worst cold case (−20 °C, Vf max + 0.1 V tester tolerance, VIN min): LEDK 4.51 V, **1.84 V margin** to CV mode, D = 0.83 (max 0.957): PASS |
| WARN: 3.3 V undershoot leaves 83 mV to the ESP32-C6 3.0 V minimum | R60 69.8k → **71.5k** (3.39 V set point); C60 4.7 µF → **10 µF 50 V 1206** | Deep-PFM 0.5 → 350 mA step: v_min **3.27 V** (270 mV margin); overshoot 3.49 V (< 3.6 V max); phase margin ≥ 53° in every case |
| WARN: 24 V sense saturates the ADC at the 33 V OVP trip | R76 12k → **9.1k** | 2.01 V at 24.1 V, 2.75 V at 33 V |
| WARN: NTC error ±4.6 K at 90 °C | R73 10k → **4.7k** | ±3.9 K at 90 °C, ±4.9 K at 110 °C (t2 table) |
| WARN: RDAMP, deep dimming, open-channel UVP margin, LED− shorted to GND, inductor Isat < ILIM | No hardware change | Bench checks + firmware rules in the main README |
