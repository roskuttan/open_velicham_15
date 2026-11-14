"""Write the main-board schematic from design_main.py: a root overview sheet + one sheet per function.

Root (page 1) is a block diagram: one sheet symbol per function, wired through sheet pins. Each function
sheet is drawn like a normal schematic: one continuous circuit, supplies point up, grounds point down,
hierarchical labels only where a signal goes to another sheet, local labels only inside a sheet. The mains
bus and the primary (hot) ground use their own power symbols (HT arrow = P_BUS, hatched ground = P_GND).
Internal nodes are not labelled: the board scripts map design nets to KiCad nets through the pins
(design_main.NET_CLASS), so clearance classes never depend on a drawn label.
`--check` verifies the connectivity against design_main.py and looks for overlapping text on every page.
"""
import json
import os
import sys

import design_main as dm
from schdraw import Draw, verify, pdf_overlaps, netlist_map
from schgen import snap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "main-board"))
PROJ = "open_vettam_main_revB"
NSU = "a3c9e5d1-7b42-4f6e-8c1d-2e5f9a0b7c64"
POWER = {"+24V": "power:+24V", "+3V3": "power:+3V3", "GND": "power:GND",
         "P_BUS": "power:HT", "P_GND": "power:GNDPWR"}
EXTRA = {"OpenVettamB": os.path.join(HERE, "..", "libraries", "OpenVettamB.kicad_sym")}
COMPANY = "Open Vettam - Matter over Thread CCT surface light"
G = 1.27
PAGE = {"A4": (297.0, 210.0), "A3": (420.0, 297.0)}

# name, file, paper, drawing box (coordinates the block is drawn in), heading, hierarchical labels {net: shape}
SHEETS = [
    dict(name="Mains", file="mains.kicad_sch", paper="A4", box=(12.7, 12.7, 200.66, 132.08),
         title="AC INPUT, SURGE PROTECTION, VALLEY-FILL PFC   (mains: hazardous)",
         hier={"P_PK": "output"}),
    dict(name="Flyback", file="flyback.kicad_sch", paper="A3", box=(200.66, 12.7, 548.64, 132.08),
         title="ISOLATED FLYBACK 24 V / 0.8 A   (TNY290K, EFD20, PC817 + TL431)",
         hier={"P_PK": "input"}),
    dict(name="Driver_WW", file="driver_ww.kicad_sch", paper="A4", box=(17.78, 134.62, 271.78, 226.06),
         title="WARM-WHITE LED DRIVER   (TPS922053, 426 mA)",
         hier={"PWM_WW": "input", "FAULT_WW": "output", "LEDK_WW": "passive"}),
    dict(name="Driver_CW", file="driver_cw.kicad_sch", paper="A4", box=(304.8, 134.62, 558.8, 226.06),
         title="COOL-WHITE LED DRIVER   (TPS922053, 426 mA)",
         hier={"PWM_CW": "input", "FAULT_CW": "output", "LEDK_CW": "passive"}),
    dict(name="Supply_3V3", file="supply_3v3.kicad_sch", paper="A4", box=(12.7, 261.62, 172.72, 345.44),
         title="3.3 V SUPPLY   (LMR51610Y, 1.1 MHz)", hier={}),
    dict(name="MCU", file="mcu.kicad_sch", paper="A4", box=(180.34, 261.62, 393.7, 400.05),
         title="ESP32-C6-MINI-1U   (Matter over Thread)",
         hier={"PWM_WW": "output", "PWM_CW": "output", "FAULT_WW": "input", "FAULT_CW": "input",
               "NTC": "passive", "EN": "bidirectional", "BOOT": "bidirectional", "U0TXD": "output",
               "U0RXD": "input", "USB_DN": "bidirectional", "USB_DP": "bidirectional"}),
    dict(name="Connectors", file="connectors.kicad_sch", paper="A4", box=(441.96, 261.62, 571.5, 360.68),
         title="CONNECTIONS: LED-BOARD WIRES, PROGRAMMING PADS, MOUNTING",
         hier={"LEDK_WW": "passive", "LEDK_CW": "passive", "NTC": "passive", "EN": "bidirectional",
               "BOOT": "bidirectional", "U0TXD": "input", "U0RXD": "output", "USB_DN": "bidirectional",
               "USB_DP": "bidirectional"}),
]
SPEC = {x["name"]: x for x in SHEETS}

root = Draw(PROJ, NSU, POWER, EXTRA, dm.PART)          # page 1: sheet symbols only
d = None
HIER = {}
_pwr = [0]


def sheet_uuid(name):
    return root.uid("sheet", name)


def begin(name):
    """Start a function sheet: its own Draw, symbol instance paths under its sheet symbol."""
    global d, HIER
    sp = SPEC[name]
    d = Draw(PROJ, NSU, POWER, EXTRA, dm.PART, sheet=name)
    d.pwr = _pwr[0]                                       # #PWR / #FLG numbers stay unique project-wide
    d.inst_path = "/%s/%s" % (root.root, sheet_uuid(name))
    HIER = sp["hier"]
    x1, y1, x2, y2 = sp["box"]
    d.frame(x1, y1, x2, y2, sp["title"], box=False)


def end():
    """Finish the sheet and write it, centred on its page above the title block."""
    sp = SPEC[d.tag]
    d.finish()
    _pwr[0] = d.pwr
    W, H = PAGE[sp["paper"]]
    x1, y1, x2, y2 = sp["box"]
    dx = snap(10.0 + (W - 20.0 - (x2 - x1)) / 2 - x1)
    dy = snap(10.0 + (H - 55.0 - (y2 - y1)) / 2 - y1)
    d.write(os.path.join(ROOT, sp["file"]), "Open Vettam 15CCT main board", paper=sp["paper"],
            company=COMPANY, comments=(sp["title"], "Rev B - designed for <= 11 mm component height"),
            shift=(dx, dy))


def two(*a, **k):
    return d.two(*a, **k)


def w(*a):
    return d.w(*a)


def pin(*a):
    return d.pin(*a)


def gnd(*a):
    return d.gnd(*a)


def pwr(*a):
    return d.psym(*a)


def lab(net, at, side="right", stub=None):
    """Hierarchical label if the net leaves this sheet, local label otherwise."""
    return d.lab(net, at, side, stub, hier=HIER.get(net))


def g(n):
    return round(n * G, 3)


def pgnd(pt):
    return pwr("P_GND", pt)


def hv(pt):
    return pwr("P_BUS", pt)


def shunt_gnd(ref, x, ytop, ybot, first="1", text="auto", sym="GND"):
    """Vertical part hanging from (x, ytop) with a ground symbol at its bottom end."""
    two(ref, (x, ytop), (x, ybot), first, text)
    pwr(sym, (x, ybot))


XISO = g(310)                     # isolation barrier: through T1 and U2

begin("Mains")
# ====================================================================== 1. AC input, surge, PFC
# row A: line -> fuse -> MOV / X2 / bleed -> RF1 -> bridge -> C1 -> L1 -> P_BUS
YL, YN, YM = g(24), g(46), g(35)
d.put("J1", g(15), YL, 0, mirror=True, text=(g(15), YL - 3.2, g(15), YL + 6.4, "center"))
pL, pN = pin("J1", "1"), pin("J1", "2")
two("F1", pL, (g(37), YL), "1", text="above")
w((g(37), YL), (g(64), YL))
w(pN, (g(21), pN[1]), (g(21), YN), (g(94), YN), (g(94), g(36)))
two("RV1", (g(42), YL), (g(42), YN))
two("CX1", (g(51), YL), (g(51), YN))
two("R1", (g(60), YL), (g(60), YM))
two("R2", (g(60), YM), (g(60), YN))
two("RF1", (g(64), YL), (g(74), YL), "1", text="above")
w((g(74), YL), (g(78), YL))
TL, TR, BL, BR = (g(78), YL), (g(94), YL), (g(78), g(36)), (g(94), g(36))
two("D1", TL, TR, "2", text="above")
two("D3", TL, BL, "1", text="left")
two("D2", TR, BR, "1", text="right")
two("D4", BL, BR, "2", text="stack_below")
pgnd(BL)
w(TR, (g(106), YL))
shunt_gnd("C1", g(102), YL, g(36), sym="P_GND")
two("L1", (g(106), YL), (g(116), YL), "1", text="above")
w((g(116), YL), (g(121), YL))
hv((g(121), YL))
d.note("T2A SMD fuse (200 A breaking),\n"
       "then MOV, X2 and its 2 MOhm\n"
       "bleed. RF1 is a fusible 10R:\n"
       "it limits surge + inrush.\n"
       "C1 is a small film cap so the\n"
       "bus follows the line (needed\n"
       "for the valley fill below).", g(126), g(20))
# row B: valley fill (C2/C3 charge in series via D12 + R15, discharge in parallel via D13/D14)
#        and the surge capacitor Cs (C18 + C19) charged to the line peak through D15
YR, YNODE, YG = g(62), g(78), g(96)
w((g(14), YR), (g(77), YR))
hv((g(14), YR))
w((g(14), YG), (g(115), YG))
pgnd((g(14), YG))
two("C16", (g(20), YR), (g(20), YG))
two("C17", (g(33), YR), (g(33), YG))
X1, X2 = g(46), g(71)
two("C2", (X1, YR), (X1, YNODE))
two("D13", (X1, YNODE), (X1, YG), "1")
two("D12", (X1, YNODE), (g(54), YNODE), "2", text="above")
w((g(54), YNODE), (g(57), YNODE))
two("R15", (g(57), YNODE), (g(67), YNODE), "1", text="above")
w((g(67), YNODE), (X2, YNODE))
two("D14", (X2, YR), (X2, YNODE), "1")
two("C3", (X2, YNODE), (X2, YG))
two("D15", (g(77), YR), (g(85), YR), "2", text="above")
w((g(85), YR), (g(121), YR))
two("C18", (g(90), YR), (g(90), YG))
two("C19", (g(103), YR), (g(103), YG))
two("R16", (g(115), YR), (g(115), YG))
lab("P_PK", (g(121), YR), "right")
d.flag_at((g(26), YR))
d.flag_at((g(26), YG))
d.note("Valley fill: PF ~0.9, passes\n"
       "IEC 61000-3-2 Class C.\n"
       "Cs = C18 + C19 absorbs a 1 kV\n"
       "surge (V_DS <= 664 V) and feeds\n"
       "the line-UV sense (P_PK).\n"
       "Electrolytics lie flat (<= 10 mm).", g(128), g(70))

end()

# ====================================================================== 2. flyback
begin("Flyback")
T1Y = g(52)
d.put("T1", XISO, T1Y, text=(XISO + 1.5, T1Y - 15.0, XISO + 1.5, T1Y + 15.2, "left"))
p1, p3, p4, p5 = pin("T1", "1"), pin("T1", "3"), pin("T1", "4"), pin("T1", "5")
w(p1, (p1[0], g(38)))
hv((p1[0], g(38)))
w(p5, (p5[0] - 2.54, p5[1]))
pgnd((p5[0] - 2.54, p5[1]))
# controller: drain up to the transformer, source to primary ground
U1X, U1Y = g(240), g(66)
d.put("U1", U1X, U1Y, text=(U1X - 1.27, U1Y - 10.2, U1X + 0.6, U1Y + 7.4, "left"))
pD, pS, pEN, pBP = pin("U1", "6"), pin("U1", "7"), pin("U1", "1"), pin("U1", "2")
YD = p3[1]
w(pD, (pD[0], YD), p3)
w(pS, (pS[0], pS[1] + 2.54))
pgnd((pS[0], pS[1] + 2.54))
lab("P_EN", pEN, "right", stub=(2.54, 0))
# HF bypass at the switch and the line-UV chain from the line peak
hv((g(230), g(56)))
shunt_gnd("C15", g(230), g(56), g(62), "2", text="left", sym="P_GND")
XU = g(214)
lab("P_PK", (XU, g(38)), "left", stub=(-2.54, 0))
two("R3", (XU, g(38)), (XU, g(46)), text="left")
two("R4", (XU, g(46)), (XU, g(54)), text="left")
two("R14", (XU, g(54)), (XU, g(62)), text="left")
lab("P_EN", (XU, g(62)), "left", stub=(-2.54, 0))
# clamp: drain -> D5 -> R5 -> SMBJ150A || C5 -> P_BUS
XC = g(287)
two("D5", (XC, YD), (XC, g(41)), "2", text="right")
two("R5", (XC, g(41)), (XC, g(32)), "1", text="right")
w((g(282), g(32)), (g(292), g(32)))
two("D6", (g(282), g(32)), (g(282), g(23)), "1", text="left")
two("C5", (g(292), g(32)), (g(292), g(23)), "1", text="right")
w((g(282), g(23)), (g(292), g(23)))
hv((g(287), g(23)))
# bias winding -> D7 -> R6 -> C6; R7 into BP/M; D8 + R8 latching OVP into BP/M
y4 = p4[1]
two("D7", (g(294), y4), (g(302), y4), "1", text="above")
w((g(302), y4), p4)
two("R6", (g(294), y4), (g(285), y4), "1", text=(g(290) - 5.6, y4 - 2.9, g(290) - 2.0, y4 - 2.9, "left"))
w((g(285), y4), (g(258), y4))
shunt_gnd("C6", g(286), y4, y4 + 7.62, text="right", sym="P_GND")
yb = pBP[1]
w(pBP, (g(266), yb))
two("R7", (g(258), y4), (g(258), yb), text="right")
two("D8", (g(266), y4), (g(266), g(61)), "1", text="right")
two("R8", (g(266), g(61)), (g(266), yb), text="right")
shunt_gnd("C4", g(254), yb, yb + 7.62, sym="P_GND")
# Y capacitors across the barrier
two("C7", (g(296), g(18)), (XISO, g(18)), "1", text="above")
two("C8", (XISO, g(18)), (g(324), g(18)), "1", text="above")
hv((g(296), g(18)))
gnd((g(324), g(18)))
# optocoupler straddles the barrier: transistor (primary) left, LED (secondary) right
OY = g(84)
d.put("U2", XISO, OY, mirror=True, text=(XISO + 1.3, OY - 6.2, XISO + 1.3, OY + 6.4, "left"))
lab("P_EN", pin("U2", "4"), "left", stub=(-2.54, 0))
pE = pin("U2", "3")
w(pE, (pE[0], pE[1] + 2.54))
pgnd((pE[0], pE[1] + 2.54))
# barrier line
d.dashed([(XISO, 27.0), (XISO, T1Y - 15.6)])
d.dashed([(XISO, T1Y + 16.6), (XISO, OY - 6.8)])
d.dashed([(XISO, OY + 7.4), (XISO, 130.0)])
d.text("PRIMARY", XISO - 3.0, 129.5, size=1.27, bold=True, just="right bottom")
d.text("SECONDARY (SELV)", XISO + 3.0, 129.5, size=1.27, bold=True, just="left bottom")
d.note("TinySwitch-4, ON/OFF control, 132 kHz, I_LIM 750 mA (C4 0.1 uF).\n"
       "Clamp D5 + R5 + SMBJ150A || C5: V_DS 599 V at 265 VAC (725 V part).\n"
       "Bias ~11 V -> R7 5.1k -> BP/M. D8 9.1 V 2 % + R8 latch off if the output exceeds ~35 V.\n"
       "R3 + R4 + R14 = 8.6 MOhm line UV from P_PK. C15 keeps the switching loop small.\n"
       "C7 + C8: two Y2 caps in series (reinforced), 0.2 mA leakage.", g(160), g(90))
# ---- secondary: D9 + snubber, 2 x 220 uF, L2 post filter, +24V
pSA, pSR = pin("T1", "10"), pin("T1", "6")
YO = pSA[1]
w(pSA, (g(320), YO))
two("D9", (g(320), YO), (g(334), YO), "2", text="above")
w((g(320), YO), (g(320), g(36)))
two("R9", (g(320), g(36)), (g(328), g(36)), "1", text="stack_above")
two("C9", (g(328), g(36)), (g(336), g(36)), "1", text="stack_above")
w((g(336), g(36)), (g(336), YO))
w((g(334), YO), (g(361), YO))
shunt_gnd("C10", g(343), YO, g(56))
shunt_gnd("C11", g(357), YO, g(56))
two("L2", (g(361), YO), (g(371), YO), "1", text="above")
w((g(371), YO), (g(397), YO))
shunt_gnd("C12", g(377), YO, g(56))
shunt_gnd("C13", g(389), YO, g(56))
pwr("+24V", (g(397), YO))
d.flag_at((g(393), YO))
w(pSR, (pSR[0] + 2.54, pSR[1]))
gnd((pSR[0] + 2.54, pSR[1]))
d.flag_at((pSR[0] + 1.27, pSR[1]))
# ---- feedback: R10 + opto LED, R11 bias, TL431 with 86.6k / 10k
pA, pK = pin("U2", "1"), pin("U2", "2")
w(pA, (g(336), pA[1]))
pwr("+24V", (g(328), g(72)))
two("R10", (g(328), g(72)), (g(328), pA[1]), text="right")
two("R11", (g(336), pA[1]), (g(336), g(90)), text="right")
w(pK, (g(322), pK[1]), (g(322), g(90)), (g(344), g(90)))
d.put("U3", g(344), g(92), 90, mirror=True, text=(g(344) - 3.9, g(92) - 0.6, g(344) - 3.9, g(92) + 1.9, "right"))
gnd(pin("U3", "3"))
w((g(344), g(90)), (g(344), g(84)), (g(354), g(84)))
two("C14", (g(354), g(84)), (g(354), g(92)), "1", text="right")
w(pin("U3", "2"), (g(362), g(92)))
pwr("+24V", (g(362), g(78)))
two("R12", (g(362), g(78)), (g(362), g(92)), text="right")
shunt_gnd("R13", g(362), g(92), g(98), text="right")
d.note("TL431 + PC817 set +24 V: 2.495 V x (1 + 86.6k / 10k) = 24.1 V.\n"
       "The opto pulls EN/UV low, so the TNY290K skips cycles.\n"
       "R9/C9 snubber across D9: tune on the bench.\n"
       "C14 is not fitted (bench option).", g(378), g(78))

end()

# ====================================================================== 3/4. LED drivers


def driver(ch, x0, y0):
    k = 20 if ch == "WW" else 40
    u, dref, lref = ("U4", "D10", "L3") if ch == "WW" else ("U5", "D11", "L4")
    C = lambda n: "C%d" % (k + n)
    R = lambda n: "R%d" % (k + n)
    UX, UY = round(round((x0 + 115) / G) * G, 3), round(round((y0 + 55.88) / G) * G, 3)
    d.put(u, UX, UY, text=(UX - 8.89, UY - 10.4, UX, UY + 20.6, "center"))
    XL, XR = UX - 11.43, UX + 11.43
    yr, yp = UY - 33.02, UY - 17.78           # +24V rail, power row
    yt, yb = UY + 8.89, UY + 16.51            # column parts: top pin, bottom pin
    # input: VIN to the +24V rail with its two input caps
    w(pin(u, "1"), (XL - 2.54, UY - 6.35), (XL - 2.54, yr))
    pwr("+24V", (XL - 35.56, yr))
    shunt_gnd(C(0), XL - 15.24, yr, yr + 7.62)
    shunt_gnd(C(1), XL - 30.48, yr, yr + 7.62)
    gnd(pin(u, "13"))
    # left side: lower pins take the nearer columns, so nothing crosses
    for num_, x, ref in (("7", XL - 10.16, R(0)), ("6", XL - 22.86, R(1))):
        py = pin(u, num_)[1]
        w(pin(u, num_), (x, py), (x, yt))
        shunt_gnd(ref, x, yt, yb)
    x3, x3b = XL - 35.56, XL - 48.26
    pu = pin(u, "9")
    w(pu, (x3b, pu[1]))
    w((x3, pu[1]), (x3, yt))
    shunt_gnd(R(8), x3, yt, yb)                                  # 270k UVP -> GND
    w((x3b, pu[1]), (x3b, yt))
    two(R(7), (x3b, yt), (x3b, yb), "2")                          # 220k LED- -> UVP
    lab("LEDK_" + ch, (x3b, yb), "down", stub=(0, 2.54))
    x4 = XL - 60.96
    pa = pin(u, "3")
    w(pa, (x4, pa[1]), (x4, yb))
    gnd((x4, yb))
    x5 = XL - 73.66
    pe = pin(u, "4")
    w(pe, (x5, pe[1]), (x5, yt))
    shunt_gnd(R(5), x5, yt, yb)
    two(R(4), (x5, pe[1]), (x5 - 12.7, pe[1]), "2", text="above")
    lab("PWM_" + ch, (x5 - 12.7, pe[1]), "left")
    # right side: SW up to the power row, CSN/CSP Kelvin lines, COMP/VCC/FAULT down
    SWX = XR + 7.62
    w(pin(u, "12"), (XR + 2.54, UY - 6.35), (XR + 2.54, yp), (SWX, yp))
    two(dref, (SWX, yp), (SWX, yr), "2", text="right")
    CSNX = XR + 33.02
    LKX = CSNX + 12.7
    two(lref, (SWX, yp), (CSNX, yp), "1", text="above")
    two(R(9), (CSNX, yp), (LKX, yp), "1", text="above")
    w((LKX, yp), (LKX + 27.94, yp))
    lab("LEDK_" + ch, (LKX + 27.94, yp), "right")
    two(C(5), (LKX + 7.62, yp), (LKX + 7.62, yr), "2", text="left")
    two(R(11), (LKX + 17.78, yp), (LKX + 17.78, yr), "2")
    w((XL - 35.56, yr), (LKX + 17.78, yr))
    pcsn = pin(u, "11")
    w(pcsn, (CSNX, pcsn[1]), (CSNX, yp))
    two(C(4), (CSNX, pcsn[1]), (CSNX, UY + 8.89), "2", text="right")
    pcsp = pin(u, "10")
    XS = XR + 27.94
    w(pcsp, (XS, pcsp[1]), (XS, UY + 8.89), (CSNX, UY + 8.89))
    two(R(10), (CSNX, UY + 8.89), (LKX, UY + 8.89), "2", text="stack_below")
    w((LKX, UY + 8.89), (LKX, yp))
    pc = pin(u, "8")
    xc = XR + 20.32
    w(pc, (xc, pc[1]), (xc, yt))
    two(R(2), (xc, yt), (xc, yb), "1", text="right")
    shunt_gnd(C(3), xc, yb, yb + 7.62, text="left")
    w((xc, yb), (XR + 30.48, yb))
    shunt_gnd(R(3), XR + 30.48, yb, yb + 7.62, text="right")
    pv = pin(u, "2")
    w(pv, (XR + 7.62, pv[1]), (XR + 7.62, yt))
    shunt_gnd(C(2), XR + 7.62, yt, yb, text="right")
    pf = pin(u, "5")
    w(pf, (XR + 2.54, pf[1]), (XR + 2.54, UY + 13.97))
    lab("FAULT_" + ch, (XR + 2.54, UY + 13.97), "down")
    d.note("to the LED board: LED+ = +24V (W1),\nLED- = LEDK_%s (W%d)" % (ch, 2 if ch == "WW" else 3),
           LKX + 21.0, yr - 9.5)
    d.note("Hysteretic buck ~400 kHz (FSET 59k).\n"
           "I_LED = 0.2 V / 0.47 Ohm = 426 mA.\n"
           "ADIM/HD = GND: hybrid dimming\n"
           "(analog 12.5-100 %, PWM below).\n"
           "UVP 220k/270k: open or shorted\n"
           "string -> FAULT.\n"
           "100k bleed: an off string stays dark.\n"
           "TEMP 40.2k: foldback from 110 C.\n"
           "EN 47k pull-down: off during reset.", x0 + 222, y0 + 52)


begin("Driver_WW")
driver("WW", 10, 134.62)
end()
begin("Driver_CW")
driver("CW", 297.18, 134.62)
end()

# ====================================================================== 5. 3.3 V
begin("Supply_3V3")
UX6, UY6 = g(59), g(236)
d.put("U6", UX6, UY6, text=(UX6 - 6.35, UY6 - 7.0, UX6 + 3.0, UY6 + 9.0, "left"))
yr6 = UY6 - 12.7
pv5, pv4 = pin("U6", "5"), pin("U6", "4")
xv = UX6 - 11.43
w(pv5, (xv, pv5[1]))
w(pv4, (xv, pv4[1]), (xv, yr6))
w((g(20), yr6), (xv, yr6))
pwr("+24V", (g(20), yr6))
shunt_gnd("C60", g(26), yr6, yr6 + 7.62)
shunt_gnd("C61", g(38), yr6, yr6 + 7.62)
gnd(pin("U6", "2"))
pcb, psw, pfb = pin("U6", "1"), pin("U6", "6"), pin("U6", "3")
w(pcb, (pcb[0] + 2.54, pcb[1]), (pcb[0] + 2.54, UY6 - 7.62), (g(72), UY6 - 7.62))
two("C62", (g(72), UY6 - 7.62), (g(72), UY6), "1", text="right")
w(psw, (g(72), UY6))
two("L5", (g(72), UY6), (g(84), UY6), "1", text="stack_below")
w((g(84), UY6), (g(133), UY6))
pwr("+3V3", (g(133), UY6))
d.flag_at((g(128), UY6))
w(pfb, (pfb[0] + 2.54, pfb[1]), (pfb[0] + 2.54, UY6 + 7.62), (g(90), UY6 + 7.62))
two("R60", (g(90), UY6), (g(90), UY6 + 7.62), text="right")
shunt_gnd("R61", g(90), UY6 + 7.62, UY6 + 15.24, text="right")
shunt_gnd("C63", g(108), UY6, UY6 + 7.62)
shunt_gnd("C64", g(120), UY6, UY6 + 7.62)
d.note("Vout = 0.8 V x (1 + 71.5k / 22.1k) = 3.39 V (margin for radio bursts).\n"
       "C64 is not fitted (bench option).", 15.24, g(262))

end()

# ====================================================================== 6. ESP32-C6
begin("MCU")
UXM, UYM = g(260), g(270)
d.put("U7", UXM, UYM, text=(UXM - 12.7, UYM - 24.4, UXM + 2.54, UYM - 24.4, "left"))
p3v = pin("U7", "3")
w(p3v, (p3v[0], p3v[1] - 5.08))
pwr("+3V3", (p3v[0], p3v[1] - 5.08))
gnd(pin("U7", "1"))
for ref, x in (("C70", g(272)), ("C71", g(284))):
    pwr("+3V3", (x, g(236)))
    shunt_gnd(ref, x, g(236), g(242))
# left side: each pin fans out into its own row, so pull-ups / filters sit directly on the line
XLm = pin("U7", "8")[0]
rows = [("8", None, g(254)), ("5", XLm - g(10), g(268)), ("6", XLm - g(8), g(282)),
        ("22", XLm - g(6), g(296)), ("23", XLm - g(4), g(310))]
for num, xj, yrow in rows:
    pp = pin("U7", num)
    if xj is None:
        continue
    w(pp, (xj, pp[1]), (xj, yrow))
# EN: 10k pull-up, 1 uF delay, to the EN pad
yEN = pin("U7", "8")[1]
w(pin("U7", "8"), (XLm - g(36), yEN))
two("R70", (XLm - g(16), yEN), (XLm - g(16), yEN - 7.62), "2", text="right")
pwr("+3V3", (XLm - g(16), yEN - 7.62))
shunt_gnd("C72", XLm - g(26), yEN, yEN + 7.62, text="right")
lab("EN", (XLm - g(36), yEN), "left")
# IO2: 1k + 100 nF filter, NTC divider (4.7k to 3V3; NTC on the LED board via W4)
y2 = g(268)
w((XLm - g(10), y2), (XLm - g(22), y2))
shunt_gnd("C73", XLm - g(14), y2, y2 + 7.62, text="left")
two("R74", (XLm - g(22), y2), (XLm - g(30), y2), "2", text="above")
w((XLm - g(30), y2), (XLm - g(40), y2))
two("R73", (XLm - g(34), y2), (XLm - g(34), y2 - 7.62), "2", text="left")
pwr("+3V3", (XLm - g(34), y2 - 7.62))
lab("NTC", (XLm - g(40), y2), "left")
# IO3: 24 V sense 100k / 9.1k + 100 nF
y3 = g(282)
w((XLm - g(8), y3), (XLm - g(30), y3))
shunt_gnd("C74", XLm - g(14), y3, y3 + 7.62, text="left")
shunt_gnd("R76", XLm - g(24), y3, y3 + 7.62, text="left")
two("R75", (XLm - g(30), y3), (XLm - g(38), y3), "2", text="above")
pwr("+24V", (XLm - g(38), y3))
# IO8 strap: 10k pull-up
y8 = g(296)
w((XLm - g(6), y8), (XLm - g(44), y8))
two("R72", (XLm - g(44), y8), (XLm - g(44), y8 - 7.62), "2", text="left")
pwr("+3V3", (XLm - g(44), y8 - 7.62))
# IO9 (BOOT) strap: 10k pull-up, to the BOOT pad
y9 = g(310)
w((XLm - g(4), y9), (XLm - g(24), y9))
two("R71", (XLm - g(14), y9), (XLm - g(14), y9 - 7.62), "2", text="left")
pwr("+3V3", (XLm - g(14), y9 - 7.62))
lab("BOOT", (XLm - g(24), y9), "left")
# right side: UART / USB to the programming pads, IO15 strap, PWM and FAULT to the drivers
XRm = pin("U7", "31")[0]
for num, net in (("31", "U0TXD"), ("30", "U0RXD"), ("17", "USB_DN"), ("18", "USB_DP"),
                 ("24", "PWM_WW"), ("25", "PWM_CW")):
    lab(net, pin("U7", num), "right", stub=(5.08, 0))
p15 = pin("U7", "20")
x15 = p15[0] + g(18)
w(p15, (x15, p15[1]))
two("R77", (x15, p15[1]), (x15, p15[1] - 7.62), "2", text="right")
pwr("+3V3", (x15, p15[1] - 7.62))
# FAULT_WW / FAULT_CW: open-drain inputs with 10k pull-ups, fanned out below
for num, net, ref, xj, yrow, xr in (("26", "FAULT_WW", "R26", XRm + g(6), g(286), XRm + g(12)),
                                    ("27", "FAULT_CW", "R46", XRm + g(4), g(302), XRm + g(16))):
    pp = pin("U7", num)
    w(pp, (xj, pp[1]), (xj, yrow), (xr + g(10), yrow))
    two(ref, (xr, yrow), (xr, yrow - 7.62), "2", text="right")
    pwr("+3V3", (xr, yrow - 7.62))
    lab(net, (xr + g(10), yrow), "right")
d.note("GPIO18/19: PWM to the drivers.\n"
       "GPIO20/21: FAULT inputs (open drain,\n"
       "10k pull-ups).\n"
       "GPIO2: NTC (ADC1_CH2).\n"
       "GPIO3: 24 V sense, 2.01 V at 24.1 V.\n"
       "GPIO12/13: native USB; U0TXD/U0RXD and\n"
       "EN/BOOT go to the programming pads.\n"
       "GPIO9 low at reset = download mode.\n"
       "Antenna: U.FL -> 2.4 GHz FPC antenna\n"
       "on the plastic wall, clear of metal.",
       g(146), g(212))

end()

# ====================================================================== 7. connections
begin("Connectors")
d.text("LED-board wires (W1..W5 to W1..W5)", g(352), g(213), size=1.27, bold=True, just="left bottom")
for i, (ref, net) in enumerate((("W1", "+24V"), ("W2", "LEDK_WW"), ("W3", "LEDK_CW"), ("W4", "NTC"),
                                ("W5", "GND"))):
    x, y = g(372), g(218 + 5 * i)
    d.put(ref, x, y, text=(x + 2.6, y - 0.9, x + 2.6, y + 1.5, "left"))
    p = pin(ref, "1")
    if net == "+24V":
        w(p, (p[0] - 5.08, p[1]))
        pwr("+24V", (p[0] - 5.08, p[1]))
    elif net == "GND":
        w(p, (p[0] - 5.08, p[1]))
        gnd((p[0] - 5.08, p[1]))
    else:
        lab(net, p, "left", stub=(-5.08, 0))
d.text("Programming / bench pads", g(352), g(245), size=1.27, bold=True, just="left bottom")
# supplies point up and grounds down, so order the pads to keep the symbols apart
for i, ref in enumerate(["TP3", "TP4", "TP5", "TP6", "TP2", "TP7", "TP8", "TP9", "TP1", "TP10"]):
    col, row = divmod(i, 5)
    x, y = g(374 + 30 * col), g(250 + 6 * row)
    d.put(ref, x, y, 270, text=(x + 3.3, y - 0.9, x + 3.3, y + 1.5, "left"))
    net = dm.PART[ref]["pins"]["1"]
    p = pin(ref, "1")
    if net == "GND":
        w(p, (p[0] - 5.08, p[1]))
        gnd((p[0] - 5.08, p[1]))
    elif net in POWER:
        w(p, (p[0] - 5.08, p[1]))
        pwr(net, (p[0] - 5.08, p[1]))
    else:
        lab(net, p, "left", stub=(-5.08, 0))
for i in range(4):
    d.put("H%d" % (i + 1), g(412 + 14 * (i % 2)), g(220 + 10 * (i // 2)), text=None)
d.note("H1/H2 are in the mains\narea: nylon M3 screws only.", g(410), g(236))

end()

# ====================================================================== root: block diagram
C1, C2, C3, BW = 81.28, 182.88, 284.48, 50.8         # three columns of sheet symbols


def block(name, x, y, h, pins, desc, dx=2.54, just="left top"):
    """Sheet symbol with its pins (shapes from the child sheet) and a short description inside."""
    sp = SPEC[name]
    root.sheet_symbol(name, sp["file"], x, y, BW, h,
                      [(pn, sp["hier"][pn], side, py) for pn, side, py in pins],
                      2 + [q["name"] for q in SHEETS].index(name), sheet_uuid(name))
    root.text(desc, x + dx, y + 3.81, size=1.27, bold=False, just=just)


root.text("OPEN VETTAM 15CCT MAIN BOARD  -  OVERVIEW", C1, 30.48, size=2.5)
root.text("Each block is a sheet (double-click to open). Lines between blocks are the signals that go "
          "from one sheet to another.", C1, 36.83, size=1.27, bold=False)
Y1 = 50.8
block("Mains", C1, Y1, 25.4, [("P_PK", "right", 63.5)],
      "Fuse, MOV, X2, RF1 10R\nbridge, DM filter L1\nvalley-fill PFC\nsurge cap C18 + C19")
block("Flyback", C2, Y1, 25.4, [("P_PK", "left", 63.5)],
      "TNY290K flyback, EFD20\nreinforced isolation\nPC817 + TL431 feedback\nout: +24 V / 0.8 A", dx=12.7)
block("Supply_3V3", C3, Y1, 25.4, [], "LMR51610 buck, 1.1 MHz\n+24V -> +3V3 (3.39 V)")
root.wire(C1 + BW, 63.5, C2, 63.5)
Y2 = 104.14
MCU_PINS = [("PWM_WW", 109.22), ("FAULT_WW", 114.3), ("PWM_CW", 142.24), ("FAULT_CW", 147.32),
            ("NTC", 167.64), ("EN", 170.18), ("BOOT", 172.72), ("U0TXD", 175.26), ("U0RXD", 177.8),
            ("USB_DN", 180.34), ("USB_DP", 182.88)]
block("MCU", C1, Y2, 86.36, [(n, "right", y) for n, y in MCU_PINS],
      "ESP32-C6-MINI-1U\nMatter over Thread\n\nEN / BOOT straps,\nNTC input,\n24 V sense,\nFAULT pull-ups")
for ch, y0 in (("WW", Y2), ("CW", 137.16)):
    block("Driver_" + ch, C2, y0, 25.4,
          [("PWM_" + ch, "left", y0 + 5.08), ("FAULT_" + ch, "left", y0 + 10.16), ("LEDK_" + ch, "right", y0 + 7.62)],
          "TPS922053 buck, 426 mA\n%s" % ("warm white 3000 K" if ch == "WW" else "cool white 5000 K"),
          dx=12.7, just="left top")
block("Connectors", C3, Y2, 86.36,
      [("LEDK_WW", "left", 111.76), ("LEDK_CW", "left", 144.78)] + [(n, "left", y) for n, y in MCU_PINS[4:]],
      "W1..W5: wires to\nthe LED board\n\nTP1..TP10: programming\nand bench pads\n\nH1..H4: M3 mounting",
      dx=BW - 2.54, just="right top")
for n, y in MCU_PINS:
    if n.startswith(("PWM", "FAULT")):
        root.wire(C1 + BW, y, C2, y)
    else:
        root.wire(C1 + BW, y, C3, y)
for y in (111.76, 144.78):
    root.wire(C2 + BW, y, C3, y)
root.text("POWER: AC 230 V -> Mains -> P_BUS (~325 V, HT arrow) -> Flyback (isolated) -> +24 V -> LED drivers and "
          "3.3 V supply -> +3V3 -> MCU.\nPower rails are global power symbols on every sheet, so they are not wired "
          "on this page.", C1, 205.74, size=1.5, bold=False, just="left top")
root.text("ISOLATION: every P_* net (HT and hatched-ground symbols) is mains-referenced.\n"
          "Keep >= 6.4 mm creepage / 4 mm clearance to all other nets. The barrier runs\n"
          "through T1 (reinforced, docs/transformer_spec.md) and U2 (5 kV PC817).",
          C1, 218.44, size=1.5, bold=True, just="left top")
SCH = os.path.join(ROOT, PROJ + ".kicad_sch")
root.write(SCH, "Open Vettam 15CCT main board", paper="A3", company=COMPANY,
           comments=("230 VAC in, isolated 24 V flyback, 2 x TPS922053 CC drivers, ESP32-C6-MINI-1U",
                     "Rev B - designed for <= 11 mm component height"))

# ====================================================================== project files


def netclass_assignments():
    """Net classes by exact KiCad net name, found through the pins (unlabelled nodes get Net-(...) names).
    Exact assignments, not patterns: KiCad mangles patterns holding {slash} and pattern matching is fuzzy."""
    nm = netlist_map(SCH)
    out = {}
    for ref, p in dm.PART.items():
        for num, net in p["pins"].items():
            cls = dm.NET_CLASS.get(net)
            k = nm.get((ref, num))
            if cls and k and not k.startswith("unconnected-"):
                assert out.get(k, cls) == cls, (k, cls, out[k])
                out[k] = cls
    return {k: [v] for k, v in sorted(out.items())}


# unused pins of primary parts (no braces in these, so plain wildcard patterns are safe)
NC_PATTERNS = [{"netclass": "PRI_HV", "pattern": "unconnected-(T1-P_MID*"},
               {"netclass": "PRI_LV", "pattern": "unconnected-(U1-*"}]

pro = {
    "board": {"design_settings": {
        "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2},
        "rules": {"min_clearance": 0.15, "min_track_width": 0.15, "min_via_diameter": 0.5,
                  "min_via_annular_width": 0.13, "min_through_hole_diameter": 0.2, "min_hole_clearance": 0.25,
                  "min_hole_to_hole": 0.25, "min_copper_edge_clearance": 0.3, "min_silk_clearance": 0.0,
                  "min_text_height": 0.6, "min_text_thickness": 0.1},
        "track_widths": [0.0, 0.2, 0.3, 0.5, 0.8, 1.2], "via_dimensions": [{"diameter": 0.0, "drill": 0.0},
                                                                          {"diameter": 0.6, "drill": 0.3}]}},
    "meta": {"filename": PROJ + ".kicad_pro", "version": 3},
    "net_settings": {
        "classes": [
            {"name": "Default", "clearance": 0.15, "track_width": 0.25, "via_diameter": 0.6, "via_drill": 0.3,
             "priority": 2147483647, "wire_width": 6, "bus_width": 12, "line_style": 0,
             "schematic_color": "rgba(0, 0, 0, 0.000)", "pcb_color": "rgba(0, 0, 0, 0.000)"},
            {"name": "PRI_HV", "clearance": 1.0, "track_width": 0.6, "via_diameter": 0.8, "via_drill": 0.4, "priority": 0},
            {"name": "PRI_LV", "clearance": 0.3, "track_width": 0.3, "via_diameter": 0.8, "via_drill": 0.4, "priority": 1},
            {"name": "YMID", "clearance": 2.5, "track_width": 0.5, "via_diameter": 0.8, "via_drill": 0.4, "priority": 2},
            {"name": "PRI_ACL", "clearance": 1.0, "track_width": 1.0, "via_diameter": 0.8, "via_drill": 0.4, "priority": 4},
            {"name": "PRI_DRAIN", "clearance": 1.0, "track_width": 0.6, "via_diameter": 0.8, "via_drill": 0.4, "priority": 5},
            {"name": "Power", "clearance": 0.15, "track_width": 0.6, "via_diameter": 0.6, "via_drill": 0.3, "priority": 3},
        ],
        "meta": {"version": 4},
        "netclass_patterns": NC_PATTERNS,
        "netclass_assignments": netclass_assignments(),
    },
    "pcbnew": {"page_layout_descr_file": ""},
    "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
    "sheets": [[root.root, "Root"]] + [[sheet_uuid(x["name"]), x["name"]] for x in SHEETS],
}
with open(os.path.join(ROOT, PROJ + ".kicad_pro"), "w") as f:
    json.dump(pro, f, indent=2)
with open(os.path.join(ROOT, "fp-lib-table"), "w") as f:
    f.write('(fp_lib_table\n  (version 7)\n  (lib (name "OpenVettamB")(type "KiCad")'
            '(uri "${KIPRJMOD}/../libraries/OpenVettamB.pretty")(options "")(descr "Open Vettam rev B"))\n)\n')
with open(os.path.join(ROOT, "sym-lib-table"), "w") as f:
    f.write('(sym_lib_table\n  (version 7)\n  (lib (name "OpenVettamB")(type "KiCad")'
            '(uri "${KIPRJMOD}/../libraries/OpenVettamB.kicad_sym")(options "")(descr "Open Vettam rev B"))\n)\n')

if "--check" in sys.argv:
    probs = verify(SCH, dm.PART, POWER)
    print("netlist check:", "OK" if not probs else "%d problems" % len(probs))
    for p in probs[:40]:
        print("  ", p)
    ov = pdf_overlaps(SCH)
    print("text overlaps:", len(ov))
    for o in ov[:60]:
        print("  ", o)
