"""Route a subset of nets and dump a zoomed PNG of the router grid (debug aid)."""
import struct
import sys
import zlib

import numpy as np
import pcbnew

import gen_main_pcb as G
import main_board
from placement_main import BOARD_W, BOARD_H
from router import RES
from router2 import Router2


def png(path, rgb):
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[i].astype(np.uint8).tobytes() for i in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def main():
    ic = sys.argv[1]
    nets_to_route = sys.argv[2].split(",")
    out = sys.argv[3]
    board, nets, pin_net = main_board.build()
    code_class = {ni.GetNetCode(): G.net_class(n) for n, ni in nets.items() if G.net_class(n) != "SEC"}
    probe = Router2(board, BOARD_W, BOARD_H)
    inside, allow = G.masks(probe.nx, probe.ny)
    rt = Router2(board, BOARD_W, BOARD_H, code_class=code_class, clr_matrix=G.CLR, allow=allow,
                 inside=inside, clearance=0.15, via_d=0.6, via_drill=0.3, edge=0.35)
    rt.load()
    rt.fan_skip = {("U7", "49"), ("U1", "13"), ("U4", "13"), ("U5", "13")}
    G.near_ic_fanout(board, rt)
    rt.fanout(rt.code["GND"])
    rt.fanout(rt.code["+24V"])
    rt.snapshot_base()
    for n in nets_to_route:
        w, neck = G.WIDTH.get(G.bare(n), (0.25, None))
        print(n, rt.route_net(n, w, neck))
    u = board.FindFootprintByReference(ic)
    c = u.GetPosition()
    cx, cy = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
    i0, j0 = rt.ij(cx - 9, cy - 7)
    i1, j1 = rt.ij(cx + 22, cy + 9)
    a0 = rt.cu[0][i0:i1, j0:j1]
    a1 = rt.cu[1][i0:i1, j0:j1]
    rgb = np.full(a0.shape + (3,), 255, np.uint8)
    rgb[a1 != 0] = (120, 160, 255)
    rgb[a0 != 0] = (230, 80, 60)
    rgb[(a0 != 0) & (a1 != 0)] = (150, 60, 150)
    rgb[(a0 == -1) | (a1 == -1)] = (60, 60, 60)
    # highlight the routed nets
    for k, n in enumerate(nets_to_route):
        code = rt.code[n]
        col = [(0, 160, 0), (255, 160, 0), (0, 170, 200), (200, 0, 200), (120, 90, 0), (0, 0, 0),
               (160, 160, 0), (255, 0, 120)][k % 8]
        rgb[(a0 == code)] = col
        rgb[(a1 == code)] = tuple(int(v * 0.6) for v in col)
    rgb = np.repeat(np.repeat(rgb, 2, axis=0), 2, axis=1)
    png(out, rgb)
    print("saved", out, rgb.shape)


if __name__ == "__main__":
    main()
