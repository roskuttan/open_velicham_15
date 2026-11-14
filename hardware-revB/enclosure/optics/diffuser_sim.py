"""Open Vettam 15CCT rev B - diffuser uniformity calculation.

Question: how far must the diffuser sit above the LEDs so that no hot spots or dark spots show?

Model
  * 84 LUXEON 2835 as Lambertian point sources at the real board positions (scripts/led_geom.py).
  * Cavity: white LED board (rho_b), white conical reflector from radius R0 at the board to RA at the
    diffuser (rho_w), diffuser at height h above the LED emitting surface, reflecting a share R_d back.
  * Direct light: exact sum E = h^2 / (pi (h^2 + d^2)^2) per LED on a 0.5 mm grid (this carries the spots).
  * Recycled light (everything that reaches the diffuser after one or more bounces): Monte Carlo ray trace,
    scored as a radial profile and added to the direct map.
  * What the eye sees through the sheet
      opal sheet        = Lambertian transmitter: luminance ~ illuminance on the inner face
      clear frosted     = Gaussian scatter with a half-value angle g (DIN 5036): the eye still looks at each
                          LED through the sheet; luminance ~ sum_i E_i exp(-ln2 (angle_i / g)^2)
  * Metrics inside the aperture (all LEDs = both colours; 42 LEDs = one colour, the worst case)
      spots  = worst Michelson contrast (max-min)/(max+min) inside any 24 mm window (r <= RA - 14)
      circle = worst Michelson contrast around any circle r = const
      centre = centre brightness / mean brightness;  rim = brightness at RA - 1.5 mm / mean brightness
"""
import math
import os
import sys

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
import led_geom as g  # noqa: E402

RNG = np.random.default_rng(7)
STEP = 0.5


def leds():
    out = []
    for k in range(g.N_ARM):
        for j in range(g.N_RING):
            a = g.arm_angle(k, j)
            out.append((g.R[j] * math.cos(a), g.R[j] * math.sin(a), 1.0 if g.is_warm(k) else 0.0))
    return np.array(out)


def grid(ra):
    xs = np.arange(-ra, ra + 1e-9, STEP)
    X, Y = np.meshgrid(xs, xs)
    return xs, X, Y, np.hypot(X, Y)


def direct(P, X, Y, h, view=None, gamma=None):
    """Direct-light map for the LEDs in P (N x 2). view=None: Lambertian sheet (illuminance per unit LED flux).
    view=(vx, vy, vz) toward the eye with gamma (deg): clear frosted sheet seen from that direction."""
    out = np.zeros_like(X)
    for (px, py) in P:
        dx, dy = X - px, Y - py
        d2 = dx * dx + dy * dy
        e = h * h / (math.pi * (h * h + d2) ** 2)
        if view is not None:
            cosang = (dx * view[0] + dy * view[1] + h * view[2]) / np.sqrt(d2 + h * h)
            ang = np.degrees(np.arccos(np.clip(cosang, -1, 1)))
            e = e * np.exp(-math.log(2) * (ang / gamma) ** 2)
        out += e
    return out


def diffuse_weight(view, gamma):
    """Mean scatter weight toward the eye for light that arrives diffusely (the recycled part)."""
    th = np.radians(np.linspace(0.05, 89.95, 450))
    ph = np.linspace(0, 2 * math.pi, 361)
    TH, PH = np.meshgrid(th, ph)
    cosang = np.sin(TH) * np.cos(PH) * view[0] + np.cos(TH) * view[2]
    f = np.exp(-math.log(2) * (np.degrees(np.arccos(np.clip(cosang, -1, 1))) / gamma) ** 2)
    wt = np.cos(TH) * np.sin(TH)
    return float((f * wt).sum() / wt.sum())


def lambert(n):
    u, v = RNG.random(n), RNG.random(n)
    r, ph = np.sqrt(u), 2 * math.pi * v
    return r * np.cos(ph), r * np.sin(ph), np.sqrt(1 - u)


def recycled(P, h, r0, ra, rho_b, rho_w, r_d, n=1_000_000):
    """Radial profile (per mm^2, in units of one LED's flux) of the light reaching the diffuser after at least
    one bounce, plus the direct profile (to cross-check the analytic sum). Diffuse reflection everywhere.
    The side wall is the cone r = r0 + s z, s = (ra - r0) / h."""
    s = (ra - r0) / h
    nbin = int(round(ra))
    edges = np.linspace(0, ra, nbin + 1)
    acc_rec, acc_dir = np.zeros(nbin), np.zeros(nbin)
    idx = RNG.integers(0, len(P), n)
    x, y, z = P[idx, 0].copy(), P[idx, 1].copy(), np.zeros(n)
    dx, dy, dz = lambert(n)
    w = np.ones(n)
    bounced = np.zeros(n, bool)
    for _ in range(60):
        if len(x) < 50:
            break
        rw = r0 + s * z
        A = dx * dx + dy * dy - s * s * dz * dz
        B = x * dx + y * dy - s * rw * dz
        C = x * x + y * y - rw * rw
        disc = np.maximum(B * B - A * C, 0.0)
        sq = np.sqrt(disc)
        with np.errstate(divide="ignore", invalid="ignore"):
            t1, t2 = (-B - sq) / A, (-B + sq) / A
            lin = np.where(np.abs(B) > 1e-12, -C / (2 * B), np.inf)
        t1 = np.where(t1 > 1e-7, t1, np.inf)
        t2 = np.where(t2 > 1e-7, t2, np.inf)
        tw = np.where(np.abs(A) > 1e-9, np.minimum(t1, t2), np.where(lin > 1e-7, lin, np.inf))
        tw = np.where(np.isfinite(tw), tw, np.inf)
        with np.errstate(divide="ignore", invalid="ignore"):
            tp = np.where(dz > 1e-9, (h - z) / dz, np.where(dz < -1e-9, -z / dz, np.inf))
        wall = tw < tp
        t = np.minimum(tw, tp)
        x, y, z = x + dx * t, y + dy * t, z + dz * t
        top = (~wall) & (dz > 0)
        bot = (~wall) & (dz <= 0)
        rr = np.hypot(x[top], y[top])
        k = np.minimum((rr / ra * nbin).astype(int), nbin - 1)
        bt = bounced[top]
        np.add.at(acc_rec, k[bt], w[top][bt])
        np.add.at(acc_dir, k[~bt], w[top][~bt])
        w = np.where(top, w * r_d, np.where(bot, w * rho_b, w * rho_w))
        bounced[:] = True
        nx, ny, nz = lambert(len(x))
        ddx, ddy, ddz = nx, ny, nz.copy()
        ddz[top] = -nz[top]
        if wall.any():
            xw, yw = x[wall], y[wall]
            r_ = np.hypot(xw, yw)
            ex, ey = xw / r_, yw / r_
            q = 1.0 / math.sqrt(1 + s * s)
            a_, b_, c_ = nx[wall], ny[wall], nz[wall]       # c_ along the inward normal
            # normal n = (-e_r + s z^) q, tangent e_phi = (-ey, ex, 0), third w = (s e_r + z^) q
            ddx[wall] = c_ * (-ex * q) + a_ * (-ey) + b_ * (s * ex * q)
            ddy[wall] = c_ * (-ey * q) + a_ * (ex) + b_ * (s * ey * q)
            ddz[wall] = c_ * (s * q) + b_ * q
            zc = np.clip(z[wall], 1e-6, h - 1e-6)
            rc_ = (r0 + s * zc) * (1 - 1e-6)
            x[wall], y[wall], z[wall] = ex * rc_, ey * rc_, zc
        z[top], z[bot] = h, 0.0
        dx, dy, dz = ddx, ddy, ddz
        keep = w > 2e-3
        x, y, z, dx, dy, dz, w, bounced = (v[keep] for v in (x, y, z, dx, dy, dz, w, bounced))
    area = math.pi * (edges[1:] ** 2 - edges[:-1] ** 2)
    rc = 0.5 * (edges[1:] + edges[:-1])
    scale = len(P) / n
    return rc, acc_rec / area * scale, acc_dir / area * scale


def metrics(L, Rg, ra, win=24.0):
    """spots (2D local Michelson, 24 mm window), circle ripple, centre/mean, rim/mean, uniformity map."""
    inside = Rg <= ra
    mean = np.nanmean(L[inside])
    rad = int(round(win / 2 / STEP))
    yy, xx = np.mgrid[-rad:rad + 1, -rad:rad + 1]
    fp = (xx * xx + yy * yy) <= rad * rad
    Lf = np.where(inside, L, np.nan)
    mx = ndimage.maximum_filter(np.where(inside, L, -np.inf), footprint=fp, mode="constant", cval=-np.inf)
    mn = ndimage.minimum_filter(np.where(inside, L, np.inf), footprint=fp, mode="constant", cval=np.inf)
    loc = (mx - mn) / (mx + mn)
    core = Rg <= ra - win / 2 - 2
    spots = float(loc[core].max())
    circ = 0.0
    for r in np.arange(3.0, ra - 2.0, 1.0):
        v = L[np.abs(Rg - r) <= 0.5]
        circ = max(circ, (v.max() - v.min()) / (v.max() + v.min()))
    centre = float(L[Rg <= 2.0].mean() / mean)
    rim = float(L[np.abs(Rg - (ra - 1.5)) <= 0.5].mean() / mean)
    return dict(spots=spots, circle=circ, centre=centre, rim=rim, mean=mean, map=Lf)


CACHE = {}


def luminance(P, nled_all, Pall, h, r0, ra, dif, view_deg=0.0, rho_b=0.85, rho_w=0.85, n_mc=1_000_000):
    """Luminance-proportional map for LED set P. The recycled pedestal is computed once for all LEDs and
    scaled by the share of LEDs that are lit (it is smooth and depends only on the ring radii)."""
    xs, X, Y, Rg = grid(ra)
    key = (h, r0, ra, dif["R"], rho_b, rho_w)
    if key not in CACHE:
        CACHE[key] = recycled(Pall, h, r0, ra, rho_b, rho_w, dif["R"], n=n_mc)
    rc, rec, dirp = CACHE[key]
    rec_map = np.interp(Rg, rc, rec) * len(P) / nled_all
    if dif["kind"] == "lambert":
        L = direct(P, X, Y, h) + rec_map
    else:
        v = (math.sin(math.radians(view_deg)), 0.0, math.cos(math.radians(view_deg)))
        L = direct(P, X, Y, h, view=v, gamma=dif["gamma"]) + rec_map * diffuse_weight(v, dif["gamma"])
    return xs, L, Rg


DIFFUSERS = {
    "opal": dict(label="opal / milk-white acrylic (Lambertian, T ~55 %)", kind="lambert", R=0.40),
    "g45": dict(label="light opal / heavy frost (half-value angle 45 deg)", kind="gauss", R=0.20, gamma=45.0),
    "g25": dict(label="clear satin frost both sides, 25 deg (Satinice 0D010 DF)", kind="gauss", R=0.10, gamma=25.0),
    "g10": dict(label="clear, one side sand-blasted (about 10 deg)", kind="gauss", R=0.08, gamma=10.0),
}
GAPS = (6, 8, 10, 12, 14, 16, 18, 20, 22, 25, 30)
R0, RA = 52.2, 61.0


def sweep():
    A = leds()
    Pall = A[:, :2]
    sets = {"both": Pall, "one colour": A[A[:, 2] == 1][:, :2]}
    res = {}
    for dk, dif in DIFFUSERS.items():
        views = (0.0,) if dif["kind"] == "lambert" else (0.0, 45.0)
        for h in GAPS:
            for sk, P in sets.items():
                worst = None
                for v in views:
                    xs, L, Rg = luminance(P, len(Pall), Pall, h, R0, RA, dif, view_deg=v)
                    m = metrics(L, Rg, RA)
                    if worst is None or m["spots"] > worst["spots"]:
                        worst = m
                res[(dk, h, sk)] = worst
    return res


if __name__ == "__main__":
    import pickle
    res = sweep()
    print("reflector cone r %.1f -> %.1f mm, board/wall reflectance 0.85" % (R0, RA))
    print("spots = worst local contrast in a 24 mm window, percent; centre and rim relative to the mean")
    for dk, dif in DIFFUSERS.items():
        print("\n== " + dif["label"])
        print("  gap | both: spots circle centre  rim | one colour: spots circle centre  rim")
        for h in GAPS:
            a, b = res[(dk, h, "both")], res[(dk, h, "one colour")]
            print("  %3d |      %5.1f  %5.1f   %4.2f %4.2f |            %5.1f  %5.1f   %4.2f %4.2f" % (
                h, 100 * a["spots"], 100 * a["circle"], a["centre"], a["rim"],
                100 * b["spots"], 100 * b["circle"], b["centre"], b["rim"]))
    slim = {k: {kk: vv for kk, vv in v.items() if kk != "map"} for k, v in res.items()}
    pickle.dump(slim, open(os.path.join(HERE, "sweep.pkl"), "wb"))
