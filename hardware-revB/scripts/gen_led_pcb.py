"""Build led-mcpcb/led_mcpcb_revB.kicad_pcb: placement + geometric routing from led_geom.py."""
import math
import os
import sys

import pcbnew

import led_geom as g
from sexpr import parse, find, find1

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "led-mcpcb"))
PROJ = "led_mcpcb_revB"
FPDIR = r"C:/Users/angel/AppData/Local/Programs/KiCad/10.0/share/kicad/footprints"
OVLIB = os.path.abspath(os.path.join(HERE, "..", "libraries", "OpenVettamB.pretty"))
mm = pcbnew.FromMM
TAU = 2 * math.pi


def V(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def load_netlist():
    t = parse(open(os.path.join(ROOT, "led_netlist.net"), encoding="utf-8").read())
    out, meta = {}, {}
    for n in find(find1(t, "nets"), "net"):
        name = find1(n, "name")[1]
        for nd in find(n, "node"):
            out[(find1(nd, "ref")[1], find1(nd, "pin")[1])] = name
    return out


class Builder:
    def __init__(self):
        b = pcbnew.CreateEmptyBoard()
        b.SetCopperLayerCount(2)
        ds = b.GetDesignSettings()
        ds.SetBoardThickness(mm(1.6))
        ds.m_TrackMinWidth = mm(0.3)
        ds.m_MinClearance = mm(0.3)
        ds.m_CopperEdgeClearance = mm(0.5)
        ds.m_HoleClearance = mm(0.3)
        tb = b.GetTitleBlock()
        tb.SetTitle("Open Vettam 15CCT LED MCPCB")
        tb.SetRevision("B")
        tb.SetDate("2026-11-06")
        tb.SetCompany("130 mm aluminium, 1 oz, white mask, black silk")
        self.b = b
        self.pin_net = load_netlist()
        self.nets = {}
        for n in sorted(set(self.pin_net.values())):
            ni = pcbnew.NETINFO_ITEM(b, n)
            b.Add(ni)
            self.nets[n] = ni
        self.fps = {}

    # ---------------------------------------------------------------- geometry
    def edge_circle(self, cx, cy, r):
        s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_CIRCLE)
        s.SetCenter(V(cx, cy))
        s.SetEnd(V(cx + r, cy))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        self.b.Add(s)

    def fp(self, ref, x, y, deg):
        p = g.PART[ref]
        lib, name = p["fp"].split(":")
        path = OVLIB if lib == "OpenVettamB" else os.path.join(FPDIR, lib + ".pretty")
        f = pcbnew.FootprintLoad(path, name)
        f.SetFPIDAsString(p["fp"])
        f.SetReference(ref)
        f.SetValue(p["value"])
        f.SetPosition(V(x, y))
        f.SetOrientationDegrees(deg)
        f.SetPath(pcbnew.KIID_PATH("/" + self.sym_uuid(ref)))
        f.SetSheetname("Root")
        f.SetSheetfile(PROJ + ".kicad_sch")
        for fname, fval in (("MPN", p.get("mpn", "")), ("Description", p.get("desc", ""))):
            if fval:
                if f.HasField(fname):
                    f.GetField(fname).SetText(fval)
                else:
                    f.SetField(fname, fval)
                f.GetField(fname).SetVisible(False)
        for pad in f.Pads():
            n = self.pin_net.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(self.nets[n])
        r = f.Reference()
        r.SetTextSize(V(0.8, 0.8))
        r.SetTextThickness(mm(0.12))
        r.SetLayer(pcbnew.F_Fab)
        f.Value().SetVisible(False)
        self.b.Add(f)
        self.fps[ref] = f
        return f

    def sym_uuid(self, ref):
        import uuid
        return str(uuid.uuid5(uuid.UUID("4f0b2c1e-8a77-4a51-b1a0-6c3d2e9f7a10"), "sym/" + ref))

    def pad_xy(self, ref, num):
        for pad in self.fps[ref].Pads():
            if pad.GetNumber() == num:
                p = pad.GetPosition()
                return (pcbnew.ToMM(p.x), pcbnew.ToMM(p.y))
        raise KeyError((ref, num))

    def seg(self, a, b, w, net):
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(V(*a))
        t.SetEnd(V(*b))
        t.SetWidth(mm(w))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNet(self.nets[net])
        self.b.Add(t)

    def poly(self, pts, w, net):
        for a, b in zip(pts, pts[1:]):
            self.seg(a, b, w, net)

    def arc(self, r, a0, a1, w, net):
        """CCW arc from a0 to a1 (a1 > a0), split into <= 40 deg pieces."""
        n = max(1, int(math.ceil((a1 - a0) / math.radians(40))))
        for i in range(n):
            s0 = a0 + (a1 - a0) * i / n
            s1 = a0 + (a1 - a0) * (i + 1) / n
            t = pcbnew.PCB_ARC(self.b)
            t.SetStart(V(*g.kxy(r, s0)))
            t.SetMid(V(*g.kxy(r, (s0 + s1) / 2)))
            t.SetEnd(V(*g.kxy(r, s1)))
            t.SetWidth(mm(w))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(self.nets[net])
            self.b.Add(t)

    def ring(self, r, w, net, taps, gap=None):
        """Circle (or circle minus a CCW gap (g0, g1)) split at every tap angle."""
        if gap:
            start, end = gap[1], gap[0] + TAU
            while end - start > TAU:
                end -= TAU
            while end < start:
                end += TAU
        else:
            start, end = taps[0], taps[0] + TAU
        cuts = [start, end]
        for t in taps:
            u = start + ((t - start) % TAU)
            if start < u < end:
                cuts.append(u)
        cuts = sorted(set(round(c, 9) for c in cuts))
        for a0, a1 in zip(cuts, cuts[1:]):
            if a1 - a0 > 1e-6:
                self.arc(r, a0, a1, w, net)

    def text(self, s, x, y, size=1.0, angle=0.0, layer=pcbnew.F_SilkS):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetPosition(V(x, y))
        t.SetLayer(layer)
        t.SetTextSize(V(size, size))
        t.SetTextThickness(mm(max(0.12, size * 0.15)))
        t.SetTextAngleDegrees(angle)
        self.b.Add(t)


def offset_poly(pts, d):
    """Offset an open polyline by d along its left normal (miter joins)."""
    def nrm(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        return (-dy / L, dx / L)
    out = []
    for i, p in enumerate(pts):
        if i == 0:
            n = nrm(pts[0], pts[1])
            out.append((p[0] + d * n[0], p[1] + d * n[1]))
        elif i == len(pts) - 1:
            n = nrm(pts[-2], pts[-1])
            out.append((p[0] + d * n[0], p[1] + d * n[1]))
        else:
            n1, n2 = nrm(pts[i - 1], p), nrm(p, pts[i + 1])
            m = (n1[0] + n2[0], n1[1] + n2[1])
            ml = math.hypot(*m)
            m = (m[0] / ml, m[1] / ml)
            k = d / max(0.3, (m[0] * n1[0] + m[1] * n1[1]))
            out.append((p[0] + k * m[0], p[1] + k * m[1]))
    return out


def polar(x, y):
    dx, dy = x - g.CX, -(y - g.CY)
    return math.hypot(dx, dy), math.atan2(dy, dx)


def main():
    B = Builder()
    b = B.b
    B.edge_circle(g.CX, g.CY, g.BOARD_R)
    B.edge_circle(g.CX, g.CY, g.HOLE_R)

    # ------------------------------------------------------------ LEDs
    def pt(k, j):
        if j < 0:
            return g.kxy(g.R_HUB, g.arm_angle(k, 0))
        if j >= g.N_RING:
            return g.kxy(g.R_RES - 1.4625, g.res_angle(k))
        return g.kxy(g.R[j], g.arm_angle(k, j))

    for k in range(g.N_ARM):
        for j in range(g.N_RING):
            prv, nxt, c = pt(k, j - 1), pt(k, j + 1), pt(k, j)
            ux, uy = prv[0] - nxt[0], -(prv[1] - nxt[1])          # math coords (y up)
            deg = math.degrees(math.atan2(uy, ux))
            ref = g.led_ref(k, j)
            B.fp(ref, c[0], c[1], deg)
            a = B.pad_xy(ref, "2")
            # anode pad must face the previous LED (inward along the arm)
            assert math.hypot(a[0] - prv[0], a[1] - prv[1]) < math.hypot(c[0] - prv[0], c[1] - prv[1]), ref
        rr = g.res_angle(k)
        x, y = g.kxy(g.R_RES, rr)
        B.fp("R%d" % (k + 1), x, y, math.degrees(rr))
        p1 = B.pad_xy("R%d" % (k + 1), "1")
        assert polar(*p1)[0] < g.R_RES, "R pad1 must be inside"

    # ------------------------------------------------------------ centre pads + NTC
    for ref, net, val, rel in g.WIRES:
        a = g.C_HUB + math.radians(rel)
        x, y = g.kxy(g.R_PAD, a)
        B.fp(ref, x, y, math.degrees(a - math.pi / 2))
    a_ntc = g.C_HUB + math.radians(112.5)
    x, y = g.kxy(10.9, a_ntc)
    B.fp("TH1", x, y, math.degrees(a_ntc - math.pi / 2))
    for i, (hx, hy) in enumerate(g.HOLES):
        B.fp("H%d" % (i + 1), g.CX + hx, g.CY + hy, 0)

    # ------------------------------------------------------------ hub (+24V)
    taps = [g.arm_angle(k, 0) for k in range(g.N_ARM)] + [g.C_HUB + math.pi]
    # hub ends exactly on the two arms either side of the channel (no dangling stubs)
    B.ring(g.R_HUB, g.W_HUB, "+24V", taps, gap=(g.arm_angle(g.N_ARM - 1, 0), g.arm_angle(0, 0)))
    for k in range(g.N_ARM):
        B.seg(g.kxy(g.R_HUB, g.arm_angle(k, 0)), B.pad_xy(g.led_ref(k, 0), "2"), g.W_HUB, "+24V")
    j1 = B.pad_xy("W1", "1")
    B.seg(j1, g.kxy(g.R_HUB, g.C_HUB + math.pi), g.W_HUB, "+24V")

    # ------------------------------------------------------------ arms
    for k in range(g.N_ARM):
        for j in range(g.N_RING - 1):
            a = B.pad_xy(g.led_ref(k, j), "1")
            c = B.pad_xy(g.led_ref(k, j + 1), "2")
            B.seg(a, c, g.W_ARM, B.pin_net[(g.led_ref(k, j), "1")])
        a = B.pad_xy(g.led_ref(k, g.N_RING - 1), "1")
        c = B.pad_xy("R%d" % (k + 1), "1")
        B.seg(a, c, g.W_ARM, B.pin_net[(g.led_ref(k, g.N_RING - 1), "1")])

    # ------------------------------------------------------------ channel lanes
    axis = [g.kxy(g.R_WRING, g.C_RIM), g.kxy(g.R_CARC, g.C_RIM)]
    for j in range(g.N_RING - 1, -1, -1):
        axis.append(g.kxy(g.R[j], g.C_HUB + j * g.D / 2))
    axis += [g.kxy(g.R_HUB, g.C_HUB), g.kxy(g.R_HUB - 1.6, g.C_HUB)]
    lane_l = offset_poly(axis, +g.LANE_OFF)      # left of travel (rim -> hub)
    lane_r = offset_poly(axis, -g.LANE_OFF)
    # which one is on the CCW side at the rim?
    ccw_first = polar(*lane_l[0])[1] - g.C_RIM
    ccw_first = (ccw_first + math.pi) % TAU - math.pi
    w_lane, c_lane = (lane_l, lane_r) if ccw_first > 0 else (lane_r, lane_l)
    B.poly(w_lane + [B.pad_xy("W2", "1")], g.W_LANE, "/WW-")
    B.poly(c_lane[1:] + [B.pad_xy("W3", "1")], g.W_LANE, "/CW-")
    w_tap = polar(*w_lane[0])[1]
    c_tap = polar(*c_lane[1])[1]

    # ------------------------------------------------------------ rim: CW- arc, hooks, WW- ring
    hook_taps, w_taps = [], [w_tap]
    for k in range(g.N_ARM):
        ref = "R%d" % (k + 1)
        p2 = B.pad_xy(ref, "2")
        r2, a2 = polar(*p2)
        if g.is_warm(k):
            B.seg(p2, g.kxy(g.R_WRING, a2), 0.8, "/WW-")
            w_taps.append(a2)
        else:
            ah = a2 + g.HOOK / r2
            q = g.kxy(r2, ah)
            B.seg(p2, q, g.W_CARC, "/CW-")
            B.seg(q, g.kxy(g.R_CARC, ah), g.W_CARC, "/CW-")
            hook_taps.append(ah)
    # CW- arc: from the first hook CCW of the channel, all the way round to the lane junction
    c_end = min(hook_taps, key=lambda a: (a - c_tap) % TAU)
    B.ring(g.R_CARC, g.W_CARC, "/CW-", hook_taps + [c_tap], gap=(c_tap, c_end))
    B.ring(g.R_WRING, g.W_WRING, "/WW-", w_taps)

    # ------------------------------------------------------------ NTC traces
    th = {B.pin_net[("TH1", n)]: B.pad_xy("TH1", n) for n in ("1", "2")}
    B.seg(th["/NTC"], B.pad_xy("W4", "1"), 0.4, "/NTC")
    B.seg(th["/NTC_GND"], B.pad_xy("W5", "1"), 0.4, "/NTC_GND")

    # ------------------------------------------------------------ fiducials (free spots at r=58.5)
    bad = [h for h in g.hole_angles()] + w_taps
    cands = []
    for i in range(360):
        a = math.radians(i)
        dmin = min(g.angdist(a, x) for x in bad)
        cands.append((dmin, a))
    chosen = []
    for dmin, a in sorted(cands, reverse=True):
        if dmin < math.radians(6):
            break
        if all(g.angdist(a, c) > math.radians(80) for c in chosen):
            chosen.append(a)
        if len(chosen) == 3:
            break
    for i, a in enumerate(chosen):
        x, y = g.kxy(58.6, a)
        B.fp("FID%d" % (i + 1), x, y, 0)

    # ------------------------------------------------------------ silkscreen
    for ref, net, val, rel in g.WIRES:
        a = g.C_HUB + math.radians(rel)
        x, y = g.kxy(7.0, a)
        B.text({"W1": "+", "W2": "W", "W3": "C", "W4": "T", "W5": "G"}[ref], x, y, 0.8)
    for i, a in enumerate(chosen[:2]):
        x, y = g.kxy(60.7, a + math.radians(9))
        deg = math.degrees(a) - 90 + 9
        txt = ["OPEN VETTAM 15CCT LED rev B", "W1 + W2 WW- W3 CW- W4 T W5 G"][i]
        B.text(txt, x, y, 1.0, deg)

    b.Save(os.path.join(ROOT, PROJ + ".kicad_pcb"))
    print("saved; TH0=%.1f deg; fiducials at %s deg" % (math.degrees(g.TH0), [round(math.degrees(a)) for a in chosen]))


if __name__ == "__main__":
    main()
