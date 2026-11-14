#!/usr/bin/env bash
# LED MCPCB rev B: schematic -> ERC -> netlist -> PCB -> DRC (with schematic parity) -> outputs.
set -e
cd "$(dirname "$0")"
KB=/c/Users/angel/AppData/Local/Programs/KiCad/10.0/bin; C=$KB/kicad-cli.exe; PY=$KB/python.exe
(cd scripts && $PY gen_led_sch.py --check)        # also verifies netlist + text overlaps
cd led-mcpcb
$C sch erc --severity-all -o erc.rpt led_mcpcb_revB.kicad_sch >/dev/null; grep "ERC messages" erc.rpt
$C sch export netlist --format kicadsexpr -o led_netlist.net led_mcpcb_revB.kicad_sch >/dev/null
(cd ../scripts && $PY gen_led_pcb.py)
$C pcb drc --schematic-parity --severity-all --format json -o drc.json led_mcpcb_revB.kicad_pcb >/dev/null || true
$PY -c "import json;from collections import Counter;d=json.load(open('drc.json'));print('DRC',dict(Counter((x['severity'],x['type']) for x in d['violations'])),'unconnected',len(d['unconnected_items']),'parity',len(d['schematic_parity']))"
if [ "$1" = "out" ]; then
  rm -rf outputs; mkdir -p outputs/gerbers
  $C pcb export gerbers --layers F.Cu,F.Mask,F.Paste,F.Silkscreen,Edge.Cuts -o outputs/gerbers/ led_mcpcb_revB.kicad_pcb >/dev/null
  $C pcb export drill --format excellon -o outputs/gerbers/ led_mcpcb_revB.kicad_pcb >/dev/null
  $C pcb export pos --format csv --units mm --side front --exclude-dnp -o outputs/pick-and-place.csv led_mcpcb_revB.kicad_pcb >/dev/null
  $C sch export bom --fields 'Reference,Value,Footprint,MPN,Description,${QUANTITY}' --labels 'Designators,Value,Footprint,MPN,Description,Qty' --group-by 'Value,Footprint,MPN' --exclude-dnp -o outputs/bom.csv led_mcpcb_revB.kicad_sch >/dev/null
  $C sch export pdf -o outputs/schematic.pdf led_mcpcb_revB.kicad_sch >/dev/null
  $C pcb export pdf --layers F.Cu,F.Silkscreen,Edge.Cuts --mode-single -o outputs/pcb-top.pdf led_mcpcb_revB.kicad_pcb >/dev/null
  $C pcb export step --subst-models -o outputs/led_mcpcb_revB.step led_mcpcb_revB.kicad_pcb >/dev/null 2>&1 || true
  $C pcb render --side top --quality high -w 1600 -h 1600 -o outputs/render-top.png led_mcpcb_revB.kicad_pcb >/dev/null 2>&1 || true
  $PY -c "
import zipfile,os
z=zipfile.ZipFile('outputs/gerbers-jlcpcb.zip','w',zipfile.ZIP_DEFLATED)
[z.write('outputs/gerbers/'+f,f) for f in os.listdir('outputs/gerbers')]; z.close()"
  echo "outputs written"
fi
