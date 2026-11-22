#!/usr/bin/env python3
"""Turn a Codex-generated banner (white backdrop) into a game herald: backdrop flood-filled to transparent from the borders, resized to 163x256 (the other heralds' size).
    make_herald.py in.png out.png        needs Pillow, numpy, scipy"""
import sys, numpy as np
from PIL import Image
from scipy import ndimage as ndi
src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB"); a = np.asarray(im).astype(np.int16)
near_white = (a.min(axis=2) > 236)
lab, n = ndi.label(near_white)
edge = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1]); edge.discard(0)
bg = np.isin(lab, list(edge))
bg = ndi.binary_dilation(bg, iterations=1) & (a.min(axis=2) > 200)       # eat the anti-aliased fringe
alpha = np.where(bg, 0, 255).astype(np.uint8)
alpha = ndi.gaussian_filter(alpha.astype(np.float32), 1.0).clip(0, 255).astype(np.uint8)
rgba = np.dstack([a.astype(np.uint8), alpha]); out = Image.fromarray(rgba, "RGBA")
out = out.resize((163, 256), Image.LANCZOS)                              # premultiplied-safe enough: backdrop colour under alpha 0 is white, fringe is light
out.save(dst, optimize=True); print(dst, out.size)
