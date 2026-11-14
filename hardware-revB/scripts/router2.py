"""Router extension: class-aware clearances, allowed-region masks, rounded outline + slots,
and fast (square / L-inf) dilation so a 100 x 78 mm board at 0.05 mm stays quick."""
import math

import numpy as np

from router import Router, RES


def _dil1d(m, r, axis):
    if r <= 0:
        return m
    a = m.astype(np.int32)
    cs = np.cumsum(a, axis=axis)
    n = a.shape[axis]
    pad = [(0, 0), (0, 0)]
    pad[axis] = (1, 0)
    cs = np.pad(cs, pad)
    idx = np.arange(n)
    hi = np.minimum(idx + r + 1, n)
    lo = np.maximum(idx - r, 0)
    if axis == 1:
        return (cs[:, hi] - cs[:, lo]) > 0
    return (cs[hi, :] - cs[lo, :]) > 0


class Router2(Router):
    def __init__(self, board, w, h, code_class=None, clr_matrix=None, allow=None, inside=None, **kw):
        super().__init__(board, w, h, **kw)
        self.code_class = code_class or {}
        self.clr_matrix = clr_matrix or {}
        self.allow = allow or {}          # class -> bool mask (True = centreline may go here)
        if inside is not None:            # bool mask: inside outline (with edge margin)
            for L in range(2):
                self.cu[L][~inside] = -1
        self._win = None                  # (i0, i1, j0, j1) crop for obstacle maps

    def route_net(self, name, width, neck=None, **kw):
        code = self.code.get(name)
        if code and len(self.pads.get(code, [])) >= 2:
            ps = self.pads[code]
            pad = 22.0
            x0, x1 = min(p["x"] for p in ps) - pad, max(p["x"] for p in ps) + pad
            y0, y1 = min(p["y"] for p in ps) - pad, max(p["y"] for p in ps) + pad
            self._win = (max(int(y0 / RES), 0), min(int(y1 / RES) + 1, self.ny),
                         max(int(x0 / RES), 0), min(int(x1 / RES) + 1, self.nx))
        try:
            return super().route_net(name, width, neck, **kw)
        finally:
            self._win = None

    def dilate(self, m, r_mm):
        r = int(math.ceil(r_mm / RES - 1e-6))
        if r <= 3:
            return super().dilate(m, r_mm)
        return _dil1d(_dil1d(m, r, 1), r, 0)

    def cls(self, code):
        return self.code_class.get(code, "SEC")

    def clr_for(self, a, b):
        return self.clr_matrix.get((a, b), self.clr_matrix.get((b, a), self.clr))

    def _class_codes(self):
        out = {}
        for c, k in self.code_class.items():
            out.setdefault(k, []).append(c)
        return out

    def _blocked(self, code, extra):
        if self._win is not None:
            i0, i1, j0, j1 = self._win
            out = []
            for part in self._blocked_raw(code, extra, (slice(i0, i1), slice(j0, j1))):
                full = np.ones((self.ny, self.nx), bool)
                full[i0:i1, j0:j1] = part
                out.append(full)
            return out
        return self._blocked_raw(code, extra, (slice(None), slice(None)))

    def _blocked_raw(self, code, extra, win):
        mycls = self.cls(code)
        groups = self._class_codes()
        allc = set(self.code_class)
        res = []
        for L in range(2):
            cu = self.cu[L][win]
            m = self.dilate(cu == -1, self.clr + extra)
            sec_codes = None
            for k in set(list(groups) + ["SEC"]):
                if k == "SEC":
                    sel = (cu > 0) & ~np.isin(cu, list(allc)) if allc else (cu > 0)
                else:
                    sel = np.isin(cu, groups[k])
                sel &= (cu != code)
                if sel.any():
                    m |= self.dilate(sel, self.clr_for(mycls, k) + extra)
            if mycls in self.allow:
                m |= ~self.allow[mycls][win]
            res.append(m)
        return res

    def blocked_maps(self, code, hw):
        return self._blocked(code, hw)

    def via_blocked(self, code):
        b = self._blocked(code, self.via_d / 2)
        m = b[0] | b[1]
        own = np.zeros_like(m)
        for p in self.pads.get(code, []):
            for (L, i0, j0, i1, j1) in p["cells"]:
                if p["smd"]:
                    own[i0:i1 + 1, j0:j1 + 1] = True
        return m | self.dilate(own, self.via_d / 2 + 0.05)
