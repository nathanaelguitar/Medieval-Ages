#!/usr/bin/env python3
"""Red A-pose views for the riders' red TRELLIS texture pass (from which make_team_masks.py derives the cloth mask): the
blue views with the royal-blue tabard / surcoat turned red, as art/source/siege/red_views.py does for the siege crew. Only
saturated blue pixels move (hue 190-260 deg, saturation > 0.22); the hue is rotated to scarlet and the saturation lifted a
little, value unchanged, feathered at the band's edges. The Longbowman's gold lions and everything neutral stay put.
    python3 art/source/mounted/red_views.py      # gen/<rider>_blue_apose_*.png -> gen/<rider>_red_apose_*.png
"""
import os
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
for r in ("xb", "lb", "jn"):
    for v in ("front", "back", "left", "right"):
        src = os.path.join(HERE, "gen", f"{r}_blue_apose_{v}.png")
        if not os.path.exists(src):
            print("missing", src); continue
        im = Image.open(src).convert("RGB")
        hsv = np.asarray(im.convert("HSV")).astype(np.float32)
        h, s, val = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2]
        band = np.clip(1 - np.maximum(0, np.abs(h - 225) - 30) / 10, 0, 1) * np.clip((s - 0.22) / 0.08, 0, 1)
        nh = (h + band * (360 - 225 + 2)) % 360          # 225 deg (royal blue) -> ~2 deg (scarlet)
        ns = np.clip(s * (1 + 0.25 * band), 0, 1)
        out = np.stack([nh * 255 / 360, ns * 255, val], -1).astype(np.uint8)
        Image.fromarray(out, "HSV").convert("RGB").save(os.path.join(HERE, "gen", f"{r}_red_apose_{v}.png"))
        print(r, v, f"{(band > 0.5).mean() * 100:.1f}% of the frame turned red")
