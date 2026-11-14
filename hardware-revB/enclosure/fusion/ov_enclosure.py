"""Open Vettam 15CCT rev B enclosure generator for Autodesk Fusion.

Run inside Fusion (see run_in_fusion.py). All numbers in mm, heatsink frame:
+Z = light direction, z = -0.85 is the LED-side face of the aluminium heatsink.
Bodies are built with the temporary B-Rep manager and added as base features,
one component per printed / cut part.
"""
import json
import math
import os

import adsk.core
import adsk.fusion

HERE = os.path.dirname(os.path.abspath(__file__))
MM = 0.1                      # Fusion API length unit is cm
EPS = 0.3                     # overshoot of cutting tools, avoids coincident faces

# ---------------------------------------------------------------- parameters
GAP = 18.0                    # LED top to diffuser inner face (optics study)
T_DIFF = 3.0                  # opal acrylic thickness
Z_HS_FIN = -7.85              # fin tips (ceiling side of the heatsink)
Z_HS_BASE = -2.85             # ceiling-side face of the heatsink base disc
Z_HS_TOP = -0.85              # LED-side face of the heatsink
Z_PCB0, Z_PCB1 = -0.05, 1.55  # LED MCPCB (0.8 mm thermal pad below it)
Z_LED = Z_PCB1 + 0.70         # top of a LUXEON 2835
Z_DIF0 = Z_LED + GAP          # diffuser inner face
Z_DIF1 = Z_DIF0 + T_DIFF      # diffuser outer face
LIP = 1.2                     # front lip thickness
Z_FRONT = Z_DIF1 + LIP        # front face of the lamp

R_HS = 65.01                  # heatsink / LED board radius
R_BEZ_I = 65.45               # bezel bore
R_BEZ_O = 68.0                # outer radius of the lamp (dia 136)
R_APER = 61.0                 # lip inner radius (visible aperture dia 122)
R_DIFF = 65.2                 # diffuser disc radius (dia 130.4)
R_CONE0, R_CONE1 = 52.4, 60.5 # reflector cone inner radius at board / at diffuser
T_CONE = 1.2
Z_CONE0 = Z_PCB1 + 1.0        # cone lower edge, clears the 1206 ballast resistors

R_SCREW = 60.0                # M3 pattern shared with heatsink and LED board
SCREW_ANG = [math.degrees(math.atan2(y, x)) for x, y in
             ((55.15, 23.56), (-23.56, 55.15), (-55.15, -23.56), (23.56, -55.15))]
Z_BOSS = 8.0                  # screw pillars of the reflector: the web to the cone starts here
R_BOSS = 3.5
R_SKIRT = R_BEZ_I - 0.25      # reflector skirt / flange radius
FL_PLAY = 0.3                 # axial play of the twist-on bezel (the diffuser rests on the lip)
Z_FL1 = Z_DIF0 - FL_PLAY      # front face of the reflector flange
BZ_TWIST = 18.0               # front bayonet: the bezel twists onto 4 lugs of the reflector
BZ_LUG_W = 14.0
BZ_LUG_ANG0 = SCREW_ANG[0] + 45.0
BZ_ZT0, BZ_ZT1 = 3.6, 5.2     # flat tip of a lug; 45 deg faces on both sides
BZ_LUG_R = 66.6
BZ_GRV_R = 66.85              # groove floor in the bezel wall (1.15 mm skin left)

T_DECK = 1.6
Z_DECK0 = Z_HS_FIN            # deck face that rests on the fin tips
Z_DECK1 = Z_DECK0 - T_DECK    # deck face toward the main board
PCB_CLR = 2.5                 # room for THT pins under the main board
Z_MB1 = Z_DECK1 - PCB_CLR     # main board bottom (solder side), faces the lamp
Z_MB0 = Z_MB1 - 1.6           # main board component side, faces the ceiling
H_PARTS = 10.0
Z_PARTS = Z_MB0 - H_PARTS
T_POD = 1.6
Z_POD_IN = Z_PARTS - 0.6      # inside of the pod roof
Z_CEIL = Z_POD_IN - T_POD     # ceiling plane
R_POD_O = R_BEZ_O
T_WALL = 2.5
R_POD_I = R_POD_O - T_WALL
R_DECK = R_POD_I - 0.3
CH_POD = 6.0                  # chamfer of the pod toward the ceiling
BOARD_ROT = SCREW_ANG[0]      # main board turned so its flat edges face the M3 screws
N_LUG, LUG_W, TWIST = 4, 14.0, 18.0   # bayonet lugs on the deck (deg)
LUG_ANG0 = SCREW_ANG[0] + 45.0
Z_LUG1 = Z_DECK1 - 1.4        # lug sits on a short upstand, behind a ledge of the pod wall
Z_LUG0 = Z_LUG1 - 1.6
R_LUG = R_DECK + 1.5

tm = adsk.fusion.TemporaryBRepManager.get()
P = adsk.core.Point3D.create
V = adsk.core.Vector3D.create
UNION = adsk.fusion.BooleanTypes.UnionBooleanType
DIFF = adsk.fusion.BooleanTypes.DifferenceBooleanType
INTER = adsk.fusion.BooleanTypes.IntersectionBooleanType


def pol(r, deg):
    a = math.radians(deg)
    return r * math.cos(a), r * math.sin(a)


def cyl(z0, z1, r0, r1=None, x=0.0, y=0.0):
    """Cylinder or cone frustum along Z."""
    r1 = r0 if r1 is None else r1
    lo, hi = (z0, z1) if z0 < z1 else (z1, z0)
    ra, rb = (r0, r1) if z0 < z1 else (r1, r0)
    return tm.createCylinderOrCone(P(x * MM, y * MM, lo * MM), ra * MM, P(x * MM, y * MM, hi * MM), rb * MM)


def cutter(z0, z1, r0, r1=None, x=0.0, y=0.0):
    """Like cyl but extended past both ends (radii extrapolated) for clean cuts."""
    r1 = r0 if r1 is None else r1
    lo, hi = (z0, z1) if z0 < z1 else (z1, z0)
    ra, rb = (r0, r1) if z0 < z1 else (r1, r0)
    k = (rb - ra) / (hi - lo)
    return cyl(lo - EPS, hi + EPS, max(ra - k * EPS, 0.01), max(rb + k * EPS, 0.01), x, y)


def box(x, y, z0, z1, lx, ly, deg=0.0):
    """Box centred at (x, y), spanning z0..z1, lx along the direction 'deg', ly across it."""
    a = math.radians(deg)
    lo, hi = min(z0, z1), max(z0, z1)
    obb = adsk.core.OrientedBoundingBox3D.create(
        P(x * MM, y * MM, (lo + hi) / 2 * MM), V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0),
        lx * MM, ly * MM, (hi - lo) * MM)
    return tm.createBox(obb)


def add(a, b):
    tm.booleanOperation(a, b, UNION)
    return a


def sub(a, b):
    tm.booleanOperation(a, b, DIFF)
    return a


def both(a, b):
    tm.booleanOperation(a, b, INTER)
    return a


def ring(z0, z1, ro, ri, ro1=None, ri1=None):
    """Revolved ring; radii may differ at z1 (conical faces)."""
    b = cyl(z0, z1, ro, ro1)
    return sub(b, cutter(z0, z1, ri, ri1))


def sector(z0, z1, ro, ri, cdeg, wdeg):
    """Piece of a ring, wdeg wide, centred on the direction cdeg."""
    rm = (ro + ri) / 2
    x, y = pol(rm, cdeg)
    chord = 2 * ro * math.sin(math.radians(wdeg / 2))
    lx = (ro - ri) + 6.0 + 2 * ro * (1 - math.cos(math.radians(wdeg / 2)))
    return both(ring(z0, z1, ro, ri), box(x, y, z0 - EPS, z1 + EPS, lx, chord, cdeg))


def chamfer_env(z_edge, r_edge, c, z_far):
    """Solid of revolution used with both(): keeps everything inside radius r_edge, with a
    45 deg chamfer of size c on the circular edge at z_edge. z_far is the other end of the part."""
    s = 1.0 if z_edge > z_far else -1.0          # direction from the part toward the edge
    zc = z_edge - s * (c + 1.0)                  # cone starts 1 mm before the chamfer
    env = cyl(z_far - s * 1.0, zc, r_edge + 1.0)
    return add(env, cyl(zc, z_edge + s * EPS, r_edge + 1.0, r_edge - c - EPS))


def fillet_env(z_edge, r_edge, rad, z_far):
    """Like chamfer_env, but rounds the circular edge with radius rad (torus)."""
    s = 1.0 if z_edge > z_far else -1.0
    zt = z_edge - s * rad
    env = cyl(z_far - s * 1.0, zt, r_edge + 1.0)
    add(env, cyl(zt - s * 0.5, z_edge + s * EPS, r_edge - rad))
    tor = tm.createTorus(P(0, 0, 0), V(0, 0, 1), (r_edge - rad) * MM, rad * MM)
    mat = adsk.core.Matrix3D.create()            # createTorus ignores its centre point: move it afterwards
    mat.translation = V(0, 0, zt * MM)
    tm.transform(tor, mat)
    return add(env, tor)


# ------------------------------------------------------------------ front parts
def bezel():
    """Front ring with integral lip. No screws: it twists onto 4 lugs of the reflector (18 deg)."""
    b = ring(Z_HS_BASE, Z_FRONT, R_BEZ_O, R_BEZ_I)
    add(b, ring(Z_DIF1, Z_FRONT, R_BEZ_I + 0.2, R_APER, None, R_APER + 0.9))      # lip, bevelled inside
    both(b, fillet_env(Z_FRONT, R_BEZ_O, 2.2, Z_HS_BASE))
    both(b, chamfer_env(Z_HS_BASE, R_BEZ_O, 0.6, Z_FRONT))
    zc = BZ_ZT0 + BZ_GRV_R - BZ_LUG_R            # 45 deg ledge, lies on the rear cone of the lugs
    zg1 = BZ_ZT1 + (BZ_LUG_R - R_SKIRT) + 0.3
    env = cyl(zc - 1.9, zc, BZ_GRV_R - 1.9, BZ_GRV_R)
    add(env, cyl(zc, zg1, BZ_GRV_R))
    for k in range(4):
        a = BZ_LUG_ANG0 + 90.0 * k
        g = sector(zc - 1.9, zg1, BZ_GRV_R, R_BEZ_I - EPS, a - BZ_TWIST / 2, BZ_LUG_W + 2.0 + BZ_TWIST)
        sub(b, both(g, env))                                                      # lock groove
        sub(b, sector(Z_HS_BASE - EPS, zg1, BZ_GRV_R, R_BEZ_I - EPS, a - BZ_TWIST, BZ_LUG_W + 2.0))  # entry
        x, y = pol(BZ_GRV_R + 0.2, a - BZ_LUG_W / 2 - 1.2)
        add(b, cyl(zc - 0.6, zg1 + 0.5, 0.6, None, x, y))                         # detent rib, 0.15 interference
    return b


def diffuser():
    return cyl(Z_DIF0, Z_DIF1, R_DIFF)


def reflector():
    """White cone + flange + skirt. Carries the 4 M3 inserts (clamps the LED board) and the bezel lugs."""
    b = cyl(Z_CONE0, Z_DIF0, R_CONE0 + T_CONE, R_CONE1 + T_CONE)
    add(b, ring(Z_FL1 - 1.2, Z_DIF0, R_SKIRT, R_CONE1 + 0.3))                     # flange behind the diffuser
    add(b, ring(Z_PCB1 + 0.1, Z_FL1 - 1.2, R_SKIRT, R_SKIRT - 1.2))               # skirt
    for a in SCREW_ANG:                          # screw pillar: grows from the flange, prints flange-down
        x, y = pol(R_SCREW, a)
        p = cyl(Z_PCB1, Z_FL1 - 0.6, R_BOSS, None, x, y)
        lx = R_SKIRT - 0.6 - R_SCREW
        bx, by = pol(R_SCREW + lx / 2, a)
        add(p, box(bx, by, Z_PCB1 + 0.1, Z_FL1 - 0.6, lx, 2 * R_BOSS, a))         # web to the skirt
        bx, by = pol(R_SCREW - 3.0, a)
        add(p, box(bx, by, Z_BOSS, Z_FL1 - 0.6, 6.0, 2 * R_BOSS, a))              # web to the cone
        add(b, p)
        sub(b, cyl(Z_PCB1 - EPS, Z_PCB1 + 5.2, 2.0, None, x, y))                  # M3 heat-set insert, dia 4.0
    sub(b, cutter(Z_CONE0, Z_DIF0, R_CONE0, R_CONE1))                             # optical cavity
    sub(b, cyl(Z_FL1, Z_DIF0 + 1.0, R_BEZ_O))                                     # play to the diffuser
    ri = R_SKIRT - 0.4
    h = BZ_LUG_R - ri
    env = cyl(BZ_ZT0 - h, BZ_ZT0, ri, BZ_LUG_R)
    add(env, cyl(BZ_ZT0, BZ_ZT1, BZ_LUG_R))
    add(env, cyl(BZ_ZT1, BZ_ZT1 + h, BZ_LUG_R, ri))
    for k in range(4):                           # bayonet lugs, 45 deg faces
        a = BZ_LUG_ANG0 + 90.0 * k
        add(b, both(sector(BZ_ZT0 - h, BZ_ZT1 + h, BZ_LUG_R, ri, a, BZ_LUG_W), env))
    return b


# ------------------------------------------------------------------- rear parts
MB_HOLES = {"H1": (12.0, 9.5), "H2": (12.0, 90.5), "H3": (60.0, 15.8), "H4": (59.5, 84.0)}


def mb(bx, by):
    """Main-board coordinate (KiCad, origin top-left, y down) -> lamp frame. Components face the ceiling."""
    x0, y0 = -(bx - 50.0), -(by - 50.0)
    a = math.radians(BOARD_ROT)
    return x0 * math.cos(a) - y0 * math.sin(a), x0 * math.sin(a) + y0 * math.cos(a)


def deck():
    b = cyl(Z_DECK1, Z_DECK0, R_DECK)
    for a in SCREW_ANG:
        x, y = pol(R_SCREW, a)
        add(b, cyl(Z_DECK0, Z_HS_BASE, 4.0, None, x, y))                          # foot on the heatsink rim
        add(b, cyl(Z_DECK1 - 4.5, Z_DECK1, 4.6, None, x, y))                      # well around the screw head
        sub(b, cyl(Z_DECK1 - 4.5 - EPS, Z_DECK1, 3.3, None, x, y))
        sub(b, cutter(Z_DECK1, Z_HS_BASE, 1.7, None, x, y))                       # M3 clearance
    for bx, by in MB_HOLES.values():
        x, y = mb(bx, by)
        add(b, cyl(Z_MB1, Z_DECK1, 3.5, None, x, y))                              # main-board standoff
        sub(b, cyl(Z_MB1 - EPS, Z_DECK0 - 0.5, 1.25, None, x, y))                 # blind pilot, dia 2.5
    add(b, ring(Z_DECK0, Z_PCB1, 4.7, 3.5))                                       # wire tube through the hub
    add(b, cyl(Z_DECK1 - 2.0, Z_DECK1, 5.5))                                      # creepage collar
    sub(b, cutter(Z_DECK1 - 2.0, Z_DECK0, 3.5))
    for i in range(N_LUG):
        a = LUG_ANG0 + i * 360.0 / N_LUG
        add(b, sector(Z_LUG0, Z_DECK1, R_DECK, R_DECK - 1.6, a, LUG_W))           # upstand
        add(b, sector(Z_LUG0, Z_LUG1, R_LUG, R_DECK - 0.5, a, LUG_W))             # bayonet lug
    return b


def pod():
    b = ring(Z_CEIL, Z_DECK0, R_POD_O, R_POD_I)
    add(b, cyl(Z_CEIL, Z_POD_IN, R_POD_O))
    off = T_WALL * math.sqrt(2.0)                # keeps the wall thickness behind the chamfer
    z_end = Z_CEIL + CH_POD + off - T_WALL
    fill = cyl(Z_POD_IN - 0.1, z_end, R_POD_I + 0.3)
    sub(fill, cutter(Z_POD_IN, z_end, R_POD_O - CH_POD + (Z_POD_IN - Z_CEIL) - off, R_POD_I))
    add(b, fill)
    both(b, chamfer_env(Z_CEIL, R_POD_O, CH_POD, Z_DECK0))
    both(b, chamfer_env(Z_DECK0, R_POD_O, 0.6, Z_CEIL))
    zg0, zg1 = Z_LUG0 - 0.3, Z_LUG1 + 0.2        # groove height, lug + play
    for i in range(N_LUG):
        a = LUG_ANG0 + i * 360.0 / N_LUG
        sub(b, sector(zg0, Z_DECK0 + EPS, R_LUG + 0.25, R_POD_I - EPS, a - TWIST, LUG_W + 2.0))   # entry slot
        sub(b, sector(zg0, zg1, R_LUG + 0.25, R_POD_I - EPS, a - TWIST / 2, TWIST + LUG_W + 2.0)) # lock groove
    for da in (75.0, 255.0):                     # two ceiling screws, slotted; clear of the board while twisting
        for k in range(-4, 5):
            x, y = pol(57.0, BOARD_ROT + da + k * 1.5)
            sub(b, cutter(Z_CEIL, Z_POD_IN, 2.25, None, x, y))
    x, y = mb(-5.0, 66.0)                        # mains cable entry, beside terminal J1
    sub(b, cutter(Z_CEIL, Z_POD_IN, 4.5, None, x, y))
    return b


# ------------------------------------------------- reference bodies (not printed)
def led_board(z0=Z_PCB0, z1=Z_PCB1):
    b = ring(z0, z1, R_HS, 6.0)
    for a in SCREW_ANG:
        x, y = pol(R_SCREW, a)
        sub(b, cutter(z0, z1, 1.6, None, x, y))
    return b


def led_parts():
    d = json.load(open(os.path.join(HERE, "led_positions.json")))
    out = {}
    for x, y, deg, warm in d["leds"]:
        k = "LEDs warm" if warm else "LEDs cool"
        p = box(x, y, Z_PCB1, Z_LED, 3.5, 2.8, deg)
        out[k] = add(out[k], p) if k in out else p
    for x, y, deg in d["res"]:
        p = box(x, y, Z_PCB1, Z_PCB1 + 0.55, 3.2, 1.6, deg)
        out["Ballast resistors"] = add(out["Ballast resistors"], p) if "Ballast resistors" in out else p
    return out


def outline(z0, z1, grow=0.0):
    """Main-board outline (100 x 100, R26 corners), turned by BOARD_ROT."""
    b = box(0, 0, z0, z1, 100.0 + 2 * grow, 48.0, BOARD_ROT)
    add(b, box(0, 0, z0, z1, 48.0, 100.0 + 2 * grow, BOARD_ROT))
    for k in range(4):
        x, y = pol(24.0 * math.sqrt(2.0), BOARD_ROT + 45.0 + 90.0 * k)
        add(b, cyl(z0, z1, 26.0 + grow, None, x, y))
    return b


def main_board():
    b = outline(Z_MB0, Z_MB1)
    for bx, by in MB_HOLES.values():
        x, y = mb(bx, by)
        sub(b, cutter(Z_MB0, Z_MB1, 1.6, None, x, y))
    return b


def terminal_j1():
    x, y = mb(6.5, 66.0)
    return box(x, y, Z_MB0 - 10.0, Z_MB0, 8.0, 10.2, BOARD_ROT)


def screws():
    out = None
    for a in SCREW_ANG:
        x, y = pol(R_SCREW, a)
        s = add(cyl(Z_DECK1 - 2.5, Z_DECK1, 2.75, None, x, y), cyl(Z_DECK1 - 0.1, Z_DECK1 + 16.0, 1.5, None, x, y))
        out = add(out, s) if out else s
    return out


# ------------------------------------------------------------------ into Fusion
WHITE, GRAY = "Plastic - Matte (White)", "Plastic - Matte (Gray)"
PARTS = [
    # name, builder, base appearance, colour override (r, g, b) or None, opacity
    ("Bezel", bezel, WHITE, None, 1.0),
    ("Reflector cone", reflector, WHITE, None, 1.0),
    ("Diffuser (opal acrylic 3 mm)", diffuser, "Plastic - Translucent Matte (White)", None, 1.0),
    ("Deck", deck, WHITE, (38, 38, 40), 1.0),               # dark: turns the 5 mm gap into a shadow line
    ("Ceiling pod", pod, WHITE, None, 1.0),
    ("LED board (reference)", led_board, "Paint - Enamel Glossy (White)", None, 1.0),
    ("Thermal pad (reference)", lambda: led_board(Z_HS_TOP, Z_PCB0), GRAY, None, 1.0),
    ("Main board (reference)", main_board, "Paint - Enamel Glossy (Green)", (20, 70, 45), 1.0),
    ("Part envelope 10 mm (reference)", lambda: outline(Z_PARTS, Z_MB0, -1.0), GRAY, (120, 130, 140), 0.35),
    ("Terminal J1 (reference)", terminal_j1, WHITE, (40, 150, 70), 1.0),
    ("M3x16 screws (reference)", screws, "Aluminum - Satin", None, 1.0),
]
LED_LOOK = {"LEDs warm": (255, 190, 90), "LEDs cool": (235, 240, 255), "Ballast resistors": (25, 25, 25)}


def appearance(app, des, base, rgb=None):
    name = base if rgb is None else "OV %d-%d-%d" % rgb
    ap = des.appearances.itemByName(name)
    if ap:
        return ap
    lib = app.materialLibraries.itemByName("Fusion Appearance Library")
    ap = des.appearances.addByCopy(lib.appearances.itemByName(base), name)
    if rgb is not None:
        for prop in ap.appearanceProperties:
            c = adsk.core.ColorProperty.cast(prop)
            if c and prop.name in ("Color", "Diffuse", "Base Color"):
                c.value = adsk.core.Color.create(rgb[0], rgb[1], rgb[2], 255)
    return ap


def put(app, des, name, body, base, rgb=None, opacity=1.0):
    root = des.rootComponent
    for occ in list(root.occurrences):
        if occ.component.name == name:
            occ.deleteMe()
    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = name
    bf = comp.features.baseFeatures.add()
    bf.startEdit()
    comp.bRepBodies.add(body, bf)
    bf.finishEdit()
    nb = comp.bRepBodies.item(0)
    nb.name = name
    nb.appearance = appearance(app, des, base, rgb)
    if opacity < 1.0:
        nb.opacity = opacity
    return nb


def build(only=None):
    app = adsk.core.Application.get()
    des = adsk.fusion.Design.cast(app.activeProduct)
    assert not app.activeDocument.name.startswith("Aluminium_Heat_sink"), "wrong document"
    for name, fn, base, rgb, op in PARTS:
        if only and not any(k.lower() in name.lower() for k in only):
            continue
        nb = put(app, des, name, fn(), base, rgb, op)
        print("%-34s %8.1f cm3  lumps %d" % (name, nb.volume, nb.lumps.count))
    if not only or any("led" in k.lower() for k in only):
        for name, body in led_parts().items():
            put(app, des, name + " (reference)", body, WHITE, LED_LOOK[name])
    print("front z %.2f  ceiling z %.2f  total %.2f mm  dia %.1f" % (Z_FRONT, Z_CEIL, Z_FRONT - Z_CEIL, 2 * R_BEZ_O))
