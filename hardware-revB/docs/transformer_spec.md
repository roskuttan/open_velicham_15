# T1 — flyback transformer specification (Open Vettam 15CCT rev B)

Give this sheet to the transformer winder. Everything except the wire is a catalogue part, so
samples need no custom tooling.

## Application

| Item | Value |
|---|---|
| Controller | Power Integrations TNY290K (TinySwitch-4, 132 kHz, I_LIM 750 mA typ / 802 mA max) |
| Input | 140–265 VAC (DC bus 180–375 V) |
| Output | 24.1 V / 0.8 A continuous (19 W), isolated, SELV |
| Bias | ~11.5 V / 5 mA (feeds BP/M and the OVP Zener) |
| Reflected voltage | 123.5 V (Np/Ns = 5.0) |
| Peak flux | 0.23 T at I_LIM(max) |
| Max height | 10.0 mm above the PCB |

## Parts

| Part | Catalogue number | Notes |
|---|---|---|
| Core set | Ferroxcube EFD20/10/7, 3F3: one gapped half **EFD20-3F3-A100** + one ungapped half **EFD20-3F3** | A_L = 100 nH ±3 %. Any EFD20 PC40 / N87 / DMR95 set gapped to A_L 100 nH is acceptable. |
| Coil former | Ferroxcube **CPH-EFD20-1S-10P** | Horizontal, 10 pins, 3.75 mm pitch, 17.5 mm between rows, 9.5 mm max height. |
| Core fixing | **No metal clip.** 2 wraps of polyester tape around the core + varnish dip / glue | The ferrite core is treated as **primary potential** (primary is enamel-only). |
| Primary wire | 0.25 mm grade-2 enamelled copper (AWG 30) | |
| Secondary wire | **Triple-insulated wire (TIW)** 0.45 mm conductor, IEC 62368 / 60950 approved (e.g. Furukawa TEX-E, Totoku TIW-M) | TIW provides the reinforced insulation, so no margin tape is needed. |
| Bias wire | 0.20 mm grade-2 enamelled copper | |
| Tape | Polyester (Mylar) 25 µm, 13.5 mm wide | |

## Pinout (top view, pin 1 = index mark)

```
 primary row (mains side)          secondary row (SELV side)
  pin 1  B+ (P2 finish)              pin 10  S start  -> rectifier anode
  pin 2  P1/P2 junction (no PCB net) pin 9   NC
  pin 3  DRAIN (P1 start)  *         pin 8   NC
  pin 4  BIAS start        *         pin 7   NC
  pin 5  BIAS finish (primary GND)   pin 6   S finish -> output return
                                      * = dot (start), all windings wound in the same direction
```

## Winding order (from the bobbin outwards, all in the same direction)

| # | Winding | Start → finish | Turns | Wire | Layers |
|---|---|---|---|---|---|
| 1 | Primary half 1 | pin 3 → pin 2 | 45 | 0.25 mm | 1 (tight, full width) |
| – | Tape | | | 1 layer | |
| 2 | **Shield (EMI)** | start pin 1 (B+), finish **cut and taped, not connected** | ~40 (one full layer) | 0.20 mm | 1, spread over the full width |
| – | Tape | | | 1 layer | |
| 3 | Secondary | pin 10 → pin 6 | 18 | TIW 0.45 mm | 1 (spread evenly over the full width) |
| – | Tape | | | 1 layer | |
| 4 | Primary half 2 | pin 2 → pin 1 (B+) | 45 | 0.25 mm | 1 |
| – | Tape | | | 1 layer | |
| 5 | Bias | pin 4 → pin 5 | 9 | 0.20 mm | spread across the full width |
| – | Outer tape | | | 2 layers | |

Splitting the primary around the secondary keeps leakage inductance low. That matters because
leakage energy ends up in the clamp. The **shield** (winding 2) sits between the noisy drain end of the primary
and the secondary. It is tied only to B+, an AC-quiet point, and intercepts the capacitive displacement current that
would otherwise flow into the secondary, the LED board and the heatsink as common-mode noise. This is the Power
Integrations "E-Shield" method that lets their TNY290 reference designs pass EN55022 Class B without a common-mode
choke. P2 finishes at B+, so the quiet end faces the secondary. The bias winding sits outermost.

## Insulation details (reinforced, IEC 62368-1)

- Secondary = triple-insulated wire, so winding-to-winding insulation is reinforced by the wire itself.
- The **core counts as primary**. Keep ≥ 6.4 mm creepage and ≥ 4 mm clearance from the core to the secondary pins
  (6–10) and their TIW leads: tape the core ends, sleeve the TIW leads where they pass the core, and do not use a metal clamp.
- PCB pin holes are 1.1 mm (pins 0.7 mm). Confirm pin 1 is at the index mark, top view, so pins 1–5 are the mains row.

## Acceptance tests (every sample)

| Test | Condition | Limit |
|---|---|---|
| Primary inductance | pins 1–3, 100 kHz, 0.1 V, all others open | **810 µH ±5 %** |
| Leakage inductance | pins 1–3, pins 6+10 shorted, pins 4+5 shorted | **≤ 10 µH** (clamp loss scales with it) |
| Turns ratio | 1–3 : 10–6 : 4–5 | 90 : 18 : 9 (±1 %) |
| Hi-pot | pins 1–5 **plus core** to pins 6–10 | 4000 VAC, 60 s, < 1 mA |
| Insulation resistance | 500 VDC primary to secondary | > 100 MΩ |
| Height | seated on the PCB | ≤ 10.0 mm |

## Design check (for the record)

- Lp = N²·A_L = 90² × 100 nH = 810 µH.
- B_peak = Lp·I_pk / (Np·Ae) = 810 µH × 0.802 A / (90 × 31 mm²) = 0.23 T, below 3F3 B_sat of about 0.33 T at 100 °C.
- Worst-case power capability at the lowest I_LIM, frequency and Lp, in DCM: 0.5 × 770 µH × 0.698² × 124 kHz × 0.85 = 19.8 W output. The light needs about 15.5 W (two channels at 426 mA plus the ESP32).
- Window: 45 T × 0.284 mm = 12.8 mm per primary layer, and 18 × 0.65 mm = 11.7 mm for the secondary. Both fit the 13.5 mm winding width. Build-up with the shield is about 2.4 mm, inside the ~2.7 mm window.
- Secondary diode reverse voltage = 375 / 5 + 24 = 99 V plus ringing, so a 200 V Schottky (MBRS3200) is used.
- Drain voltage = 375 V (bus) + ~200 V (SMBJ170A clamp at leakage current) + ringing ≈ 595 V, which is 82 % of the 725 V BV_DSS.
