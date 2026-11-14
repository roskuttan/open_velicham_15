"""Placement preview for the main board: build the board from the netlist (no routing), report
courtyard overlaps / parts outside the outline / zone violations, and plot fab + courtyard + pads.
usage: python preview_place.py out.png"""
import math
import os
import sys

import pcbnew

import main_board
from placement_main import BOARD_W, BOARD_H, CORNER_R, PLACE

OUT = sys.argv[1] if len(sys.argv) > 1 else "place.png"


def outside(fp):
    """Courtyard corners outside the outline (0.5 mm margin)."""
    cy = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
    if not cy.OutlineCount():
        return False
    bb = cy.BBox()
    pts = [(bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()), (bb.GetLeft(), bb.GetBottom()),
           (bb.GetRight(), bb.GetBottom())]
    for x, y in pts:
        if not main_board.inside_outline(pcbnew.ToMM(x), pcbnew.ToMM(y), 0.5):
            return True
    return False


def main():
    b, _, _ = main_board.build()
    ok = {"U7"}
    ov = main_board.courtyard_overlaps(b)
    print("courtyard overlaps:", [o for o in ov if not (set(o) & ok)])
    print("outside outline:", [fp.GetReference() for fp in b.GetFootprints() if outside(fp)])
    print("zone violations:", main_board.zone_violations(b))
    tmp = os.path.join(os.path.dirname(os.path.abspath(OUT)), "_preview.kicad_pcb")
    b.Save(tmp)
    pdf = tmp.replace(".kicad_pcb", ".pdf")
    cli = r"C:\Users\angel\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe"
    import subprocess
    subprocess.run([cli, "pcb", "export", "pdf", "--layers", "F.Fab,F.CrtYd,F.Cu,Edge.Cuts,Cmts.User",
                    "--mode-single", "-o", pdf, tmp], capture_output=True)
    import pymupdf
    doc = pymupdf.open(pdf)
    page = doc[0]
    r = pymupdf.Rect()
    for d in page.get_drawings():
        if d["rect"].width < page.rect.width * 0.9:
            r |= d["rect"]
    page.get_pixmap(dpi=220, clip=(r + (-6, -6, 6, 6)) & page.rect).save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
