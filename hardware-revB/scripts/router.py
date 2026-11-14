"""Grid maze router (A*) for 2 signal layers (F.Cu / B.Cu) over inner planes.

Copper is rasterised at RES mm. A cell is usable for net N if it is at least
(clearance + half track width) away from copper of every other net.
"""
import heapq
import math
import numpy as np
import pcbnew

RES = 0.05
LAYERS = [pcbnew.F_Cu, pcbnew.B_Cu]
mm = pcbnew.FromMM
SQ2 = math.sqrt(2)


def V(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def simplify(pts, tol):
    """Douglas-Peucker: removes the one-cell zig-zags a grid router leaves behind."""
    if len(pts) < 3:
        return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    dx, dy = bx - ax, by - ay
    L = math.hypot(dx, dy)
    best, idx = -1.0, 0
    for k in range(1, len(pts) - 1):
        px, py = pts[k]
        d = abs(dy * (px - ax) - dx * (py - ay)) / L if L > 1e-9 else math.hypot(px - ax, py - ay)
        if d > best:
            best, idx = d, k
    if best <= tol:
        return [pts[0], pts[-1]]
    return simplify(pts[:idx + 1], tol)[:-1] + simplify(pts[idx:], tol)


class Router:
    def __init__(self, board, w, h, clearance=0.21, via_d=0.6, via_drill=0.3, edge=0.35,
                 simplify_tol=0.051):
        self.simplify_tol = simplify_tol
        self.b = board
        self.nx, self.ny = int(round(w / RES)) + 1, int(round(h / RES)) + 1
        self.cu = [np.zeros((self.ny, self.nx), np.int32) for _ in LAYERS]
        self.clr = clearance
        self.via_d, self.via_drill = via_d, via_drill
        self.w, self.h = w, h
        self._disk = {}
        self.netinfo = {n.GetNetname(): n for n in board.GetNetInfo().NetsByName().values()} \
            if hasattr(board.GetNetInfo(), "NetsByName") else {}
        self.code = {}
        self.pads = {}          # net code -> list of pad dicts
        self.tree_cells = {}    # net code -> set of (layer, iy, ix)
        self.stats = dict(tracks=0, vias=0)
        self.owner = None
        self.dry = False
        self.items = {}
        self.base = None
        self.fan_skip = set()
        self._edge_block(edge)

    # ------------------------------------------------------------ raster utils
    def ij(self, x, y):
        return int(round(y / RES)), int(round(x / RES))

    def disk(self, r_cells):
        if r_cells not in self._disk:
            offs = []
            for dy in range(-r_cells, r_cells + 1):
                for dx in range(-r_cells, r_cells + 1):
                    if dx * dx + dy * dy <= r_cells * r_cells:
                        offs.append((dy, dx))
            self._disk[r_cells] = offs
        return self._disk[r_cells]

    def dilate(self, m, r_mm):
        r = int(math.ceil(r_mm / RES - 1e-6))
        out = np.zeros_like(m)
        ny, nx = m.shape
        for dy, dx in self.disk(r):
            ys, yd = (slice(0, ny - dy), slice(dy, ny)) if dy >= 0 else (slice(-dy, ny), slice(0, ny + dy))
            xs, xd = (slice(0, nx - dx), slice(dx, nx)) if dx >= 0 else (slice(-dx, nx), slice(0, nx + dx))
            out[yd, xd] |= m[ys, xs]
        return out

    def fill_rect(self, layer, x0, y0, x1, y1, val):
        i0, j0 = int(math.ceil(y0 / RES - 1e-9)), int(math.ceil(x0 / RES - 1e-9))
        i1, j1 = int(math.floor(y1 / RES + 1e-9)), int(math.floor(x1 / RES + 1e-9))
        i0, j0, i1, j1 = max(i0, 0), max(j0, 0), min(i1, self.ny - 1), min(j1, self.nx - 1)
        if i1 >= i0 and j1 >= j0:
            self.cu[layer][i0:i1 + 1, j0:j1 + 1] = val
        return i0, j0, i1, j1

    def fill_capsule(self, layer, a, b, r, val):
        (ax, ay), (bx, by) = a, b
        x0, x1 = min(ax, bx) - r, max(ax, bx) + r
        y0, y1 = min(ay, by) - r, max(ay, by) + r
        i0, j0 = max(int(math.floor(y0 / RES)), 0), max(int(math.floor(x0 / RES)), 0)
        i1, j1 = min(int(math.ceil(y1 / RES)), self.ny - 1), min(int(math.ceil(x1 / RES)), self.nx - 1)
        ys = np.arange(i0, i1 + 1)[:, None] * RES
        xs = np.arange(j0, j1 + 1)[None, :] * RES
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        if L2 == 0:
            d2 = (xs - ax) ** 2 + (ys - ay) ** 2
        else:
            t = np.clip(((xs - ax) * dx + (ys - ay) * dy) / L2, 0, 1)
            d2 = (xs - (ax + t * dx)) ** 2 + (ys - (ay + t * dy)) ** 2
        m = d2 <= r * r + 1e-9
        sub = self.cu[layer][i0:i1 + 1, j0:j1 + 1]
        if val == -1:
            sub[m] = -1
        else:
            sub[m & (sub == 0)] = val

    def _edge_block(self, e):
        for L in range(2):
            c = self.cu[L]
            k = int(math.ceil(e / RES))
            c[:k, :] = -1; c[-k:, :] = -1; c[:, :k] = -1; c[:, -k:] = -1

    # ------------------------------------------------------------ board import
    def load(self):
        b = self.b
        for fp in b.GetFootprints():
            for z in fp.Zones():
                if z.GetIsRuleArea():
                    bb = z.GetBoundingBox()
                    for L in range(2):
                        self.fill_rect(L, pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()),
                                       pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()), -1)
            for pad in fp.Pads():
                self.add_pad(fp, pad)
        for t in b.GetTracks():
            self.add_track_item(t)

    def add_pad(self, fp, pad):
        code = pad.GetNetCode()
        bb = pad.GetBoundingBox()
        x0, y0 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())
        x1, y1 = pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            c = pad.GetPosition()
            r = pcbnew.ToMM(max(pad.GetDrillSize().x, pad.GetDrillSize().y)) / 2 + 0.25
            for L in range(2):
                self.fill_capsule(L, (pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)),
                                  (pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)), r, -1)
            return
        layers = [L for L, lid in enumerate(LAYERS) if pad.IsOnLayer(lid)]
        if pad.GetDrillSize().x > 0:  # plated hole also blocks both layers
            layers = [0, 1]
        val = code if code > 0 else -1
        cells = []
        shape = pad.GetShape(pcbnew.F_Cu) if hasattr(pad, "GetShape") else None
        round_pad = shape in (pcbnew.PAD_SHAPE_CIRCLE, pcbnew.PAD_SHAPE_OVAL,
                              getattr(pcbnew, "PAD_SHAPE_ROUNDRECT", -99))
        for L in layers:
            self.fill_rect(L, x0, y0, x1, y1, val)
            if round_pad:
                # connection target: the part of the pad that is surely copper
                pcx, pcy = (x0 + x1) / 2, (y0 + y1) / 2
                hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
                r = min(hw, hh)
                if hw >= hh:
                    ix0, ix1, iy0, iy1 = pcx - (hw - r) - r * 0.6, pcx + (hw - r) + r * 0.6, pcy - r * 0.6, pcy + r * 0.6
                else:
                    ix0, ix1, iy0, iy1 = pcx - r * 0.6, pcx + r * 0.6, pcy - (hh - r) - r * 0.6, pcy + (hh - r) + r * 0.6
                i0, j0 = int(math.ceil(iy0 / RES)), int(math.ceil(ix0 / RES))
                i1, j1 = int(math.floor(iy1 / RES)), int(math.floor(ix1 / RES))
            else:
                i0, j0 = int(math.ceil(y0 / RES - 1e-9)), int(math.ceil(x0 / RES - 1e-9))
                i1, j1 = int(math.floor(y1 / RES + 1e-9)), int(math.floor(x1 / RES + 1e-9))
            cells.append((L, i0, j0, i1, j1))
        if code > 0:
            name = pad.GetNetname()
            self.code[name] = code
            c = pad.GetPosition()
            fc = fp.GetPosition()
            self.pads.setdefault(code, []).append(dict(
                ref=fp.GetReference(), num=pad.GetNumber(), x=pcbnew.ToMM(c.x), y=pcbnew.ToMM(c.y),
                minw=min(x1 - x0, y1 - y0), cells=cells, layers=layers,
                box=(x0, y0, x1, y1), smd=pad.GetDrillSize().x == 0,
                fx=pcbnew.ToMM(fc.x), fy=pcbnew.ToMM(fc.y)))

    def add_track_item(self, t):
        code = t.GetNetCode()
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            for L in range(2):
                self.fill_capsule(L, (pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)),
                                  (pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)), self.via_d / 2, code)
        else:
            L = LAYERS.index(t.GetLayer()) if t.GetLayer() in LAYERS else None
            if L is None:
                return
            s, e = t.GetStart(), t.GetEnd()
            self.fill_capsule(L, (pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)), (pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)),
                              pcbnew.ToMM(t.GetWidth()) / 2, code)

    # ------------------------------------------------------------ emit items
    def net_item(self, code):
        return self.b.FindNet(code)

    def emit_track(self, L, a, b, w, code):
        if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
            return
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetWidth(mm(w)); t.SetLayer(LAYERS[L])
        t.SetNet(self.net_item(code))
        self.b.Add(t)
        self.fill_capsule(L, a, b, w / 2, code)
        self.stats["tracks"] += 1
        if self.owner is not None:
            self.items.setdefault(self.owner, []).append(t)

    def emit_via(self, p, code):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(V(*p))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetDrill(mm(self.via_drill))
        try:
            v.SetWidth(mm(self.via_d))
        except TypeError:
            v.SetWidth(pcbnew.F_Cu, mm(self.via_d))
        v.SetNet(self.net_item(code))
        self.b.Add(v)
        for L in range(2):
            self.fill_capsule(L, p, p, self.via_d / 2, code)
        self.stats["vias"] += 1
        if self.owner is not None:
            self.items.setdefault(self.owner, []).append(v)

    # ------------------------------------------------------------ rip-up support
    def snapshot_base(self):
        """Everything placed so far (pads, keep-outs, plane fan-outs) is permanent."""
        self.base = [c.copy() for c in self.cu]

    def rebuild(self):
        self.cu = [c.copy() for c in self.base]
        for code, its in self.items.items():
            for t in its:
                self.add_track_item(t)

    def rip(self, code):
        for t in self.items.get(code, []):
            self.b.Remove(t)
        self.items[code] = []
        self.rebuild()

    def find_blockers(self, name, width, neck=None):
        """Route `name` seeing only permanent copper; return nets whose tracks sit on that path."""
        code = self.code[name]
        saved = self.cu
        self.cu = [c.copy() for c in self.base]
        try:
            path_cells = self._dry_route(name, width, neck)
        finally:
            self.cu = saved
        hits = set()
        r = int(math.ceil((self.clr + width / 2 + 0.6) / RES))
        for (L, i, j) in path_cells:
            win = self.cu[L][max(i - r, 0):i + r + 1, max(j - r, 0):j + r + 1]
            for c in np.unique(win):
                if c > 0 and c != code and c in self.items and self.items[c]:
                    hits.add(int(c))
        return hits

    def _dry_route(self, name, width, neck):
        cells = []
        old_owner = self.owner
        self.dry = True
        emit_t, emit_v = self.emit_track, self.emit_via

        def fake_track(L, a, b, w, code):
            self.fill_capsule(L, a, b, w / 2, code)
            n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / RES) + 1
            for k in range(n + 1):
                t = k / n
                i, j = self.ij(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                cells.append((L, i, j))

        def fake_via(p, code):
            for L in range(2):
                self.fill_capsule(L, p, p, self.via_d / 2, code)
                i, j = self.ij(*p)
                cells.append((L, i, j))
        self.emit_track, self.emit_via = fake_track, fake_via
        try:
            self.route_net(name, width, neck)
        finally:
            del self.emit_track, self.emit_via   # fall back to the class methods
            self.dry = False
            self.owner = old_owner
        return cells

    # ------------------------------------------------------------ obstacle maps
    def other(self, L, code):
        c = self.cu[L]
        return (c != 0) & (c != code)

    def blocked_maps(self, code, hw):
        return [self.dilate(self.other(L, code), self.clr + hw) for L in range(2)]

    def via_blocked(self, code):
        r = self.clr + self.via_d / 2
        m = self.dilate(self.other(0, code), r) | self.dilate(self.other(1, code), r)
        # no vias inside own SMD pads
        own = np.zeros_like(m)
        for p in self.pads.get(code, []):
            for (L, i0, j0, i1, j1) in p["cells"]:
                if p["smd"]:
                    own[i0:i1 + 1, j0:j1 + 1] = True
        return m | self.dilate(own, self.via_d / 2 + 0.05)

    # ------------------------------------------------------------ fan-out vias
    def fanout(self, code, stub_w=0.3, max_d=2.2):
        """Drop a via next to every SMD pad of a plane net (GND / +3V3)."""
        bl = self.blocked_maps(code, stub_w / 2)
        vb = self.via_blocked(code)
        fails = []
        placed = []
        for p in self.pads.get(code, []):
            if not p["smd"] or (p["ref"], p["num"]) in self.fan_skip:
                continue
            for _rep in range(3 if p["minw"] >= 1.0 else 1):
                vb = self._fan_one(p, code, bl, vb, placed, fails, stub_w, max_d, allow_reuse=_rep == 0)
        return fails

    def _fan_one(self, p, code, bl, vb, placed, fails, stub_w, max_d, allow_reuse=True):
        if True:
            L = p["layers"][0]
            x0, y0, x1, y1 = p["box"]
            cx, cy = p["x"], p["y"]
            # reuse a via already placed close by
            near = [v for v in placed if math.hypot(v[0] - cx, v[1] - cy) < 1.3
                    and self.clear_line(bl[L], (cx, cy), v)] if allow_reuse else []
            if near:
                v = min(near, key=lambda v: math.hypot(v[0] - cx, v[1] - cy))
                self.emit_track(L, (cx, cy), v, stub_w, code)
                return vb
            best = None
            hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
            # prefer directions pointing away from the part's centre (keeps escape lanes free)
            ax, ay = cx - p["fx"], cy - p["fy"]
            an = math.hypot(ax, ay)
            for k in range(16):
                ang = k * math.pi / 8
                ux, uy = math.cos(ang), math.sin(ang)
                edge = min(hx / abs(ux) if abs(ux) > 1e-9 else 1e9, hy / abs(uy) if abs(uy) > 1e-9 else 1e9)
                pen = 0.0
                if an > 0.3:
                    cosv = (ux * ax + uy * ay) / an
                    pen = (1.0 - cosv) * 0.6
                d = edge + self.via_d / 2 + 0.05
                while d <= edge + max_d:
                    vx, vy = cx + ux * d, cy + uy * d
                    i, j = self.ij(vx, vy)
                    if 0 <= i < self.ny and 0 <= j < self.nx and not vb[i, j] and \
                            self.clear_line(bl[L], (cx, cy), (vx, vy)):
                        if best is None or d + pen < best[0]:
                            best = (d + pen, vx, vy)
                        break
                    d += 0.05
            if best is None:
                if allow_reuse:
                    fails.append((p["ref"], p["num"]))
                return vb
            _, vx, vy = best
            vx, vy = round(vx / RES) * RES, round(vy / RES) * RES
            self.emit_track(L, (cx, cy), (vx, vy), stub_w, code)
            self.emit_via((vx, vy), code)
            placed.append((vx, vy))
            return vb | self._via_self(vx, vy, vb.shape)

    def _via_self(self, vx, vy, shape):
        m = np.zeros(shape, bool)
        i, j = self.ij(vx, vy)
        r = int(math.ceil((self.via_d + 0.25) / RES))
        m[max(i - r, 0):i + r + 1, max(j - r, 0):j + r + 1] = True
        return m

    def clear_line(self, blk, a, b):
        n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / RES) + 1
        for k in range(n + 1):
            t = k / n
            i, j = self.ij(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            if blk[i, j]:
                # allow cells inside the starting pad itself
                if self.cu[0][i, j] == 0 and self.cu[1][i, j] == 0:
                    return False
                if k > 2:
                    return False
        return True

    # ------------------------------------------------------------ net routing
    def route_net(self, name, width, neck=None, via_cost=30, back_cost=1.6, margin=6.0):
        code = self.code.get(name)
        if not code:
            return []
        pads = self.pads[code]
        if len(pads) < 2:
            return []
        self.owner = None if self.dry else code
        hw = width / 2
        bw = self.blocked_maps(code, hw)
        neck_w = neck if neck else width
        need_neck = neck_w < width
        if need_neck:
            bn = self.blocked_maps(code, neck_w / 2)
            near = np.zeros_like(bw[0])
            for p in pads:
                if p["minw"] < width * 1.5:
                    i, j = self.ij(p["x"], p["y"])
                    r = int(1.2 / RES)
                    yy, xx = np.ogrid[-r:r + 1, -r:r + 1]
                    disc = xx * xx + yy * yy <= r * r
                    i0, j0 = i - r, j - r
                    a0, b0 = max(i0, 0), max(j0, 0)
                    a1, b1 = min(i + r + 1, self.ny), min(j + r + 1, self.nx)
                    near[a0:a1, b0:b1] |= disc[a0 - i0:a1 - i0, b0 - j0:b1 - j0]
            blk = [np.where(near, bn[L], bw[L]) for L in range(2)]
        else:
            near = None
            blk = bw
        vb = self.via_blocked(code)
        # Prim order: start with the pad that has most neighbours nearby (centroid-ish)
        cx = sum(p["x"] for p in pads) / len(pads)
        cy = sum(p["y"] for p in pads) / len(pads)
        start = min(pads, key=lambda p: (p["x"] - cx) ** 2 + (p["y"] - cy) ** 2)
        tree = set(self.pad_cells(start))
        tree_pts = [(start["x"], start["y"])]
        todo = [p for p in pads if p is not start]
        fails = []
        # pads already touching tree copper (e.g. stacked) are connected
        while todo:
            p = min(todo, key=lambda q: min((q["x"] - a) ** 2 + (q["y"] - b) ** 2 for a, b in tree_pts))
            todo.remove(p)
            tgt = set(self.pad_cells(p))
            if tgt & tree:
                tree |= tgt
                continue
            path = self.astar(tree, tgt, (p["x"], p["y"]), blk, vb, via_cost, back_cost, margin)
            if path is None:
                path = self.astar(tree, tgt, (p["x"], p["y"]), blk, vb, via_cost, back_cost, margin * 3)
            if path is None:
                fails.append((name, p["ref"], p["num"]))
                continue
            self.emit_path(path, code, width, neck_w, near)
            tree |= tgt
            for (L, i, j) in path:
                tree.add((L, i, j))
            tree_pts += [(j * RES, i * RES) for (L, i, j) in path[::4]] + [(p["x"], p["y"])]
            # refresh own-net via block (vias of this net are fine; just keep map)
        return fails

    def pad_cells(self, p):
        out = []
        for (L, i0, j0, i1, j1) in p["cells"]:
            ci, cj = (i0 + i1) // 2, (j0 + j1) // 2
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    out.append((L, i, j))
        return out

    def astar(self, sources, targets, txy, blk, vb, via_cost, back_cost, margin):
        si = [i for (_, i, _) in sources] + [i for (_, i, _) in targets]
        sj = [j for (_, _, j) in sources] + [j for (_, _, j) in targets]
        m = int(margin / RES)
        i0, i1 = max(min(si) - m, 0), min(max(si) + m, self.ny - 1)
        j0, j1 = max(min(sj) - m, 0), min(max(sj) + m, self.nx - 1)
        # sources far from target: restrict to sources within the window
        H, W = i1 - i0 + 1, j1 - j0 + 1
        N = H * W
        bl = [blk[L][i0:i1 + 1, j0:j1 + 1].ravel().tolist() for L in range(2)]
        vbl = vb[i0:i1 + 1, j0:j1 + 1].ravel().tolist()
        tset = set()
        for (L, i, j) in targets:
            if i0 <= i <= i1 and j0 <= j <= j1:
                tset.add(L * N + (i - i0) * W + (j - j0))
        if not tset:
            return None
        # free target cells even if dilation touched them (own pad)
        free_t = [t for t in tset if not bl[t // N][t % N]]
        if free_t:
            tset = set(free_t)
        ti, tj = int(round(txy[1] / RES)) - i0, int(round(txy[0] / RES)) - j0
        g = {}
        came = {}
        heap = []
        for (L, i, j) in sources:
            if not (i0 <= i <= i1 and j0 <= j <= j1):
                continue
            k = L * N + (i - i0) * W + (j - j0)
            if bl[L][k - L * N] and (L, i, j) not in targets:
                # source cell inside own copper but blocked by dilation: allow only pad/track centre
                pass
            g[k] = 0.0
            came[k] = -1
            ii, jj = i - i0, j - j0
            di, dj = abs(ii - ti), abs(jj - tj)
            h = (max(di, dj) + (SQ2 - 1) * min(di, dj)) * 1.15
            heapq.heappush(heap, (h, k))
        dirs = [(0, 1, 1.0), (0, -1, 1.0), (1, 0, 1.0), (-1, 0, 1.0),
                (1, 1, SQ2), (1, -1, SQ2), (-1, 1, SQ2), (-1, -1, SQ2)]
        closed = set()
        found = None
        cost_layer = (1.0, back_cost)
        expanded = 0
        while heap:
            f, k = heapq.heappop(heap)
            if k in closed:
                continue
            closed.add(k)
            if k in tset:
                found = k
                break
            expanded += 1
            if expanded > 1500000:
                break
            L, r = divmod(k, N)
            ii, jj = divmod(r, W)
            gk = g[k]
            blL = bl[L]
            for di, dj, c in dirs:
                ni, nj = ii + di, jj + dj
                if ni < 0 or nj < 0 or ni >= H or nj >= W:
                    continue
                nr = ni * W + nj
                nk = L * N + nr
                if blL[nr] and nk not in tset:
                    continue
                if di and dj:
                    if (blL[ii * W + nj] and (L * N + ii * W + nj) not in tset) or \
                            (blL[ni * W + jj] and (L * N + ni * W + jj) not in tset):
                        continue
                ng = gk + c * cost_layer[L]
                if ng < g.get(nk, 1e18):
                    g[nk] = ng
                    came[nk] = k
                    ddi, ddj = abs(ni - ti), abs(nj - tj)
                    h = (max(ddi, ddj) + (SQ2 - 1) * min(ddi, ddj)) * 1.15
                    heapq.heappush(heap, (ng + h, nk))
            # via
            if not vbl[r]:
                OL = 1 - L
                nk = OL * N + r
                if not bl[OL][r] or nk in tset:
                    ng = gk + via_cost
                    if ng < g.get(nk, 1e18):
                        g[nk] = ng
                        came[nk] = k
                        ddi, ddj = abs(ii - ti), abs(jj - tj)
                        h = (max(ddi, ddj) + (SQ2 - 1) * min(ddi, ddj)) * 1.15
                        heapq.heappush(heap, (ng + h, nk))
        if found is None:
            return None
        path = []
        k = found
        while k != -1:
            L, r = divmod(k, N)
            ii, jj = divmod(r, W)
            path.append((L, ii + i0, jj + j0))
            k = came[k]
        path.reverse()
        return path

    def emit_path(self, path, code, width, neck_w, near):
        # split into same-layer runs, insert vias at layer changes
        runs, cur = [], [path[0]]
        for a, b in zip(path, path[1:]):
            if a[0] != b[0]:
                runs.append(cur)
                self.emit_via((b[2] * RES, b[1] * RES), code)
                cur = [b]
            else:
                cur.append(b)
        runs.append(cur)
        for run in runs:
            if len(run) < 2:
                continue
            L = run[0][0]
            # width per cell
            def wid(c):
                if near is not None and near[c[1], c[2]]:
                    return neck_w
                return width
            # split into groups of equal width; the joint between groups uses the narrower width
            groups, cur = [], [run[0]]
            for c in run[1:]:
                if wid(c) != wid(cur[-1]):
                    groups.append(cur)
                    cur = [c]
                else:
                    cur.append(c)
            groups.append(cur)
            prev_end = None
            for g in groups:
                w = wid(g[0])
                pts = [(c[2] * RES, c[1] * RES) for c in g]
                if prev_end is not None:
                    self.emit_track(L, prev_end[0], pts[0], min(w, prev_end[1]), code)
                pts = simplify(pts, self.simplify_tol)
                for a, b in zip(pts, pts[1:]):
                    self.emit_track(L, a, b, w, code)
                prev_end = (pts[-1], w)
