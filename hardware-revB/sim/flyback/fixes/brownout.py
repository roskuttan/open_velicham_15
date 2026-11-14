"""Bus valley vs line voltage at full load (both candidates) -> full-load drop-out voltage (Vmin_op from SPICE)."""
import json, os
import numpy as np
import fe, configs
res = {}
for name, c in (("A", configs.A), ("B", configs.B)):
    rows = []
    for vac in (100, 110, 120, 130, 140, 150, 160, 170):
        try:
            r = fe.steady(c, vac, configs.PIN)
            rows.append((vac, r["vbus_min"], r["vbus_max"]))
        except RuntimeError as e:
            rows.append((vac, None, None))
    res[name] = rows
    print(name, [(v, round(a, 1) if a else None) for v, a, b in rows], flush=True)
json.dump(res, open(os.path.join(fe.OUT, "brownout.json"), "w"), indent=1)
