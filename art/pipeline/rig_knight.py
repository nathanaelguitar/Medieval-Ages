#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Put the knight's rider on his horse: one .blend that bake_sprites.py renders as a single unit.

Inputs are the two rigs built separately (one TRELLIS pass on horse and rider together fuses them):

* the horse from rig_quadruped.py --knight: armature ``Source`` with clip_idle / clip_walk (gallop) /
  clip_attack / clip_death and a ``saddle`` bone, mesh ``Body``, empty ``Rig``;
* the rider from rig_body.py with seated clips (art/pipeline/run_knight_v1.sh): armature ``Source``
  (the biped the clips play on), deform armature ``Rig``, mesh ``Body`` and his props (lance, heater
  shield) bone-parented to that Rig.

The rider's objects are appended into the horse's file and renamed (``RiderSource``, ``RiderRig``,
``Rider``); his actions become ``rider_clip_<name>`` and RiderSource carries ``clip_prefix`` so
bake_sprites.py binds them beside the horse's. The Rider mesh is flagged ``body2`` and his props
``prop``. The rider is not bone-parented: RiderSource's OBJECT transform is keyed per frame inside
each rider action, following the saddle bone (seat point = his pelvis less --seat-drop, on the saddle
seat). In the death clip he lets go at --release and falls clear of the horse (to --fall-to, relative
to the saddle's rest position) with a gravity ease, never passing below the ground, ending lying on it.

    docker run ... medieval-blender blender --background art/models/knight_v1/horse_rig.blend \
        --python art/pipeline/rig_knight.py -- --rider art/models/knight_v1/rider_rig.blend \
        --out art/models/knight_v1/knight_rig.blend --diag art/out/knight_v1/previews/knight
"""
import argparse
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, "rig_body.py")).read().rsplit("\nmain()", 1)[0]
RB = {"__name__": "rig_body", "__file__": os.path.join(HERE, "rig_body.py")}
exec(compile(_src, os.path.join(HERE, "rig_body.py"), "exec"), RB)
CLIPS = ("idle", "walk", "attack", "death")


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rider", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seat-drop", type=float, default=0.32, help="pelvis centre above the saddle seat, rig units")
    ap.add_argument("--seat-fwd", type=float, default=0.0, help="rider moved forward (-Y) on the saddle")
    ap.add_argument("--release", type=float, default=0.2, help="death: phase at which the rider leaves the saddle")
    ap.add_argument("--fall-s", type=float, default=0.45, help="death: seconds from the saddle to the ground")
    ap.add_argument("--fall-to", default="-1.7,1.6", help="death: where he lands, x,y from the saddle's rest position")
    ap.add_argument("--fall-yaw", type=float, default=35.0, help="death: his heading on the ground, degrees about Z")
    ap.add_argument("--drop", default="lance_down", help="death: the rider's prop he lets go of as he is thrown")
    ap.add_argument("--drop-at", type=float, default=0.14, help="death: phase at which it leaves his hand")
    ap.add_argument("--impact", type=float, default=None,
                    help="attack: the impact phase baked into the manifest (the rider's: the Mounted Crossbowman's loose is 0.125); "
                         "default the horse clip's own (0.5, the knight's and hobelar's thrust)")
    ap.add_argument("--diag", default=None)
    return ap.parse_args(argv)


def bind(obj, act):
    obj.animation_data.action = act
    if hasattr(obj.animation_data, "action_slot"):
        slots = list(getattr(act, "slots", []))
        if slots:
            obj.animation_data.action_slot = slots[0]


def lowest_z(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    z = 1e9
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        n = len(me.vertices)
        co = np.empty(n * 3)
        me.vertices.foreach_get("co", co)
        mw = np.array(ev.matrix_world)
        z = min(z, float((co.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3])[:, 2].min()))
        ev.to_mesh_clear()
    return z


def main():
    a = parse_args()
    scene = bpy.context.scene
    horse = bpy.data.objects["Source"]
    hbody = bpy.data.objects["Body"]
    hrig = bpy.data.objects["Rig"]
    hacts = {c: bpy.data.actions[f"clip_{c}"] for c in CLIPS}
    for act in hacts.values():
        act.use_fake_user = True
    if a.impact is not None:
        hacts["attack"]["impact_phase"] = a.impact

    # ---- append the rider's objects and actions
    with bpy.data.libraries.load(os.path.abspath(a.rider), link=False) as (src, dst):
        dst.objects = list(src.objects)
        dst.actions = list(src.actions)
        dst.images = list(src.images)          # the red team's images have no users (fake user only): load them all
        names_a = list(src.actions)
        names_i = list(src.images)
    img_map = {orig: img.name for orig, img in zip(names_i, dst.images) if img is not None}
    for img in dst.images:
        if img is not None:
            img.use_fake_user = True
    new_o = [o for o in dst.objects if o is not None]
    new_a = list(dst.actions)
    for o in new_o:
        if o.name not in scene.collection.objects:
            scene.collection.objects.link(o)
    by_type = {}
    for o in new_o:
        by_type.setdefault(o.type, []).append(o)
    rsrc = next(o for o in by_type["ARMATURE"] if not any(c.type == "COPY_TRANSFORMS" for pb in o.pose.bones for c in pb.constraints))
    rrig = next(o for o in by_type["ARMATURE"] if o is not rsrc)
    rbody = next(o for o in by_type["MESH"] if o.parent is rrig and o.get("team_textures"))
    rsrc.name, rrig.name, rbody.name = "RiderSource", "RiderRig", "Rider"
    rsrc["clip_prefix"] = "rider_"
    rbody["body2"] = 1
    # his team texture names may have been suffixed where they clash with the horse's (Body_tex_base...)
    spec = json.loads(rbody["team_textures"])
    def remap(v):
        if isinstance(v, str):
            return img_map.get(v, v)
        return {k: (img_map.get(n, n) if n else n) for k, n in v.items()}
    rbody["team_textures"] = json.dumps({t: remap(v) for t, v in spec.items()})
    print(f"   rider textures: {rbody['team_textures']}")
    rprops = [o for o in new_o if o.type == "MESH" and o is not rbody and o.parent is rrig]
    for o in rprops:
        o["prop"] = 1
    # rider actions: appended copies of names that clash get a suffix; map them by the source name
    for orig, act in zip(names_a, new_a):
        base = orig.split(".")[0]
        if base.startswith("clip_"):
            act.name = "rider_" + base
            act.use_fake_user = True
    racts = {c: bpy.data.actions[f"rider_clip_{c}"] for c in CLIPS}
    if rsrc.animation_data is None:
        rsrc.animation_data_create()
    print(f"== rider appended: {rsrc.name}, {rrig.name}, {rbody.name}, props {[o.name for o in rprops]}, "
          f"actions {[x.name for x in racts.values()]}")

    # ---- the saddle at rest and the rider's seat point (his pelvis at the idle's first frame)
    pb_s = horse.pose.bones["saddle"]
    S_rest = horse.matrix_world @ horse.data.bones["saddle"].matrix_local
    # RiderSource keeps its own object matrix M0 (the glTF Y-up -> Z-up turn of the imported biped);
    # every placement below is a rigid transform A applied on top: matrix_world = A @ M0
    M0 = rsrc.matrix_world.copy()
    bind(rsrc, racts["idle"])
    bind(horse, hacts["idle"])
    f0 = int(racts["idle"].frame_range[0])
    scene.frame_set(f0)
    bpy.context.view_layer.update()
    hip = rsrc.matrix_world @ rsrc.pose.bones["Biped_hip"].head
    seat_local = Vector((hip.x, hip.y, hip.z - a.seat_drop))
    A_rest = Matrix.Translation(S_rest.translation - seat_local + Vector((0, -a.seat_fwd, 0)))
    print(f"   saddle seat {tuple(round(v, 2) for v in S_rest.translation)}, rider pelvis {tuple(round(v, 2) for v in hip)}")
    rsrc.rotation_mode = "QUATERNION"

    def key_obj(act, f, m):
        bind(rsrc, act)
        rsrc.matrix_world = m
        rsrc.keyframe_insert("location", frame=f)
        rsrc.keyframe_insert("rotation_quaternion", frame=f)

    fx, fy = (float(v) for v in a.fall_to.split(","))
    for c in CLIPS:
        hact, ract = hacts[c], racts[c]
        h0, h1 = int(hact.frame_range[0]), int(hact.frame_range[1])
        mats = {}
        for f in range(h0, h1 + 1):
            bind(horse, hact)
            bind(rsrc, ract)
            scene.frame_set(f)
            bpy.context.view_layer.update()
            S = horse.matrix_world @ pb_s.matrix
            mats[f] = S @ S_rest.inverted() @ A_rest          # the rigid part A; matrix_world = A @ M0
        if c == "death":
            fr = h0 + a.release * (h1 - h0)
            dur = max(1.0, a.fall_s * scene.render.fps)
            m_r = mats[int(math.floor(fr))]
            rl, rq, _ = m_r.decompose()
            gq = Matrix.Rotation(math.radians(a.fall_yaw), 4, "Z").to_quaternion()
            if rq.dot(gq) < 0:
                gq = -gq
            # where he lands: his seat point at the saddle's rest position + fall_to; his height set at
            # the last frame (pose of that frame, transform by hand) so his lowest point lies on the ground
            sw = gq.to_matrix() @ seat_local
            gl = Vector((S_rest.translation.x + fx - sw.x, S_rest.translation.y + fy - sw.y, 0.0))
            bind(horse, hact)
            bind(rsrc, ract)
            scene.frame_set(h1)
            rsrc.matrix_world = Matrix.Translation(gl) @ gq.to_matrix().to_4x4() @ M0
            bpy.context.view_layer.update()
            gl.z -= lowest_z([rbody]) - 0.02
            for f in range(h0, h1 + 1):
                if f <= fr:
                    continue
                t = min(1.0, (f - fr) / dur)
                e = t * t
                arc = 0.6 * math.sin(math.pi * t) * (1 - t)            # a little lift as he is thrown
                loc = rl.lerp(gl, e) + Vector((0, 0, arc))
                mats[f] = Matrix.Translation(loc) @ rq.slerp(gq, min(1.0, e * 1.3)).to_matrix().to_4x4()
        for f, m in mats.items():
            key_obj(ract, f, m @ M0)
        if c == "death":                        # never below the ground on the way down
            for f in range(h0, h1 + 1):
                bind(horse, hact)
                bind(rsrc, ract)
                scene.frame_set(f)
                bpy.context.view_layer.update()
                z = lowest_z([rbody])
                if z < 0.0:
                    m = Matrix.Translation((0, 0, -z + 0.01)) @ rsrc.matrix_world
                    key_obj(ract, f, m)
        for fc in RB["action_fcurves"](ract):
            if fc.data_path in ("location", "rotation_quaternion"):
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
        print(f"   {c}: rider keyed on the saddle over frames {h0}..{h1}" +
              (f", thrown at frame {h0 + a.release * (h1 - h0):.1f}" if c == "death" else ""))

    # ---- death: the lance leaves his hand and falls to the ground where it was (rig_body.drop_prop,
    # re-parented to the static RiderRig object with one key per frame)
    lance = bpy.data.objects.get(a.drop)
    if lance is not None:
        hact, ract = hacts["death"], racts["death"]

        def bind_both(_act):
            bind(horse, hact)
            bind(rsrc, ract)
        bind_both(None)
        h0, h1 = hact.frame_range
        fr = h0 + a.drop_at * (h1 - h0)
        scene.frame_set(int(fr), subframe=fr - int(fr))
        bpy.context.view_layer.update()
        m = lance.matrix_world
        d = Vector((m.col[1][0], m.col[1][1], 0.0))
        d = d.normalized() if d.length > 1e-3 else Vector((0, -1, 0))
        o = m.translation
        rest = Vector((o.x + d.x * 0.8, o.y + d.y * 0.8, 0.12))
        RB["drop_prop"](lance, rrig, hact, bind_both, a.drop_at, rest, d, Vector((-d.y, d.x, 0.0)), 0.5)   # pennon flat on the grass
        lance["prop"] = 1

    # ---- diagnostics: both bodies and the props of each clip
    if a.diag:
        os.makedirs(os.path.dirname(a.diag) or ".", exist_ok=True)
        for c in CLIPS:
            bind(horse, hacts[c])
            bind(rsrc, racts[c])
            shown = [hbody, rbody] + [p for p in rprops if not p.get("clips") or c in str(p["clips"]).split(",")]
            for p in rprops:
                p.hide_render = p not in shown
            RB["diag_strip"](f"{a.diag}_{c}", shown, horse, hacts[c], 12)
        for p in rprops:
            p.hide_render = False

    bind(horse, hacts["idle"])
    bind(rsrc, racts["idle"])
    scene.frame_set(0)
    for img in bpy.data.images:
        if img.packed_file is None and img.has_data:
            img.pack()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
    print(f"== wrote {a.out}")


main()
