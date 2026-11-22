"""Viking longship, version 2 (procedural, Blender 4.0+, no add-ons). Imported by bake_longboat2.py.

Units are the game's bake units (a man is 5 units tall, 1 game tile = 6.36 units; see README.md). The ship points to -Y, +X is its
port (left) side, -X starboard; z = 0 is the water line.

What is new against longboat_model.py (v1, kept in v1/):
  * hull: 9 clinker strakes a side that sweep up into raking stem and stern posts, a thicker wale at the water line, a light
    gunwale rail, wood with grain, riveted laps, scarf joints and tar that darkens toward the water (shader, from UVs)
  * prow and stern: a carved dragon head (open jaws, teeth, tongue, brows, crest, cheek spirals) on a swan neck and a spiral stern,
    built from overlapping primitives; the posts are dense meshes that carry a painted interlace as real relief
  * sail: hung across the ship, braced round only a little (yard 8 deg, foot 10 deg), deep belly, bolt rope, brails, seams, reef
    points, lattice, stripes
  * rigging: shrouds with toggles, forestay, halyard/backstay, braces, sheet, tack, bowline, tacking spar (beitass)
  * crew: 24 oarsmen who pull the oars (row), a helmsman on the steering oar, a lookout, resting crew (sail); sea chests as benches
  * shields: painted board shields (red, yellow, black, natural, quartered), rawhide rim, iron boss
"""
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

# ---------------------------------------------------------------- dimensions
HL = 22.0            # half length of the hull body: the hull is 44 units long (6.9 tiles), as in v1
BEAM = 4.6
DECK_Z = 0.8
FREEBOARD = 4.2
NPORT = 12
PORT_SP = 3.05
PORT_Y = [-17.2 + PORT_SP * j for j in range(NPORT)]   # fore to aft
PORT_V = 0.73        # the oar-port strake (girth parameter)
MAST_Y = -3.0
MAST_TOP = 25.0
YARD_Z = 22.3
SAIL_W, SAIL_H = 24.0, 15.4
YARD_YAW, FOOT_YAW = math.radians(8.0), math.radians(10.0)    # the sail hangs across the ship, braced round only a little
FURL_Z, FURL_YAW = 11.2, math.radians(10.0)
STRAKES = 9
WALE = 3             # the thick strake at the water line (meginhufr)
CHEST_H = 1.0

BOW_PROF = [(-2.5, 20.2), (0.0, 21.3), (1.5, 22.9), (3.0, 24.0), (5.0, 24.95), (7.0, 25.4), (8.0, 25.5)]      # (z, distance from midships)
STERN_PROF = [(-2.5, 20.2), (0.0, 21.3), (1.5, 22.7), (3.0, 23.7), (5.0, 24.5), (7.5, 24.95)]
BOW_RISE, STERN_RISE = 3.8, 3.3


def smoothstep(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


def sheer_z(y):
    s = min(abs(y) / HL, 1.0)
    return FREEBOARD + (BOW_RISE if y < 0 else STERN_RISE) * s ** 5


def keel_z(y):
    s = min(abs(y) / HL, 1.0)
    return -2.3 + 2.3 * s ** 2.0


def half_width(y):
    s = min(abs(y) / HL, 1.0)
    return BEAM * max(1.0 - s ** 3, 0.0) ** 0.6


def v_of_z(y, z):
    k, sh = keel_z(y), sheer_z(y)
    return min(max((z - k) / (sh - k), 0.0), 1.0)


def stem_y(z, bow):
    prof = BOW_PROF if bow else STERN_PROF
    return float(np.interp(z, [p[0] for p in prof], [p[1] for p in prof]))


def warp(p):
    """Rake the hull ends onto the stem and stern posts: the upper strakes sweep forward as they rise."""
    x, y, z = p
    s = min(abs(y) / HL, 1.0)
    g = smoothstep((s - 0.45) / 0.55)
    return (x, y + math.copysign((stem_y(z, y < 0) - HL) * g, y), z)


def hull_x(y, v, inset=0.0, lap=0.0):
    s = min(abs(y) / HL, 1.0)
    p = lerp(0.5, 1.0, s * s)
    return max(half_width(y) * max(v, 0.0) ** p - inset + lap, 0.0)


def hullpt(y, v, sgn, inset=0.0, lap=0.0):
    return warp((sgn * hull_x(y, v, inset, lap), y, keel_z(y) + (sheer_z(y) - keel_z(y)) * v))


def hull_normal(y, v, sgn):
    a, b = Vector(hullpt(y - 0.3, v, sgn)), Vector(hullpt(y + 0.3, v, sgn))
    c, d = Vector(hullpt(y, max(v - 0.05, 0), sgn)), Vector(hullpt(y, min(v + 0.05, 1), sgn))
    n = (b - a).cross(d - c)
    n.normalize()
    return n if n.x * sgn > 0 else -n


def inner_x(y, z):
    """Half width of the inside of the hull at station y and height z (before the end rake)."""
    return hull_x(y, v_of_z(y, z), 0.42)


# ---------------------------------------------------------------- colours (linear)
C = {
    "plank": (0.165, 0.092, 0.042), "plank_d": (0.12, 0.066, 0.031), "wale": (0.20, 0.115, 0.052), "rail": (0.33, 0.215, 0.105),
    "inner": (0.10, 0.06, 0.032), "deck": (0.15, 0.10, 0.058), "oak": (0.215, 0.135, 0.068), "pine": (0.33, 0.235, 0.125),
    "dark": (0.10, 0.058, 0.032), "tar": (0.035, 0.028, 0.022), "iron": (0.13, 0.13, 0.14), "steel": (0.42, 0.43, 0.45),
    "rope": (0.47, 0.37, 0.22), "rope_d": (0.30, 0.22, 0.12), "leather": (0.16, 0.085, 0.04), "rawhide": (0.40, 0.28, 0.15),
    "carve": (0.115, 0.062, 0.034), "carve_l": (0.19, 0.105, 0.05), "c_red": (0.36, 0.045, 0.03), "c_ochre": (0.62, 0.37, 0.065),
    "bone": (0.80, 0.74, 0.58), "gold": (0.90, 0.62, 0.16), "skin": (0.60, 0.39, 0.28), "skin2": (0.66, 0.45, 0.34),
    "white": (1.0, 1.0, 1.0),
}
TUNICS = [(0.36, 0.075, 0.05), (0.50, 0.33, 0.09), (0.12, 0.19, 0.08), (0.21, 0.12, 0.06), (0.46, 0.40, 0.30), (0.34, 0.15, 0.06),
          (0.10, 0.12, 0.17), (0.28, 0.23, 0.12), (0.42, 0.22, 0.08), (0.17, 0.21, 0.13)]
PANTS = [(0.14, 0.11, 0.085), (0.22, 0.17, 0.11), (0.10, 0.10, 0.11), (0.25, 0.20, 0.15), (0.16, 0.10, 0.06)]
HAIR = [(0.55, 0.38, 0.15), (0.40, 0.13, 0.04), (0.14, 0.08, 0.04), (0.30, 0.19, 0.08), (0.48, 0.45, 0.40), (0.62, 0.48, 0.24)]
TEAM_RGB = {"blue": (0.07, 0.17, 0.52), "red": (0.62, 0.07, 0.06)}
CANVAS = (0.80, 0.72, 0.54)


def mulc(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


# ---------------------------------------------------------------- numpy textures
def vnoise(h, w, cy, cx, rng):
    g = rng.random((cy + 2, cx + 2))
    ys = np.linspace(0, cy, h, endpoint=False)
    xs = np.linspace(0, cx, w, endpoint=False)
    y0, x0 = ys.astype(int), xs.astype(int)
    fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a, b = g[y0][:, x0], g[y0][:, x0 + 1]
    c, d = g[y0 + 1][:, x0], g[y0 + 1][:, x0 + 1]
    return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy


def make_image(name, arr, noncolor=False):
    img = bpy.data.images.new(name, arr.shape[1], arr.shape[0], alpha=True)
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
    img.pack()
    return img


NSTRIPE = 9


def sail_image():
    """R = cloth detail (seams, weft, stains, lattice, reef points, tabling), G = stripe mask (1 = team colour). u across, v up."""
    W, H = 1024, 640
    rng = np.random.default_rng(7)
    u = (np.arange(W) + 0.5)[None, :] / W
    v = (np.arange(H) + 0.5)[:, None] / H
    wob = (vnoise(H, W, 7, 3, rng) - 0.5) * 0.05
    sf = u * NSTRIPE + wob
    stripe = ((np.floor(sf) % 2) == 0).astype(np.float32)
    edge = np.abs(sf - np.round(sf))
    stripe = np.where(edge < 0.03, 0.5 + (stripe - 0.5) * (edge / 0.03), stripe)
    d = np.ones((H, W), dtype=np.float32)
    seam = np.abs((u * NSTRIPE * 2 + wob * 2) - np.round(u * NSTRIPE * 2 + wob * 2))      # cloth widths: two per stripe
    d *= np.where(seam < 0.035, 0.74, 1.0)
    d *= np.where((seam > 0.035) & (seam < 0.09), 1.06, 1.0)                               # the seam's raised fold catches light
    d *= 1.0 + 0.016 * np.sin(v * H * 0.42) + 0.012 * np.sin(u * W * 0.5)                  # weft and warp
    d *= 0.84 + 0.24 * vnoise(H, W, 5, 7, rng)                                              # stains
    d *= 0.93 + 0.12 * vnoise(H, W, 40, 64, rng)
    d *= 0.84 + 0.16 * np.clip(v / 0.3, 0, 1)                                               # the foot is dirtier
    xs, ys = u * SAIL_W, v * SAIL_H
    for sg in (1, -1):                                                                      # diagonal reinforcement lattice
        q = (xs + sg * ys * 0.8) / 3.4
        d *= np.where(np.abs(q - np.round(q)) < 0.022, 0.88, 1.0)
    for rv in (0.16, 0.30):                                                                 # reef bands and reef points
        d *= np.where(np.abs(v - rv) < 0.006, 0.82, 1.0)
        tick = np.abs(u * 36 - np.round(u * 36)) < 0.06
        d *= np.where(tick & (v < rv) & (v > rv - 0.05), 0.62, 1.0)
    brd = np.minimum(np.minimum(u, 1 - u) * (W / H), np.minimum(v, 1 - v))
    d *= np.where(brd < 0.022, 0.78, 1.0)                                                   # tabling
    arr = np.zeros((H, W, 4), dtype=np.float32)
    arr[..., 0] = np.clip(d, 0, 1.3) / 1.3
    arr[..., 1] = stripe
    arr[..., 3] = 1
    return make_image("lb_sail", arr, noncolor=True)


SHIELD_DESIGNS = ["red", "yellow", "black", "natural", "quarter_ry", "half_yb", "red_cross", "swirl"]


def shield_image():
    """An atlas of painted board shields (sRGB values): one 256 px tile per design."""
    S = 256
    n = len(SHIELD_DESIGNS)
    rng = np.random.default_rng(11)
    arr = np.zeros((S, S * n, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:S, 0:S]
    x = (xx + 0.5) / S * 2 - 1
    y = (yy + 0.5) / S * 2 - 1
    r = np.sqrt(x * x + y * y)
    ang = np.arctan2(y, x)
    RED, YEL, BLK, NAT, WHT = (0.62, 0.13, 0.09), (0.86, 0.66, 0.16), (0.10, 0.09, 0.09), (0.70, 0.56, 0.36), (0.84, 0.79, 0.66)
    for i, des in enumerate(SHIELD_DESIGNS):
        if des == "red":
            col = np.broadcast_to(RED, (S, S, 3)).copy()
        elif des == "yellow":
            col = np.broadcast_to(YEL, (S, S, 3)).copy()
        elif des == "black":
            col = np.broadcast_to(BLK, (S, S, 3)).copy()
        elif des == "natural":
            col = np.broadcast_to(NAT, (S, S, 3)).copy()
        elif des == "quarter_ry":
            col = np.where(((x > 0) ^ (y > 0))[..., None], np.array(RED), np.array(YEL))
        elif des == "half_yb":
            col = np.where((x + y * 0.2 > 0)[..., None], np.array(YEL), np.array(BLK))
        elif des == "red_cross":
            col = np.where(((np.abs(x) < 0.17) | (np.abs(y) < 0.17))[..., None], np.array(WHT), np.array(RED))
        else:
            sw = np.sin(ang * 3 + r * 5.0) > 0
            col = np.where(sw[..., None], np.array(BLK), np.array(WHT))
        col = col.astype(np.float32)
        boards = (x + 1) * 3.5 + 0.2 * i
        seam = np.abs(boards - np.round(boards))
        grain = 0.86 + 0.28 * vnoise(S, S, 4, 40, rng)
        bidx = np.floor(boards).astype(int)
        btone = 0.92 + 0.16 * rng.random(12)[np.clip(bidx, 0, 11)]
        col *= (grain * btone)[..., None]
        chip = vnoise(S, S, 22, 22, rng) + 0.5 * vnoise(S, S, 60, 60, rng) + 0.35 * np.clip((r - 0.55) / 0.4, 0, 1)
        wood = np.array(NAT) * 0.8 * grain[..., None]
        if des != "natural":
            col = np.where((chip > 1.22)[..., None], wood, col)                            # worn paint shows the lime wood
        col *= np.where(seam < 0.04, 0.55, 1.0)[..., None]
        rim = r > 0.88
        rimc = np.array((0.42, 0.30, 0.17)) * (0.8 + 0.3 * vnoise(S, S, 30, 30, rng))[..., None]
        stitch = (np.abs(ang * 14 / math.pi - np.round(ang * 14 / math.pi)) < 0.12) & (r > 0.9) & (r < 0.97)
        rimc = np.where(stitch[..., None], rimc * 0.45, rimc)
        col = np.where(rim[..., None], rimc, col)
        col *= np.where((r > 0.85) & (r < 0.885), 0.6, 1.0)[..., None]
        col *= (0.85 + 0.2 * vnoise(S, S, 5, 5, rng))[..., None]
        arr[:, i * S:(i + 1) * S, :3] = np.clip(col, 0, 1)
        arr[:, i * S:(i + 1) * S, 3] = 1
    return make_image("lb_shields", arr)


# ---------------------------------------------------------------- materials
_M = {}


def _nt(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]


def _set_spec(b, v):
    for nm in ("Specular IOR Level", "Specular"):
        if nm in b.inputs:
            b.inputs[nm].default_value = v


def _maprange(nt, src, a0, a1, b0, b1, smooth=False):
    n = nt.nodes.new("ShaderNodeMapRange")
    if smooth:
        n.interpolation_type = "SMOOTHSTEP"
    n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = a0, a1
    n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = b0, b1
    nt.links.new(src, n.inputs["Value"])
    return n.outputs[0]


def _math(nt, op, a, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, s in enumerate((a, b)):
        if s is None:
            continue
        if isinstance(s, (int, float)):
            n.inputs[i].default_value = s
        else:
            nt.links.new(s, n.inputs[i])
    return n.outputs[0]


def _scale(nt, col, fac):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = "SCALE"
    nt.links.new(col, n.inputs[0])
    if isinstance(fac, (int, float)):
        n.inputs[3].default_value = fac
    else:
        nt.links.new(fac, n.inputs[3])
    return n.outputs[0]


def _mix(nt, a, b, fac):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    for sock, s in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(s, (int, float)):
            sock.default_value = s
        elif isinstance(s, tuple):
            sock.default_value = (*s, 1)
        else:
            nt.links.new(s, sock)
    return n.outputs[2]


def wood_mat(name, hull=False, rough=0.78):
    m, nt, b = _nt(name)
    uv = nt.nodes.new("ShaderNodeUVMap")
    att = nt.nodes.new("ShaderNodeAttribute")
    att.attribute_name = "Col"
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.42, 6.5, 1.0)
    nt.links.new(uv.outputs[0], mp.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 4.0
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Roughness"].default_value = 0.62
    nt.links.new(mp.outputs[0], nz.inputs["Vector"])
    grain = _maprange(nt, nz.outputs["Fac"], 0.32, 0.7, 0.5, 1.3)
    nz2 = nt.nodes.new("ShaderNodeTexNoise")
    nz2.inputs["Scale"].default_value = 0.33
    nz2.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], nz2.inputs["Vector"])
    patch = _maprange(nt, nz2.outputs["Fac"], 0.33, 0.7, 0.82, 1.14)
    col = _scale(nt, att.outputs["Color"], _math(nt, "MULTIPLY", grain, patch))
    # silvered, weathered patches
    grey = _maprange(nt, nz2.outputs["Fac"], 0.52, 0.78, 0.0, 0.32)
    col = _mix(nt, col, (0.20, 0.175, 0.145), grey)
    # knots: sparse dark eyes in the grain
    kmp = nt.nodes.new("ShaderNodeMapping")
    kmp.inputs["Scale"].default_value = (0.3, 1.1, 1.0)
    nt.links.new(uv.outputs[0], kmp.inputs["Vector"])
    kv = nt.nodes.new("ShaderNodeTexVoronoi")
    kv.inputs["Scale"].default_value = 1.0
    nt.links.new(kmp.outputs[0], kv.inputs["Vector"])
    knot = _maprange(nt, kv.outputs["Distance"], 0.035, 0.085, 0.75, 0.0)
    col = _mix(nt, col, (0.04, 0.024, 0.012), knot)
    height = nz.outputs["Fac"]
    if hull:
        suv = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(uv.outputs[0], suv.inputs[0])
        u, v = suv.outputs[0], suv.outputs[1]
        # lap shadow under each strake's lower edge, a worn light upper edge, scarf joints
        col = _scale(nt, col, _maprange(nt, v, 0.0, 0.16, 0.50, 1.0))
        col = _scale(nt, col, _maprange(nt, v, 0.86, 1.0, 1.0, 1.22))
        sc = _math(nt, "FRACT", _math(nt, "DIVIDE", u, 11.0))
        col = _scale(nt, col, _maprange(nt, sc, 0.0, 0.007, 0.45, 1.0))
        # tar: darker toward the water, with a ragged edge
        so = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], so.inputs[0])
        z = so.outputs[2]
        zz = _math(nt, "ADD", z, _maprange(nt, nz2.outputs["Fac"], 0.3, 0.7, -0.45, 0.45))
        tar = _maprange(nt, zz, 0.1, 1.6, 0.72, 0.0, smooth=True)
        col = _mix(nt, col, C["tar"], tar)
        # a pale salt line just above the water
        salt = _math(nt, "MULTIPLY", _maprange(nt, zz, 0.0, 0.5, 0.0, 1.0), _maprange(nt, zz, 0.5, 1.1, 1.0, 0.0))
        col = _mix(nt, col, (0.30, 0.29, 0.27), _math(nt, "MULTIPLY", salt, 0.22))
        # rivets through the lap
        du = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", _math(nt, "FRACT", _math(nt, "DIVIDE", u, 0.85)), 0.5), 0.85)
        dv = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", v, 0.17), 0.72)
        cx = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(du, cx.inputs[0])
        nt.links.new(dv, cx.inputs[1])
        ln = nt.nodes.new("ShaderNodeVectorMath")
        ln.operation = "LENGTH"
        nt.links.new(cx.outputs[0], ln.inputs[0])
        riv = _maprange(nt, ln.outputs["Value"], 0.075, 0.115, 1.0, 0.0)
        halo = _maprange(nt, ln.outputs["Value"], 0.11, 0.24, 0.35, 0.0)
        col = _mix(nt, col, (0.16, 0.07, 0.03), halo)       # rust bloom
        col = _mix(nt, col, (0.035, 0.033, 0.035), riv)
        height = _math(nt, "ADD", height, _math(nt, "MULTIPLY", riv, 1.5))
        nt.links.new(_maprange(nt, z, 0.0, 1.2, 0.42, rough), b.inputs["Roughness"])
    else:
        b.inputs["Roughness"].default_value = rough
    nt.links.new(col, b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.06
    nt.links.new(height, bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    _set_spec(b, 0.25)
    return m


def col_mat(name, rough=0.8, metal=0.0, spec=0.25, noise=0.0, nscale=2.0):
    """A material coloured by the 'Col' attribute, with optional mottling."""
    m, nt, b = _nt(name)
    att = nt.nodes.new("ShaderNodeAttribute")
    att.attribute_name = "Col"
    col = att.outputs["Color"]
    if noise > 0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = nscale
        nz.inputs["Detail"].default_value = 4.0
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        col = _scale(nt, col, _maprange(nt, nz.outputs["Fac"], 0.3, 0.7, 1.0 - noise, 1.0 + noise))
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.25
        bump.inputs["Distance"].default_value = 0.04
        nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs[0], b.inputs["Normal"])
    nt.links.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    _set_spec(b, spec)
    return m


def carve_mat(name):
    """Carved and painted oak: chisel facets (voronoi cells as shallow scales), paint worn back to the wood in patches."""
    m, nt, b = _nt(name)
    att = nt.nodes.new("ShaderNodeAttribute")
    att.attribute_name = "Col"
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vo = nt.nodes.new("ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = 4.5
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.6
    nz.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    col = _mix(nt, att.outputs["Color"], C["carve"], _maprange(nt, nz.outputs["Fac"], 0.5, 0.72, 0.0, 0.7))
    col = _scale(nt, col, _maprange(nt, vo.outputs["Distance"], 0.0, 0.05, 0.55, 1.0))
    col = _scale(nt, col, _maprange(nt, nz.outputs["Fac"], 0.3, 0.7, 0.8, 1.15))
    nt.links.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.5
    _set_spec(b, 0.35)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    bump.inputs["Distance"].default_value = 0.05
    nt.links.new(_maprange(nt, vo.outputs["Distance"], 0.0, 0.09, 0.0, 1.0), bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    return m


def cloth_mat(name, rgb, sail_img=None):
    """Wool cloth: diffuse plus a little translucency (the sail glows when the sun is behind it). With sail_img: striped by UV."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    out = nt.nodes["Material Output"]
    team = nt.nodes.new("ShaderNodeRGB")
    team.name = "team_rgb"
    team.outputs[0].default_value = (*rgb, 1)
    col = team.outputs[0]
    d = nt.nodes.new("ShaderNodeBsdfDiffuse")
    t = nt.nodes.new("ShaderNodeBsdfTranslucent")
    if sail_img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = sail_img
        tex.extension = "EXTEND"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex.outputs["Color"], sep.inputs[0])
        col = _mix(nt, CANVAS, team.outputs[0], sep.outputs[1])
        col = _scale(nt, col, _math(nt, "MULTIPLY", sep.outputs[0], 1.3))
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.2
        bump.inputs["Distance"].default_value = 0.05
        nt.links.new(sep.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs[0], d.inputs["Normal"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.36
    nt.links.new(col, d.inputs["Color"])
    nt.links.new(col, t.inputs["Color"])
    nt.links.new(d.outputs[0], mix.inputs[1])
    nt.links.new(t.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def shield_mat(name, img):
    m, nt, b = _nt(name)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.62
    _set_spec(b, 0.3)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.3
    bump.inputs["Distance"].default_value = 0.03
    nt.links.new(tex.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    return m


MAT_ORDER = ["hull", "wood", "matte", "paint", "metal", "gold", "rope", "carve", "shield", "sail", "team", "canvas"]


def make_materials():
    if _M:
        return _M
    _M["hull"] = wood_mat("lb_hull", hull=True)
    _M["wood"] = wood_mat("lb_wood")
    _M["matte"] = col_mat("lb_matte", rough=0.9, spec=0.1, noise=0.10, nscale=6.0)
    _M["paint"] = col_mat("lb_paint", rough=0.6)
    _M["metal"] = col_mat("lb_metal", rough=0.42, metal=0.9, spec=0.5, noise=0.15, nscale=5.0)
    _M["gold"] = col_mat("lb_gold", rough=0.3, metal=1.0, spec=0.5)
    _M["rope"] = col_mat("lb_rope", rough=0.95, spec=0.05, noise=0.18, nscale=9.0)
    _M["carve"] = carve_mat("lb_carve")
    _M["shield"] = shield_mat("lb_shield", shield_image())
    _M["sail"] = cloth_mat("lb_sail", TEAM_RGB["blue"], sail_image())
    _M["team"] = cloth_mat("lb_team", TEAM_RGB["blue"])
    _M["canvas"] = cloth_mat("lb_canvas", CANVAS)
    return _M


def set_team(M, team):
    for k in ("sail", "team"):
        M[k].node_tree.nodes["team_rgb"].outputs[0].default_value = (*TEAM_RGB[team], 1)


# ---------------------------------------------------------------- mesh builder
class Builder:
    """Collects verts/faces with a material, a colour and UVs per face; tubes share vertices (smooth), boxes do not (crisp)."""

    def __init__(self, name, M):
        self.name = name
        self.mats = [M[k] for k in MAT_ORDER]
        self.index = {k: i for i, k in enumerate(MAT_ORDER)}
        self.v, self.f, self.m, self.c, self.uv, self.vc = [], [], [], [], [], []
        self.obj = None

    def vert(self, p):
        self.v.append((float(p[0]), float(p[1]), float(p[2])))
        self.vc.append((1.0, 1.0, 1.0))
        return len(self.v) - 1

    def face(self, ids, mname, col=(1, 1, 1), uv=None):
        self.f.append(tuple(ids))
        self.m.append(self.index[mname])
        self.c.append(col)
        self.uv.append(uv if uv is not None else [(0.0, 0.0)] * len(ids))
        for i in ids:
            self.vc[i] = col

    def quad(self, a, b, c, d, mname, col=(1, 1, 1), uv=None):
        self.face([self.vert(p) for p in (a, b, c, d)], mname, col, uv)

    def grid(self, rows, mname, col=(1, 1, 1), uvf=None, flip=False, colf=None):
        """rows[i][j] points; quads between neighbours; shared vertices. uvf(i, j) -> uv; colf(i, j) -> colour of the quad."""
        ids = [[self.vert(p) for p in row] for row in rows]
        for i in range(len(rows) - 1):
            for j in range(len(rows[i]) - 1):
                q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                if flip:
                    q.reverse()
                uv = [uvf(a, b) for a, b in q] if uvf else None
                self.face([ids[a][b] for a, b in q], mname, colf(i, j) if colf else col, uv)
        return ids

    def _frame(self, t, hint):
        h = Vector(hint)
        b = h - t * h.dot(t)
        if b.length < 1e-4:
            h = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((0, 1, 0))
            b = h - t * h.dot(t)
        b.normalize()
        return b, t.cross(b).normalized()

    def path_tube(self, pts, radii, mname, col=(1, 1, 1), seg=8, hint=(1, 0, 0), caps=True, colf=None):
        """A tube along a polyline; radii[i] is a number or (rb, rn): rb along the hint axis, rn across it."""
        n = len(pts)
        P = [Vector(p) for p in pts]
        rings, L = [], [0.0]
        for i in range(n):
            t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)])
            if t.length < 1e-9:
                t = Vector((0, 0, 1))
            t.normalize()
            b, nn = self._frame(t, hint)
            r = radii[i] if isinstance(radii, list) else radii
            rb, rn = (r if isinstance(r, (tuple, list)) else (r, r))
            rings.append([self.vert(P[i] + b * (math.cos(2 * math.pi * s / seg) * rb) + nn * (math.sin(2 * math.pi * s / seg) * rn))
                          for s in range(seg)])
            if i:
                L.append(L[-1] + (P[i] - P[i - 1]).length)
        for i in range(n - 1):
            cc = colf(i) if colf else col
            for s in range(seg):
                t2 = (s + 1) % seg
                self.face([rings[i][s], rings[i][t2], rings[i + 1][t2], rings[i + 1][s]], mname, cc,
                          [(L[i], s / seg), (L[i], (s + 1) / seg), (L[i + 1], (s + 1) / seg), (L[i + 1], s / seg)])
        if caps:
            for ring, i, flip in ((rings[0], 0, True), (rings[-1], n - 1, False)):
                pts2 = [self.vert(self.v[j]) for j in ring]
                c = self.vert(P[i])
                cc = colf(min(i, n - 2)) if colf else col
                for s in range(seg):
                    t2 = (s + 1) % seg
                    self.face([c, pts2[t2], pts2[s]] if flip else [c, pts2[s], pts2[t2]], mname, cc)
        return rings

    def tube(self, p0, p1, r0, r1, mname, col=(1, 1, 1), seg=8, caps=True, hint=(1, 0, 0)):
        if (Vector(p1) - Vector(p0)).length < 1e-6:
            return
        self.path_tube([p0, p1], [r0, r1], mname, col, seg=seg, caps=caps, hint=hint)

    def ellipsoid(self, c, radii, mname, col=(1, 1, 1), rot=None, nu=10, nv=7):
        c = Vector(c)
        R = rot.to_3x3() if rot is not None else Matrix.Identity(3)
        rows = []
        for j in range(nv + 1):
            th = math.pi * j / nv
            rows.append([c + R @ Vector((radii[0] * math.sin(th) * math.cos(2 * math.pi * i / nu),
                                         radii[1] * math.sin(th) * math.sin(2 * math.pi * i / nu), radii[2] * math.cos(th)))
                         for i in range(nu + 1)])
        ids = [[self.vert(p) for p in row[:-1]] for row in rows]
        for j in range(nv):
            for i in range(nu):
                n = (i + 1) % nu
                self.face([ids[j][i], ids[j + 1][i], ids[j + 1][n], ids[j][n]], mname, col)

    def capsule(self, p0, p1, r0, r1, mname, col=(1, 1, 1), seg=8):
        self.tube(p0, p1, r0, r1, mname, col, seg=seg, caps=False)
        self.ellipsoid(p0, (r0, r0, r0), mname, col, nu=seg, nv=5)
        self.ellipsoid(p1, (r1, r1, r1), mname, col, nu=seg, nv=5)

    def box(self, c, size, mname, col=(1, 1, 1), rot=None, taper=1.0):
        """Crisp box; taper scales the top face (x and y) for trapezoid chests."""
        c = Vector(c)
        R = rot.to_3x3() if rot is not None else Matrix.Identity(3)
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        loc = {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    k = taper if sz > 0 else 1.0
                    loc[(sx, sy, sz)] = Vector((sx * hx * k, sy * hy * k, sz * hz))
        faces = [((-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)), ((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)),
                 ((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)), ((-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)),
                 ((-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1)), ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))]
        long_axis = int(np.argmax(size))
        for fc in faces:
            pts = [loc[k] for k in fc]
            vary = [i for i in range(3) if abs(pts[0][i] - pts[2][i]) > 1e-9 or abs(pts[0][i] - pts[1][i]) > 1e-9]
            ua = long_axis if long_axis in vary else vary[0]
            va = [i for i in vary if i != ua][0]
            self.quad(*[c + R @ p for p in pts], mname, col, [(p[ua], p[va]) for p in pts])

    def rope(self, p0, p1, mname="rope", col=None, r=0.075, sag=0.0, seg=5, n=6):
        col = col or C["rope"]
        p0, p1 = Vector(p0), Vector(p1)
        if sag == 0.0:
            self.path_tube([p0, p1], [r, r], mname, col, seg=seg, caps=False)
            return
        pts = [p0.lerp(p1, i / n) - Vector((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]
        self.path_tube(pts, [r] * (n + 1), mname, col, seg=seg, caps=False)

    def append(self, other, mat):
        """Merge another builder, transformed by a 4x4 matrix."""
        off = len(self.v)
        for p in other.v:
            q = mat @ Vector(p)
            self.v.append((q.x, q.y, q.z))
        self.vc.extend(other.vc)
        self.f.extend(tuple(i + off for i in f) for f in other.f)
        self.m.extend(other.m)
        self.c.extend(other.c)
        self.uv.extend(other.uv)

    def points(self):
        return np.array(self.v, dtype=np.float64).reshape(-1, 3)

    def commit(self, parent=None):
        me = bpy.data.meshes.new(self.name + "_me")
        me.from_pydata(self.v, [], self.f)
        for mm in self.mats:
            me.materials.append(mm)
        me.polygons.foreach_set("material_index", self.m)
        me.polygons.foreach_set("use_smooth", [True] * len(self.f))
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        cols = np.ones((sum(len(f) for f in self.f), 4), dtype=np.float32)
        uvs = np.zeros((cols.shape[0], 2), dtype=np.float32)
        k = 0
        for f, c, uv in zip(self.f, self.c, self.uv):
            n = len(f)
            cols[k:k + n, :3] = c
            uvs[k:k + n] = uv
            k += n
        ca.data.foreach_set("color", cols.ravel())
        ul = me.uv_layers.new(name="UVMap")
        ul.data.foreach_set("uv", uvs.ravel())
        me.update()
        if self.obj is None:
            self.obj = bpy.data.objects.new(self.name, me)
            bpy.context.scene.collection.objects.link(self.obj)
            if parent is not None:
                self.obj.parent = parent
        else:
            old = self.obj.data
            self.obj.data = me
            bpy.data.meshes.remove(old)
        return self.obj


def smooth_path(pts, n):
    """Catmull-Rom resample of a polyline to n points."""
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    segs = len(P) - 3
    for i in range(n):
        x = i / (n - 1) * segs
        k = min(int(x), segs - 1)
        t = x - k
        p0, p1, p2, p3 = P[k], P[k + 1], P[k + 2], P[k + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return out


# ---------------------------------------------------------------- hull
def station_ys(n=72):
    return [-HL + 2 * HL * (0.5 - 0.5 * math.cos(math.pi * i / n)) for i in range(n + 1)]


def build_hull(B):
    ys = station_ys()
    rng = random.Random(3)
    tone = [0.82 + 0.36 * rng.random() for _ in range(STRAKES)]
    step = 0.15
    for sgn in (1, -1):
        for si in range(STRAKES):
            v0, v1 = si / STRAKES, (si + 1) / STRAKES
            out = 0.10 if si == WALE else 0.0
            lap = (step if si else 0.0) + out
            base = C["wale"] if si == WALE else (C["rail"] if si == STRAKES - 1 else (C["plank"] if si % 2 else C["plank_d"]))
            col = mulc(base, tone[si] if si < STRAKES - 1 else 0.62)
            lo = [hullpt(y, v0, sgn, 0.0, lap) for y in ys]
            hi = [hullpt(y, v1, sgn, 0.0, out) for y in ys]
            uo = 5.3 * si + (2.1 if sgn < 0 else 0.0)

            def uvf(i, j, uo=uo):
                return (ys[j] + uo, float(i))
            B.grid([lo, hi], "hull", col, uvf, flip=sgn < 0)
            if si:      # the plank's lower edge (the step down to the strake below)
                under = [hullpt(y, v0, sgn, 0.0, 0.0) for y in ys]
                B.grid([under, lo], "hull", mulc(col, 0.5), lambda i, j: (ys[j], 0.0), flip=sgn < 0)
            if si == WALE:
                top_in = [hullpt(y, v1, sgn, 0.0, 0.0) for y in ys]
                B.grid([hi, top_in], "hull", col, lambda i, j: (ys[j], 0.9), flip=sgn < 0)
        # inner skin and the frames' shadow lines, the rail
        th = 0.42
        rows = [[hullpt(y, v, sgn, th) for y in ys] for v in [i / 12 for i in range(13)]]
        B.grid(rows, "wood", C["inner"], lambda i, j: (ys[j], i * 0.6), flip=sgn > 0,
               colf=lambda i, j: mulc(C["inner"], (0.6 + 0.07 * i) * (0.86 if (i % 3) == 0 else 1.0)))
        # gunwale rail: a light oak cap with a bead outside and inside
        def rail(y, dx, dz):
            p = hullpt(y, 1.0, sgn, 0.0, 0.0)
            return (p[0] + sgn * dx, p[1], p[2] + dz)
        prof = [(0.20, -0.42), (0.26, -0.20), (0.24, 0.0), (0.16, 0.16), (-0.30, 0.2), (-0.56, 0.12), (-0.62, -0.10), (-0.52, -0.34)]
        rows = [[rail(y, dx, dz) for y in ys] for dx, dz in prof]
        B.grid(rows, "wood", C["rail"], lambda i, j: (ys[j], i * 0.2), flip=sgn < 0)
        # a painted moulding line under the rail (red ochre, as on Skuldelev 5)
        rows = [[rail(y, 0.17, -0.62) for y in ys], [rail(y, 0.215, -0.52) for y in ys], [rail(y, 0.205, -0.42) for y in ys]]
        B.grid(rows, "paint", (0.40, 0.09, 0.05), flip=sgn < 0,
               colf=lambda i, j: (0.40, 0.09, 0.05) if (j // 2) % 2 else (0.55, 0.36, 0.08))        # cable moulding: red and ochre
    # keel
    kp = [warp((0, y, keel_z(y) - 0.25)) for y in ys[2:-2]]
    B.path_tube(kp, [(0.22, 0.34)] * len(kp), "wood", C["dark"], seg=4, hint=(1, 0, 0))
    # deck: loose boards in bays between the frames
    nb = 10
    rng = random.Random(5)
    btone = [[0.62 + 0.7 * rng.random() for _ in range(nb)] for _ in range(20)]

    def wd(y):
        return max(inner_x(y, DECK_Z) - 0.03, 0.03)
    rows = []
    for j in range(nb + 1):
        rows.append([warp((-wd(y) + 2 * wd(y) * j / nb, y, DECK_Z)) for y in ys])
    B.grid(rows, "wood", C["deck"], lambda i, j: (ys[j] + 3.1 * i, i * 0.55), flip=True,
           colf=lambda i, j: mulc(C["deck"], btone[int((ys[j] + HL) / PORT_SP) % 20][i]))
    # frames (ribs) with knees between the oar ports, and the beam ends at deck level
    for sgn in (1, -1):
        for y in [PORT_Y[0] - PORT_SP * 0.5] + [py + PORT_SP * 0.5 for py in PORT_Y]:
            pts = []
            for k in range(7):
                z = lerp(DECK_Z - 0.1, sheer_z(y) - 0.45, k / 6)
                p = hullpt(y, v_of_z(y, z), sgn, 0.42 + 0.18)
                pts.append(p)
            B.path_tube(pts, [(0.2, 0.26)] * 7, "wood", C["oak"], seg=4, hint=(0, 1, 0))
            p = warp((0, y, DECK_Z + 0.02))
            w = wd(y)
            B.box((sgn * w * 0.5, p[1], DECK_Z + 0.03), (w, 0.34, 0.1), "wood", mulc(C["oak"], 0.8))
        # inner stringer under the ports
        pts = [hullpt(y, PORT_V - 0.13, sgn, 0.42 + 0.12) for y in ys[8:-8]]
        B.path_tube(pts, [(0.14, 0.2)] * len(pts), "wood", C["oak"], seg=4, hint=(0, 0, 1))
    # oar ports: a dark hole with a worn lighter ring and the slit for the blade (aft, upward)
    for sgn in (1, -1):
        for y in PORT_Y:
            p = Vector(hullpt(y, PORT_V, sgn))
            n = hull_normal(y, PORT_V, sgn)
            B.tube(p - n * 0.02, p + n * 0.05, 0.36, 0.36, "wood", mulc(C["rail"], 0.75), seg=12)
            B.tube(p + n * 0.02, p + n * 0.07, 0.25, 0.25, "matte", (0.012, 0.01, 0.01), seg=12)
            B.box(p + n * 0.045 + Vector((0, 0.24, 0.2)), (0.06, 0.34, 0.1), "matte", (0.012, 0.01, 0.01),
                  rot=Matrix.Rotation(math.radians(-40), 4, "X"))


def stem_loft(B, path, col):
    """The stem/stern timber below the carving: a wedge section with the cutwater outside, lofted along a path in the YZ plane."""
    P = [Vector(p) for p in path]
    sec = [(-0.34, -0.55), (-0.34, 0.2), (-0.1, 0.62), (0.1, 0.62), (0.34, 0.2), (0.34, -0.55)]      # (athwart, outward)
    rows = [[] for _ in sec]
    L = 0.0
    Ls = []
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        nrm = Vector((0, t.z, -t.y))
        if nrm.y * p.y < 0:
            nrm = -nrm
        if i:
            L += (p - P[i - 1]).length
        Ls.append(L)
        for k, (a, o) in enumerate(sec):
            rows[k].append(p + Vector((a, 0, 0)) + nrm * o)
    rows.append(rows[0])
    B.grid(rows, "wood", col, lambda i, j: (Ls[j], i * 0.3), flip=P[0].y > 0)


def stem_paths():
    """Centre lines (YZ plane) of the bow and stern posts from the keel up to the sheer."""
    out = []
    for sg, prof in ((-1, BOW_PROF), (1, STERN_PROF)):
        pts = []
        for i in range(8):
            y = sg * lerp(0.80, 1.0, i / 8) * HL
            pts.append(Vector(warp((0, y, keel_z(y) - 0.05))))
        ztop = prof[-1][0]
        for i in range(1, 15):
            z = ztop * i / 14
            pts.append(Vector((0, sg * stem_y(z, sg < 0), z)))
        out.append(pts)
    return out


def build_stems(B):
    for pts in stem_paths():
        stem_loft(B, pts, mulc(C["rail"], 0.55))


# ---------------------------------------------------------------- the carvings
HEAD_PIVOT = Vector((0, -26.55, 15.55))
HEAD_PITCH = math.radians(14.0)
HEAD_SCALE = 1.3
NECK_PTS = [(25.5, 7.4), (25.52, 8.6), (25.45, 9.8), (25.2, 11.0), (24.85, 12.2), (24.6, 13.3), (24.7, 14.3), (25.2, 15.0), (25.9, 15.4)]


def HP(a, b, c):
    f = Vector((0, -math.cos(HEAD_PITCH), -math.sin(HEAD_PITCH)))
    u = Vector((0, -math.sin(HEAD_PITCH), math.cos(HEAD_PITCH)))
    return HEAD_PIVOT + f * a + Vector((1, 0, 0)) * b + u * c


def neck_path(n=40):
    return smooth_path([Vector((0, -Y, z)) for Y, z in NECK_PTS], n)


def build_dragon_head(B):
    """The head, modelled at scale 1 around HEAD_PIVOT (build_carvings scales it by HEAD_SCALE)."""
    cw, cl, red, och = C["carve"], C["carve_l"], C["c_red"], C["c_ochre"]
    # skull, brow, snout
    B.ellipsoid(HP(0, 0, 0.02), (0.66, 1.15, 0.78), "carve", cw, rot=Matrix.Rotation(HEAD_PITCH, 4, "X"), nu=28, nv=18)
    snout = [HP(0.5, 0, 0.0), HP(1.4, 0, -0.02), HP(2.3, 0, -0.03), HP(2.95, 0, 0.04), HP(3.3, 0, 0.2)]
    B.path_tube(smooth_path(snout, 14), [(lerp(0.56, 0.33, i / 13), lerp(0.5, 0.3, i / 13)) for i in range(14)], "carve", cw, seg=20)
    B.ellipsoid(HP(3.28, 0, 0.3), (0.36, 0.36, 0.3), "carve", cw, nu=16, nv=10)                    # the upturned nose
    B.path_tube(smooth_path([HP(0.9, 0, 0.5), HP(1.8, 0, 0.36), HP(2.7, 0, 0.3), HP(3.2, 0, 0.52)], 12), [(0.09, 0.07)] * 12, "carve", cl, seg=8)   # nasal ridge
    for a in (1.15, 1.6, 2.05, 2.5):                                                               # carved bands over the snout
        B.path_tube([HP(a, q * (0.5 - 0.07 * a), 0.27 - 0.3 * abs(q) ** 2) for q in (-1, -0.6, 0, 0.6, 1)], [0.045] * 5, "carve", och, seg=6)
    for sx in (-1, 1):
        B.path_tube(smooth_path([HP(-0.1, sx * 0.5, 0.5), HP(0.5, sx * 0.56, 0.62), HP(1.1, sx * 0.44, 0.42), HP(1.5, sx * 0.36, 0.3)], 10),
                    [0.2, 0.22, 0.22, 0.21, 0.2, 0.18, 0.16, 0.14, 0.12, 0.09], "carve", cl, seg=10)    # brow ridge
        B.ellipsoid(HP(0.6, sx * 0.5, 0.2), (0.2, 0.32, 0.22), "carve", mulc(cw, 0.35), rot=Matrix.Rotation(HEAD_PITCH, 4, "X"), nu=10, nv=6)   # eye socket
        B.path_tube(smooth_path([HP(3.1, sx * 0.3, 0.34), HP(3.32, sx * 0.4, 0.5), HP(3.5, sx * 0.3, 0.36), HP(3.36, sx * 0.24, 0.22)], 8),
                    [0.06] * 8, "carve", cl, seg=8)                                                  # nostril curl
        # upper lip, curling up at the nose
        lip = [HP(0.25, sx * 0.56, -0.36), HP(1.2, sx * 0.5, -0.4), HP(2.2, sx * 0.4, -0.34), HP(3.0, sx * 0.3, -0.22), HP(3.45, sx * 0.22, -0.02)]
        B.path_tube(smooth_path(lip, 14), [0.07] * 14, "carve", och, seg=8)
        # cheek spiral
        sp = []
        for q in range(22):
            a = q / 21 * 2 * math.pi * 1.6
            rr = lerp(0.42, 0.06, q / 21)
            sp.append(HP(-0.25 + rr * math.cos(a), sx * (0.64 - 0.1 * (rr / 0.42) ** 2), -0.12 + rr * math.sin(a)))
        B.path_tube(sp, [0.055] * 22, "carve", och, seg=8)
        # ears swept back
        B.path_tube(smooth_path([HP(-0.5, sx * 0.42, 0.5), HP(-1.1, sx * 0.62, 0.95), HP(-1.75, sx * 0.72, 1.2)], 8),
                    [(0.2, 0.3), (0.2, 0.3), (0.18, 0.28), (0.16, 0.24), (0.13, 0.2), (0.1, 0.15), (0.07, 0.1), (0.03, 0.04)], "carve", cl, seg=10)
        # lower lip
        ll = [HP(0.1, sx * 0.44, -0.74), HP(1.0, sx * 0.4, -1.02), HP(1.9, sx * 0.31, -1.3), HP(2.55, sx * 0.2, -1.42)]
        B.path_tube(smooth_path(ll, 12), [0.065] * 12, "carve", och, seg=8)
    # skull crest (three lobes) continuing the neck's
    for k, a in enumerate((0.5, -0.1, -0.7)):
        base = HP(a, 0, 0.62)
        B.path_tube(smooth_path([base, HP(a - 0.3, 0, 1.0), HP(a - 0.9, 0, 1.15)], 8),
                    [(0.13, 0.34), (0.13, 0.32), (0.12, 0.28), (0.11, 0.24), (0.1, 0.18), (0.08, 0.13), (0.06, 0.08), (0.03, 0.04)],
                    "carve", red if k % 2 == 0 else cl, seg=10)
    # lower jaw, open, with a chin curl
    jaw = [HP(-0.2, 0, -0.62), HP(0.6, 0, -0.98), HP(1.5, 0, -1.3), HP(2.3, 0, -1.52), HP(2.75, 0, -1.5), HP(2.95, 0, -1.3)]
    B.path_tube(smooth_path(jaw, 14), [(lerp(0.5, 0.2, i / 13), lerp(0.3, 0.16, i / 13)) for i in range(14)], "carve", cw, seg=18)
    B.path_tube(smooth_path([HP(0.3, 0, -1.1), HP(0.0, 0, -1.5), HP(0.35, 0, -1.72), HP(0.6, 0, -1.5)], 10), [0.16, 0.16, 0.15, 0.14, 0.13, 0.12, 0.11, 0.1, 0.09, 0.07],
                "carve", och, seg=8)                                                                  # beard curl
    # mouth lining and tongue
    B.path_tube([HP(0.0, 0, -0.42), HP(1.4, 0, -0.44), HP(2.9, 0, -0.32)], [(0.4, 0.1), (0.36, 0.09), (0.22, 0.07)], "carve", red, seg=12)
    B.path_tube([HP(-0.1, 0, -0.66), HP(1.2, 0, -1.08), HP(2.5, 0, -1.4)], [(0.34, 0.1), (0.3, 0.09), (0.16, 0.07)], "carve", red, seg=12)
    B.ellipsoid(HP(-0.05, 0, -0.52), (0.4, 0.3, 0.26), "carve", mulc(red, 0.5), nu=12, nv=8)
    tongue = [HP(0.2, 0, -0.72), HP(1.2, 0, -0.92), HP(2.2, 0, -1.02), HP(2.9, 0, -0.86), HP(3.3, 0, -0.56)]
    B.path_tube(smooth_path(tongue, 12), [(lerp(0.2, 0.08, i / 11), lerp(0.1, 0.05, i / 11)) for i in range(12)], "carve", mulc(red, 1.25), seg=10)


def interlace(s, d, D):
    """Two-strand braid on the side of a post: returns (colour or None, relief height)."""
    lam, A, hw = 1.5, 0.5 * D, 0.2 * D
    a = A * math.sin(2 * math.pi * s / lam)
    e = min(abs(d - a), abs(d + a))
    if abs(d) > D * 0.84:
        return (C["c_ochre"], 0.04) if abs(d) < D * 1.0 else (None, 0.0)
    if e < hw:
        return C["c_ochre"], 0.045
    if e < hw + 0.05:
        return mulc(C["carve"], 0.4), -0.03
    return C["c_red"], -0.02


def carved_post(B, path, rad, panels, seg=56, line=None):
    """A post along a path in the YZ plane (elliptical section, rad[i] = (athwart, fore-aft)) whose two flat sides carry the
    interlace as real relief and paint between the given (s0, s1) stretches of its length."""
    n = len(path)
    L = [0.0]
    for i in range(1, n):
        L.append(L[-1] + (path[i] - path[i - 1]).length)
    X = Vector((1, 0, 0))
    ids, cols = [], []
    for i in range(n):
        t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        nn = t.cross(X).normalized()
        rb, rn = rad[i]
        inp = any(s0 <= L[i] <= s1 for s0, s1 in panels)
        row, crow = [], []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            ca, sa = math.cos(a), math.sin(a)
            col, h = C["carve"], 0.0
            if inp and abs(ca) > 0.3:
                cc, hh = interlace(L[i], sa * rn, rn * 0.95)
                if cc is not None:
                    col, h = cc, hh
            elif line and line[0] <= L[i] <= line[1] and abs(ca) > 0.3:
                q = abs(sa)
                if q < 0.28:
                    col, h = C["c_ochre"], 0.03
                elif q < 0.42:
                    col, h = mulc(C["carve"], 0.4), -0.02
                elif q < 0.8:
                    col = mulc(C["c_red"], 0.55)
            row.append(B.vert(path[i] + X * (ca * rb + math.copysign(h, ca)) + nn * (sa * rn)))
            crow.append(col)
        ids.append(row)
        cols.append(crow)
    for i in range(n - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            B.face([ids[i][k], ids[i][k2], ids[i + 1][k2], ids[i + 1][k]], "carve", cols[i][k])
    return L


def resample(path, step):
    P = [Vector(p) for p in path]
    L = sum((P[i + 1] - P[i]).length for i in range(len(P) - 1))
    return smooth_path(P, max(int(L / step), 8))


def build_carvings(B):
    """The prow (dragon head on a swan neck) and the spiral stern, straight into the static builder."""
    # neck
    neck = resample(neck_path(), 0.05)
    n = len(neck)
    rad = [(lerp(0.36, 0.5, i / (n - 1)), lerp(0.66, 0.62, i / (n - 1)) + 0.1 * math.sin(math.pi * i / (n - 1))) for i in range(n)]
    L = carved_post(B, neck, rad, [(1.3, 4.7), (5.4, 7.7)])
    och, red = C["c_ochre"], C["c_red"]

    def at(sv):
        i = min(range(n), key=lambda q: abs(L[q] - sv))
        return i, (neck[min(i + 1, n - 1)] - neck[max(i - 1, 0)]).normalized()
    for sv in (0.95, 5.05, 8.0):                                   # collars
        i, t = at(sv)
        B.path_tube([neck[i] - t * 0.17, neck[i] - t * 0.06, neck[i] + t * 0.06, neck[i] + t * 0.17],
                    [(rad[i][0] + 0.04, rad[i][1] + 0.04), (rad[i][0] + 0.11, rad[i][1] + 0.11), (rad[i][0] + 0.11, rad[i][1] + 0.11),
                     (rad[i][0] + 0.04, rad[i][1] + 0.04)], "carve", och, seg=28)
    for k, sv in enumerate((2.0, 3.0, 4.0, 5.6, 6.5, 7.4, 8.4)):   # crest: back-swept flame lobes down the back of the neck
        i, t = at(sv)
        back = Vector((0, t.z, -t.y))
        if back.y < 0:
            back = -back
        base = neck[i] + back * (rad[i][1] - 0.12)
        tip = base + back * 0.8 - t * 0.6
        mid = base + back * 0.52 + t * 0.14
        B.path_tube(smooth_path([base, mid, tip], 8), [(0.13, 0.36), (0.13, 0.34), (0.12, 0.3), (0.11, 0.26), (0.1, 0.2), (0.08, 0.14), (0.06, 0.09), (0.03, 0.04)],
                    "carve", red if k % 2 == 0 else C["carve_l"], seg=12)
    H = Builder("head", _M)
    build_dragon_head(H)
    build_dragon_details(H)
    B.append(H, Matrix.Translation(HEAD_PIVOT) @ Matrix.Scale(HEAD_SCALE, 4) @ Matrix.Translation(-HEAD_PIVOT))
    # stern
    pts = [(24.95, 6.9), (25.05, 8.2), (25.1, 9.4), (24.95, 10.6), (24.55, 11.8), (23.9, 12.8), (23.0, 13.5)]
    ctr = (22.75, 11.95)
    a0 = math.atan2(pts[-1][1] - ctr[1], pts[-1][0] - ctr[0])
    r0 = math.hypot(pts[-1][1] - ctr[1], pts[-1][0] - ctr[0])
    for q in range(1, 48):
        a = a0 + q / 47 * 2 * math.pi * 1.8
        r = lerp(r0, 0.26, (q / 47) ** 0.8)
        pts.append((ctr[0] + r * math.cos(a), ctr[1] + r * math.sin(a)))
    path = resample([Vector((0, Y, z)) for Y, z in pts], 0.05)
    n2 = len(path)

    def taper(i):
        u = i / (n2 - 1)
        return (lerp(0.36, 0.2, u ** 1.2), 0.62 if u < 0.2 else lerp(0.62, 0.13, ((u - 0.2) / 0.8) ** 0.55))
    rad2 = [taper(i) for i in range(n2)]
    L2 = carved_post(B, path, rad2, [(1.4, 5.2)], line=(5.9, 99.0))
    for sv in (1.05, 5.5):
        i = min(range(n2), key=lambda q: abs(L2[q] - sv))
        t = (path[i + 1] - path[i - 1]).normalized()
        B.path_tube([path[i] - t * 0.17, path[i] - t * 0.06, path[i] + t * 0.06, path[i] + t * 0.17],
                    [(rad2[i][0] + 0.04, rad2[i][1] + 0.04), (rad2[i][0] + 0.11, rad2[i][1] + 0.11), (rad2[i][0] + 0.11, rad2[i][1] + 0.11),
                     (rad2[i][0] + 0.04, rad2[i][1] + 0.04)], "carve", och, seg=28)
    B.ellipsoid(path[-1], (0.3, 0.24, 0.24), "carve", och, nu=14, nv=8)


def build_dragon_details(B):
    """Teeth, eyes and nostrils."""
    bone = C["bone"]
    for sx in (-1, 1):
        for k, a in enumerate((0.75, 1.2, 1.65, 2.1, 2.55, 3.0)):                      # upper teeth; the front one is a fang
            b = lerp(0.47, 0.25, (a - 0.75) / 2.25)
            ln = 0.5 if k == 5 else (0.3 + 0.06 * (k % 2))
            B.tube(HP(a, sx * b, -0.36 + 0.05 * (a / 3.0)), HP(a + 0.06, sx * b, -0.36 + 0.05 * (a / 3.0) - ln), 0.1, 0.012, "paint", bone, seg=6)
        for k, a in enumerate((0.9, 1.35, 1.8, 2.25, 2.62)):                            # lower teeth
            b = lerp(0.4, 0.2, (a - 0.9) / 1.72)
            zj = lerp(-0.92, -1.36, (a - 0.6) / 2.0)
            ln = 0.46 if k == 4 else 0.26
            B.tube(HP(a, sx * b, zj), HP(a - 0.04, sx * b, zj + ln), 0.09, 0.012, "paint", bone, seg=6)
        B.ellipsoid(HP(0.64, sx * 0.6, 0.2), (0.12, 0.2, 0.15), "gold", C["gold"], rot=Matrix.Rotation(HEAD_PITCH, 4, "X"), nu=10, nv=6)
        B.ellipsoid(HP(0.72, sx * 0.69, 0.2), (0.05, 0.08, 0.1), "matte", (0.01, 0.01, 0.01), rot=Matrix.Rotation(HEAD_PITCH, 4, "X"), nu=8, nv=5)
        B.ellipsoid(HP(3.36, sx * 0.24, 0.36), (0.06, 0.08, 0.06), "matte", (0.01, 0.01, 0.01), nu=6, nv=4)


# ---------------------------------------------------------------- shields
def shield(B, c, n, r, design, yaw=0.0):
    n = Vector(n).normalized()
    up = Vector((0, 0, 1))
    t2 = (up - n * up.dot(n)).normalized()
    t1 = n.cross(t2)
    if yaw:
        R = Matrix.Rotation(yaw, 3, t2)
        n, t1 = R @ n, R @ t1
    c = Vector(c)
    di = SHIELD_DESIGNS.index(design)
    N = len(SHIELD_DESIGNS)
    seg = 24
    rings = [(0.0, 0.14), (0.35, 0.115), (0.7, 0.07), (0.93, 0.02), (1.0, 0.0)]
    ids = []
    uvs = []
    for rr, h in rings:
        row, ur = [], []
        for s in range(seg):
            a = 2 * math.pi * s / seg
            row.append(B.vert(c + n * h + (t1 * math.cos(a) + t2 * math.sin(a)) * (r * rr)))
            ur.append(((di + 0.5 - 0.5 * rr * math.cos(a) * 0.98) / N, 0.5 + 0.5 * rr * math.sin(a) * 0.98))
        ids.append(row)
        uvs.append(ur)
    for i in range(len(rings) - 1):
        for s in range(seg):
            t = (s + 1) % seg
            if i == 0:
                B.face([ids[0][0], ids[1][s], ids[1][t]], "shield", uv=[uvs[0][0], uvs[1][s], uvs[1][t]])
            else:
                B.face([ids[i][s], ids[i + 1][s], ids[i + 1][t], ids[i][t]], "shield", uv=[uvs[i][s], uvs[i + 1][s], uvs[i + 1][t], uvs[i][t]])
    B.tube(c - n * 0.1, c, r, r, "wood", mulc(C["oak"], 0.8), seg=seg)                  # rim and back
    B.tube(c + n * 0.1, c + n * 0.17, 0.4, 0.4, "metal", C["iron"], seg=12)            # boss flange
    B.ellipsoid(c + n * 0.16, (0.3, 0.3, 0.3), "metal", mulc(C["steel"], 0.6), nu=12, nv=8)


def build_shields(B):
    order = ["red", "yellow", "natural", "black", "quarter_ry", "yellow", "red_cross", "black", "natural", "half_yb", "red", "swirl"]
    for sgn in (1, -1):
        for j, y in enumerate(PORT_Y):
            des = order[(j + (5 if sgn < 0 else 0)) % len(order)]
            z = sheer_z(y) - 0.62
            v = v_of_z(y, z)
            n = hull_normal(y, v, sgn)
            n = Vector((n.x, n.y, -0.06)).normalized()
            p = Vector(hullpt(y, v, sgn)) + n * 0.36
            shield(B, p, n, 1.47, des, yaw=math.radians(5.5) * sgn)
            # the strap that hangs it from the shield batten
            B.rope(p + Vector((0, 0, 1.2)) - n * 0.2, Vector(hullpt(y, 1.0, sgn)) + Vector((0, 0, 0.12)), col=C["leather"], r=0.05)


# ---------------------------------------------------------------- mast, yard, rigging
def sail_frame(yaw):
    n = Vector((-math.sin(yaw), -math.cos(yaw), 0.0))      # down wind (the belly goes this way)
    e = Vector((math.cos(yaw), -math.sin(yaw), 0.0))       # toward the windward (port) yardarm
    return n, e


def yard_geom(state):
    z, yaw = (YARD_Z, YARD_YAW) if state == "sail" else (FURL_Z, FURL_YAW)
    n, e = sail_frame(yaw)
    c = Vector((0, MAST_Y, z)) + n * 0.62
    return c, n, e


def rail_pt(y, sgn, dz=0.15):
    p = hullpt(y, 1.0, sgn)
    return Vector((p[0] - sgn * 0.2, p[1], p[2] + dz))


def build_mast_rig(B, state):
    oak, pine = C["oak"], C["pine"]
    # mast (pine, tapering), mast fish (the long partner block), keelson hump
    pts = [Vector((0, MAST_Y, DECK_Z + (MAST_TOP - DECK_Z) * i / 10)) for i in range(11)]
    B.path_tube(pts, [lerp(0.6, 0.34, i / 10) for i in range(11)], "wood", mulc(pine, 0.8), seg=12)
    B.ellipsoid((0, MAST_Y, MAST_TOP - 2.2), (0.46, 0.46, 0.3), "wood", mulc(oak, 0.7), nu=10, nv=6)             # hounds
    fish = [Vector((0, MAST_Y + dy, DECK_Z + 0.35)) for dy in (-4.2, -3.0, -1.2, 0.0, 1.2, 3.0, 4.6)]
    B.path_tube(fish, [(0.25, 0.2), (0.8, 0.45), (1.15, 0.62), (1.25, 0.7), (1.15, 0.62), (0.8, 0.45), (0.25, 0.2)], "wood", oak, seg=10)
    for dz in (0.7, 1.0, 1.3):                                                                                      # rope woolding
        B.tube((0, MAST_Y, DECK_Z + 2.2 + dz), (0, MAST_Y, DECK_Z + 2.42 + dz), 0.63, 0.63, "rope", C["rope"], seg=12)
    hounds = Vector((0, MAST_Y, MAST_TOP - 2.2))
    # shrouds: three a side, led aft of the mast, set up with wooden toggles at the rail
    for sgn in (1, -1):
        for k, dy in enumerate((0.6, 2.3, 4.0)):
            foot = rail_pt(MAST_Y + dy, sgn, 0.0)
            tog = foot.lerp(hounds, 0.07)
            B.rope(hounds + Vector((sgn * 0.3, 0, -0.1 * k)), tog, r=0.085)
            B.rope(tog, foot, r=0.06)
            B.tube(tog - Vector((0, 0.32, 0)), tog + Vector((0, 0.32, 0)), 0.1, 0.1, "wood", oak, seg=6)
    # forestay to the neck of the prow, halyard led aft as the backstay
    B.rope(hounds, (0, -25.3, 9.6), r=0.085, sag=0.25)
    B.rope(Vector((0, MAST_Y, MAST_TOP - 1.0)), (0.5, 15.5, DECK_Z + 1.0), r=0.08, sag=0.3)
    B.box((0.5, 15.5, DECK_Z + 0.5), (0.5, 0.7, 1.0), "wood", oak)
    # yard: two tapered halves, parrel, robands
    c, n, e = yard_geom(state)
    half = SAIL_W / 2 + 1.3
    B.path_tube([c - e * half, c - e * half * 0.5, c, c + e * half * 0.5, c + e * half], [0.2, 0.3, 0.36, 0.3, 0.2], "wood", mulc(pine, 0.72), seg=10,
                hint=(0, 0, 1))
    for q in range(-1, 2):
        B.tube(c + e * (q * 0.34 - 0.1), c + e * (q * 0.34 + 0.1), 0.42, 0.42, "rope", C["rope_d"], seg=10)
    B.path_tube([c + e * 0.5, c - n * 1.15 + e * 0.35, c - n * 1.2 - e * 0.35, c - e * 0.5], [0.12] * 4, "rope", C["rope_d"], seg=6)   # parrel round the mast
    B.rope(c + Vector((0, 0, 0.3)), Vector((0, MAST_Y, MAST_TOP - 1.0)) + n * 0.4, r=0.08)                                                # halyard tie
    if state == "sail":
        for i in range(17):
            x = (i / 16 - 0.5) * SAIL_W
            B.tube(c + e * (x - 0.07), c + e * (x + 0.07), 0.3 + 0.08 * (1 - abs(x) / half), 0.3 + 0.08 * (1 - abs(x) / half), "rope", C["rope"], seg=8)
    else:
        furled_sail(B, c, n, e)
    # braces from the yardarms to the quarters
    for sg in (1, -1):
        B.rope(c + e * (sg * half * 0.98), rail_pt(15.0 if sg > 0 else 16.5, sg), r=0.065, sag=0.5 if state == "sail" else 0.2)
    # masthead: gilded vane (vedrviti)
    top = Vector((0, MAST_Y, MAST_TOP))
    B.tube(top, top + Vector((0, 0, 1.5)), 0.07, 0.04, "gold", C["gold"], seg=6)
    B.ellipsoid(top + Vector((0, 0, 1.55)), (0.13, 0.13, 0.13), "gold", C["gold"], nu=8, nv=5)


def furled_sail(B, c, n, e):
    """The sail gathered up to the lowered yard: a lumpy striped roll in gaskets."""
    rng = random.Random(9)
    ns = NSTRIPE * 4
    for i in range(ns):
        x0 = (i / ns - 0.5) * SAIL_W
        x1 = ((i + 1) / ns - 0.5) * SAIL_W
        r0 = 0.72 + 0.16 * math.sin(i * 1.9) + 0.08 * rng.random()
        r1 = 0.72 + 0.16 * math.sin((i + 1) * 1.9) + 0.08 * rng.random()
        k = (i * NSTRIPE // ns) % 2
        drop = Vector((0, 0, -0.78))
        B.path_tube([c + e * x0 + drop + n * 0.1, c + e * x1 + drop + n * 0.1], [(r0 * 0.92, r0), (r1 * 0.92, r1)], "team" if k == 0 else "canvas",
                    (1, 1, 1), seg=12, hint=(0, 0, 1), caps=i in (0, ns - 1))
    for i in range(9):
        x = (i / 8 - 0.5) * (SAIL_W - 1.0)
        p = c + e * x + Vector((0, 0, -0.5)) + n * 0.06
        B.path_tube([p - e * 0.07, p + e * 0.07], [(0.86, 1.0)] * 2, "rope", C["rope"], seg=12, hint=(0, 0, 1), caps=False)


def build_steer_oar(B):
    """The side rudder on the starboard quarter: broad blade, loom through a withy on the boss, short athwartships tiller."""
    sgn = -1
    y = 19.4
    oak = mulc(C["oak"], 0.85)
    hp = Vector(hullpt(y, 0.6, sgn))
    top = Vector((hp.x + sgn * 0.5, hp.y + 0.2, sheer_z(y) + 0.1))
    foot = Vector((hp.x + sgn * 1.0, hp.y + 1.4, -3.2))
    d = (foot - top).normalized()
    B.path_tube([top, top + d * 3.0], [0.2, 0.22], "wood", oak, seg=8)
    bl = [top + d * 3.0, top + d * 4.5, top + d * 6.5, top + d * 8.5, foot]
    B.path_tube(bl, [(0.16, 0.24), (0.14, 0.62), (0.12, 0.86), (0.1, 0.8), (0.07, 0.5)], "wood", oak, seg=10, hint=(1, 0, 0))
    boss = Vector(hullpt(y + 0.3, v_of_z(y, 2.6), sgn))
    B.path_tube([boss - Vector((sgn * 0.3, 0, 0)), boss + Vector((sgn * 0.55, 0, 0))], [0.6, 0.28], "wood", oak, seg=10)
    B.path_tube([boss + Vector((sgn * 0.5, 0, 0.3)), boss + Vector((sgn * 0.75, 0, 0)), boss + Vector((sgn * 0.5, 0, -0.3))], [0.09] * 3, "rope", C["rope_d"], seg=5)
    B.rope(top + d * 1.4, rail_pt(y, sgn), r=0.09, col=C["leather"])
    # tiller
    tl = top + d * 0.25
    B.path_tube([tl, tl + Vector((2.2, 0.1, 0.0))], [0.15, 0.1], "wood", oak, seg=6)
    return tl + Vector((2.0, 0.1, 0.0))


# ---------------------------------------------------------------- crew
def ik(a, c, l1, l2, hint):
    """Middle joint of a two-bone limb from a to c; hint is the bend direction."""
    a, c = Vector(a), Vector(c)
    d = c - a
    L = d.length
    if L > (l1 + l2) * 0.999:
        c = a + d * ((l1 + l2) * 0.999 / L)
        d = c - a
        L = d.length
    d.normalize()
    x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = math.sqrt(max(l1 * l1 - x * x, 0.0))
    hv = Vector(hint) - d * Vector(hint).dot(d)
    if hv.length < 1e-5:
        hv = Vector((0, 0, 1)) - d * d.z
    hv.normalize()
    return a + d * x + hv * h, c


def inner_x_world(yw, z):
    """Half width of the inside of the hull at WORLD y (after the end rake) and height z."""
    lo, hi = -HL, HL
    for _ in range(30):
        mid = (lo + hi) / 2
        if warp((0, mid, z))[1] < yw:
            lo = mid
        else:
            hi = mid
    return inner_x((lo + hi) / 2, z)


def seat_x(j):
    """Athwartships seat position of the oarsman at port j and the inboard length of his oar."""
    y = PORT_Y[j]
    hx = hull_x(y, PORT_V)
    inb = min(2.3, hx * 0.62)
    room = inner_x_world(hullpt(y, PORT_V, 1)[1] - 1.3, DECK_Z + 0.15)
    xs = max(min(hx - inb + 0.5, room - 0.78), 0.45)
    return xs, inb


def figure(B, base, yaw, style, seated=True, lean=0.0, hands=(None, None), turn=0.0, seat_h=CHEST_H, look=0.0):
    """A crewman. base = the point on the deck under the hips; yaw 0 faces the bow (-Y), pi the stern. lean > 0 = forward.
    hands = world targets for (left, right) or None (resting). Returns the shoulder points."""
    rng = style["rng"]
    R = Matrix.Rotation(yaw, 3, "Z")
    base = Vector(base)

    def W(dx, dy, dz):
        return base + R @ Vector((dx, dy, dz))
    tunic, pants, skin, hair = style["tunic"], style["pants"], style["skin"], style["hair"]
    hip_z = (seat_h + 0.3) if seated else 2.55
    hip = W(0, 0, hip_z)
    up = R @ Vector((0, -math.sin(lean), math.cos(lean)))
    fwd = R @ Vector((0, -math.cos(lean), -math.sin(lean)))
    side = R @ Vector((1, 0, 0))
    sh_c = hip + up * 1.55
    # legs
    for sx in (-1, 1):
        h = hip + side * (sx * 0.3)
        if seated:
            foot = W(sx * 0.42, -1.75, 0.14)
            hint = Vector((0, 0, 1))
        else:
            foot = W(sx * 0.36, 0.05 * sx, 0.14)
            hint = R @ Vector((0, -1, 0))
        knee, foot = ik(h, foot, 1.3, 1.3, hint)
        B.capsule(h, knee, 0.3, 0.23, "matte", pants, seg=8)
        B.capsule(knee, foot, 0.22, 0.16, "matte", style["wraps"], seg=8)
        B.ellipsoid(foot + R @ Vector((0, -0.16, -0.02)), (0.17, 0.33, 0.14), "matte", C["leather"], rot=Matrix.Rotation(yaw, 4, "Z"), nu=8, nv=5)
        if seated:      # the tunic's skirt over the thighs
            B.capsule(h, h.lerp(knee, 0.55), 0.33, 0.3, "matte", tunic, seg=8)
    # torso
    waist, chest = hip + up * 0.55, hip + up * 1.2
    B.path_tube([hip - up * 0.12, hip + up * 0.2, waist, chest, sh_c], [(0.5, 0.36), (0.52, 0.36), (0.5, 0.34), (0.66, 0.42), (0.6, 0.34)], "matte", tunic,
                seg=12, hint=side)
    B.ellipsoid(sh_c, (0.62, 0.36, 0.26), "matte", tunic, rot=R.to_4x4() @ Matrix.Rotation(lean, 4, "X"), nu=10, nv=6)
    B.path_tube([waist - up * 0.09, waist + up * 0.09], [(0.54, 0.38)] * 2, "matte", C["leather"], seg=12, hint=side, caps=False)
    if not seated:
        B.path_tube([hip + up * 0.2, hip - up * 0.9], [(0.54, 0.38), (0.66, 0.5)], "matte", tunic, seg=12, hint=side)
    if style.get("cloak"):
        back = sh_c - fwd * 0.3
        B.path_tube([back + up * 0.12, back - up * 1.3 - fwd * 0.2, back - up * 2.6 - fwd * 0.3], [(0.74, 0.3), (0.86, 0.34), (0.92, 0.26)], "matte",
                    style["cloak"], seg=12, hint=side)
    # arms
    sh = []
    for k, sx in enumerate((1, -1)):
        s = sh_c + side * (sx * 0.62) - up * 0.06
        sh.append(s)
        tgt = hands[k]
        if tgt is None:
            if seated:
                tgt = hip + side * (sx * 0.42) + fwd * 0.95 + up * 0.28      # hand on the knee
            else:
                tgt = s - up * 1.6 + side * (sx * 0.12) + fwd * 0.15
        el, hd = ik(s, tgt, 0.9, 0.9, -up * 0.7 + side * sx * 0.8 - fwd * 0.3)
        B.capsule(s, el, 0.22, 0.18, "matte", tunic, seg=8)
        B.capsule(el, hd, 0.17, 0.13, "matte", tunic if not style.get("bare_arms") else skin, seg=8)
        B.ellipsoid(hd, (0.15, 0.15, 0.15), "matte", skin, nu=8, nv=5)
    # head
    hr = R.to_4x4() @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(lean * 0.4 + look, 4, "X")
    hc = sh_c + up * 0.5 + (hr.to_3x3() @ Vector((0, -0.04, 0.06)))
    B.tube(sh_c + up * 0.1, hc, 0.17, 0.16, "matte", skin, seg=8, caps=False)
    B.ellipsoid(hc, (0.33, 0.37, 0.41), "matte", skin, rot=hr, nu=12, nv=8)
    H3 = hr.to_3x3()
    B.ellipsoid(hc + H3 @ Vector((0, -0.36, -0.02)), (0.06, 0.08, 0.08), "matte", mulc(skin, 0.85), rot=hr, nu=6, nv=4)   # nose
    if style["beard"]:
        B.ellipsoid(hc + H3 @ Vector((0, -0.2, -0.3)), (0.27, 0.24, 0.3), "matte", hair, rot=hr, nu=10, nv=6)
    hat = style["hat"]
    if hat == "helm":      # rounded iron cap with a nasal (Gjermundbu-like, no horns)
        B.ellipsoid(hc + H3 @ Vector((0, 0.0, 0.13)), (0.37, 0.41, 0.36), "metal", C["steel"], rot=hr, nu=12, nv=8)
        B.box(hc + H3 @ Vector((0, -0.4, 0.0)), (0.09, 0.07, 0.34), "metal", C["steel"], rot=hr)
        B.path_tube([hc + H3 @ Vector((0, 0, 0.05)), hc + H3 @ Vector((0, 0, 0.12))], [(0.39, 0.43)] * 2, "metal", mulc(C["steel"], 0.6), seg=12,
                    hint=H3 @ Vector((1, 0, 0)), caps=False)
    elif hat == "cap":     # wool cap
        B.ellipsoid(hc + H3 @ Vector((0, 0.03, 0.17)), (0.36, 0.4, 0.33), "matte", style["capc"], rot=hr, nu=12, nv=8)
    else:
        B.ellipsoid(hc + H3 @ Vector((0, 0.07, 0.1)), (0.35, 0.38, 0.38), "matte", hair, rot=hr, nu=12, nv=8)
        if style.get("long"):
            B.ellipsoid(hc + H3 @ Vector((0, 0.24, -0.28)), (0.3, 0.2, 0.36), "matte", hair, rot=hr, nu=8, nv=6)
    return sh, hip


def crew_style(i):
    rng = random.Random(100 + i * 7)
    hat = rng.choice(["none", "none", "none", "cap", "cap", "helm"])
    return {"rng": rng, "tunic": mulc(rng.choice(TUNICS), 0.85 + 0.3 * rng.random()), "pants": rng.choice(PANTS),
            "wraps": mulc(rng.choice([(0.42, 0.36, 0.26), (0.3, 0.24, 0.15), (0.2, 0.16, 0.12)]), 1.0),
            "skin": rng.choice([C["skin"], C["skin2"]]), "hair": rng.choice(HAIR), "beard": rng.random() < 0.8, "hat": hat,
            "capc": mulc(rng.choice(TUNICS), 0.9), "long": rng.random() < 0.5, "bare_arms": rng.random() < 0.25}


def chest_pos(j, sgn):
    xs, _ = seat_x(j)
    return Vector((sgn * xs, hullpt(PORT_Y[j], PORT_V, sgn)[1] - 1.3, DECK_Z))


def build_chests(B):
    """Sea chests as rowing benches (trapezoid, iron-bound), a cask, coils, a spear sheaf and a tent roll."""
    rng = random.Random(21)
    for sgn in (1, -1):
        for j in range(NPORT):
            p = chest_pos(j, sgn)
            col = mulc(C["oak"], 0.7 + 0.5 * rng.random())
            room = inner_x_world(p.y, DECK_Z + 0.15)
            w = max(min(1.5, 2 * (room - abs(p.x)) - 0.06), 0.5)
            B.box(p + Vector((0, 0, CHEST_H * 0.45)), (w, 1.05, CHEST_H * 0.9), "wood", col, taper=0.86)
            B.box(p + Vector((0, 0, CHEST_H * 0.95)), (w * 0.9, 0.96, 0.12), "wood", mulc(col, 1.15))
            for dx in (-0.3 * w, 0.3 * w):
                B.box(p + Vector((dx, 0, CHEST_H * 0.5)), (0.1, 1.09, CHEST_H * 1.02), "metal", C["iron"], taper=0.9)
    # water cask by the mast, coiled lines, spears, a furled tent
    c = Vector((0.0, MAST_Y + 6.4, DECK_Z))
    pts = [c + Vector((0, 0, z)) for z in (0, 0.5, 1.0, 1.5, 2.0)]
    B.path_tube(pts, [0.62, 0.78, 0.82, 0.78, 0.62], "wood", mulc(C["oak"], 0.9), seg=14)
    for z in (0.3, 1.7):
        B.tube(c + Vector((0, 0, z)), c + Vector((0, 0, z + 0.12)), 0.74, 0.74, "metal", C["iron"], seg=14, caps=False)
    for (x, y, r) in ((0.0, -12.0, 0.75), (0.2, 12.2, 0.7)):
        for k in range(4):
            ring = [Vector((x + (r - 0.03 * k) * math.cos(a * math.pi / 6), y + (r - 0.03 * k) * math.sin(a * math.pi / 6), DECK_Z + 0.1 + 0.15 * k)) for a in range(13)]
            B.path_tube(ring, [0.09] * 13, "rope", mulc(C["rope"], 0.9 + 0.05 * k), seg=5, caps=False)
    for k in range(5):
        a = Vector((-0.5 + 0.13 * k, 7.5, DECK_Z + 0.2 + 0.04 * (k % 2)))
        b = Vector((-0.42 + 0.11 * k, 14.2, DECK_Z + 0.5))
        B.tube(a, b, 0.06, 0.05, "wood", mulc(C["pine"], 0.8), seg=5)
        B.path_tube([b, b + (b - a).normalized() * 0.5, b + (b - a).normalized() * 0.95], [(0.14, 0.05), (0.2, 0.04), (0.02, 0.02)], "metal", C["steel"], seg=6)
    B.capsule((-0.3, -14.6, DECK_Z + 0.42), (0.3, -19.0, DECK_Z + 0.9), 0.42, 0.36, "matte", (0.38, 0.33, 0.24), seg=10)


def oar_pose(j, sgn, t):
    """Pivot, direction and inboard length of an oar at phase t (0 = the catch, blade forward; 0.5 = the finish)."""
    p = t % 1.0
    y = PORT_Y[j]
    piv = Vector(hullpt(y, PORT_V, sgn))
    _, inb = seat_x(j)
    out = 10.6
    yaw = -math.radians(17.0) * math.cos(2 * math.pi * p)
    lift = math.sin(2 * math.pi * p)                     # +1 mid drive (blade deep), -1 mid recovery (blade high)
    tip_z = -0.25 - 0.95 * lift if lift > 0 else -0.25 - 1.9 * lift
    pitch = math.asin(min((piv.z - tip_z) / out, 0.9))
    d = Vector((sgn * math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), -math.sin(pitch)))
    return piv, d, inb, out


def oar(B, piv, d, inb, out):
    col = mulc(C["pine"], 0.78)
    a = piv - d * inb
    bs = piv + d * (out - 3.4)
    B.path_tube([a, a + d * 0.5, piv, bs], [0.11, 0.15, 0.17, 0.14], "wood", col, seg=7)
    B.path_tube([bs, bs + d * 0.8, bs + d * 2.0, bs + d * 3.0, bs + d * 3.4], [(0.14, 0.13), (0.3, 0.09), (0.4, 0.06), (0.34, 0.05), (0.12, 0.03)], "wood",
                mulc(col, 0.9), seg=8, hint=(0, 0, 1))


def build_rowers(B, t):
    """24 oarsmen on their chests pulling the 24 oars (row clip)."""
    p = t % 1.0
    for sgn in (1, -1):
        for j in range(NPORT):
            piv, d, inb, out = oar_pose(j, sgn, t)
            oar(B, piv, d, inb, out)
            st = crew_style(j * 2 + (1 if sgn > 0 else 0))
            cp = chest_pos(j, sgn)
            lean = math.radians(4.0 + 22.0 * math.cos(2 * math.pi * p - 0.35))        # forward at the catch, back at the finish
            h_out, h_in = piv - d * (inb - 0.85), piv - d * (inb - 0.18)
            hands = (h_out, h_in) if sgn < 0 else (h_in, h_out)                        # facing aft: his left hand is to starboard
            figure(B, cp, math.pi, st, seated=True, lean=lean, hands=hands, look=-0.15)


def build_sail_crew(B, tiller):
    """Under sail: the helmsman, the lookout in the bow, and part of the crew resting on their chests."""
    resting = [(1, 1, 0.3), (-1, 2, -0.4), (1, 4, 0.0), (-1, 5, 0.5), (1, 7, -0.3), (-1, 8, 0.2), (-1, 10, -0.2), (1, 10, 0.4), (1, 8, 0.0), (-1, 3, 0.3)]
    for k, (sgn, j, turn) in enumerate(resting):
        st = crew_style(40 + k)
        figure(B, chest_pos(j, sgn), math.pi if k % 3 else 0.0, st, seated=True, lean=math.radians(8 + 6 * (k % 3)), turn=turn)
    build_helmsman(B, tiller)
    st = crew_style(77)
    st.update(hat="helm", cloak=(0.16, 0.2, 0.13), beard=True)
    B.box((0, -21.4, 2.2), (1.3, 2.2, 0.25), "wood", mulc(C["deck"], 0.9))                 # the forepeak step he stands on
    hand = Vector((0.62, -22.0, 2.35 + 4.3))
    figure(B, (0, -21.4, 2.33), math.radians(6), st, seated=False, lean=math.radians(4), hands=(hand, None))
    B.tube((0.62, -21.9, 2.3), (0.66, -22.15, 2.3 + 7.4), 0.07, 0.055, "wood", mulc(C["pine"], 0.8), seg=6)   # his spear
    B.path_tube([Vector((0.66, -22.15, 9.7)), Vector((0.67, -22.17, 10.2)), Vector((0.675, -22.19, 10.75))], [(0.13, 0.05), (0.19, 0.04), (0.02, 0.02)],
                "metal", C["steel"], seg=6)


def build_helmsman(B, tiller):
    st = crew_style(55)
    st.update(hat="helm", cloak=(0.30, 0.07, 0.05), beard=True, tunic=(0.2, 0.15, 0.09))
    zt = 1.85
    B.box((0, 19.4, zt - 0.14), (2 * inner_x_world(20.4, zt - 0.2) + 0.4, 2.4, 0.25), "wood", mulc(C["deck"], 0.9))      # the small aft deck he stands on
    figure(B, (0.25, tiller.y + 0.35, zt), math.radians(-10), st, seated=False, lean=math.radians(3), hands=(None, tiller + Vector((-0.4, 0, 0.14))), turn=0.2)


def build_shipped_oars(B):
    """Oars stowed inboard along both sides under the rail (sail and beached)."""
    col = mulc(C["pine"], 0.78)
    for sgn in (1, -1):
        for r in range(6):
            z = DECK_Z + 2.1 + 0.3 * (r // 2)
            y0, y1 = -9.5 + 0.5 * r, 10.5 + 0.4 * r

            def P(y):
                return Vector(warp((sgn * (inner_x(y, z) - 0.38 - 0.28 * (r % 2)), y, z)))
            pts = [P(lerp(y0, y1, i / 6)) for i in range(7)]
            B.path_tube(pts[:6], [0.13] * 6, "wood", col, seg=6)
            B.path_tube([pts[5], pts[6]], [(0.13, 0.13), (0.07, 0.36)], "wood", col, seg=6, hint=(0, 0, 1))


def build_beach_props(B):
    for sgn in (1, -1):
        for y in (-8.0, 7.0):
            a = Vector(hullpt(y, 0.62, sgn))
            B.tube(a, a + Vector((sgn * 3.6, 0, -a.z - 2.2)), 0.26, 0.3, "wood", mulc(C["pine"], 0.7), seg=6)


# ---------------------------------------------------------------- dynamic parts
def sail_point(u, r, t):
    ph = 2 * math.pi * t
    yaw = lerp(YARD_YAW, FOOT_YAW, r)
    n, e = sail_frame(yaw)
    cu = 1 - (2 * u - 1) ** 2
    f = math.sin(0.5 * math.pi * min(r / 0.55, 1.0)) if r < 0.55 else 1.0 - 0.22 * ((r - 0.55) / 0.45) ** 2
    belly = 3.5 * (cu ** 0.72) * f * (1.0 + 0.07 * math.sin(ph))
    belly += 0.11 * abs(math.sin(math.pi * u * NSTRIPE * 2)) * min(r * 3.0, 1.0) * min(cu * 4.0, 1.0)      # each cloth bellies between its seams
    rip = 0.30 * math.sin(ph - 2.6 * u * math.pi + 2.0 * r) * r * cu
    lf = 0.2 * math.sin(ph * 2 + 5.0 * r) * (r ** 1.5) * (1 - cu) ** 2     # the leeches tremble
    x = (u - 0.5) * SAIL_W * (1.0 + 0.05 * r)
    z = YARD_Z - 0.32 - r * SAIL_H * (1.0 - 0.07 * cu * r)
    c = Vector((0, MAST_Y, z)) + n * 0.62
    return c + e * x + n * (belly + rip + lf)


def sail_surface(B, t):
    """The set sail: braced round, twisted, bellied; bolt rope, brails, the sheet, tack, bowline and the tacking spar."""
    nx, nz = NSTRIPE * 8, 24
    rows = [[sail_point(ix / nx, iz / nz, t) for ix in range(nx + 1)] for iz in range(nz + 1)]
    B.grid(rows, "sail", (1, 1, 1), lambda i, j: (j / nx, 1.0 - i / nz))
    edge = rows[0] + [r[-1] for r in rows[1:]] + rows[-1][::-1][1:] + [r[0] for r in rows[::-1][1:]]
    B.path_tube(edge, [0.085] * len(edge), "rope", C["rope"], seg=5, caps=False)
    for u in (0.25, 0.5, 0.75):                                   # brails (priare) on the fore side
        ix = int(u * nx)
        pts = []
        for iz in range(0, nz + 1, 2):
            p = rows[iz][ix]
            nn = (rows[iz][ix + 1] - rows[iz][ix - 1]).cross(rows[min(iz + 1, nz)][ix] - rows[max(iz - 1, 0)][ix]).normalized()
            if nn.y > 0:
                nn = -nn
            pts.append(p + nn * 0.07)
        B.path_tube(pts, [0.04] * len(pts), "rope", mulc(C["rope"], 0.8), seg=4, caps=False)
        B.rope(pts[-1], Vector((u * 2 - 1.0, MAST_Y + 0.8, DECK_Z + 1.2)), r=0.04, col=mulc(C["rope"], 0.8))
    clew_l, tack_w = rows[-1][0], rows[-1][-1]
    B.rope(clew_l, rail_pt(11.5, -1), r=0.075, sag=0.35)                                    # the sheet, to the lee quarter
    B.rope(tack_w, rail_pt(-15.5, 1), r=0.075, sag=0.15)                                    # the tack, forward
    heel = Vector((2.0, MAST_Y + 2.4, DECK_Z + 0.5))
    B.path_tube([heel, tack_w + (heel - tack_w).normalized() * 0.2], [0.17, 0.12], "wood", mulc(C["pine"], 0.7), seg=6)   # beitass
    B.box(heel, (0.7, 0.7, 0.5), "wood", C["oak"])
    B.rope(rows[nz // 2][-1], (0, -25.2, 8.8), r=0.055, sag=0.2)                           # bowline on the weather leech


def pennant(B, t, state):
    """The team streamer under the masthead vane: down wind under sail, aft when rowing, drooping on the beach."""
    ph = 2 * math.pi * t
    if state == "sail":
        d, droop, amp = Vector((-0.34, -0.94, 0)), 0.9, 0.9      # wind well aft: the streamer flies ahead and a little to leeward
    elif state == "row":
        d, droop, amp = Vector((0.1, 1.0, 0)), 1.2, 0.8
    else:
        d, droop, amp = Vector((-0.5, 0.86, 0)).normalized(), 4.2, 0.35
    side = Vector((-d.y, d.x, 0))
    n = 14
    L, H0 = 8.5, 1.9
    rows = [[], []]
    for i in range(n + 1):
        u = i / n
        h = H0 * (1 - u * 0.86)
        wave = amp * math.sin(ph * 2 - u * 5.5) * u
        p = Vector((0, MAST_Y, MAST_TOP + 0.9)) + d * (0.12 + L * u * (0.75 if state == "beached" else 1.0)) + side * wave
        p.z += -droop * u * u + 0.35 * amp * math.sin(ph * 2 - u * 4.0) * u
        rows[0].append(p)
        rows[1].append(p - Vector((0, 0, h)))
    B.grid(rows, "team", (1, 1, 1))


# ---------------------------------------------------------------- assembly
def build_static(M, state):
    """Everything that does not move within a clip (one builder)."""
    S = Builder("ship_static", M)
    build_hull(S)
    build_stems(S)
    build_carvings(S)
    build_shields(S)
    build_chests(S)
    tiller = build_steer_oar(S)
    build_mast_rig(S, state)
    if state == "sail":
        build_shipped_oars(S)
        build_sail_crew(S, tiller)
    elif state == "row":
        build_helmsman(S, tiller)
    else:
        build_shipped_oars(S)
        build_beach_props(S)
    return S


NO_CLOTH = False     # bake_longboat2.py --no-cloth: the `sail` clip carries a bare yard; the engine draws the sail and the streamer (longboat_sail.js)


def sail_anchors():
    """Ship-space points the runtime sail is hung from: yard centre, windward yardarm, foot centre, one unit down wind, the
    masthead, the mast at sail-foot height, one unit along the streamer."""
    n, e = sail_frame(YARD_YAW)
    c = Vector((0, MAST_Y, YARD_Z - 0.32)) + n * 0.62
    top = Vector((0, MAST_Y, MAST_TOP + 0.9))
    return [c, c + e * (SAIL_W / 2), c - Vector((0, 0, SAIL_H)), c + n, top, Vector((0, MAST_Y, YARD_Z - 0.32 - SAIL_H - 1.5)),
            top + Vector((-0.34, -0.94, 0)).normalized()]


def build_dynamic(M, state, t):
    D = Builder("ship_dyn", M)
    if state == "sail" and NO_CLOTH:
        D.tube((0, MAST_Y, MAST_TOP + 0.2), (0, MAST_Y, MAST_TOP + 0.5), 0.05, 0.05, "gold", C["gold"], seg=5)   # never empty
        return D
    pennant(D, t, state)
    if state == "sail":
        sail_surface(D, t)
    elif state == "row":
        build_rowers(D, t)
    return D
