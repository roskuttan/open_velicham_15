"""Safety check: every primary (mains) design net must carry its PRI_* net class on the routed board,
whatever KiCad named it, so the creepage / clearance DRC rules really apply. Exit 1 on any miss."""
import os
import sys

import pcbnew

import design_main as dm
import main_board

pcb = os.path.join(main_board.ROOT, main_board.PROJ + ".kicad_pcb")
b = pcbnew.LoadBoard(pcb)
dmap = main_board.design_to_kicad()
bad, n = 0, 0
for dn, cls in sorted(dm.NET_CLASS.items()):
    kn = dmap.get(dn)
    if kn is None:
        print("  %-10s not on the board" % dn)
        bad += 1
        continue
    net = b.FindNet(kn)
    got = net.GetNetClassName() if net else None
    ok = got is not None and cls in got.split(",")
    n += 1
    if not ok:
        bad += 1
    print("  %-10s %-22s %-10s %s" % (dn, kn[:22], got, "ok" if ok else "MISSING " + cls))
for dn in dm.nets():
    if dm.is_primary(dn) and dn not in dm.NET_CLASS:
        print("  primary net without a class:", dn)
        bad += 1
# reverse: a secondary (SELV) net must never carry a mains class, or the isolation rules hit it
rev = {k: d for d, k in dmap.items()}
for net in b.GetNetsByNetcode().values():
    kn, got = net.GetNetname(), net.GetNetClassName()
    pri = [c for c in got.split(",") if c.startswith("PRI_") or c == "YMID"]
    if not pri or kn.startswith("unconnected-("):
        continue
    dn = rev.get(kn)
    if dn is None or dm.NET_CLASS.get(dn) not in pri:
        print("  %-24s carries %s but is design net %s" % (kn, got, dn))
        bad += 1
print("net classes: %d checked, %s" % (n, "all present" if not bad else "%d problems" % bad))
sys.exit(1 if bad else 0)
