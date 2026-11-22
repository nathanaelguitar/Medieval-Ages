# SPDX-License-Identifier: GPL-3.0-or-later
"""Arcabuzeiro (arquebusier) v2 rig: rig_body.py plus procedural gear, a two-handed gun and a hook that
re-poses the arms of the idle / walk / attack clips with IK onto a keyed gun, without editing the shared
rig_body.py / video_to_clip.py:

    blender --background --python art/source/arquebusier/rig_arquebusier.py -- <rig_body.py arguments>

Loads art/pipeline/rig_body.py as a module (its trailing `main()` stripped), wraps build_prop() / parse_prop(),
patches video_to_clip.build_action (source text, one hook call + scale keys), then runs rig_body's main().

Prop kinds (all built in the body's world frame, parented to a bone at the base pose, pos=0 dir=0,1,0 edge=1,0,0):
  arquebus2  the gun: origin at the right hand's grip on the wrist of the stock, +Y to the muzzle, +X the lock
             side, +Z the top; straight comb butt, long fore-end, 8-sided barrel, matchlock lock, 3.1 units.
  morion     steel hat with a comb, an up-swept brim and rivets (bone Biped_head)
  bandolier  leather strap over the left shoulder to the right hip, front and back, with 12 wooden charges
  beltgear   belt, pouch, sheathed sword at the left hip
  sash       the team-colour cloth: waist sash with a hanging tail (material *_team)
The arms: the hand bone's frame IS the gun's frame in every pose, so the gun is one rigid prop; the right hand is
IK'd to the grip, the left to the fore-end (or to the pan / the bandolier while reloading). The arms are scaled
ARM_S (the stock biped's arms are short for a 1.3 m gun).
"""
import inspect
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PIPE = os.path.join(ROOT, "art", "pipeline")
sys.path.insert(0, PIPE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402

src_path = os.path.join(PIPE, "rig_body.py")
with open(src_path) as fh:
    src = fh.read()
tail = src.rstrip().rsplit("\n", 1)
assert tail[1].strip() == "main()", "rig_body.py no longer ends with main(); update this wrapper"
g = {"__name__": "rig_body", "__file__": src_path}
exec(compile(tail[0] + "\n", src_path, "exec"), g)

g["PROP_MATS"]["strap"] = ((0.15, 0.08, 0.04, 1), 0.0, 0.9)
g["PROP_MATS"]["charge"] = ((0.17, 0.10, 0.05, 1), 0.0, 0.85)
g["PROP_MATS"]["lockdark"] = ((0.06, 0.06, 0.065, 1), 0.0, 0.95)
g["PROP_MATS"]["sheath"] = ((0.10, 0.06, 0.04, 1), 0.0, 0.7)
g["PROP_MATS"]["hat"] = ((0.26, 0.26, 0.28, 1), 0.6, 0.5)

V = lambda *a: Vector(a)  # noqa: E731
ARM_S = float(os.environ.get("ARM_S", "1.18"))

# ------------------------------------------------------------------ keyed gun states
# off: grip point relative to the right shoulder joint (world axes, facing -Y); D: muzzle direction; S: lock side
# lg=(y, z): left hand on the gun, in gun-local fore-end coordinates;  lb=(x, y, z): left hand at a body point
# (relative to the right shoulder: bandolier, pan);  pR / pL: elbow pole vectors;  tw: chest twist (deg, - = left
# shoulder forward);  hy / hp: head yaw (+ = toward the figure's left) / pitch (+ = nods down)
STATES = {
    "ready": dict(off=V(0.16, -0.80, -0.55), D=V(0.30, -0.45, 0.84), S=V(-1, -0.7, 0), lg=(0.55, -0.12),
                  pR=V(-1, 0.3, -0.9), pL=V(0.6, 0.3, -1), tw=-12, hy=12, hp=0),
    "carry": dict(off=V(0.14, -0.85, -0.55), D=V(0.14, -0.78, 0.62), S=V(-1, -0.4, 0), lg=(0.5, -0.12),
                  pR=V(-1, 0.3, -0.9), pL=V(0.6, 0.3, -1), tw=-10, hy=10, hp=0),
    "aim": dict(off=V(0.20, -0.62, 0.06), D=V(0.10, -1.0, -0.005), S=V(-1, -0.12, 0), lg=(0.72, -0.13),
                pR=V(-1, 0.7, -0.15), pL=V(0.5, 0.3, -1), tw=-34, hy=34, hp=4),
    "fire": dict(off=V(0.20, -0.45, 0.08), D=V(0.10, -1.0, 0.12), S=V(-1, -0.12, 0), lg=(0.72, -0.13),
                 pR=V(-1, 0.7, -0.15), pL=V(0.5, 0.3, -1), tw=-34, hy=34, hp=2),
    "recoil": dict(off=V(0.20, -0.57, 0.05), D=V(0.10, -1.0, 0.04), S=V(-1, -0.12, 0), lg=(0.72, -0.13),
                   pR=V(-1, 0.7, -0.15), pL=V(0.5, 0.3, -1), tw=-30, hy=30, hp=3),
    "lower": dict(off=V(0.18, -0.78, -0.35), D=V(0.14, -0.85, 0.40), S=V(-1, -0.5, 0), lg=(0.55, -0.12),
                  pR=V(-1, 0.4, -0.7), pL=V(0.6, 0.3, -1), tw=-24, hy=22, hp=10),
    # reload: gun at the hip, muzzle up, left hand to the bandolier / the pan / the muzzle end (ram) / back
    "rl_a": dict(off=V(0.10, -0.80, -0.65), D=V(0.22, -0.55, 0.80), S=V(-1, -0.7, 0), lb=(-0.15, -0.60, -1.05),
                 pR=V(-1, 0.3, -0.9), pL=V(0.5, 0.3, -1), tw=-18, hy=12, hp=18),
    "rl_b": dict(off=V(0.10, -0.80, -0.65), D=V(0.22, -0.55, 0.80), S=V(-1, -0.7, 0), lg=(0.15, 0.30),
                 pR=V(-1, 0.3, -0.9), pL=V(0.6, 0.3, -1), tw=-20, hy=8, hp=26),
    "rl_c": dict(off=V(0.10, -0.78, -0.55), D=V(0.18, -0.30, 0.94), S=V(-1, -0.7, 0), lg=(0.95, -0.12),
                 pR=V(-1, 0.3, -0.9), pL=V(0.6, 0.3, -1), tw=-16, hy=12, hp=16),
    "rl_d": dict(off=V(0.14, -0.80, -0.58), D=V(0.26, -0.50, 0.82), S=V(-1, -0.7, 0), lg=(0.6, -0.12),
                 pR=V(-1, 0.3, -0.9), pL=V(0.6, 0.3, -1), tw=-12, hy=12, hp=4),
}
# timelines: (frame index of N, state); linear-smooth between neighbours, cyclic
TIMELINES = {
    "attack": (16, [(0, "ready"), (1, "ready:aim:0.45"), (2, "ready:aim:0.85"), (3, "aim"), (4, "aim"), (5, "aim"),
                    (6, "aim"), (7, "fire"), (8, "recoil"), (9, "lower"), (10, "carry"), (11, "rl_a"), (12, "rl_b"),
                    (13, "rl_c"), (14, "rl_d"), (15, "ready")]),
    "idle": (12, [(0, "ready")]),
    "walk": (12, [(0, "carry")]),
    "death": (12, [(0, "ready")]),
}


def smooth(t):
    return t * t * (3 - 2 * t)


def state_at(name, ph):
    """-> list of (weight, state name) for clip `name` at phase ph (cyclic)."""
    n, keys = TIMELINES[name]
    x = (ph % 1.0) * n
    for i, (fi, sn) in enumerate(keys):
        fj, sm = keys[(i + 1) % len(keys)]
        fj = fj + (n if i + 1 == len(keys) else 0)
        if fi <= x < fj or (i + 1 == len(keys) and x >= fi):
            t = smooth((x - fi) / max(fj - fi, 1e-9)) if len(keys) > 1 else 0.0
            return [(1 - t, sn), (t, sm)]
    return [(1.0, keys[0][1])]


def expand(sn):
    """'a:b:w' = w of the way from a to b -> [(1-w, a), (w, b)]"""
    if ":" in sn:
        a, b, w = sn.split(":")
        return [(1 - float(w), a), (float(w), b)]
    return [(1.0, sn)]


def weights(name, ph):
    acc = {}
    for w, sn in state_at(name, ph):
        for w2, s2 in expand(sn):
            acc[s2] = acc.get(s2, 0.0) + w * w2
    return acc


def gun_frame(D, S):
    y = Vector(D).normalized()
    x = Vector(S) - Vector(S).dot(y) * y
    x = x.normalized()
    z = x.cross(y).normalized()
    return x, y, z


def blend_gun(name, ph):
    """-> (D, S) blended for the clip phase (also for the prop's dir / edge)."""
    wts = weights(name, ph)
    D = sum((STATES[s]["D"].normalized() * w for s, w in wts.items()), Vector())
    S = sum((STATES[s]["S"].normalized() * w for s, w in wts.items()), Vector())
    return D.normalized(), S.normalized()


# ------------------------------------------------------------------ the IK hook (called from build_action)
_LOGGED = set()
MISS = {"max": 0.0}


def aim_bone(mw, pb, target_dir, dep):
    d = (mw @ pb.tail) - (mw @ pb.head)
    q = d.normalized().rotation_difference(Vector(target_dir).normalized())
    loc, rot, scl = (mw @ pb.matrix).decompose()
    pb.matrix = mw.inverted() @ Matrix.LocRotScale(loc, q @ rot, scl)
    dep()


def two_bone(mw, source, side, W, pole, dep, hand_rot):
    P = source.pose.bones
    arm, fore, hand = P[f"Biped_arm_{side}"], P[f"Biped_forearm_{side}"], P[f"Biped_hand_{side}"]
    Sj = mw @ arm.head
    a = ((mw @ arm.tail) - Sj).length
    b = ((mw @ fore.tail) - (mw @ fore.head)).length
    v = W - Sj
    d = v.length
    dmax = (a + b) * 0.998
    miss = max(0.0, d - dmax)
    MISS["max"] = max(MISS["max"], miss)
    d_c = min(max(d, abs(a - b) + 1e-3), dmax)
    u = v.normalized()
    x = (a * a - b * b + d_c * d_c) / (2 * d_c)
    h = math.sqrt(max(a * a - x * x, 0.0))
    perp = Vector(pole) - u * Vector(pole).dot(u)
    perp = perp.normalized() if perp.length > 1e-6 else Vector((0, 0, -1))
    E = Sj + u * x + perp * h
    Wc = Sj + u * d_c
    aim_bone(mw, arm, E - Sj, dep)
    aim_bone(mw, fore, Wc - (mw @ fore.head), dep)
    loc, rot, scl = (mw @ hand.matrix).decompose()
    hpos = mw @ fore.tail
    hand.matrix = mw.inverted() @ Matrix.LocRotScale(hpos, hand_rot, scl)
    dep()
    return miss


def arq_hook(name, source, f, F, mw, dep, rot, log):
    name = name[5:] if name.startswith("clip_") else name
    if name not in TIMELINES:
        return
    ph = f / F
    if name == "death":
        if ph > 0.07:
            return
        ph = 0.0
    wts = weights(name, ph)
    P = source.pose.bones
    tw = sum(STATES[s]["tw"] * w for s, w in wts.items())
    hy = sum(STATES[s]["hy"] * w for s, w in wts.items())
    hp = sum(STATES[s]["hp"] * w for s, w in wts.items())
    # chest twist, shared over the two spine bones; the head turns back toward the target
    rot(P["Biped_spine"], "Z", tw * 0.4)
    rot(P["Biped_spine1"], "Z", tw * 0.6)
    rot(P["Biped_head"], "Z", hy)
    if abs(hp) > 1e-6:
        rot(P["Biped_head"], "X", hp)
    for s in ("R", "L"):                                   # longer arms (own scale: arm s, forearm 1, hand 1/s)
        P[f"Biped_arm_{s}"].scale = (ARM_S, ARM_S, ARM_S)
        P[f"Biped_hand_{s}"].scale = (1 / ARM_S, 1 / ARM_S, 1 / ARM_S)
    dep()
    sh = mw @ P["Biped_arm_R"].head
    D, S = blend_gun(name, ph)
    X, Y, Z = gun_frame(D, S)
    off = sum((STATES[s]["off"] * w for s, w in wts.items()), Vector())
    if name == "idle":
        off = off + V(0, 0, 0.02 * math.sin(2 * math.pi * ph))
    Pg = sh + off
    G = lambda lx, ly, lz, X=X, Y=Y, Z=Z, Pg=Pg: Pg + X * lx + Y * ly + Z * lz  # noqa: E731
    # left hand target: each state's own spec in the blended gun frame, blended
    L = Vector()
    pR, pL = Vector(), Vector()
    for s, w in wts.items():
        st = STATES[s]
        if "lg" in st:
            Lw = G(0.0, st["lg"][0], st["lg"][1])
        else:
            Lw = sh + V(*st["lb"])
        L += Lw * w
        pR += st["pR"] * w
        pL += st["pL"] * w
    hand_rot = Matrix(((X.x, Y.x, Z.x), (X.y, Y.y, Z.y), (X.z, Y.z, Z.z))).to_quaternion()
    WR = Pg - Y * 0.105                                    # the wrist: the gun origin sits half-way along the hand
    mR = two_bone(mw, source, "R", WR, pR, dep, hand_rot)
    mL = two_bone(mw, source, "L", L - Y * 0.105, pL, dep, hand_rot)
    key = (name, f)
    if key not in _LOGGED and f % max(1, F // 16) == 0:
        _LOGGED.add(key)
        log(f"   arq {name} f{f} ph{ph:.3f}: reach miss R {mR:.2f} L {mL:.2f}  grip {tuple(round(c, 2) for c in Pg)}")


def patch_build_action():
    import video_to_clip as vtc
    s = inspect.getsource(vtc.build_action)
    a = "        hip.matrix = mw.inverted() @ Matrix.Translation((0, float(dy[f]), float(dz[f]))) @ mw @ hip.matrix\n        dep_update()\n"
    assert a in s
    s = s.replace(a, a + "        ARQ_HOOK(name, source, f, F, mw, dep_update, rotate_world, log)\n")
    b = "rec[b].append((tuple(pb.location), tuple(pb.rotation_quaternion)))"
    assert b in s
    s = s.replace(b, "rec[b].append((tuple(pb.location), tuple(pb.rotation_quaternion), tuple(pb.scale)))")
    c = '(("location", 3, 0), ("rotation_quaternion", 4, 1))'
    assert c in s
    s = s.replace(c, '(("location", 3, 0), ("rotation_quaternion", 4, 1), ("scale", 3, 2))')
    vtc.ARQ_HOOK = arq_hook
    exec(compile(s, vtc.__file__, "exec"), vtc.__dict__)


patch_build_action()

# ------------------------------------------------------------------ props
_orig_build_prop = g["build_prop"]
_orig_parse_prop = g["parse_prop"]
_BODY = {}


def body_verts():
    if "v" not in _BODY:
        ob = bpy.data.objects["Body"]
        M = ob.matrix_world
        arr = np.array([(M @ v.co)[:] for v in ob.data.vertices])
        _BODY["v"] = arr
    return _BODY["v"]


def surf(x, z, side="front", win=0.11):
    """Body surface y at (x, z): front (-Y) or back (+Y), torso only."""
    v = body_verts()
    m = (np.abs(v[:, 0] - x) < win) & (np.abs(v[:, 2] - z) < win) & (np.abs(v[:, 0]) < 0.68)
    if m.sum() < 4:
        m = (np.abs(v[:, 0] - x) < 2 * win) & (np.abs(v[:, 2] - z) < 2 * win) & (np.abs(v[:, 0]) < 0.7)
    ys = v[m, 1]
    return float(np.percentile(ys, 4)) if side == "front" else float(np.percentile(ys, 96))


def torso_ellipse(z):
    v = body_verts()
    m = (np.abs(v[:, 2] - z) < 0.06) & (np.abs(v[:, 0]) < 0.68)
    xs, ys = v[m, 0], v[m, 1]
    return ((np.percentile(xs, 3) + np.percentile(xs, 97)) / 2, (np.percentile(ys, 3) + np.percentile(ys, 97)) / 2,
            (np.percentile(xs, 97) - np.percentile(xs, 3)) / 2, (np.percentile(ys, 97) - np.percentile(ys, 3)) / 2)


def bone_head_world(bone):
    """World head of a Rig bone at the base pose (frame 1 of the first clip), as rig_body places un-timed props."""
    scene = bpy.context.scene
    src_o, rig = bpy.data.objects["Source"], bpy.data.objects["Rig"]
    act = bpy.data.actions["clip_base"]
    src_o.animation_data.action = act
    if hasattr(src_o.animation_data, "action_slot"):
        slots = list(getattr(act, "slots", []))
        if slots:
            src_o.animation_data.action_slot = slots[0]
    scene.frame_set(1)
    bpy.context.view_layer.update()
    return rig.matrix_world @ rig.pose.bones[bone].head


def loft(bm, rings, mat, caps=True):
    n = len(rings[0])
    faces = []
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(n):
            faces.append(bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k])))
    if caps:
        faces.append(bm.faces.new(rings[0][::-1]))
        faces.append(bm.faces.new(rings[-1]))
    for f in faces:
        f.material_index = mat
    return faces


def build_arquebus2(name, size):
    import bmesh
    _box, _tube, _prop_object = g["_box"], g["_tube"], g["_prop_object"]
    bm = bmesh.new()
    k = (size or 3.1) / 3.1
    P = lambda x, y, z: Vector((x * k, y * k, z * k))  # noqa: E731
    WOOD, IRON, BRASS, LOCK = 0, 1, 2, 3
    zb = 0.17                                                  # barrel axis
    # stock + fore-end: rectangular sections (y, ztop, zbottom, halfwidth); straight comb, flared butt, long fore-end
    secs = [(-0.66, 0.15, -0.24, 0.075), (-0.52, 0.135, -0.14, 0.065), (-0.30, 0.125, -0.085, 0.058),
            (-0.08, 0.12, -0.10, 0.058), (0.10, 0.12, -0.07, 0.062), (0.30, 0.12, -0.05, 0.068),
            (0.9, 0.115, -0.035, 0.066), (1.55, 0.11, -0.02, 0.058), (1.68, 0.10, -0.01, 0.05)]
    rings = [[P(-hw, y, zt), P(hw, y, zt), P(hw, y, zbt), P(-hw, y, zbt)] for (y, zt, zbt, hw) in secs]
    rings = [[bm.verts.new(v) for v in r] for r in rings]
    loft(bm, rings, WOOD)
    _box(bm, 0, -0.665 * k, -0.04 * k, 0.16 * k, 0.03 * k, 0.40 * k, BRASS)          # butt plate
    # barrel: octagonal, thicker at the breech, flared at the muzzle
    _tube(bm, [P(0, -0.02, zb), P(0, 0.9, zb), P(0, 1.7, zb), P(0, 2.38, zb), P(0, 2.45, zb)],
          [0.092 * k, 0.082 * k, 0.074 * k, 0.074 * k, 0.098 * k], IRON, sides=8)
    for yy in (0.72, 1.18, 1.62):                               # barrel bands
        _tube(bm, [P(0, yy - 0.03, zb - 0.01), P(0, yy + 0.03, zb - 0.01)], [0.115 * k, 0.115 * k], IRON, sides=8)
    _box(bm, 0, 2.36 * k, (zb + 0.095) * k, 0.03 * k, 0.05 * k, 0.05 * k, IRON)          # front sight
    # ramrod under the barrel, in a groove of the fore-end
    _tube(bm, [P(0, 0.35, 0.095), P(0, 1.85, 0.095)], [0.02 * k, 0.02 * k], WOOD, sides=4)
    # lock on the +X side: plate, S serpentine, slow match, flash pan with its cover
    _box(bm, 0.083 * k, 0.0, 0.085 * k, 0.03 * k, 0.5 * k, 0.17 * k, IRON)
    ser = [P(0.115, -0.08, 0.15), P(0.115, 0.05, 0.25), P(0.115, -0.05, 0.33), P(0.115, 0.03, 0.40)]
    _tube(bm, ser, [0.04 * k] * len(ser), LOCK, sides=5)
    match = [P(0.115, 0.03, 0.40), P(0.115, 0.12, 0.44), P(0.115, 0.24, 0.44), P(0.115, 0.31, 0.48)]
    _tube(bm, match, [0.03 * k] * len(match), LOCK, sides=4)
    _box(bm, 0.115 * k, 0.33 * k, 0.49 * k, 0.05 * k, 0.05 * k, 0.05 * k, BRASS)
    _box(bm, 0.105 * k, 0.28 * k, 0.185 * k, 0.1 * k, 0.24 * k, 0.05 * k, IRON)          # flash pan
    _box(bm, 0.105 * k, 0.28 * k, 0.225 * k, 0.1 * k, 0.16 * k, 0.03 * k, BRASS)         # its cover
    tg = [P(0, -0.12, -0.08), P(0, 0.0, -0.20), P(0, 0.20, -0.21), P(0, 0.30, -0.07)]     # trigger guard
    _tube(bm, tg, [0.028 * k] * len(tg), IRON, sides=4)
    return _prop_object(name, bm, ["walnut", "barrel", "brass", "lockdark"])


def build_morion(name):
    import bmesh
    _tube, _box, _prop_object = g["_tube"], g["_box"], g["_prop_object"]
    H = bone_head_world("Biped_head")
    W = lambda x, y, z: Vector((x, y, z)) - H  # noqa: E731
    bm = bmesh.new()
    cy = -0.075
    ZB = 3.93
    prof = [(ZB - 0.02, 0.305, 0.345), (ZB + 0.05, 0.305, 0.345), (ZB + 0.15, 0.295, 0.335), (ZB + 0.25, 0.265, 0.305),
            (ZB + 0.34, 0.20, 0.24), (ZB + 0.41, 0.11, 0.13), (ZB + 0.445, 0.02, 0.025)]
    n = 14
    rings = [[bm.verts.new(W(rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n), z)) for i in range(n)]
             for (z, rx, ry) in prof]
    loft(bm, rings, 0, caps=False)
    bm.faces.new(rings[0][::-1]).material_index = 0
    # brim: an annulus swept up at the front and back (the morion's boat shape)
    inner = [bm.verts.new(W(0.30 * math.cos(2 * math.pi * i / 20), cy + 0.34 * math.sin(2 * math.pi * i / 20), ZB))
             for i in range(20)]
    outer = [bm.verts.new(W(0.44 * math.cos(2 * math.pi * i / 20), cy + 0.56 * math.sin(2 * math.pi * i / 20),
                            ZB - 0.02 + 0.17 * math.sin(2 * math.pi * i / 20) ** 2)) for i in range(20)]
    for i in range(20):
        bm.faces.new((inner[i], inner[(i + 1) % 20], outer[(i + 1) % 20], outer[i])).material_index = 0
    # comb: a thin ridge along the crown, front to back
    ridge = []
    for yy in np.linspace(-0.40, 0.25, 9):
        t = (yy - cy) / 0.37
        zc = ZB + 0.445 * max(0.0, 1 - t * t) ** 0.55 + 0.02
        ridge.append(W(0.0, yy, zc + 0.07 * max(0.0, 1 - t * t) ** 0.5 + 0.015))
    _tube(bm, ridge, [0.03] * len(ridge), 0, sides=4)
    for i in range(5):                                       # rivets along the band
        a = math.radians(-70 + i * 35)
        _box(bm, *W(0.32 * math.cos(a + math.pi), cy + 0.36 * math.sin(a + math.pi), ZB + 0.06), 0.045, 0.045, 0.045, 1)
        _box(bm, *W(0.32 * math.cos(a), cy + 0.36 * math.sin(a), ZB + 0.06), 0.045, 0.045, 0.045, 1)
    return _prop_object(name, bm, ["hat", "brass"])


def build_bandolier(name):
    import bmesh
    _tube, _box, _prop_object = g["_tube"], g["_box"], g["_prop_object"]
    H = bone_head_world("Biped_spine1")
    W = lambda x, y, z: Vector((x, y, z)) - H  # noqa: E731
    bm = bmesh.new()
    A = (0.40, 3.42)
    B = (-0.50, 2.22)
    pts_xz = [(A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t) for t in np.linspace(0, 1, 9)]

    def ribbon(side, off):
        sgn = -1 if side == "front" else 1
        row = [(x, surf(x, z, side) + sgn * off, z) for x, z in pts_xz]
        wv = Vector((pts_xz[0][1] - pts_xz[-1][1], 0, pts_xz[-1][0] - pts_xz[0][0])).normalized() * 0.075
        left = [bm.verts.new(W(x + wv.x, y, z + wv.z)) for x, y, z in row]
        right = [bm.verts.new(W(x - wv.x, y, z - wv.z)) for x, y, z in row]
        for i in range(len(row) - 1):
            bm.faces.new((left[i], left[i + 1], right[i + 1], right[i])).material_index = 0
        return row
    front = ribbon("front", 0.035)
    back = ribbon("back", 0.035)
    # over the shoulder, front to back
    top = [W(0.40, front[0][1], 3.42), W(0.44, 0.0, 3.56), W(0.40, back[0][1], 3.42)]
    _tube(bm, top, [0.05, 0.05, 0.05], 0, sides=4)
    # twelve charges (the twelve apostles) hung on the strap's lower two thirds, a short cord each
    nch = 12
    for i in range(nch):
        t = 0.28 + 0.70 * i / (nch - 1)
        x = A[0] + (B[0] - A[0]) * t
        z = A[1] + (B[1] - A[1]) * t
        ln = 0.30 + 0.05 * (i % 2)
        zc = z - 0.08 - ln / 2
        y = surf(x, zc, "front") - 0.075 - 0.025 * (i % 2)
        _tube(bm, [W(x, y, zc + ln / 2), W(x, y, zc - ln / 2)], [0.062, 0.062], 1, sides=6)
        _tube(bm, [W(x, y, zc + ln / 2 + 0.05), W(x, y, zc + ln / 2)], [0.03, 0.03], 2, sides=5)
        _tube(bm, [W(x, y + 0.03, z), W(x, y, zc + ln / 2 + 0.05)], [0.012, 0.012], 0, sides=3)
    return _prop_object(name, bm, ["strap", "charge", "brass"])


def belt_ring(bm, W, z, grow, h, mat, n=20):
    cx, cy, rx, ry = torso_ellipse(z)
    rings = []
    for zz in (z - h / 2, z + h / 2):
        rings.append([bm.verts.new(W(cx + (rx + grow) * math.cos(2 * math.pi * i / n), cy + (ry + grow) * math.sin(2 * math.pi * i / n), zz))
                      for i in range(n)])
    loft(bm, rings, mat, caps=False)
    return cx, cy, rx, ry


def build_beltgear(name):
    import bmesh
    _tube, _box, _prop_object = g["_tube"], g["_box"], g["_prop_object"]
    H = bone_head_world("Biped_spine")
    W = lambda x, y, z: Vector((x, y, z)) - H  # noqa: E731
    bm = bmesh.new()
    zb = 2.30
    cx, cy, rx, ry = belt_ring(bm, W, zb, 0.03, 0.10, 0)
    # buckle + pouch on the front left, sword hung at the left hip, scabbard sweeping back
    _box(bm, *W(cx, cy - ry - 0.04, zb), 0.09, 0.03, 0.10, 1)
    px = cx + 0.30
    _box(bm, *W(px, cy - ry - 0.07, zb - 0.16), 0.22, 0.12, 0.24, 0)
    _box(bm, *W(px, cy - ry - 0.07, zb - 0.06), 0.24, 0.13, 0.05, 0)
    hx = cx + rx + 0.07
    sc = [W(hx, cy - 0.10, zb - 0.05), W(hx + 0.04, cy + 0.20, zb - 0.45), W(hx + 0.06, cy + 0.50, zb - 0.72)]
    _tube(bm, sc, [0.045, 0.04, 0.035], 3, sides=5)
    _tube(bm, [W(hx + 0.06, cy + 0.46, zb - 0.66), W(hx + 0.065, cy + 0.53, zb - 0.76)], [0.05, 0.05], 2, sides=5)
    hilt = [W(hx, cy - 0.10, zb - 0.05), W(hx - 0.01, cy - 0.2, zb + 0.12)]
    _tube(bm, hilt, [0.03, 0.03], 1, sides=5)
    _box(bm, *W(hx - 0.01, cy - 0.17, zb + 0.06), 0.22, 0.04, 0.04, 1)                       # cross guard
    _box(bm, *W(hx - 0.012, cy - 0.21, zb + 0.15), 0.06, 0.06, 0.06, 2)                      # pommel
    return _prop_object(name, bm, ["leather", "iron", "brass", "sheath"])


def build_sash(name):
    import bmesh
    _prop_object = g["_prop_object"]
    H = bone_head_world("Biped_spine")
    W = lambda x, y, z: Vector((x, y, z)) - H  # noqa: E731
    bm = bmesh.new()
    zs = 2.47
    cx, cy, rx, ry = belt_ring(bm, W, zs, 0.055, 0.20, 0)
    # knot + hanging tail on the right front
    kx, ky = cx - 0.34, cy - ry - 0.07
    quad = lambda *p: bm.faces.new([bm.verts.new(W(*q)) for q in p]).__setattr__("material_index", 0)  # noqa: E731
    for dx, ln in ((0.0, 0.62), (0.13, 0.5)):
        x0 = kx + dx
        quad((x0 - 0.06, ky, zs - 0.08), (x0 + 0.06, ky, zs - 0.08), (x0 + 0.08, ky - 0.04, zs - 0.08 - ln),
             (x0 - 0.08, ky - 0.04, zs - 0.08 - ln))
        quad((x0 - 0.06, ky, zs - 0.08), (x0 - 0.08, ky - 0.04, zs - 0.08 - ln), (x0 + 0.08, ky - 0.04, zs - 0.08 - ln),
             (x0 + 0.06, ky, zs - 0.08))
    return _prop_object(name, bm, ["team"])


def ensure_wool():
    """Grey-wool shading for the body, once: a per-vertex weight (rest pose: torso / arms / breeches 1, head, hands and
    boots 0) feeds a Mix in the body material between the texture colour and a desaturated, gamma-lifted copy."""
    if _BODY.get("wool"):
        return
    _BODY["wool"] = True
    ob = bpy.data.objects["Body"]
    me = ob.data
    v = body_verts()
    z, ax = v[:, 2], np.abs(v[:, 0])

    def sm(lo, hi, x):
        t = np.clip((x - lo) / (hi - lo), 0, 1)
        return t * t * (3 - 2 * t)
    w = sm(1.0, 1.4, z) * (1 - sm(3.30, 3.50, z))
    w *= np.where(z < 3.1, 1 - sm(0.90, 1.08, ax), 1.0)
    # the cannoneer body carries a sword + scabbard on the left hip whose vertices got bound to the left FINGER bone
    # (nearest-bone weights at the A-pose); with a two-handed gun the hand leaves the hip and drags the blade up beside
    # the head. Re-bind every finger / hand vertex that is nowhere near a hand (|x| < 0.85) to the hip.
    hips = ob.vertex_groups["Biped_hip"]
    vg = {g.index: g.name for g in ob.vertex_groups}
    handish = ("finger", "fingertip", "hand")
    moved = 0
    for i, vtx in enumerate(me.vertices):
        if abs(v[i, 0]) < 0.85 and vtx.groups:
            top = max(vtx.groups, key=lambda x: x.weight)
            if vg[top.group].split("_")[1] in handish:
                for gg in list(vtx.groups):
                    ob.vertex_groups[gg.group].remove([i])
                hips.add([i], 1.0, "REPLACE")
                moved += 1
    print(f"   sword verts rebound to the hip: {moved}")
    attr = me.attributes.new("woolw", "FLOAT", "POINT")
    attr.data.foreach_set("value", w.astype(np.float32))
    mat = me.materials[0]
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    link = next(l for l in nt.links if l.to_node == bsdf and l.to_socket.name == "Base Color")
    src_out = link.from_socket
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = float(os.environ.get("WOOL_SAT", "0.5"))
    gam = nt.nodes.new("ShaderNodeGamma")
    gam.inputs["Gamma"].default_value = float(os.environ.get("WOOL_GAMMA", "0.65"))
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_type = "GEOMETRY"
    at.attribute_name = "woolw"
    nt.links.new(src_out, hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], gam.inputs["Color"])
    nt.links.new(at.outputs["Fac"], mix.inputs[0])
    nt.links.new(src_out, mix.inputs[6])
    nt.links.new(gam.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    print(f"   wool shading: {int((w > 0.5).sum())}/{len(w)} vertices in the wool zone")


def matte(obj, keep=("hat", "barrel", "walnut", "brass")):
    """Thin rods / straps glinted white in the sun: dull every prop material except steel, barrel, walnut, brass."""
    for m in obj.data.materials:
        if m and not any(m.name.endswith("_" + k) for k in keep) and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    for nm in ("Specular IOR Level", "Specular"):
                        if nm in n.inputs:
                            n.inputs[nm].default_value = 0.05
    return obj


def build_prop(kind, name, size=None, opts=None):
    return matte(_build_prop(kind, name, size, opts))


def _build_prop(kind, name, size=None, opts=None):
    ensure_wool()
    if kind == "arquebus2":
        return build_arquebus2(name, size)
    if kind == "morion":
        return build_morion(name)
    if kind == "bandolier":
        return build_bandolier(name)
    if kind == "beltgear":
        return build_beltgear(name)
    if kind == "sash":
        return build_sash(name)
    return _orig_build_prop(kind, name, size, opts)


def parse_prop(spec):
    d = _orig_parse_prop(spec)
    if "gunat" in d:                                   # dir / edge from the keyed gun at clip:phase
        clip, ph = d["gunat"].split(":")
        D, S = blend_gun(clip, float(ph))
        d["dir"] = "%.5f,%.5f,%.5f" % tuple(D)
        d["edge"] = "%.5f,%.5f,%.5f" % tuple(S)
    return d


g["build_prop"] = build_prop
g["parse_prop"] = parse_prop
g["main"]()
