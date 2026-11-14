"""Trim dangling track ends that DRC reports (left-over parts of pre-routed escapes).

Plain text edit of the .kicad_pcb: no pcbnew, because KiCad 10's SWIG bindings corrupt state when
board items are deleted from Python. For each net with a `track_dangling` violation, every segment
end that touches nothing (other segment, via or pad of the same net) is pulled back to the farthest
same-net junction on that segment, or the segment is removed if it has none. Run DRC again afterwards.

usage: python fix_dangling.py board.kicad_pcb drc.json
"""
import json
import math
import re
import sys

TOL = 0.02


def fnum(s):
    return float(s)


def blocks(text, head):
    """(start, end, body) of every top-level `\t(head` block."""
    out = []
    for m in re.finditer(r"\n\t\(%s\b" % head, text):
        i = m.start() + 1
        j = text.index("\n\t)", i) + 3
        out.append((i, j, text[i:j]))
    return out


def seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def parse(text):
    segs = []
    for i, j, body in blocks(text, "segment"):
        st = re.search(r"\(start ([-\d.]+) ([-\d.]+)\)", body)
        en = re.search(r"\(end ([-\d.]+) ([-\d.]+)\)", body)
        segs.append(dict(i=i, j=j, body=body,
                         a=(fnum(st.group(1)), fnum(st.group(2))), b=(fnum(en.group(1)), fnum(en.group(2))),
                         w=fnum(re.search(r"\(width ([-\d.]+)\)", body).group(1)),
                         layer=re.search(r'\(layer "([^"]+)"\)', body).group(1),
                         net=re.search(r'\(net "([^"]*)"\)', body).group(1)))
    vias = []
    for i, j, body in blocks(text, "via"):
        at = re.search(r"\(at ([-\d.]+) ([-\d.]+)\)", body)
        vias.append(dict(p=(fnum(at.group(1)), fnum(at.group(2))),
                         r=fnum(re.search(r"\(size ([-\d.]+)\)", body).group(1)) / 2,
                         net=re.search(r'\(net "([^"]*)"\)', body).group(1)))
    pads = []
    for i, j, body in blocks(text, "footprint"):
        at = re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", body)
        fx, fy = fnum(at.group(1)), fnum(at.group(2))
        th = math.radians(fnum(at.group(3)) if at.group(3) else 0.0)
        for pm in re.finditer(r"\n\t\t\(pad .*?\n\t\t\)", body, re.S):
            pb = pm.group(0)
            nm = re.search(r'\(net "([^"]*)"\)', pb)
            if not nm:
                continue
            pa = re.search(r"\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", pb)
            sz = re.search(r"\(size ([-\d.]+) ([-\d.]+)\)", pb)
            px, py = fnum(pa.group(1)), fnum(pa.group(2))
            x = fx + px * math.cos(th) + py * math.sin(th)          # KiCad rotation, y down
            y = fy - px * math.sin(th) + py * math.cos(th)
            layers = re.search(r"\(layers ([^)]*)\)", pb).group(1)
            ang = math.radians(fnum(pa.group(3)) if pa.group(3) else math.degrees(th))   # absolute pad angle
            pads.append(dict(p=(x, y), sx=fnum(sz.group(1)), sy=fnum(sz.group(2)), ang=ang,
                             layers=layers, net=nm.group(1)))
    return segs, vias, pads


def connected(e, s, segs, vias, pads):
    for o in segs:
        if o is s or o.get("dead") or o["net"] != s["net"] or o["layer"] != s["layer"]:
            continue
        if seg_dist(e, o["a"], o["b"]) <= max(TOL, o["w"] / 2 - 0.01):
            return True
    for v in vias:
        if v["net"] == s["net"] and math.hypot(e[0] - v["p"][0], e[1] - v["p"][1]) <= v["r"]:
            return True
    for p in pads:
        if p["net"] == s["net"] and ('"*.Cu"' in p["layers"] or '"%s"' % s["layer"] in p["layers"]):
            dx, dy = e[0] - p["p"][0], e[1] - p["p"][1]          # into the pad's own frame
            lx = dx * math.cos(p["ang"]) - dy * math.sin(p["ang"])
            ly = dx * math.sin(p["ang"]) + dy * math.cos(p["ang"])
            m = s["w"] / 2 + TOL                                    # track end overlaps the pad copper
            if abs(lx) <= p["sx"] / 2 + m and abs(ly) <= p["sy"] / 2 + m:
                return True
    return False


def main(pcb, drc):
    d = json.load(open(drc, encoding="utf-8"))
    nets = set()
    for v in d["violations"]:
        if v["type"] == "track_dangling":
            for it in v["items"]:
                m = re.search(r"Track \[([^\]]*)\]", it["description"])
                if m:
                    nets.add(m.group(1))
    if not nets:
        print("fix_dangling: nothing to do")
        return 0
    text = open(pcb, encoding="utf-8").read()
    segs, vias, pads = parse(text)
    changed = 0
    for _ in range(20):
        again = False
        for s in segs:
            if s.get("dead") or s["net"] not in nets:
                continue
            for end, other in (("a", "b"), ("b", "a")):
                e, o = s[end], s[other]
                if connected(e, s, segs, vias, pads):
                    continue
                L = math.hypot(e[0] - o[0], e[1] - o[1])
                best, bd = None, -1.0
                for t in segs:
                    if t is s or t.get("dead") or t["net"] != s["net"] or t["layer"] != s["layer"]:
                        continue
                    for r in (t["a"], t["b"]):
                        dq = math.hypot(r[0] - o[0], r[1] - o[1])
                        if seg_dist(r, s["a"], s["b"]) <= TOL and TOL < dq < L - TOL and dq > bd:
                            best, bd = r, dq
                for v in vias:
                    if v["net"] == s["net"]:
                        dq = math.hypot(v["p"][0] - o[0], v["p"][1] - o[1])
                        if seg_dist(v["p"], s["a"], s["b"]) <= TOL and TOL < dq < L - TOL and dq > bd:
                            best, bd = v["p"], dq
                if best is None:
                    s["dead"] = True
                else:
                    s[end] = best
                changed += 1
                again = True
                break
        if not again:
            break
    out, pos = [], 0
    for s in segs:
        out.append(text[pos:s["i"]])
        if not s.get("dead"):
            body = re.sub(r"\(start [-\d.]+ [-\d.]+\)", "(start %.6g %.6g)" % s["a"], s["body"], count=1)
            body = re.sub(r"\(end [-\d.]+ [-\d.]+\)", "(end %.6g %.6g)" % s["b"], body, count=1)
            out.append(body)
        else:
            out.append(s["body"][:0])
        pos = s["j"]
        if s.get("dead") and text[pos:pos + 1] == "\n":
            pos += 1
    out.append(text[pos:])
    open(pcb, "w", encoding="utf-8").write("".join(out))
    print("fix_dangling: nets", sorted(nets), "segment ends trimmed/removed:", changed)
    return changed


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
