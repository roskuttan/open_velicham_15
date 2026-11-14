"""Minimal KiCad s-expression parser/writer."""
import re

TOK = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))', re.S)
BS = chr(92)


class Sym(str):
    """Unquoted atom."""


def unescape(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == BS and i + 1 < len(s):
            nxt = s[i + 1]
            out.append({"n": "\n", "t": "\t"}.get(nxt, nxt))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def parse(text):
    stack, cur = [], []
    pos, n = 0, len(text)
    while pos < n:
        m = TOK.match(text, pos)
        if not m:
            if text[pos:].strip() == "":
                break
            raise ValueError("parse error at %d" % pos)
        pos = m.end()
        if m.group(1):
            stack.append(cur)
            cur = []
        elif m.group(2):
            done = cur
            cur = stack.pop()
            cur.append(done)
        elif m.group(3) is not None:
            cur.append(unescape(m.group(3)))
        elif m.group(4) is not None:
            cur.append(Sym(m.group(4)))
    return cur[0]


def q(s):
    s = str(s).replace(BS, BS + BS).replace('"', BS + '"').replace("\n", BS + "n")
    return '"' + s + '"'


def fmtnum(v):
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, int):
        return str(v)
    s = ("%.6f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def atom(x):
    if isinstance(x, Sym):
        return str(x)
    if isinstance(x, (bool, int, float)):
        return fmtnum(x)
    return q(x)


def dump(e, ind=0):
    if isinstance(e, list):
        if not e:
            return "()"
        if all(not isinstance(x, list) for x in e):
            return "(" + " ".join(atom(x) for x in e) + ")"
        out = "(" + atom(e[0])
        for x in e[1:]:
            if isinstance(x, list):
                out += "\n" + "\t" * (ind + 1) + dump(x, ind + 1)
            else:
                out += " " + atom(x)
        return out + "\n" + "\t" * ind + ")"
    return atom(e)


def find(e, key):
    return [x for x in e if isinstance(x, list) and x and x[0] == key]


def find1(e, key):
    r = find(e, key)
    return r[0] if r else None
