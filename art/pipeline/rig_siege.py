#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rig a siege engine (Ram, Mangonel, Springald) and its crew into one .blend for bake_sprites.py.

The engine is a rigid TRELLIS.2 mesh with no skeleton. Its moving parts are cut out of the mesh by region
(found from the geometry, see find_parts) and each is weighted wholly to one bone of a small armature:

* four wheels (the outermost low vertices, clustered front/back per side), turning on their axles on the march;
* ram: the log with its iron head (the long horizontal mass in the middle column), swung back and driven
  forward on the attack, and the hide roof, which slides off in the death;
* mangonel: the throwing arm with its cup (the middle column above the frame, behind the skein), thrown up
  against the crossbar and winched back;
* springald: everything above the turntable (the bow, the springs, the stock), which recoils on the shot and
  swivels a little while it waits;
* the rest of the frame is one `body` bone: it slumps and tilts in the death while procedural planks scatter
  from it ("a collapse into planks") and the wheels fall away.

The crew are rig_body.py rigs of ONE crewman body (art/pipeline/run_siege_v1.sh builds one rig per role,
each with its own idle / walk / attack / death clips), appended here once per crewman as in rig_knight.py:
objects renamed Crew<i>Source / Crew<i>Rig / Crew<i>, actions crew<i>_clip_<name>, Crew<i>Source carries
clip_prefix and the mesh body2, so bake_sprites.py renders them with the engine. Each crewman stands where his
job is in that clip (object keys inside his own actions): the ram's four stand inside the frame at the log;
the mangonel's and the springald's push at the back and haul in front on the march, and crank the windlass
and load at rest. They fall in the death.

The engine faces -Y like the units (bake direction d1 faces screen-right); --yaw turns the TRELLIS mesh so
its front is at -Y, --length scales its Y extent (a crewman is 4.2 tall). Engine clips take the frame ranges
of the crew's clips of the same name, so the two stay in step when the bake samples them.

    docker run ... medieval-blender blender --background --python art/pipeline/rig_siege.py -- \
        --engine ram --body art/models/siege_v1/ram.glb --length 9.5 \
        --crew ram=art/models/siege_v1/crew_ram_rig.blend --out art/models/siege_v1/ram_rig.blend \
        --diag art/out/siege_v1/previews/ram
"""
import argparse
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, "rig_body.py")).read().rsplit("\nmain()", 1)[0]
RB = {"__name__": "rig_body", "__file__": os.path.join(HERE, "rig_body.py")}
exec(compile(_src, os.path.join(HERE, "rig_body.py"), "exec"), RB)
FPS = 24
CLIPS = ("idle", "walk", "attack", "death")
DEFAULT_RANGES = {"idle": (1, 73), "walk": (1, 33), "attack": (1, 29), "death": (1, 41)}

# Crew placement per engine: (role, {clip: (x, y, yaw_deg)}) in units of the engine's half width (x) and half
# length (y), +y toward the back; yaw turns the crewman from facing -Y (forward) counter-clockwise seen from above.
# A missing clip takes the idle placement.
CREW = {
    "ram": [("ram", {"idle": (-0.42, -0.42, 0)}), ("ram", {"idle": (0.42, -0.42, 0)}),
            ("ram", {"idle": (-0.42, 0.30, 0)}), ("ram", {"idle": (0.42, 0.30, 0)})],
    "mangonel": [("crank", {"idle": (-0.55, 1.22, 0), "walk": (-0.5, 1.25, 0), "attack": (-0.42, 1.2, 0)}),
                 ("crank", {"idle": (0.55, 1.22, 0), "walk": (0.5, 1.25, 0), "attack": (0.42, 1.2, 0)}),
                 ("load", {"idle": (1.12, 0.45, 70), "walk": (-0.5, -1.42, 0), "attack": (1.08, 0.55, 90)}),
                 ("load", {"idle": (-1.12, 0.45, -70), "walk": (0.5, -1.42, 0), "attack": (-1.08, 0.2, -90)})],
    "springald": [("crank", {"idle": (0.0, 1.3, 0), "walk": (0.0, 1.3, 0), "attack": (0.0, 1.25, 0)}),
                  ("load", {"idle": (1.7, 0.2, 80), "walk": (-0.45, -1.4, 0), "attack": (1.65, -0.25, 90)}),
                  ("crank", {"idle": (-1.6, 0.75, -60), "walk": (0.45, -1.4, 0), "attack": (-1.55, 0.65, -70)})],
    # Imperial Age engines (docs/IMPERIAL_AGE.md): keys onager / ram_armoured / springald_elite run the mangonel / ram / springald logic
    # (BASE below); the elite springald has two crew, the armoured ram's men stand under the roof (their legs show under it)
    "onager": [("crank", {"idle": (-0.52, 1.22, 0), "walk": (-0.48, 1.25, 0), "attack": (-0.40, 1.2, 0)}),
               ("crank", {"idle": (0.52, 1.22, 0), "walk": (0.48, 1.25, 0), "attack": (0.40, 1.2, 0)}),
               ("load", {"idle": (1.12, 0.45, 70), "walk": (-0.48, -1.42, 0), "attack": (1.08, 0.55, 90)}),
               ("load", {"idle": (-1.12, 0.45, -70), "walk": (0.48, -1.42, 0), "attack": (-1.08, 0.2, -90)})],
    "ram_armoured": [("ram", {"idle": (-0.40, -0.42, 0)}), ("ram", {"idle": (0.40, -0.42, 0)}),
                     ("ram", {"idle": (-0.40, 0.30, 0)}), ("ram", {"idle": (0.40, 0.30, 0)})],
    "springald_elite": [("crank", {"idle": (0.0, 1.3, 0), "walk": (0.0, 1.3, 0), "attack": (0.0, 1.25, 0)}),
                        ("load", {"idle": (1.7, 0.2, 80), "walk": (-0.45, -1.4, 0), "attack": (1.65, -0.25, 90)})],
    # Bombard: a gunner at the breech with the linstock, a loader at the muzzle with the rammer,
    # and two men on the trail beam hauling it. The gun is short and heavy, so the crew stands
    # close: the trail is where the weight is.
    "bombard": [("crank", {"idle": (-0.30, 1.05, 0), "walk": (-0.30, 1.10, 0), "attack": (-0.28, 1.00, 0)}),
                ("load", {"idle": (0.55, -0.95, 0), "walk": (0.55, -1.00, 0), "attack": (0.50, -0.85, 0)}),
                ("load", {"idle": (-0.95, 1.35, 0), "walk": (-0.90, 1.40, 0), "attack": (-0.90, 1.30, 0)}),
                ("crank", {"idle": (0.95, 1.35, 0), "walk": (0.90, 1.40, 0), "attack": (0.90, 1.30, 0)})],
}


BASE = {"onager": "mangonel", "ram_armoured": "ram", "springald_elite": "springald"}   # the logic an Imperial key runs


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True, choices=sorted(CREW))
    ap.add_argument("--body", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--length", type=float, default=9.0, help="Y extent in rig units (a crewman is 4.2 tall)")
    ap.add_argument("--yaw", type=float, default=0.0, help="degrees about Z that turn the engine's front to -Y")
    ap.add_argument("--crew", action="append", default=[], help="role=rig.blend (rig_body.py output)")
    ap.add_argument("--no-crew", action="store_true", help="engine only (checks)")
    ap.add_argument("--metallic", type=float, default=0.3, help="cap on TRELLIS metallic (iron mirrors the blue sky fill)")
    ap.add_argument("--diag", default=None)
    ap.add_argument("--front", choices=("auto", "keep", "flip"), default="auto", help="override the front/back guess (flip = turn the mesh 180 about Z)")
    a = ap.parse_args(argv)
    a.set = a.engine                                 # the set key (crew table); a.engine = the base logic
    a.engine = BASE.get(a.engine, a.engine)
    return a


def bind(obj, act):
    if obj.animation_data is None:
        obj.animation_data_create()
    obj.animation_data.action = act
    if hasattr(obj.animation_data, "action_slot"):
        slots = list(getattr(act, "slots", []))
        if slots:
            obj.animation_data.action_slot = slots[0]


def smoothstep(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def kmeans2(v):
    c = np.array([v.min(), v.max()], dtype=np.float64)
    for _ in range(30):
        lab = np.abs(v[:, None] - c[None, :]).argmin(1)
        for k in range(2):
            if (lab == k).any():
                c[k] = v[lab == k].mean()
    return np.sort(c)


def front_is_back(engine, V):
    """True when the engine's front (the ram's head, the springald's bolt, the mangonel's posts and crossbar) is at +Y."""
    lo, hi = V.min(0), V.max(0)
    W, L, H = hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]
    y, z = V[:, 1], V[:, 2] - lo[2]
    if engine == "mangonel":                         # the posts and crossbar are the tallest thing, at the front
        f = z[y < lo[1] + L / 3].max(initial=0)
        b = z[y > hi[1] - L / 3].max(initial=0)
        return b > f
    axles = kmeans2(y[z < 0.25 * H])                 # the head / bolt overhangs the front axle more than anything the back
    mid = (np.abs(V[:, 0] - (lo[0] + hi[0]) / 2) < 0.2 * W) & (z > 0.3 * H) & (z < 0.8 * H)
    over_f = axles[0] - y[mid].min()
    over_b = y[mid].max() - axles[1]
    print(f"   overhang beyond the axles: -Y {over_f:.3f}, +Y {over_b:.3f}")
    return over_b > over_f


# ---------------------------------------------------------------- parts
def find_parts(engine, V, key=None):
    """Per-vertex part labels and the pivots of the moving parts, from the normalised mesh (front -Y, z up)."""
    lo, hi = V.min(0), V.max(0)
    W, L, H = hi[0] - lo[0], hi[1] - lo[1], hi[2]
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    lab = np.array(["body"] * len(V), dtype=object)
    info = {"W": W, "L": L, "H": H, "lo": lo, "hi": hi}
    # wheels: the low vertices outside the frame's sides, clustered front / back per side
    wheels = {}
    low = (z < 0.45 * H)
    xc = (hi[0] + lo[0]) / 2
    for side in ("L", "R"):
        outer = low & ((x - xc > 0.30 * W) if side == "L" else (x - xc < -0.30 * W))
        if outer.sum() < 50:
            outer = low & ((x - xc > 0.22 * W) if side == "L" else (x - xc < -0.22 * W))
        pts = V[outer]
        yf, yb = kmeans2(pts[:, 1])
        for end, yk in (("F", yf), ("B", yb)):
            cl = pts[np.abs(pts[:, 1] - yk) < 0.16 * L]
            r = float(np.percentile(cl[:, 2], 98)) / 2
            yc = float((np.percentile(cl[:, 1], 2) + np.percentile(cl[:, 1], 98)) / 2)
            x0, x1 = float(np.percentile(cl[:, 0], 1)), float(np.percentile(cl[:, 0], 99))
            wheels[side + end] = {"c": (float((x0 + x1) / 2), yc, r), "x": (x0, x1), "r": r}
    for k, w in wheels.items():
        cx, cy, r = w["c"]
        x0, x1 = w["x"]
        pad = 0.02 * W
        sel = (x >= x0 - pad) & (x <= x1 + pad) & (np.hypot(y - cy, z - r) <= r * 1.04)
        lab[sel] = "wheel_" + k
    info["wheels"] = wheels
    mid = np.abs(x - xc) < 0.20 * W
    if engine == "ram" and key == "ram_armoured":
        # the roofed shell has no visible log in the TRELLIS body (the views were drawn shed-only): the log and its iron ram's head are
        # procedural (build_ram_log), slung under the roof on the `log` bone; the plated roof (z above the eaves) is `top` and slides off in the death
        roof = z > 0.56 * H
        lab[roof & (lab == "body")] = "top"
        info["pivot_log"] = (xc, (lo[1] + hi[1]) / 2, 0.40 * H)
        info["pivot_top"] = (xc, (lo[1] + hi[1]) / 2, 0.56 * H)
        info["proc_log"] = True
    elif engine == "ram":
        # the log: the slice band of the middle column that spans (nearly) the whole length at mid height
        band = []
        for zz in np.arange(0.22 * H, 0.78 * H, 0.01 * H):
            sl = V[mid & (np.abs(z - zz) < 0.012 * H)]
            if len(sl) < 20:
                continue
            occ = np.unique(((sl[:, 1] - lo[1]) / L * 30).astype(int)).size / 30
            if occ > 0.62:
                band.append(zz)
        if not band:
            sys.exit("ram: no log band found")
        # the longest run of consecutive slices
        runs, cur = [], [band[0]]
        for zz in band[1:]:
            if zz - cur[-1] <= 0.021 * H:
                cur.append(zz)
            else:
                runs.append(cur); cur = [zz]
        runs.append(cur)
        run = max(runs, key=len)
        z0, z1 = run[0] - 0.02 * H, run[-1] + 0.02 * H
        logsel = (np.abs(x - xc) < 0.17 * W) & (z > z0) & (z < z1)
        lab[logsel & (lab == "body")] = "log"
        roof = z > 0.74 * H
        lab[roof & (lab == "body")] = "top"
        info["log"] = (z0, z1)
        info["pivot_log"] = (xc, (lo[1] + hi[1]) / 2, (z0 + z1) / 2)
        info["pivot_top"] = (xc, (lo[1] + hi[1]) / 2, 0.74 * H)
    elif engine == "mangonel":
        # the arm: the top edge of the middle column behind the front posts traces it (TRELLIS put its root low near the
        # posts and its cup high at the back, over the windlass). Per slice of y, everything within a beam's depth of the
        # top is arm; near the tip the depth grows to take the hanging sling cup. It pivots at its front end.
        col = np.abs(x - xc) < 0.07 * L
        y0 = lo[1] + 0.15 * L
        nb = 28
        edges = np.linspace(y0, hi[1], nb + 1)
        tops = []
        for b0, b1 in zip(edges[:-1], edges[1:]):
            sl = col & (y >= b0) & (y < b1) & (z > 0.3 * H)
            tops.append(float(z[sl].max()) if sl.any() else None)
        # the beam runs where the top rises steadily; start at the first slice whose top is above 0.4 H
        # the beam: the longest run of slices whose top edge changes smoothly (the posts in front and the windlass behind
        # break it with a jump)
        runs, cur = [], []
        for i, t in enumerate(tops):
            if t is not None and t > 0.4 * H and (not cur or abs(t - tops[cur[-1]]) < 0.05 * H):
                cur.append(i)
            else:
                if cur:
                    runs.append(cur)
                cur = [i] if (t is not None and t > 0.4 * H) else []
        if cur:
            runs.append(cur)
        run = max(runs, key=len)
        i0, i1 = run[0], run[-1]
        if key == "onager":                          # the sling bucket sits past a gap in the top edge (hidden behind the windlass): it goes with the arm
            hi_i = [i for i, t in enumerate(tops) if t is not None and t > 0.5 * H and i > i1]
            if hi_i:
                i1 = hi_i[-1]
        armsel = np.zeros(len(V), bool)
        depth = 0.055 * L
        for i in range(i0, i1 + 1):
            if tops[i] is None:
                continue
            tip = (i - i0) / max(1, i1 - i0)
            d = depth * (1 + 2.2 * max(0.0, tip - 0.78) / 0.22)
            sl = col & (y >= edges[i]) & (y < edges[i + 1]) & (z > tops[i] - d)
            armsel |= sl
        if key == "onager":                          # measured on the side view: the arm turns on the skein axle (35% of the length from the front, 0.74 H); everything behind it above the beam line is arm (beam + sling bucket)
            py0, pz0 = lo[1] + 0.35 * L, 0.74 * H
            armsel = (np.abs(x - xc) < 0.13 * W) & (y > py0 + 0.35) & (z > 0.70 * H)
            lab[armsel & (lab == "body")] = "arm"
            info["pivot_arm"] = (xc, float(py0), float(pz0))
            armsel[:] = False
        lab[armsel & (lab == "body")] = "arm"
        py = float(edges[i0])
        pz = float(np.median(z[armsel & (y < edges[i0] + 0.04 * L)])) if (armsel & (y < edges[i0] + 0.04 * L)).any() else tops[i0]
        if key != "onager":
            info["pivot_arm"] = (xc, py, pz)
        info["arm_tops"] = [round(t, 2) if t else None for t in tops]
    elif engine == "springald":
        # the turntable: the narrowest middle slice between the cart and the bow; everything above it turns
        best, zc = 1e9, 0.45 * H
        for zz in np.arange(0.25 * H, 0.6 * H, 0.01 * H):
            sl = V[np.abs(z - zz) < 0.012 * H]
            if len(sl) < 20:
                continue
            w = np.percentile(sl[:, 1], 95) - np.percentile(sl[:, 1], 5)
            if w < best:
                best, zc = w, zz
        upper = z > zc
        lab[upper & ~np.array([s.startswith("wheel") for s in lab])] = "upper"
        info["pivot_upper"] = (xc, (lo[1] + hi[1]) / 2, zc)
    elif engine == "bombard":
        # the gun itself: the iron tube lying in the timber bed. It is the mass above the bed and
        # forward of the trail, so take the upper band of the middle column and keep the wheels out.
        # It recoils in the bed on firing, which is the whole animation.
        tube = mid & (z > 0.42 * H) & ~np.array([s.startswith("wheel") for s in lab])
        lab[tube & (lab == "body")] = "barrel"
        if (lab == "barrel").sum() < 50:
            sys.exit("bombard: no barrel found above the bed")
        info["pivot_barrel"] = (xc, (lo[1] + hi[1]) / 2, 0.55 * H)
    return lab, info


# ---------------------------------------------------------------- procedural props
def build_pennon(name, h=1.6):
    import bmesh
    bm = bmesh.new()
    RB["_tube"](bm, [Vector((0, 0, 0)), Vector((0, 0, h))], [0.045, 0.035], 0, sides=5)
    # swallow-tailed flag in the X-Z plane, hoist along the top of the pole, flying toward +Y (the back)
    top, hl, fl = h - 0.05, 0.55, 1.0
    v = [bm.verts.new(p) for p in ((0, 0.03, top), (0, fl, top - 0.12), (0, fl * 0.72, top - hl * 0.5),
                                    (0, fl, top - hl + 0.08), (0, 0.03, top - hl))]
    for f in ((0, 1, 2), (0, 2, 4), (2, 3, 4)):
        bm.faces.new([v[i] for i in f]).material_index = 1
    obj = RB["_prop_object"](name, bm, ["wood", "team"])
    obj["team_rgb"] = json.dumps(RB["TEAM_RGB"])
    return obj


def build_ram_log(name, L, H, lo_y, hi_y, zc):
    L, H, lo_y, hi_y, zc = float(L), float(H), float(lo_y), float(hi_y), float(zc)
    """The armoured ram's log under the roof: a round trunk with iron bands, slung on two pairs of chains from the roof, ending in a heavy iron
    cap and a cast RAM'S HEAD (a boss with two curled horns) that projects beyond the front (-Y) of the shell. Mat 0 wood, 1 iron."""
    import bmesh
    bm = bmesh.new()
    r = 0.075 * H
    y_back, y_front = lo_y + 0.18 * L, lo_y - 0.10 * L                       # the head sticks out past the front axle
    RB["_tube"](bm, [Vector((0, y_back, zc)), Vector((0, y_front + 0.16 * L, zc))], [r, r * 1.02], 0, sides=10)
    n = 6
    for i in range(n):                                                         # iron bands round the trunk
        y = y_back + (y_front + 0.16 * L - y_back) * (i + 0.5) / n
        RB["_tube"](bm, [Vector((0, y - 0.02 * L, zc)), Vector((0, y + 0.02 * L, zc))], [r * 1.12, r * 1.12], 1, sides=10)
    # iron cap + the head: a cone-ended boss, then two curled horns
    RB["_tube"](bm, [Vector((0, y_front + 0.16 * L, zc)), Vector((0, y_front + 0.05 * L, zc)), Vector((0, y_front, zc))], [r * 1.18, r * 1.2, r * 0.55], 1, sides=10)
    for sx in (-1, 1):
        pts = []
        for k in range(9):
            t = k / 8
            ang = t * 3.6
            pts.append(Vector((sx * (r * 1.15 + r * 0.9 * math.sin(ang) * (1 - 0.3 * t)), y_front + 0.07 * L + r * 0.9 * (1 - math.cos(ang)) * 0.6, zc - r * 0.3 * t + r * 0.1)))
        RB["_tube"](bm, pts, [r * 0.42 - r * 0.28 * (k / 8) for k in range(9)], 1, sides=6)
    # chains: two pairs from the roof underside to the log
    for fy in (0.30, 0.78):
        y = y_front + (y_back - y_front) * fy
        for sx in (-1, 1):
            RB["_tube"](bm, [Vector((sx * 0.9 * r, y, zc + r)), Vector((sx * 1.6 * r, y, 0.60 * H))], [0.018 * H, 0.018 * H], 1, sides=4)
    return RB["_prop_object"](name, bm, ["wood", "iron"])


def build_plank(name, rng):
    import bmesh
    bm = bmesh.new()
    L = float(rng.uniform(1.3, 2.6))
    RB["_box"](bm, 0, 0, 0, float(rng.uniform(0.28, 0.42)), L, 0.13, 0)
    return RB["_prop_object"](name, bm, ["wood"])


# ---------------------------------------------------------------- crew
def append_crew(i, role, path):
    scene = bpy.context.scene
    with bpy.data.libraries.load(os.path.abspath(path), link=False) as (src, dst):
        dst.objects = list(src.objects)
        dst.actions = list(src.actions)
        dst.images = list(src.images)
        names_a = list(src.actions)
        names_i = list(src.images)
    img_map = {orig: img.name for orig, img in zip(names_i, dst.images) if img is not None}
    for img in dst.images:
        if img is not None:
            img.use_fake_user = True
    new_o = [o for o in dst.objects if o is not None]
    for o in new_o:
        if o.name not in scene.collection.objects:
            scene.collection.objects.link(o)
    arms = [o for o in new_o if o.type == "ARMATURE"]
    src_a = next(o for o in arms if not any(c.type == "COPY_TRANSFORMS" for pb in o.pose.bones for c in pb.constraints))
    rig_a = next(o for o in arms if o is not src_a)
    body = next(o for o in new_o if o.type == "MESH" and o.parent is rig_a and o.get("team_textures"))
    for o in new_o:                                   # no props on a crewman: drop anything else he carries
        if o.type == "MESH" and o is not body:
            bpy.data.objects.remove(o, do_unlink=True)
    src_a.name, rig_a.name, body.name = f"Crew{i}Source", f"Crew{i}Rig", f"Crew{i}"
    src_a["clip_prefix"] = f"crew{i}_"
    body["body2"] = 1
    spec = json.loads(body["team_textures"])

    def remap(v):
        if isinstance(v, str):
            return img_map.get(v, v)
        return {k: (img_map.get(n, n) if n else n) for k, n in v.items()}
    body["team_textures"] = json.dumps({t: remap(v) for t, v in spec.items()})
    acts = {}
    for orig, act in zip(names_a, dst.actions):
        base = orig.split(".")[0]
        if base.startswith("clip_"):
            act.name = f"crew{i}_" + base
            act.use_fake_user = True
            acts[base[5:]] = act
        else:
            act.use_fake_user = False
    print(f"   crew {i} ({role}): {src_a.name}, {body.name}, clips {sorted(acts)}")
    return src_a, body, acts


# ---------------------------------------------------------------- main
def main():
    a = parse_args()
    cache = os.path.join(os.path.dirname(os.path.abspath(a.out)), "_cache")
    os.makedirs(cache, exist_ok=True)
    RB["CACHE"][0] = cache
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    rng = np.random.default_rng(7)

    body, imgs = RB["import_textured"](os.path.abspath(a.body), "Body")
    body.data.transform(Matrix.Rotation(math.radians(a.yaw), 4, "Z"))
    lo, hi = RB["bounds"](body)
    if hi.x - lo.x > hi.y - lo.y:                    # TRELLIS laid it along X: the long axis goes on Y
        body.data.transform(Matrix.Rotation(math.radians(90), 4, "Z"))
        lo, hi = RB["bounds"](body)
    body.data.transform(Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)))
    if a.front == "flip" or (a.front == "auto" and front_is_back(a.engine, RB["world_verts"](body).astype(np.float64))):
        body.data.transform(Matrix.Rotation(math.radians(180), 4, "Z"))
        print("   front was at +Y: turned 180")
    lo, hi = RB["bounds"](body)
    s = a.length / (hi.y - lo.y)
    body.data.transform(Matrix.Scale(s, 4))
    lo, hi = RB["bounds"](body)
    body.data.transform(Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)))
    bpy.context.view_layer.update()
    body["team_textures"] = json.dumps({"blue": RB["team_spec"](imgs)})
    for mat in body.data.materials:
        if not (mat and mat.node_tree):
            continue
        for nd in mat.node_tree.nodes:
            if nd.type == "BSDF_PRINCIPLED":
                m = nd.inputs["Metallic"]
                for l in list(m.links):           # cap the predicted metallic: a math node min(x, cap)
                    mn = mat.node_tree.nodes.new("ShaderNodeMath")
                    mn.operation = "MINIMUM"
                    mn.inputs[1].default_value = a.metallic
                    mat.node_tree.links.new(l.from_socket, mn.inputs[0])
                    mat.node_tree.links.remove(l)
                    mat.node_tree.links.new(mn.outputs[0], m)
                m.default_value = min(m.default_value, a.metallic)
    V = RB["world_verts"](body).astype(np.float64)
    lab, info = find_parts(a.engine, V, a.set)
    W, L, H = info["W"], info["L"], info["H"]
    print(f"== {a.engine} x{s:.3f}: {len(V)} verts, length {L:.2f} width {W:.2f} height {H:.2f}")
    for k, w in info["wheels"].items():
        print(f"   wheel {k}: centre ({w['c'][0]:+.2f},{w['c'][1]:+.2f},{w['c'][2]:.2f}) r {w['r']:.2f} "
              f"x {w['x'][0]:+.2f}..{w['x'][1]:+.2f}, {int((lab == 'wheel_' + k).sum())} verts")
    if "arm_tops" in info:
        print(f"   arm top edge by slice: {info['arm_tops']}")
    for part in ("log", "top", "arm", "upper", "barrel"):
        n = int((lab == part).sum())
        if n:
            print(f"   {part}: {n} verts" + (f", pivot {tuple(round(v, 2) for v in info['pivot_' + part])}"
                                            if "pivot_" + part in info else ""))

    # ---- cut the parts free: a face with corners in two parts would stretch into a fin as they move apart
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    cut = [f for f in bm.faces if len({lab[v.index] for v in f.verts}) > 1]
    bmesh.ops.delete(bm, geom=cut, context="FACES_ONLY")
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    print(f"   cut {len(cut)} faces along the part seams")

    # ---- armature
    arm_d = bpy.data.armatures.new("Source")
    arm = bpy.data.objects.new("Source", arm_d)
    scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_d.edit_bones

    def bone(name, h, t, parent=None):
        b = eb.new(name)
        b.head, b.tail = Vector(h), Vector(t)
        b.roll = 0.0
        if parent:
            b.parent = eb[parent]
    bone("root", (0, 0, 0), (0, 0, 0.5))
    bone("body", (0, 0, 0.6 * H), (0, -0.5, 0.6 * H), "root")
    for k, w in info["wheels"].items():
        cx, cy, r = w["c"]
        bone("wheel_" + k, (cx, cy, r), (cx + (0.4 if k[0] == "L" else -0.4), cy, r), "body")
    for part in ("log", "top", "arm", "upper", "barrel"):
        if "pivot_" + part in info:
            p = info["pivot_" + part]
            bone(part, p, (p[0], p[1] - 0.6, p[2]), "body")
    NPL = 12
    for i in range(NPL):
        bone(f"plank{i}", (0, 0, 0.5 * H), (0, -0.4, 0.5 * H), "root")
    bpy.ops.object.mode_set(mode="OBJECT")
    for name in set(lab):
        vg = body.vertex_groups.new(name=name)
        vg.add([int(i) for i in np.nonzero(lab == name)[0]], 1.0, "REPLACE")
    body.parent = arm
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    rig = bpy.data.objects.new("Rig", None)
    scene.collection.objects.link(rig)
    pbs = arm.pose.bones
    for pb in pbs:
        pb.rotation_mode = "QUATERNION"

    def rest3(n):
        return arm_d.bones[n].matrix_local.to_3x3()

    def rot(n, axis, deg):
        ax = rest3(n).inverted() @ Vector(axis)
        return Quaternion(ax.normalized(), math.radians(deg))

    def loc(n, world):
        return rest3(n).inverted() @ Vector(world)

    # ---- props: a team pennon, and planks for the death
    pen = build_pennon("pennon", 1.8 if a.engine != "springald" else 1.5)
    if a.engine == "ram":
        top_pts = V[lab == "top"] if (lab == "top").any() else V
        tz = float(top_pts[:, 2].max())
        pen_at, pen_bone = (0.0, float(lo.y + 0.12 * L), tz - 0.05), "top"
    elif a.engine == "mangonel":
        front = V[(V[:, 1] < lo.y + 0.3 * L) & (np.abs(V[:, 0]) < 0.4 * W)]
        tz = float(front[:, 2].max())
        fy = float(front[np.argmax(front[:, 2])][1])
        pen_at, pen_bone = (0.0, fy, tz - 0.05), "body"
    else:
        pen_at, pen_bone = (float(-0.38 * W), float(hi.y - 0.12 * L), float(0.5 * H)), "body"
    RB["bone_parent"](pen, arm, pen_bone, Matrix.Translation(pen_at))
    pen["prop"] = 1
    planks = []
    for i in range(NPL):
        p = build_plank(f"plank{i}", rng)
        RB["bone_parent"](p, arm, f"plank{i}", Matrix.Translation((0, 0, 0.5 * H)))
        p["prop"] = 1
        p["clips"] = "death"
        planks.append(p)

    if info.get("proc_log"):
        lg = build_ram_log("ramlog", L, H, float(lo.y), float(hi.y), info["pivot_log"][2])
        RB["bone_parent"](lg, arm, "log", Matrix.Identity(4))
        lg["prop"] = 1

    # ---- crew
    crew = []
    roles = dict(r.split("=", 1) for r in a.crew)
    if not a.no_crew:
        for i, (role, place) in enumerate(CREW[a.set]):
            if role not in roles:
                sys.exit(f"--crew {role}=<rig.blend> missing")
            src_a, cbody, acts = append_crew(i, role, roles[role])
            crew.append((src_a, cbody, acts, place))
    ranges = {}
    for c in CLIPS:
        if crew:
            fr = crew[0][2][c].frame_range
            ranges[c] = (int(round(fr[0])), int(round(fr[1])))
        else:
            ranges[c] = DEFAULT_RANGES[c]
    print(f"   clip ranges {ranges}")

    # ---- engine clips
    arm.animation_data_create()
    WH = info["wheels"]

    def key(frame, pose):
        for pb in pbs:
            q, l = pose.get(pb.name, (None, None))
            pb.rotation_quaternion = q if q is not None else Quaternion()
            pb.location = l if l is not None else Vector()
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            pb.keyframe_insert("location", frame=frame)

    def new_action(name, loop, impact=None):
        act = bpy.data.actions.new(f"clip_{name}")
        act.use_fake_user = True
        act["loop"] = bool(loop)
        if impact is not None:
            act["impact_phase"] = impact
        bind(arm, act)
        return act

    def hidden_planks():
        return {f"plank{i}": (None, loc(f"plank{i}", (0, 0, -0.5 * H - 50))) for i in range(NPL)}   # far below, never seen
    X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)

    def wheels_turn(deg):
        # front is -Y: rolling forward turns the top of each wheel toward -Y, a rotation about +X by -deg
        return {f"wheel_{k}": (rot(f"wheel_{k}", X, -deg), None) for k in WH}

    def at(clip, ph):
        f0, f1 = ranges[clip]
        return f0 + ph * (f1 - f0)

    # idle: still (the springald's bow swings a little on its turntable, scanning)
    new_action("idle", True)
    for ph in (0, 0.25, 0.5, 0.75, 1.0):
        pose = hidden_planks()
        if "pivot_upper" in info:
            pose["upper"] = (rot("upper", Z, 7 * math.sin(2 * math.pi * ph)), None)
        key(at("idle", ph), pose)
    # walk: one wheel turn a cycle (the engines move about a tile a second), a little jolt
    new_action("walk", True)
    for i in range(9):
        ph = i / 8
        pose = hidden_planks()
        pose.update(wheels_turn(360 * ph))
        pose["body"] = (rot("body", X, 0.6 * math.sin(4 * math.pi * ph)), loc("body", (0, 0, 0.03 * abs(math.sin(4 * math.pi * ph)))))
        if "pivot_log" in info:
            pose["log"] = (None, loc("log", (0, 0.12 * math.sin(2 * math.pi * ph), 0)))
        key(at("walk", ph), pose)
    # attack: impact (the blow, the release) at phase 0; the 6 baked frames span one cooldown in the game
    new_action("attack", True, impact=0.0)
    if a.engine == "ram":
        F = 0.09 * L                                 # the log drives forward (-Y) a tenth of the length at the blow
        swing = [(0, -F), (0.18, -0.25 * F), (0.4, 0.5 * F), (0.62, 0.8 * F), (0.82, 0.25 * F), (1.0, -F)]
        for ph, dy in swing:
            pose = hidden_planks()
            pose["log"] = (rot("log", X, -dy / F * 4), loc("log", (0, dy, 0)))
            pose["body"] = (None, loc("body", (0, 0.04 if ph == 0 else 0, 0)))
            key(at("attack", ph), pose)
    elif a.engine == "mangonel":
        THROW = 98.0
        for ph, ang in ((0, THROW), (0.12, THROW - 4), (0.3, THROW * 0.75), (0.55, THROW * 0.4), (0.78, THROW * 0.08),
                        (0.86, 0.0), (1.0, 0.0)):
            pose = hidden_planks()
            pose["arm"] = (rot("arm", X, ang), None)
            pose["body"] = (rot("body", X, -1.2 if ph == 0 else 0), None)
            key(at("attack", ph), pose)
    elif a.engine == "bombard":
        # the gun runs back in its bed on firing, then is hauled up again by the crew
        REC = 0.10 * L
        for ph, back in ((0, REC), (0.1, 0.72 * REC), (0.25, 0.34 * REC), (0.45, 0.08 * REC), (0.7, 0.0), (1.0, 0.0)):
            pose = hidden_planks()
            pose["barrel"] = (None, loc("barrel", (0, back, 0)))
            pose["body"] = (rot("body", X, -1.6 if ph == 0 else 0), None)
            key(at("attack", ph), pose)
    else:
        for ph, back in ((0, 0.55), (0.12, 0.32), (0.3, 0.08), (0.5, 0.0), (1.0, 0.0)):
            pose = hidden_planks()
            pose["upper"] = (rot("upper", X, -2.5 * back), loc("upper", (0, back, 0)))
            key(at("attack", ph), pose)
    for fc in RB["action_fcurves"](bpy.data.actions["clip_attack"]):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    # death: the frame slumps and tilts, two wheels fall away, the roof / arm / bow comes down, planks fly
    new_action("death", False)
    side = "L"
    plank_end = []
    for i in range(NPL):
        ang = 2 * math.pi * i / NPL + rng.uniform(-0.3, 0.3)
        d = rng.uniform(0.45, 0.9) * max(W, L) * 0.55
        plank_end.append((math.cos(ang) * d, math.sin(ang) * d * 1.2, rng.uniform(0, 360), rng.uniform(-30, 30)))
    for i in range(13):
        ph = i / 12
        t = smoothstep(min(1, ph / 0.55))
        pose = {}
        pose["body"] = (rot("body", Y, 9 * t) @ rot("body", X, -4 * t), loc("body", (0, 0, -0.32 * t * H * 0.25)))
        for k in WH:
            if k[0] == side:
                wt = smoothstep(min(1, max(0, (ph - 0.08) / 0.5)))
                pose[f"wheel_{k}"] = (rot(f"wheel_{k}", Y, 75 * wt), loc(f"wheel_{k}", (0.9 * wt, 0, -WH[k]["r"] * 0.6 * wt)))
        if "pivot_top" in info:
            tt = smoothstep(min(1, max(0, (ph - 0.1) / 0.45)))
            pose["top"] = (rot("top", Y, -22 * tt), loc("top", (-0.35 * W * tt, 0.1 * L * tt, -0.45 * H * tt)))
        if "pivot_log" in info:
            pose["log"] = (rot("log", Z, 8 * t), loc("log", (0, 0, -0.18 * H * t)))
        if "pivot_arm" in info:
            pose["arm"] = (rot("arm", X, 20 * t) @ rot("arm", Y, 25 * t), None)
        if "pivot_upper" in info:
            pose["upper"] = (rot("upper", Y, -35 * t) @ rot("upper", Z, 20 * t), loc("upper", (0.3 * W * t, 0, -0.35 * H * t)))
        if "pivot_barrel" in info:
            pose["barrel"] = (rot("barrel", Y, 12 * t), loc("barrel", (0.2 * W * t, 0.1 * L * t, -0.3 * H * t)))
        for j, (ex, ey, spin, tilt) in enumerate(plank_end):
            pt = min(1, ph / 0.5)
            lift = 0.5 * H * math.sin(math.pi * pt) if pt < 1 else 0
            zz = 0.5 * H * (1 - pt) + 0.07 + lift - 0.5 * H
            pose[f"plank{j}"] = (rot(f"plank{j}", Z, spin * pt) @ rot(f"plank{j}", Y, tilt * pt),
                                 loc(f"plank{j}", (ex * pt, ey * pt, zz)))
        key(at("death", ph), pose)

    # ---- crew placement: object keys inside each crewman's own actions
    hx, hy = W / 2, L / 2
    for src_a, cbody, acts, place in crew:
        M0 = src_a.matrix_world.copy()
        src_a.rotation_mode = "QUATERNION"
        for c in CLIPS:
            act = acts[c]
            bind(src_a, act)
            x, y, yaw = place.get(c, place["idle"])
            A = Matrix.Translation((x * hx, y * hy, 0)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
            f0, f1 = act.frame_range
            for f in (f0, f1):
                src_a.matrix_world = A @ M0
                src_a.keyframe_insert("location", frame=f)
                src_a.keyframe_insert("rotation_quaternion", frame=f)
        bind(src_a, acts["idle"])

    # ---- diagnostics
    def bind_clip(c):
        bind(arm, bpy.data.actions[f"clip_{c}"])
        for src_a, _, acts, _ in crew:
            bind(src_a, acts[c])
    if a.diag:
        os.makedirs(os.path.dirname(a.diag) or ".", exist_ok=True)
        for c in CLIPS:
            bind_clip(c)
            shown = [body, pen] + ([bpy.data.objects["ramlog"]] if "ramlog" in bpy.data.objects else []) + [cb for _, cb, _, _ in crew] + (planks if c == "death" else [])
            for p in planks:
                p.hide_render = c != "death"
            RB["diag_strip"](f"{a.diag}_{c}", shown, arm, bpy.data.actions[f"clip_{c}"], 6)
        for p in planks:
            p.hide_render = False
        # the parts, one colour each
        try:
            bind_clip("idle")
            scene.frame_set(1)
            pal = {"body": (0.55, 0.45, 0.35, 1), "log": (0.9, 0.2, 0.2, 1), "top": (0.2, 0.7, 0.9, 1),
                   "arm": (0.9, 0.2, 0.2, 1), "upper": (0.9, 0.2, 0.2, 1),
                   "barrel": (0.2, 0.4, 0.9, 1)}
            me = body.data
            ca = me.color_attributes.new("parts", "BYTE_COLOR", "POINT")
            for i, l in enumerate(lab):
                ca.data[i].color = pal.get(l, (0.2, 0.9, 0.2, 1))
            scene.display.shading.color_type = "VERTEX"
            RB["diag_render"](f"{a.diag}_parts", [body], arm, "parts", 480)
            me.color_attributes.remove(ca)
        except Exception as e:                       # diagnostics only
            print(f"   parts diag skipped: {e}")

    bind_clip("idle")
    scene.frame_set(1)
    for img in list(bpy.data.images):
        if img.users == 0 and not img.use_fake_user:
            bpy.data.images.remove(img)
            continue
        if img.packed_file is None and img.has_data:
            img.pack()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
    print(f"== wrote {a.out}")


main()
