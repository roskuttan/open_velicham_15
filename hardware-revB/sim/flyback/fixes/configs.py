"""Final candidate configurations for the fix study."""
import fe

PIN = fe.A["pout_full"] / 0.84          # 18.6 W input at full load
# L1 for both candidates: Wurth 7447709222 (WE-PD 1210, 2.2 mH, Isat 0.75 A, Irms 0.53 A, Rdc 3.75 ohm max)
L1 = dict(l1=2.2e-3, l1_isat=0.75, l1_klo=0.1, l1_rdc=3.0, l1_cpar=15e-12)
# (a) capacitor input + RF 10 ohm, C1 10 uF / 450 V, C2/C3 10 uF / 450 V
A = fe.base_cfg(topo="a", rf=10.0, c1=10e-6, c1_esr=3.0, c23=20e-6, c23_esr=1.5, r_bleed=2e6, r_uv=6.6e6, **L1)
# (b) valley fill: RF 10 ohm; CX1 100 -> 47 nF (its reactive current must stay < 5 % of the line-current peak for
#     the class C waveform rule); C1 = 100 nF X2 film at the bridge; L1 as above; Cbus = 2 x 0.22 uF 630 V X7R 1812
#     (~0.2 uF effective at 320 V); Ca = Cb = 22 uF / 250 V; Rch 150 ohm; Cs = 2 x 10 uF / 450 V via Ds (surge + line
#     peak hold) with a 2.2 Mohm bleed; line-UV 3 x 2.87 Mohm from Cs; X2 bleed 2 x 1 Mohm (CHV1206)
B = fe.base_cfg(topo="b", rf=10.0, c1=0.1e-6, c1_esr=0.05, cbus=0.2e-6, cbus_esr=0.01, ca=22e-6, ca_esr=2.0,
                cx1=47e-9, rch=150.0, cs=20e-6, cs_esr=1.5, rcs=2.2e6, r_bleed=2e6, r_uv=8.61e6, **L1)
