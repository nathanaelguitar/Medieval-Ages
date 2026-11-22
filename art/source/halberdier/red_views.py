#!/usr/bin/env python3
"""Red A-pose views for the red TRELLIS texture pass: the blue views with the royal-blue plume and slashed sleeves turned red (same as
art/source/berserker/red_views.py). python3 art/source/halberdier/red_views.py   # gen/blue_apose_*.png -> gen/red_apose_*.png"""
import os
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
for v in ("front", "back", "left", "right"):
    src = os.path.join(HERE, "gen", f"blue_apose_{v}.png")
    if not os.path.exists(src):
        print("missing", src); continue
    im = Image.open(src).convert("RGB")
    hsv = np.asarray(im.convert("HSV")).astype(np.float32)
    h, s, val = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2]
    band = np.clip(1 - np.maximum(0, np.abs(h - 225) - 30) / 10, 0, 1) * np.clip((s - 0.22) / 0.08, 0, 1)
    nh = (h + band * (360 - 225 + 2)) % 360
    ns = np.clip(s * (1 + 0.25 * band), 0, 1)
    out = np.stack([nh * 255 / 360, ns * 255, val], -1).astype(np.uint8)
    Image.fromarray(out, "HSV").convert("RGB").save(os.path.join(HERE, "gen", f"red_apose_{v}.png"))
    print(v, f"{(band > 0.5).mean() * 100:.1f}% of the frame turned red")
