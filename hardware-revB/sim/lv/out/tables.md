
### 1 LED sharing

| quantity | value | limit | status | note |
|---|---|---|---|---|
| Nominal string current (426 mA / 7) | 60.79 mA |  |  | string+ballast voltage 16.82 V |
| MC binK_25C_R10: max string I (of 5000 x 7) | 72.51 mA | 480 | PASS | P99.9 71.2 mA; LED abs max DC 480 mA |
| MC binK_25C_R10: (Imax-Imin)/Imean P99 | 26.34 % | 20 | WARN | mean 15.2 %, max 32.8 %; flux max/min P99 1.296 |
| MC binK_lin5C_R10: max string I (of 5000 x 7) | 74.16 mA | 480 | PASS | P99.9 72.8 mA; LED abs max DC 480 mA |
| MC binK_lin5C_R10: (Imax-Imin)/Imean P99 | 29.34 % | 20 | WARN | mean 16.6 %, max 37.7 %; flux max/min P99 1.333 |
| MC binK_str5C_R10: max string I (of 5000 x 7) | 74.99 mA | 480 | PASS | P99.9 72.8 mA; LED abs max DC 480 mA |
| MC binK_str5C_R10: (Imax-Imin)/Imean P99 | 29.59 % | 20 | WARN | mean 17.0 %, max 40.4 %; flux max/min P99 1.332 |
| MC binK+tol_str5C_R10: max string I (of 5000 x 7) | 106.6 mA | 480 | PASS | P99.9 93.9 mA; LED abs max DC 480 mA |
| MC binK+tol_str5C_R10: (Imax-Imin)/Imean P99 | 80.48 % | 20 | WARN | mean 46.6 %, max 107.6 %; flux max/min P99 2.304 |
| No ballast binK_25C_R0: max string I | 84.47 mA | 480 | info | (Imax-Imin)/Imean P99 50.8 %, flux max/min P99 1.655 |
| No ballast binK_str5C_R0: max string I | 89.85 mA | 480 | info | (Imax-Imin)/Imean P99 57.6 %, flux max/min P99 1.775 |
| No ballast binK+tol_str5C_R0: max string I | 142.5 mA | 480 | info | (Imax-Imin)/Imean P99 148.7 %, flux max/min P99 5.509 |
| Corner R10_bin: hot low-Vf string vs 6 cold high-Vf | 92.32 mA | 480 | PASS | others 55.5 mA, ratio 1.66 |
| Corner R10_bin+tol: hot low-Vf string vs 6 cold high-Vf | 146.5 mA | 480 | PASS | others 46.5 mA, ratio 3.15 |
| Corner R0_bin: hot low-Vf string vs 6 cold high-Vf | 125.1 mA | 480 | PASS | others 50.1 mA, ratio 2.50 |
| Corner R0_bin+tol: hot low-Vf string vs 6 cold high-Vf | 243.8 mA | 480 | PASS | others 30.3 mA, ratio 8.05 |
| Corner R22_bin: hot low-Vf string vs 6 cold high-Vf | 80.79 mA | 480 | PASS | others 57.5 mA, ratio 1.41 |
| Corner R22_bin+tol: hot low-Vf string vs 6 cold high-Vf | 113.7 mA | 480 | PASS | others 52.0 mA, ratio 2.19 |
| FIX check: 22R ballast, binK_str5C: (Imax-Imin)/Imean P99 | 18.88 % | 20 | info | max string 69.3 mA, flux max/min P99 1.202 |
| 1 LED shorted: that string's current (10R ballast) | 190.2 mA | 480 | PASS | healthy strings 39.2 mA; not detected by UVP |
| 1 LED shorted: 10R 1206 ballast dissipation | 361.9 mW | 250 | FAIL | single-fault overstress, 1206 rated 0.25 W |
| 2 LEDs shorted in one string: ballast dissipation | 1149 mW | 250 | FAIL | string 339 mA; others 14.4 mA |
| FIX check: 1 LED shorted with 22R ballast | 137.6 mA | 480 | info | ballast 417 mW -> needs a >= 0.5 W part |
| 1 LED shorted, NO ballast | 354.7 mA | 480 | info | others 11.8 mA (what the ballast buys) |
| 1 string open: remaining 6 strings | 70.92 mA | 480 | PASS | not detectable by UVP (V changes 0.21 V) |
| Whole string shorted (hub->ballast bridge) | 425.5 mA |  | FAIL | ballast 1.81 W in a 1206; other strings 0.00 mA (dark); channel V 4.26 V, not detected |

### 2 Headroom

| quantity | value | limit | status | note |
|---|---|---|---|---|
| LEDK (=VIN - string) | nominal: typ Vf, 25 C, 24.10 V | 7.228 V | 2.668 | PASS | string 16.82 V @ 60.8 mA/LED; margin to CV-mode 4.56 V; D=0.723 (Dmax 0.957), ton 1808 ns, toff 647 ns |
| LEDK (=VIN - string) | cold 0 C, Vf max bin, VIN min | 5.655 V | 2.668 | PASS | string 17.42 V @ 60.8 mA/LED; margin to CV-mode 2.99 V; D=0.779 (Dmax 0.957), ton 1948 ns, toff 516 ns |
| LEDK (=VIN - string) | cold -20 C, Vf max bin, VIN min | 5.415 V | 2.668 | PASS | string 17.66 V @ 60.8 mA/LED; margin to CV-mode 2.75 V; D=0.789 (Dmax 0.957), ton 1973 ns, toff 492 ns |
| LEDK (=VIN - string) | cold -20 C, Vf max bin +0.1 V tester tol, VIN min | 4.815 V | 2.668 | PASS | string 18.26 V @ 60.8 mA/LED; margin to CV-mode 2.15 V; D=0.815 (Dmax 0.957), ton 2037 ns, toff 432 ns |
| LEDK (=VIN - string) | hot Tj 100 C, Vf min bin, VIN max | 9.248 V | 2.668 | PASS | string 15.62 V @ 60.8 mA/LED; margin to CV-mode 6.58 V; D=0.652 (Dmax 0.957), ton 1630 ns, toff 813 ns |
| Max string+ballast voltage before UVP CV-mode limits current (VIN inst. min 23.13 V) | 20.41 V |  | info | = 3.301 V per LED at 61 mA incl. ballast |
| 24 V rail DC limits (TL431B + 1 % divider) | 23.50..24.72 V |  | info | instantaneous incl. 400 mV p-p ripple, 0.5 % load reg, 50 mV drop: 23.13..24.92 V |
| Channel current set point (Vref 194-206 mV, Rs 1 %) | 409 / 426 / 443 mA |  | info | README 426 mA OK; 12.5 % floor 48.5..58.1 mA |
| Inductor ripple at 100 % / at 12.5 % analog | 125 / 139 mA p-p |  | info | CCM/DCM boundary at ~69 mA avg (~16 % level): analog dimming below ~15 % runs in DCM |
| On-time at 12.5 % analog (DCM, fixed 400 kHz) | 1410 ns | 100 | PASS | Ipk 122 mA |
| Shortest PWM pulse in hybrid PWM region | 150 ns |  | info | at 20 kHz: 0.3 % of the 12.5 % level -> 1/2700 of full scale (ideal) |

### 3 Buck (SPICE)

| quantity | value | limit | status | note |
|---|---|---|---|---|
| LED channel current, nominal | 417.5 mA | 425.5 | PASS | Vcs 196.2 mV, f 385 kHz, D 0.712 |
| LED current at cold/max-Vf/VIN-min corner | 417.6 mA | 425.5 | PASS | D 0.802, V(UVP) min 2.75 V |
| Inductor peak current (worst steady state: hot, VIN max, L -20 %) | 510.2 mA | 950 | PASS | ripple 187 mA p-p; Isat 0.95 A (-30 % L). Nominal ripple 130 mA p-p |
| Inductor RMS current | 420.7 mA | 800 | PASS | Irms rating 0.80 A (40 K) |
| Inductor Isat vs IC cycle-by-cycle limit | 950 mA | 2600 | WARN | ILIM 2.6-3.6 A >> Isat 0.95 A: in a fault/transient the 100 uH saturates before the IC limits |
| LED ripple current (fsw), Cout 1.1 uF effective | 13.12 mA p-p | 42.55 | PASS | 3.1 % of DC; with 2.2 uF (no derating) 6.6 mA p-p |
| LED current modulation from 24 V ripple (400mVpp_5kHz) | 1.804 mA p-p | 21.28 | PASS | cycle-averaged LED current; Cout sits across the LEDs so VIN ripple moves LEDK, not the LEDs |
| LED current modulation from 24 V ripple (400mVpp_1kHz) | 1.218 mA p-p | 21.28 | PASS | cycle-averaged LED current; Cout sits across the LEDs so VIN ripple moves LEDK, not the LEDs |
| SS34 dissipation (conduction, sim) | 54.88 mW | 1000 | PASS | avg diode current 119 mA; + reverse leakage at 24 V hot (generic SS34 up to 20 mA at 100 C/40 V) could add tens of mW |
| IC FET conduction loss (sim, Rdson 150 mOhm typ) | 21.1 mW |  | info | total IC loss incl. Iq/switching in topic 8 (~0.21 W, Tj = Ta + 10 K) |

### 4 Dimming/off

| quantity | value | limit | status | note |
|---|---|---|---|---|
| Off-state per-string LED current, bleed 100k, leak 15 uA | 5.93e-08 nA | 10 | PASS | string 5.44 V = 0.91 V/LED (low-current LED model 119 mV/dec, 2.48 V @ 1 mA) |
| Off-state per-string LED current, bleed 100k, leak 15 uA + SW 10 uA | 8.635e-07 nA | 10 | PASS | string 6.27 V = 1.04 V/LED (low-current LED model 119 mV/dec, 2.48 V @ 1 mA) |
| Off-state per-string LED current, no bleed, leak 15 uA | 5483 nA | 10 | info | string 13.27 V = 2.21 V/LED (low-current LED model 119 mV/dec, 2.48 V @ 1 mA) |
| Off-state per-string LED current, no bleed, leak 0 (UVP divider only) | 3384 nA | 10 | info | string 13.12 V = 2.19 V/LED (low-current LED model 119 mV/dec, 2.48 V @ 1 mA) |
| Largest bleed keeping off-state < 10 nA/string (25 uA leakage) | 216 kOhm | 100 | PASS | string 11.31 V at 10 nA; margin 2.2x on the 100k bleed |
| LED current lost to bleed - UVP divider at 100 % / 12.5 % | 0.036 / 0.26 % |  | PASS | 168 uA bleed, 15 uA UVP divider |
| Deep-PWM floor: charge per 150 ns pulse vs bleed loss (20 kHz) | 160 uA vs 109 uA  |  | WARN | at the 150 ns minimum pulse the bleed eats ~68 % of the average current: bottom ~0.05 % of the range is non-linear/dark |
| 12.5 % analog level: LED current (SPICE) | 48.1 mA | 53.2 | WARN | DCM, IL pk 116 mA, LED ripple 5.2 mA p-p, f 405 kHz (RDAMP error included with assumed COMP offset) |
| Hybrid PWM (ideal COMP hold, bleed100k), internal duty 0.3 % = 0.037 % of full: LED avg / ideal | 0  | 1 | WARN | LED 0.000 mA vs 0.159 mA ideal; inductor delivers 0.107 mA, bleed-divider take 0.115 mA |
| Hybrid PWM (ideal COMP hold, bleed100k), internal duty 1.0 % = 0.125 % of full: LED avg / ideal | 0.3835  | 1 | WARN | LED 0.203 mA vs 0.531 mA ideal; inductor delivers 0.321 mA, bleed-divider take 0.118 mA |
| Hybrid PWM (ideal COMP hold, bleed100k), internal duty 3.0 % = 0.375 % of full: LED avg / ideal | 1.523  | 1 | WARN | LED 2.424 mA vs 1.592 mA ideal; inductor delivers 2.549 mA, bleed-divider take 0.124 mA |
| Hybrid PWM (ideal COMP hold, bleed100k), internal duty 10.0 % = 1.250 % of full: LED avg / ideal | 0.95  | 1 | PASS | LED 5.041 mA vs 5.306 mA ideal; inductor delivers 5.168 mA, bleed-divider take 0.127 mA |
| Hybrid PWM (ideal COMP hold, bleed100k), internal duty 30.0 % = 3.750 % of full: LED avg / ideal | 0.9791  | 1 | PASS | LED 15.586 mA vs 15.918 mA ideal; inductor delivers 15.716 mA, bleed-divider take 0.130 mA |
| Hybrid PWM (ideal COMP hold, nobleed), internal duty 0.3 % = 0.037 % of full: LED avg / ideal | 0.6367  | 1 | WARN | LED 0.101 mA vs 0.159 mA ideal; inductor delivers 0.080 mA, bleed-divider take -0.021 mA |
| Hybrid PWM (ideal COMP hold, nobleed), internal duty 1.0 % = 0.125 % of full: LED avg / ideal | 0.6993  | 1 | WARN | LED 0.371 mA vs 0.531 mA ideal; inductor delivers 0.350 mA, bleed-divider take -0.021 mA |
| Hybrid PWM (ideal COMP hold, nobleed), internal duty 3.0 % = 0.375 % of full: LED avg / ideal | 1.615  | 1 | WARN | LED 2.570 mA vs 1.592 mA ideal; inductor delivers 2.551 mA, bleed-divider take -0.020 mA |
| Hybrid PWM with RDAMP 1M draining a held COMP (pessimistic emulation), internal duty 1 % | 0.1073  | 1 | WARN | inductor delivers 0.06 mA vs 0.53 mA ideal: COMP droop tau = 1 nF x 1 MOhm = 1 ms |
| Hybrid PWM with RDAMP 1M draining a held COMP (pessimistic emulation), internal duty 10 % | 0.1927  | 1 | WARN | inductor delivers 1.02 mA vs 5.32 mA ideal: COMP droop tau = 1 nF x 1 MOhm = 1 ms |
| Hybrid PWM with RDAMP 1M draining a held COMP (pessimistic emulation), internal duty 30 % | 0.6997  | 1 | WARN | inductor delivers 11.17 mA vs 15.96 mA ideal: COMP droop tau = 1 nF x 1 MOhm = 1 ms |
| Static current error from RDAMP 1M (emulation, COMP offset 0.5 V assumed): 100 % / 12.5 % | -1.9 / -9.3 % |  | WARN | gm 265 uA/V x 1 MOhm = 48 dB DC gain; error = V(COMP)/(gm*RDAMP); without RDAMP the 12.5 % level is 53.1 mA |

### 5 UVP/fault

| quantity | value | limit | status | note |
|---|---|---|---|---|
| LEDK at CV mode starts (VUVP<1.4 V) | 2.541 V |  | info | string voltage (+24V->LEDK) at 24.10 V: 21.56 V; with +-1 % R and +-5 % threshold: 2.39..2.69 V LEDK |
| LEDK at Fault/stop (VUVP<1.0 V) | 1.815 V |  | info | string voltage (+24V->LEDK) at 24.10 V: 22.29 V; with +-1 % R and +-5 % threshold: 1.71..1.92 V LEDK |
| LEDK at Recover (VUVP>1.05 V) | 1.906 V |  | info | string voltage (+24V->LEDK) at 24.10 V: 22.20 V; with +-1 % R and +-5 % threshold: 1.79..2.02 V LEDK |
| UVP Thevenin resistance / shift per 1 uA pin current | 121 k / 121 mV  |  | WARN | UVP pin current not in the datasheet; 1 uA would move the 1.0 V threshold by 12 % |
| V(UVP) | normal, 25 C | 3.983 V | 1.4 | info | string 16.82 V, LEDK 7.23 V;  |
| V(UVP) | 1 string open (6 left) | 3.869 V | 1.4 | info | string 17.03 V, LEDK 7.02 V; no fault expected |
| V(UVP) | 1 LED shorted | 4.239 V | 1.4 | info | string 16.36 V, LEDK 7.69 V; no fault expected |
| V(UVP) | 1 whole string shorted | 10.91 V | 1.4 | info | string 4.26 V, LEDK 19.80 V; VIN-VCSN = 4.46 V > 0.75 V -> not detected |
| V(UVP) | all 7 strings open / W2 wire off | 0.9101 V | 1.4 | info | string 22.40 V, LEDK 1.65 V; CV->fault, see t5 SPICE |
| V(UVP) | channel shorted (W1-W2) | 13.25 V | 1.4 | info | string 0.00 V, LEDK 24.05 V; VIN-VCSN < 0.75 V -> detected (keeps min-on switching) |
| Min V(UVP) normal op: cold -20 C, Vf max+tol, VIN inst. min | 2.653 V | 1.47 | PASS | margin 1.18 V to CV start |
| Min V(UVP) at 12.5 % / PWM off-phase (cold) | 3.421 V | 1.4 | PASS | PWM off: Cout discharges -> LEDK rises -> moves away from the trip |
| W2/W3 (LED-) shorted to GND: string current (not limited by driver) | 466.8 mA | 480 | WARN | detected (VUVP=0) but the driver cannot stop it: 7 x 467 mA = 3.3 A from the 0.8 A flyback, ballast 2.2 W each -> flyback overload/hiccup |
| Start-up from off: LED current overshoot / min V(UVP) | 425 mA / 4.08 V  | 480 mA*7 / 1.4 V | PASS | settles to 95 % in 61 us (no soft-start modelled) |
| Open channel (LED board disconnected): fault detected? | yes  | yes | PASS | V(UVP) min 0.84 V, after 14 us; Cout peak 22.6 V; IL peak 482 mA |

### 6 LMR51610

| quantity | value | limit | status | note |
|---|---|---|---|---|
| 3V3 set point nominal / min / max (Vref 0.788-0.812, 1 % R) | 3.327 / 3.228 / 3.428 V | 3.0..3.6 | PASS | PFM adds up to +2.5 % at no load (DS 6.6): max 3.514 V |
| Load step 5 -> 350 mA / 1 us: undershoot (SPICE, assumed comp) | 89.87 mV |  | info | Cout 17 uF eff; from 0.5 mA deep PFM 143 mV; 32 uF (no derating) 109 mV; TI-ref filter 121 mV; IL peak 0.58 A |
| Worst-case minimum 3V3 during TX step (low set point - undershoot - ripple/2) | 3.083 V | 3 | WARN | worst case design_deepPFM; margin 83 mV to the ESP32-C6 3.0 V minimum |
| Load release 350 -> 5 mA overshoot | 99.53 mV |  | PASS | peak 3.426 V (< 3.6 V) |
| Output ripple at 350 mA / at 5 mA (PFM-like bursts) | 3.0 / 17.0 mV p-p | 30 | PASS | ESR 5 mOhm, no ESL; PFM peak current assumed 0.25 A |
| Loop: design 10uH/17uF eff @350mA | fc 32 kHz, PM 63 deg  | PM > 45 | PASS | averaged PCM model, compensation calibrated to TI Table 8-1 |
| Loop: design 10uH/32uF (no derating) @10mA | fc 19 kHz, PM 53 deg  | PM > 45 | PASS | averaged PCM model, compensation calibrated to TI Table 8-1 |
| Loop: TI ref 8.2uH/7uF eff @350mA | fc 73 kHz, PM 63 deg  | PM > 45 | PASS | averaged PCM model, compensation calibrated to TI Table 8-1 |
| On-time at 24 V (min-on 80 ns typ) | 125.5 ns | 80 | PASS | at fsw max 1.265 MHz: 109 ns; at the 33 V OVP: 92 ns -> frequency foldback (ok) |
| Inductor ripple / peak at 350 mA | 261 / 480 mA | 1500 | PASS | SWPA4030S100MT Isat ~1.5 A (distributor data); HS current limit 1.25-1.95 A can exceed Isat in a short (minor) |
| ESP32 EN rises after 3V3 is valid (10k/1uF) | 12.72 ms | 0.05 | PASS | 3V3 > 3.0 V at 3.66 ms, EN > 0.75*VDD at 16.38 ms (24 V ramp 10 ms assumed) |
| Input cap 4.7 uF 50 V 1206 at 24 V (TI: >= 2.2 uF effective) | 1.8 uF eff | 2.2 | WARN | X7R 1206 50 V loses ~60 % at 24 V; OK only because C12/C13/C20/C40 (10 uF) share the +24V plane nearby |

### 7 ADC

| quantity | value | limit | status | note |
|---|---|---|---|---|
| NTC R73=10.0k: V, slope, worst error at 25 C | 1.663 V, -31.1 mV/K, +-2.8 K  | 0.1-2.9 V | PASS | 0.03 K/LSB (12 bit, 0.81 mV) |
| NTC R73=10.0k: V, slope, worst error at 70 C | 0.606 V, -14.6 mV/K, +-3.5 K  |  | WARN | 0.06 K/LSB (12 bit, 0.81 mV) |
| NTC R73=10.0k: V, slope, worst error at 90 C | 0.374 V, -8.9 mV/K, +-4.6 K  |  | WARN | 0.09 K/LSB (12 bit, 0.81 mV) |
| NTC R73=10.0k: V, slope, worst error at 110 C | 0.234 V, -5.3 mV/K, +-6.5 K  |  | WARN | 0.15 K/LSB (12 bit, 0.81 mV) |
| NTC R73=10.0k: V, slope, worst error at 120 C | 0.187 V, -4.3 mV/K, +-7.4 K  |  | WARN | 0.19 K/LSB (12 bit, 0.81 mV) |
| NTC R73=10.0k: V range -10..120 C | 0.187..2.693 V | 0.1..2.9 | PASS |  |
| NTC R73=4.7k: V, slope, worst error at 25 C | 2.263 V, -27.0 mV/K, +-3.8 K  | 0.1-2.9 V | info | 0.03 K/LSB (12 bit, 0.81 mV) |
| NTC R73=4.7k: V, slope, worst error at 70 C | 1.070 V, -21.4 mV/K, +-3.4 K  |  | info | 0.04 K/LSB (12 bit, 0.81 mV) |
| NTC R73=4.7k: V, slope, worst error at 90 C | 0.707 V, -15.0 mV/K, +-3.9 K  |  | info | 0.05 K/LSB (12 bit, 0.81 mV) |
| NTC R73=4.7k: V, slope, worst error at 110 C | 0.462 V, -9.7 mV/K, +-4.9 K  |  | info | 0.08 K/LSB (12 bit, 0.81 mV) |
| NTC R73=4.7k: V, slope, worst error at 120 C | 0.374 V, -8.0 mV/K, +-5.3 K  |  | info | 0.10 K/LSB (12 bit, 0.81 mV) |
| NTC R73=4.7k: V range -10..120 C | 0.374..2.995 V | 0.1..2.9 | WARN |  |
| NTC R73=3.3k: V, slope, worst error at 25 C | 2.501 V, -23.2 mV/K, +-4.6 K  | 0.1-2.9 V | info | 0.03 K/LSB (12 bit, 0.81 mV) |
| NTC R73=3.3k: V, slope, worst error at 70 C | 1.341 V, -23.6 mV/K, +-3.5 K  |  | info | 0.03 K/LSB (12 bit, 0.81 mV) |
| NTC R73=3.3k: V, slope, worst error at 90 C | 0.923 V, -17.9 mV/K, +-3.8 K  |  | info | 0.04 K/LSB (12 bit, 0.81 mV) |
| NTC R73=3.3k: V, slope, worst error at 110 C | 0.621 V, -12.4 mV/K, +-4.5 K  |  | info | 0.07 K/LSB (12 bit, 0.81 mV) |
| NTC R73=3.3k: V, slope, worst error at 120 C | 0.509 V, -10.4 mV/K, +-4.8 K  |  | info | 0.08 K/LSB (12 bit, 0.81 mV) |
| NTC R73=3.3k: V range -10..120 C | 0.509..3.087 V | 0.1..2.9 | WARN |  |
| NTC filter time constant at 25 C | 0.6 ms |  | PASS | charge-sharing error with ~10 pF S/H: 160 uV |
| NTC filter time constant at 100 C | 0.1888 ms |  | PASS | charge-sharing error with ~10 pF S/H: 160 uV |
| VSENSE at nominal 24.10 V | 2.582 V | 2.9 | PASS | code 3204 |
| VSENSE at TL431 DC min | 2.517 V | 2.9 | PASS | code 3124 |
| VSENSE at TL431 DC max | 2.649 V | 2.9 | PASS | code 3287 |
| VSENSE at OVP trip 33 V | 3.536 V | 2.9 | WARN | ADC saturates above 27.07 V input; pin is 0.31 V above a 3.23 V rail (abs max VDD+0.3 V class) |
| VSENSE filter tau (10.7k x 100 nF) | 1.071 ms |  | PASS | averages skip-cycle ripple |
| FIX check R76=9.1k: 24.1 V / 33 V | 2.010 / 2.753 V | 2.9 | info |  |

### 8 Thermal

| quantity | value | limit | status | note |
|---|---|---|---|---|
| LED electrical power per channel (Tj 25 / 75 C) | 6.90 / 6.71 W |  | info | + ballast 0.26 W/ch; both channels LED+ballast 14.32 W (README ~13.8 W = LEDs only at 25 C) |
| Heat into LED MCPCB (both channels full) | 9.9 W (70% (brief)) / 6.0 W (DS-derived 41%)  |  | info | WPE at 65 mA/25 C = efficacy/LER(295-300 lm/W, ASSUMPTION) = 0.64/0.66 |
| LED Tj, housing R_sa=2 K/W, T_amb 40 C, 70 % heat | 64.5 C | 125 | PASS | board 63 C (Tcase max 105 C) |
| LED Tj, housing R_sa=3 K/W, T_amb 40 C, 70 % heat | 75.91 C | 125 | PASS | board 74 C (Tcase max 105 C) |
| LED Tj, housing R_sa=4 K/W, T_amb 40 C, 70 % heat | 87.32 C | 125 | PASS | board 86 C (Tcase max 105 C) |
| LED Tj, housing R_sa=6 K/W, T_amb 40 C, 70 % heat | 110.1 C | 125 | WARN | board 108 C (Tcase max 105 C) |
| LED die rise above board per LED (70 % heat) | 1.677 K |  | info | Rth j-sp 10 K/W + 5 K/W through MCPCB (ASSUMPTION) |
| Ballast 10R dissipation (nominal / worst MC string 75 mA) | 37 / 56 mW | 250 | PASS | 1206 0.25 W |
| Sense 0.47R dissipation (typ / max set point) | 85.7 / 91.8 mW | 206 | PASS | limit = 0.25 W derated to 85 C board (thick film, 70 C knee) |
| Inductor copper loss (DCR max 0.563R) | 102.7 mW |  | PASS | rise ~15 K (Irms 0.80 A = 40 K at DCR typ) |
| TPS922053 Tj at board ambient 60 C | 70.03 C | 110 | PASS | P=212 mW (Iq 111, cond 31, sw 41, cap 29) x 47.4 K/W; foldback starts 110 C (40.2k) |
| TPS922053 Tj at board ambient 85 C | 95.03 C | 110 | PASS | P=212 mW (Iq 111, cond 31, sw 41, cap 29) x 47.4 K/W; foldback starts 110 C (40.2k) |
| 24 V rail load: both channels full + MCU avg / + Wi-Fi TX peak | 15.4 / 16.7 W | 19.2 | PASS | flyback rating 24 V x 0.8 A |

### 9 Other

| quantity | value | limit | status | note |
|---|---|---|---|---|
| Flux per channel at 61 mA: WW / CW (typ, Tj 25 C) / WW at Tj 75 C | 1313 / 1376 / 1231 lm | 1400 | WARN | README claims ~1,400 lm per channel at 25 C; min-flux parts: 1235 lm WW |
