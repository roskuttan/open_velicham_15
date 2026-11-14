"""Open Vettam 15CCT rev B - LED MCPCB: parts, nets and geometry (single source of truth).

Electrical: common anode (+24V hub), 14 strings of 6 LEDs (7 warm + 7 cool), one 10 ohm
ballast per string, separate WW- / CW- returns to the two TPS922053 drivers.
Driver set point 426 mA/channel (0.47 ohm) -> 61 mA per LED (LUXEON 2835 HE: 65 mA nominal).

Geometry (mm, math angles CCW, y up; converted to KiCad y-down by kxy()):
  * 14 spiral arms x 6 rings. Arm k LED j sits at (R[j], TH0 + k*D + j*D/2) - every ring is
    rotated half a pitch, so each LED's neighbours in the next ring are one warm + one cool.
  * Ring radii follow equal-area annuli -> uniform LED density across the diffuser.
  * Arms alternate warm/cool. Hub (+24V) at r=12.5, ballast resistors straddle the CW- arc
    (r=54.5) so warm strings cross it under the resistor body; WW- ring at r=63.9.
  * A spiral channel between arm 13 and arm 0 brings WW-/CW- back to the centre wire pads.
"""
import math

CX, CY = 100.0, 100.0
BOARD_R = 65.0
HOLE_R = 6.0                       # centre wire hole radius (12 mm)
N_ARM, N_RING = 14, 6
D = 2 * math.pi / N_ARM
R_IN, R_OUT = 16.5, 50.0
R = [math.sqrt(R_IN ** 2 + j * (R_OUT ** 2 - R_IN ** 2) / (N_RING - 1)) for j in range(N_RING)]
R_HUB, W_HUB = 12.5, 1.0
R_RES = 54.5                       # resistor body centre radius (radial orientation)
R_CARC, W_CARC = 54.5, 0.6         # CW- arc under the resistor bodies
R_WRING, W_WRING = 63.9, 0.8       # WW- ring outside the mounting holes
W_ARM = 1.0                        # LED-to-LED traces
W_LANE, LANE_OFF = 0.6, 1.0        # channel lanes (centre offset from channel axis)
R_PAD = 9.3                        # centre wire pads
HOOK = 2.1                         # CW hook tangential offset beside the resistor
# mounting holes: exactly the rev A positions (KiCad-relative x, y-down)
HOLES = [(-55.18, 23.5), (-23.5, -55.17), (23.5, 55.18), (55.17, -23.5)]
HOLE_KO = 3.2


def kxy(r, a):
    return (CX + r * math.cos(a), CY - r * math.sin(a))


def hole_angles():
    return [math.atan2(-y, x) for x, y in HOLES]


def angdist(a, b):
    d = (a - b) % (2 * math.pi)
    return min(d, 2 * math.pi - d)


def pick_th0():
    """Rotate the pattern so nothing that crosses r=56..64 (WW stubs, WW lane) comes near a hole."""
    best = None
    for i in range(0, 3600):
        th0 = math.radians(i / 10.0)
        crossing = [th0 + k * D + 2.75 * D for k in range(0, N_ARM, 2)] + [th0 + 2 * D + LANE_OFF / 60.0]
        m = min(angdist(c, h) for c in crossing for h in hole_angles())
        if best is None or m > best[0]:
            best = (m, th0)
    return best[1]


TH0 = pick_th0()


def arm_angle(k, j):
    return TH0 + k * D + j * D / 2


def is_warm(k):
    return k % 2 == 0


def res_angle(k):
    return TH0 + k * D + 2.75 * D


C_HUB = TH0 - D / 2               # channel axis at the hub / ring 0
C_RIM = TH0 + 2 * D               # channel axis at the rim (= mid between arm 13 and arm 0 at ring 5)

# ------------------------------------------------------------------ parts
PARTS = []


def part(ref, lib, value, fp, pins, mpn="", desc="", lcsc=""):
    PARTS.append(dict(ref=ref, lib=lib, value=value, fp=fp, pins=pins, mpn=mpn, desc=desc, lcsc=lcsc))


LED_FP = "OpenVettamB:LED_LUXEON_2835"
WW_MPN, CW_MPN = "Lumileds L128-3090HA35000K1", "Lumileds L128-5090HA35000K1"


def led_ref(k, j):
    return "D%d" % (k * N_RING + j + 1)


def node(k, j):
    """net between LED j and LED j+1 of arm k (j=5: LED6 cathode -> ballast)."""
    return "/ARM%02d_N%d" % (k + 1, j + 1)


for k in range(N_ARM):
    warm = is_warm(k)
    for j in range(N_RING):
        a_net = "+24V" if j == 0 else node(k, j - 1)
        part(led_ref(k, j), "Device:LED", "WW 3000K" if warm else "CW 5000K", LED_FP,
             {"2": a_net, "1": node(k, j)}, WW_MPN if warm else CW_MPN,
             "LUXEON 2835 HE 90CRI, 65 mA, Vf 2.71 V typ")
    part("R%d" % (k + 1), "Device:R", "15R", "Resistor_SMD:R_1206_3216Metric",
         {"1": node(k, N_RING - 1), "2": "/WW-" if warm else "/CW-"},
         "Panasonic ERJ-P08F15R0V (1206 15R 1% 0.66 W anti-surge)",
         "String ballast: 0.92 V at 61 mA; survives a shorted LED (0.39 W, sim/lv)")
part("TH1", "Device:Thermistor_NTC", "10k B3380", "Resistor_SMD:R_0603_1608Metric",
     {"1": "/NTC", "2": "/NTC_GND"}, "Murata NCP18XH103F03RB", "LED board temperature (to ESP32 ADC)")
WIRES = [("W1", "+24V", "+24V (LED anode)", 180.0), ("W2", "/WW-", "WW- (warm return)", 30.0),
         ("W3", "/CW-", "CW- (cool return)", -30.0), ("W4", "/NTC", "NTC", 135.0),
         ("W5", "/NTC_GND", "NTC GND", 90.0)]
for ref, net, val, _ in WIRES:
    part(ref, "Connector_Generic:Conn_01x01", val, "OpenVettamB:WirePad_SMD_2.2x3.2mm", {"1": net},
         "", "Solder pad for wire from main board (through centre hole)")
for i in range(4):
    part("H%d" % (i + 1), "Mechanical:MountingHole", "M3", "OpenVettamB:MountingHole_3.4mm_KO6.4", {},
         "", "Heatsink screw (rev A position)")
for i in range(3):
    part("FID%d" % (i + 1), "Mechanical:Fiducial", "FID", "OpenVettamB:Fiducial_1mm_Mask2mm", {}, "", "")

PART = {p["ref"]: p for p in PARTS}


def nets():
    out = {}
    for p in PARTS:
        for pin, n in p["pins"].items():
            out.setdefault(n, []).append((p["ref"], pin))
    return out


if __name__ == "__main__":
    print("radii", [round(r, 2) for r in R], "TH0 deg", round(math.degrees(TH0), 1))
    print(len(PARTS), "parts", len(nets()), "nets")
    m = min(angdist(c, h) for c in [res_angle(k) for k in range(0, N_ARM, 2)] for h in hole_angles())
    print("min WW-stub to hole angle (deg)", round(math.degrees(m), 1))
