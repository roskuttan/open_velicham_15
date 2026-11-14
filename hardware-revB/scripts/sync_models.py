"""Copy the (model ...) entries from the library footprints into an existing board file
(text edit, no re-route). Usage: python sync_models.py board.kicad_pcb"""
import os
import re
import sys

PRETTY = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "libraries", "OpenVettamB.pretty"))
ALIAS = {"Package_SON:WSON-12-1EP_3x3mm_P0.5mm_EP1.5x2.5mm_ThermalVias":
         "OpenVettamB:WSON-12-1EP_3x3mm_P0.5mm_EP1.5x2.5mm_ThermalVias"}


def blocks(text, head):
    """(start, end) of every balanced '(head ...' expression."""
    out, i = [], 0
    while True:
        i = text.find("(" + head + " ", i)
        if i < 0:
            return out
        depth, j = 0, i
        while True:
            c = text[j]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            elif c == '"':
                j = text.index('"', j + 1)
            j += 1
        out.append((i, j + 1))
        i = j + 1


def lib_models(fpid):
    lib, name = fpid.split(":")
    if lib != "OpenVettamB":
        return None
    path = os.path.join(PRETTY, name + ".kicad_mod")
    if not os.path.exists(path):
        return None
    s = open(path, encoding="utf-8").read()
    return [s[a:b] for a, b in blocks(s, "model")]


def main(pcb):
    s = open(pcb, encoding="utf-8").read()
    out, pos, n = [], 0, 0
    for a, b in blocks(s, "footprint"):
        fp = s[a:b]
        fpid = re.match(r'\(footprint "([^"]+)"', fp).group(1)
        mods = lib_models(ALIAS.get(fpid, fpid))
        if mods is None:
            continue
        for ma, mb in reversed(blocks(fp, "model")):
            fp = fp[:ma].rstrip(" \t") + fp[mb:]
        fp = fp[:-1].rstrip() + "\n" + "".join("\t\t" + m.strip() + "\n" for m in mods) + "\t)"
        out.append(s[pos:a])
        out.append(fp)
        pos = b
        n += 1
    out.append(s[pos:])
    open(pcb, "w", encoding="utf-8").write("".join(out))
    print("models synced on", n, "footprints")


if __name__ == "__main__":
    main(sys.argv[1])
