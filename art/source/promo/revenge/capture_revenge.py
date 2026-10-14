#!/usr/bin/env python3
"""capture.py with the revenge short's scenes added (scenes_revenge.py). Same arguments as capture.py:
    capture_revenge.py SCENE OUTDIR [--game DIR] [--fps 30] [--frames N] [--still]"""
import os, runpy, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PROMO = os.path.dirname(HERE)
sys.path[:0] = [HERE, PROMO]
import scenes_revenge  # noqa: F401,E402  (registers its scenes in scenes.SCENES before capture.py imports it)
sys.argv[0] = os.path.join(PROMO, "capture.py")
runpy.run_path(os.path.join(PROMO, "capture.py"), run_name="__main__")
