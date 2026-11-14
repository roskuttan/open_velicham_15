"""Debug: why can't a net escape a TPS922053 pin? Prints the blocked map around the IC."""
import sys
import numpy as np
import pcbnew
import main_board
import gen_main_pcb as G
from placement_main import BOARD_W, BOARD_H
from router import RES
from router2 import Router2

net = sys.argv[1] if len(sys.argv) > 1 else "/UVP_WW"
ic = sys.argv[2] if len(sys.argv) > 2 else "U4"
board, nets, pin_net = main_board.build()
code_class = {ni.GetNetCode(): G.net_class(n) for n, ni in nets.items() if G.net_class(n) != "SEC"}
probe = Router2(board, BOARD_W, BOARD_H)
inside, allow = G.masks(probe.nx, probe.ny)
rt = Router2(board, BOARD_W, BOARD_H, code_class=code_class, clr_matrix=G.CLR, allow=allow,
             inside=inside, clearance=0.2, via_d=0.6, via_drill=0.3, edge=0.35)
rt.load()
rt.fan_skip = {("U7", "49"), ("U1", "13"), ("U4", "13"), ("U5", "13")}
G.near_ic_fanout(board, rt)
code = rt.code[net]
w, neck = G.WIDTH.get(G.bare(net), (0.25, None))
bl = rt.blocked_maps(code, w / 2)
u = board.FindFootprintByReference(ic)
c = u.GetPosition()
cx, cy = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
pin = [p for p in u.Pads() if p.GetNetname() == net][0]
py = pcbnew.ToMM(pin.GetPosition().y)
i0, j0 = rt.ij(cx - 3.0, py - 0.6)
print("cell", RES, "mm; window from", cx - 3, cy - 2.5, "net", net, "code", code)
for L in range(2):
    print("layer", L)
    for i in range(i0, i0 + 25):
        row = ""
        for j in range(j0, j0 + 120):
            v = rt.cu[L][i, j]
            if v == code:
                ch = "o"
            elif v == -1:
                ch = "X"
            elif v != 0:
                ch = "#"
            elif bl[L][i, j]:
                ch = "."
            else:
                ch = " "
            row += ch
        print(row)
print(rt.route_net(net, w, neck))
print("pads", [(p["ref"], p["num"], p["x"], p["y"]) for p in rt.pads[code]])
