#!/usr/bin/env python3
"""../capture.py with this short's scenes (scenes_bannockburn.py) added. Usage as capture.py."""
import os, runpy, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PROMO = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, PROMO)
import scenes_bannockburn  # noqa: F401  (registers the scenes)
runpy.run_path(os.path.join(PROMO, "capture.py"), run_name="__main__")
