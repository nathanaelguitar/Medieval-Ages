#!/usr/bin/env python3
"""../capture.py with this Short's scenes (scenes_spr.py) and the civs set before the page loads (the picker's own keys:
Scotland vs the Franceis, as ../longbow_epic/capture_lbe.py). Usage as capture.py."""
import os, runpy, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PROMO = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, PROMO)
import capture_init
capture_init.INIT += "\nlocalStorage.setItem('pe_civ','sco'); localStorage.setItem('pe_foe','fra'); localStorage.setItem('pe_side','0');\n"
import scenes_spr  # noqa: F401  (registers the scenes)
runpy.run_path(os.path.join(PROMO, "capture.py"), run_name="__main__")
