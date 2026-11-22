#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rig the Trebuchet (Imperial Age siege engine) and its crew into one .blend for bake_sprites.py.

How it is made (owner brief 2026-11-21: "follow the same process as with the other units"):
  concept sheet (Codex)  ->  four magenta views of the FIXED FRAME only (Codex)  ->  TRELLIS.2 frame body (shape + texture)
  ->  this script: the frame is the rigid TRELLIS mesh (trestle, base sleepers, axle, windlass, small wheels), cut into `body` and four
  wheels; the MOVING PARTS are procedural (the one hybrid, as the owner allows for the arm and the sling): the throwing arm with its iron
  bands, the hinged box counterweight with stones and a team-colour board, the rope sling with its pouch and stone, a winch cable, a team
  pennon.  The crew are the Siege Workshop's crewman (art/models/siege_v1/crew_{crank,load}_rig.blend, ONE body, the same as the ram, the
  mangonel and the springald), appended as in rig_siege.py.

The machine faces -Y like the units (the stone is thrown toward -Y; the windlass is at the rear, +Y); every moving part works in the Y-Z plane.
The arm turns about the axle (bone `arm`, rotation about +X); the box hangs from the short end and keeps its weight below the hinge (bone
`cw`, driven in world space); the sling is a rod pendulum on the arm tip with a ground clamp, simulated here (a few ms of numpy) so it
trails, is dragged up, whips over the top and is let go at the release frame.

Clips (frames are what the bake samples; the game picks them by time):
  idle   cocked and ready, a slight sway (the crew stand by)
  fire   16 frames, impact_phase = release (the stone leaves the sling at RELEASE_PHASE); arm up and over, the box drops, the sling whips
  wind   12 frames, the crew crank the windlass, the arm is drawn back down against the box: starts at the spent pose, ends at the idle pose
  move   the engine on its wheels, the crew haul and push
  death  the frame breaks, the arm and the box fall, planks fly

    docker run ... medieval-blender blender --background --python art/pipeline/rig_trebuchet.py -- \
        --body art/models/trebuchet_v1/frame.glb --length 11 --crew crank=.../crew_crank_rig.blend --crew load=.../crew_load_rig.blend \
        --out art/models/trebuchet_v1/trebuchet_rig.blend --diag art/out/trebuchet_v1/previews/treb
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
G = 9.81 * 1.6     # game units are ~0.45 m: gravity in bake units / s^2, a touch heavy so the heavy machine reads as heavy
# engine clip -> the crew clip each crew role plays in it, and the frame range the engine action takes (the crew's)
CREW_CLIP = {
    "crank": {"idle": "idle", "fire": "idle", "wind": "attack", "move": "walk", "death": "death"},
    "load": {"idle": "idle", "fire": "idle", "wind": "idle", "move": "walk", "death": "death"},
}
RANGE_OF = {"idle": "idle", "fire": "idle", "wind": "attack", "move": "walk", "death": "death"}
CLIPS = ("idle", "fire", "wind", "move", "death")
# crew: (role, {clip: (x, y, yaw)}) x in half widths, y in half lengths (+y = rear), yaw deg CCW from facing -Y
CREW = [("crank", {"idle": (-1.18, 0.74, 90), "move": (-0.45, 1.22, 0), "wind": (-1.18, 0.74, 90), "fire": (-1.30, 0.80, 60)}),
        ("crank", {"idle": (1.18, 0.74, -90), "move": (0.45, 1.22, 0), "wind": (1.18, 0.74, -90), "fire": (1.30, 0.80, -60)}),
        ("load", {"idle": (0.0, 1.55, 0), "move": (0.0, -1.35, 0), "wind": (0.0, 1.62, 0), "fire": (0.0, 1.70, 0)})]
RELEASE_PHASE = 5.0 / 16      # fire clip: the stone leaves at frame 5 of 16 (0.65 s of the 2.08 s clip: DEFS.treb releases 0.65 s after the arm starts)
PSI0 = -21.0                  # degrees: the long end's direction, from +Y (rear) toward +Z; cocked = the owner's reference: nearly level, long end low at the rear, sling hanging
BETA_HANG = -math.pi / 2         # the sling hangs straight down from the tip at rest
PSI_UP = 92.0                 # spent: the long arm stands up, a hair forward of vertical


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--body", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--length", type=float, default=11.0, help="Y extent of the frame in rig units (a crewman is 4.2 tall)")
    ap.add_argument("--yaw", type=float, default=0.0)
    ap.add_argument("--flip", action="store_true", help="turn the frame 180 about Z after the length axis is on Y")
    ap.add_argument("--axle", default=None, help="y,z of the axle in the normalised frame (default: the top of the apexes)")
    ap.add_argument("--crew", action="append", default=[])
    ap.add_argument("--no-crew", action="store_true")
    ap.add_argument("--metallic", type=float, default=0.3)
    ap.add_argument("--diag", default=None)
    ap.add_argument("--no-wheels", action="store_true")
    return ap.parse_args(argv)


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


# ---------------------------------------------------------------- procedural parts (authored at the cocked rest pose, world coordinates)
def tapered_beam(bm, p0, p1, w0, h0, w1, h1, mat, up=Vector((1, 0, 0))):
    """A squared timber from p0 to p1 with a rectangular section (w across `up`, h across the other axis) tapering w0xh0 -> w1xh1."""
    d = (p1 - p0).normalized()
    u = up.normalized()
    v = d.cross(u).normalized()
    u = v.cross(d).normalized()
    rings = []
    for p, w, h in ((p0, w0, h0), (p1, w1, h1)):
        rings.append([bm.verts.new(p + u * sx * w / 2 + v * sy * h / 2) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))])
    fs = []
    for k in range(4):
        fs.append(bm.faces.new((rings[0][k], rings[0][(k + 1) % 4], rings[1][(k + 1) % 4], rings[1][k])))
    fs.append(bm.faces.new(rings[0][::-1]))
    fs.append(bm.faces.new(rings[1]))
    for f in fs:
        f.material_index = mat
    return fs


def strap(bm, p, d, u, w, t, along, mat):
    """An iron band around a beam: a short box at p along d (length `along`), larger than the beam by t on each side."""
    tapered_beam(bm, p - d * along / 2, p + d * along / 2, w, w, w, w, mat, up=u)


def build_arm(A, u0, Ll, Ls, wid, name="arm"):
    import bmesh
    bm = bmesh.new()
    u0 = u0.normalized()
    tip = A + u0 * Ll
    end = A - u0 * Ls
    # the beam: heavy at the axle, tapering to the tip; wooden (mat 0); iron bands (mat 1); rope lashing at the tip (mat 2)
    tapered_beam(bm, end, A, wid * 0.62, wid * 0.78, wid * 0.74, wid, 0)
    tapered_beam(bm, A, tip, wid * 0.74, wid, wid * 0.36, wid * 0.4, 0)
    ex = Vector((1, 0, 0))
    for f, wd in ((0.0, 1.0), (0.30, 0.9), (0.62, 0.7)):
        p = A + u0 * Ll * f
        w = wid * (0.74 - 0.38 * f) + 0.16
        h = wid * (1.0 - 0.6 * f) + 0.16
        tapered_beam(bm, p - u0 * 0.22, p + u0 * 0.22, w, h, w, h, 1)
    p = end + u0 * 0.5
    tapered_beam(bm, p - u0 * 0.2, p + u0 * 0.2, wid * 0.62 + 0.16, wid * 0.78 + 0.16, wid * 0.62 + 0.16, wid * 0.78 + 0.16, 1)
    # the axle collar (iron) and its pin ends
    tapered_beam(bm, A - ex * (wid * 0.42), A + ex * (wid * 0.42), 0.7, 0.7, 0.7, 0.7, 1, up=Vector((0, 1, 0)))
    # the rope lashing near the tip
    for k in range(4):
        p = tip - u0 * (0.18 + 0.28 * k)
        tapered_beam(bm, p - u0 * 0.12, p + u0 * 0.12, wid * 0.4 + 0.1, wid * 0.42 + 0.1, wid * 0.4 + 0.1, wid * 0.42 + 0.1, 2)
    # the winch eye: an iron staple 70% along the long arm, under the beam
    eye = A + u0 * Ll * 0.72
    return RB["_prop_object"](name, bm, ["wood", "iron", "string"]), eye


def build_counterweight(H0, bw, bd, bh, drop, name="cw"):
    """Hinged box counterweight hanging from the hinge point H0 (world, at cocked rest): the box centre is bh*0.62 below it.
    Mat 0 wood, 1 iron, 2 stone, 3 team cloth board."""
    import bmesh
    bm = bmesh.new()
    cz = H0.z - drop
    cy = H0.y
    RB["_box"](bm, 0, cy, cz, bw, bd, bh, 0)
    for f in (-0.34, 0.0, 0.34):                       # three iron hoops
        RB["_box"](bm, 0, cy, cz + f * bh, bw + 0.14, bd + 0.14, 0.16, 1)
    for sx in (-1, 1):                                  # the iron cheeks from the hinge down the box sides
        RB["_box"](bm, sx * (bw / 2 + 0.12), cy, (H0.z + cz + bh / 2) / 2 - 0.1, 0.12, 0.42, H0.z - (cz + bh / 2) + 0.7, 1)
    RB["_box"](bm, 0, cy, H0.z, bw + 0.5, 0.5, 0.5, 1)  # the hinge pin
    rng = np.random.default_rng(3)
    for i in range(9):                                  # stones heaped above the rim
        RB["_box"](bm, float(rng.uniform(-bw * 0.4, bw * 0.4)), cy + float(rng.uniform(-bd * 0.3, bd * 0.3)),
                   cz + bh / 2 + float(rng.uniform(0.05, 0.28)), float(rng.uniform(0.6, 0.95)), float(rng.uniform(0.6, 0.9)),
                   float(rng.uniform(0.4, 0.6)), 2)
    for sx in (-1, 1):                                  # the team board: a painted plank on each long side
        RB["_box"](bm, sx * (bw / 2 + 0.03), cy, cz + 0.12 * bh, 0.07, bd * 0.7, bh * 0.38, 3)
    obj = RB["_prop_object"](name, bm, ["wood", "iron", "ash", "team"])   # mat 2 = the stones (recoloured in main)
    obj["team_rgb"] = json.dumps(RB["TEAM_RGB"])
    return obj


def build_segment(name, length, radius, mat_names=("string",)):
    """A straight piece from the origin along +Y (bone-local scale along Y stretches it)."""
    import bmesh
    bm = bmesh.new()
    RB["_tube"](bm, [Vector((0, 0, 0)), Vector((0, length, 0))], [radius, radius], 0, sides=5)
    return RB["_prop_object"](name, bm, list(mat_names))


def build_pouch(name, radius):
    """The sling pouch (leather) with the stone ball in it (two objects: the pouch, and the stone alone so it can leave)."""
    import bmesh
    bm = bmesh.new()
    res = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=1.0)
    bmesh.ops.scale(bm, vec=(radius * 0.9, radius * 1.15, radius * 0.55), verts=res["verts"])
    for f in bm.faces:
        f.material_index = 0
    pouch = RB["_prop_object"](name + "_pouch", bm, ["leather"])
    bm2 = bmesh.new()
    res = bmesh.ops.create_uvsphere(bm2, u_segments=10, v_segments=8, radius=radius * 0.8)
    for f in bm2.faces:
        f.material_index = 0
    stone = RB["_prop_object"](name + "_stone", bm2, ["ash"])
    # grey stone: repaint the material
    for m in stone.data.materials:
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.29, 0.27, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    return pouch, stone


def build_pennon(name, h=2.0):
    import bmesh
    bm = bmesh.new()
    RB["_tube"](bm, [Vector((0, 0, 0)), Vector((0, 0, h))], [0.06, 0.045], 0, sides=5)
    top, hl, fl = h - 0.05, 0.75, 1.5
    v = [bm.verts.new(p) for p in ((0, 0.03, top), (0, fl, top - 0.16), (0, fl * 0.72, top - hl * 0.5),
                                    (0, fl, top - hl + 0.1), (0, 0.03, top - hl))]
    for f in ((0, 1, 2), (0, 2, 4), (2, 3, 4)):
        bm.faces.new([v[i] for i in f]).material_index = 1
    obj = RB["_prop_object"](name, bm, ["wood", "team"])
    obj["team_rgb"] = json.dumps(RB["TEAM_RGB"])
    return obj


def build_roller(name, length, r=0.34):
    """A log roller (the move clip: the engine is hauled on rollers; there are no wheels on the frame): along X, centred."""
    import bmesh
    bm = bmesh.new()
    RB["_tube"](bm, [Vector((-length / 2, 0, 0)), Vector((length / 2, 0, 0))], [r, r], 0, sides=8)
    return RB["_prop_object"](name, bm, ["bark"])


def build_plank(name, rng):
    import bmesh
    bm = bmesh.new()
    L = float(rng.uniform(1.5, 3.0))
    RB["_box"](bm, 0, 0, 0, float(rng.uniform(0.3, 0.5)), L, 0.16, 0)
    return RB["_prop_object"](name, bm, ["wood"])


# ---------------------------------------------------------------- the sling (rod pendulum on the arm tip, ground clamp)
def simulate_sling(tip_fn, t_end, dt, Ls, beta0, ground=0.25, release_t=None, release_beta_kick=0.0):
    """Returns arrays t, beta (angle of the pouch from the tip: 0 = toward +Y, positive turning up) for a free-swinging rod whose
    pivot follows tip_fn(t) -> (y, z). Clamped so the pouch never goes below `ground`. Semi-implicit Euler at dt/4."""
    n = int(round(t_end / dt))
    ts = np.arange(n + 1) * dt
    sub = 8
    h = dt / sub
    beta, om = beta0, 0.0
    out = [beta]
    P = [np.array(tip_fn(0.0))]
    for i in range(n):
        for s in range(sub):
            t = i * dt + s * h
            p0, p1, p2 = np.array(tip_fn(t - h)), np.array(tip_fn(t)), np.array(tip_fn(t + h))
            ap = (p2 - 2 * p1 + p0) / (h * h)
            tang = np.array([-math.sin(beta), math.cos(beta)])
            acc = (-G * math.cos(beta) - float(ap @ tang)) / Ls - 1.6 * om
            om += acc * h
            beta += om * h
            z = p1[1] + Ls * math.sin(beta)
            if z < ground:
                s_ = (ground - p1[1]) / Ls
                s_ = max(-1.0, min(1.0, s_))
                lo = math.asin(s_)
                # keep the rod on the side it was on (behind or in front of the tip)
                bnew = lo if math.cos(beta) >= 0 else math.pi - lo
                if (bnew - beta) * 1.0 != 0:
                    beta = bnew
                    om = 0.0 if om * (-1.0) < 0 or True else om
        out.append(beta)
    return ts, np.array(out)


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
    for o in new_o:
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
    # the trebuchet's own clip names: a copy of the crew clip each role plays in it
    for clip in CLIPS:
        if clip in acts:
            continue
        srcname = CREW_CLIP[role][clip]
        cp = acts[srcname].copy()
        cp.name = f"crew{i}_clip_{clip}"
        cp.use_fake_user = True
        acts[clip] = cp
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
    rng = np.random.default_rng(11)

    body, imgs = RB["import_textured"](os.path.abspath(a.body), "Body")
    body.data.transform(Matrix.Rotation(math.radians(a.yaw), 4, "Z"))
    lo, hi = RB["bounds"](body)
    if hi.x - lo.x > hi.y - lo.y:
        body.data.transform(Matrix.Rotation(math.radians(90), 4, "Z"))
    if a.flip:
        body.data.transform(Matrix.Rotation(math.radians(180), 4, "Z"))
    lo, hi = RB["bounds"](body)
    body.data.transform(Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)))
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
                for l in list(m.links):
                    mn = mat.node_tree.nodes.new("ShaderNodeMath")
                    mn.operation = "MINIMUM"
                    mn.inputs[1].default_value = a.metallic
                    mat.node_tree.links.new(l.from_socket, mn.inputs[0])
                    mat.node_tree.links.remove(l)
                    mat.node_tree.links.new(mn.outputs[0], m)
                m.default_value = min(m.default_value, a.metallic)
    V = RB["world_verts"](body).astype(np.float64)
    lo, hi = V.min(0), V.max(0)
    W, L, H = hi[0] - lo[0], hi[1] - lo[1], hi[2]
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    print(f"== trebuchet frame x{s:.3f}: {len(V)} verts, length {L:.2f} width {W:.2f} height {H:.2f}")

    # ---- the axle: the top of the two apexes (or --axle y,z)
    if a.axle:
        ay, az = [float(v) for v in a.axle.split(",")]
    else:
        top = z > 0.9 * H
        ay, az = float(np.median(y[top])), float(np.percentile(z, 99.5)) - 0.18
    A = Vector((0, ay, az))
    print(f"   axle at y {ay:+.2f}, z {az:.2f}")

    # ---- wheels: the low vertices at the four corners of the base, clustered front/back per side
    lab = np.array(["body"] * len(V), dtype=object)
    wheels = {}
    if not a.no_wheels:
        low = z < 0.16 * H
        xc = 0.0
        for side in ("L", "R"):
            outer = low & ((x - xc > 0.36 * W) if side == "L" else (x - xc < -0.36 * W))
            pts = V[outer]
            if len(pts) < 50:
                continue
            yf, yb = kmeans2(pts[:, 1])
            for end, yk in (("F", yf), ("B", yb)):
                cl = pts[np.abs(pts[:, 1] - yk) < 0.07 * L]
                if len(cl) < 20:
                    continue
                r = float(np.percentile(cl[:, 2], 99)) / 2
                yc = float((np.percentile(cl[:, 1], 1) + np.percentile(cl[:, 1], 99)) / 2)
                x0, x1 = float(np.percentile(cl[:, 0], 1)), float(np.percentile(cl[:, 0], 99))
                wheels[side + end] = {"c": (float((x0 + x1) / 2), yc, r), "x": (x0, x1), "r": r}
        for k, w in wheels.items():
            cx, cy, r = w["c"]
            x0, x1 = w["x"]
            pad = 0.01 * W
            sel = (x >= x0 - pad) & (x <= x1 + pad) & (np.hypot(y - cy, z - r) <= r * 1.05)
            lab[sel] = "wheel_" + k
            print(f"   wheel {k}: centre ({cx:+.2f},{cy:+.2f},{r:.2f}) r {r:.2f}, {int(sel.sum())} verts")
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.verts.ensure_lookup_table()
    cut = [f for f in bm.faces if len({lab[v.index] for v in f.verts}) > 1]
    bmesh.ops.delete(bm, geom=cut, context="FACES_ONLY")
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    print(f"   cut {len(cut)} faces along the wheel seams")

    # ---- the moving parts' geometry
    Ll = 1.07 * az
    Ls = Ll * 0.44
    wid = 0.62 * (W / 6.0 + 0.5) * 0.9
    psi0 = math.radians(PSI0)
    u0 = Vector((0, math.cos(psi0), math.sin(psi0)))
    arm_obj, eye = build_arm(A, u0, Ll, Ls, wid)
    H0 = A - u0 * (Ls - 0.15)                           # the hinge: the short end
    bw, bd, bh = 0.46 * W, 0.42 * az, 0.285 * az
    drop = 0.39 * az
    cw_obj = build_counterweight(H0, bw, bd, bh, drop)
    NS = 4                                              # sling segments
    sling_len = 0.5 * Ll
    sling_r = 0.09
    tip0 = A + u0 * Ll
    seg_objs = [build_segment(f"sling{i}", sling_len / NS, sling_r) for i in range(NS)]
    pouch_obj, stone_obj = build_pouch("pouch", 0.62)
    cable_obj = build_segment("cable", 1.0, 0.08)
    cable_obj["clips"] = "wind"
    pen = build_pennon("pennon", 2.2)
    NR = 5
    rollers = [build_roller(f"roller{i}", 0.9 * W) for i in range(NR)]
    for r_ in rollers:
        r_["prop"] = 1
        r_["clips"] = "move"
    NPL = 14
    planks = [build_plank(f"plank{i}", rng) for i in range(NPL)]
    for p in planks:
        p["prop"] = 1
        p["clips"] = "death"
    for o in [arm_obj, cw_obj, pouch_obj, stone_obj, cable_obj, pen] + seg_objs:
        o["prop"] = 1

    # ---- the procedural parts take the TRELLIS frame's weathered grey oak (the stock prop colours read bright tan beside it)
    TONE = {"wood": ((0.155, 0.125, 0.098, 1), 0.0, 0.9), "ash_lt": ((0.19, 0.155, 0.12, 1), 0.0, 0.9), "iron": ((0.085, 0.085, 0.09, 1), 0.35, 0.6),
            "string": ((0.42, 0.34, 0.21, 1), 0.0, 0.95), "leather": ((0.20, 0.14, 0.09, 1), 0.0, 0.85), "bark": ((0.17, 0.13, 0.095, 1), 0.0, 0.95)}
    for o in [arm_obj, cw_obj, pouch_obj, cable_obj, pen] + seg_objs + planks + rollers:
        for m_ in o.data.materials:
            kind = m_.name.rsplit("_", 1)[-1] if m_.name.endswith(("wood", "iron", "string", "leather", "bark")) else ("ash_lt" if m_.name.endswith("ash_lt") else None)
            if kind in TONE:
                col, met, rou = TONE[kind]
                bs = m_.node_tree.nodes["Principled BSDF"]
                bs.inputs["Base Color"].default_value = col
                bs.inputs["Metallic"].default_value = met
                bs.inputs["Roughness"].default_value = rou

    for m_ in cw_obj.data.materials:
        if m_.name.endswith("_ash"):
            bs = m_.node_tree.nodes["Principled BSDF"]
            bs.inputs["Base Color"].default_value = (0.30, 0.27, 0.22, 1)
            bs.inputs["Roughness"].default_value = 0.92
    for m_ in cw_obj.data.materials:
        if m_.name.endswith("_wood"):
            m_.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.20, 0.16, 0.12, 1)   # the box planks: a shade lighter than the beams
    # ---- armature (all non-hierarchical, bone orientation identity: rest tail along +Y)
    arm_d = bpy.data.armatures.new("Source")
    arm = bpy.data.objects.new("Source", arm_d)
    scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_d.edit_bones
    heads = {}

    def bone(name, h, parent="root", ln=0.5):
        b = eb.new(name)
        b.head, b.tail = Vector(h), Vector(h) + Vector((0, ln, 0))
        b.roll = 0.0
        if parent:
            b.parent = eb[parent]
        heads[name] = Vector(h)
    bone("root", (0, 0, 0), None)
    bone("body", (0, 0, 0.6 * H))
    for k, w in wheels.items():
        bone("wheel_" + k, (w["c"][0], w["c"][1], w["c"][2]))
    bone("arm", A)
    bone("cw", H0)
    for i in range(NS):
        bone(f"sling{i}", tip0)
    bone("pouch", tip0)
    bone("stone", tip0)
    bone("cable", (0, 0, 0))
    for i in range(NR):
        bone(f"roller{i}", (0, 0, 0.34))
    bone("pennon", (0, 0, 0))
    for i in range(NPL):
        bone(f"plank{i}", (0, 0, 0.5 * H))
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
    # place every part in the armature: each rides its own bone, kept at the world matrix it was authored in
    pen_at = Vector((0.0, float(np.median(y[z > 0.9 * H])), float(z.max()) - 0.08))
    RB["bone_parent"](arm_obj, arm, "arm", Matrix.Identity(4))
    RB["bone_parent"](cw_obj, arm, "cw", Matrix.Identity(4))
    for i, o in enumerate(seg_objs):
        RB["bone_parent"](o, arm, f"sling{i}", Matrix.Translation(tip0))
    RB["bone_parent"](pouch_obj, arm, "pouch", Matrix.Translation(tip0))
    RB["bone_parent"](stone_obj, arm, "stone", Matrix.Translation(tip0))
    RB["bone_parent"](cable_obj, arm, "cable", Matrix.Identity(4))
    RB["bone_parent"](pen, arm, "body", Matrix.Translation(pen_at))
    for i, p in enumerate(planks):
        RB["bone_parent"](p, arm, f"plank{i}", Matrix.Translation((0, 0, 0.5 * H)))
    for i, r_ in enumerate(rollers):
        RB["bone_parent"](r_, arm, f"roller{i}", Matrix.Translation((0, 0, 0.34)))

    # ---- the crew
    crew = []
    roles = dict(r.split("=", 1) for r in a.crew)
    if not a.no_crew:
        for i, (role, place) in enumerate(CREW):
            if role not in roles:
                sys.exit(f"--crew {role}=<rig.blend> missing")
            src_a, cbody, acts = append_crew(i, role, roles[role])
            crew.append((src_a, cbody, acts, place))
    ranges = {}
    for c in CLIPS:
        if crew:
            # the first crewman whose copy is the range's source action decides it
            fr = crew[0][2][RANGE_OF[c]].frame_range if RANGE_OF[c] in crew[0][2] else crew[0][2][c].frame_range
            ranges[c] = (int(round(fr[0])), int(round(fr[1])))
        else:
            ranges[c] = {"idle": (1, 73), "fire": (1, 73), "wind": (1, 29), "move": (1, 33), "death": (1, 41)}[c]
    print(f"   clip ranges {ranges}")

    # ---- engine clips
    arm.animation_data_create()

    def rest3(n):
        return Matrix.Identity(3)

    X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)

    def rotX(deg):
        return Quaternion((1, 0, 0), math.radians(deg))

    def rotAxis(axis, deg):
        return Quaternion(Vector(axis), math.radians(deg))

    def key(frame, pose):
        for pb in pbs:
            q, l, sc = (pose.get(pb.name) + (None,) * 3)[:3] if pb.name in pose else (None, None, None)
            pb.rotation_quaternion = q if q is not None else Quaternion()
            pb.location = l if l is not None else Vector()
            pb.scale = sc if sc is not None else Vector((1, 1, 1))
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            pb.keyframe_insert("location", frame=frame)
            pb.keyframe_insert("scale", frame=frame)

    def new_action(name, loop, impact=None):
        act = bpy.data.actions.new(f"clip_{name}")
        act.use_fake_user = True
        act["loop"] = bool(loop)
        if impact is not None:
            act["impact_phase"] = impact
        bind(arm, act)
        return act

    def hidden_planks():
        return {f"plank{i}": (None, Vector((0, 0, -0.5 * H - 60))) for i in range(NPL)}

    def at(clip, ph):
        f0, f1 = ranges[clip]
        return f0 + ph * (f1 - f0)

    HID = Vector((0.001, 0.001, 0.001))

    def arm_geom(psi_deg):
        """World positions for an arm angle: the tip, the hinge, the cable eye; and the arm bone's rotation."""
        d = math.radians(psi_deg - PSI0)
        R = Matrix.Rotation(d, 3, "X")
        return (A + R @ (tip0 - A), A + R @ (H0 - A), A + R @ (eye - A), rotX(psi_deg - PSI0), R)

    def pose_moving(psi_deg, beta, cw_ang, stone=True, cable_to=None, cw_extra=None):
        """Pose dict for the arm, counterweight, sling chain, pouch and stone at one instant. Angles in degrees (psi: long end from +Y;
        beta: sling direction from +Y in radians; cw_ang: the box's tilt about X in degrees, 0 = hanging plumb)."""
        tipw, hingew, eyew, qa, R = arm_geom(psi_deg)
        pose = {"arm": (qa, None, None)}
        q_cw = rotX(cw_ang)
        pose["cw"] = (q_cw, hingew - H0, None)
        seg = sling_len / NS
        p = Vector(tipw)
        for i in range(NS):
            # a segment is authored along +Y from tip0: turn it to the sling's direction and move its start to the chain
            ang = beta
            if i > 0:
                ang = beta
            d = Vector((0, math.cos(ang), math.sin(ang)))
            q = Vector((0, 1, 0)).rotation_difference(d)
            pose[f"sling{i}"] = (q, p - tip0, None)
            p = p + d * seg
        d = Vector((0, math.cos(beta), math.sin(beta)))
        q = Vector((0, 1, 0)).rotation_difference(d)
        pose["pouch"] = (q, p - tip0, None)
        pose["stone"] = (q, p - tip0 + d * 0.0 + Vector((0, 0, 0.22)), None if stone else HID)
        if cable_to is not None:
            eyev = eyew
            dv = eyev - cable_to
            ln = dv.length
            qd = Vector((0, 1, 0)).rotation_difference(dv.normalized())
            pose["cable"] = (qd, cable_to, Vector((1, ln, 1)))
        else:
            pose["cable"] = (None, Vector((0, 0, -80)), HID)
        return pose

    # the sling and the box for a given arm angle trajectory
    def psi_fire(t):
        """Degrees; piecewise smooth: cocked, then the swing, the overshoot and the settle (t in seconds)."""
        if t < 0:
            return PSI0
        # keyed against the 16 fire frames at 0.13 s: release (t = 0.65) at ~+62 degrees
        ks = [(0.0, PSI0), (0.13, PSI0 + 1.5), (0.26, PSI0 + 10), (0.39, PSI0 + 38), (0.52, 22.0), (0.65, 66.0), (0.78, 92.0),
              (0.91, 103.0), (1.04, 99.0), (1.17, 93.0), (1.30, 90.0), (1.56, 91.5), (1.82, 92.0), (2.08, 92.0)]
        for (t0, p0), (t1, p1) in zip(ks[:-1], ks[1:]):
            if t <= t1:
                f = (t - t0) / (t1 - t0)
                f = f * f * (3 - 2 * f) * 0.5 + f * 0.5
                return p0 + (p1 - p0) * f
        return ks[-1][1]

    def tip_of(psi_fn):
        def f(t):
            ps = math.radians(psi_fn(t))
            return (ay + Ll * math.cos(ps), az + Ll * math.sin(ps))
        return f

    FIRE_DUR = 2.08
    NF = 16
    # ---- sling for the fire clip
    ts, betas = simulate_sling(tip_of(psi_fire), FIRE_DUR + 0.2, 1.0 / 96, sling_len, BETA_HANG)

    def beta_fire(t):
        return float(np.interp(t, ts, betas))

    # box swing: it hangs plumb under the hinge; the arm's acceleration swings it a little (a damped pendulum, small)
    def cw_fire(t):
        d = psi_fire(t) - PSI0
        # the box leads then lags: a few degrees of swing damped away after the arm stops (t > 0.9)
        base = 14.0 * math.sin(math.radians(min(d, 90)) * 0.9) * (1 - smoothstep((t - 0.55) / 0.5))
        ring = 9.0 * math.exp(-(max(t - 0.78, 0)) * 2.0) * math.sin(max(t - 0.78, 0) * 7.0)
        return -(base * 0.6 + ring)

    def hidden_rollers():
        return {f"roller{i}": (None, Vector((0, 0, -80)), None) for i in range(NR)}

    def idle_pose(extra=0.0):
        p = pose_moving(PSI0, BETA_HANG, 0.0)
        p.update(hidden_planks())
        p.update(hidden_rollers())
        return p

    # idle: cocked and still, the box sways a hair
    new_action("idle", True)
    for ph in (0, 0.25, 0.5, 0.75, 1.0):
        pose = idle_pose()
        pose["cw"] = (rotX(0.5 * math.sin(2 * math.pi * ph)), pose["cw"][1], None)
        key(at("idle", ph), pose)

    # fire: impact at the release
    new_action("fire", False, impact=RELEASE_PHASE)
    for i in range(NF + 1):
        ph = i / NF
        t = ph * FIRE_DUR
        have_stone = i <= 5
        pose = pose_moving(psi_fire(t), beta_fire(t), cw_fire(t), stone=have_stone)
        pose.update(hidden_planks())
        # the frame rocks a hair at the release and the box landing
        if 4 <= i <= 6:
            pose["body"] = (rotX(-0.35), None, None)
        key(at("fire", ph), pose)
    # wind: the arm is drawn back down from the spent pose against the box; the cable from the windlass to the eye
    drum = Vector((0, ay + 0.34 * L * 0.9, 0.34 * H))
    new_action("wind", False)
    NW = 12
    psi_w = lambda f: PSI_UP + (PSI0 - PSI_UP) * smoothstep(f)
    # sling during the wind: simulate backward drag from the end state of the fire, blending to lying on the ground at the end
    tsw, betasw = simulate_sling(lambda t: tip_of(lambda tt: psi_w(tt / 2.8))(t), 2.8, 1.0 / 96, sling_len, float(betas[int(FIRE_DUR * 96)]))
    for i in range(NW + 1):
        ph = i / NW
        t = ph * 2.8
        b = float(np.interp(t, tsw, betasw))
        wrapped = ((b - BETA_HANG + math.pi) % (2 * math.pi)) - math.pi      # the sling comes to hang straight down well before the last sampled frame
        blend = smoothstep((ph - 0.45) / 0.4)
        b = BETA_HANG + wrapped * (1 - blend)
        st = ph > 0.78
        pose = pose_moving(psi_w(ph), b, 8.0 * math.sin(math.pi * ph) * 0.0, stone=st, cable_to=drum)
        pose["cw"] = (rotX(-3.0 * math.sin(math.pi * ph)), pose["cw"][1], None)
        pose.update(hidden_planks())
        key(at("wind", ph), pose)
    # move: wheels turn, the whole machine rocks a hair, the arm stays cocked
    new_action("move", True)
    for i in range(9):
        ph = i / 8
        pose = idle_pose()
        for k in wheels:
            pose[f"wheel_{k}"] = (rotX(-360 * ph * 0.5), None, None)
        sp = L / (NR - 1) * 0.92
        for j in range(NR):
            yy = ((j + ph) % NR) * sp - 0.5 * L
            vis = abs(yy) < 0.5 * L - 0.2
            pose[f"roller{j}"] = (rotX(ph * 360 * sp / (2 * math.pi * 0.34)), Vector((0, yy, 0.0)) , None if vis else HID)
        pose["body"] = (rotX(0.4 * math.sin(4 * math.pi * ph)), Vector((0, 0, 0.62 + 0.02 * abs(math.sin(4 * math.pi * ph)))), None)
        for nm in ("arm", "cw", "pouch", "stone", "pennon"):
            if nm in pose:
                q_, l_, s_ = pose[nm]
                pose[nm] = (q_, (l_ if l_ is not None else Vector()) + Vector((0, 0, 0.62)), s_)
        for i_ in range(NS):
            q_, l_, s_ = pose[f"sling{i_}"]
            pose[f"sling{i_}"] = (q_, l_ + Vector((0, 0, 0.62)), s_)
        sw = 1.2 * math.sin(4 * math.pi * ph)
        pose["cw"] = (rotX(sw), pose["cw"][1], None)
        key(at("move", ph), pose)
    for c in ("fire", "wind"):
        for fc in RB["action_fcurves"](bpy.data.actions[f"clip_{c}"]):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    # death: the frame breaks, the arm and the box come down, planks fly
    new_action("death", False)
    plank_end = []
    for i in range(NPL):
        ang = 2 * math.pi * i / NPL + rng.uniform(-0.3, 0.3)
        d = rng.uniform(0.45, 0.9) * max(W, L) * 0.6
        plank_end.append((math.cos(ang) * d, math.sin(ang) * d * 1.2, rng.uniform(0, 360), rng.uniform(-30, 30)))
    for i in range(13):
        ph = i / 12
        t = smoothstep(min(1, ph / 0.55))
        t2 = smoothstep(min(1, max(0, (ph - 0.05) / 0.5)))
        # the frame gives way: the box drops (the arm swings up and over, as in a shot, to a stand), the frame leans and sinks a hair
        psi = PSI0 + (84.0 - PSI0) * t2
        pose = pose_moving(psi, BETA_HANG + 0.5 * t2, -6 * math.sin(math.pi * t2) + 4 * t2, stone=ph < 0.3)
        # then the whole frame topples sideways about its low edge (every moving part turns with it, about the same pivot): the box, the arm and the
        # sling go over with the trestle; nothing dips below the ground (the bake's ground is the lowest body point of any clip)
        tt = smoothstep((ph - 0.22) / 0.62)
        Rt = rotAxis(Y, 72.0 * tt)
        Pv = Vector((0.5 * W, 0.0, 0.0))

        def topple(name, own):
            q0, d0, sc = own if len(own) == 3 else (own[0], own[1], None)
            h = heads[name]
            q0 = q0 if q0 is not None else Quaternion()
            d0 = d0 if d0 is not None else Vector()
            return (Rt @ q0, (Pv + Rt @ (h + d0 - Pv)) - h, sc)
        for nm in ["arm", "cw", "pouch", "stone"] + [f"sling{i_}" for i_ in range(NS)]:
            pose[nm] = topple(nm, pose[nm])
        pose["body"] = topple("body", (None, None, None))
        for k, w in wheels.items():
            if k[0] == "L":
                wt = smoothstep(min(1, max(0, (ph - 0.08) / 0.5)))
                pose[f"wheel_{k}"] = (rotAxis(Y, 70 * wt), Vector((0.8 * wt, 0, -w["r"] * 0.5 * wt)), None)
        for j, (ex, ey, spin, tilt) in enumerate(plank_end):
            pt = min(1, ph / 0.5)
            lift = 0.5 * H * math.sin(math.pi * pt) if pt < 1 else 0
            zz = 0.5 * H * (1 - pt) + 0.08 + lift - 0.5 * H
            pose[f"plank{j}"] = (rotAxis(Z, spin * pt) @ rotAxis(Y, tilt * pt), Vector((ex * pt, ey * pt, zz)), None)
        key(at("death", ph), pose)

    # ---- crew placement (object keys inside each crewman's own actions, as rig_siege.py)
    hx, hy = W / 2, L / 2
    for src_a, cbody, acts, place in crew:
        M0 = src_a.matrix_world.copy()
        src_a.rotation_mode = "QUATERNION"
        for c in CLIPS:
            act = acts[c]
            bind(src_a, act)
            xx, yy, yaw = place.get(c, place["idle"])
            Am = Matrix.Translation((xx * hx, yy * hy, 0)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
            f0, f1 = act.frame_range
            for f in (f0, f1):
                src_a.matrix_world = Am @ M0
                src_a.keyframe_insert("location", frame=f)
                src_a.keyframe_insert("rotation_quaternion", frame=f)
        bind(src_a, acts["idle"])

    # ---- diagnostics
    def bind_clip(c):
        bind(arm, bpy.data.actions[f"clip_{c}"])
        for src_a, _, acts, _ in crew:
            bind(src_a, acts[c])
    shown_all = [body, arm_obj, cw_obj, pouch_obj, stone_obj, pen] + seg_objs
    if a.diag:
        os.makedirs(os.path.dirname(a.diag) or ".", exist_ok=True)
        for c in CLIPS:
            bind_clip(c)
            for p in planks:
                p.hide_render = c != "death"
            cable_obj.hide_render = c != "wind"
            shown = shown_all + [cb for _, cb, _, _ in crew] + (planks if c == "death" else []) + (rollers if c == "move" else []) + ([cable_obj] if c == "wind" else [])
            for r_ in rollers:
                r_.hide_render = c != "move"
            n = {"idle": 4, "fire": 16, "wind": 12, "move": 6, "death": 8}[c]
            RB["diag_strip"](f"{a.diag}_{c}", shown, arm, bpy.data.actions[f"clip_{c}"], n, size=300)
        for p in planks:
            p.hide_render = False
        for r_ in rollers:
            r_.hide_render = False
        cable_obj.hide_render = False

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
