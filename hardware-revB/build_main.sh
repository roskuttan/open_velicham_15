#!/usr/bin/env bash
# Main board rev B: library -> schematic -> ERC -> netlist -> place/route/pour -> silkscreen -> DRC (+creepage) -> outputs.
# Routing takes ~20-40 min. After routing once, use "post" or "out" to redo silkscreen/DRC/outputs without re-routing.
set -e
cd "$(dirname "$0")"
KB=/c/Users/angel/AppData/Local/Programs/KiCad/10.0/bin; C=$KB/kicad-cli.exe; PY=$KB/python.exe
(cd scripts && $PY make_3d.py >/dev/null && $PY make_lib.py >/dev/null && $PY gen_main_sch.py --check)   # verifies netlist + text overlaps
cd main-board
$C sch erc --severity-all -o erc.rpt open_vettam_main_revB.kicad_sch >/dev/null; grep "ERC messages" erc.rpt
$C sch export netlist --format kicadsexpr -o main_netlist.net open_vettam_main_revB.kicad_sch >/dev/null
# modes: (none)/route = full place+route ; noroute = schematic only ; post = silkscreen+DRC ; out = post+DRC+outputs
if [ -z "$1" ] || [ "$1" = "route" ]; then (cd ../scripts && $PY -u gen_main_pcb.py 2>&1 | grep -E "fails|FAIL|time|stitching"); fi
# board.Save() rewrites the project file with defaults: restore net classes / rules before post + DRC
(cd ../scripts && $PY gen_main_sch.py >/dev/null)
if [ "$1" != "noroute" ]; then (cd ../scripts && $PY post_main.py); fi
DRC() { $C pcb drc --schematic-parity --severity-all --refill-zones --save-board --format json -o drc.json open_vettam_main_revB.kicad_pcb >/dev/null || true; }
DRC
# left-over ends of pre-routed escapes: trim them as a text edit (no pcbnew deletions), then check again
UNC() { $PY -c "import json;print(len(json.load(open('drc.json'))['unconnected_items']))"; }
if grep -q '"track_dangling"' drc.json; then
  u0=$(UNC); cp open_vettam_main_revB.kicad_pcb pretrim.kicad_pcb
  $PY ../scripts/fix_dangling.py open_vettam_main_revB.kicad_pcb drc.json; DRC
  if [ "$(UNC)" -gt "$u0" ]; then echo "fix_dangling opened a connection: restoring untrimmed board"; cp pretrim.kicad_pcb open_vettam_main_revB.kicad_pcb; DRC; fi
  rm -f pretrim.kicad_pcb
fi
$PY -c "import json;from collections import Counter;d=json.load(open('drc.json'));print('DRC',dict(Counter((x['severity'],x['type']) for x in d['violations'])),'unconnected',len(d['unconnected_items']),'parity',len(d['schematic_parity']))"
if [ "$1" = "out" ]; then
  rm -rf outputs; mkdir -p outputs/gerbers
  $C pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts -o outputs/gerbers/ open_vettam_main_revB.kicad_pcb >/dev/null
  $C pcb export drill --format excellon --excellon-separate-th -o outputs/gerbers/ open_vettam_main_revB.kicad_pcb >/dev/null
  $C pcb export pos --format csv --units mm --side both --exclude-dnp -o outputs/pick-and-place.csv open_vettam_main_revB.kicad_pcb >/dev/null
  $C sch export bom --fields 'Reference,Value,Footprint,MPN,Description,${QUANTITY},${DNP}' --labels 'Designators,Value,Footprint,MPN,Description,Qty,DNP' --group-by 'Value,Footprint,MPN,${DNP}' -o outputs/bom.csv open_vettam_main_revB.kicad_sch >/dev/null
  $C sch export pdf -o outputs/schematic.pdf open_vettam_main_revB.kicad_sch >/dev/null
  $C pcb export pdf --layers F.Cu,F.Silkscreen,Edge.Cuts --mode-single -o outputs/pcb-top.pdf open_vettam_main_revB.kicad_pcb >/dev/null
  $C pcb export pdf --layers B.Cu,B.Silkscreen,Edge.Cuts --mode-single --mirror -o outputs/pcb-bottom.pdf open_vettam_main_revB.kicad_pcb >/dev/null
  $C pcb export step --subst-models -o outputs/open_vettam_main_revB.step open_vettam_main_revB.kicad_pcb >/dev/null 2>&1 || true
  $C pcb render --side top --quality high -w 1800 -h 1400 -o outputs/render-top.png open_vettam_main_revB.kicad_pcb >/dev/null 2>&1 || true
  $C pcb render --side bottom --quality high -w 1800 -h 1400 -o outputs/render-bottom.png open_vettam_main_revB.kicad_pcb >/dev/null 2>&1 || true
  $PY -c "
import zipfile,os
z=zipfile.ZipFile('outputs/gerbers-jlcpcb.zip','w',zipfile.ZIP_DEFLATED)
[z.write('outputs/gerbers/'+f,f) for f in os.listdir('outputs/gerbers')]; z.close()"
  echo "outputs written"
fi
