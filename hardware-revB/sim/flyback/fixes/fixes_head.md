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
