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
