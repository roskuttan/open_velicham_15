"""Valley-fill bus waveforms (B) at 180 / 230 VAC full load for the flyback PWL runs."""
import numpy as np, json, os
import fe, configs
for vac in (180, 230):
    r = fe.steady(configs.B, vac, configs.PIN, tag="Bfinal_%d" % vac, tstop=0.44, twin=0.08)
    print(vac, "bus %.1f-%.1f V" % (r["vbus_min"], r["vbus_max"]))
