#!/usr/bin/env python3
"""Red views for the red TRELLIS texture passes of the Cavalier and the Gendarme (rider A-pose views and horse views): the blue
views with the royal-blue team cloth / plume turned scarlet (same recipe as art/source/mounted/red_views.py: hue 190-260 deg and
saturation > 0.22 only, value unchanged), written as *_red_* beside each *_blue_* view.
    python3 art/source/cavalier/red_views.py    # {cavalier,gendarme}/gen/{rider,horse}_blue_* -> *_red_*"""
import glob, os
import numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
if len(sys.argv) > 1:   # a directory of views (a re-do in its own gen dir)
    files = sorted(glob.glob(os.path.join(sys.argv[1], "*_blue_*.png")))
else:
    files = [f for f in sorted(glob.glob(os.path.join(ROOT, "*", "gen", "*_blue_*.png"))) if os.path.basename(os.path.dirname(os.path.dirname(f))) in ("cavalier", "gendarme")]
for src in files:
    im = Image.open(src).convert("RGB")
    hsv = np.asarray(im.convert("HSV")).astype(np.float32)
    h, s, val = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2]
    band = np.clip(1 - np.maximum(0, np.abs(h - 225) - 30) / 10, 0, 1) * np.clip((s - 0.22) / 0.08, 0, 1)
    nh = (h + band * (360 - 225 + 2)) % 360
    ns = np.clip(s * (1 + 0.25 * band), 0, 1)
    out = np.stack([nh * 255 / 360, ns * 255, val], -1).astype(np.uint8)
    dst = src.replace("_blue_", "_red_")
    Image.fromarray(out, "HSV").convert("RGB").save(dst)
    print(os.path.basename(dst), f"{(band > 0.5).mean() * 100:.1f}% turned red")
