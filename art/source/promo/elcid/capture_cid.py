#!/usr/bin/env python3
"""../capture.py with the El Cid scenes (scenes_cid.py), Scotland (blue) vs France (red) set before the page loads so
the picker's own keys hold; the scenes then blank the arms. Usage as ../capture.py (Oracle VM, niced)."""
import os, runpy, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PROMO = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, PROMO)
import capture_init
capture_init.INIT += "\nlocalStorage.setItem('pe_civ','sco'); localStorage.setItem('pe_foe','fra'); localStorage.setItem('pe_side','0');\n"
import scenes_cid  # noqa: F401  (registers the scenes)
runpy.run_path(os.path.join(PROMO, "capture.py"), run_name="__main__")
