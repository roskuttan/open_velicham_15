"""Generate STEP models for the custom / model-less footprints (libraries/OpenVettamB.3dshapes).

Dimensions from the datasheets; shapes are simplified but heights and footprints are true, so the
STEP export is usable for the housing fit check. Model coordinates: x right, y up (= -footprint y),
z up from the board, origin = footprint origin.
"""
import os

from stepgen import Step

OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "libraries", "OpenVettamB.3dshapes"))
BLACK, DGREY, GREY, SILVER = (0.10, 0.10, 0.10), (0.25, 0.25, 0.27), (0.55, 0.55, 0.57), (0.80, 0.80, 0.82)
GOLD, BLUE, YELLOW, MOVBLUE = (0.85, 0.68, 0.25), (0.15, 0.30, 0.55), (0.92, 0.80, 0.25), (0.12, 0.22, 0.45)
WHITE, GREEN = (0.92, 0.92, 0.90), (0.10, 0.40, 0.20)


def fy(y):
    """footprint y (down) -> model y (up)"""
    return -y


def wson12():
    """TI DRR WSON-12 3 x 3 x 0.75 mm, 6 leads per side at 0.5 mm (x = +-1.45)."""
    s = Step("WSON-12_3x3mm_P0.5mm")
    s.box(-1.5, 1.5, -1.5, 1.5, 0.02, 0.75, BLACK)
    for k in range(6):
        y = -1.25 + 0.5 * k
        for sx in (-1, 1):
            s.box(sx * 1.10, sx * 1.52, y - 0.125, y + 0.125, 0.0, 0.20, SILVER)
    s.cyl(-1.0, 1.0, 0.18, 0.75, 0.77, WHITE, n=12)           # pin-1 dot (pin 1 top-left)
    return s


def esp32_c6_mini_1u():
    """ESP32-C6-MINI-1U: 13.2 x 12.5 x 2.4 mm, shield can, U.FL near the top edge."""
    s = Step("ESP32-C6-MINI-1U")
    s.box(-6.6, 6.6, fy(-6.85), fy(5.65), 0.0, 0.8, GREEN)          # module PCB
    s.box(-6.1, 6.1, fy(-4.1), fy(5.15), 0.8, 2.4, SILVER)         # shield can
    s.box(2.6, 5.6, fy(-6.55), fy(-4.35), 0.8, 1.6, SILVER)        # U.FL base
    s.cyl(4.1, fy(-5.45), 0.95, 1.6, 2.05, GOLD, n=20)             # U.FL plug socket
    return s


def fuse_tr5():
    """Littelfuse 392 TR5: 8.5 mm diameter x 7.9 mm high, pins at x = 0 and 5.08."""
    s = Step("Fuse_TR5_392")
    s.cyl(2.54, 0.0, 4.25, 0.3, 7.9, BLACK, n=36)
    s.cyl(2.54, 0.0, 3.0, 7.9, 8.0, DGREY, n=36)
    for x in (0.0, 5.08):
        s.box(x - 0.3, x + 0.3, -0.3, 0.3, -3.0, 0.3, SILVER)
    return s


def mov_4032():
    """TDK CU4032 SMD varistor: 10.2 x 8.0 mm, 4.5 mm high (275 V parts), terminals at the ends."""
    s = Step("Varistor_SMD_4032")
    s.box(-4.3, 4.3, -4.0, 4.0, 0.05, 4.5, MOVBLUE)
    for sx in (-1, 1):
        s.box(sx * 4.3, sx * 5.1, -4.0, 4.0, 0.0, 4.5, SILVER)
    return s


def efd20():
    """EFD20/10/7 3F3 core on a Ferroxcube CPH-EFD20-1S-10P former, horizontal, 9.5 mm max.
    Pins 1-5 at x = 0, pins 6-10 at x = 17.5; body centred at footprint (8.75, 7.5)."""
    s = Step("T_EFD20_CPH-10P")
    cx, cy = 8.75, fy(7.5)
    # former: two pin rails along the pin rows and a base plate
    for x0 in (-1.6, 15.9):
        s.box(x0, x0 + 3.2, cy - 10.0, cy + 10.0, 0.4, 3.2, BLACK)
    s.box(cx - 7.2, cx + 7.2, cy - 10.0, cy + 10.0, 0.4, 1.4, BLACK)
    # winding (polyester tape, yellow) on the bobbin, axis along y
    s.box(cx - 6.8, cx + 6.8, cy - 7.4, cy + 7.4, 1.4, 6.6, YELLOW)
    # core: EFD20 halves, 20 mm across the winding, 6.65 mm thick, outer legs + top/bottom plates
    s.box(cx - 10.0, cx + 10.0, cy - 3.33, cy + 3.33, 6.6, 9.5, DGREY)       # top plate (over the winding)
    for sx in (-1, 1):
        s.box(cx + sx * 7.0, cx + sx * 10.0, cy - 3.33, cy + 3.33, 1.4, 6.6, DGREY)   # outer legs
    for x in (0.0, 17.5):
        for k in range(5):
            y = fy(3.75 * k)
            s.box(x - 0.35, x + 0.35, y - 0.35, y + 0.35, -3.0, 0.4, SILVER)
    return s


def fuse_umt250():
    """Schurter UMT 250: 10.1 x 3.0 x 3.0 mm ceramic body, end caps."""
    s = Step("Fuse_Schurter_UMT250")
    s.box(-4.3, 4.3, -1.5, 1.5, 0.05, 3.0, (0.86, 0.82, 0.70))
    for sx in (-1, 1):
        s.box(sx * 4.3, sx * 5.05, -1.55, 1.55, 0.0, 3.05, SILVER)
    return s


def inductor_wepd_ls_h10():
    """Wurth WE-PD 1210 (7447709222): 12 x 12 x 10 mm shielded drum."""
    s = Step("L_Wuerth_WE-PD-Typ-LS_H10")
    s.box(-6.0, 6.0, -6.0, 6.0, 0.1, 10.0, BLACK)
    s.cyl(0.0, 0.0, 3.2, 10.0, 10.05, DGREY, n=32)
    for sx in (-1, 1):
        s.box(sx * 5.2, sx * 6.15, -2.5, 2.5, 0.0, 0.35, SILVER)
    return s


def axial_resistor():
    """Fusible wirewound 2 W (Bourns FW20A class): 6.0 x 12.5 mm body, 15.24 mm pitch, lying flat."""
    s = Step("R_Axial_L12.5mm_D6.0mm_P15.24mm")
    r = 3.0
    s.cyl_x(0.0, r, r, 1.37, 13.87, (0.55, 0.62, 0.70), n=28)
    for x0, x1 in ((0.0, 1.37), (13.87, 15.24)):
        s.cyl_x(0.0, r, 0.4, x0, x1, SILVER, n=12)
    for x in (0.0, 15.24):
        s.cyl(x, 0.0, 0.4, -3.0, r, SILVER, n=12)
    return s


def cp_lying(d, L, p):
    """Radial electrolytic lying flat: pins at x = -+p/2, y = 0; can along footprint +y from 1.5 to 1.5 + L."""
    s = Step("CP_LyingFlat_D%.1fmm_L%.1fmm" % (d, L))
    r = d / 2
    s.cyl_y(0.0, r, r, fy(1.5), fy(1.5 + L - 0.4), (0.13, 0.33, 0.68), n=36)
    s.cyl_y(0.0, r, r - 0.6, fy(1.5 + L - 0.4), fy(1.5 + L), SILVER, n=36)     # vent end
    s.cyl_y(0.0, r, r - 0.3, fy(1.5), fy(1.8), BLACK, n=36)                   # rubber seal
    for x in (-p / 2, p / 2):
        s.cyl_y(x, r, 0.3, fy(0.0), fy(1.5), SILVER, n=10)
        s.cyl(x, 0.0, 0.3, -3.0, r, SILVER, n=10)
    return s


CP_SIZES = ((8.0, 12.0, 3.5), (10.0, 13.0, 5.0), (10.0, 12.5, 5.0), (10.0, 16.0, 5.0), (10.0, 20.0, 5.0))


def main():
    os.makedirs(OUT, exist_ok=True)
    makers = [("WSON-12_3x3mm_P0.5mm.step", wson12), ("ESP32-C6-MINI-1U.step", esp32_c6_mini_1u),
              ("Fuse_TR5_392.step", fuse_tr5), ("Varistor_SMD_4032.step", mov_4032),
              ("T_EFD20_CPH-10P.step", efd20), ("Fuse_Schurter_UMT250.step", fuse_umt250),
              ("L_Wuerth_WE-PD-Typ-LS_H10.step", inductor_wepd_ls_h10),
              ("R_Axial_L12.5mm_D6.0mm_P15.24mm.step", axial_resistor)]
    for d, L, p in CP_SIZES:
        makers.append(("CP_LyingFlat_D%.1fmm_L%.1fmm_P%.2fmm.step" % (d, L, p), lambda d=d, L=L, p=p: cp_lying(d, L, p)))
    for fn, maker in makers:
        maker().write(os.path.join(OUT, fn))
        print("wrote", fn)


if __name__ == "__main__":
    main()
