"""Procedural Hanseatic cog for Blender (no add-ons, runs on 4.0 and 5.x). Imported by bake_cog.py.

Same conventions as the longboat (art/source/longboat/README.md): game bake units (a man-at-arms is 5 units tall, one tile = 6.36 units),
the ship points to -Y (the bow), +X is its LEFT side, z = 0 is the water line, +z up. Everything is built from python-side mesh builders
(verts / faces / material per face) so the per-frame parts (sail, pennants, banners) are rebuilt cheaply for every animation frame and the
bake can frame itself from the vertex arrays.

The cog (Bremen cog 1380, seals of Stralsund 1329 and Winchelsea c.1300): flat bottom, round clinker sides that flare from a narrow
bottom to a wide high gunwale, straight steeply raked stem (about 55 deg) and sternpost (about 68 deg), a stern rudder hung on the
sternpost with a tiller, through-beams poking out of the planking, a high crenellated forecastle and sterncastle, one tall mast with a
crenellated top castle (crow's nest) and one big square sail, shields hung on the castles, an anchor on a cathead, windlass and capstan.
The deck is left open (no passengers baked): see platforms() for the deck slots and castle platforms the engine fills.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

# ---------------------------------------------------------------- dimensions (units; a man is 5 tall)
HL0 = 18.8            # half length at the foot of the posts (water line)
RK_F, RK_S = 5.0, 3.4  # how far the stem / sternpost lean out over the height of the hull (stem 55 deg, sternpost 68 deg)
BEAM = 7.0            # half beam at the gunwale amidships
WB = 3.9              # half width of the flat bottom amidships
ZB = -2.6             # bottom (flat keel plank) height; the water line is z = 0
DECK_Z = 3.6          # main deck
SHEER_MID = 7.0       # gunwale height amidships (bulwark = 3.4 above the deck: a man stands waist deep behind it)
FORE_FLOOR = 9.4      # forecastle floor height
STERN_FLOOR = 10.4    # sterncastle floor height
PARAPET = 1.5
FORE_A0, STERN_A0 = 11.5, 8.5     # |y| of the castle front walls
MAST_Y = -2.6
MAST_TOP = 39.0
YARD_Z = 28.6
SAIL_W, SAIL_H = 24.0, 15.5
TOP_Z = 31.2          # top castle floor
HULL_UNITS = 42.0     # nominal hull length reported to the game (the water-line body is 37.6, the posts add to 46)


def Yend(v, bow):
    return HL0 + (RK_F if bow else RK_S) * v


def Y1(bow):
    return Yend(1.0, bow)


def sstep(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def gtaper(s):
    return max(1.0 - abs(s) ** 4.0, 0.0) ** 0.5


def zb(s):
    return ZB + 2.8 * sstep((abs(s) - 0.5) / 0.5)


def sheer(s):
    return SHEER_MID + (2.4 if s < 0 else 3.4) * abs(s) ** 3.0


def Xsv(s, v):
    return gtaper(s) * (WB + (BEAM - WB) * max(v, 0.0) ** 0.6)


def Zsv(s, v):
    return zb(s) + (sheer(s) - zb(s)) * v


def v_of_z(s, z):
    k, sh = zb(s), sheer(s)
    return min(max((z - k) / (sh - k), 0.0), 1.0)


def Ysv(s, v):
    return s * Yend(v, s < 0)


def hull_x(y, v, off=0.0):
    """Half width of the outer skin at height parameter v, station y (world y)."""
    s = y / Y1(y < 0)
    s = max(-1.0, min(1.0, s))
    return Xsv(s, v) + off * min(1.0, gtaper(s) * 2)


def s_of_y(y):
    return max(-1.0, min(1.0, y / Y1(y < 0)))


def sheer_y(y):
    return sheer(s_of_y(y))


# ---------------------------------------------------------------- materials
_mat_cache = {}


def mat(name, rgb, rough=0.65, metal=0.0, spec=0.3, grain=False, weather=0.0):
    if name in _mat_cache and _mat_cache[name].name in bpy.data.materials:
        return _mat_cache[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for nm in ("Specular IOR Level", "Specular"):
        if nm in b.inputs:
            b.inputs[nm].default_value = spec
    if grain:
        nt = m.node_tree
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (2.2, 0.35, 2.2)
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 5.0
        nz.inputs["Detail"].default_value = 6.0
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.35
        ramp.inputs["From Max"].default_value = 0.75
        ramp.inputs["To Min"].default_value = 0.72
        ramp.inputs["To Max"].default_value = 1.18
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs[0], nz.inputs["Vector"])
        nt.links.new(nz.outputs["Fac"], ramp.inputs["Value"])
        g = nt.nodes.new("ShaderNodeCombineColor")
        for ch in ("Red", "Green", "Blue"):
            nt.links.new(ramp.outputs[0], g.inputs[ch])
        base = (*rgb, 1)
        mx.inputs[6].default_value = base
        nt.links.new(g.outputs[0], mx.inputs[7])
        mx.inputs[0].default_value = 1.0
        last = mx.outputs[2]
        if weather > 0:   # large soft patches of sun-bleached grey and tar streaks
            nz2 = nt.nodes.new("ShaderNodeTexNoise")
            nz2.inputs["Scale"].default_value = 1.4
            nz2.inputs["Detail"].default_value = 3.0
            mp2 = nt.nodes.new("ShaderNodeMapping")
            mp2.inputs["Scale"].default_value = (1.0, 0.25, 1.4)
            nt.links.new(tc.outputs["Object"], mp2.inputs["Vector"])
            nt.links.new(mp2.outputs[0], nz2.inputs["Vector"])
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["From Min"].default_value = 0.3
            mr.inputs["From Max"].default_value = 0.7
            mr.inputs["To Min"].default_value = 1.0 - weather * 0.5
            mr.inputs["To Max"].default_value = 1.0 + weather
            nt.links.new(nz2.outputs["Fac"], mr.inputs["Value"])
            mx2 = nt.nodes.new("ShaderNodeMix")
            mx2.data_type = "RGBA"
            mx2.blend_type = "MULTIPLY"
            mx2.inputs[0].default_value = 1.0
            c2 = nt.nodes.new("ShaderNodeCombineColor")
            for ch in ("Red", "Green", "Blue"):
                nt.links.new(mr.outputs[0], c2.inputs[ch])
            nt.links.new(last, mx2.inputs[6])
            nt.links.new(c2.outputs[0], mx2.inputs[7])
            last = mx2.outputs[2]
        nt.links.new(last, b.inputs["Base Color"])
    _mat_cache[name] = m
    return m


def cloth(name, rgb, trans=0.38):
    """Cloth: diffuse plus a little translucency so the sail glows when the sun is behind it."""
    if name in _mat_cache and _mat_cache[name].name in bpy.data.materials:
        return _mat_cache[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    out = nt.nodes["Material Output"]
    d = nt.nodes.new("ShaderNodeBsdfDiffuse")
    t = nt.nodes.new("ShaderNodeBsdfTranslucent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = trans
    for n in (d, t):
        n.inputs["Color"].default_value = (*rgb, 1)
    nt.links.new(d.outputs[0], mix.inputs[1])
    nt.links.new(t.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    _mat_cache[name] = m
    return m


def set_cloth_color(m, rgb):
    for n in m.node_tree.nodes:
        if n.type in ("BSDF_DIFFUSE", "BSDF_TRANSLUCENT"):
            n.inputs["Color"].default_value = (*rgb, 1)


TEAM_RGB = {"blue": (0.07, 0.17, 0.52), "red": (0.62, 0.07, 0.06)}


def make_materials():
    M = {}
    # tarred clinker hull: four dark variants (the strakes alternate so the overlap reads), lower strakes wet and greenish
    M["hull0"] = mat("hull0", (0.060, 0.040, 0.026), 0.8, grain=True, weather=0.35)
    M["hull1"] = mat("hull1", (0.092, 0.060, 0.037), 0.8, grain=True, weather=0.35)
    M["hull2"] = mat("hull2", (0.044, 0.030, 0.020), 0.85, grain=True, weather=0.3)
    M["hull3"] = mat("hull3", (0.112, 0.078, 0.049), 0.8, grain=True, weather=0.4)
    M["wet"] = mat("wet", (0.035, 0.040, 0.030), 0.7, grain=True)
    M["wale"] = mat("wale", (0.30, 0.205, 0.115), 0.75, grain=True, weather=0.4)
    M["beam"] = mat("beam", (0.42, 0.29, 0.16), 0.75, grain=True)
    M["sheer"] = mat("sheer", (0.34, 0.235, 0.13), 0.75, grain=True, weather=0.4)
    M["inner"] = mat("inner", (0.17, 0.115, 0.064), 0.85, grain=True, weather=0.4)
    M["inner2"] = mat("inner2", (0.145, 0.098, 0.055), 0.85, grain=True)
    M["deck0"] = mat("deck0", (0.30, 0.215, 0.12), 0.85, grain=True, weather=0.3)
    M["deck1"] = mat("deck1", (0.25, 0.175, 0.098), 0.85, grain=True, weather=0.3)
    M["castle0"] = mat("castle0", (0.30, 0.205, 0.115), 0.8, grain=True, weather=0.5)
    M["castle1"] = mat("castle1", (0.24, 0.165, 0.092), 0.8, grain=True, weather=0.5)
    M["chalk"] = mat("chalk", (0.62, 0.58, 0.47), 0.8, grain=True, weather=0.6)       # chalk-white painted band
    M["merlon"] = mat("merlon", (0.46, 0.36, 0.23), 0.8, grain=True, weather=0.5)
    M["oak"] = mat("oak", (0.34, 0.22, 0.12), 0.75, grain=True)
    M["door"] = mat("door", (0.025, 0.02, 0.016), 0.9)
    M["iron"] = mat("iron", (0.14, 0.14, 0.16), 0.5, 0.85)
    M["rope"] = mat("rope", (0.46, 0.36, 0.22), 0.95)
    M["tar"] = mat("tar", (0.05, 0.04, 0.035), 0.9)
    M["gold"] = mat("gold", (0.80, 0.58, 0.15), 0.35, 0.9)
    M["sh_ochre"] = mat("sh_ochre", (0.72, 0.46, 0.09), 0.7)
    M["sh_green"] = mat("sh_green", (0.08, 0.24, 0.11), 0.7)
    M["sh_nat"] = mat("sh_nat", (0.62, 0.48, 0.28), 0.75)
    M["sh_black"] = mat("sh_black", (0.045, 0.04, 0.04), 0.7)
    M["sh_white"] = mat("sh_white", (0.74, 0.70, 0.58), 0.7)
    M["sh_vermil"] = mat("sh_vermil", (0.40, 0.065, 0.045), 0.7)   # shields only: far from the pure team red cloth
    M["barrel"] = mat("barrel", (0.33, 0.21, 0.11), 0.8, grain=True)
    M["canvas"] = cloth("canvas", (0.80, 0.72, 0.54))
    M["canvas2"] = cloth("canvas2", (0.70, 0.62, 0.45))
    M["team"] = cloth("team", TEAM_RGB["blue"])
    return M


def set_team(M, team):
    set_cloth_color(M["team"], TEAM_RGB[team])


# ---------------------------------------------------------------- mesh builder
class Builder:
    def __init__(self, name, mats, smooth=False):
        self.name, self.mats, self.smooth = name, mats, smooth
        self.v, self.f, self.m = [], [], []
        self.index = {mm.name: i for i, mm in enumerate(mats)}
        self.obj = None

    def vert(self, p):
        self.v.append((float(p[0]), float(p[1]), float(p[2])))
        return len(self.v) - 1

    def face(self, ids, mname):
        self.f.append(tuple(ids))
        self.m.append(self.index[mname])

    def quad(self, a, b, c, d, mname):
        i = [self.vert(p) for p in (a, b, c, d)]
        self.face(i, mname)

    def tri(self, a, b, c, mname):
        i = [self.vert(p) for p in (a, b, c)]
        self.face(i, mname)

    def tube(self, p0, p1, r0, r1, mname, seg=8, caps=True):
        p0, p1 = Vector(p0), Vector(p1)
        ax = p1 - p0
        if ax.length < 1e-6:
            return
        q = ax.to_track_quat("Z", "Y")
        ring0, ring1 = [], []
        for s in range(seg):
            a = 2 * math.pi * s / seg
            d = q @ Vector((math.cos(a), math.sin(a), 0))
            ring0.append(self.vert(p0 + d * r0))
            ring1.append(self.vert(p1 + d * r1))
        for s in range(seg):
            t = (s + 1) % seg
            self.face([ring0[s], ring0[t], ring1[t], ring1[s]], mname)
        if caps:
            c0, c1 = self.vert(p0), self.vert(p1)
            for s in range(seg):
                t = (s + 1) % seg
                self.face([c0, ring0[t], ring0[s]], mname)
                self.face([c1, ring1[s], ring1[t]], mname)

    def ellipsoid(self, c, radii, mname, rot=None, nu=10, nv=7):
        c = Vector(c)
        R = rot.to_3x3() if rot is not None else Matrix.Identity(3)
        rows = []
        for j in range(1, nv):
            th = math.pi * j / nv
            ring = []
            for i in range(nu):
                ph = 2 * math.pi * i / nu
                p = Vector((radii[0] * math.sin(th) * math.cos(ph), radii[1] * math.sin(th) * math.sin(ph),
                            radii[2] * math.cos(th)))
                ring.append(self.vert(c + R @ p))
            rows.append(ring)
        top, bot = self.vert(c + R @ Vector((0, 0, radii[2]))), self.vert(c + R @ Vector((0, 0, -radii[2])))
        for i in range(nu):
            n = (i + 1) % nu
            self.face([top, rows[0][n], rows[0][i]], mname)
            self.face([bot, rows[-1][i], rows[-1][n]], mname)
            for j in range(len(rows) - 1):
                self.face([rows[j][i], rows[j][n], rows[j + 1][n], rows[j + 1][i]], mname)

    def box(self, c, size, mname, rot=None):
        c = Vector(c)
        R = rot.to_3x3() if rot is not None else Matrix.Identity(3)
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        pts = [R @ Vector((sx * hx, sy * hy, sz * hz)) + c for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        ids = [self.vert(p) for p in pts]
        for a, b, cc, d in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            self.face([ids[a], ids[b], ids[cc], ids[d]], mname)

    def disc(self, c, normal, r, depth, mname, seg=16):
        n = Vector(normal).normalized()
        self.tube(Vector(c) - n * depth / 2, Vector(c) + n * depth / 2, r, r, mname, seg=seg)

    def path_tube(self, pts, radii, mname, seg=8):
        rings = []
        n = len(pts)
        for i, p in enumerate(pts):
            p = Vector(p)
            t = (Vector(pts[min(i + 1, n - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
            q = t.to_track_quat("Z", "Y")
            ring = []
            for s in range(seg):
                a = 2 * math.pi * s / seg
                ring.append(self.vert(p + q @ Vector((math.cos(a), math.sin(a), 0)) * radii[i]))
            rings.append(ring)
        for i in range(n - 1):
            for s in range(seg):
                t2 = (s + 1) % seg
                self.face([rings[i][s], rings[i][t2], rings[i + 1][t2], rings[i + 1][s]], mname)
        for ring, flip in ((rings[0], True), (rings[-1], False)):
            c = self.vert(sum((Vector(self.v[i]) for i in ring), Vector()) / len(ring))
            for s in range(seg):
                t2 = (s + 1) % seg
                self.face([c, ring[t2], ring[s]] if flip else [c, ring[s], ring[t2]], mname)

    def points(self):
        return np.array(self.v, dtype=np.float64).reshape(-1, 3)

    def commit(self, parent=None):
        me = bpy.data.meshes.new(self.name + "_me") if self.obj is None else self.obj.data
        me.clear_geometry()
        me.from_pydata(self.v, [], self.f)
        if not me.materials:
            for mm in self.mats:
                me.materials.append(mm)
        me.polygons.foreach_set("material_index", self.m)
        me.polygons.foreach_set("use_smooth", [self.smooth] * len(self.f))
        me.update()
        if self.obj is None:
            self.obj = bpy.data.objects.new(self.name, me)
            bpy.context.scene.collection.objects.link(self.obj)
            if parent is not None:
                self.obj.parent = parent
        return self.obj


def rope(B, p0, p1, r=0.09, m="rope"):
    B.tube(p0, p1, r, r, m, seg=4, caps=False)


# ---------------------------------------------------------------- hull
STRAKES = 11
NST = 64


def stations():
    return [math.sin(math.pi * (i / NST - 0.5)) for i in range(NST + 1)]


def strake_mat(si):
    if si == 0:
        return "wet"
    if si == 1:
        return "hull2"
    return ("hull1", "hull0", "hull3", "hull0", "hull2", "hull1", "hull3", "hull0", "hull1", "hull3")[(si - 2) % 10]


def build_hull(B, M):
    """Clinker sides (11 overlapping strakes a side) lofted over 65 stations, the inner skin above the deck, the gunwale cap and the deck."""
    ss = stations()
    lap = 0.20
    for sgn in (1, -1):
        for si in range(STRAKES):
            v0, v1 = si / STRAKES, (si + 1) / STRAKES
            mname = strake_mat(si)
            for a in range(len(ss) - 1):
                sa, sb = ss[a], ss[a + 1]

                def P(s, v, off):
                    return (sgn * (Xsv(s, v) + off * min(1.0, gtaper(s) * 2)), Ysv(s, v), Zsv(s, v))
                o = lap if si else 0.0
                lo_a, lo_b = P(sa, v0, o), P(sb, v0, o)
                hi_a, hi_b = P(sa, v1, 0.0), P(sb, v1, 0.0)
                B.quad(lo_a, lo_b, hi_b, hi_a, mname)
                if si:
                    B.quad(P(sa, v0, 0.0), P(sb, v0, 0.0), lo_b, lo_a, mname)   # the step down to the strake below (the overlap shadow)
        # inner skin above the deck (two bands), gunwale cap
        th = 0.45
        for a in range(len(ss) - 1):
            sa, sb = ss[a], ss[a + 1]

            def Pi(s, f):
                z = DECK_Z + (sheer(s) - DECK_Z) * f
                v = v_of_z(s, z)
                return (sgn * max(Xsv(s, v) - th, 0.0), Ysv(s, v), z)
            for f0, f1, mn in ((0.0, 0.5, "inner"), (0.5, 1.0, "inner2")):
                B.quad(Pi(sa, f0), Pi(sb, f0), Pi(sb, f1), Pi(sa, f1), mn)
            B.quad((sgn * (Xsv(sa, 1) + 0.12), Ysv(sa, 1), sheer(sa)), (sgn * (Xsv(sb, 1) + 0.12), Ysv(sb, 1), sheer(sb)),
                   (sgn * max(Xsv(sb, 1) - th, 0), Ysv(sb, 1), sheer(sb)), (sgn * max(Xsv(sa, 1) - th, 0), Ysv(sa, 1), sheer(sa)), "sheer")
    # deck boards, running fore and aft, width follows the inner skin at deck height
    nb = 14
    for a in range(len(ss) - 1):
        sa, sb = ss[a], ss[a + 1]

        def wd(s):
            return max(Xsv(s, v_of_z(s, DECK_Z)) - th - 0.05, 0.05)
        for j in range(nb):
            f0, f1 = -1 + 2 * j / nb, -1 + 2 * (j + 0.94) / nb
            B.quad((wd(sa) * f0, Ysv(sa, 0.5), DECK_Z), (wd(sa) * f1, Ysv(sa, 0.5), DECK_Z),
                   (wd(sb) * f1, Ysv(sb, 0.5), DECK_Z), (wd(sb) * f0, Ysv(sb, 0.5), DECK_Z), "deck0" if j % 2 == 0 else "deck1")


def build_wales_and_beams(B, M):
    """Two heavy wales along each side and the four through-beam ends a side that poke through the planking (a cog signature)."""
    ss = [s for s in stations() if abs(s) < 0.93]
    for sgn in (1, -1):
        for v, h in ((0.40, 0.55), (0.70, 0.55)):
            for a in range(len(ss) - 1):
                sa, sb = ss[a], ss[a + 1]
                out = 0.40

                def Q(s, dz):
                    return (sgn * (Xsv(s, v) + out), Ysv(s, v), Zsv(s, v) + dz)
                B.quad(Q(sa, -h / 2), Q(sb, -h / 2), Q(sb, h / 2), Q(sa, h / 2), "wale")
                B.quad(Q(sa, h / 2), Q(sb, h / 2), (sgn * (Xsv(sb, v) + 0.1), Ysv(sb, v), Zsv(sb, v) + h / 2),
                       (sgn * (Xsv(sa, v) + 0.1), Ysv(sa, v), Zsv(sa, v) + h / 2), "wale")
        for y in (-9.0, -3.0, 3.0, 9.0):
            s = s_of_y(y)
            v = v_of_z(s, DECK_Z - 0.4)
            B.box((sgn * (Xsv(s, v) + 0.45), y, Zsv(s, v)), (1.1, 1.3, 1.0), "beam")
            B.box((sgn * (Xsv(s, v) + 0.95), y, Zsv(s, v)), (0.1, 1.5, 1.2), "iron")


# ---------------------------------------------------------------- castles
def _merlons(B, path, spacing, mname, h=1.15, thick=0.55, length=1.0, z=0.0, first=0.7):
    """Crenellations along a polyline of (x, y) points at height z (the top of the parapet)."""
    cum = [0.0]
    for i in range(1, len(path)):
        cum.append(cum[-1] + math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]))
    d = first
    i = 0
    while d < cum[-1] - 0.5:
        while cum[i + 1] < d:
            i += 1
        t = (d - cum[i]) / max(cum[i + 1] - cum[i], 1e-6)
        x = path[i][0] + (path[i + 1][0] - path[i][0]) * t
        y = path[i][1] + (path[i + 1][1] - path[i][1]) * t
        dx, dy = path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]
        ang = math.atan2(-dx, dy)
        B.box((x, y, z + h / 2), (thick, length, h), mname, rot=Matrix.Rotation(ang, 4, "Z"))
        d += spacing


def castle_path(bow, a0, off, n=20):
    """The outline of a castle side: (x, y) for |y| from a0 to the tip, outer edge at hull half width + off, +X side."""
    sg = -1 if bow else 1
    a1 = 0.985 * Y1(bow)
    pts = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        s = sg * a / Y1(bow)
        pts.append((Xsv(s, 1.0) + off, sg * a))
    return pts


def build_castle(B, M, bow):
    sg = -1 if bow else 1
    a0 = FORE_A0 if bow else STERN_A0
    floor = FORE_FLOOR if bow else STERN_FLOOR
    top = floor + PARAPET
    outer = castle_path(bow, a0, 0.60)
    inner = castle_path(bow, a0, -0.10)
    mid = castle_path(bow, a0, 0.28)

    def zlow(y):
        return sheer_y(y) - 0.5
    for sx in (1, -1):
        for i in range(len(outer) - 1):
            (xa, ya), (xb, yb) = outer[i], outer[i + 1]
            # outer wall: plank band, chalk painted band under the parapet
            zb_a, zb_b = zlow(ya), zlow(yb)
            zc_a, zc_b = top - 0.95, top - 0.95
            B.quad((sx * xa, ya, zb_a), (sx * xb, yb, zb_b), (sx * xb, yb, zc_b), (sx * xa, ya, zc_a), "castle0" if i % 2 == 0 else "castle1")
            B.quad((sx * xa, ya, zc_a), (sx * xb, yb, zc_b), (sx * xb, yb, top), (sx * xa, ya, top), "chalk")
            # the parapet's inner face and cap
            (ia, iya), (ib, iyb) = inner[i], inner[i + 1]
            B.quad((sx * ia, iya, floor), (sx * ib, iyb, floor), (sx * ib, iyb, top), (sx * ia, iya, top), "castle1")
            B.quad((sx * xa, ya, top), (sx * xb, yb, top), (sx * ib, iyb, top), (sx * ia, iya, top), "merlon")
            # the overhanging floor edge: a plank skirt hanging under the wall
        # crenellations
        path = [(sx * x, y) for x, y in mid]
        _merlons(B, path, 1.9, "merlon", z=top)
    # floor boards between the walls
    for i in range(len(inner) - 1):
        (ia, iya), (ib, iyb) = inner[i], inner[i + 1]
        nb = 8
        for j in range(nb):
            f0, f1 = -1 + 2 * j / nb, -1 + 2 * (j + 0.94) / nb
            B.quad((ia * f0, iya, floor), (ia * f1, iya, floor), (ib * f1, iyb, floor), (ib * f0, iyb, floor), "deck0" if j % 2 == 0 else "deck1")
    # the end wall at the tip
    xt, yt = outer[-1]
    xi, yi = inner[-1]
    B.quad((-xt, yt, zlow(yt)), (xt, yt, zlow(yt)), (xt, yt, top), (-xt, yt, top), "castle0")
    B.quad((-xi, yi, floor), (xi, yi, floor), (xi, yi, top), (-xi, yi, top), "castle1")
    B.quad((-xt, yt, top), (xt, yt, top), (xi, yi, top), (-xi, yi, top), "merlon")
    _merlons(B, [(-xt * 0.7, yt), (xt * 0.7, yt)], 1.5, "merlon", z=top, first=0.2)
    # the front wall (towards the waist): planks, a low doorway with the dark helm / stores port, crenellated top
    yf = sg * (a0 - 0.2)
    xf = outer[0][0]
    yskirt = sg * (a0 - 0.9)
    B.quad((-xf, yf, DECK_Z), (xf, yf, DECK_Z), (xf, yf, top), (-xf, yf, top), "castle1")
    B.quad((-xf, yf, top - 0.95), (xf, yf, top - 0.95), (xf, yskirt, top - 0.95), (-xf, yskirt, top - 0.95), "castle0")
    B.quad((-xf, yskirt, top - 0.95), (xf, yskirt, top - 0.95), (xf, yskirt, top), (-xf, yskirt, top), "chalk")
    B.quad((-xf, yskirt, top), (xf, yskirt, top), (xf, yf, top), (-xf, yf, top), "merlon")
    B.quad((-xf, yskirt, floor), (xf, yskirt, floor), (xf, yf, floor), (-xf, yf, floor), "deck0")
    B.box((0.0, yf - sg * 0.05, DECK_Z + 1.5), (2.2, 0.15, 3.0), "door")     # doorway (dark)
    for x in (-xf + 0.8, -xf * 0.5, xf * 0.5, xf - 0.8):                        # corbels under the overhang
        B.box((x, sg * (a0 - 0.55), floor - 0.55), (0.55, 1.4, 0.55), "beam")
    for x in (-xf + 0.4, xf - 0.4):                                              # stanchions down to the deck
        B.box((x, sg * (a0 - 0.7), (DECK_Z + floor) / 2), (0.5, 0.5, floor - DECK_Z), "beam")
    _merlons(B, [(-xf + 0.4, yskirt + sg * 0.25), (xf - 0.4, yskirt + sg * 0.25)], 1.9, "merlon", z=top, first=0.4)


# ---------------------------------------------------------------- posts, rudder, fittings
def post_y(z, bow):
    zf, zs = zb(1.0), sheer(-1.0 if bow else 1.0)
    return (HL0 + (RK_F if bow else RK_S) * (z - zf) / (zs - zf)) * (-1 if bow else 1)


def build_posts_rudder(B, M):
    zf = zb(1.0)
    # stem: a heavy straight raked post past the forecastle floor, ending in a carved knob
    ztop_f = FORE_FLOOR + PARAPET + 1.6
    p0 = (0, post_y(zf, True), zf)
    p1 = (0, post_y(ztop_f, True), ztop_f)
    B.tube(p0, p1, 0.85, 0.70, "oak", seg=6)
    B.ellipsoid((0, post_y(ztop_f, True) - 0.1, ztop_f + 0.55), (0.62, 0.62, 0.62), "gold", nu=8, nv=5)
    # sternpost, with the stern rudder behind it
    ztop_s = STERN_FLOOR + PARAPET + 1.8
    q0 = (0, post_y(zf, False), zf)
    q1 = (0, post_y(ztop_s, False), ztop_s)
    B.tube(q0, q1, 0.85, 0.70, "oak", seg=6)
    tilt = math.atan2(RK_S, sheer(1.0) - zf)
    zr0, zr1 = -3.9, ztop_s + 1.2
    L = zr1 - zr0
    zc = (zr0 + zr1) / 2
    yc = post_y(zc, False) + 1.15
    # blade: wider at the heel, narrower at the head
    B.box((0, yc + 0.35, zr0 + L * 0.28), (0.60, 2.5, L * 0.56), "oak", rot=Matrix.Rotation(-tilt, 4, "X"))
    B.box((0, yc - 0.05, zr0 + L * 0.78), (0.55, 1.5, L * 0.44), "oak", rot=Matrix.Rotation(-tilt, 4, "X"))
    for zp in (zr0 + 2.0, 1.2, 5.0, 9.0):      # iron straps (pintles and gudgeons)
        yp = post_y(zp, False) + 1.35 - (0.3 if zp > 0 else -0.15)
        B.box((0, yp + 0.1, zp), (0.78, 2.0, 0.35), "iron")
    # tiller: mortised into the rudder head, running forward over the castle
    head_y = post_y(zr1 - 0.2, False) + 1.35
    tz = zr1 - 0.35
    B.tube((0, head_y, tz), (0, head_y - 7.0, tz + 0.15), 0.30, 0.26, "oak", seg=6)
    B.ellipsoid((0, head_y - 7.2, tz + 0.15), (0.34, 0.34, 0.34), "oak", nu=6, nv=4)
    # a short bowsprit (late cogs: for the bowlines), over the forecastle front, rising at about 30 degrees
    a = math.radians(28)
    st = Vector((0, -(FORE_A0 + 2.5), FORE_FLOOR + 0.9))
    en = st + Vector((0, -math.cos(a), math.sin(a))) * 9.5
    B.tube(st, en, 0.42, 0.27, "oak", seg=6)
    B.ellipsoid(en, (0.3, 0.3, 0.3), "iron", nu=6, nv=4)
    for k in range(2):
        B.tube(st + Vector((0.6, -0.4 - k * 0.8, 0.0)), st + Vector((0.6, -0.4 - k * 0.8, 0.0)) + Vector((0, 0, 1.0)), 0.18, 0.18, "iron", seg=5)


def build_deck_fittings(B, M):
    # mast partner and step
    B.box((0, MAST_Y, DECK_Z + 0.9), (2.4, 4.0, 1.5), "oak")
    # windlass athwartships in front of the sterncastle: an octagonal drum on two bitts with handspike holes
    yw = STERN_A0 - 1.9
    B.tube((-5.0, yw, DECK_Z + 1.5), (5.0, yw, DECK_Z + 1.5), 0.55, 0.55, "oak", seg=8)
    for x in (-5.2, 5.2):
        B.box((x, yw, DECK_Z + 1.2), (0.7, 1.4, 2.4), "oak")
    for x, ang in ((-3.4, 0.5), (3.4, 2.4), (0.0, 4.2)):
        d = Vector((0, math.cos(ang), math.sin(ang)))
        B.tube((x, yw, DECK_Z + 1.5), Vector((x, yw, DECK_Z + 1.5)) + d * 1.5, 0.12, 0.12, "oak", seg=4)
    # hatch with a low coaming, a coil of rope; they stay below the soldiers' feet
    B.box((0, 3.4, DECK_Z + 0.16), (4.2, 3.0, 0.32), "oak")
    B.box((0, 3.4, DECK_Z + 0.34), (3.6, 2.4, 0.06), "deck1")
    B.tube((3.0, 8.0 - 3.6, DECK_Z), (3.0, 8.0 - 3.6, DECK_Z + 0.5), 0.8, 0.7, "rope", seg=10)
    # barrels lashed against the castle fronts, out of the way
    for (x, y) in ((6.0, -FORE_A0 + 1.4), (5.7, -FORE_A0 + 3.0), (-6.0, -FORE_A0 + 1.4), (6.0, STERN_A0 - 1.5), (-5.9, STERN_A0 - 3.0),
                   (5.6, STERN_A0 - 3.2)):
        B.tube((x, y, DECK_Z), (x, y, DECK_Z + 1.7), 0.80, 0.80, "barrel", seg=10)
        for zz in (0.35, 1.35):
            B.tube((x, y, DECK_Z + zz), (x, y, DECK_Z + zz + 0.13), 0.86, 0.86, "iron", seg=10)
    # ladders to the castles (one side each)
    for (yf, floor, sgn_) in ((-FORE_A0 + 0.4, FORE_FLOOR, 1), (STERN_A0 - 0.4, STERN_FLOOR, -1)):
        lad_x = 4.2 * (1 if yf < 0 else -1)
        for dx in (-0.45, 0.45):
            B.tube((lad_x + dx, yf + (1.6 if yf < 0 else -1.6), DECK_Z), (lad_x + dx, yf + (0.1 if yf < 0 else -0.1), floor + 0.1), 0.1, 0.1, "oak", seg=4)
        for k in range(1, 6):
            t = k / 6
            B.box((lad_x, yf + (1.6 if yf < 0 else -1.6) * (1 - t) + (0.1 if yf < 0 else -0.1) * t, DECK_Z + (floor - DECK_Z) * t),
                  (1.0, 0.12, 0.12), "oak")
    # the capstan on the sterncastle floor (a vertical drum with bars)
    cy = STERN_A0 + 3.6
    B.tube((0.0, cy, STERN_FLOOR), (0.0, cy, STERN_FLOOR + 1.9), 0.55, 0.5, "oak", seg=8)
    B.tube((0.0, cy, STERN_FLOOR + 1.9), (0.0, cy, STERN_FLOOR + 2.1), 0.7, 0.7, "iron", seg=8)
    for ang in (0.3, 1.9, 3.5, 5.1):
        B.tube((0.0, cy, STERN_FLOOR + 1.7), (math.cos(ang) * 1.9, cy + math.sin(ang) * 1.9, STERN_FLOOR + 1.7), 0.09, 0.09, "oak", seg=4)


# ---------------------------------------------------------------- shields
SHIELD_SETS = [("sh_vermil", "sh_white", 0), ("sh_ochre", "sh_black", 1), ("sh_green", "sh_nat", 0), ("sh_white", "sh_vermil", 2),
               ("sh_black", "sh_ochre", 0), ("sh_nat", "sh_green", 2)]


def outward_normal(path, i, sx):
    j = min(i + 1, len(path) - 1)
    k = max(i - 1, 0)
    dx, dy = path[j][0] - path[k][0], path[j][1] - path[k][1]
    nx, ny = dy, -dx
    if nx * sx < 0:
        nx, ny = -nx, -ny
    return Vector((nx, ny, 0.0)).normalized()


def build_shields(B, M):
    k = 0
    # along the waist: a row of heater shields hung outside the gunwale
    for sgn in (1, -1):
        for j, y in enumerate((-9.6, -7.2, -4.8, -2.4, 0.0, 2.4, 4.8, 7.2)):
            s = s_of_y(y)
            z = sheer(s) - 1.20
            v = v_of_z(s, z)
            x = Xsv(s, v) * sgn + sgn * 0.62
            m1, m2, kd = SHIELD_SETS[(j + (3 if sgn < 0 else 0)) % len(SHIELD_SETS)]
            # the cross shields are drawn in the wall frame: skip cross kind in the waist (use plain with boss)
            heater_wall(B, (x, y, z), Vector((sgn, 0.0, 0.0)), m1, m2, 1 if kd == 2 else kd, 1.0)
    # along the castle walls, under the crenellations
    for bow in (True, False):
        a0 = FORE_A0 if bow else STERN_A0
        floor = FORE_FLOOR if bow else STERN_FLOOR
        for sx in (1, -1):
            path = castle_path(bow, a0, 0.64, n=24)
            for j, i in enumerate(range(2, 22, 3)):
                if i == 11:
                    continue
                x, y = path[i]
                n = outward_normal([(sx * px, py) for px, py in path], i, sx)
                m1, m2, kd = SHIELD_SETS[(j * 5 + (2 if bow else 0) + (1 if sx < 0 else 0)) % len(SHIELD_SETS)]
                heater_wall(B, (sx * x + n.x * 0.02, y + n.y * 0.02, floor + PARAPET - 1.25), n, m1, m2, kd, 0.85)


def heater_wall(B, c, n, m1, m2, kind, size):
    """Same as heater() but the cross is drawn in the shield's own frame (so it follows the wall)."""
    n = Vector(n)
    n.z = 0.0
    n.normalize()
    u = Vector((-n.y, n.x, 0.0))
    c = Vector(c)
    pts = [(-1.0, 1.25), (1.0, 1.25), (1.0, 0.15), (0.72, -0.62), (0.0, -1.5), (-0.72, -0.62), (-1.0, 0.15)]
    pts = [(a * size, b * size) for a, b in pts]
    t = 0.16

    def W(a, b, dn=0.0):
        return c + u * a + Vector((0, 0, b)) + n * dn
    ctr = (0.0, 0.1 * size)
    for i in range(len(pts)):
        pa, pb = pts[i], pts[(i + 1) % len(pts)]
        mn = m2 if (kind == 0 and (pa[0] + pb[0]) >= 0) else m1
        B.tri(W(*ctr, t), W(*pa, t), W(*pb, t), mn)
        B.quad(W(*pa, 0.0), W(*pb, 0.0), W(*pb, t), W(*pa, t), "iron")
    if kind == 1:
        B.ellipsoid(W(0, 0.1 * size, t + 0.05), (0.32 * size,) * 3, "iron", nu=8, nv=4)
    if kind == 2:
        w = 0.17 * size
        B.quad(W(-w, 1.15 * size, t + 0.02), W(w, 1.15 * size, t + 0.02), W(w, -1.2 * size, t + 0.02), W(-w, -1.2 * size, t + 0.02), m2)
        B.quad(W(-0.95 * size, 0.6 * size + w, t + 0.02), W(0.95 * size, 0.6 * size + w, t + 0.02),
               W(0.95 * size, 0.6 * size - w, t + 0.02), W(-0.95 * size, 0.6 * size - w, t + 0.02), m2)


def build_anchor(B, M):
    """A bower anchor hung from a cathead beam on the starboard bow: shank, oak stock, curved arms with spade flukes, ring."""
    y = -FORE_A0 + 0.2
    sx = -1
    s = s_of_y(y)
    xw = Xsv(s, 1.0) + 0.62
    # cathead beam out of the castle wall
    B.box((sx * (xw + 1.2), y, FORE_FLOOR - 0.9), (2.6, 0.7, 0.55), "beam")
    ax = sx * (xw + 2.2)
    top, bot = FORE_FLOOR - 1.6, FORE_FLOOR - 7.4
    B.tube((ax, y, top), (ax, y, bot), 0.20, 0.24, "iron", seg=6)
    B.tube((ax, y - 1.6, top - 0.8), (ax, y + 1.6, top - 0.8), 0.18, 0.18, "oak", seg=6)           # oak stock
    for sy in (-1, 1):                                                                           # arms and flukes
        B.path_tube([(ax, y, bot + 0.1), (ax, y + sy * 0.9, bot + 0.2), (ax, y + sy * 1.7, bot + 1.1), (ax, y + sy * 1.9, bot + 1.7)],
                    [0.22, 0.2, 0.18, 0.16], "iron", seg=5)
        B.box((ax, y + sy * 1.95, bot + 1.85), (0.12, 0.8, 0.9), "iron", rot=Matrix.Rotation(sy * 0.45, 4, "X"))
    B.tube((ax, y, top + 0.1), (ax + 0.0, y, top + 0.4), 0.38, 0.38, "iron", seg=8)                  # ring
    rope(B, (ax, y, top + 0.4), (xw * sx + 0.1 * sx, y, FORE_FLOOR + 0.5), 0.14)                    # cable up to the castle


# ---------------------------------------------------------------- mast and rig
def yard_z(state):
    return YARD_Z if state == "sail" else 18.5


def build_mast_rig(B, M, state):
    B.tube((0, MAST_Y, DECK_Z), (0, MAST_Y, MAST_TOP), 0.78, 0.40, "oak", seg=10)
    yz = yard_z(state)
    # top castle (crow's nest): a stave-built crenellated basket mounted on trestle-trees, held by diagonal braces
    R = 2.5
    B.tube((0, MAST_Y, TOP_Z - 0.35), (0, MAST_Y, TOP_Z - 0.05), R + 0.15, R + 0.15, "oak", seg=12)        # floor disc
    B.tube((0, MAST_Y, TOP_Z - 0.05), (0, MAST_Y, TOP_Z + 0.02), R, R, "deck0", seg=12)
    nseg = 16
    for i in range(nseg):
        a0, a1 = 2 * math.pi * i / nseg, 2 * math.pi * (i + 1) / nseg
        p0 = (math.cos(a0) * R, MAST_Y + math.sin(a0) * R)
        p1 = (math.cos(a1) * R, MAST_Y + math.sin(a1) * R)
        B.quad((p0[0], p0[1], TOP_Z), (p1[0], p1[1], TOP_Z), (p1[0], p1[1], TOP_Z + 1.2), (p0[0], p0[1], TOP_Z + 1.2), "castle0" if i % 2 == 0 else "castle1")
        B.quad((p0[0], p0[1], TOP_Z + 1.2), (p1[0], p1[1], TOP_Z + 1.2), (p1[0] * 0.9, MAST_Y + (p1[1] - MAST_Y) * 0.9, TOP_Z + 1.2),
               (p0[0] * 0.9, MAST_Y + (p0[1] - MAST_Y) * 0.9, TOP_Z + 1.2), "merlon")
        if i % 2 == 0:
            am = (a0 + a1) / 2
            B.box((math.cos(am) * R, MAST_Y + math.sin(am) * R, TOP_Z + 1.2 + 0.4), (0.55, 0.8, 0.8), "merlon", rot=Matrix.Rotation(am + math.pi / 2, 4, "Z"))
    for ang in (0.0, math.pi / 2, math.pi, 1.5 * math.pi):
        B.tube((math.cos(ang) * 0.6, MAST_Y + math.sin(ang) * 0.6, TOP_Z - 3.2), (math.cos(ang) * (R - 0.3), MAST_Y + math.sin(ang) * (R - 0.3), TOP_Z - 0.3),
               0.18, 0.18, "oak", seg=5)
    B.box((0, MAST_Y, TOP_Z - 3.2), (1.8, 1.8, 0.4), "oak")
    # the rig
    top = (0, MAST_Y, MAST_TOP - 0.4)
    rope(B, top, (0, -(FORE_A0 + 3.0), FORE_FLOOR + 1.0), 0.13, "tar")                     # forestay to the bowsprit root
    for sx in (-1, 1):                                                                         # backstays to the sterncastle corners
        rope(B, top, (sx * 4.2, STERN_A0 + 8.5, STERN_FLOOR + PARAPET), 0.12, "tar")
    for sgn in (1, -1):                                                                        # shrouds from the top castle to the rail, with ratlines
        ends = []
        for dy in (-1.6, -0.55, 0.55, 1.6):
            gx = hull_x(MAST_Y + dy * 1.4, 1.0, 0.15) * sgn
            a = (sgn * 1.2, MAST_Y + dy * 0.5, TOP_Z - 0.2)
            b = (gx, MAST_Y + dy * 1.4, sheer_y(MAST_Y + dy * 1.4) + 0.1)
            rope(B, a, b, 0.10, "tar")
            ends.append((a, b))
        for k in range(1, 7):
            t = k / 7
            for (a1, b1), (a2, b2) in zip(ends[:-1], ends[1:]):
                p = Vector(a1).lerp(Vector(b1), t)
                q = Vector(a2).lerp(Vector(b2), t)
                B.tube(p, q, 0.055, 0.055, "rope", seg=3, caps=False)
    # yard (two spars scarfed together: slightly thicker in the middle) with the parrel
    B.tube((-SAIL_W / 2 - 1.0, MAST_Y - 0.5, yz), (SAIL_W / 2 + 1.0, MAST_Y - 0.5, yz), 0.34, 0.34, "oak", seg=8)
    B.tube((-3.0, MAST_Y - 0.5, yz), (3.0, MAST_Y - 0.5, yz), 0.46, 0.46, "oak", seg=8)
    B.tube((0, MAST_Y, yz), (0, MAST_Y - 0.5, yz), 0.62, 0.62, "iron", seg=8)
    for sgn in (1, -1):
        rope(B, (sgn * 1.0, MAST_Y, TOP_Z - 0.4), (sgn * (SAIL_W / 2 + 0.5), MAST_Y - 0.5, yz + 0.2), 0.08)     # lifts from the top castle
        rope(B, (sgn * (SAIL_W / 2 + 1.0), MAST_Y - 0.5, yz), (sgn * 5.2, STERN_A0 + 2.0, STERN_FLOOR + PARAPET), 0.08)   # braces aft
        if state == "sail":
            rope(B, (sgn * SAIL_W / 2 * 0.94, MAST_Y - 2.6, yz - SAIL_H - 0.3), (sgn * 6.6, -(FORE_A0 - 0.5), sheer_y(-FORE_A0 + 0.5) + 0.2), 0.10)   # tacks forward
            rope(B, (sgn * SAIL_W / 2 * 0.94, MAST_Y - 1.4, yz - SAIL_H - 0.3), (sgn * 6.8, STERN_A0 - 2.0, STERN_FLOOR - 1.0), 0.10)               # sheets aft
    if state != "sail":
        n = 12
        for i in range(n):
            x0 = -SAIL_W / 2 + SAIL_W * i / n
            x1 = -SAIL_W / 2 + SAIL_W * (i + 1) / n
            B.tube((x0, MAST_Y - 0.5, yz - 1.0), (x1, MAST_Y - 0.5, yz - 1.0), 1.05, 1.05, "team" if i % 3 == 1 else "canvas", seg=10)
        for i in range(6):
            x = -SAIL_W / 2 + SAIL_W * (i + 0.5) / 6
            B.tube((x, MAST_Y - 0.5, yz - 1.0), (x + 0.12, MAST_Y - 0.5, yz - 1.0), 1.15, 1.15, "rope", seg=10)


# ---------------------------------------------------------------- dynamic parts
SAIL_NX, SAIL_NZ = 25, 12


def sail_surface(Bn, t, M):
    """The set square sail: a grid billowing toward the bow; wide team bands, plain panels, darker reef bands."""
    nx, nz = SAIL_NX, SAIL_NZ
    ph = 2 * math.pi * t
    grid = []
    for iz in range(nz + 1):
        r = iz / nz
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            x = (u - 0.5) * SAIL_W * (1.0 - 0.07 * r)
            belly = 3.0 * (1 - (2 * u - 1) ** 2) ** 0.8 * math.sin(math.pi * min(r * 0.92 + 0.06, 1.0)) ** 0.7
            belly *= 1.0 + 0.09 * math.sin(ph)
            rip = 0.30 * math.sin(ph - 3.0 * u * math.pi + 2.0 * r) * (0.35 + r) * (1 - (2 * u - 1) ** 2 * 0.3)
            y = MAST_Y - 1.1 - belly - rip
            z = YARD_Z - 0.4 - r * SAIL_H
            row.append((x, y, z))
        grid.append(row)
    ids = [[Bn.vert(p) for p in row] for row in grid]
    team_cols = {3, 4, 5, 11, 12, 13, 19, 20, 21}
    for iz in range(nz):
        for ix in range(nx):
            if ix in team_cols:
                m = "team"
            elif iz in (4, 8):
                m = "canvas2"
            else:
                m = "canvas"
            Bn.face([ids[iz][ix], ids[iz][ix + 1], ids[iz + 1][ix + 1], ids[iz + 1][ix]], m)


def streamer(Bn, t, base, L, H0, phase, calm=1.0, yaw=0.0, mname="team"):
    """A swallow-tailed streamer blown aft (+Y, rotated by yaw), waving; `base` is the attachment point."""
    ph = 2 * math.pi * t + phase
    n = 10
    rows = []
    R = Matrix.Rotation(yaw, 3, "Z")
    for i in range(n + 1):
        u = i / n
        h = H0 * (1 - u * 0.85)
        wave = 0.9 * calm * math.sin(ph * 2 - u * 5.0) * u
        loc_a = Vector((wave, L * u, 0.4 * calm * math.sin(ph * 2 - u * 4.0) * u - 0.9 * u * calm))
        a = Vector(base) + R @ loc_a
        b = a - Vector((0, 0, h))
        rows.append((Bn.vert(a), Bn.vert(b)))
    for i in range(n):
        Bn.face([rows[i][0], rows[i + 1][0], rows[i + 1][1], rows[i][1]], mname)


def staff(B, p, h, m="gold"):
    B.tube(p, (p[0], p[1], p[2] + h), 0.10, 0.07, "oak", seg=5)
    B.ellipsoid((p[0], p[1], p[2] + h + 0.1), (0.16, 0.16, 0.16), m, nu=6, nv=4)


def build_staffs(B, M):
    """The poles of the pennants (static): masthead, bow, castle corners."""
    staff(B, (0, MAST_Y, MAST_TOP - 0.1), 1.6)
    top_f = FORE_FLOOR + PARAPET + 1.1
    for sx in (-1, 1):
        x, y = castle_path(True, FORE_A0, 0.3)[14]
        staff(B, (sx * x, y, top_f), 3.0)
        x, y = castle_path(False, STERN_A0, 0.3)[11]
        staff(B, (sx * x, y, STERN_FLOOR + PARAPET + 1.1), 3.4)


def pennants(Bn, t, M, calm=1.0):
    streamer(Bn, t, (0, MAST_Y + 0.1, MAST_TOP + 1.0), 11.0, 2.0, 0.0, calm)
    top_f = FORE_FLOOR + PARAPET + 1.1
    for k, sx in enumerate((-1, 1)):
        x, y = castle_path(True, FORE_A0, 0.3)[14]
        streamer(Bn, t, (sx * x, y, top_f + 2.9), 6.0, 1.2, 1.3 + k, calm)
        x, y = castle_path(False, STERN_A0, 0.3)[11]
        streamer(Bn, t, (sx * x, y, STERN_FLOOR + PARAPET + 1.1 + 3.3), 6.5, 1.3, 2.1 + k, calm)
    for k, sx in enumerate((-1, 1)):    # top castle streamers
        streamer(Bn, t, (sx * 2.3, MAST_Y, TOP_Z + 1.2), 3.2, 0.7, 0.7 + k, calm)


def banners(Bn, t, M, calm=1.0):
    """Team-coloured banners (a white cross on a team field) hung on the castle sides, rippling a little."""
    ph = 2 * math.pi * t
    for bow in (True, False):
        a0 = FORE_A0 if bow else STERN_A0
        floor = FORE_FLOOR if bow else STERN_FLOOR
        for sx in (1, -1):
            path = castle_path(bow, a0, 0.7, n=24)
            i = 11
            x, y = path[i]
            n = outward_normal([(sx * px, py) for px, py in path], i, sx)
            u = Vector((-n.y, n.x, 0.0))
            top_z = floor + PARAPET - 1.1
            W, H = 2.2, 4.0
            nr, nc = 8, 7
            ids = []
            for r in range(nr + 1):
                row = []
                for c in range(nc + 1):
                    a_ = (c / nc - 0.5) * W
                    b_ = -r / nr * H
                    rip = 0.22 * calm * math.sin(ph * 2 + r * 0.8 + 0.5 * a_) * (r / nr)
                    p = Vector((sx * x, y, top_z)) + u * a_ + Vector((0, 0, b_)) + n * (0.05 + rip + 0.1 * (r / nr))
                    row.append(Bn.vert(p))
                ids.append(row)
            for r in range(nr):
                for c in range(nc):
                    m = "canvas" if (c == 3 or r == 2) else "team"     # a chalk cross on the team field
                    Bn.face([ids[r][c], ids[r][c + 1], ids[r + 1][c + 1], ids[r + 1][c]], m)


NO_CLOTH = False       # set by bake_cog.py --no-cloth while it builds a frame: no sail, no streamers (the engine draws them)
TEAM_IN_HULL = True    # the banners hung on the castle sides stay baked, so the red bake is still needed
WIND = (0.30, -0.954, 0.0)    # wind from astern, a little on the starboard quarter: the streamers fly ahead


def sail_spec(state):
    """The cloth as runtime-sail items (art/pipeline/ship_sail_js.py): the one square sail, hung across the ship, and the streamers."""
    if state != "sail":
        return []
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "pipeline"))
    import ship_sail_js as SJ
    out = [SJ.square("main", (0, MAST_Y - 1.1, YARD_Z - 0.4), (SAIL_W / 2, 0, 0), (0, 0, -SAIL_H), (0, -1, 0), belly=3.0, foot=0.93, roach=0.0)]
    out.append(SJ.pennant("masthead", (0, MAST_Y + 0.1, MAST_TOP + 1.0), WIND, 11.0, 2.0, phase=0.0))
    top_f = FORE_FLOOR + PARAPET + 1.1
    for k, sx in enumerate((-1, 1)):
        x, y = castle_path(True, FORE_A0, 0.3)[14]
        out.append(SJ.pennant("fore%d" % k, (sx * x, y, top_f + 2.9), WIND, 6.0, 1.2, phase=1.3 + k))
        x, y = castle_path(False, STERN_A0, 0.3)[11]
        out.append(SJ.pennant("stern%d" % k, (sx * x, y, STERN_FLOOR + PARAPET + 1.1 + 3.3), WIND, 6.5, 1.3, phase=2.1 + k))
    for k, sx in enumerate((-1, 1)):
        out.append(SJ.pennant("top%d" % k, (sx * 2.3, MAST_Y, TOP_Z + 1.2), WIND, 3.2, 0.7, phase=0.7 + k))
    return out


def dyn_parts(state, t, M):
    """Per-frame parts as (name, builder function) pairs used by the bake."""
    calm = 1.0 if state == "sail" else 0.3
    out = []
    if state == "sail" and not NO_CLOTH:
        out.append(("sail", lambda b: sail_surface(b, t, M)))
    if NO_CLOTH:
        out.append(("flags", lambda b: banners(b, t, M, calm)))
    else:
        out.append(("flags", lambda b: (pennants(b, t, M, calm), banners(b, t, M, calm))))
    return out


# ---------------------------------------------------------------- platforms (for the engine): deck slots and castle platforms, model units
def platforms():
    deck = [(x, y, DECK_Z) for y in (-8.6, -5.9, 0.7, 3.4, 6.1) for x in (-3.9, -1.3, 1.3, 3.9)]
    fore = [(x, -14.3, FORE_FLOOR) for x in (-3.6, 0.0, 3.6)] + [(x, -17.6, FORE_FLOOR) for x in (-3.0, 0.0, 3.0)]
    stern = [(x, 11.6, STERN_FLOOR) for x in (-3.6, 0.0, 3.6)] + [(x, 15.2, STERN_FLOOR) for x in (-3.6, 0.0, 3.6)]
    top = [(-1.1, MAST_Y, TOP_Z + 0.02), (1.1, MAST_Y, TOP_Z + 0.02)]
    return {"deck": deck, "fore": fore, "stern": stern, "top": top}
