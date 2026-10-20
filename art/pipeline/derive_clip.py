#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Derive a clip JSON from another one without re-tracking (system python, numpy only).

Used for clips that have no Veo video: the villagers' hammering (from the chop clip: the stance is
held at one phase, the arms are hand-keyed) and the optional carry walk (the walk with the left
arm raised to hold a bundle).

    python3 art/pipeline/derive_clip.py --base art/out/villager_male_v1/motion/chop_clip.json \\
        --out art/out/villager_male_v1/motion/build_clip.json --cycle 0.6 --loop --impact-phase 0.5 \\
        --hold-phase 0.0 --curve "upperarm_R=0:105,0.5:70,1:105" --curve "elbow_R=0:70,0.5:20,1:70" \\
        --curve "upperarm_L=0:15,1:15" --curve "elbow_L=0:15,1:15" --set retarget.foot_lock=false

``--hold-phase p`` freezes every base curve at phase p (a static stance); without it the base
curves are kept. ``--curve name=phase:value,...`` replaces or adds a curve (smoothstep between
keys, as video_to_clip's phase curves). ``--scale name=k`` multiplies a base curve's swing about its
mean (the walk's relative arms subtract the mean anyway, so it is an exact amplitude change).
``--set a.b=json`` edits any field (retarget options).
``--hand-pitch S=phase:deg,...`` keys the hand's own pitch in the side plane (upperarm_S + elbow_S +
wrist_S; 90 = levelled forward, 0 = straight down) and solves wrist_S from the arm curves, so a prop held
in a tracked arm (the crossbow on a video-driven right arm) keeps the keyed attitude however the arm moves.
``--add name=phase:deg,...`` adds a keyed offset to a base curve (the Longbowman's aim raised over the archer's
tracked draw: both arms' absolute angles + the same offset turn the whole draw upward about the shoulders).
``--bridge name=p0:p1`` replaces a curve's samples strictly between phases p0 and p1 with a smoothstep from
its value at p0 to its value at p1 (a tracking glitch, or a hand that lets go of a prop in the video).
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from video_to_clip import eval_phase_curve, parse_phase_curve  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cycle", type=float)
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--no-loop", action="store_true")
    ap.add_argument("--impact-phase", type=float)
    ap.add_argument("--hold-phase", type=float)
    ap.add_argument("--curve", action="append", default=[])
    ap.add_argument("--scale", action="append", default=[], help="name=k: swing about the mean x k")
    ap.add_argument("--add", action="append", default=[],
                    help="name=phase:deg,...: added to the base curve (smoothstep between keys), e.g. aim both arms up")
    ap.add_argument("--set", action="append", default=[], help="dotted.key=json value")
    ap.add_argument("--bridge", action="append", default=[], help="name=p0:p1: smoothstep over a phase range")
    ap.add_argument("--hand-pitch", action="append", default=[],
                    help="S=phase:deg,...: hand pitch (upperarm+elbow+wrist) keyed, wrist_S solved")
    a = ap.parse_args()
    with open(a.base) as fh:
        clip = json.load(fh)
    S = clip["samples"]
    phs = np.arange(S) / S
    curves = {k: np.asarray(v, dtype=np.float64) for k, v in clip["curves"].items() if v is not None}
    if a.hold_phase is not None:
        for k, v in curves.items():
            x = (a.hold_phase % 1.0) * S
            i, f = int(np.floor(x)) % S, x - np.floor(x)
            curves[k] = np.full(S, v[i] * (1 - f) + v[(i + 1) % S] * f)
    for spec in a.scale:
        name, k = spec.split("=")
        v = curves[name]
        curves[name] = v.mean() + (v - v.mean()) * float(k)
    for spec in a.curve:
        name, pts = parse_phase_curve(spec)
        curves[name] = eval_phase_curve(pts, phs)
    for spec in a.add:
        name, pts = parse_phase_curve(spec)
        curves[name] = curves.get(name, np.zeros(S)) + eval_phase_curve(pts, phs)
    for spec in a.bridge:
        name, rng = spec.split("=")
        p0, p1 = (float(x) for x in rng.split(":"))
        v = curves[name]
        v0, v1 = np.interp(p0, phs, v), np.interp(p1, phs, v)
        m = (phs > p0) & (phs < p1)
        t = (phs[m] - p0) / (p1 - p0)
        v[m] = v0 + (v1 - v0) * t * t * (3 - 2 * t)
    for spec in a.hand_pitch:
        side, rest = spec.split("=", 1)
        _, pts = parse_phase_curve("hand=" + rest)
        curves[f"wrist_{side}"] = eval_phase_curve(pts, phs) - curves[f"upperarm_{side}"] - curves[f"elbow_{side}"]
    clip["curves"] = {k: [round(float(x), 3) for x in v] for k, v in curves.items()}
    clip.pop("curves_raw", None)
    clip.pop("fourier", None)
    if a.cycle is not None:
        clip["cycle_s"] = a.cycle
    if a.loop:
        clip["loop"] = True
    if a.no_loop:
        clip["loop"] = False
    if a.impact_phase is not None:
        clip["impact_phase"] = a.impact_phase
    for spec in a.set:
        key, val = spec.split("=", 1)
        d = clip
        parts = key.split(".")
        for p in parts[:-1]:
            d = d.setdefault(p, {})
        try:
            d[parts[-1]] = json.loads(val)
        except json.JSONDecodeError:
            d[parts[-1]] = val
    clip["derived_from"] = {"base": os.path.relpath(a.base), "hold_phase": a.hold_phase, "curves": a.curve, "add": a.add, "scale": a.scale,
                           "set": a.set, "hand_pitch": a.hand_pitch, "bridge": a.bridge}
    clip["stats"] = {k: {"min": round(float(v.min()), 1), "max": round(float(v.max()), 1)} for k, v in curves.items()}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(clip, fh, indent=1)
    print(f"wrote {a.out}: cycle {clip['cycle_s']} s, loop {clip.get('loop')}, impact {clip.get('impact_phase')}, "
          f"curves {sorted(curves)}")


if __name__ == "__main__":
    main()
