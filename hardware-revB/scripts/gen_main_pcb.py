"""Place, route, pour and save the main board (open_vettam_main_revB.kicad_pcb)."""
import math
import os
import sys
import time

import numpy as np
import pcbnew

import design_main as dm
import main_board
from placement_main import BOARD_W, BOARD_H, CORNER_R, ISO_L, ISO_R, SLOT, PLACE, OPTO_X, OPTO_Y
from router import RES
from router2 import Router2

ROOT = main_board.ROOT
PCB = os.path.join(ROOT, main_board.PROJ + ".kicad_pcb")
mm = pcbnew.FromMM

# clearance classes come from design_main.NET_CLASS (design net names); KiCad net names are mapped
# to design names through the pins (DMAP / RMAP), so unlabelled schematic nodes are fine.
HV = {n for n, c in dm.NET_CLASS.items() if c == "PRI_HV"} | {"P_ACL"}
LV = {n for n, c in dm.NET_CLASS.items() if c == "PRI_LV"}
DMAP, RMAP = {}, {}
WIDTH = {   # net: (width, neck)
    "P_ACL": (1.0, None), "P_ACN": (1.0, None), "P_ACLF": (1.0, None), "P_BUSIN": (1.0, None),
    "P_BUS": (1.0, None), "P_DRAIN": (1.0, 0.6), "P_GND": (1.0, 0.6), "P_CLR": (0.6, None),
    "P_CLAMP": (0.6, None), "P_XB": (0.4, None), "P_UVM": (0.4, None), "P_EN": (0.4, 0.3),
    "P_BP": (0.4, 0.3), "P_BIASA": (0.5, None), "P_BIASD": (0.4, None), "P_BIAS": (0.4, None),
    "P_OVP": (0.3, None), "YMID": (0.6, None), "P_ACR": (1.0, None), "P_VFA": (0.8, None),
    "P_VFR": (0.8, None), "P_VFB": (0.8, None), "P_PK": (0.8, None), "P_UVM2": (0.4, None),
    "S_A": (1.5, None), "VOUT": (1.5, None), "S_SNB": (0.4, None), "+24V": (1.0, 0.3),
    "SW_WW": (0.6, 0.25), "SW_CW": (0.6, 0.25), "CSN_WW": (0.5, 0.22), "CSN_CW": (0.5, 0.22),
    "LEDK_WW": (0.5, 0.3), "LEDK_CW": (0.5, 0.3), "+3V3": (0.4, 0.25), "SW3": (0.6, 0.3),
    "FB_LED": (0.3, None), "FB_K": (0.3, None),
}
for _ch in ("WW", "CW"):
    for _n in ("CSP", "UVP", "EN", "VCC", "COMP", "FSET", "TEMP", "FAULT", "CMP"):
        WIDTH[_n + "_" + _ch] = (0.2, None)
ORDER_FIRST = ["P_DRAIN", "P_BUS", "P_EN", "P_BP", "S_A", "VOUT"] + \
    [n + "_" + ch for ch in ("WW", "CW") for n in ("FSET", "COMP", "CMP", "UVP", "CSP", "TEMP", "EN", "VCC")] + \
    ["PWM_WW", "PWM_CW", "FAULT_WW", "FAULT_CW",
     "CSN_WW", "CSN_CW", "SW_WW", "SW_CW", "LEDK_WW", "LEDK_CW",
               "SW3", "CB", "P_BUS", "P_BUSIN", "P_ACL", "P_ACLF", "P_ACN", "P_CLR", "P_CLAMP", "P_GND"]
PLANES = {"GND": pcbnew.In1_Cu, "+24V": pcbnew.In2_Cu}


def V(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def bare(n):
    """KiCad net name -> design net name (falls back to the label text)."""
    return RMAP.get(n, n.lstrip("/"))


def net_class(n):
    if n.startswith("unconnected-(T1-P_MID"):
        return "HV"
    if n.startswith("unconnected-(U1-"):
        return "LV"
    if n.startswith("unconnected-"):
        return "NC"
    n = bare(n)
    if n == "P_ACL":
        return "ACL"
    if n == "P_DRAIN":
        return "DR"
    if n in HV:
        return "HV"
    if n in LV or n.startswith("P_"):
        return "LV"
    if n == "YMID":
        return "YM"
    return "SEC"


CLR = {("HV", "HV"): 1.05, ("HV", "LV"): 1.05, ("LV", "LV"): 0.35, ("DR", "HV"): 1.55, ("DR", "LV"): 1.55,
       ("DR", "DR"): 1.55, ("HV", "SEC"): 4.3, ("LV", "SEC"): 4.3, ("DR", "SEC"): 4.3, ("YM", "SEC"): 2.6,
       ("YM", "HV"): 2.6, ("YM", "LV"): 2.6, ("YM", "DR"): 2.6, ("YM", "YM"): 0.3, ("SEC", "SEC"): 0.2,
       ("NC", "NC"): 0.2, ("NC", "SEC"): 0.2, ("NC", "HV"): 1.05, ("NC", "LV"): 0.35, ("NC", "DR"): 1.55,
       ("NC", "YM"): 2.6,
       ("ACL", "HV"): 2.6, ("ACL", "LV"): 2.6, ("ACL", "DR"): 2.6, ("ACL", "SEC"): 4.3, ("ACL", "YM"): 2.6,
       ("ACL", "NC"): 2.6, ("ACL", "ACL"): 1.0}


def masks(nx, ny):
    ys = (np.arange(ny) * RES)[:, None]
    xs = (np.arange(nx) * RES)[None, :]
    w, h, r = BOARD_W, BOARD_H, CORNER_R
    m = 0.35
    cx = np.clip(xs, r, w - r)
    cy = np.clip(ys, r, h - r)
    inside = (np.hypot(xs - cx, ys - cy) <= r - m) & (xs >= m) & (xs <= w - m) & (ys >= m) & (ys <= h - m)
    sx, sy0, sy1, sw = SLOT
    inside &= ~((np.abs(xs - sx) <= sw / 2 + 0.3) & (ys >= sy0 - 0.3) & (ys <= sy1 + 0.3))
    pri = (xs <= ISO_L + 0.0 * ys)
    pri |= (xs <= OPTO_X - 6.0) & (ys >= OPTO_Y - 4.4) & (ys <= OPTO_Y + 1.8)   # opto primary pins
    sec = (xs >= ISO_R + 0.0 * ys)
    sec |= (xs >= OPTO_X - 1.6) & (ys >= OPTO_Y - 4.4) & (ys <= OPTO_Y + 1.8)   # opto secondary pins
    c7x, c8x, cyy = PLACE["C7"][0], PLACE["C8"][0], PLACE["C8"][1]
    sec |= (xs >= c8x + 1.0) & (ys >= cyy - 2.5) & (ys <= cyy + 2.5)        # C8 GND pad
    ym = (xs >= c7x) & (xs <= c8x - 0.6) & (ys >= cyy - 4.0) & (ys <= cyy + 4.0)
    allow = {"HV": pri, "LV": pri, "DR": pri, "ACL": pri, "SEC": sec, "YM": ym}
    return inside, allow


def add_zone(board, layer, netname, poly, clearance=0.25, priority=0, name=None, min_th=0.25):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet(netname))
    o = z.Outline()
    o.NewOutline()
    for x, y in poly:
        o.Append(mm(x), mm(y))
    z.SetLocalClearance(mm(clearance))
    z.SetMinThickness(mm(min_th))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(priority)
    z.SetZoneName(name or "%s_%s" % (bare(netname), board.GetLayerName(layer)))
    board.Add(z)
    return z


def ep_vias(board, rt, ref, num, nx, ny, pitch, netname):
    fp = board.FindFootprintByReference(ref)
    pad = [p for p in fp.Pads() if p.GetNumber() == num and p.GetDrillSize().x == 0][0]
    c = pad.GetPosition()
    cx, cy = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
    code = rt.code[netname]
    for i in range(nx):
        for j in range(ny):
            rt.emit_via((cx + (i - (nx - 1) / 2) * pitch, cy + (j - (ny - 1) / 2) * pitch), code)


def module_ep_vias(board, rt):
    u = board.FindFootprintByReference("U7")
    eps = [p for p in u.Pads() if p.GetNumber() == "49"]
    if not eps:
        return
    xs = sorted({round(pcbnew.ToMM(p.GetPosition().x), 3) for p in eps})
    ys = sorted({round(pcbnew.ToMM(p.GetPosition().y), 3) for p in eps})
    code = rt.code["GND"]
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            rt.emit_via(((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2), code)


PREROUTES = []          # [(netname, [points from the pad outwards])]


def trim_prerouted(board):
    """Remove the unused remainder of every pre-routed escape: walk from the pad outwards and cut the
    polyline after the last point where other copper of the same net touches it."""
    tol = pcbnew.FromMM(0.16)
    removed = 0
    for net, pts in PREROUTES:
        segs = []
        for a, b in zip(pts, pts[1:]):
            for t in board.GetTracks():
                if t.Type() != pcbnew.PCB_TRACE_T or t.GetNetname() != net:
                    continue
                s, e = t.GetStart(), t.GetEnd()
                A, B = V(*a), V(*b)
                if (abs(s.x - A.x) < 5 and abs(s.y - A.y) < 5 and abs(e.x - B.x) < 5 and abs(e.y - B.y) < 5):
                    segs.append(t)
                    break
        if len(segs) != len(pts) - 1:
            continue
        own = set(id(t) for t in segs)
        anchors = []
        for t in board.GetTracks():
            if t.GetNetname() != net or id(t) in own:
                continue
            if t.Type() == pcbnew.PCB_VIA_T:
                anchors.append(t.GetPosition())
            else:
                anchors += [t.GetStart(), t.GetEnd()]
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                if pad.GetNetname() == net:
                    anchors.append(pad.GetPosition())

        def touch(seg):
            best = None
            A, B = seg.GetStart(), seg.GetEnd()
            ax, ay, bx, by = A.x, A.y, B.x, B.y
            L2 = float((bx - ax) ** 2 + (by - ay) ** 2) or 1.0
            for p in anchors:
                tpar = max(0.0, min(1.0, ((p.x - ax) * (bx - ax) + (p.y - ay) * (by - ay)) / L2))
                qx, qy = ax + tpar * (bx - ax), ay + tpar * (by - ay)
                if (p.x - qx) ** 2 + (p.y - qy) ** 2 <= tol * tol:
                    if best is None or tpar > best:
                        best = tpar
            return best
        # last segment index / parameter touched by other copper (pad at index 0 start excluded)
        cut = None
        for k in range(len(segs) - 1, -1, -1):
            tp = touch(segs[k])
            if tp is not None and not (k == 0 and tp < 1e-6):
                cut = (k, tp)
                break
        if cut is None:
            for t in segs:
                board.Remove(t)
                removed += 1
            continue
        k, tp = cut
        for t in segs[k + 1:]:
            board.Remove(t)
            removed += 1
        if tp < 0.999:
            A, B = segs[k].GetStart(), segs[k].GetEnd()
            segs[k].SetEnd(pcbnew.VECTOR2I(int(A.x + tp * (B.x - A.x)), int(A.y + tp * (B.y - A.y))))
    return removed


def acl_keepout(board):
    """No copper pour within 2.6 mm of the unfused live conductor (J1 pin 1 -> F1 pin 1)."""
    pts = []
    for t in board.GetTracks():
        if t.GetNetname() == DMAP["P_ACL"]:
            pts += [t.GetStart(), t.GetEnd()]
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() == DMAP["P_ACL"]:
                bb = pad.GetBoundingBox()
                pts += [pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop()), pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom())]
    m = pcbnew.FromMM(2.7)
    x0, x1 = min(p.x for p in pts) - m, max(p.x for p in pts) + m
    y0, y1 = min(p.y for p in pts) - m, max(p.y for p in pts) + m
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowTracks(False)
    z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    o = z.Outline()
    o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        o.Append(x, y)
    z.SetZoneName("ACL_pour_keepout")
    board.Add(z)


def dedupe_vias(board):
    seen, n = set(), 0
    for t in list(board.GetTracks()):
        if t.Type() == pcbnew.PCB_VIA_T:
            k = (t.GetNetCode(), t.GetPosition().x // 1000, t.GetPosition().y // 1000)
            if k in seen:
                board.Remove(t)
                n += 1
            else:
                seen.add(k)
    return n


def near_ic_fanout(board, rt):
    """Around the 0.5 mm pitch TPS922053s: tie ADIM/HD (pin 3) straight into the GND exposed pad,
    run VIN (pin 1) to the input cap, and drop plane vias on the far side of every nearby cap/resistor
    pad so nothing sits in the signal-pin escape paths."""
    for u in ("U4", "U5"):
        ic = board.FindFootprintByReference(u)
        c = ic.GetPosition()
        cx, cy = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
        pads = {p.GetNumber(): p for p in ic.Pads() if p.GetDrillSize().x == 0}
        p3 = pads["3"].GetPosition()
        rt.emit_track(0, (pcbnew.ToMM(p3.x), pcbnew.ToMM(p3.y)), (cx - 0.55, pcbnew.ToMM(p3.y)), 0.25, rt.code["GND"])
        rt.fan_skip |= {(u, "1"), (u, "3")}
        # FAULT (pin 5) sits between EN (left) and TEMP (down): give it a reserved L-shaped escape
        q5 = pads["5"].GetPosition()
        p5 = (pcbnew.ToMM(q5.x), pcbnew.ToMM(q5.y))
        f1 = (p5[0] - 0.75, p5[1])
        f2 = (cx - 2.7, p5[1] + 0.45)        # needed: without it FAULT is boxed in (fix_dangling.py trims the rest)
        for a_, b_ in ((p5, f1), (f1, f2)):
            rt.emit_track(0, a_, b_, 0.2, rt.code[pads["5"].GetNetname()])
        PREROUTES.append((pads["5"].GetNetname(), [p5, f1, f2]))
        for num in ("2", "4", "8", "9"):          # corner pins 6/7/12 escape freely: no stub needed
            pp = pads[num]
            q = pp.GetPosition()
            qx, qy = pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)
            sgn = 1.0 if qx > cx else -1.0
            wst = 0.25 if num == "12" else 0.2
            rt.emit_track(0, (qx, qy), (qx + sgn * 0.75, qy), wst, rt.code[pp.GetNetname()])
            PREROUTES.append((pp.GetNetname(), [(qx, qy), (qx + sgn * 0.75, qy)]))
        # Kelvin sense escapes: CSP straight into C_FLT pad 1, CSN diagonally up to C_FLT pad 2
        cf = board.FindFootprintByReference("C%d" % (24 if u == "U4" else 44))
        cfp = {p.GetNumber(): p.GetPosition() for p in cf.Pads()}
        c1 = (pcbnew.ToMM(cfp["1"].x), pcbnew.ToMM(cfp["1"].y))
        c2 = (pcbnew.ToMM(cfp["2"].x), pcbnew.ToMM(cfp["2"].y))
        q10 = pads["10"].GetPosition()
        q11 = pads["11"].GetPosition()
        p10 = (pcbnew.ToMM(q10.x), pcbnew.ToMM(q10.y))
        p11 = (pcbnew.ToMM(q11.x), pcbnew.ToMM(q11.y))
        rt.emit_track(0, p10, (c1[0], p10[1]), 0.2, rt.code[pads["10"].GetNetname()])
        k1 = (p11[0] + 0.95, p11[1])
        k2 = (c2[0] - 0.35, c2[1] + 0.25)
        for a_, b_ in ((p11, k1), (k1, k2), (k2, c2)):
            rt.emit_track(0, a_, b_, 0.2, rt.code[pads["11"].GetNetname()])
        # pins 10/11 are now joined to C_FLT by the pre-routes: let the router start from the cap
        for num in ("10", "11"):
            cd = rt.code[pads[num].GetNetname()]
            rt.pads[cd] = [q for q in rt.pads[cd] if not (q["ref"] == u and q["num"] == num)]
        p1 = pads["1"].GetPosition()
        cin = [p for p in board.FindFootprintByReference("C%d" % (20 if u == "U4" else 40)).Pads()
               if p.GetNetname() == "+24V"][0].GetPosition()
        a = (pcbnew.ToMM(p1.x), pcbnew.ToMM(p1.y))
        b = (pcbnew.ToMM(cin.x), pcbnew.ToMM(cin.y))
        rt.emit_track(0, a, (a[0] - 0.6, a[1]), 0.25, rt.code["+24V"])
        rt.emit_track(0, (a[0] - 0.6, a[1]), (b[0] + 0.6, b[1]), 0.4, rt.code["+24V"])
        rt.emit_track(0, (b[0] + 0.6, b[1]), b, 0.4, rt.code["+24V"])
        for fp in board.GetFootprints():
            if fp.GetReference() == u:
                continue
            for pad in fp.Pads():
                n = pad.GetNetname()
                if n not in ("GND", "+24V") or pad.GetDrillSize().x != 0:
                    continue
                q = pad.GetPosition()
                qx, qy = pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)
                d = math.hypot(qx - cx, qy - cy)
                if d > 5.0 or pad.IsOnLayer(pcbnew.B_Cu):
                    continue
                rt.fan_skip.add((fp.GetReference(), pad.GetNumber()))
                code = rt.code[n]
                vb = rt.via_blocked(code)
                base = math.atan2(qy - cy, qx - cx)
                done = False
                for da in (0, 0.5, -0.5, 1.0, -1.0, 1.6, -1.6, 2.4, -2.4, math.pi):
                    for rr in (0.95, 1.2, 1.5):
                        vx = qx + rr * math.cos(base + da)
                        vy = qy + rr * math.sin(base + da)
                        i, j = rt.ij(vx, vy)
                        if not vb[i, j]:
                            rt.emit_track(0, (qx, qy), (vx, vy), 0.35, code)
                            rt.emit_via((vx, vy), code)
                            done = True
                            break
                    if done:
                        break


def stitch(board, rt, pitch=4.0):
    code = rt.code["GND"]
    vb = rt.via_blocked(code)
    n = 0
    x = ISO_R + 1.0
    while x < BOARD_W - 1.0:
        y = 1.2
        while y < BOARD_H - 1.0:
            i, j = rt.ij(x, y)
            r = int(1.0 / RES)
            if not vb[max(i - r, 0):i + r + 1, max(j - r, 0):j + r + 1].any() and \
                    rt.cu[0][i, j] == 0 and rt.cu[1][i, j] == 0:
                rt.emit_via((round(x / RES) * RES, round(y / RES) * RES), code)
                vb |= rt._via_self(x, y, vb.shape)
                n += 1
            y += pitch
        x += pitch
    return n


DRU = """(version 1)
(rule "Mains to SELV: reinforced"
  (condition "(A.hasNetclass('PRI_HV') || A.hasNetclass('PRI_LV') || A.hasNetclass('PRI_ACL') || A.hasNetclass('PRI_DRAIN')) && B.NetName != '' && !B.hasNetclass('PRI_HV') && !B.hasNetclass('PRI_LV') && !B.hasNetclass('PRI_ACL') && !B.hasNetclass('PRI_DRAIN') && !B.hasNetclass('YMID')")
  (constraint clearance (min 4.0mm))
  (constraint creepage (min 6.4mm)))
(rule "Y-cap mid node"
  (condition "A.hasNetclass('YMID') && B.NetName != A.NetName && B.NetName != ''")
  (constraint clearance (min 2.5mm))
  (constraint creepage (min 2.5mm)))
(rule "Drain node"
  (condition "A.hasNetclass('PRI_DRAIN') && B.NetName != A.NetName && !(A.memberOfFootprint('U1') && B.memberOfFootprint('U1'))")
  (constraint clearance (min 1.5mm)))
(rule "Live before fuse"
  (condition "A.hasNetclass('PRI_ACL') && B.NetName != A.NetName && B.NetName != '' && !(A.Type == 'Pad' && B.Type == 'Pad')")
  (constraint clearance (min 2.5mm)))
(rule "Mains HV functional"
  (condition "(A.hasNetclass('PRI_HV') || A.hasNetclass('PRI_ACL') || A.hasNetclass('PRI_DRAIN')) && (B.hasNetclass('PRI_HV') || B.hasNetclass('PRI_LV') || B.hasNetclass('PRI_ACL') || B.hasNetclass('PRI_DRAIN')) && A.NetName != B.NetName")
  (constraint clearance (min 1.0mm)))
(rule "GND pad single spoke"
  (condition "A.Type == 'Pad' && A.NetName == 'GND'")
  (constraint min_resolved_spokes 1))
"""


def main():
    t0 = time.time()
    board, nets, pin_net = main_board.build()
    DMAP.update(main_board.design_to_kicad(pin_net))
    RMAP.update({k: d for d, k in DMAP.items()})
    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = mm(0.15)
    ds.m_ViasMinSize = mm(0.5)
    ds.m_MinThroughDrill = mm(0.2)
    ds.m_CopperEdgeClearance = mm(0.3)
    ds.m_HoleToHoleMin = mm(0.25)
    ds.m_HoleClearance = mm(0.25)

    code_class = {}
    for n, ni in nets.items():
        c = net_class(n)
        if c != "SEC":
            code_class[ni.GetNetCode()] = c
    for n, ni in nets.items():           # SEC nets are anything not listed
        pass
    probe = Router2(board, BOARD_W, BOARD_H)
    inside, allow = masks(probe.nx, probe.ny)
    rt = Router2(board, BOARD_W, BOARD_H, code_class=code_class, clr_matrix=CLR, allow=allow,
                 inside=inside, clearance=0.2, via_d=0.6, via_drill=0.3, edge=0.35)
    rt.load()
    module_ep_vias(board, rt)
    ep_vias(board, rt, "U1", "13", 3, 2, 1.6, DMAP["P_GND"])
    rt.fan_skip = {("U7", "49"), ("U1", "13"), ("U4", "13"), ("U5", "13")}
    near_ic_fanout(board, rt)
    f_g = rt.fanout(rt.code["GND"])
    f_24 = rt.fanout(rt.code["+24V"])
    print("fanout fails GND", f_g, "+24V", f_24)
    rt.snapshot_base()

    def est_len(n):
        ps = rt.pads[rt.code[n]]
        left, tot, cur = ps[1:], 0.0, [ps[0]]
        while left:
            d, k = min((min(math.hypot(q["x"] - c["x"], q["y"] - c["y"]) for c in cur), k)
                       for k, q in enumerate(left))
            tot += d
            cur.append(left[k])
            left.pop(k)
        return tot

    allnets = [n for n in rt.code if n not in PLANES]
    first = [DMAP[x] for x in ORDER_FIRST if x in DMAP and DMAP[x] in rt.code]
    last = ["+3V3"]
    order = first + sorted([n for n in allnets if n not in first + last], key=est_len) + last

    def route(n):
        w, neck = WIDTH.get(bare(n), (0.25, None))
        return rt.route_net(n, w, neck)

    failed = {}
    for n in order:
        t = time.time()
        f = route(n)
        if f:
            failed[n] = f
        print("  %-14s %s %.1fs" % (n, "FAIL " + str(f) if f else "ok", time.time() - t))
        sys.stdout.flush()
    tries, gave_up = {}, {}
    for it in range(80):
        if not failed:
            break
        n = next(iter(failed))
        tries[n] = tries.get(n, 0) + 1
        if tries[n] > 5:
            gave_up[n] = failed.pop(n)
            continue
        w, neck = WIDTH.get(bare(n), (0.25, None))
        rt.rip(rt.code[n])
        blockers = rt.find_blockers(n, w, neck)
        names = [nm for nm, c in rt.code.items() if c in blockers]
        for b in names:
            rt.rip(rt.code[b])
        f = route(n)
        failed.pop(n)
        if f:
            failed[n] = f
        for b in names:
            fb = route(b)
            failed.pop(b, None)
            if fb:
                failed[b] = fb
        print("  rip-up %d: %s (ripped %s) -> %s" % (it, n, names, "ok" if not f else f))
        sys.stdout.flush()
    failed.update(gave_up)
    rt.owner = None
    print("stitching vias", stitch(board, rt))
    print("trimmed pre-route remainders", trim_prerouted(board), "duplicate vias", dedupe_vias(board))

    # ---------------------------------------------------------------- copper pours
    sec_poly = [(ISO_R - 0.5, 0.0), (BOARD_W, 0.0), (BOARD_W, BOARD_H), (ISO_R - 0.5, BOARD_H)]
    pri_poly = [(0.0, 0.0), (ISO_L - 0.5, 0.0), (ISO_L - 0.5, BOARD_H), (0.0, BOARD_H)]
    add_zone(board, pcbnew.In1_Cu, "GND", sec_poly, 0.25)
    add_zone(board, pcbnew.In2_Cu, "+24V", sec_poly, 0.25)
    add_zone(board, pcbnew.F_Cu, "GND", sec_poly, 0.25)
    add_zone(board, pcbnew.B_Cu, "GND", sec_poly, 0.25)
    add_zone(board, pcbnew.B_Cu, DMAP["P_GND"], pri_poly, 1.6, min_th=0.5)
    add_zone(board, pcbnew.F_Cu, DMAP["P_GND"], pri_poly, 1.6, min_th=0.5)
    acl_keepout(board)
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(PCB)
    with open(os.path.join(ROOT, main_board.PROJ + ".kicad_dru"), "w") as f:
        f.write(DRU)
    fails = [x for v in failed.values() for x in v]
    print("routing fails:", fails)
    print("tracks", rt.stats, "time %.0fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
