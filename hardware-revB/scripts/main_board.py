"""Create the main board: outline, slot, stackup, nets, footprints at their placement. No routing."""
import math
import os
import uuid as _uuid

import pcbnew

import design_main as design
from placement_main import PLACE, BOARD_W, BOARD_H, CORNER_R, SLOT
from sexpr import parse, find, find1

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "main-board"))
PROJ = "open_vettam_main_revB"
FPDIR = r"C:/Users/angel/AppData/Local/Programs/KiCad/10.0/share/kicad/footprints"
OVLIB = os.path.abspath(os.path.join(HERE, "..", "libraries", "OpenVettamB.pretty"))
NSU = _uuid.UUID("a3c9e5d1-7b42-4f6e-8c1d-2e5f9a0b7c64")
mm = pcbnew.FromMM
STRADDLE = {"T1", "U2", "C7", "C8"}
SILK_REFS = ("U", "J", "T", "F", "RV", "L", "D", "Q", "CX", "TP")


def V(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def sym_uuid(ref):
    return str(_uuid.uuid5(NSU, "sym/" + ref))


def load_netlist():
    t = parse(open(os.path.join(ROOT, "main_netlist.net"), encoding="utf-8").read())
    out = {}
    for n in find(find1(t, "nets"), "net"):
        name = find1(n, "name")[1]
        for nd in find(n, "node"):
            out[(find1(nd, "ref")[1], find1(nd, "pin")[1])] = name
    return out


def load_sheets():
    """{ref: (footprint path "/<sheet uuid>/<symbol uuid>", sheet name, sheet file)} from the netlist,
    so footprints link to their symbols in the hierarchical schematic (schematic parity)."""
    t = parse(open(os.path.join(ROOT, "main_netlist.net"), encoding="utf-8").read())
    out = {}
    for c in find(find1(t, "components"), "comp"):
        props = {find1(p, "name")[1]: (find1(p, "value") or [None, ""])[1] for p in find(c, "property")}
        sheet = find1(find1(c, "sheetpath"), "tstamps")[1]
        out[find1(c, "ref")[1]] = (sheet + find1(c, "tstamps")[1], props.get("Sheetname", ""),
                                   props.get("Sheetfile", ""))
    return out


def design_to_kicad(pin_net=None):
    """{design net name: KiCad net name} through shared pins (labels in the drawing are optional)."""
    pin_net = pin_net or load_netlist()
    out = {}
    for p in design.PARTS:
        for pin, dn in p["pins"].items():
            kn = pin_net.get((p["ref"], pin))
            if kn is None:
                continue
            assert out.setdefault(dn, kn) == kn, (dn, out[dn], kn)
    return out


def rounded_rect(board, w, h, r, layer=pcbnew.Edge_Cuts, x0=0.0, y0=0.0):
    def seg(a, b):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(x0 + a[0], y0 + a[1])); s.SetEnd(V(x0 + b[0], y0 + b[1]))
        s.SetLayer(layer); s.SetWidth(mm(0.1)); board.Add(s)

    def arc(start, mid, end):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(V(x0 + start[0], y0 + start[1]), V(x0 + mid[0], y0 + mid[1]), V(x0 + end[0], y0 + end[1]))
        s.SetLayer(layer); s.SetWidth(mm(0.1)); board.Add(s)
    k = r * (1 - math.sqrt(0.5))
    seg((r, 0), (w - r, 0)); arc((w - r, 0), (w - k, k), (w, r))
    seg((w, r), (w, h - r)); arc((w, h - r), (w - k, h - k), (w - r, h))
    seg((w - r, h), (r, h)); arc((r, h), (k, h - k), (0, h - r))
    seg((0, h - r), (0, r)); arc((0, r), (k, k), (r, 0))


def slot(board, xc, y0, y1, wdt):
    """Milled isolation slot (stadium shape) on Edge.Cuts."""
    r = wdt / 2
    rounded = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    for (a, b) in (((xc - r, y0 + r), (xc - r, y1 - r)), ((xc + r, y0 + r), (xc + r, y1 - r))):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*a)); s.SetEnd(V(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); board.Add(s)
    for (yc, sgn) in ((y0 + r, -1), (y1 - r, 1)):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(V(xc - r, yc), V(xc, yc + sgn * r), V(xc + r, yc))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); board.Add(s)


def build():
    board = pcbnew.CreateEmptyBoard()
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(1.6))
    tb = board.GetTitleBlock()
    tb.SetTitle("Open Vettam 15CCT main board"); tb.SetRevision("B"); tb.SetDate("2026-11-06")
    tb.SetCompany("230 VAC flyback + 2x TPS922053 + ESP32-C6 (Matter/Thread)")
    rounded_rect(board, BOARD_W, BOARD_H, CORNER_R)
    slot(board, *SLOT)

    pin_net = load_netlist()
    sheets = load_sheets()
    nets = {}
    for n in sorted(set(pin_net.values())):
        ni = pcbnew.NETINFO_ITEM(board, n)
        board.Add(ni)
        nets[n] = ni
    for p in design.PARTS:
        if not p["fp"]:
            continue
        lib, name = p["fp"].split(":")
        path = OVLIB if lib == "OpenVettamB" else os.path.join(FPDIR, lib + ".pretty")
        fp = pcbnew.FootprintLoad(path, name)
        fp.SetFPIDAsString(p["fp"])
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        x, y, rot, side = PLACE[p["ref"]]
        fp.SetPosition(V(x, y))
        fp.SetOrientationDegrees(rot)
        board.Add(fp)
        if side == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        path, sname, sfile = sheets[p["ref"]]
        fp.SetPath(pcbnew.KIID_PATH(path))
        fp.SetSheetname(sname)
        fp.SetSheetfile(sfile)
        if p.get("dnp"):
            fp.SetDNP(True)
        for fname, fval in (("MPN", p.get("mpn", "")), ("Description", p.get("desc", ""))):
            if not fval:
                continue
            if fp.HasField(fname):
                fp.GetField(fname).SetText(fval)
            else:
                fp.SetField(fname, fval)
            f = fp.GetField(fname)
            if f:
                f.SetVisible(False)
        for pad in fp.Pads():
            n = pin_net.get((p["ref"], pad.GetNumber()))
            if n:
                pad.SetNet(nets[n])
        r = fp.Reference()
        r.SetTextSize(V(0.9, 0.9)); r.SetTextThickness(mm(0.13))
        if not p["ref"].startswith(SILK_REFS) or p["ref"].startswith("TP"):
            r.SetLayer(pcbnew.B_Fab if side == "B" else pcbnew.F_Fab)
        fp.Value().SetVisible(False)
    return board, nets, pin_net


def courtyard_overlaps(board):
    items = []
    for fp in board.GetFootprints():
        cy = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
        if cy.OutlineCount():
            items.append((fp.GetReference(), fp.IsFlipped(), cy.BBox(), cy))
    out = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a[1] == b[1] and a[2].Intersects(b[2]) and a[3].Collide(b[3]):
                out.append((a[0], b[0]))
    return out


def inside_outline(x, y, m=0.4):
    w, h, r = BOARD_W, BOARD_H, CORNER_R
    if not (m <= x <= w - m and m <= y <= h - m):
        return False
    cx = min(max(x, r), w - r)
    cy = min(max(y, r), h - r)
    return math.hypot(x - cx, y - cy) <= r - m


REV = {}


def zone_violations(board):
    from placement_main import ISO_L, ISO_R
    REV.update({k: d for d, k in design_to_kicad().items()})
    bad = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref in STRADDLE:
            continue
        for pad in fp.Pads():
            n = pad.GetNetname()
            if not n:
                continue
            x = pcbnew.ToMM(pad.GetPosition().x)
            pri = design.is_primary(REV.get(n, n))
            if (pri and x > ISO_L) or (not pri and x < ISO_R):
                bad.append((ref, pad.GetNumber(), n, round(x, 1)))
    return bad


if __name__ == "__main__":
    b, _, _ = build()
    ok = {"U7"}
    ov = courtyard_overlaps(b)
    print("courtyard overlaps:", [o for o in ov if not (set(o) & ok)])
    print("module keepout overlaps:", [o for o in ov if set(o) & ok])
    out = []
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            p = pad.GetPosition()
            if not inside_outline(pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)):
                out.append((fp.GetReference(), pad.GetNumber()))
    print("pads outside outline:", out)
    print("zone violations:", zone_violations(b))
    path = os.path.join(ROOT, "placement_preview.kicad_pcb")
    b.Save(path)
    print("saved", path)
