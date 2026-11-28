# SPDX-License-Identifier: GPL-3.0-or-later
"""The Berserker's silver axe head, measured from the shipped frames and applied per pixel.

`art/source/berserker/recolour_axe_head.py` is the tool; `tests/test_berserker_axe.py` is the
coverage test. This module holds the numbers and the small amount of geometry both need.

## Where the head is

The head is one Blender material, `*_steel_dk`, created by
`art/source/berserker/rig_berserker.py` (three instances: the idle/walk carry, the attack cut
and the death drop). `art/pipeline/bake_sprites.py --id-head _steel_dk` renders that material
white and every other surface black into `_tiles_id`, at the same camera and cell as the shipped
sprite, so `R > 128` is the set of pixels where the head is visible (a body part in front
renders black and hides it). Nothing else can be white there: the ground plane is hidden for
that pass, and the beauty pass composites only its shadow.

## What colour

The shipped recolour (7b52f00e) is a per-channel affine map of the pre-recolour bake. It lifted
the flat head core from (131,130,135) to (164,169,179) and kept the shading, so shadowed heads
lift too (pre (56,63,77) -> (119,123,130)). Fitting that map over the 81,421 head pixels of the
341 frames it covered gives, per channel,

    out = 82.114 + 0.63165 * in    (R)
    out = 74.737 + 0.73929 * in    (G)
    out = 58.127 + 0.89350 * in    (B)

with a median residual of 2.9/255 (p90 8.5). At the flat core (131,130,135) it gives
(165,171,179), the gate's target (164,170,179) within 1/255. Applying it to the pre bake
reproduces the shipped look on the frames that were recoloured, which is why the remaining
frames are fixed with the same map rather than a new material bake: a re-bake of the rig leaves
the shadowed head at (67,80,100) where the shipped frames read (119,123,130), and only 5 of 72
baked attack frames land within 8/255 of the target core.

## When to apply it

A frame is recoloured when its head core (the median RGB of the head mask at alpha > 240) is
more than DARK_TOL darker than the map predicts from that frame's own pre-recolour bake. The
threshold sits in a measured gap: the 31 unfinished frames are 25 to 64/255 darker than the
prediction, every finished frame is at most 14/255 off in either direction, and no frame sits
between 15 and 24.
"""
import numpy as np

# 7b52f00e's head recolour, fitted per channel on the shipped frames (see the docstring).
MAP_B = np.array([82.114, 74.737, 58.127], np.float32)        # intercept, 8-bit sRGB
MAP_A = np.array([0.63165, 0.73929, 0.89350], np.float32)     # slope

# How much darker than the map a frame's head core may be before it counts as unfinished.
DARK_TOL = 18.0

# A pixel on the 1 px ring around the head is coloured when it is not strongly warm: the ash
# shaft and the hand are warm, the steel and its anti-aliased edge are neutral or cool.
WARM_GUARD = 18                 # R - B above this stays as it is

# `head_core` uses this alpha floor, the gate's own (7b52f00e's requantization left the shipped
# head interior at 252-253).
CORE_ALPHA = 240


def map_rgb(rgb):
    """The recolour applied to an RGB array (any shape ending in 3)."""
    return np.clip(rgb * MAP_A + MAP_B, 0, 255)


def dilate(m, radius=1):
    """Disk dilation, the same shape gate_axe_rebake.dilate uses."""
    if radius <= 0:
        return m.copy()
    pad = int(radius)
    mp = np.pad(m, pad, mode="constant")
    out = np.zeros_like(m)
    yy, xx = np.mgrid[-pad:pad + 1, -pad:pad + 1]
    keep = (xx * xx + yy * yy) <= radius * radius + 1e-9
    for dy in range(2 * pad + 1):
        for dx in range(2 * pad + 1):
            if keep[dy, dx]:
                out |= mp[dy:dy + m.shape[0], dx:dx + m.shape[1]]
    return out


def head_core(rgb, alpha, mask):
    """Median RGB of the flat head, as gate_axe_rebake.py defines it.

    `rgb` is HxWx3 in 0-255, `alpha` HxW in 0-255, `mask` the visibility mask. Returns
    (core or None, pixel count). Frames where the head is a 1 to 6 px sliver have nothing at
    alpha > 240, so they fall back to every visible head pixel; a frame whose head is fully
    hidden has no mask pixels and returns None.
    """
    sel = mask & (alpha > CORE_ALPHA)
    if sel.sum() < 4:
        sel = mask & (alpha > 0)
    if sel.sum() == 0:
        return None, 0
    return np.median(rgb[sel], axis=0).astype(np.float32), int(sel.sum())


def is_unfinished(pred_core, core):
    """True when the head core is still darker than the map predicts."""
    if core is None:
        return False
    return float((pred_core - core).mean()) > DARK_TOL
