"""Write led-mcpcb/led_mcpcb_revB.kicad_sch from led_geom.py (A3, wired drawing).

Each string is a vertical column: +24V rail on top, 6 LEDs (anode up), the 10R ballast, then the
WW- / CW- return rail. Warm strings on the left half, cool strings on the right half.
`--check` verifies the netlist against led_geom.py and looks for overlapping text in the plot.
"""
import json
import os
import sys

import led_geom as g
from schdraw import Draw, verify, pdf_overlaps

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "led-mcpcb"))
PROJ = "led_mcpcb_revB"
NSU = "4f0b2c1e-8a77-4a51-b1a0-6c3d2e9f7a10"
POWER = {"+24V": "power:+24V"}
G = 1.27


def gg(n):
    return round(n * G, 3)


def strip(p):
    q = dict(p)
    q["pins"] = {k: v.lstrip("/") for k, v in p["pins"].items()}
    return q


PARTS = {ref: strip(p) for ref, p in g.PART.items()}


def main():
    d = Draw(PROJ, NSU, POWER, None, PARTS)
    d.frame(12.7, 12.7, 407.67, 139.7, "LED STRINGS: 7 warm (3000 K) + 7 cool (5000 K), 6 LEDs each, common anode")
    warm = [k for k in range(g.N_ARM) if g.is_warm(k)]
    cool = [k for k in range(g.N_ARM) if not g.is_warm(k)]
    Y_RAIL, Y0 = gg(26), gg(32)                 # +24V rail, first LED anode
    for half, (arms, x0, ret) in enumerate(((warm, gg(30), "WW-"), (cool, gg(180), "CW-"))):
        xs = [x0 + gg(20) * i for i in range(len(arms))]
        Y_RET = Y0 + gg(8) * g.N_RING + gg(10)
        d.w((xs[0] - gg(6), Y_RAIL), (xs[-1], Y_RAIL))
        d.psym("+24V", (xs[0] - gg(6), Y_RAIL))
        d.w((xs[0], Y_RET), (xs[-1] + gg(8), Y_RET))
        d.lab(ret, (xs[-1] + gg(8), Y_RET), "right")
        for x, k in zip(xs, arms):
            d.text("Arm %d" % (k + 1), x - 2.5, Y_RAIL - 4.0, size=1.27, bold=False)
            d.w((x, Y_RAIL), (x, Y0))
            y = Y0
            for j in range(g.N_RING):
                ref = g.led_ref(k, j)
                d.two(ref, (x, y), (x, y + 7.62), "2")              # anode up
                if j < g.N_RING - 1:
                    d.w((x, y + 7.62), (x, y + gg(8)))
                y += gg(8)
            last = y - gg(8) + 7.62
            d.w((x, last), (x, last + 2.54))
            d.two("R%d" % (k + 1), (x, last + 2.54), (x, last + 2.54 + 7.62), "1")
            d.w((x, last + 2.54 + 7.62), (x, Y_RET))
    d.note("Ballast 15 Ohm (0.66 W 1206): 0.92 V at 61 mA, shares current between strings (0.39 W per channel).\n"
           "Drivers on the main board: 426 mA per channel (0.47 Ohm) / 7 strings = 61 mA per LED.\n"
           "WW- and CW- are NOT ground: they sit ~7 V below +24 V. The NTC has its own return wire (W5).\n"
           "On the board the arms are interleaved spirals (warm / cool alternate) for colour blending.",
           gg(14), gg(98))
    # wire pads
    d.frame(12.7, 142.24, 190.5, 200.66, "WIRE PADS (to the main board through the 12 mm centre hole)")
    for i, (ref, net, val, _) in enumerate(g.WIRES):
        x, y = gg(26) + gg(28) * i, gg(132)
        d.put(ref, x, y, text=(x + 2.6, y - 0.9, x + 2.6, y + 1.5, "left"))
        p = d.pin(ref, "1")
        n = net.lstrip("/")
        if n == "+24V":                         # +24V comes in on this pad: PWR_FLAG on its wire for ERC
            d.w(p, (p[0] - 7.62, p[1]))
            d.psym("+24V", (p[0] - 7.62, p[1]))
            d.flag_at((p[0] - 3.81, p[1]))
        else:
            d.lab(n, p, "left", stub=(-2.54, 0))
    d.note("W1..W5 here connect to W1..W5 on the main board.", gg(14), gg(144))
    # NTC
    d.frame(193.04, 142.24, 250.19, 200.66, "TEMPERATURE")
    x = gg(162)
    d.lab("NTC", (x, gg(124)), "left", stub=(-2.54, 0))
    d.two("TH1", (x, gg(124)), (x, gg(136)), "1")
    d.lab("NTC_GND", (x, gg(136)), "left", stub=(-2.54, 0))
    d.note("10k NTC (B 3380)\nat the LED board centre.", gg(154), gg(145))
    # mechanical
    d.frame(252.73, 142.24, 295.91, 200.66, "MECHANICAL")
    for i in range(4):
        d.put("H%d" % (i + 1), gg(204) + gg(12) * (i % 2), gg(124) + gg(10) * (i // 2), text=None)
    for i in range(3):
        d.put("FID%d" % (i + 1), gg(204) + gg(10) * i, gg(146), text=None)
    d.finish()
    sch = os.path.join(ROOT, PROJ + ".kicad_sch")
    d.write(sch, "Open Vettam 15CCT LED MCPCB",
            company="Open Vettam - Matter over Thread CCT surface light",
            comments=("130 mm aluminium MCPCB, single layer, 84 x LUXEON 2835 HE",
                      "Rev B: common anode, interleaved spiral arms for colour blending"))
    return sch


def write_project():
    pro = {
        "board": {"design_settings": {
            "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2},
            "rules": {"min_clearance": 0.3, "min_track_width": 0.3, "min_via_diameter": 0.6,
                      "min_through_hole_diameter": 0.3, "min_hole_clearance": 0.3,
                      "min_hole_to_hole": 0.5, "min_copper_edge_clearance": 0.5,
                      "min_silk_clearance": 0.0, "min_text_height": 0.6, "min_text_thickness": 0.1},
            "track_widths": [0.0, 0.6, 0.8, 1.0], "via_dimensions": [{"diameter": 0.0, "drill": 0.0}]}},
        "meta": {"filename": PROJ + ".kicad_pro", "version": 3},
        "net_settings": {"classes": [{"name": "Default", "clearance": 0.3, "track_width": 1.0,
                                      "via_diameter": 0.8, "via_drill": 0.4, "priority": 2147483647,
                                      "wire_width": 6, "bus_width": 12, "line_style": 0,
                                      "schematic_color": "rgba(0, 0, 0, 0.000)",
                                      "pcb_color": "rgba(0, 0, 0, 0.000)"}],
                         "meta": {"version": 4}},
        "pcbnew": {"page_layout_descr_file": ""},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [[Draw(PROJ, NSU, {}, None, {}).root, "Root"]],
    }
    with open(os.path.join(ROOT, PROJ + ".kicad_pro"), "w") as f:
        json.dump(pro, f, indent=2)
    with open(os.path.join(ROOT, "fp-lib-table"), "w") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "OpenVettamB")(type "KiCad")'
                '(uri "${KIPRJMOD}/../libraries/OpenVettamB.pretty")(options "")(descr "Open Vettam rev B"))\n)\n')


if __name__ == "__main__":
    write_project()
    sch = main()
    if "--check" in sys.argv:
        probs = verify(sch, PARTS, POWER)
        print("netlist check:", "OK" if not probs else "%d problems" % len(probs))
        for p in probs[:30]:
            print("  ", p)
        ov = pdf_overlaps(sch)
        print("text overlaps:", len(ov))
        for o in ov[:40]:
            print("  ", o)
