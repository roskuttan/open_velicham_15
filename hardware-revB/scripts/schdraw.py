"""Wired schematic drawing on top of schgen.Sch (KiCad 10).

Instead of a label on every pin, parts are placed and wired like a hand-drawn schematic:

    d = Draw(proj, ns, power_nets, extra_libs, design_parts)
    d.put("U1", x, y)                       # symbol, horizontal designator text, NC flags for unused pins
    d.two("R3", (x, y1), (x, y2))           # 2-pin part centred between two points and wired to both
    d.w(d.pin("U1", "6"), (x, y), ...)      # orthogonal polyline
    d.lab("P_BUS", (x, y), "right")         # local net label (keeps the PCB net names)
    d.psym("+24V", (x, y)); d.gnd((x, y))    # power symbols
    d.finish()                              # split wires at T's, add junction dots, emit everything

verify() compares the exported netlist with design_main's pin->net map, and
pdf_overlaps() finds overlapping text in the plotted PDF (ground truth, not estimates).
"""
import math
import re
import subprocess
import tempfile
import os

from schgen import Sch, S, snap, rot, find, find1

KICAD_CLI = r"C:\Users\angel\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe"

TWO = ("Device:R", "Device:C", "Device:C_Polarized", "Device:L", "Device:Fuse", "Device:Varistor",
       "Device:D", "Device:D_Schottky", "Device:D_Zener", "Device:LED")
DIODES = ("Device:D", "Device:D_Schottky", "Device:D_Zener", "Device:LED")
HALF_W = {"Device:R": 1.1, "Device:C": 2.1, "Device:C_Polarized": 2.1, "Device:L": 1.1, "Device:Fuse": 1.0,
          "Device:Varistor": 1.6, "Device:D": 1.4, "Device:D_Schottky": 1.4, "Device:D_Zener": 1.4,
          "Device:LED": 1.4}


def r3(v):
    return round(v + 0.0, 3)


def P2(p):
    return (r3(p[0]), r3(p[1]))


class Draw(Sch):
    def __init__(self, proj, ns, power_nets, extra, parts, sheet=None):
        super().__init__(proj, ns, power_nets, extra, sheet)
        self.P = parts
        self.segs = []
        self.anchors = []            # label / power / pin connection points (x, y)
        self.placed = {}
        self.junc = []
        self.nc_done = set()

    # ------------------------------------------------------------------ geometry
    def pins_of(self, ref):
        X, Y, r, mir = self.placed[ref]
        _, pins = self.load(self.P[ref]["lib"])
        out = {}
        for p in pins:
            rx, ry = rot(p["x"], p["y"], r)
            sx = X - rx if mir else X + rx
            out.setdefault(p["num"], dict(p, sx=r3(sx), sy=r3(Y - ry)))
        return out

    def pin(self, ref, num):
        q = self.pins_of(ref)[num]
        return (q["sx"], q["sy"])

    # ------------------------------------------------------------------ fields
    @staticmethod
    def _stored_just(r, h, v):
        """KiCad 10 renders field justification flipped (both axes) for symbols at 90 and 180 degrees."""
        if r in (90, 180):
            h = {"left": "right", "right": "left"}.get(h, h)
            v = {"top": "bottom", "bottom": "top"}.get(v, v)
        return h, v

    def _set_field(self, item, name, x, y, h="left", v="center", hide=False):
        r = int(find1(item, "at")[3])
        fa = 90 if r in (90, 270) else 0
        hs, vs = self._stored_just(r, h, v)
        if find1(item, "mirror"):            # a mirrored symbol flips the horizontal justification too
            hs = {"left": "right", "right": "left"}.get(hs, hs)
        for k, x_ in enumerate(item):
            if isinstance(x_, list) and x_ and x_[0] == "property" and x_[1] == name:
                just = " ".join(j for j in (hs, vs) if j != "center")
                item[k] = [S("property"), name, x_[2], [S("at"), r3(x), r3(y), fa],
                           self.eff(justify=just or None, hide=hide)]

    def texts(self, ref, mode="auto", dx=0.0, dy=0.0):
        """Place Reference + Value horizontally next to the part.
        mode: right | left | above | below | aboveleft | none | (rx, ry, vx, vy, h)"""
        p = self.P[ref]
        X, Y, r, mir = self.placed[ref]
        item = self._item[ref]
        lib = p["lib"]
        if mode == "none":
            self._set_field(item, "Reference", X, Y, hide=True)
            self._set_field(item, "Value", X, Y, hide=True)
            return
        if isinstance(mode, tuple):
            rx, ry, vx, vy, h = mode
            self._set_field(item, "Reference", rx, ry, h=h)
            self._set_field(item, "Value", vx, vy, h=h)
            return
        vertical = lib in TWO and ((lib in DIODES) == (r in (90, 270)))
        hw = HALF_W.get(lib, 2.0)
        if mode == "auto":
            mode = "right" if vertical else "above"
        if mode in ("right", "left"):
            off = hw + 1.0
            sx = X + off + dx if mode == "right" else X - off + dx
            h = "left" if mode == "right" else "right"
            self._set_field(item, "Reference", sx, Y - 1.27 + dy, h=h)
            self._set_field(item, "Value", sx, Y + 1.27 + dy, h=h)
        elif mode == "above":            # horizontal part: designator above, value below
            off = hw + 1.0
            self._set_field(item, "Reference", X + dx, Y - off - 0.6 + dy, h="center")
            self._set_field(item, "Value", X + dx, Y + off + 0.6 + dy, h="center")
        elif mode == "stack_above":
            off = hw + 1.0
            self._set_field(item, "Reference", X + dx, Y - off - 3.0 + dy, h="center")
            self._set_field(item, "Value", X + dx, Y - off - 0.6 + dy, h="center")
        elif mode == "stack_below":
            off = hw + 1.0
            self._set_field(item, "Reference", X + dx, Y + off + 0.6 + dy, h="center")
            self._set_field(item, "Value", X + dx, Y + off + 3.0 + dy, h="center")

    # ------------------------------------------------------------------ placement
    def put(self, ref, x, y, r=0, mirror=False, text="auto", nc=True):
        p = self.P[ref]
        X, Y = snap(x), snap(y)
        self.part_symbol(p, X, Y, r)
        item = self.items[-1]
        if mirror:
            item.insert(3, [S("mirror"), S("y")])
        if not hasattr(self, "_item"):
            self._item = {}
        self._item[ref] = item
        self.placed[ref] = (X, Y, r, mirror)
        pins = self.pins_of(ref)
        for num, q in pins.items():
            if q["hidden"]:
                continue
            if num in p["pins"]:
                self.anchors.append((q["sx"], q["sy"]))
            elif nc and q["etype"] != "no_connect" and (q["sx"], q["sy"]) not in self.nc_done:
                self.noconn(q["sx"], q["sy"])
                self.nc_done.add((q["sx"], q["sy"]))
        if p["lib"] in TWO or p["lib"].startswith(("Reference_Voltage", "Isolator")):
            if text is not None:
                self.texts(ref, text)
        elif isinstance(text, tuple) or text == "none":
            self.texts(ref, text)
        return pins

    def two(self, ref, a, b, first="1", text="auto", r=None):
        """2-pin part centred between a and b (same x or same y); pin `first` faces a."""
        lib = self.P[ref]["lib"]
        a, b = P2(a), P2(b)
        vert = abs(a[0] - b[0]) < 1e-6
        assert vert or abs(a[1] - b[1]) < 1e-6, (ref, a, b)
        cx, cy = snap((a[0] + b[0]) / 2), snap((a[1] + b[1]) / 2)
        if vert:
            cx = a[0]
        else:
            cy = a[1]
        if r is None:
            down = (b[1] > a[1]) if vert else (b[0] > a[0])        # a is above / left of b
            if lib in DIODES:
                # D: pin1 (K) at lib (-3.81,0). r=0 K left; 180 K right; 270 K top; 90 K bottom
                k_at_a = first == "1"
                if vert:
                    r = 270 if (k_at_a == down) else 90
                else:
                    r = 0 if (k_at_a == down) else 180
            else:
                # R/C/L: pin1 at lib (0,3.81). r=0 pin1 top; 180 bottom; 90 pin1 left; 270 right
                one_at_a = first == "1"
                if vert:
                    r = 0 if (one_at_a == down) else 180
                else:
                    r = 90 if (one_at_a == down) else 270
        self.put(ref, cx, cy, r, text=text)
        pa = self.pin(ref, first)
        other = [n for n in self.pins_of(ref) if n != first][0]
        pb = self.pin(ref, other)
        self.w(a, pa)
        self.w(pb, b)
        return pa, pb

    # ------------------------------------------------------------------ wires & symbols
    def w(self, *pts):
        pts = [P2(p) for p in pts]
        for p, q in zip(pts, pts[1:]):
            if p == q:
                continue
            assert abs(p[0] - q[0]) < 1e-6 or abs(p[1] - q[1]) < 1e-6, ("diagonal wire", p, q)
            self.segs.append((p, q))

    def lab(self, net, at, side="right", stub=None, hier=None):
        """Net label anchored at `at` (on a wire or pin). side = text direction: right/left/up/down.
        stub=(dx, dy) draws a short wire from `at` first and puts the label at its end.
        hier = shape (input/output/bidirectional/passive): hierarchical label to the parent sheet."""
        at = P2(at)
        if stub:
            end = P2((at[0] + stub[0], at[1] + stub[1]))
            self.w(at, end)
            at = end
        d = {"right": (1, 0), "left": (-1, 0), "up": (0, -1), "down": (0, 1)}[side]
        if hier:
            self.hlabel(net, at[0], at[1], d, hier)
        else:
            self.label(net, at[0], at[1], d)
        self.anchors.append(at)
        return at

    def psym(self, net, at):
        at = P2(at)
        down = self.power_nets[net] in ("power:GND", "power:GNDPWR", "power:GNDA")
        self.power(net, at[0], at[1], (0, 1) if down else (0, -1))
        self.anchors.append(at)
        return at

    def gnd(self, at):
        return self.psym("GND", at)

    def flag_at(self, at):
        """PWR_FLAG with its pin on a point of the net (a wire or pin), body above."""
        at = P2(at)
        self.pwr += 1
        self.symbol("power:PWR_FLAG", "#FLG%02d" % self.pwr, "PWR_FLAG", at[0], at[1], 0, in_bom=False,
                    on_board=False, ref_at=at, val_at=(at[0], at[1] - 3.0))
        self.anchors.append(at)

    def dashed(self, pts, width=0.254):
        self.items.append([S("polyline"), [S("pts")] + [[S("xy"), r3(x), r3(y)] for x, y in pts],
                           [S("stroke"), [S("width"), width], [S("type"), S("dash")]],
                           [S("fill"), [S("type"), S("none")]],
                           [S("uuid"), self.uid("dash", *pts[0], *pts[-1])]])

    def junction(self, x, y):
        self.items.append([S("junction"), [S("at"), x, y], [S("diameter"), 0], [S("color"), 0, 0, 0, 0],
                           [S("uuid"), self.uid("j", x, y)]])

    def note(self, t, x, y, size=1.27, bold=False):
        self.text(t, x, y, size=size, bold=bold, just="left top")

    def finish(self):
        """Split segments at every connection point lying on them, add junction dots, emit wires."""
        segs = []
        seen = set()
        for p, q in self.segs:
            k = tuple(sorted((p, q)))
            if k not in seen:
                seen.add(k)
                segs.append(k)
        pts = set(self.anchors)
        for p, q in segs:
            pts.add(p)
            pts.add(q)
        out = []
        for p, q in segs:
            inner = []
            for t in pts:
                if t in (p, q):
                    continue
                if abs(p[0] - q[0]) < 1e-6 and abs(t[0] - p[0]) < 1e-6 and min(p[1], q[1]) < t[1] < max(p[1], q[1]):
                    inner.append(t)
                elif abs(p[1] - q[1]) < 1e-6 and abs(t[1] - p[1]) < 1e-6 and min(p[0], q[0]) < t[0] < max(p[0], q[0]):
                    inner.append(t)
            chain = sorted([p, q] + inner, key=lambda t: (t[0], t[1]))
            for a, b in zip(chain, chain[1:]):
                out.append((a, b))
        deg = {}
        for a, b in out:
            deg[a] = deg.get(a, 0) + 1
            deg[b] = deg.get(b, 0) + 1
        anchors = set(self.anchors)
        for t, n in deg.items():
            if n + (1 if t in anchors else 0) >= 3:
                self.junction(t[0], t[1])
        for a, b in out:
            self.wire(a[0], a[1], b[0], b[1])
        self.segs = []


# ---------------------------------------------------------------------- verification
def netlist_map(sch_path):
    """{(ref, pin): net} from kicad-cli's netlist export."""
    from sexpr import parse
    fd, tmp = tempfile.mkstemp(suffix=".net")
    os.close(fd)
    subprocess.run([KICAD_CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", tmp, sch_path],
                   check=True, capture_output=True)
    tree = parse(open(tmp, encoding="utf-8").read())
    os.remove(tmp)
    m = {}
    for net in find(find1(tree, "nets"), "net"):
        name = find1(net, "name")[1]
        for node in find(net, "node"):
            m[(find1(node, "ref")[1], find1(node, "pin")[1])] = name
    return m


def verify(sch_path, parts, power_nets):
    """Compare the drawn connectivity with the design (net partition, not label text).
    Every design net must be exactly one KiCad net holding exactly its pins; power nets keep their names."""
    got = netlist_map(sch_path)
    probs, d2k = [], {}
    for ref, p in parts.items():
        for num, net in p["pins"].items():
            k = got.get((ref, num))
            if k is None or k.startswith("unconnected-"):
                probs.append("%s.%s (%s) is not connected" % (ref, num, net))
            elif d2k.setdefault(net, k) != k:
                probs.append("net %s is split: %s and %s (at %s.%s)" % (net, d2k[net], k, ref, num))
    owner = {}
    for dn, k in d2k.items():
        if k in owner:
            probs.append("nets %s and %s are shorted together (%s)" % (owner[k], dn, k))
        owner[k] = dn
    for (ref, num), k in got.items():
        if k in owner and num not in parts.get(ref, {}).get("pins", {}):
            probs.append("%s.%s is unexpectedly on %s" % (ref, num, owner[k]))
    for dn in power_nets:
        if dn in d2k and d2k[dn] != dn:
            probs.append("power net %s came out as %s" % (dn, d2k[dn]))
    return probs


def pdf_overlaps(sch_path, min_area=0.15):
    """Plot the schematic and report overlapping text spans and text crossed by lines (mm units)."""
    import pymupdf
    fd, pdf = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    subprocess.run([KICAD_CLI, "sch", "export", "pdf", "-o", pdf, sch_path], check=True, capture_output=True)
    doc = pymupdf.open(pdf)
    probs = []
    for pno, page in enumerate(doc):
        probs += [p[:3] + (p[3], "page %d" % (pno + 1)) for p in _page_overlaps(page, min_area)]
    doc.close()
    os.remove(pdf)
    return probs


def _page_overlaps(page, min_area):
    k = 25.4 / 72
    spans = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                t = s["text"].strip()
                if not t:
                    continue
                x0, y0, x1, y1 = [v * k for v in s["bbox"]]
                spans.append((t, (x0, y0, x1, y1)))
    lines = []
    for d in page.get_drawings():
        for it in d["items"]:
            if it[0] == "l":
                (a, b) = it[1], it[2]
                lines.append((a.x * k, a.y * k, b.x * k, b.y * k))
            elif it[0] == "re":
                r = it[1]
                for (ax, ay, bx, by) in ((r.x0, r.y0, r.x1, r.y0), (r.x1, r.y0, r.x1, r.y1),
                                         (r.x1, r.y1, r.x0, r.y1), (r.x0, r.y1, r.x0, r.y0)):
                    lines.append((ax * k, ay * k, bx * k, by * k))
    uniq, seen = [], set()               # KiCad plots each text twice (stroke + searchable layer)
    for t, bx in spans:
        key = (t, tuple(round(v, 1) for v in bx))
        if key not in seen:
            seen.add(key)
            uniq.append((t, bx))
    spans = uniq
    probs = []

    def inter(a, b):
        w = min(a[2], b[2]) - max(a[0], b[0])
        h = min(a[3], b[3]) - max(a[1], b[1])
        return w * h if w > 0 and h > 0 else 0

    # span boxes carry ~0.4 mm of ascent/descent padding: adjacent text lines would "overlap" by that
    core = [(t, (b[0] + 0.1, b[1] + 0.45, b[2] - 0.1, b[3] - 0.45)) for t, b in spans]
    for i in range(len(spans)):
        for j in range(i + 1, len(spans)):
            ar = inter(core[i][1], core[j][1])
            if ar > min_area:
                probs.append(("text/text", spans[i][0], spans[j][0], [round(v, 1) for v in spans[i][1]]))

    def seg_hits_box(l, bx):
        x0, y0, x1, y1 = bx
        ax, ay, cx, cy = l
        if math.hypot(cx - ax, cy - ay) < 1.0:       # glyph strokes are short
            return False
        # glyph strokes lie (almost) inside their own box: only count lines that clearly leave it
        e = 0.7
        inside_a = x0 - e <= ax <= x1 + e and y0 - e <= ay <= y1 + e
        inside_c = x0 - e <= cx <= x1 + e and y0 - e <= cy <= y1 + e
        if inside_a and inside_c:
            return False
        # Liang-Barsky clip
        dx, dy = cx - ax, cy - ay
        t0, t1 = 0.0, 1.0
        for p, q in ((-dx, ax - x0), (dx, x1 - ax), (-dy, ay - y0), (dy, y1 - ay)):
            if abs(p) < 1e-12:
                if q < 0:
                    return False
            else:
                t = q / p
                if p < 0:
                    t0 = max(t0, t)
                else:
                    t1 = min(t1, t)
        return t0 < t1 and (t1 - t0) * math.hypot(dx, dy) > 0.3

    for t, bx in spans:
        # shrink: label text sits 0.3 mm off its wire, pin numbers sit on their pin line
        sh = (bx[0] + 0.15, bx[1] + 0.35, bx[2] - 0.15, bx[3] - 0.35)
        if sh[2] <= sh[0] or sh[3] <= sh[1]:
            continue
        for l in lines:
            if seg_hits_box(l, sh):
                probs.append(("text/line", t, "", [round(v, 1) for v in bx]))
                break
    return probs
