"""Bake the procedural Viking longship v2 (longboat2_model.py) into 8-direction sprites at the game camera.

    blender --background --python art/source/longboat/bake_longboat2.py -- --out art/out/longboat --ppu 10 --ss 2 \
        --states sail=8,row=8,beached=1 --teams blue,red

Camera, light and direction convention are those of art/pipeline/bake_sprites.py (orthographic, camera yaw 45 deg and pitch 30 deg,
direction k = the ship turned so it is seen as the unit bake sees a unit at camera yaw 45 + 45*k) except that the CAMERA AND SUN STAY
FIXED and the ship is turned instead, so the light comes from the same side of the screen in all 8 facings (the game's ground
and buildings are lit one way).
The ship's local -Y is its bow. Tiles are cropped per (state, direction) to the union of all frames and both teams, so every frame of
an animation has the same size and the same anchor; the anchor (fp_cx, fp_cy) is the hull centre at the water line.

The water line is cut with a holdout plane (the sea hides what is below z = 0) for the sailing/rowing states; the beached state
sits above the sand with no cut. The contact shadow is rendered as its own pass (ground = shadow catcher, hull hidden from the
camera) and composited by post_ship.py.
"""
import argparse
import json
import shutil
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import longboat2_model as LM  # noqa: E402

ISO_YAW, ISO_PITCH = 45.0, 30.0


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--ppu", type=float, default=10.0, help="final sprite pixels per bake unit")
    ap.add_argument("--ss", type=int, default=2)
    ap.add_argument("--states", default="sail=8,row=8,beached=1")
    ap.add_argument("--teams", default="blue,red")
    ap.add_argument("--dirs", type=int, default=8)
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--shadow-samples", type=int, default=24)
    ap.add_argument("--only", help="debug: state,dir,frame[;state,dir,frame...] renders only these tiles")
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-cloth", action="store_true", help="sail clip without the sail and streamer (drawn by the engine: longboat_sail.js); red tiles are copies of blue; writes the sail anchors")
    ap.add_argument("--blend", help="debug: save the scene of the last rendered tile here")
    ap.add_argument("--sun-elev", type=float, default=52.0)
    ap.add_argument("--sun-azim", type=float, default=200.0)
    ap.add_argument("--sun-energy", type=float, default=5.0)
    ap.add_argument("--sun-color", default="1.0,0.9,0.78")
    ap.add_argument("--sun-angle", type=float, default=9.0)
    ap.add_argument("--world-strength", type=float, default=0.55)
    ap.add_argument("--world-color", default="0.6,0.72,0.95")
    return ap.parse_args(argv)


def cam_basis(yaw_deg, pitch_deg):
    yr, pr = math.radians(yaw_deg), math.radians(pitch_deg)
    fwd_h = Vector((math.sin(yr), math.cos(yr), 0.0))
    right = Vector((math.cos(yr), -math.sin(yr), 0.0))
    view = fwd_h * math.cos(pr) - Vector((0, 0, 1)) * math.sin(pr)
    up = right.cross(view).normalized()
    return right, up, -view


def setup_render(a, w, h):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = a.samples
    scene.cycles.use_adaptive_sampling = True
    if getattr(bpy.app.build_options, "openimagedenoise", False):
        scene.cycles.use_denoising = True
    else:
        scene.cycles.use_denoising = False
        scene.cycles.samples = max(a.samples, 160)
        print(f"   no OpenImageDenoise in this build; denoising off, {scene.cycles.samples} samples")
    scene.cycles.device = "CPU"
    if os.environ.get("OE_BAKE_CPU"):
        print("   OE_BAKE_CPU set: Cycles on CPU")
    else:
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for backend in ("METAL", "OPTIX", "CUDA"):
                try:
                    prefs.compute_device_type = backend
                except TypeError:
                    continue
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type != "CPU"]
                if gpus:
                    for d in prefs.devices:
                        d.use = True
                    scene.cycles.device = "GPU"
                    print(f"   Cycles on {backend}: {[d.name for d in gpus]}")
                    break
        except Exception as e:
            print("GPU probe failed:", e)
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 100
    scene.render.filter_size = 1.2
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    world = bpy.data.worlds.get("SpriteWorld") or bpy.data.worlds.new("SpriteWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    wc = [float(x) for x in a.world_color.split(",")]
    bg.inputs[0].default_value = (*wc, 1)
    bg.inputs[1].default_value = a.world_strength
    sun_d = bpy.data.lights.new("Sprite_sun", "SUN")
    sun_d.energy = a.sun_energy
    sun_d.color = tuple(float(x) for x in a.sun_color.split(","))
    sun_d.angle = math.radians(a.sun_angle)
    sun = bpy.data.objects.new("Sprite_sun", sun_d)
    scene.collection.objects.link(sun)
    el, az = math.radians(a.sun_elev), math.radians(a.sun_azim)
    from_dir = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    sun.rotation_euler = (-from_dir).to_track_quat("-Z", "Y").to_euler()
    # shadow-catching ground (shadow pass) and the sea holdout (main pass)
    me = bpy.data.meshes.new("plane")
    me.from_pydata([(-80, -80, 0), (80, -80, 0), (80, 80, 0), (-80, 80, 0)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("Sprite_ground", me)
    scene.collection.objects.link(ground)
    ground.is_shadow_catcher = True
    ground.visible_glossy = False
    ground.visible_diffuse = False
    me2 = bpy.data.meshes.new("plane2")
    me2.from_pydata([(-80, -80, 0), (80, -80, 0), (80, 80, 0), (-80, 80, 0)], [], [(0, 1, 2, 3)])
    sea = bpy.data.objects.new("Sprite_sea_cut", me2)
    scene.collection.objects.link(sea)
    hm = bpy.data.materials.new("holdout")
    hm.use_nodes = True
    nt = hm.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    ho = nt.nodes.new("ShaderNodeHoldout")
    nt.links.new(ho.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    me2.materials.append(hm)
    sea.visible_shadow = False
    sea.visible_diffuse = False
    sea.visible_glossy = False
    cam_d = bpy.data.cameras.new("Sprite_cam")
    cam_d.type = "ORTHO"
    cam_d.clip_start, cam_d.clip_end = 0.1, 400
    cam = bpy.data.objects.new("Sprite_cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, cam, ground, sea, from_dir


def ship_motion(state, t):
    """Rigid bob / roll / pitch of the ship for animation phase t (0..1). Under sail she heels to leeward (starboard) on her reach;
    beached she lies on the sand, bow up, leaning on her props."""
    ph = 2 * math.pi * t
    if state == "beached":
        return 2.7, math.radians(3.0), math.radians(-3.0)
    bob = 0.34 * math.sin(ph)
    pitch = math.radians(1.1) * math.sin(ph * 2 + 0.3) * 0.7 + math.radians(0.8) * math.sin(ph)
    if state == "sail":
        roll = math.radians(-1.5) + math.radians(1.5) * math.sin(ph + 0.8)
    else:
        roll = math.radians(1.3) * math.sin(ph + 0.8)
    return bob, roll, pitch


def ship_matrix(state, t, k, dirs):
    bob, roll, pitch = ship_motion(state, t)
    yaw = math.radians(360.0 / dirs * k)
    return (Matrix.Rotation(yaw, 4, "Z") @ Matrix.Translation((0, 0, bob)) @
            Matrix.Rotation(pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Y"))


def main():
    a = parse_args()
    t_start = time.time()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    M = LM.make_materials()
    LM.NO_CLOTH = a.no_cloth
    states = []
    for spec in a.states.split(","):
        nm, n = spec.split("=")
        states.append((nm, int(n)))
    teams = a.teams.split(",")
    ss, ppu = a.ss, a.ppu
    scene, cam, ground, sea, sun_from = setup_render(a, 100, 100)
    right, up, back = cam_basis(ISO_YAW, ISO_PITCH)
    R = np.array([right, up])
    saz = math.radians(a.sun_azim)
    sun_h = np.array([math.sin(saz), math.cos(saz)]) / max(math.tan(math.radians(a.sun_elev)), 1e-3)   # horizontal run of the sun ray per unit of height
    os.makedirs(os.path.join(a.out, "_tiles"), exist_ok=True)
    tiles_dir = os.path.join(a.out, "_tiles")

    root = bpy.data.objects.new("Ship", None)
    scene.collection.objects.link(root)
    # ---- pass 1: per (state, dir): the union of all frames' projected points (and the shadow on the water) for the canvas
    geo = {}
    boxes = {}
    for state, nf in states:
        S = LM.build_static(M, state)
        geo[state] = S
        base = S.points()
        for k in range(a.dirs):
            lo = np.full(2, 1e9)
            hi = np.full(2, -1e9)
            for i in range(nf):
                t = i / nf
                pts = np.concatenate([base, LM.build_dynamic(M, state, t).points()])
                mm = np.array(ship_matrix(state, t, k, a.dirs))
                w = pts @ mm[:3, :3].T + mm[:3, 3]
                if state != "beached":
                    w = w[w[:, 2] > -0.3]
                shadow = w.copy()
                shadow[:, 0] -= w[:, 2] * sun_h[0]
                shadow[:, 1] -= w[:, 2] * sun_h[1]
                shadow[:, 2] = 0
                for P in (w, shadow):
                    p = P @ R.T
                    lo = np.minimum(lo, p.min(axis=0))
                    hi = np.maximum(hi, p.max(axis=0))
            pad = 2.0
            boxes[(state, k)] = (lo - pad, hi + pad)
        sizes = [boxes[(state, k)][1] - boxes[(state, k)][0] for k in range(a.dirs)]
        print(f"   {state}: {len(S.v)} verts; canvas (units) min {np.min(sizes, axis=0).round(1)} max {np.max(sizes, axis=0).round(1)}; "
              f"max px at ppu {ppu}: {(np.max(sizes, axis=0) * ppu).round(0)}", flush=True)
    if a.dry_run:
        return

    # ---- pass 2: render
    meta = {"name": "longboat", "ppu": ppu, "ss": ss, "dirs": a.dirs, "yaw0": ISO_YAW, "pitch": ISO_PITCH, "tiles": [],
            "hull_units": 2 * LM.HL, "states": {s: n for s, n in states}}
    only = [o.split(",") for o in a.only.split(";")] if a.only else None
    n_done = 0
    scale = ppu * ss
    for state, nf in states:
        S = geo[state]
        if only and state not in [o[0] for o in only]:
            continue
        S.commit(root)
        dyn_obj = None
        sea.hide_render = state == "beached"
        for i in range(nf):
            if only and str(i) not in [o[2] for o in only if o[0] == state]:
                continue
            t = i / nf
            D = LM.build_dynamic(M, state, t)
            D.obj = dyn_obj
            dyn_obj = D.commit(root)
            allobjs = [S.obj, dyn_obj]
            for k in range(a.dirs):
                if only and [state, str(k), str(i)] not in only:
                    continue
                root.matrix_world = ship_matrix(state, t, k, a.dirs)
                bpy.context.view_layer.update()
                lo, hi = boxes[(state, k)]
                cx, cy = (lo + hi) / 2, None
                W = int(math.ceil((hi[0] - lo[0]) * scale))
                H = int(math.ceil((hi[1] - lo[1]) * scale))
                W += W % 2
                H += H % 2
                ctr = (lo + hi) / 2
                cam.data.ortho_scale = max(W, H) / scale
                cam.location = Vector(right) * ctr[0] + Vector(up) * ctr[1] + Vector(back) * 150.0
                cam.rotation_euler = Matrix((right, up, back)).transposed().to_4x4().to_euler()
                scene.render.resolution_x, scene.render.resolution_y = W, H
                # the anchor: the hull centre on the water line, in pixels of the final tile (scaled later)
                anc = np.array([0.0, 0.0, 0.0]) @ R.T
                fx = (anc[0] - ctr[0]) * ppu + W / ss / 2
                fy = H / ss / 2 - (anc[1] - ctr[1]) * ppu
                base = f"longboat_{{team}}_{state}_d{k}_{i}"
                shadow_fn = f"longboat_shadow_{state}_d{k}_{i}.png"
                # shadow pass once per tile
                sp = os.path.join(tiles_dir, shadow_fn)
                if a.no_resume or not os.path.exists(sp):
                    ground.hide_render = False
                    sea.hide_render = True
                    for o in allobjs:
                        o.visible_camera = False
                    full = scene.cycles.samples
                    scene.cycles.samples = a.shadow_samples
                    scene.render.filepath = sp
                    bpy.ops.render.render(write_still=True)
                    scene.cycles.samples = full
                    for o in allobjs:
                        o.visible_camera = True
                for team in teams:
                    LM.set_team(M, team)
                    fn = base.format(team=team) + ".png"
                    fp = os.path.join(tiles_dir, fn)
                    if a.no_cloth and state == "sail" and team != teams[0]:      # no team colour in this clip: same picture
                        shutil.copyfile(os.path.join(tiles_dir, base.format(team=teams[0]) + ".png"), fp)
                    elif a.no_resume or not os.path.exists(fp):
                        ground.hide_render = True
                        sea.hide_render = state == "beached"
                        scene.render.filepath = fp
                        t0 = time.time()
                        bpy.ops.render.render(write_still=True)
                        n_done += 1
                        if n_done % 8 == 1:
                            print(f"   [{n_done}] {fn} {W}x{H} {time.time() - t0:.1f}s", flush=True)
                    meta["tiles"].append({"team": team, "state": state, "dir": k, "frame": i, "nframes": nf, "file": fn,
                                          "shadow": shadow_fn, "w": W, "h": H, "fp_cx": round(float(fx), 2),
                                          "fp_cy": round(float(fy), 2)})
        for o in (S.obj, dyn_obj):
            if o is not None and not a.blend:
                me = o.data
                bpy.data.objects.remove(o, do_unlink=True)
                bpy.data.meshes.remove(me)
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
    if only:
        print(f"== {n_done} tiles in {time.time() - t_start:.0f}s (debug: tiles.json not written)")
        return
    if a.no_cloth and "sail" in meta["states"]:
        # where the engine hangs the sail: per heading and frame, sprite pixels relative to the anchor (x right, y down)
        nf = meta["states"]["sail"]
        A = [np.array(p) for p in LM.sail_anchors()]
        view = -np.array(back)
        n_w, _ = LM.sail_frame(LM.YARD_YAW)
        dirs = []
        for k in range(a.dirs):
            frames = []
            for i in range(nf):
                mm = np.array(ship_matrix("sail", i / nf, k, a.dirs))
                P = [(mm[:3, :3] @ p + mm[:3, 3]) @ R.T * ppu for p in A]
                c, arm, foot, nn, top, mastlo, wind = [np.array([q[0], -q[1]]) for q in P]
                row = np.concatenate([c, arm - c, foot - c, nn - c, top, mastlo, wind - top])
                frames.append([round(float(v), 1) for v in row])
            yawm = np.array(Matrix.Rotation(math.radians(360.0 / a.dirs * k), 3, "Z"))
            nw = yawm @ np.array(n_w)
            f0 = np.array(frames)
            dirs.append({"mast_top": [round(float(f0[:, 0].mean()), 1), round(float(f0[:, 1].mean()), 1)],
                         "yard_len": round(float(2 * np.hypot(f0[:, 2], f0[:, 3]).mean()), 1),
                         "sail_drop": round(float(np.hypot(f0[:, 4], f0[:, 5]).mean()), 1),
                         "face": round(float(-nw @ view), 3), "lit": round(float(nw @ np.array(sun_from)), 3), "frames": frames})
        meta["extra"] = {"sail_js": {"note": "runtime sail (longboat_sail.js). Per heading: mast_top = yard centre, yard_len and sail_drop in sprite px "
                                             "(means over the clip); face > 0: the fore (down wind, bellied) side of the cloth faces the camera; lit > 0: the "
                                             "sun is on the fore side; frames[f] = [cx, cy, half yard x, y (to the windward arm), drop x, y (yard to foot), "
                                             "one unit down wind x, y, masthead x, y, mast at foot height x, y, one unit along the streamer x, y], px from the anchor",
                                     "brace_deg": round(math.degrees(LM.YARD_YAW), 1), "w_units": LM.SAIL_W, "h_units": LM.SAIL_H, "belly_units": 3.5,
                                     "stripes": LM.NSTRIPE, "dirs": dirs}}
    with open(os.path.join(tiles_dir, "tiles.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print(f"== {n_done} tiles rendered in {time.time() - t_start:.0f}s -> {tiles_dir}")


main()
