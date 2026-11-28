#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Berserker's silver axe head, on every frame where the head is visible (no browser).

    python3 tests/test_berserker_axe.py

7b52f00e recoloured the head in most of the 368 frames, 9dd832ad copied a neighbour's silver head
onto 6 more, and 31 kept the dark steel or only got part of it. This test guards the finished
state without re-deriving it: the head geometry comes from the rig's material-ID pass (one tile
per frame, the head material white, everything else black), recorded in
`tests/data/berserker_axe_head_masks.npz` together with the silver core the shipped recolour's
per-channel map predicts from each frame's pre-recolour bake and the head core of the 9dd832ad
frames (`art/pipeline/axe_head_colour.py`). The pre-fix cores are what make the count of
recoloured frames a measured number instead of a hand list.

 a. the fixture has one mask for every shipped blue frame, and every berserker sprite has one;
 b. every frame with a visible head reads silver: `head_core` (the median RGB of the head mask at
    alpha > 240, the gate's definition) is not more than 18/255 darker than the recorded
    prediction. The threshold is measured: the 31 unfinished frames sat 25 to 64/255 darker,
    every finished frame is at most 14/255 off in either direction, nothing sits in between;
 c. coverage is counted: 365 of the 368 frames have a visible head (death_d3_4, death_d3_7 and
    death_d3_8 have none) and all 365 must pass, so reverting any frame to the dark head fails
    here by name. Of those, the 31 frames whose 9dd832ad core was still dark are counted
    separately; fewer than 31 would mean a recoloured frame regressed. The median core over all
    visible frames must stay within 4/255 of the gate's target (164,170,179); it measured
    (163,169,178).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "art" / "pipeline"))
import axe_head_colour as C  # noqa: E402

FIXTURE = ROOT / "tests" / "data" / "berserker_axe_head_masks.npz"
SPRITES = ROOT / "ios" / "WebGame" / "sprites"
VISIBLE = 365                    # frames with at least one visible head pixel
RECOLOURED = 31                  # of those, frames 9dd832ad had not made silver
TARGET = np.array([164, 170, 179], np.float32)
TARGET_TOL = 4.0


def load_fixture(path):
    z = np.load(path, allow_pickle=False)
    names = [str(n) for n in z["names"]]
    masks, pred, old = {}, {}, {}
    for i, n in enumerate(names):
        h, w = int(z["sizes"][i, 0]), int(z["sizes"][i, 1])
        nb = (h * w + 7) // 8
        masks[n] = np.unpackbits(z["bits"][z["offs"][i]:z["offs"][i] + nb])[:h * w].astype(bool).reshape(h, w)
        pred[n] = z["pred"][i]
        old[n] = z["old"][i]
    return masks, pred, old


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sprites", default=str(SPRITES))
    ap.add_argument("--fixture", default=str(FIXTURE))
    a = ap.parse_args()
    masks, pred, old = load_fixture(a.fixture)
    sprites = Path(a.sprites)
    on_disk = sorted(p.name for p in sprites.glob("berserker_blue_*.png"))
    fails = []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    check(len(masks) == 368, "the fixture has 368 head masks")
    check(len(on_disk) == 368, f"the sprite dir has 368 berserker blue frames ({len(on_disk)})")
    missing = [n for n in on_disk if n not in masks] + [n for n in masks if n not in on_disk]
    check(not missing, f"every sprite has a head mask and the reverse ({missing[:4]})")
    if missing:
        print(f"== {len(fails)} check(s) failed")
        return 1
    needed = [n for n in on_disk if masks[n].any() and C.is_unfinished(pred[n], old[n])]
    check(len(needed) >= RECOLOURED, f"{len(needed)} frames needed the recolour at 9dd832ad "
                                     f"(floor {RECOLOURED})")

    visible, covered, silent, dark, cores = 0, 0, [], [], []
    for n in on_disk:
        im = Image.open(sprites / n)
        rgba = np.asarray(im.convert("RGBA"))
        mask = masks[n]
        if mask.shape != rgba.shape[:2]:
            fails.append(f"{n}: mask {mask.shape} vs sprite {rgba.shape[:2]}")
            continue
        core, npx = C.head_core(rgba[..., :3].astype(np.float32), rgba[..., 3].astype(np.float32), mask)
        if not mask.any():
            silent.append(n)
            continue
        visible += 1
        if core is None:
            fails.append(f"{n}: {int(mask.sum())} head px but no opaque head pixel to measure")
            continue
        cores.append(core)
        p = pred[n]
        if not p.any():
            fails.append(f"{n}: visible head but no recorded silver core")
            continue
        delta = float((p - core).mean())
        if delta > C.DARK_TOL:
            dark.append((n, delta, tuple(int(round(float(x))) for x in core)))
        else:
            covered += 1

    for n, delta, core in dark:
        print(f"FAIL {n}: head core {core} is {delta:.1f}/255 darker than the silver it should be")
        fails.append(f"{n}: dark head")
    med = np.median(np.array(cores), axis=0) if cores else TARGET
    off = float(np.abs(med - TARGET).max())
    check(not dark, f"{visible} frames with a visible head, none darker than {C.DARK_TOL:.0f}/255 from silver")
    check(visible == VISIBLE, f"{VISIBLE} frames have a visible head ({visible})")
    check(covered >= VISIBLE, f"coverage {covered} of {len(on_disk)} frames read silver (floor {VISIBLE})")
    dark_names = {n for n, _, _ in dark}
    check(not (dark_names & set(needed)), f"all {len(needed)} frames that needed the recolour now read silver")
    check(off <= TARGET_TOL, f"median head core ({med[0]:.0f},{med[1]:.0f},{med[2]:.0f}) within "
                             f"{TARGET_TOL:.0f}/255 of the gate target (164,170,179), off by {off:.1f}")
    print(f"== {len(silent)} frames with no visible head, left alone: {' '.join(s.split('_blue_')[1][:-4] for s in silent)}")
    print(f"== {len(fails)} failure(s)")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
