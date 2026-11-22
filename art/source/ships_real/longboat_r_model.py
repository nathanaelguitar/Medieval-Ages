"""Realistic longboat (longboat_r): the TRELLIS.2 hull (from the photoreal Codex concept, crewless) + the procedural moving parts of
longboat2_model.py (mast rig, sail bellied and braced, 24 oarsmen and oars, helmsman, pennant, side rudder). The generated sail cloth
(gen/longboat_sailtex.png: red/cream stripes, reef ties, patches, stains) replaces the procedural sail image: R = cloth detail
(luminance normalised per region), G = stripe mask (red stripes = team colour), so team masks still come out of the blue/red bakes.
Hull placement is in HULL (rotation about Z found by PCA of the hull's footprint, scale, waterline); see load_hull()."""
import os
import sys
import numpy as np
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "longboat"))
import longboat2_model as L2  # noqa: E402
from longboat2_model import *  # noqa: E402,F401,F403
from longboat2_model import make_image, Builder  # noqa: E402

SAILTEX = os.environ.get("SAILTEX", os.path.join(HERE, "gen", "longboat_sailtex.png"))
HULL_GLB = os.environ.get("HULL_GLB", "")
# placement knobs (units: 1 unit = 1/44 of the hull body; hull_units 44, with posts about 51)
HULL = dict(length=float(os.environ.get("HULL_LEN", 51.0)), beam=float(os.environ.get("HULL_BEAM", 0.0)),
            wl=float(os.environ.get("HULL_WL", 0.17)), zs=float(os.environ.get("HULL_ZS", 1.0)), flip=int(os.environ.get("HULL_FLIP", 0)), dy=float(os.environ.get("HULL_DY", 0.0)))


def sail_image_r():
    """From the generated cloth: R = detail normalised per region, G = stripe (red) mask. u across, v up (the image's top row is v = 1)."""
    img = bpy.data.images.load(SAILTEX)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)       # bottom row first = v 0 .. 1: already what the sail UV wants
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    red = np.clip((r - 0.5 * (g + b) - 0.06) / 0.14, 0, 1)
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    out = np.zeros((h, w, 4), dtype=np.float32)
    for m in (red > 0.5, red <= 0.5):
        med = np.median(lum[m]) if m.any() else 1.0
        out[..., 0][m] = np.clip(lum[m] / max(med, 1e-3) * 0.78, 0, 1.3) / 1.3
    out[..., 1] = red
    out[..., 3] = 1
    bpy.data.images.remove(img)
    return make_image("lb_sail", out, noncolor=True)


L2.sail_image = sail_image_r


def load_hull(glb=None, hull=None):
    """Import the TRELLIS hull, turn its long axis onto Y (bow = -Y), scale to HULL['length'], put the waterline at z = 0.
    Returns (object, world points (n, 3) numpy)."""
    glb = glb or HULL_GLB
    hull = hull or HULL
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in new:
        o.parent = None
    bpy.context.view_layer.objects.active = new[0]
    for o in new:
        o.select_set(True)
    if len(new) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    me = ob.data
    me.transform(ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)
    v = np.array([p.co[:] for p in me.vertices], dtype=np.float64)
    xy = v[:, :2] - v[:, :2].mean(axis=0)
    w, ev = np.linalg.eigh(np.cov(xy.T))
    main = ev[:, np.argmax(w)]
    ang = np.arctan2(main[0], main[1])            # angle that turns `main` onto +Y
    c, s = np.cos(ang), np.sin(ang)
    Rz = np.array([[c, -s], [s, c]])
    xy2 = xy @ Rz.T
    if hull["flip"]:
        xy2 = -xy2
    ext = xy2[:, 1].max() - xy2[:, 1].min()
    sc = hull["length"] / ext
    beam_sc = (hull["beam"] / (xy2[:, 0].max() - xy2[:, 0].min())) if hull["beam"] > 0 else sc
    z0 = v[:, 2].min()
    height = v[:, 2].max() - z0
    out = np.zeros_like(v)
    out[:, 0] = xy2[:, 0] * beam_sc
    out[:, 1] = (xy2[:, 1] - (xy2[:, 1].max() + xy2[:, 1].min()) / 2) * sc + hull["dy"]
    out[:, 2] = (v[:, 2] - z0 - hull["wl"] * height) * sc * hull["zs"]
    me.vertices.foreach_set("co", out.astype(np.float32).ravel())
    me.update()
    me.calc_normals() if hasattr(me, "calc_normals") else None
    for p in me.polygons:
        p.use_smooth = True
    print(f"   hull: {len(v)} verts, ext {ext:.3f} -> length {hull['length']}, scale {sc:.1f}, beam {np.ptp(out[:, 0]):.1f}, height {np.ptp(out[:, 2]):.1f}, "
          f"z {out[:, 2].min():.1f}..{out[:, 2].max():.1f}")
    ob.name = "hull_r"
    return ob, out


def build_static_r(M, state):
    """Everything that does not move EXCEPT the hull (the TRELLIS mesh): mast rig, side rudder, crew, stowed oars."""
    S = Builder("ship_static", M)
    tiller = L2.build_steer_oar(S)
    L2.build_mast_rig(S, state)
    if state == "sail":
        L2.build_shipped_oars(S)
        L2.build_sail_crew(S, tiller)
    elif state == "row":
        L2.build_helmsman(S, tiller)
    else:
        L2.build_shipped_oars(S)
        L2.build_beach_props(S)
    return S


NAME = "longboat_r"
NO_CLOTH = False      # set by the bake around a dynamic build: the sail and the streamer are drawn by ios/WebGame/ship_sail_render.js


def sail_spec(state):
    """The cloth as runtime-sail items (art/pipeline/ship_sail_js.py): the one braced square sail and the masthead streamer."""
    if state != "sail":
        return []
    sys.path.insert(0, os.path.join(HERE, "..", "..", "pipeline"))
    import ship_sail_js as SJ
    n, e = L2.sail_frame(L2.lerp(L2.YARD_YAW, L2.FOOT_YAW, 0.5))
    c = Vector((0, L2.MAST_Y, L2.YARD_Z - 0.32)) + n * 0.62
    out = [SJ.square("main", c, e * (L2.SAIL_W / 2), (0, 0, -L2.SAIL_H), n, belly=3.5, foot=1.04, roach=0.0)]
    out.append(SJ.pennant("masthead", (0, L2.MAST_Y, L2.MAST_TOP + 0.9), (-0.34, -0.94, 0.0), 8.5, 1.9))
    return out


def build_dynamic(M, state, t):
    if NO_CLOTH and state == "sail":
        return Builder("ship_dyn", M)               # nothing moves in the hull itself under sail
    return L2.build_dynamic(M, state, t)
