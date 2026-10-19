#!/usr/bin/env python3
"""Red crew A-pose views for TRELLIS (the red texture pass, from which make_team_masks.py derives the tunic mask): the blue views
with the royal-blue tunic turned red. Only saturated blue pixels move (hue 190-260 deg, saturation > 0.22); the hue is rotated to
red and the saturation lifted a little (the baked red cloth of the other units is a strong scarlet), value unchanged, feathered at
the band's edges so the cloth's anti-aliased rim follows.
    python3 art/source/siege/red_views.py      # gen/crew_blue_apose_*.png -> gen/crew_red_apose_*.png
"""
import os
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
for v in ("front", "back", "left", "right"):
    im = Image.open(os.path.join(HERE, "gen", f"crew_blue_apose_{v}.png")).convert("RGB")
    hsv = np.asarray(im.convert("HSV")).astype(np.float32)
    h, s, val = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2]
    band = np.clip(1 - np.maximum(0, np.abs(h - 225) - 30) / 10, 0, 1) * np.clip((s - 0.22) / 0.08, 0, 1)
    nh = (h + band * (360 - 225 + 2 - 0)) % 360          # 225 deg (royal blue) -> ~2 deg (scarlet)
    ns = np.clip(s * (1 + 0.25 * band), 0, 1)
    out = np.stack([nh * 255 / 360, ns * 255, val], -1).astype(np.uint8)
    Image.fromarray(out, "HSV").convert("RGB").save(os.path.join(HERE, "gen", f"crew_red_apose_{v}.png"))
    print(v, f"{(band > 0.5).mean() * 100:.1f}% of the frame turned red")
