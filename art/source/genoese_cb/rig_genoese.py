# SPDX-License-Identifier: GPL-3.0-or-later
"""rig_body.py with the Genoese pavise, without editing the shared rig_body.py (same pattern as rig_condottiero.py):

    blender --background --python art/source/genoese_cb/rig_genoese.py -- <rig_body.py arguments>

Adds:
  prop kind `pavise`   a procedural pavise (size= height in rig units, w= width, stake=1|0, stakex=).
                       Local frame: origin at the centre of the base, +Y up the board, +X across, the painted
                       face (ridge + red cross) toward local +Z, the plank back and the hinged stake toward -Z.
                       Planted: dir=0,0,1 edge=1,0,0 puts the face toward world -Y (the way the unit shoots).
                       Slung on the back: edge=-1,0,0 puts the face toward world +Y (away from the unit's front).
  drop_prop override   for a prop named pav_down: it stays planted at plant=x,y,z until the phase and then tips
                       forward over its base (ease-in, a small settle) to lie face down.
  anim=atk|idle        crossbow props that live in world space on the pavise rim; keyed per frame after
                       rig_body has finished (recoil on the shot, the crank, the head-down reload).
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PIPE = os.path.join(ROOT, "art", "pipeline")
sys.path.insert(0, PIPE)

src_path = os.path.join(PIPE, "rig_body.py")
with open(src_path) as fh:
    src = fh.read()
tail = src.rstrip().rsplit("\n", 1)
assert tail[1].strip() == "main()", "rig_body.py no longer ends with main(); update this wrapper"
g = {"__name__": "rig_body", "__file__": src_path}
exec(compile(tail[0] + "\n", src_path, "exec"), g)

g["PROP_MATS"].update({
    "pav_cream": ((0.60, 0.50, 0.34, 1), 0.0, 0.85),
    "pav_red": ((0.34, 0.03, 0.025, 1), 0.0, 0.8),
    "pav_iron": ((0.15, 0.125, 0.105, 1), 0.0, 0.6),
    "pav_wood": ((0.30, 0.18, 0.09, 1), 0.0, 0.8),
    "pav_leather": ((0.20, 0.11, 0.06, 1), 0.0, 0.8),
})
_orig_build_prop = g["build_prop"]
_orig_drop = g["drop_prop"]


def build_pavise(size, opts):
    import bmesh
    from mathutils import Vector
    _box, _tube, _prop_object = g["_box"], g["_tube"], g["_prop_object"]
    H = size or 2.7
    W = float(opts.get("w", 1.7)) if opts else 1.7
    T = 0.12                      # board thickness
    R = 0.11                      # ridge height
    rm = 0.09                     # iron rim width
    rc = 0.30                     # corner radius
    b = 0.14                      # half width of the red bars
    zc = 0.60 * H                 # centre of the cross arm
    hw = W / 2
    xs = sorted({-hw, -(hw - rc), -(hw - rm), -b, 0.0, b, hw - rm, hw - rc, hw})
    zs = sorted({0.0, rm, zc - b, zc + b, H - rc, H - rm, H})
    zs = [z for z in zs]
    bm = bmesh.new()

    def front_z(x):
        return R * (1 - abs(x) / hw)

    def corner(x, z):
        cx = (hw - rc) * (1 if x > 0 else -1)
        cz = H - rc
        if abs(x) > hw - rc + 1e-9 and z > cz + 1e-9:
            dx, dz = x - cx, z - cz
            d = math.hypot(dx, dz)
            m = max(abs(dx), abs(dz))
            if d > 1e-9:
                return cx + dx * m / d, cz + dz * m / d
        return x, z

    nx, nz = len(xs), len(zs)
    P = {}
    for i, x in enumerate(xs):
        for j, z in enumerate(zs):
            px, pz = corner(x, z)
            P[i, j] = (px, pz)
    fv = {(i, j): bm.verts.new(Vector((P[i, j][0], P[i, j][1], front_z(xs[i])))) for i in range(nx) for j in range(nz)}
    bv = {(i, j): bm.verts.new(Vector((P[i, j][0], P[i, j][1], -T))) for i in range(nx) for j in range(nz)}
    for i in range(nx - 1):
        for j in range(nz - 1):
            cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
            ring = abs(cx) > hw - rm or cz < rm or cz > H - rm
            qx = (hw - rc) * (1 if cx > 0 else -1)
            if abs(cx) > hw - rc and cz > H - rc:
                ring = max(abs(cx - qx), abs(cz - (H - rc))) > rc - rm
            if ring:
                mat = 2
            elif abs(cx) < b or abs(cz - zc) < b:
                mat = 1
            else:
                mat = 0
            f = bm.faces.new((fv[i, j], fv[i + 1, j], fv[i + 1, j + 1], fv[i, j + 1]))
            f.material_index = mat
            f2 = bm.faces.new((bv[i, j], bv[i, j + 1], bv[i + 1, j + 1], bv[i + 1, j]))
            f2.material_index = 3
    per = ([(i, 0) for i in range(nx)] + [(nx - 1, j) for j in range(1, nz)]
           + [(i, nz - 1) for i in range(nx - 2, -1, -1)] + [(0, j) for j in range(nz - 2, 0, -1)])
    for k in range(len(per)):
        a, c = per[k], per[(k + 1) % len(per)]
        bm.faces.new((fv[a], fv[c], bv[c], bv[a])).material_index = 2
    # back: two iron straps, a leather grip block and a loose strap
    _box(bm, 0, H * 0.84, -T - 0.025, W - 0.2, 0.2, 0.05, 2)
    _box(bm, 0, H * 0.16, -T - 0.025, W - 0.2, 0.2, 0.05, 2)
    _box(bm, W * 0.27, H * 0.5, -T - 0.07, 0.16, 0.5, 0.12, 4)
    _box(bm, -W * 0.30, H * 0.52, -T - 0.03, 0.1, 1.1, 0.04, 4)
    if opts is None or opts.get("stake", "1") != "0":
        sx = float(opts.get("stakex", -0.5)) if opts else -0.5
        top = Vector((sx, H * 0.80, -T - 0.07))
        foot = Vector((sx, 0.03, -T - 0.85))
        _tube(bm, [top, (top + foot) / 2, foot], [0.075, 0.075, 0.06], 3, sides=4)
        _box(bm, sx, H * 0.80, -T - 0.05, 0.26, 0.2, 0.08, 2)       # hinge plate
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _prop_object("pavise", bm, ["pav_cream", "pav_red", "pav_iron", "pav_wood", "pav_leather"])


def build_prop(kind, name, size=None, opts=None):
    if kind == "pavise":
        obj = build_pavise(size, opts)
    else:
        obj = _orig_build_prop(kind, name, size, opts)
    if opts:
        for k in ("anim", "plant", "anchor", "apos", "adir", "aedge"):
            if k in opts:
                obj[k] = opts[k]
    return obj


def vec3(s):
    return tuple(float(x) for x in s.split(","))


def drop_prop(obj, rig, act, bind, phase, rest_pos, rest_dir, rest_edge, fall_s):
    if "plant" not in obj:
        return _orig_drop(obj, rig, act, bind, phase, rest_pos, rest_dir, rest_edge, fall_s)
    import bpy
    from mathutils import Matrix, Vector
    scene = bpy.context.scene
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    fr = f0 + phase * (f1 - f0)
    dur = max(1.0, fall_s * scene.render.fps)
    p = Vector(vec3(obj["plant"]))
    M0 = g["basis_matrix"](p, (0, 0, 1), (1, 0, 0))
    ys = [v.co for v in obj.data.vertices]
    obj.parent = rig
    obj.parent_type = "OBJECT"
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.rotation_mode = "QUATERNION"
    for f in range(f0, f1 + 1):
        t = min(1.0, max(0.0, (f - fr) / dur))
        e = t * t
        th = 90.0 * e
        if t >= 1.0:      # a small settle: it lands, bounces up a few degrees, lies flat
            s = min(1.0, (f - fr - dur) / 3.0)
            th = 90.0 - 5.0 * math.sin(math.pi * s) if s < 1.0 else 90.0
        R = Matrix.Translation(p) @ Matrix.Rotation(math.radians(th), 4, "X") @ Matrix.Translation(-p)
        m = R @ M0
        zmin = min((m @ c).z for c in ys)
        if zmin < 0.03:
            m = Matrix.Translation((0, 0, 0.03 - zmin)) @ m
        obj.matrix_world = m
        bpy.context.view_layer.update()
        obj.keyframe_insert("location", frame=f)
        obj.keyframe_insert("rotation_quaternion", frame=f)
    for fc in g["action_fcurves"](obj.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    print(f"   prop {obj.name}: planted at {tuple(p)}, tips over from frame {fr:.1f} of {f0}..{f1}")


g["build_prop"] = build_prop
g["drop_prop"] = drop_prop
g["main"]()

# ---- post pass: world-space crossbows keyed per frame (the live scene is still in memory; save again)
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

sys.path.insert(0, HERE)
import xbow_anim  # noqa: E402

rig = bpy.data.objects["Rig"]
source = bpy.data.objects["Source"]
keyed = 0


def bind(act):
    source.animation_data.action = act
    if hasattr(source.animation_data, "action_slot"):
        slots = list(getattr(act, "slots", []))
        if slots:
            source.animation_data.action_slot = slots[0]


# crossbows anchored to the right hand at frame 0 of a clip (world-fixed afterwards)
for obj in list(bpy.data.objects):
    if "anchor" in obj.keys():
        act = bpy.data.actions["clip_" + obj["anchor"]]
        bind(act)
        bpy.context.scene.frame_set(int(act.frame_range[0]))
        bpy.context.view_layer.update()
        pb = rig.pose.bones["Biped_hand_R"]
        head = rig.matrix_world @ pb.head
        print(f"   anchor {obj.name}: hand_R at {obj['anchor']}:0 = {tuple(round(v, 3) for v in head)}")
        m = g["basis_matrix"](head + Vector(vec3(obj["apos"])), vec3(obj["adir"]), vec3(obj["aedge"]))
        obj.parent = rig
        obj.parent_type = "OBJECT"
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.matrix_world = m
        bpy.context.view_layer.update()
for obj in list(bpy.data.objects):
    if obj.get("anim") in ("atk",):
        act = bpy.data.actions["clip_attack"]
        f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
        base = obj.matrix_world.copy()
        obj.parent = rig
        obj.parent_type = "OBJECT"
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.rotation_mode = "QUATERNION"
        for f in range(f0, f1 + 1):
            ph = (f - f0) / float(f1 - f0)
            off, pitch = xbow_anim.attack_offset(ph)
            piv = base.translation + Vector((0, -0.6, 0))
            R = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(pitch), 4, "X") @ Matrix.Translation(-piv)
            obj.matrix_world = Matrix.Translation(Vector(off)) @ R @ base
            bpy.context.view_layer.update()
            obj.keyframe_insert("location", frame=f)
            obj.keyframe_insert("rotation_quaternion", frame=f)
        for fc in g["action_fcurves"](obj.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
        keyed += 1
        print(f"   keyed {obj.name} over {f0}..{f1}")
out = sys.argv[sys.argv.index("--out") + 1]
if "--diag" in sys.argv:
    dd = sys.argv[sys.argv.index("--diag") + 1]
    body = bpy.data.objects["Body"]
    allp = [o for o in bpy.data.objects if "clips" in o.keys()]
    for clip in ("idle", "attack", "death", "walk"):
        mine = [o for o in allp if clip in str(o["clips"]).split(",")]
        for o in allp:
            o.hide_render = o not in mine
        bind(bpy.data.actions["clip_" + clip])
        g["diag_strip"](os.path.join(dd, f"{clip}_final"), [body] + mine, rig, bpy.data.actions["clip_" + clip], 12)
    for o in allp:
        o.hide_render = False
for o in bpy.context.scene.objects:
    o.select_set(False)
pv = bpy.data.objects.get("pav_plant")
if pv is not None:
    pv.select_set(True)
    glb = os.path.join(os.path.dirname(os.path.abspath(out)), "pavise.glb")
    saved = (pv.parent, pv.matrix_world.copy())
    pv.parent = None
    pv.matrix_world = Matrix.Identity(4)
    bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_apply=True, export_animations=False)
    pv.parent = saved[0]
    pv.matrix_world = saved[1]
    print(f"   wrote {glb}")
if keyed or any("anchor" in o.keys() for o in bpy.data.objects):
    bind(bpy.data.actions["clip_idle"]); bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
    print(f"== re-saved {out} with {keyed} keyed crossbow prop(s)")
