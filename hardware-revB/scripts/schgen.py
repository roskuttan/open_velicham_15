"""Small KiCad 10 schematic writer (one sheet per object; hierarchical designs are built from several).

Derived from the smart-blinds-controller generator. A design is a list of part dicts:
  dict(ref, lib, value, fp, pins={pin_number: net}, mpn, desc, dnp)
Pins not listed are flagged no-connect. Power nets in POWER_NETS get power symbols,
every other net gets a local label at the end of a short pin stub.
"""
import copy
import math
import os
import uuid as _uuid

from sexpr import parse, dump, find, find1, Sym

S = Sym
SYMDIR = r"C:/Users/angel/AppData/Local/Programs/KiCad/10.0/share/kicad/symbols"
OUTWARD = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}


def snap(v):
    return round(v / 1.27) * 1.27


def rot(px, py, r):
    t = math.radians(r)
    return px * math.cos(t) - py * math.sin(t), px * math.sin(t) + py * math.cos(t)


class Sch:
    def __init__(self, proj, ns, power_nets, extra_symdirs=None, sheet=None):
        self.proj = proj
        self.ns = _uuid.UUID(ns)
        self.tag = sheet or ""                # child sheet name ("" = root sheet)
        self.root = str(_uuid.uuid5(self.ns, "root" if not sheet else "sheetfile/" + sheet))
        self.inst_path = "/" + self.root      # child sheets: "/<root uuid>/<sheet symbol uuid>"
        self.power_nets = power_nets          # net -> power lib id
        self.items = []
        self.pwr = 0
        self.cache = {}
        self.extra = extra_symdirs or {}      # lib nickname -> .kicad_sym file path
        self.parts = {}

    # ------------------------------------------------------------ library
    def uid(self, *k):
        key = "/".join(str(x) for x in k)
        if self.tag and k and k[0] not in ("sym", "pin"):   # symbol uuids stay global (board links)
            key = self.tag + "|" + key
        return str(_uuid.uuid5(self.ns, key))

    def load(self, lib_id):
        if lib_id in self.cache:
            return self.cache[lib_id]
        lib, name = lib_id.split(":")
        if lib in self.extra:
            tree = parse(open(self.extra[lib], encoding="utf-8").read())
            sym = [s for s in find(tree, "symbol") if s[1] == name][0]
        else:
            tree = parse(open(os.path.join(SYMDIR, lib + ".kicad_symdir", name + ".kicad_sym"),
                              encoding="utf-8").read())
            sym = find1(tree, "symbol")
        ext = find1(sym, "extends")
        if ext:
            parent, _ = self.load(lib + ":" + ext[1])
            flat = copy.deepcopy(parent)
            flat[1] = name
            cprops = {p[1]: p for p in find(sym, "property")}
            for i, x in enumerate(flat):
                if isinstance(x, list) and x and x[0] == "property" and x[1] in cprops:
                    flat[i] = copy.deepcopy(cprops.pop(x[1]))
            for p in cprops.values():
                flat.append(copy.deepcopy(p))
            pname = ext[1]
            for x in flat:
                if isinstance(x, list) and x and x[0] == "symbol" and x[1].startswith(pname + "_"):
                    x[1] = name + x[1][len(pname):]
            sym = flat
        else:
            sym = copy.deepcopy(sym)
            sym[1] = name
        pins = []

        def walk(e):
            for x in e:
                if isinstance(x, list):
                    if x and x[0] == "pin":
                        at = find1(x, "at")
                        hidden = bool(find1(x, "hide")) or (S("hide") in x)
                        pins.append(dict(num=find1(x, "number")[1], name=find1(x, "name")[1],
                                         etype=str(x[1]), x=float(at[1]), y=float(at[2]),
                                         a=int(float(at[3])), hidden=hidden))
                    else:
                        walk(x)
        walk(sym)
        self.cache[lib_id] = (sym, pins)
        return sym, pins

    def embedded(self, lib_id):
        sym, _ = self.load(lib_id)
        e = copy.deepcopy(sym)
        e[1] = lib_id
        return e

    def pin_points(self, lib_id, X, Y, r):
        _, pins = self.load(lib_id)
        res = []
        for p in pins:
            rx, ry = rot(p["x"], p["y"], r)
            a = (p["a"] + r) % 360
            res.append(dict(p, sx=round(X + rx, 3), sy=round(Y - ry, 3), dirn=OUTWARD[a]))
        return res

    # ------------------------------------------------------------ emitters
    @staticmethod
    def eff(size=1.27, justify=None, hide=False, bold=False):
        f = [S("font"), [S("size"), size, size]]
        if bold:
            f.append([S("bold"), S("yes")])
        e = [S("effects"), f]
        if justify:
            e.append([S("justify")] + [S(j) for j in justify.split()])
        if hide:
            e.append([S("hide"), S("yes")])
        return e

    def prop(self, name, value, x, y, a=0, hide=False, justify=None):
        return [S("property"), name, value, [S("at"), x, y, a], self.eff(justify=justify, hide=hide)]

    def symbol(self, lib_id, ref, value, X, Y, r=0, fp="", props=None, in_bom=True, on_board=True,
               ref_at=None, val_at=None, dnp=False):
        sym, pins = self.load(lib_id)
        s = [S("symbol"), [S("lib_id"), lib_id], [S("at"), X, Y, r], [S("unit"), 1],
             [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes" if in_bom else "no")],
             [S("on_board"), S("yes" if on_board else "no")], [S("dnp"), S("yes" if dnp else "no")],
             [S("uuid"), self.uid("sym", ref)]]
        hide_ref = ref.startswith("#")
        rx, ry = ref_at or (X + 2.54, Y - 1.27)
        vx, vy = val_at or (X + 2.54, Y + 1.27)
        fa = r if r in (90, 270) else 0
        jl = "right" if fa else "left"
        s.append(self.prop("Reference", ref, rx, ry, a=fa, hide=hide_ref, justify=None if ref_at else jl))
        s.append(self.prop("Value", value, vx, vy, a=fa, hide=lib_id == "power:PWR_FLAG",
                           justify=None if val_at else jl))
        s.append(self.prop("Footprint", fp, X, Y, hide=True))
        s.append(self.prop("Datasheet", "", X, Y, hide=True))
        for k, v in (props or {}).items():
            s.append(self.prop(k, v, X, Y, hide=True))
        for num in sorted({p["num"] for p in pins}):
            s.append([S("pin"), num, [S("uuid"), self.uid("pin", ref, num)]])
        s.append([S("instances"), [S("project"), self.proj, [S("path"), self.inst_path,
                                                            [S("reference"), ref], [S("unit"), 1]]]])
        self.items.append(s)

    def wire(self, x1, y1, x2, y2):
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
            return
        self.items.append([S("wire"), [S("pts"), [S("xy"), x1, y1], [S("xy"), x2, y2]],
                           [S("stroke"), [S("width"), 0], [S("type"), S("default")]],
                           [S("uuid"), self.uid("w", x1, y1, x2, y2)]])

    def label(self, net, x, y, dirn):
        a = {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[dirn]
        just = "right bottom" if a in (180, 270) else "left bottom"
        self.items.append([S("label"), net, [S("at"), x, y, a], self.eff(justify=just),
                           [S("uuid"), self.uid("lbl", net, x, y)]])

    def hlabel(self, net, x, y, dirn, shape="bidirectional"):
        """Hierarchical label: connects to the sheet pin of the same name on the parent sheet."""
        a = {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[dirn]
        just = "right" if a in (180, 270) else "left"
        self.items.append([S("hierarchical_label"), net, [S("shape"), S(shape)], [S("at"), x, y, a],
                           self.eff(justify=just), [S("uuid"), self.uid("hlbl", net, x, y)]])

    def sheet_symbol(self, name, file, x, y, w, h, pins, page, uid):
        """Sheet symbol on this (parent) sheet. pins: [(name, shape, "left"|"right", y)]."""
        it = [S("sheet"), [S("at"), x, y], [S("size"), w, h], [S("exclude_from_sim"), S("no")],
              [S("in_bom"), S("yes")], [S("on_board"), S("yes")], [S("dnp"), S("no")],
              [S("stroke"), [S("width"), 0.1524], [S("type"), S("solid")]],
              [S("fill"), [S("color"), 0, 0, 0, 0.0]], [S("uuid"), uid],
              [S("property"), "Sheetname", name, [S("at"), x, round(y - 0.7116, 4), 0],
               self.eff(size=1.5, justify="left bottom", bold=True)],
              [S("property"), "Sheetfile", file, [S("at"), x, round(y + h + 0.5846, 4), 0],
               self.eff(justify="left top")]]
        for pn, shape, side, py in pins:
            px = x + w if side == "right" else x
            it.append([S("pin"), pn, S(shape), [S("at"), px, py, 0 if side == "right" else 180],
                       [S("uuid"), self.uid("spin", name, pn)],
                       self.eff(justify="right" if side == "right" else "left")])
        it.append([S("instances"), [S("project"), self.proj, [S("path"), "/" + self.root, [S("page"), str(page)]]]])
        self.items.append(it)

    def power(self, net, x, y, dirn):
        self.pwr += 1
        lib = self.power_nets[net]
        down = lib in ("power:GND", "power:GNDPWR", "power:GNDA", "power:Earth")
        if down:
            r = {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[dirn]
        else:
            r = {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[dirn]
        dx, dy = dirn
        k = 6.5 if dy == 0 else 5.0
        self.symbol(lib, "#PWR%03d" % self.pwr, net, x, y, r, in_bom=False, on_board=False,
                    ref_at=(x, y), val_at=(x + dx * k, y + dy * k))

    def noconn(self, x, y):
        self.items.append([S("no_connect"), [S("at"), x, y], [S("uuid"), self.uid("nc", x, y)]])

    def text(self, t, x, y, size=2.0, bold=True, just="left bottom"):
        self.items.append([S("text"), t, [S("exclude_from_sim"), S("no")], [S("at"), x, y, 0],
                           self.eff(size=size, justify=just, bold=bold),
                           [S("uuid"), self.uid("t", t, x, y)]])

    def frame(self, x1, y1, x2, y2, title, box=True):
        if box:
            self.items.append([S("rectangle"), [S("start"), x1, y1], [S("end"), x2, y2],
                               [S("stroke"), [S("width"), 0.254], [S("type"), S("dash")]],
                               [S("fill"), [S("type"), S("none")]], [S("uuid"), self.uid("rect", title)]])
        self.text(title, x1 + 2, y1 + 5)

    def flag(self, net, x, y):
        """PWR_FLAG on a net (drawn with a label so it joins the net)."""
        x, y = snap(x), snap(y)
        self.pwr += 1
        self.symbol("power:PWR_FLAG", "#FLG%02d" % self.pwr, "PWR_FLAG", x, y, 0, in_bom=False,
                    on_board=False, ref_at=(x, y + 3), val_at=(x, y - 4))
        if net in self.power_nets:
            self.wire(x, y, x, y + 2.54)
            self.power(net, x, y + 2.54, (0, 1))
        else:
            self.wire(x, y, x, y + 2.54)
            self.label(net, x, y + 2.54, (0, 1))

    # ------------------------------------------------------------ placement
    def part_symbol(self, p, X, Y, r=0):
        props = {}
        if p.get("mpn"):
            props["MPN"] = p["mpn"]
        if p.get("lcsc"):
            props["LCSC"] = p["lcsc"]
        if p.get("desc"):
            props["Description"] = p["desc"]
        sym, pins = self.load(p["lib"])
        ref_at = val_at = None
        if len(pins) > 8:
            def lp(name):
                pr = [q for q in find(sym, "property") if q[1] == name][0]
                at = find1(pr, "at")
                return (X + float(at[1]), Y - float(at[2]))
            ref_at, val_at = lp("Reference"), lp("Value")
        self.symbol(p["lib"], p["ref"], p["value"], X, Y, r, fp=p["fp"], props=props, ref_at=ref_at,
                    val_at=val_at, dnp=p.get("dnp", False),
                    in_bom=not (p["lib"].startswith(("Mechanical:", "Connector:TestPoint"))
                                or "WirePad" in p["fp"]))

    def place(self, p, X, Y, r=0, stub=2.54, chain=None):
        """Place a part with stubs + labels/power symbols on every connected pin.
        chain: {pin_num: (x, y)} pins to wire directly to a point instead of labelling."""
        X, Y = snap(X), snap(Y)
        self.part_symbol(p, X, Y, r)
        self.parts[p["ref"]] = (X, Y, r)
        if p["lib"].startswith("Mechanical:"):
            return
        pts, done = [], set()
        for pp in self.pin_points(p["lib"], X, Y, r):
            key = (pp["sx"], pp["sy"])
            if pp["hidden"] or key in done:
                continue
            done.add(key)
            pts.append(pp)
        stubs = {}
        for side in [(0, -1), (0, 1)]:
            sp = sorted([q for q in pts if q["dirn"] == side and p["pins"].get(q["num"]) in self.power_nets],
                        key=lambda q: q["sx"])
            for i in range(1, len(sp)):
                if abs(sp[i]["sx"] - sp[i - 1]["sx"]) < 5 and \
                        p["pins"][sp[i]["num"]] != p["pins"][sp[i - 1]["num"]] and \
                        stubs.get(id(sp[i - 1]), stub) == stub:
                    stubs[id(sp[i])] = stub + 5.08
        ends = []
        for pp in pts:
            net = p["pins"].get(pp["num"])
            if net is None:
                if pp["etype"] != "no_connect":
                    self.noconn(pp["sx"], pp["sy"])
                continue
            if chain and pp["num"] in chain:
                continue
            dx, dy = pp["dirn"]
            L = stubs.get(id(pp), stub)
            ex, ey = round(pp["sx"] + dx * L, 3), round(pp["sy"] + dy * L, 3)
            self.wire(pp["sx"], pp["sy"], ex, ey)
            ends.append(dict(net=net, x=ex, y=ey, d=(dx, dy)))
        used = set()
        for e in ends:
            if e["net"] not in self.power_nets or e["d"][1] != 0 or id(e) in used:
                continue
            line = sorted([o for o in ends if o["d"] == e["d"] and abs(o["x"] - e["x"]) < 1e-6],
                          key=lambda o: o["y"])
            i = line.index(e)
            run = [e]
            j = i + 1
            while j < len(line) and line[j]["net"] == e["net"] and line[j]["y"] - run[-1]["y"] <= 5.09:
                run.append(line[j])
                j += 1
            j = i - 1
            while j >= 0 and line[j]["net"] == e["net"] and run[0]["y"] - line[j]["y"] <= 5.09:
                run.insert(0, line[j])
                j -= 1
            for k in range(1, len(run)):
                self.wire(run[k - 1]["x"], run[k - 1]["y"], run[k]["x"], run[k]["y"])
            for o in run:
                used.add(id(o))
            down = self.power_nets[e["net"]] in ("power:GND", "power:GNDPWR", "power:GNDA")
            if len(run) > 1:
                anchor = run[-1] if down else run[0]
                self.power(e["net"], anchor["x"], anchor["y"], anchor["d"])
            else:
                vd = (0, 1) if down else (0, -1)
                blocked = any(o is not e and abs(o["x"] - e["x"]) < 1e-6 and
                              0 < (o["y"] - e["y"]) * vd[1] <= 5.5 for o in ends)
                self.power(e["net"], e["x"], e["y"], e["d"] if blocked else vd)
        for e in ends:
            if id(e) in used:
                continue
            if e["net"] in self.power_nets:
                self.power(e["net"], e["x"], e["y"], e["d"])
            else:
                self.label(e["net"], e["x"], e["y"], e["d"])

    def pin_xy(self, p, num):
        X, Y, r = self.parts[p["ref"]]
        for pp in self.pin_points(p["lib"], X, Y, r):
            if pp["num"] == num:
                return pp["sx"], pp["sy"]
        raise KeyError((p["ref"], num))

    # ------------------------------------------------------------ write
    @staticmethod
    def _shift(e, dx, dy):
        """Translate every absolute coordinate of an item tree (symbol instances, wires, labels, text...)."""
        if not isinstance(e, list) or not e:
            return
        if e[0] in ("at", "xy", "start", "end", "center", "mid") and len(e) >= 3 and \
                all(isinstance(v, (int, float)) for v in e[1:3]):
            e[1] = round(e[1] + dx, 4)
            e[2] = round(e[2] + dy, 4)
            return
        for x in e[1:]:
            Sch._shift(x, dx, dy)

    def write(self, path, title, paper="A3", company="", comments=(), date="2026-11-06", rev="B",
              shift=(0.0, 0.0)):
        lib_ids = []
        for it in self.items:
            if it[0] == "symbol":
                li = find1(it, "lib_id")[1]
                if li not in lib_ids:
                    lib_ids.append(li)
        tb = [S("title_block"), [S("title"), title], [S("date"), date], [S("rev"), rev],
              [S("company"), company]]
        for i, c in enumerate(comments):
            tb.append([S("comment"), i + 1, c])
        doc = [S("kicad_sch"), [S("version"), S("20260101")], [S("generator"), "eeschema"],
               [S("generator_version"), "10.0"], [S("uuid"), self.root], [S("paper"), paper], tb,
               [S("lib_symbols")] + [self.embedded(li) for li in lib_ids]]
        if shift != (0.0, 0.0):
            for it in self.items:
                self._shift(it, *shift)
        doc += self.items
        if not self.tag:                          # only the root sheet carries sheet_instances
            doc.append([S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]])
        doc.append([S("embedded_fonts"), S("no")])
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(dump(doc) + "\n")
        print("wrote", os.path.basename(path), len(self.items), "items")
