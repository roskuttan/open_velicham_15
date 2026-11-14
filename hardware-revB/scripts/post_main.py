"""Post-route pass on the main board: silkscreen labels, safety markings, isolation line,
and collision-free placement of every reference designator (no silk over pads, slot or edge)."""
import math
import os

import pcbnew

import main_board
from placement_main import BOARD_W, BOARD_H, CORNER_R, PLACE, SLOT, T1Y

PCB = os.path.join(main_board.ROOT, main_board.PROJ + ".kicad_pcb")
mm = pcbnew.FromMM
MM = pcbnew.ToMM
EDGE = 0.6            # silk to board edge / slot
PAD_M = 0.2           # silk to pad (mask opening + margin)
SILK_M = 0.2          # silk to silk


def V(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def bbox(item):
    r = item.GetBoundingBox()
    return (MM(r.GetLeft()), MM(r.GetTop()), MM(r.GetRight()), MM(r.GetBottom()))


def hit(a, b, m=0.0):
    return not (a[2] + m <= b[0] or b[2] + m <= a[0] or a[3] + m <= b[1] or b[3] + m <= a[1])


def slot_box():
    x, y0, y1, w = SLOT
    return (x - w / 2, y0 - w / 2, x + w / 2, y1 + w / 2)


def on_board(r):
    """r fully inside the outline (rounded corners) and clear of the opto slot, with EDGE margin."""
    if r[0] < EDGE or r[1] < EDGE or r[2] > BOARD_W - EDGE or r[3] > BOARD_H - EDGE:
        return False
    if hit(r, slot_box(), EDGE):
        return False
    for cx, cy in ((CORNER_R, CORNER_R), (BOARD_W - CORNER_R, CORNER_R),
                   (CORNER_R, BOARD_H - CORNER_R), (BOARD_W - CORNER_R, BOARD_H - CORNER_R)):
        for px, py in ((r[0], r[1]), (r[2], r[1]), (r[0], r[3]), (r[2], r[3])):
            inx = px < CORNER_R if cx == CORNER_R else px > BOARD_W - CORNER_R
            iny = py < CORNER_R if cy == CORNER_R else py > BOARD_H - CORNER_R
            if inx and iny and math.hypot(px - cx, py - cy) > CORNER_R - EDGE:
                return False
    return True


class Silk:
    """Obstacle bookkeeping per side: pad openings, silk strokes already on the board."""

    def __init__(self, b):
        self.pads = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
        self.silk = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
        for fp in b.GetFootprints():
            for p in fp.Pads():
                r = bbox(p)
                if p.IsOnLayer(pcbnew.F_Cu) or p.GetDrillSize().x > 0:
                    self.pads[pcbnew.F_SilkS].append(r)
                if p.IsOnLayer(pcbnew.B_Cu) or p.GetDrillSize().x > 0:
                    self.pads[pcbnew.B_SilkS].append(r)
            for g in fp.GraphicalItems():
                ly = g.GetLayer()
                if ly in self.silk and g.Type() == pcbnew.PCB_SHAPE_T:
                    self.add_shape(ly, g)

    def add_shape(self, ly, g):
        if g.GetShape() == pcbnew.SHAPE_T_RECT:          # four strokes, not one filled box
            x0, y0, x1, y1 = bbox(g)
            w = MM(g.GetWidth()) / 2
            for r in ((x0, y0, x1, y0 + 2 * w), (x0, y1 - 2 * w, x1, y1),
                      (x0, y0, x0 + 2 * w, y1), (x1 - 2 * w, y0, x1, y1)):
                self.silk[ly].append(r)
        else:
            self.silk[ly].append(bbox(g))

    def free(self, ly, r, own_pads=()):
        if not on_board(r):
            return False
        if any(hit(r, p, PAD_M) for p in self.pads[ly]):
            return False
        return not any(hit(r, s, SILK_M) for s in self.silk[ly])


def new_text(b, s, size, layer, just=None):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s)
    t.SetLayer(layer)
    t.SetTextSize(V(size, size))
    t.SetTextThickness(mm(max(0.15, size * 0.15)))
    if just == "left":
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    elif just == "right":
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    return t


def place_text(b, S, s, cands, size=1.0, layer=pcbnew.F_SilkS, just=None, sizes=None):
    """Add text at the first candidate position (and size) where it collides with nothing."""
    for sz in (sizes or (size,)):
        for x, y in cands:
            t = new_text(b, s, sz, layer, just)
            t.SetPosition(V(x, y))
            r = bbox(t)
            if S.free(layer, r):
                b.Add(t)
                S.silk[layer].append(r)
                return True
    print("  no free spot for label %r" % s)
    return False


def iso_line(b, S):
    """Dashed primary/secondary boundary on the opto-slot axis, broken around pads, T1 and the slot."""
    xb = SLOT[0]
    y = 0.8
    while y < BOARD_H - 1.0:
        y2 = min(y + 1.2, BOARD_H - 1.0)
        r = (xb - 0.1, y, xb + 0.1, y2)
        if not (T1Y - 5.0 < y < T1Y + 19.0) and S.free(pcbnew.F_SilkS, r):      # T1 body
            s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(V(xb, y)); s.SetEnd(V(xb, y2)); s.SetLayer(pcbnew.F_SilkS); s.SetWidth(mm(0.2))
            b.Add(s)
            S.silk[pcbnew.F_SilkS].append(r)
        y += 2.0


def fp_box(fp):
    boxes = [bbox(p) for p in fp.Pads()]
    for g in fp.GraphicalItems():
        if g.Type() == pcbnew.PCB_SHAPE_T and g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd,
                                                               pcbnew.F_SilkS, pcbnew.B_SilkS):
            boxes.append(bbox(g))
    return (min(r[0] for r in boxes), min(r[1] for r in boxes),
            max(r[2] for r in boxes), max(r[3] for r in boxes))


def place_refs(b, S):
    """Reference designators: keep upright, try around the part, shrink to 0.8 mm, else hide."""
    hidden = []
    first = ("W1", "W2", "W3", "W4", "W5", "J1", "F1", "T1", "U7", "U1", "U4", "U5")   # wiring / key parts win
    fps = sorted(b.GetFootprints(), key=lambda f: (f.GetReference() not in first,
                                                   -(fp_box(f)[2] - fp_box(f)[0]) * (fp_box(f)[3] - fp_box(f)[1])))
    for fp in fps:
        ref = fp.Reference()
        if fp.GetReference().startswith("TP"):  # test pads carry function labels (GND, TX, ...) instead
            ref.SetVisible(False)
            continue
        ref.SetVisible(True)                 # re-evaluated on every run
        ly = pcbnew.B_SilkS if fp.GetLayer() == pcbnew.B_Cu else pcbnew.F_SilkS
        ref.SetLayer(ly)
        ref.SetMirrored(ly == pcbnew.B_SilkS)
        ref.SetTextAngleDegrees(0)
        ref.SetKeepUpright(True)
        x0, y0, x1, y1 = fp_box(fp)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        done = False
        for sz in (1.0, 0.8):
            ref.SetTextSize(V(sz, sz))
            ref.SetTextThickness(mm(0.15))
            ref.SetPosition(V(cx, cy))
            tb = bbox(ref)
            hw, hh = (tb[2] - tb[0]) / 2, (tb[3] - tb[1]) / 2
            g = 0.25
            cands = [(cx, y0 - hh - g), (cx, y1 + hh + g), (x0 - hw - g, cy), (x1 + hw + g, cy),
                     (x0 - hw - g, y0 - hh - g), (x1 + hw + g, y0 - hh - g),
                     (x0 - hw - g, y1 + hh + g), (x1 + hw + g, y1 + hh + g),
                     (cx, cy)]
            for k in (1, 2):                 # a little further out
                d = 0.6 * k
                cands += [(cx, y0 - hh - g - d), (cx, y1 + hh + g + d),
                          (x0 - hw - g - d, cy), (x1 + hw + g + d, cy)]
            for x, y in cands:
                ref.SetPosition(V(x, y))
                r = bbox(ref)
                if S.free(ly, r):
                    S.silk[ly].append(r)
                    done = True
                    break
            if done:
                break
        if not done:
            ref.SetVisible(False)
            hidden.append(fp.GetReference())
    return hidden


def silk_on_pads(b):
    """Footprint silk line segments that run over the footprint's own pad openings go to the Fab layer."""
    n = 0
    for fp in b.GetFootprints():
        pads = [bbox(p) for p in fp.Pads()]
        for g in fp.GraphicalItems():
            if g.Type() == pcbnew.PCB_SHAPE_T and g.GetShape() == pcbnew.SHAPE_T_SEGMENT                     and g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                if any(hit(bbox(g), p, 0.1) for p in pads):
                    g.SetLayer(pcbnew.F_Fab if g.GetLayer() == pcbnew.F_SilkS else pcbnew.B_Fab)
                    n += 1
    return n


def trim_fp_silk(b):
    """Footprint silk strokes that run into the slot or board edge (opto body over the slot) go to the Fab
    layer. They are moved, not deleted: deleting footprint items from Python corrupts KiCad 10's SWIG state."""
    n = 0
    for fp in b.GetFootprints():
        for g in fp.GraphicalItems():
            if g.Type() == pcbnew.PCB_SHAPE_T and g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                if not on_board(bbox(g)):
                    g.SetLayer(pcbnew.F_Fab if g.GetLayer() == pcbnew.F_SilkS else pcbnew.B_Fab)
                    n += 1
    return n


def strip_board_silk(path):
    """Idempotency: drop board-level silkscreen from an earlier run by editing the file text.
    (BOARD.Remove() from Python segfaults in KiCad 10, so nothing is ever deleted through pcbnew.)"""
    s = open(path, encoding="utf-8").read()
    out, pos, n = [], 0, 0
    i = s.find("\n\t(gr_")
    while i >= 0:
        j = s.index("\n\t)", i + 1) + 3
        blk = s[i:j]
        if '(layer "F.SilkS")' in blk or '(layer "B.SilkS")' in blk:
            out.append(s[pos:i])
            pos = j
            n += 1
        i = s.find("\n\t(gr_", j)
    out.append(s[pos:])
    open(path, "w", encoding="utf-8").write("".join(out))
    return n


def main():
    print("old board-level silk items removed:", strip_board_silk(PCB))
    b = pcbnew.LoadBoard(PCB)
    print("footprint silk strokes clipped at slot/edge removed:", trim_fp_silk(b))
    print("footprint silk strokes over pads moved to Fab:", silk_on_pads(b))
    S = Silk(b)
    F, B = pcbnew.F_SilkS, pcbnew.B_SilkS
    # safety and orientation labels first (they matter more than designators)
    place_text(b, S, "MAINS 230V  DANGER", [(x, y) for y in (BOARD_H - 2.6, BOARD_H - 3.2, 84.6, 59.0)
                                              for x in (24.0, 22.0, 26.0, 20.0, 30.0)], 1.0,
               sizes=(1.0, 0.8))
    place_text(b, S, "SELV", [(SLOT[0] + dx, y) for y in (BOARD_H - 2.6, BOARD_H - 3.4, SLOT[2] + 2.0)
                             for dx in (3.0, 6.0)], 1.0, just="left")
    for h in ("H1", "H2"):
        x, y = PLACE[h][0], PLACE[h][1]
        dy = 4.6 if h == "H1" else -4.6
        place_text(b, S, "NYLON M3", [(x, y + dy), (x, y + dy * 1.2), (x + 1.5, y + dy), (x + 3.0, y + dy)], 0.8)
    jx, jy = PLACE["J1"][0], PLACE["J1"][1]
    side = [(5.6, 0), (6.2, 0), (4.6, 0), (4.6, 1.6), (4.6, -1.6), (3.6, 2.2), (0, 3.6), (-4.2, 0)]
    place_text(b, S, "L", [(jx + dx, jy + dy) for dx, dy in side], 1.0, sizes=(1.0, 0.8))
    place_text(b, S, "N", [(jx + dx, jy - 5.08 - dy) for dx, dy in side], 1.0, sizes=(1.0, 0.8))
    # wire pads: the W1..W5 designators sit next to the pads (placed first, below); the signal names go in a
    # legend on the bottom side, because "W1 +24V" does not fit between C12/C13 and the pads
    legend = "W1 +24V  W2 WW-  W3 CW-  W4 NTC  W5 GND"
    if not place_text(b, S, legend, [(x, y) for y in (2.0, 4.0, 26.5, 36.0, 40.0, 45.0) for x in (80.0, 76.0, 72.0)],
                      0.8, layer=pcbnew.B_SilkS, sizes=(0.8, 0.7)):
        for k, part in enumerate(("W1 +24V  W2 WW-  W3 CW-", "W4 NTC  W5 GND")):
            place_text(b, S, part, [(85.0, y + 1.6 * k) for y in (2.0, 26.5, 36.0, 40.0)], 0.8,
                       layer=pcbnew.B_SilkS, sizes=(0.8, 0.7))
    # bottom side: identity, rating, programming pad names
    for s, ys, sz in (("OPEN VETTAM 15CCT main rev B  2026-11", (BOARD_H - 5.2, BOARD_H - 6.2, 86.0, 10.0), (1.0, 0.8)),
                      ("230 VAC 50 Hz, 15 W max, isolated 24 V", (BOARD_H - 3.2, BOARD_H - 4.0, 88.0, 12.4), (0.8,))):
        place_text(b, S, s, [(x, y) for y in ys for x in (34.0, 30.0, 40.0, 50.0, 70.0)], sz[0], layer=B, sizes=sz)
    labels = ["GND", "3V3", "TX", "RX", "EN", "IO9", "D-", "D+"]
    for i, lab in enumerate(labels):
        x, y = PLACE["TP%d" % (i + 1)][0], PLACE["TP%d" % (i + 1)][1]
        dy = -1.9 if i < 4 else 1.9
        place_text(b, S, lab, [(x, y + dy), (x, y + dy * 1.2)], 0.7, layer=B, sizes=(0.7, 0.6))
    place_text(b, S, "PROG", [(82.0, 57.47), (81.6, 57.47), (95.0, 57.47)], 0.8, layer=B, just="right")
    for ref, lab in (("TP9", "24V"), ("TP10", "GND")):          # top-side bench pads
        x, y = PLACE[ref][0], PLACE[ref][1]
        place_text(b, S, lab, [(x, y + 2.0), (x, y - 2.0), (x, y + 2.4)], 0.8, sizes=(0.8, 0.7))
    iso_line(b, S)
    hidden = place_refs(b, S)
    print("hidden designators (no room):", " ".join(sorted(hidden)) or "none")
    b.Save(PCB)
    print("silkscreen added (zones are refilled by kicad-cli DRC with all custom rules)")


if __name__ == "__main__":
    main()
