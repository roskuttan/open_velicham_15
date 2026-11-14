"""Open Vettam 15CCT rev B - main board: single source of truth for the circuit.

Blocks
  1. Mains input + EMI: SMD fuse, MOV, X2 + bleed, 10R fusible resistor, discrete bridge, film C1 - L1,
     valley-fill PFC (C2/C3, D12-D14, R15) and surge capacitor Cs (D15, C18/C19).
  2. Isolated flyback 24 V / 0.8 A: TinySwitch-4 TNY290K, EFD20 transformer (Ferroxcube
     CPH-EFD20 former, 3F3 AL=100 nH: Np 90 / Ns 18 / Nb 9), RCD-Zener clamp, bias winding with
     latching OVP (Zener -> BP/M), line UV (8.6 MOhm from the line peak), PC817 + TL431 feedback, 2 x Y2 in series.
  3. Two TPS922053 buck LED drivers, 426 mA each (0.47R), hybrid dimming (ADIM/HD = GND),
     UVP open-LED detection, FAULT -> MCU, bleed resistor against ghost glow.
  4. LMR51610Y 3.3 V buck, ESP32-C6-MINI-1U-N4 (Matter over Thread), NTC + 24 V sense on ADC.
Net names: P_* = primary (mains side, hazardous), everything else is SELV secondary.
"""

R0603 = "Resistor_SMD:R_0603_1608Metric"
R1206 = "Resistor_SMD:R_1206_3216Metric"
R2010 = "Resistor_SMD:R_2010_5025Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
C1210 = "Capacitor_SMD:C_1210_3225Metric"
C2220 = "Capacitor_SMD:C_2220_5750Metric"
OV = "OpenVettamB:"
TP = "TestPoint:TestPoint_Pad_D1.5mm"

PARTS = []


def part(ref, lib, value, fp, pins, mpn="", desc="", block="", dnp=False, lcsc=""):
    PARTS.append(dict(ref=ref, lib=lib, value=value, fp=fp, pins=pins, mpn=mpn, desc=desc,
                      block=block, dnp=dnp, lcsc=lcsc))


def R(ref, value, a, b, desc="", fp=R0603, mpn="", block="", dnp=False):
    size = fp.split(":")[1].split("_")[1]
    part(ref, "Device:R", value, fp, {"1": a, "2": b}, mpn or "%s %s 1%%" % (size, value), desc, block, dnp)


def C(ref, value, a, b, desc="", fp=C0603, mpn="", block="", dnp=False):
    size = fp.split(":")[1].split("_")[1]
    part(ref, "Device:C", value, fp, {"1": a, "2": b}, mpn or "MLCC %s %s" % (size, value), desc, block, dnp)


# ===================================================================== 1. mains input
# Verified in sim/flyback/fixes (RESULTS_FIXES.md): 1 kV L-N surge, IEC 61000-3-2 Class C (valley fill),
# power-on inrush on the reference impedance, DM EMI, full power at 180 VAC.
B = "mains"
AX = OV + "R_Axial_L12.5mm_D6.0mm_P15.24mm_Horizontal"
part("J1", "Connector:Screw_Terminal_01x02", "AC 230V",
     "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
     {"1": "P_ACL", "2": "P_ACN"}, "KF128-5.08-2P (300 V 10 A) / Phoenix MKDS 1,5/2-5,08",
     "Mains in: 1 = L (fused), 2 = N", B)
part("F1", "Device:Fuse", "T2A 250V", OV + "Fuse_Schurter_UMT250", {"1": "P_ACL", "2": "P_ACLF"},
     "Schurter UMT 250 3403.0169.11 (2 A time-lag, 250 VAC, 200 A breaking)",
     "Mains fuse: high breaking capacity with the MOV after it; I2t 7.3 A2s vs 0.10 A2s power-on", B)
part("RV1", "Device:Varistor", "275VAC", OV + "Varistor_SMD_4032", {"1": "P_ACLF", "2": "P_ACN"},
     "TDK CU4032K275G2 (SMD 4032 MOV)", "Surge clamp after the fuse", B)
part("CX1", "Device:C", "47nF X2", "Capacitor_THT:C_Rect_L13.0mm_W4.0mm_P10.00mm_FKS3_FKP3_MKS4",
     {"1": "P_ACLF", "2": "P_ACN"}, "X2 47 nF 310 VAC MKP, P10 (KEMET R46KI247000M1M)",
     "DM EMI. Keep <= 47 nF: more line-side capacitance breaks the Class C waveform rule", B)
R("R1", "1M", "P_ACLF", "P_XB", "X2 discharge; 800 V chip survives the 1 kV surge", R1206, "Bourns CHV1206AJW-105ELF", B)
R("R2", "1M", "P_XB", "P_ACN", "X2 discharge", R1206, "Bourns CHV1206AJW-105ELF", B)
part("RF1", "Device:R", "10R 2W", AX, {"1": "P_ACLF", "2": "P_ACR"},
     "Bourns FW20A10R0JA (10 R 2 W fusible wirewound)",
     "Surge + inrush limiter (1 kV surge: V_DS <= 664 V worst case); 1.0 J per power-on", B)
for ref, a, k in (("D1", "P_ACR", "P_BUSIN"), ("D2", "P_ACN", "P_BUSIN"),
                  ("D3", "P_GND", "P_ACR"), ("D4", "P_GND", "P_ACN")):
    part(ref, "Device:D", "S1M", "Diode_SMD:D_SMA", {"1": k, "2": a}, "S1M 1000 V 1 A SMA",
         "Bridge rectifier", B)
part("C1", "Device:C", "100nF X2", "Capacitor_THT:C_Rect_L13.0mm_W5.0mm_P10.00mm_FKS3_FKP3_MKS4",
     {"1": "P_BUSIN", "2": "P_GND"}, "X2 100 nF 310 VAC MKP, P10 (KEMET R46KI310000M1M / WIMA MKP-X2)",
     "Small film cap after the bridge: the bus follows the line (valley fill); takes the 886 V surge pulse", B)
part("L1", "Device:L", "2.2mH", OV + "L_Wuerth_WE-PD-Typ-LS", {"1": "P_BUSIN", "2": "P_BUS"},
     "Wurth 7447709222 (2.2 mH, Isat 0.75 A, Irms 0.53 A, 12 x 12 x 10 mm)", "DM filter inductor", B)
C("C16", "220nF 630V", "P_BUS", "P_GND", "HF bus cap: with C1/L1 sets the 264 kHz DM EMI margin",
  "Capacitor_SMD:C_1812_4532Metric", "Murata GRM43DR72J224KW01L (1812 0.22 uF 630 V X7R)", B)
C("C17", "220nF 630V", "P_BUS", "P_GND", "HF bus cap",
  "Capacitor_SMD:C_1812_4532Metric", "Murata GRM43DR72J224KW01L (1812 0.22 uF 630 V X7R)", B)
# ---- valley-fill passive PFC: C2 and C3 charge in series (each to ~Vpk/2), discharge in parallel
part("C2", "Device:C_Polarized", "22uF 250V", OV + "CP_Radial_D10.0mm_L16.0mm_P5.00mm_LyingFlat",
     {"1": "P_BUS", "2": "P_VFA"}, "Nichicon UCY2E220MPD (22 uF 250 V 10x16 105 C)", "Valley-fill cap, top", B)
part("D12", "Device:D", "S1M", "Diode_SMD:D_SMA", {"1": "P_VFR", "2": "P_VFA"}, "S1M 1000 V 1 A SMA",
     "Valley-fill series charge diode", B)
part("R15", "Device:R", "150R 2W", AX, {"1": "P_VFR", "2": "P_VFB"},
     "Bourns FW20A1500JA (150 R 2 W fusible wirewound)",
     "Valley-fill charge resistor: limits the crest spike (Class C timing rule); 0.5 J per power-on", B)
part("C3", "Device:C_Polarized", "22uF 250V", OV + "CP_Radial_D10.0mm_L16.0mm_P5.00mm_LyingFlat",
     {"1": "P_VFB", "2": "P_GND"}, "Nichicon UCY2E220MPD (22 uF 250 V 10x16 105 C)", "Valley-fill cap, bottom", B)
part("D13", "Device:D", "S1M", "Diode_SMD:D_SMA", {"1": "P_VFA", "2": "P_GND"}, "S1M 1000 V 1 A SMA",
     "Valley-fill discharge (C2)", B)
part("D14", "Device:D", "S1M", "Diode_SMD:D_SMA", {"1": "P_BUS", "2": "P_VFB"}, "S1M 1000 V 1 A SMA",
     "Valley-fill discharge (C3)", B)
# ---- surge capacitor Cs: charged to the line peak through D15, absorbs the surge, feeds the UV sense
part("D15", "Device:D", "S1M", "Diode_SMD:D_SMA", {"1": "P_PK", "2": "P_BUS"}, "S1M 1000 V 1 A SMA",
     "Peak / surge diode into Cs", B)
for ref in ("C18", "C19"):
    part(ref, "Device:C_Polarized", "10uF 450V", OV + "CP_Radial_D10.0mm_L20.0mm_P5.00mm_LyingFlat",
         {"1": "P_PK", "2": "P_GND"}, "Nichicon UCY2W100MPD (10 uF 450 V 10x20 105 C)",
         "Surge capacitor Cs (with D15): 1 kV surge -> P_BUS 434 V", B)
R("R16", "2.2M", "P_PK", "P_GND", "Cs bleed", R1206, "Bourns CHV1206AJW-225ELF (HV chip)", B)

# ===================================================================== 2. flyback
B = "flyback"
part("U1", "Regulator_Switching:TNY290K", "TNY290K", "Package_SO:PowerIntegrations_eSOP-12B",
     {"1": "P_EN", "2": "P_BP", "6": "P_DRAIN", "7": "P_GND", "8": "P_GND", "9": "P_GND",
      "10": "P_GND", "11": "P_GND", "12": "P_GND", "13": "P_GND"},
     "Power Integrations TNY290KG-TL", "TinySwitch-4, 725 V, I_LIM 750 mA (BP cap 0.1 uF)", B)
C("C4", "100nF 50V", "P_BP", "P_GND", "BP/M: standard current limit", block=B)
R("R3", "2.87M", "P_PK", "P_UVM", "Line UV from the line peak (Cs): 3 x 2.87M, start ~146-170 VAC", R1206, block=B)
R("R4", "2.87M", "P_UVM", "P_UVM2", "Line UV sense", R1206, block=B)
R("R14", "2.87M", "P_UVM2", "P_EN", "Line UV sense", R1206, block=B)
part("D5", "Device:D", "US1M", "Diode_SMD:D_SMA", {"1": "P_CLR", "2": "P_DRAIN"},
     "US1M 1000 V 1 A ultrafast", "Clamp diode", B)
R("R5", "22R", "P_CLR", "P_CLAMP", "Clamp damping", R2010, block=B)
part("D6", "Device:D_Zener", "SMBJ150A", "Diode_SMD:D_SMB", {"1": "P_CLAMP", "2": "P_BUS"},
     "Littelfuse SMBJ150A", "Clamp TVS: V_DS 599 V steady (265 VAC), 636-664 V in a 1 kV surge; up to 0.64 W", B)
C("C5", "2.2nF 1kV", "P_CLAMP", "P_BUS", "Clamp capacitor", C1206, "MLCC 1206 2.2 nF 1 kV X7R", B)
part("T1", OV + "T_EFD20_Flyback", "EFD20 810uH", OV + "T_EFD20_CPH-10P_Horizontal",
     {"1": "P_BUS", "3": "P_DRAIN", "4": "P_BIASA", "5": "P_GND", "10": "S_A", "6": "GND"},
     "Custom: EFD20 3F3 AL=100nH, CPH-EFD20-1S-10P; Np 90 (45+45 split) / Ns 18 TIW / Nb 9",
     "Flyback transformer, 4 kV reinforced (see transformer spec)", B)
part("D7", "Device:D", "US1M", "Diode_SMD:D_SMA", {"1": "P_BIASD", "2": "P_BIASA"},
     "US1M 1000 V 1 A ultrafast", "Bias rectifier", B)
R("R6", "47R", "P_BIASD", "P_BIAS", "Bias peak-charge limiter: 47R keeps full-load bias 1.5 V under the OVP trip", block=B)
C("C6", "10uF 50V", "P_BIAS", "P_GND", "Bias reservoir", C1206, block=B)
R("R7", "5.1k", "P_BIAS", "P_BP", "Bias feeds BP/M ~1 mA (> IS2, low no-load power)", block=B)
part("D8", "Device:D_Zener", "BZT52H-B9V1", "Diode_SMD:D_SOD-123F", {"1": "P_BIAS", "2": "P_OVP"},
     "Nexperia BZT52H-B9V1 (9.1 V 2 %)", "OVP: latches TNY off; trip <= 34.7 V output worst case", B)
R("R8", "22R", "P_OVP", "P_BP", "OVP current limit", block=B)
part("U2", "Isolator:PC817", "PC817C", "Package_DIP:DIP-4_W7.62mm",
     {"1": "FB_LED", "2": "FB_K", "3": "P_GND", "4": "P_EN"}, "VDE/UL reinforced-approved PC817 (Sharp PC817X1NIP1B / Everlight EL817(C)-V), 5 kV",
     "Feedback optocoupler (slot underneath)", B)
C("C7", "4.7nF Y2", "P_BUS", "YMID", "Y cap 1 of 2 (2 x Y2 in series = reinforced; 2.35 nF, 0.2 mA leakage)", C2220,
  "Y2 250 VAC 4.7 nF SMD 2220 (Murata GA355 series)", B)
C("C8", "4.7nF Y2", "YMID", "GND", "Y cap 2 of 2", C2220, "Y2 250 VAC 4.7 nF SMD 2220 (Murata GA355 series)", B)
C("C15", "22nF 1kV", "P_GND", "P_BUS", "HF bypass at T1/TNY: shrinks the primary switching loop (EMI)", C1210,
  "MLCC 1210 22 nF 1 kV X7R (e.g. Murata GRM32QR73A223KW01)", B)

# ---- secondary
B = "secondary"
part("D9", "Device:D_Schottky", "MBRS3200", "Diode_SMD:D_SMB", {"1": "VOUT", "2": "S_A"},
     "onsemi MBRS3200T3G (200 V 3 A Schottky)", "Output rectifier", B)
R("R9", "47R 1W", "S_A", "S_SNB", "Rectifier snubber (~0.3 W with 330 pF)", "Resistor_SMD:R_2512_6332Metric",
  "2512 47R 1% 1W", B)
C("C9", "330pF 200V", "S_SNB", "VOUT", "Rectifier snubber (tune on bench)", C0805, "MLCC 0805 330pF 200V C0G", B)
for ref in ("C10", "C11"):
    part(ref, "Device:C_Polarized", "220uF 50V", OV + "CP_Radial_D10.0mm_L12.5mm_P5.00mm_LyingFlat",
         {"1": "VOUT", "2": "GND"}, "Low-ESR 220 uF 50 V 10x12.5 105C (>=800 mA ripple)", "Output reservoir", B)
part("L2", "Device:L", "2.2uH", "Inductor_SMD:L_Sunlord_SWPA4030S", {"1": "VOUT", "2": "+24V"},
     "Sunlord SWPA4030S2R2MT", "Post filter", B)
C("C12", "10uF 50V", "+24V", "GND", "24 V rail", C1210, block=B)
C("C13", "10uF 50V", "+24V", "GND", "24 V rail", C1210, block=B)
R("R10", "1k", "+24V", "FB_LED", "Opto LED series", block=B)
R("R11", "680R", "FB_LED", "FB_K", "TL431 minimum-current bias (~1.6 mA)", block=B)
part("U3", "Reference_Voltage:TL431DBZ", "TL431", "Package_TO_SOT_SMD:SOT-23",
     {"1": "FB_K", "2": "FB_REF", "3": "GND"}, "TI TL431BIDBZR (pinout 1=K 2=REF 3=A)", "24 V reference", B)
R("R12", "86.6k", "+24V", "FB_REF", "Vout = 2.495 x (1 + 86.6/10) = 24.1 V", block=B)
R("R13", "10k", "FB_REF", "GND", "Feedback divider", block=B)
C("C14", "100nF", "FB_K", "FB_REF", "Optional TL431 compensation (fit on bench if needed)", block=B, dnp=True)

# ===================================================================== 3. LED drivers
for ch, n0 in (("WW", 0), ("CW", 1)):
    B = "drv_" + ch
    u = "U%d" % (4 + n0)
    k = 20 + n0 * 20            # ref numbering base per channel
    part(u, OV + "TPS922053DRR", "TPS922053DRRR", OV + "WSON-12-1EP_3x3mm_P0.5mm_EP1.5x2.5mm_ThermalVias",
         {"1": "+24V", "2": "VCC_" + ch, "3": "GND", "4": "EN_" + ch, "5": "FAULT_" + ch, "6": "TEMP_" + ch,
          "7": "FSET_" + ch, "8": "COMP_" + ch, "9": "UVP_" + ch, "10": "CSP_" + ch, "11": "CSN_" + ch,
          "12": "SW_" + ch, "13": "GND"}, "TI TPS922053DRRR", "%s LED driver, hybrid dimming" % ch, B)
    C("C%d" % (k + 0), "10uF 50V", "+24V", "GND", "Driver input (hot loop)", C1210, block=B)
    C("C%d" % (k + 1), "100nF 50V", "+24V", "GND", "Driver input HF", block=B)
    C("C%d" % (k + 2), "1uF 16V", "VCC_" + ch, "GND", "VCC LDO", block=B)
    R("R%d" % (k + 0), "59k", "FSET_" + ch, "GND", "400 kHz", block=B)
    R("R%d" % (k + 1), "40.2k", "TEMP_" + ch, "GND", "Thermal foldback from 110 C", block=B)
    R("R%d" % (k + 2), "100R", "COMP_" + ch, "CMP_" + ch, "R_COMP", block=B)
    C("C%d" % (k + 3), "1nF", "CMP_" + ch, "GND", "C_COMP (TI: 1 nF)", block=B)
    R("R%d" % (k + 3), "1M", "CMP_" + ch, "GND", "R_DAMP", block=B)
    R("R%d" % (k + 4), "100R", "PWM_" + ch, "EN_" + ch, "PWM series", block=B)
    R("R%d" % (k + 5), "47k", "EN_" + ch, "GND", "Off during MCU reset / flashing", block=B)
    R("R%d" % (k + 6), "10k", "+3V3", "FAULT_" + ch, "FAULT pull-up", block=B)
    R("R%d" % (k + 7), "220k", "LEDK_" + ch, "UVP_" + ch, "UVP: open-LED / LED- short detect", block=B)
    R("R%d" % (k + 8), "270k", "UVP_" + ch, "GND", "UVP: CV below LED- 2.5 V", block=B)
    part("D%d" % (10 + n0), "Device:D_Schottky", "SS36", "Diode_SMD:D_SMA", {"1": "+24V", "2": "SW_" + ch},
         "SS36 60 V 3 A SMA (onsemi SS36 / Diodes B360A-13-F)", "Freewheel diode, 60 V: margin over the worst-case OVP trip (sim/flyback)", B)
    part("L%d" % (3 + n0), "Device:L", "100uH", "Inductor_SMD:L_Sunlord_SWPA6045S",
         {"1": "SW_" + ch, "2": "CSN_" + ch}, "Sunlord SWPA6045S101MT (100 uH)", "Buck inductor", B)
    R("R%d" % (k + 9), "0.47R", "CSN_" + ch, "LEDK_" + ch, "Sense: 200 mV / 0.47 = 426 mA", R1206,
      "1206 0.47R 1% 0.25W", B)
    R("R%d" % (k + 10), "100R", "LEDK_" + ch, "CSP_" + ch, "Sense filter R", block=B)
    C("C%d" % (k + 4), "1nF", "CSP_" + ch, "CSN_" + ch, "Sense filter C", block=B)
    C("C%d" % (k + 5), "2.2uF 50V", "+24V", "LEDK_" + ch, "Output cap across LED string", C1206, block=B)
    R("R%d" % (k + 11), "100k", "+24V", "LEDK_" + ch, "Bleed: stops ghost glow from driver leakage", block=B)

# ===================================================================== 4. 3.3 V + MCU
B = "buck"
part("U6", OV + "LMR51610DBV", "LMR51610YDBVR", "Package_TO_SOT_SMD:SOT-23-6",
     {"5": "+24V", "4": "+24V", "1": "CB", "6": "SW3", "3": "FB3", "2": "GND"},
     "TI LMR51610YDBVR", "3.3 V buck, 1.1 MHz", B)
C("C60", "10uF 50V", "+24V", "GND", "Buck input (>= 2.2 uF effective at 24 V after DC bias)", C1206,
  "MLCC 1206 10uF 50V X5R (Murata GRM31CR61H106KA12)", B)
C("C61", "100nF 50V", "+24V", "GND", "Buck input HF", block=B)
C("C62", "100nF", "CB", "SW3", "Bootstrap", block=B)
part("L5", "Device:L", "10uH", "Inductor_SMD:L_Sunlord_SWPA4030S", {"1": "SW3", "2": "+3V3"},
     "Sunlord SWPA4030S100MT", "Buck inductor", B)
R("R60", "71.5k", "+3V3", "FB3", "Vout = 0.8 x (1 + 71.5/22.1) = 3.39 V (margin for TX-burst undershoot, sim/lv)", block=B)
R("R61", "22.1k", "FB3", "GND", "Feedback", block=B)
C("C63", "10uF 10V", "+3V3", "GND", "Buck output (TI table: 10 uF)", C0805, block=B)
C("C64", "10uF 10V", "+3V3", "GND", "Optional extra output cap (fit only if bench needs it)", C0805, block=B, dnp=True)

B = "mcu"
u8 = {"3": "+3V3", "8": "EN", "20": "IO15", "24": "PWM_WW", "25": "PWM_CW", "26": "FAULT_WW", "27": "FAULT_CW",
      "5": "NTC_ADC", "6": "VSENSE", "17": "USB_DN", "18": "USB_DP", "30": "U0RXD", "31": "U0TXD",
      "22": "IO8", "23": "BOOT"}
for g in ["1", "2", "11", "14"] + [str(i) for i in range(36, 54)]:
    u8[g] = "GND"
part("U7", "RF_Module:ESP32-C6-MINI-1", "ESP32-C6-MINI-1U-N4", OV + "ESP32-C6-MINI-1U", u8,
     "Espressif ESP32-C6-MINI-1U-N4 + 2.4 GHz FPC antenna, U.FL, 100 mm cable",
     "Matter over Thread; U.FL to an FPC antenna on the plastic wall (the aluminium heatsink blocks a PCB antenna)", B)
C("C70", "22uF 10V", "+3V3", "GND", "Module bulk", C0805, block=B)
C("C71", "100nF", "+3V3", "GND", "Module HF", block=B)
R("R70", "10k", "+3V3", "EN", "EN pull-up", block=B)
C("C72", "1uF", "EN", "GND", "EN power-on delay", block=B)
R("R71", "10k", "+3V3", "BOOT", "GPIO9 strap (high = normal boot)", block=B)
R("R72", "10k", "+3V3", "IO8", "GPIO8 strap (must be high)", block=B)
R("R77", "10k", "+3V3", "IO15", "GPIO15 strap: defined level (no internal pull)", block=B)
R("R73", "4.7k", "+3V3", "NTC", "NTC divider top: 4.7k is steeper at 70-110 C (+-4.9 K worst case, sim/lv)", block=B)
R("R74", "1k", "NTC", "NTC_ADC", "ADC series", block=B)
C("C73", "100nF", "NTC_ADC", "GND", "ADC filter", block=B)
R("R75", "100k", "+24V", "VSENSE", "24 V sense: x 9.1/109.1", block=B)
R("R76", "9.1k", "VSENSE", "GND", "24 V sense: 2.01 V at 24.1 V, 2.75 V at the 33 V OVP trip (no ADC clipping)", block=B)
C("C74", "100nF", "VSENSE", "GND", "ADC filter", block=B)

B = "io"
for ref, net, val, desc in (("W1", "+24V", "LED_A", "LED board W1: +24V (common anode)"),
                            ("W2", "LEDK_WW", "WW-", "LED board W2: warm return"),
                            ("W3", "LEDK_CW", "CW-", "LED board W3: cool return"),
                            ("W4", "NTC", "NTC", "LED board W4: NTC"),
                            ("W5", "GND", "NTC_GND", "LED board W5: NTC return")):
    part(ref, "Connector_Generic:Conn_01x01", val, OV + "WirePad_SMD_2.2x3.2mm", {"1": net}, "", desc, B)
for ref, net, val in (("TP1", "GND", "GND"), ("TP2", "+3V3", "3V3"), ("TP3", "U0TXD", "TX"),
                      ("TP4", "U0RXD", "RX"), ("TP5", "EN", "EN"), ("TP6", "BOOT", "IO9"),
                      ("TP7", "USB_DN", "D-"), ("TP8", "USB_DP", "D+"),
                      ("TP9", "+24V", "+24V"), ("TP10", "GND", "GND")):
    part(ref, "Connector:TestPoint", val, TP, {"1": net}, "", "Programming / bench pad", B)
for i, (ko) in enumerate(("P", "P", "S", "S")):
    part("H%d" % (i + 1), "Mechanical:MountingHole", "M3",
         OV + "MountingHole_3.2mm_KO6.4", {}, "",
         "Mounting hole" + (" (MAINS AREA: NYLON M3 screw/standoff only)" if ko == "P" else ""), "mech")

PART = {p["ref"]: p for p in PARTS}


def nets():
    out = {}
    for p in PARTS:
        for pin, n in p["pins"].items():
            out.setdefault(n, []).append((p["ref"], pin))
    return out


def is_primary(net):
    """Design net name -> primary (mains side)?  (KiCad net names may differ: map them by connectivity.)"""
    return net.lstrip("/").startswith("P_")


# Net classes by DESIGN net name. The schematic may leave internal nodes unlabelled (KiCad then names
# them "Net-(...)"); the board scripts map design nets to KiCad nets through the pins, so these
# classes, the router clearances and the custom DRC rules never depend on a drawn label.
NET_CLASS = {"P_ACL": "PRI_ACL", "P_DRAIN": "PRI_DRAIN", "YMID": "YMID"}
for _n in ("P_ACN", "P_ACLF", "P_ACR", "P_XB", "P_BUSIN", "P_BUS", "P_UVM", "P_UVM2", "P_CLR", "P_CLAMP",
           "P_VFA", "P_VFR", "P_VFB", "P_PK"):
    NET_CLASS[_n] = "PRI_HV"
for _n in ("P_GND", "P_EN", "P_BP", "P_BIASA", "P_BIASD", "P_BIAS", "P_OVP"):
    NET_CLASS[_n] = "PRI_LV"
for _n in ("+24V", "VOUT", "LEDK_WW", "LEDK_CW", "SW_WW", "SW_CW"):
    NET_CLASS[_n] = "Power"
assert all(c != "PRI" for c in NET_CLASS.values())
assert {n for n in nets() if is_primary(n)} <= set(NET_CLASS), sorted({n for n in nets() if is_primary(n)} - set(NET_CLASS))


if __name__ == "__main__":
    ns = nets()
    for n, conns in sorted(ns.items()):
        print("%-12s %s" % (n, " ".join("%s.%s" % c for c in conns)))
    print(len(PARTS), "parts", len(ns), "nets")
    print("single-pin nets:", [n for n, c in ns.items() if len(c) < 2])
