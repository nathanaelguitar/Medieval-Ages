"""Bake the procedural Hanseatic cog (cog_model.py) into 8-direction sprites at the game camera.

    blender --background --python art/source/cog/bake_cog.py -- --out art/out/cog --ppu 10 --ss 2 \
        --states sail=8,moored=1 --teams blue,red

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
import cog_model as LM  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "pipeline"))
import ship_sail_js as SJ  # noqa: E402

ISO_YAW, ISO_PITCH = 45.0, 30.0


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--ppu", type=float, default=10.0, help="final sprite pixels per bake unit")
    ap.add_argument("--ss", type=int, default=2)
    ap.add_argument("--states", default="sail=8,moored=1")
    ap.add_argument("--teams", default="blue,red")
    ap.add_argument("--dirs", type=int, default=8)
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--shadow-samples", type=int, default=24)
    ap.add_argument("--only", help="debug: state,dir,frame renders one tile (all teams)")
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-cloth", action="store_true", help="clips with runtime sails (the model's sail_spec): bake the ship without cloth, a front tile "
                    "(what stands in front of the sails) and the sail_js anchors: art/pipeline/ship_sail_js.py, ios/WebGame/ship_sail_render.js")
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


def state_geometry(state, M):
    """Builders for one state: the static ship (shared by every frame) and the per-frame builders."""
    mats = [M[k] for k in M]
    S = LM.Builder("ship_static", mats, smooth=False)
    LM.build_hull(S, M)
    LM.build_wales_and_beams(S, M)
    LM.build_castle(S, M, True)
    LM.build_castle(S, M, False)
    LM.build_deck_fittings(S, M)
    LM.build_shields(S, M)
    LM.build_anchor(S, M)
    LM.build_mast_rig(S, M, "sail" if state == "sail" else "furled")
    SM = LM.Builder("ship_smooth", mats, smooth=True)       # round things: posts, rudder, staffs
    LM.build_posts_rudder(SM, M)
    LM.build_staffs(SM, M)
    return S, SM, mats


def dyn_builders(state, t, M, mats, objs):
    """Rebuild the per-frame parts into builders (sail, pennants and banners)."""
    out = []
    for name, fn in LM.dyn_parts(state, t, M):
        b = LM.Builder("ship_" + name, mats, smooth=True)
        fn(b)
        out.append(b)
    return out


def ship_motion(state, t):
    """Rigid bob / roll / pitch for animation phase t (0..1): a heavy round ship, slower and smaller than the longboat's. Moored: at rest."""
    ph = 2 * math.pi * t
    if state == "moored":
        return 0.0, 0.0, 0.0
    bob = 0.26 * math.sin(ph)
    roll = math.radians(1.5) * math.sin(ph + 0.8)
    pitch = math.radians(0.9) * math.sin(ph * 2 + 0.3) * 0.7 + math.radians(0.7) * math.sin(ph)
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

    # ---- pass 1: per (state, dir): the union of all frames' projected points (and the shadow on the water) for the canvas
    geo = {}
    boxes = {}
    for state, nf in states:
        S, SM, mats = state_geometry(state, M)
        geo[state] = (S, SM, mats)
        base = np.concatenate([S.points(), SM.points()])
        for k in range(a.dirs):
            lo = np.full(2, 1e9)
            hi = np.full(2, -1e9)
            for i in range(nf):
                t = i / nf
                dyn = dyn_builders(state, t, M, mats, None)
                pts = np.concatenate([base] + [d.points() for d in dyn])
                mm = np.array(ship_matrix(state, t, k, a.dirs))
                w = pts @ mm[:3, :3].T + mm[:3, 3]
                shadow = w.copy()
                shadow[:, 0] -= w[:, 2] * sun_h[0]
                shadow[:, 1] -= w[:, 2] * sun_h[1]
                shadow[:, 2] = 0
                for P in (w, shadow):
                    p = P @ R.T
                    lo = np.minimum(lo, p.min(axis=0))
                    hi = np.maximum(hi, p.max(axis=0))
            pad = 3.0
            boxes[(state, k)] = (lo - pad, hi + pad)
        sizes = [boxes[(state, k)][1] - boxes[(state, k)][0] for k in range(a.dirs)]
        print(f"   {state}: canvas (units) min {np.min(sizes, axis=0).round(1)} max {np.max(sizes, axis=0).round(1)}; "
              f"max px at ppu {ppu}: {(np.max(sizes, axis=0) * ppu).round(0)}")
    if a.dry_run:
        return

    # ---- pass 2: render
    meta = {"name": "cog", "ppu": ppu, "ss": ss, "dirs": a.dirs, "yaw0": ISO_YAW, "pitch": ISO_PITCH, "tiles": [],
            "hull_units": LM.HULL_UNITS, "states": {s: n for s, n in states}}
    only = a.only.split(",") if a.only else None
    n_done = 0
    root = bpy.data.objects.new("Ship", None)
    scene.collection.objects.link(root)
    scale = ppu * ss
    for state, nf in states:
        S, SM, mats = geo[state]
        S.commit(root)
        SM.commit(root)
        dyn_objs = {}
        hold = None
        sea.hide_render = False
        for i in range(nf):
            t = i / nf
            items = SJ.items_of(LM, state) if a.no_cloth else []
            LM.NO_CLOTH = bool(items)
            for o in list(dyn_objs.values()):
                o.hide_render = True                     # a builder the model leaves out without cloth must not linger
            if hold is not None:
                SJ.remove_object(hold)
                hold = None
            if items:
                hold = SJ.holdout_object(items, t, root)
                hold.hide_render = True
            for d in dyn_builders(state, t, M, mats, None):
                d.obj = dyn_objs.get(d.name)
                d.commit(root)
                dyn_objs[d.name] = d.obj
                d.obj.hide_render = False
            LM.NO_CLOTH = False
            allobjs = [S.obj, SM.obj] + list(dyn_objs.values())
            for k in range(a.dirs):
                if only and [state, str(k), str(i)] != only:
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
                base = f"cog_{{team}}_{state}_d{k}_{i}"
                shadow_fn = f"cog_shadow_{state}_d{k}_{i}.png"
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
                front_fn = None
                if items:                                 # the front tile: the sails as holdouts, so only what is before them stays there
                    front_fn = f"{"cog"}_front_{state}_d{k}_{i}.png"
                    fpf = os.path.join(tiles_dir, front_fn)
                    if a.no_resume or not os.path.exists(fpf):
                        LM.set_team(M, teams[0])
                        hold.hide_render = False
                        ground.hide_render = True
                        sea.hide_render = False
                        scene.render.filepath = fpf
                        bpy.ops.render.render(write_still=True)
                        hold.hide_render = True
                for team in teams:
                    LM.set_team(M, team)
                    fn = base.format(team=team) + ".png"
                    fp = os.path.join(tiles_dir, fn)
                    if items and team != teams[0] and not getattr(LM, "TEAM_IN_HULL", False):      # no team colour left in the picture
                        shutil.copyfile(os.path.join(tiles_dir, base.format(team=teams[0]) + ".png"), fp)
                    elif a.no_resume or not os.path.exists(fp):
                        ground.hide_render = True
                        sea.hide_render = False
                        scene.render.filepath = fp
                        t0 = time.time()
                        bpy.ops.render.render(write_still=True)
                        n_done += 1
                        if n_done % 8 == 1:
                            print(f"   [{n_done}] {fn} {W}x{H} {time.time() - t0:.1f}s", flush=True)
                    meta["tiles"].append({"team": team, "state": state, "dir": k, "frame": i, "nframes": nf, "file": fn,
                                          "shadow": shadow_fn, "w": W, "h": H, "fp_cx": round(float(fx), 2),
                                          "fp_cy": round(float(fy), 2)})
                    if front_fn and team == teams[0]:
                        meta["tiles"][-1]["front"] = front_fn
        for o in allobjs:
            bpy.data.objects.remove(o, do_unlink=True)
        if hold is not None:
            SJ.remove_object(hold)
    meta["platforms"] = LM.platforms()
    meta["geometry"] = {"deck_z": LM.DECK_Z, "fore_floor": LM.FORE_FLOOR, "stern_floor": LM.STERN_FLOOR, "top_z": LM.TOP_Z, "mast_top": LM.MAST_TOP}
    if a.no_cloth:
        cl = {s: n for s, n in states if SJ.items_of(LM, s)}
        if cl:
            first = next(iter(cl))
            meta["extra"] = {"sail_js": SJ.export(SJ.items_of(LM, first), cl, lambda st, t, k: ship_matrix(st, t, k, a.dirs), R, back, sun_from, ppu, a.dirs)}
    with open(os.path.join(tiles_dir, "tiles.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print(f"== {n_done} tiles rendered in {time.time() - t_start:.0f}s -> {tiles_dir}")


main()
