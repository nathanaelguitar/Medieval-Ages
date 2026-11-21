#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Genoese crossbowman clips (idle, attack, death) as clip JSONs for rig_body's build_action; the walk is the
shipped crossbow walk (copied by the run script). System python + numpy.

    python3 make_clips.py --xbow-motion art/out/crossbow_v1/motion --out art/out/genoese_cb_v1/motion

Everything is an absolute planar angle (arm_mode/shield_mode "absolute": 0 = hanging, + forward; hand/forearm
angle = upperarm + elbow). The man kneels on his RIGHT knee, left foot forward, torso upright, and shoots with
the crossbow braced on the pavise rim, which is a world prop (the hands only have to reach it). Tuning knobs are
environment variables (K_*), see the table below."""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline"))
from video_to_clip import eval_phase_curve, parse_phase_curve  # noqa: E402

S = 48


def knob(name, default):
    return float(os.environ.get("K_" + name, default))


def kneel():
    return {
        "thigh_L": knob("TL", 80), "knee_L": knob("KL", 84), "foot_L": knob("FL", 0),
        "thigh_R": knob("TR", 6), "knee_R": knob("KR", 98), "foot_R": knob("FR", -70),
    }


def aim_arms():
    return {
        "upperarm_R": knob("UR", 34), "elbow_R": knob("ER", 80), "arm_yaw_R": knob("YR", 12),
        "upperarm_L": knob("UL", 72), "elbow_L": knob("EL", 18), "arm_yaw_L": knob("YL", -20),
        "torso": knob("TO", 16), "chest_yaw": knob("CY", -8), "pelvis_yaw": knob("PY", -4),
    }


def curve(spec):
    n, pts = parse_phase_curve("c=" + spec)
    return eval_phase_curve(pts, np.arange(S) / S)


def const(v):
    return np.full(S, float(v))


def base_clip(cycle, impact=None):
    return {"mode": "genoese", "samples": S, "cycle_s": cycle, "loop": True,
            "impact_phase": impact,
            "retarget": {"near": "R", "sword_arm": "R", "shield_arm": "L", "arm_mode": "absolute",
                         "shield_mode": "absolute", "torso_mode": "absolute", "torso_ref": 0.0,
                         "head_counter": knob("HC", 0.6), "foot_lock": False, "bob_gain": 1.0,
                         "clamp_props": False, "hold_s": 0.2}}


def put(clip, cv):
    clip["curves"] = {k: [round(float(x), 3) for x in v] for k, v in cv.items()}
    clip["stats"] = {k: {"min": round(float(np.min(v)), 1), "max": round(float(np.max(v)), 1)} for k, v in cv.items()}
    return clip


def legs(cv):
    for k, v in kneel().items():
        cv[k] = const(v)


def idle():
    a = aim_arms()
    cv = {k: const(v) for k, v in a.items()}
    legs(cv)
    ph = np.arange(S) / S
    cv["torso"] = const(a["torso"]) + 1.2 * np.sin(2 * np.pi * ph)               # breathing
    cv["upperarm_R"] = const(a["upperarm_R"]) + 0.8 * np.sin(2 * np.pi * ph)
    cv["head_yaw"] = curve("0:0,0.3:0,0.4:8,0.55:8,0.65:-3,0.75:0,1:0")             # a glance along the line
    cv["wrist_R"] = const(0); cv["wrist_L"] = const(0)
    return put(base_clip(3.0), cv)


def attack():
    a = aim_arms()
    cv = {}
    legs(cv)
    UR, ER = a["upperarm_R"], a["elbow_R"]
    # right hand: aim, loose (phase 1/6), a recoil jolt, then it works the crank at the rear of the stock
    # (three turns, a small circle in the side plane), lays a bolt, returns to the cheek
    t = np.arange(S) / S
    crank = np.where((t > 0.36) & (t < 0.84), np.sin(2 * np.pi * 3 * (t - 0.36) / 0.48), 0.0)
    crank2 = np.where((t > 0.36) & (t < 0.84), np.cos(2 * np.pi * 3 * (t - 0.36) / 0.48), 0.0)
    cv["upperarm_R"] = curve(f"0:{UR},0.1667:{UR},0.2:{UR-8},0.3:{UR-6},0.38:{UR-14},0.84:{UR-14},0.9:{UR+4},0.95:{UR},1:{UR}") + 7 * crank
    cv["elbow_R"] = curve(f"0:{ER},0.1667:{ER},0.2:{ER+10},0.3:{ER+8},0.38:{ER+14},0.84:{ER+14},0.9:{ER-6},0.95:{ER},1:{ER}") + 9 * crank2
    cv["arm_yaw_R"] = curve(f"0:{a['arm_yaw_R']},0.38:{a['arm_yaw_R']+10},0.84:{a['arm_yaw_R']+10},0.95:{a['arm_yaw_R']},1:{a['arm_yaw_R']}")
    UL, EL = a["upperarm_L"], a["elbow_L"]
    cv["upperarm_L"] = curve(f"0:{UL},0.1667:{UL},0.2:{UL-4},0.3:{UL},1:{UL}")
    cv["elbow_L"] = const(EL)
    cv["arm_yaw_L"] = const(a["arm_yaw_L"])
    T = a["torso"]
    # the head dips while he cranks (the crossbow stays on the rim), then comes back up to aim
    cv["torso"] = curve(f"0:{T},0.1667:{T},0.2:{T-3},0.3:{T+2},0.4:{T+11},0.84:{T+11},0.92:{T+3},1:{T}")
    cv["chest_yaw"] = curve(f"0:{a['chest_yaw']},0.38:{a['chest_yaw']+3},0.84:{a['chest_yaw']+3},1:{a['chest_yaw']}")
    cv["pelvis_yaw"] = const(a["pelvis_yaw"])
    cv["head_yaw"] = const(0)
    cv["wrist_R"] = const(0); cv["wrist_L"] = const(0)
    return put(base_clip(2.0, 1 / 6.0), cv)


def death(xdir):
    d = json.load(open(os.path.join(xdir, "death_clip.json")))
    a = aim_arms()
    kn = {**kneel(), **{k: a[k] for k in ("upperarm_R", "elbow_R", "arm_yaw_R", "upperarm_L", "elbow_L", "arm_yaw_L", "torso")}}
    t = np.arange(S0 := d["samples"]) / d["samples"]
    # from the kneel (braced on the pavise) into the shipped death (he is hit, falls on his back) over the first third
    def sm(x):
        x = np.clip(x, 0, 1)
        return x * x * (3 - 2 * x)
    # the upper body goes first (the bolt hits, he slumps back off the rim), the kneeling legs give way later
    wu = sm(t / knob("DBLEND", 0.4))
    wl = sm((t - 0.12) / 0.6)
    cv = {}
    for k, v in d["curves"].items():
        if v is None:
            continue
        v = np.asarray(v, float)
        if k in kn:
            w = wl if k.startswith(("thigh", "knee", "foot")) else wu
            v = kn[k] * (1 - w) + v * w
        cv[k] = v
    out = dict(d)
    out["retarget"] = dict(d["retarget"], foot_lock=False)
    for k in ("keys", "synth", "gains", "visibility"):
        out.pop(k, None)
    return put(out, cv)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xbow-motion", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for name, clip in (("idle", idle()), ("attack", attack()), ("death", death(a.xbow_motion))):
        with open(os.path.join(a.out, f"{name}_clip.json"), "w") as fh:
            json.dump(clip, fh, indent=1)
        print(f"wrote {name}_clip.json: cycle {clip['cycle_s']} s, impact {clip.get('impact_phase')}")


if __name__ == "__main__":
    main()
