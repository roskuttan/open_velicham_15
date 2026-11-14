"""Minimal driver for KiCad 10's bundled ngspice (shared library) — no extra installs.

    from spice import run
    data = run(netlist_text, ["v(out)", "i(vsense)"])   # -> dict of numpy arrays, plus "time"/"frequency"

The netlist must contain the analysis line (.tran / .ac / .op). Vectors are written with `wrdata`
to a temp file and read back, so no ctypes struct handling is needed.
"""
import ctypes
import os
import tempfile

import numpy as np

KICAD_BIN = r"C:\Users\angel\AppData\Local\Programs\KiCad\10.0\bin"
os.environ.setdefault("SPICE_LIB_DIR", os.path.join(os.path.dirname(KICAD_BIN), "lib", "ngspice"))
os.add_dll_directory(KICAD_BIN)
_ng = ctypes.CDLL(os.path.join(KICAD_BIN, "ngspice.dll"))

_LOG = []
_SendChar = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
_SendStat = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
_Exit = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)


@_SendChar
def _on_char(msg, ident, user):
    _LOG.append(msg.decode(errors="replace"))
    return 0


@_SendStat
def _on_stat(msg, ident, user):
    return 0


@_Exit
def _on_exit(status, unload, quit_, ident, user):
    return 0


_ng.ngSpice_Init(_on_char, _on_stat, _on_exit, None, None, None, None)
_ng.ngSpice_Command.argtypes = [ctypes.c_char_p]
_ng.ngSpice_Circ.argtypes = [ctypes.POINTER(ctypes.c_char_p)]


def cmd(s):
    return _ng.ngSpice_Command(s.encode())


def run(netlist, vectors, keep_log=False):
    """Load `netlist` (text), run it, return {vector: np.array} with the sweep variable as 'x'."""
    del _LOG[:]
    cmd("destroy all")
    cmd("reset")
    lines = [ln for ln in netlist.strip().splitlines()]
    if not lines[-1].strip().lower().startswith(".end"):
        lines.append(".end")
    arr = (ctypes.c_char_p * (len(lines) + 1))(*[ln.encode() for ln in lines], None)
    if _ng.ngSpice_Circ(arr) != 0:
        raise RuntimeError("netlist rejected:\n" + "".join(_LOG[-30:]))
    cmd("set wr_singlescale")
    cmd("set wr_vecnames")
    cmd("option numdgt=8")
    cmd("run")
    fd, path = tempfile.mkstemp(suffix=".txt")
    os.close(fd)
    cmd("wrdata %s %s" % (path.replace("\\", "/"), " ".join(vectors)))
    try:
        with open(path) as f:
            head = f.readline().split()
            raw = np.loadtxt(f, ndmin=2)
    except Exception as e:
        raise RuntimeError("no data (%s):\n%s" % (e, "\n".join(_LOG[-40:])))
    finally:
        os.remove(path)
    errs = [m for m in _LOG if "error" in m.lower() and "warning" not in m.lower()]
    if errs:
        raise RuntimeError("ngspice errors:\n" + "\n".join(errs[-20:]))
    out = {"x": raw[:, 0]}
    # complex vectors come out as (re, im) column pairs; real ones as one column
    cols = raw.shape[1] - 1
    if cols == 2 * len(vectors):
        for k, v in enumerate(vectors):
            out[v] = raw[:, 1 + 2 * k] + 1j * raw[:, 2 + 2 * k]
    else:
        for k, v in enumerate(vectors):
            out[v] = raw[:, 1 + k]
    if keep_log:
        out["log"] = list(_LOG)
    return out


if __name__ == "__main__":
    d = run("""rc test
V1 in 0 PULSE(0 1 0 1n 1n 1 2)
R1 in out 1k
C1 out 0 1u
.tran 10u 5m
""", ["v(out)"])
    t, v = d["x"], d["v(out)"]
    print("points", len(t), "v(1ms) =", round(float(np.interp(1e-3, t, v)), 4), "(expect 0.632)")
