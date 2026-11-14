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
