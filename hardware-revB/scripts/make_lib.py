"""Generate the rev B custom symbol library and the extra footprints (EFD20 transformer,
TR5 fuse, 4032 SMD varistor, radial electrolytics lying flat)."""
import math
import os
import re
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
LIBDIR = os.path.abspath(os.path.join(HERE, "..", "libraries"))
PRETTY = os.path.join(LIBDIR, "OpenVettamB.pretty")
NS = uuid.UUID("0b5e7a10-6f1c-4a8e-9a55-3d2b8c7e1f42")


def U(*k):
    return str(uuid.uuid5(NS, "/".join(map(str, k))))


# ===================================================================== symbols
def eff(h=False, just=None):
    j = " (justify %s)" % just if just else ""
    return "(effects (font (size 1.27 1.27))%s%s)" % (j, " (hide yes)" if h else "")


def prop(n, v, x, y, hide=False, just=None):
    return '    (property "%s" "%s" (at %.2f %.2f 0) %s)\n' % (n, v, x, y, eff(hide, just))


def pin(etype, x, y, ang, name, num, length=2.54, shape="line"):
    return ('      (pin %s %s (at %.2f %.2f %d) (length %.2f) (name "%s" %s) (number "%s" %s))\n'
            % (etype, shape, x, y, ang, length, name, eff(), num, eff()))


def ic_symbol(name, ref, value, fp, desc, left, right, bottom=(), top=(), w=15.24, ds=""):
    """left/right: [(etype, name, num)] top-to-bottom; bottom/top: [(etype, name, num)] left-to-right."""
    n = max(len(left), len(right))
    h = (n + 1) * 2.54
    x0, y0 = -w / 2, h / 2
    s = '  (symbol "%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n' % name
    s += prop("Reference", ref, x0, y0 + 1.27, just="left bottom")
    s += prop("Value", value, x0, -y0 - 1.27, just="left top")
    s += prop("Footprint", fp, 0, 0, True) + prop("Datasheet", ds, 0, 0, True) + prop("Description", desc, 0, 0, True)
    s += '    (symbol "%s_0_1" (rectangle (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.254) (type default)) (fill (type background))))\n' % (name, x0, y0, -x0, -y0)
    s += '    (symbol "%s_1_1"\n' % name
    for i, (et, nm, num) in enumerate(left):
        s += pin(et, x0 - 2.54, y0 - 2.54 * (i + 1), 0, nm, num)
    for i, (et, nm, num) in enumerate(right):
        s += pin(et, -x0 + 2.54, y0 - 2.54 * (i + 1), 180, nm, num)
    for i, (et, nm, num) in enumerate(bottom):
        s += pin(et, 2.54 * round(i - (len(bottom) - 1) / 2), -y0 - 2.54, 90, nm, num)   # centred: clear of side pin names
    for i, (et, nm, num) in enumerate(top):
        s += pin(et, 2.54 * round(i - (len(top) - 1) / 2), y0 + 2.54, 270, nm, num)
    s += "    )\n  )\n"
    return s


def transformer_symbol():
    name = "T_EFD20_Flyback"
    s = '  (symbol "%s" (pin_names (offset 0.5) (hide yes)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n' % name
    s += prop("Reference", "T", 0, 13.97) + prop("Value", name, 0, -13.97)
    s += prop("Footprint", "OpenVettamB:T_EFD20_CPH-10P_Horizontal", 0, 0, True)
    s += prop("Datasheet", "", 0, 0, True)
    s += prop("Description", "EFD20 flyback transformer: primary 1 (B+) .. 3 (drain, dot), split at 2; bias 4 (dot) .. 5; secondary 10 (dot) .. 6", 0, 0, True)
    g = '    (symbol "%s_0_1"\n' % name
    # cores
    g += '      (polyline (pts (xy -0.635 12.7) (xy -0.635 -12.7)) (stroke (width 0.254) (type default)) (fill (type none)))\n'
    g += '      (polyline (pts (xy 0.635 12.7) (xy 0.635 -12.7)) (stroke (width 0.254) (type default)) (fill (type none)))\n'

    def coil(x, y_top, turns, side):
        out = ""
        for k in range(turns):
            yc = y_top - 1.27 - 2.54 * k
            sx = x
            mx = x + (1.27 if side > 0 else -1.27)
            out += ('      (arc (start %.2f %.2f) (mid %.2f %.2f) (end %.2f %.2f) (stroke (width 0) (type default)) (fill (type none)))\n'
                    % (sx, yc + 1.27, mx, yc, sx, yc - 1.27))
        return out
    g += coil(-3.81, 12.7, 4, -1)      # primary 12.7 .. 2.54
    g += coil(-3.81, -2.54, 4, -1)     # bias -2.54 .. -12.7
    g += coil(3.81, 7.62, 6, 1)        # secondary 7.62 .. -7.62
    for (x, y) in ((-5.6, 3.8), (-5.6, -3.8), (5.6, 6.3)):      # dots: drain end, bias A, S_A
        g += '      (circle (center %.2f %.2f) (radius 0.35) (stroke (width 0) (type default)) (fill (type outline)))\n' % (x, y)
    g += "    )\n"
    s += g
    s += '    (symbol "%s_1_1"\n' % name
    # conventional flyback drawing: B+ at the top of the primary, drain at the bottom (dot = drain end)
    s += pin("passive", -7.62, 12.7, 0, "P_B+", "1", 3.81)
    s += pin("no_connect", -7.62, 7.62, 0, "P_MID", "2", 3.81).replace("(length 3.81)", "(length 3.81) (hide yes)")
    s += pin("passive", -7.62, 2.54, 0, "P_DRAIN", "3", 3.81)
    s += pin("passive", -7.62, -2.54, 0, "BIAS_A", "4", 3.81)
    s += pin("passive", -7.62, -12.7, 0, "BIAS_RTN", "5", 3.81)
    s += pin("passive", 7.62, 7.62, 180, "S_A", "10", 3.81)
    s += pin("passive", 7.62, -7.62, 180, "S_RTN", "6", 3.81)
    for i, n in enumerate(("7", "8", "9")):     # unused former pins: hidden (their numbers would overlap)
        s += pin("no_connect", 7.62, -10.16 - 1.27 * i, 180, "NC", n, 3.81).replace(
            "(length 3.81)", "(length 3.81) (hide yes)")
    s += "    )\n  )\n"
    return s


def write_symbols():
    s = '(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor") (generator_version "10.0")\n'
    s += ic_symbol("TPS922053DRR", "U", "TPS922053DRRR", "Package_SON:WSON-12-1EP_3x3mm_P0.5mm_EP1.5x2.5mm_ThermalVias",
                   "65 V 3.6 A buck LED driver, hybrid dimming, WSON-12 (DRR). EP = PGND/AGND",
                   left=[("power_in", "VIN", "1"), ("input", "EN/PWM", "4"), ("input", "ADIM/HD", "3"),
                         ("input", "UVP", "9"), ("passive", "TEMP", "6"), ("passive", "FSET", "7")],
                   right=[("power_out", "SW", "12"), ("input", "CSN", "11"), ("input", "CSP", "10"),
                          ("passive", "COMP", "8"), ("power_out", "VCC", "2"), ("open_collector", "FAULT", "5")],
                   bottom=[("power_in", "GND", "13")], w=17.78,
                   ds="https://www.ti.com/lit/ds/symlink/tps922053.pdf")
    s += ic_symbol("LMR51610DBV", "U", "LMR51610YDBVR", "Package_TO_SOT_SMD:SOT-23-6",
                   "4.5-65 V 1 A buck, 1.1 MHz (Y), SOT-23-6",
                   left=[("power_in", "VIN", "5"), ("input", "EN", "4")],
                   right=[("passive", "CB", "1"), ("power_out", "SW", "6"), ("input", "FB", "3")],
                   bottom=[("power_in", "GND", "2")], w=12.7,
                   ds="https://www.ti.com/lit/ds/symlink/lmr51610.pdf")
    s += transformer_symbol()
    s += ")\n"
    with open(os.path.join(LIBDIR, "OpenVettamB.kicad_sym"), "w", encoding="utf-8") as f:
        f.write(s)


# ===================================================================== footprints
def txt(kind, val, x, y, layer, hide=False, size=1.0):
    h = ' (hide yes)' if hide else ''
    return ('  (property "%s" "%s" (at %.3f %.3f 0) (layer "%s")%s (uuid "%s") (effects (font (size %.2f %.2f) (thickness 0.15))))\n'
            % (kind, val, x, y, layer, h, U(kind, val, x, y), size, size))


def line(x1, y1, x2, y2, layer, w):
    return ('  (fp_line (start %.3f %.3f) (end %.3f %.3f) (stroke (width %.2f) (type solid)) (layer "%s") (uuid "%s"))\n'
            % (x1, y1, x2, y2, w, layer, U("l", x1, y1, x2, y2, layer)))


def rect(x1, y1, x2, y2, layer, w):
    return line(x1, y1, x2, y1, layer, w) + line(x2, y1, x2, y2, layer, w) + line(x2, y2, x1, y2, layer, w) + line(x1, y2, x1, y1, layer, w)


def circle(cx, cy, r, layer, w):
    return ('  (fp_circle (center %.3f %.3f) (end %.3f %.3f) (stroke (width %.2f) (type solid)) (fill no) (layer "%s") (uuid "%s"))\n'
            % (cx, cy, cx + r, cy, w, layer, U("c", cx, cy, r, layer)))


def head(name, descr, attr):
    return ('(footprint "%s"\n  (version 20241229)\n  (generator "pcbnew")\n  (generator_version "10.0")\n  (layer "F.Cu")\n  (descr "%s")\n  (attr %s)\n'
            % (name, descr, attr))


def props(name, y0, y1):
    return (txt("Reference", "REF**", 0, y0, "F.SilkS") + txt("Value", name, 0, y1, "F.Fab")
            + txt("Footprint", "", 0, 0, "F.Fab", True) + txt("Datasheet", "", 0, 0, "F.Fab", True)
            + txt("Description", "", 0, 0, "F.Fab", True))


def tht(num, x, y, drill, dia, shape="circle"):
    return ('  (pad "%s" thru_hole %s (at %.3f %.3f) (size %.2f %.2f) (drill %.2f) (layers "*.Cu" "*.Mask") (remove_unused_layers no) (uuid "%s"))\n'
            % (num, shape, x, y, dia, dia, drill, U("pad", num, x, y)))


def smd(num, x, y, w, h):
    return ('  (pad "%s" smd roundrect (at %.3f %.3f) (size %.2f %.2f) (layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio 0.1) (uuid "%s"))\n'
            % (num, x, y, w, h, U("smd", num, x, y)))


OVM = "${KIPRJMOD}/../libraries/OpenVettamB.3dshapes/"     # models generated by make_3d.py
STK = "${KICAD10_3DMODEL_DIR}/Capacitor_THT.3dshapes/"
CP_ROT = -90                                                 # lays the stock radial can on its side


def model(path, off=(0, 0, 0), rot=(0, 0, 0)):
    return ('  (model "%s" (offset (xyz %.3f %.3f %.3f)) (scale (xyz 1 1 1)) (rotate (xyz %.1f %.1f %.1f)))\n'
            % ((path,) + tuple(off) + tuple(rot)))


def save(name, s):
    with open(os.path.join(PRETTY, name + ".kicad_mod"), "w") as f:
        f.write(s + ")\n")


def write_footprints():
    # ---- EFD20 transformer on Ferroxcube CPH-EFD20-1S-10P (2 x 5 pins, 3.75 mm pitch, rows 17.5 mm)
    #      pin 1..5 primary row (x=0, y=0..15), pin 6..10 secondary row (x=17.5, y=15..0)
    n = "T_EFD20_CPH-10P_Horizontal"
    s = head(n, "EFD20 flyback transformer on Ferroxcube CPH-EFD20-1S-10P coil former; 9.5 mm max height; "
             "primary pins 1-5, secondary pins 6-10, 17.5 mm between rows", "through_hole")
    s += props(n, -4.2, 19.2)
    cx, cy = 8.75, 7.5
    s += rect(cx - 11.85, cy - 10.85, cx + 11.85, cy + 10.85, "F.Fab", 0.1)
    s += rect(cx - 12.1, cy - 11.1, cx + 12.1, cy + 11.1, "F.CrtYd", 0.05)
    s += rect(cx - 11.95, cy - 10.95, cx + 11.95, cy + 10.95, "F.SilkS", 0.12)
    s += circle(-1.6, -1.6, 0.3, "F.SilkS", 0.3)
    s += txt("Reference", "PRI", 2.6, cy, "F.Fab", size=0.8) if False else ""
    for i in range(5):
        s += tht(str(i + 1), 0, 3.75 * i, 1.1, 2.1, "rect" if i == 0 else "circle")
        s += tht(str(6 + i), 17.5, 15 - 3.75 * i, 1.1, 2.1)
    s += model(OVM + "T_EFD20_CPH-10P.step")
    save(n, s)

    # ---- TR5 radial micro fuse, 5.08 mm
    n = "Fuse_TR5_Radial_P5.08mm"
    s = head(n, "Radial TR5 micro fuse (e.g. Littelfuse 392 series), 8.5 mm body, 5.08 mm pitch", "through_hole")
    s += props(n, -5.6, 5.6)
    s += circle(2.54, 0, 4.25, "F.Fab", 0.1) + circle(2.54, 0, 4.4, "F.SilkS", 0.12) + circle(2.54, 0, 4.6, "F.CrtYd", 0.05)
    s += tht("1", 0, 0, 0.8, 1.6) + tht("2", 5.08, 0, 0.8, 1.6)
    s += model(OVM + "Fuse_TR5_392.step")
    save(n, s)

    # ---- 4032 SMD varistor (TDK CU4032K275G2 class)
    n = "Varistor_SMD_4032"
    s = head(n, "SMD metal-oxide varistor 4032 (10.2 x 8.0 mm), e.g. TDK CU4032K275G2 / CU4032K300G2", "smd")
    s += props(n, -5.6, 5.6)
    s += rect(-5.1, -4.0, 5.1, 4.0, "F.Fab", 0.1) + rect(-6.4, -4.7, 6.4, 4.7, "F.CrtYd", 0.05)
    s += line(-2.8, -4.2, 2.8, -4.2, "F.SilkS", 0.12) + line(-2.8, 4.2, 2.8, 4.2, "F.SilkS", 0.12)
    s += smd("1", -4.55, 0, 3.2, 8.4) + smd("2", 4.55, 0, 3.2, 8.4)
    s += model(OVM + "Varistor_SMD_4032.step")
    save(n, s)

    # ---- 2 W fusible wirewound, axial, lying flat (Bourns FW20A class: 6 x 12.5 mm body)
    n = "R_Axial_L12.5mm_D6.0mm_P15.24mm_Horizontal"
    s = head(n, "Axial resistor lying flat, body 12.5 x 6.0 mm, 15.24 mm pitch (2 W fusible wirewound, e.g. Bourns FW20A)",
             "through_hole")
    s += props(n, -4.2, 4.2)
    s += rect(1.37, -3.0, 13.87, 3.0, "F.Fab", 0.1) + rect(1.25, -3.12, 13.99, 3.12, "F.SilkS", 0.12)
    s += rect(-1.3, -3.4, 16.54, 3.4, "F.CrtYd", 0.05)
    s += tht("1", 0, 0, 1.0, 2.0, "rect") + tht("2", 15.24, 0, 1.0, 2.0)
    s += model(OVM + "R_Axial_L12.5mm_D6.0mm_P15.24mm.step")
    save(n, s)

    # ---- stock footprints whose 3D model is missing in KiCad 10: library copies with a generated model
    stock = r"C:/Users/angel/AppData/Local/Programs/KiCad/10.0/share/kicad/footprints"
    for lib, name, mdl in (("Package_SON", "WSON-12-1EP_3x3mm_P0.5mm_EP1.5x2.5mm_ThermalVias", "WSON-12_3x3mm_P0.5mm.step"),
                           ("Fuse", "Fuse_Schurter_UMT250", "Fuse_Schurter_UMT250.step"),
                           ("Inductor_SMD", "L_Wuerth_WE-PD-Typ-LS", "L_Wuerth_WE-PD-Typ-LS_H10.step")):
        src = open(os.path.join(stock, lib + ".pretty", name + ".kicad_mod"), encoding="utf-8").read()
        src = re.sub(r'\(model "[^"]+"', '(model "' + OVM + mdl + '"', src)
        if "(model " not in src:
            src = src.rstrip()[:-1] + model(OVM + mdl) + ")\n"
        with open(os.path.join(PRETTY, name + ".kicad_mod"), "w", encoding="utf-8") as f:
            f.write(src)

    # ---- radial electrolytics, lying flat (leads bent 90 deg, body along +Y)
    for d, L, p in ((8.0, 12.0, 3.5), (10.0, 13.0, 5.0), (10.0, 12.5, 5.0), (10.0, 16.0, 5.0), (10.0, 20.0, 5.0)):
        n = "CP_Radial_D%.1fmm_L%.1fmm_P%.2fmm_LyingFlat" % (d, L, p)
        s = head(n, "Radial electrolytic D%.1f x %.1f mm mounted lying flat (leads bent 90 deg, 1.5 mm bend); "
                 "height = diameter. Pin 1 = +" % (d, L), "through_hole")
        s += props(n, -2.6, 2.0 + L / 2)
        y0, y1 = 1.5, 1.5 + L
        s += rect(-d / 2, y0, d / 2, y1, "F.Fab", 0.1)
        s += rect(-d / 2 - 0.12, y0 - 0.12, d / 2 + 0.12, y1 + 0.12, "F.SilkS", 0.12)
        s += rect(-max(d / 2, p / 2 + 1.2) - 0.3, -1.4, max(d / 2, p / 2 + 1.2) + 0.3, y1 + 0.4, "F.CrtYd", 0.05)
        s += line(-p / 2, -1.9, -p / 2, -1.3, "F.SilkS", 0.15) + line(-p / 2 - 0.3, -1.6, -p / 2 + 0.3, -1.6, "F.SilkS", 0.15)
        s += tht("1", -p / 2, 0, 0.9, 1.7, "rect") + tht("2", p / 2, 0, 0.9, 1.7)
        s += model(OVM + "CP_LyingFlat_D%.1fmm_L%.1fmm_P%.2fmm.step" % (d, L, p))     # exact length (make_3d.py)
        save(n, s)


def write_holes():
    for name, d, ko in (("MountingHole_3.2mm_KO6.4", 3.2, 3.2), ("MountingHole_3.2mm_KO14", 3.2, 7.0),
                        ("MountingHole_3.4mm_KO6.4", 3.4, 3.2)):
        s = head(name, "NPTH %.1f mm mounting hole, %.1f mm diameter copper keepout" % (d, 2 * ko),
                 "exclude_from_pos_files exclude_from_bom")
        s += props(name, -ko - 1.0, ko + 1.0)
        s += circle(0, 0, ko, "F.CrtYd", 0.05) + circle(0, 0, ko, "Cmts.User", 0.1) + circle(0, 0, 2.75, "F.SilkS", 0.12)
        s += ('  (pad "" np_thru_hole circle (at 0 0) (size %.2f %.2f) (drill %.2f) (layers "*.Cu" "*.Mask") (uuid "%s"))'
              % (d, d, d, U(name, "h"))) + chr(10)
        pts = " ".join("(xy %.4f %.4f)" % (ko * math.cos(2 * math.pi * i / 36), ko * math.sin(2 * math.pi * i / 36)) for i in range(36))
        s += ('  (zone (net 0) (net_name "") (layers "F.Cu" "In1.Cu" "In2.Cu" "B.Cu") (uuid "%s") (hatch edge 0.5) (connect_pads (clearance 0)) '
              '(min_thickness 0.25) (filled_areas_thickness no) (keepout (tracks not_allowed) (vias not_allowed) (pads allowed) '
              '(copperpour not_allowed) (footprints allowed)) (placement (enabled no) (sheetname "")) '
              '(fill (thermal_gap 0.5) (thermal_bridge_width 0.5)) (polygon (pts %s)))' % (U(name, "z"), pts)) + chr(10)
        save(name, s)


if __name__ == "__main__":
    write_symbols()
    write_footprints()
    write_holes()
    print("library written:", sorted(os.listdir(PRETTY)))
