#!/usr/bin/env python3
"""capture.py (landscape, from the App Store capture tooling) with the Castle Age trailer scenes registered. Same flags."""
import os, runpy, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import scenes_ca  # noqa: F401
runpy.run_path(os.path.join(HERE, "capture.py"), run_name="__main__")
