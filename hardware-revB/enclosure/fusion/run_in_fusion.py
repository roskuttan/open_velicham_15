"""Paste into Fusion's script runner (or run through the Fusion MCP) to rebuild the enclosure."""
import importlib.util

PATH = r"D:/MY FILES/PROJECTS/Smart Home/Home Assistant/open_vettam_15CCT - claude/hardware-revB/enclosure/fusion/ov_enclosure.py"


def run(_context: str):
    spec = importlib.util.spec_from_file_location("ov_enclosure", PATH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.build()
