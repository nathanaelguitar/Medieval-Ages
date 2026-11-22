"""Procedural Viking longboat for Blender (no add-ons, runs on 4.0 and 5.x). Imported by bake_longboat.py.

Units are the game's bake units (the 5-unit-tall man-at-arms of the Condottiero/Arquebusier sets; 1 game tile = 6.36 units,
see art/source/longboat/README.md). The ship points to -Y (the same convention as the unit rigs), +X is its LEFT (port) side,
-X its right (starboard) side; z = 0 is the water line, +z up.

Everything is built from small python-side mesh builders (verts/faces/material per face), so the per-frame parts (sail belly and
flutter, pennant, oars) are rebuilt cheaply for every animation frame and the bake can frame itself from the vertex arrays.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

# ---------------------------------------------------------------- hull dimensions (units; a man is 5 tall)
HL = 22.0            # half length of the hull body (water line to stem foot)
BEAM = 4.6           # half beam at the gunwale amidships
DECK_Z = 0.8
FREEBOARD = 4.2      # gunwale height amidships
NPORT = 12           # oar ports per side
PORT_Y = [-18.0 + 3.35 * j for j in range(NPORT)]   # fore to aft
MAST_Y = -3.2
MAST_TOP = 24.5
YARD_Z = 22.0
SAIL_W, SAIL_H = 25.0, 15.5


def sheer_z(y):
    s = abs(y) / HL
    return FREEBOARD + (2.3 if y < 0 else 1.7) * s ** 3.2


def port_z(y):
    return sheer_z(y) - 3.0


def keel_z(y):
    s = abs(y) / HL
    return -2.3 + 2.3 * s ** 2.0


def half_width(y):
    s = min(abs(y) / HL, 1.0)
    return BEAM * max(1.0 - s ** 2.5, 0.0) ** 0.62


def v_of_z(y, z):
    k, sh = keel_z(y), sheer_z(y)
    return min(max((z - k) / (sh - k), 0.0), 1.0)


def hull_x(y, v, inset=0.0, lap=0.0):
    """Half width of the outer skin at station y and height parameter v (0 = keel, 1 = gunwale)."""
    w = half_width(y)
    return max(w * v ** 0.8 - inset + lap, 0.0)


# ---------------------------------------------------------------- materials
_mat_cache = {}


def mat(name, rgb, rough=0.65, metal=0.0, spec=0.3, grain=False):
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
        mx.inputs[0].default_value = 0.55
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
        mx.inputs[6].default_value = (*rgb, 1)
        nt.links.new(g.outputs[0], mx.inputs[7])
        mx.inputs[0].default_value = 1.0
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    _mat_cache[name] = m
    return m


def cloth(name, rgb):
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
    mix.inputs["Fac"].default_value = 0.38
    for n in (d, t):
        n.inputs["Color"].default_value = (*rgb, 1)
    nt.links.new(d.outputs[0], mix.inputs[1])
    nt.links.new(t.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m["cloth_nodes"] = True
    _mat_cache[name] = m
    return m


def set_cloth_color(m, rgb):
    for n in m.node_tree.nodes:
        if n.type in ("BSDF_DIFFUSE", "BSDF_TRANSLUCENT"):
            n.inputs["Color"].default_value = (*rgb, 1)


TEAM_RGB = {"blue": (0.07, 0.17, 0.52), "red": (0.62, 0.07, 0.06)}


def make_materials():
    M = {}
    M["plank0"] = mat("plank0", (0.095, 0.058, 0.033), 0.8, grain=True)
    M["plank1"] = mat("plank1", (0.135, 0.083, 0.047), 0.8, grain=True)
    M["plank2"] = mat("plank2", (0.075, 0.046, 0.027), 0.85, grain=True)
    M["sheer"] = mat("sheer", (0.36, 0.245, 0.135), 0.75, grain=True)
    M["inner"] = mat("inner", (0.15, 0.10, 0.055), 0.85, grain=True)
    M["deck0"] = mat("deck0", (0.25, 0.175, 0.095), 0.85, grain=True)
    M["deck1"] = mat("deck1", (0.21, 0.145, 0.08), 0.85, grain=True)
    M["oak"] = mat("oak", (0.34, 0.22, 0.12), 0.75, grain=True)
    M["carve"] = mat("carve", (0.09, 0.055, 0.035), 0.55)
    M["dragon_red"] = mat("dragon_red", (0.24, 0.04, 0.03), 0.55)
    M["gold"] = mat("gold", (0.85, 0.62, 0.16), 0.32, 0.9)
    M["iron"] = mat("iron", (0.16, 0.16, 0.18), 0.45, 0.85)
    M["rope"] = mat("rope", (0.46, 0.36, 0.22), 0.95)
    M["tar"] = mat("tar", (0.05, 0.04, 0.035), 0.9)
    M["sh_ochre"] = mat("sh_ochre", (0.72, 0.46, 0.09), 0.7)
    M["sh_green"] = mat("sh_green", (0.08, 0.24, 0.11), 0.7)
    M["sh_nat"] = mat("sh_nat", (0.62, 0.48, 0.28), 0.75)
    M["sh_black"] = mat("sh_black", (0.045, 0.04, 0.04), 0.7)
    M["sh_white"] = mat("sh_white", (0.74, 0.70, 0.58), 0.7)
    M["skin"] = mat("skin", (0.62, 0.42, 0.31), 0.7)
    M["beard"] = mat("beard", (0.30, 0.16, 0.06), 0.9)
    M["tunic1"] = mat("tunic1", (0.22, 0.27, 0.10), 0.9)
    M["tunic2"] = mat("tunic2", (0.30, 0.19, 0.09), 0.9)
    M["tunic3"] = mat("tunic3", (0.55, 0.40, 0.12), 0.9)
    M["pants"] = mat("pants", (0.17, 0.14, 0.11), 0.9)
    M["steel"] = mat("steel", (0.40, 0.41, 0.43), 0.35, 0.9)
    M["canvas"] = cloth("canvas", (0.80, 0.72, 0.54))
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

    # --- primitives (all merge into this builder)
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
        """A tube along a polyline (the dragon neck, the stern curl) with a radius per point."""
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

    # --- to Blender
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


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- hull
STRAKES = 8


def build_hull(B, M):
    """Clinker hull: 8 overlapping strakes per side loft over 56 stations, an inner skin, the gunwale cap, the deck boards,
    thwarts and the oar ports. B = the Builder whose materials include M's planks."""
    ys = [-HL + 2 * HL * (0.5 - 0.5 * math.cos(math.pi * i / 56)) for i in range(57)]   # denser toward the ends
    strake_mat = ["plank0", "plank1", "plank2", "plank1", "plank0", "plank2", "plank1", "sheer"]
    lap = 0.16
    for sgn in (1, -1):
        for si in range(STRAKES):
            v0, v1 = si / STRAKES, (si + 1) / STRAKES
            mname = strake_mat[si]
            prev_lo = prev_hi = None
            for a in range(len(ys) - 1):
                ya, yb = ys[a], ys[a + 1]

                def P(y, v, off):
                    return (sgn * hull_x(y, v, 0.0, off), y, keel_z(y) + (sheer_z(y) - keel_z(y)) * v)

                lo_a, lo_b = P(ya, v0, lap if si else 0.0), P(yb, v0, lap if si else 0.0)
                hi_a, hi_b = P(ya, v1, 0.0), P(yb, v1, 0.0)
                if sgn > 0:
                    B.quad(lo_a, lo_b, hi_b, hi_a, mname)
                else:
                    B.quad(lo_b, lo_a, hi_a, hi_b, mname)
                if si:   # the plank's lower edge face (the step to the strake below)
                    base_a, base_b = P(ya, v0, 0.0), P(yb, v0, 0.0)
                    if sgn > 0:
                        B.quad(base_a, base_b, lo_b, lo_a, mname)
                    else:
                        B.quad(base_b, base_a, lo_a, lo_b, mname)
        # inner skin (only the part above the deck matters), gunwale cap
        th = 0.42
        for a in range(len(ys) - 1):
            ya, yb = ys[a], ys[a + 1]
            def Pi(y, v):
                return (sgn * hull_x(y, v, th), y, keel_z(y) + (sheer_z(y) - keel_z(y)) * v)
            def Po(y, v):
                return (sgn * hull_x(y, v, 0.0), y, keel_z(y) + (sheer_z(y) - keel_z(y)) * v)
            for si in range(STRAKES):
                v0, v1 = si / STRAKES, (si + 1) / STRAKES
                if sgn > 0:
                    B.quad(Pi(yb, v0), Pi(ya, v0), Pi(ya, v1), Pi(yb, v1), "inner")
                else:
                    B.quad(Pi(ya, v0), Pi(yb, v0), Pi(yb, v1), Pi(ya, v1), "inner")
            if sgn > 0:
                B.quad(Po(ya, 1), Po(yb, 1), Pi(yb, 1), Pi(ya, 1), "sheer")
            else:
                B.quad(Po(yb, 1), Po(ya, 1), Pi(ya, 1), Pi(yb, 1), "sheer")
    # deck boards (follow the inner width at deck height)
    nb = 12
    for a in range(len(ys) - 1):
        ya, yb = ys[a], ys[a + 1]
        def wd(y):
            return max(hull_x(y, v_of_z(y, DECK_Z), 0.42) - 0.05, 0.05)
        for j in range(nb):
            x0a, x1a = -wd(ya) + 2 * wd(ya) * j / nb, -wd(ya) + 2 * wd(ya) * (j + 0.94) / nb
            x0b, x1b = -wd(yb) + 2 * wd(yb) * j / nb, -wd(yb) + 2 * wd(yb) * (j + 0.94) / nb
            B.quad((x0a, ya, DECK_Z), (x1a, ya, DECK_Z), (x1b, yb, DECK_Z), (x0b, yb, DECK_Z), "deck0" if j % 2 == 0 else "deck1")
    # thwarts / rowing benches and the stem-and-stern decks
    for y in PORT_Y:
        w = hull_x(y, v_of_z(y, 2.0), 0.42)
        B.box((0, y + 1.5, 2.0), (2 * w, 0.8, 0.35), "oak")
    # oar ports (dark discs on the outer skin, two strakes below the gunwale)
    for sgn in (1, -1):
        for y in PORT_Y:
            z = port_z(y)
            v = v_of_z(y, z)
            x = hull_x(y, v, 0.0) * sgn
            B.disc((x, y, z), (sgn, 0, 0.30), 0.48, 0.12, "tar", seg=10)


def build_stems(B, M):
    """Bow stem with the dragon head, stern post with the curl. Smooth builder."""
    # bow: from the keel foot, forward and up, a swan neck, the head looking forward and slightly down
    bow = [(0, -21.0, 0.2), (0, -22.6, 2.2), (0, -24.0, 4.8), (0, -24.7, 7.6), (0, -24.5, 10.0), (0, -23.9, 12.0), (0, -23.6, 13.6)]
    rad = [1.0, 0.98, 0.95, 0.9, 0.85, 0.8, 0.76]
    B.path_tube(bow, rad, "carve", seg=8)
    # gold collar rings along the neck
    for i in (2, 4):
        B.tube((0, bow[i][1], bow[i][2] - 0.18), (0, bow[i][1], bow[i][2] + 0.18), rad[i] + 0.12, rad[i] + 0.12, "gold", seg=8)

    hx, hy, hz = 0.0, -24.0, 14.3
    k = 1.35    # the head is drawn larger than life: it is the ship's signature and must read at 7 px per unit

    def H(dx, dy, dz):
        return (hx + dx * k, hy + dy * k, hz + dz * k)
    B.ellipsoid(H(0, 0, 0), (1.05 * k, 1.6 * k, 1.05 * k), "carve")                                              # skull
    B.ellipsoid(H(0, -2.7, -0.35), (0.62 * k, 2.2 * k, 0.5 * k), "carve", rot=Matrix.Rotation(-0.12, 3, "X"))    # long snout
    B.ellipsoid(H(0, -4.8, -0.15), (0.55 * k, 0.8 * k, 0.5 * k), "gold", nu=8, nv=5)                              # raised gilded nose
    B.ellipsoid(H(0, -2.3, -1.45), (0.5 * k, 1.9 * k, 0.26 * k), "dragon_red", rot=Matrix.Rotation(0.26, 3, "X"))  # lower jaw, open
    B.ellipsoid(H(0, -1.2, -0.8), (0.5 * k, 1.2 * k, 0.12 * k), "dragon_red", rot=Matrix.Rotation(0.1, 3, "X"))   # mouth roof
    for sx in (-1, 1):
        B.ellipsoid(H(sx * 0.82, -0.55, 0.38), (0.24 * k, 0.24 * k, 0.24 * k), "gold", nu=6, nv=4)               # eyes
        B.path_tube([H(sx * 0.6, 0.8, 0.7), H(sx * 0.95, 1.9, 1.5), H(sx * 1.2, 3.1, 1.7), H(sx * 1.2, 4.2, 1.2)],
                    [0.34 * k, 0.28 * k, 0.2 * k, 0.07 * k], "carve", seg=6)                                      # horns swept back
        for t in (-0.3, 0.5, 1.3, 2.1):                                                                          # teeth
            B.tube(H(sx * 0.42, -2.0 - t, -0.7), H(sx * 0.42, -2.0 - t, -1.15), 0.12 * k, 0.02, "gold", seg=4)
    for i in range(1, 6):   # neck ridge (spines) on the back of the neck
        p = bow[i]
        B.tube((0, p[1] + rad[i] * 0.7, p[2]), (0, p[1] + rad[i] * 0.7 + 0.9, p[2] + 0.45), 0.24, 0.03, "gold", seg=4)
    # stern: low sweep ending in a spiral curl
    stern = [(0, 20.8, 0.2), (0, 22.6, 2.0), (0, 24.0, 4.4), (0, 24.3, 6.6), (0, 23.8, 8.4), (0, 22.8, 9.3), (0, 21.8, 9.2),
             (0, 21.5, 8.2), (0, 22.2, 7.6), (0, 22.8, 8.2)]
    srad = [0.95, 0.88, 0.8, 0.72, 0.62, 0.5, 0.4, 0.3, 0.24, 0.2]
    B.path_tube(stern, srad, "carve", seg=7)
    B.tube((0, 24.2, 5.8), (0, 24.3, 6.2), 0.9, 0.9, "gold", seg=8)


def build_shields(B, M):
    names = ["sh_ochre", "sh_green", "sh_nat", "sh_black", "sh_ochre", "sh_white", "sh_green", "sh_ochre", "sh_nat", "sh_green",
             "sh_black", "sh_ochre"]
    for sgn in (1, -1):
        for j, y in enumerate(PORT_Y):
            nm = names[(j + (3 if sgn < 0 else 0)) % len(names)]
            z = sheer_z(y) - 1.15
            v = v_of_z(y, z)
            x = hull_x(y, v, 0.0) * sgn + sgn * 0.45
            n = Vector((sgn, 0.0, -0.18))
            B.disc((x, y, z), n, 1.42, 0.22, nm, seg=18)
            B.disc((x + sgn * 0.16, y, z), n, 1.42, 0.06, "iron", seg=18)      # rim ring (a hair larger look)
            B.disc((x + sgn * 0.17, y, z), n, 1.26, 0.09, nm, seg=18)
            B.ellipsoid((x + sgn * 0.34, y, z - 0.06), (0.45, 0.45, 0.45), "iron", nu=8, nv=5)   # boss


def build_mast_rig(B, M, state):
    B.tube((0, MAST_Y, DECK_Z), (0, MAST_Y, MAST_TOP), 0.62, 0.38, "oak", seg=10)
    B.box((0, MAST_Y, DECK_Z + 1.0), (1.6, 3.2, 1.4), "oak")    # mast partner / fish
    top = (0, MAST_Y, MAST_TOP)
    stays = [((0, -24.3, 8.0), 0.1), ((0, 23.9, 7.4), 0.1)]
    for p, r in stays:
        B.tube(top, p, r, r, "rope", seg=4, caps=False)
    for sgn in (1, -1):   # shrouds
        for dy in (-0.9, 0.9):
            gx = hull_x(MAST_Y + dy, 1.0, 0.0) * sgn
            B.tube((0, MAST_Y + dy * 0.2, MAST_TOP - 3.0), (gx, MAST_Y + dy * 3.0, sheer_z(MAST_Y)), 0.09, 0.09, "rope", seg=4, caps=False)
    if state == "sail":
        yz = YARD_Z
    else:
        yz = 12.0
    # yard
    B.tube((-SAIL_W / 2 - 1.2, MAST_Y - 0.4, yz), (SAIL_W / 2 + 1.2, MAST_Y - 0.4, yz), 0.34, 0.34, "oak", seg=8)
    B.tube((0, MAST_Y, yz), (0, MAST_Y - 0.4, yz), 0.55, 0.55, "iron", seg=8)
    if state != "sail":
        # furled sail: a bundle lashed along the yard, alternating team / natural segments
        n = 10
        for i in range(n):
            x0 = -SAIL_W / 2 + SAIL_W * i / n
            x1 = -SAIL_W / 2 + SAIL_W * (i + 1) / n
            B.tube((x0, MAST_Y - 0.4, yz - 0.95), (x1, MAST_Y - 0.4, yz - 0.95), 0.95, 0.95, "team" if i % 2 == 0 else "canvas", seg=10)
        for i in range(5):   # lashings
            x = -SAIL_W / 2 + SAIL_W * (i + 0.5) / 5 + 0.0
            B.tube((x, MAST_Y - 0.4, yz - 0.95), (x + 0.12, MAST_Y - 0.4, yz - 0.95), 1.05, 1.05, "rope", seg=10)
    # yard braces to the stern, and sheets (set sail only)
    for sgn in (1, -1):
        B.tube((sgn * (SAIL_W / 2 + 1.2), MAST_Y - 0.4, yz), (sgn * 3.2, 19.0, 3.6), 0.07, 0.07, "rope", seg=4, caps=False)
        if state == "sail":
            B.tube((sgn * SAIL_W / 2, MAST_Y - 1.6, YARD_Z - SAIL_H), (sgn * 4.3, -8.0, 3.7), 0.08, 0.08, "rope", seg=4, caps=False)


def build_steer_oar(B, M):
    sgn = -1   # starboard (right facing the bow, -X)
    x0 = hull_x(19.0, v_of_z(19.0, 3.0), 0.0) * sgn
    top = (x0 + sgn * 0.9, 19.0, 5.4)
    foot = (x0 + sgn * 2.6, 20.6, -2.6)
    B.tube(top, foot, 0.28, 0.28, "oak", seg=6)
    # blade
    d = Vector(foot) - Vector(top)
    d.normalize()
    B.box(Vector(foot) - d * 1.4, (0.20, 1.5, 3.2), "oak", rot=d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    B.tube((x0 + sgn * 0.95, 19.0, 5.3), (x0 + sgn * -2.2, 19.0, 5.3), 0.18, 0.18, "oak", seg=6)     # tiller across the stern
    B.box((x0, 19.0, 3.6), (0.7, 1.2, 1.2), "oak")                                                      # the steering boss on the rail


def build_chests(B, M):
    for (x, y, rz) in ((2.2, 10.0, 0.1), (-2.5, 12.5, -0.2), (1.8, -12.5, 0.0)):
        B.box((x, y, DECK_Z + 0.8), (2.2, 3.0, 1.6), "oak", rot=Matrix.Rotation(rz, 4, "Z"))
        B.box((x, y, DECK_Z + 1.65), (2.3, 3.1, 0.2), "iron", rot=Matrix.Rotation(rz, 4, "Z"))
    B.tube((0.4, 7.0, DECK_Z + 0.3), (0.4, 7.0, DECK_Z + 0.9), 1.1, 0.8, "rope", seg=10)       # coiled rope
    B.ellipsoid((-0.5, -9.3, DECK_Z + 0.3), (1.2, 1.2, 0.5), "rope", nu=8, nv=4)


def build_crew(B, M, state):
    def viking(x, y, z, yaw, tunic, pose):
        R = Matrix.Rotation(yaw, 4, "Z")

        def P(dx, dy, dz):
            return Vector((x, y, z)) + R.to_3x3() @ Vector((dx, dy, dz))
        if pose == "stand":
            B.tube(P(-0.45, 0, 0), P(-0.45, 0, 2.3), 0.4, 0.42, "pants", seg=6)
            B.tube(P(0.45, 0, 0), P(0.45, 0, 2.3), 0.4, 0.42, "pants", seg=6)
            tz = 2.3
        else:
            B.box(P(0, 0.0, 0.5), (1.5, 2.2, 0.8), "pants")
            tz = 0.9
        B.tube(P(0, 0, tz), P(0, 0, tz + 2.0), 0.95, 0.80, tunic, seg=8)                 # tunic
        B.tube(P(0, 0, tz + 1.35), P(0, 0, tz + 1.55), 1.0, 1.0, "tar", seg=8)           # belt
        B.ellipsoid(P(0, 0, tz + 2.55), (0.58, 0.6, 0.62), "skin", nu=8, nv=5)           # head
        B.ellipsoid(P(0, -0.1, tz + 2.8), (0.66, 0.68, 0.52), "steel", nu=8, nv=4)       # helmet
        B.box(P(0, -0.62, tz + 2.6), (0.12, 0.1, 0.6), "steel")                          # nasal
        B.ellipsoid(P(0, -0.28, tz + 2.1), (0.5, 0.42, 0.55), "beard", nu=6, nv=4)       # beard
        return P, tz
    # the steersman at the stern, a hand on the tiller
    P, tz = viking(-2.4, 19.6, DECK_Z, math.radians(200), "tunic2", "stand")
    B.tube(P(-0.85, 0, tz + 1.6), P(-1.9, -0.9, tz + 1.5), 0.3, 0.26, "tunic2", seg=5)
    B.tube(P(0.85, 0, tz + 1.6), P(0.9, -0.5, tz + 0.5), 0.3, 0.26, "tunic2", seg=5)
    # a lookout at the bow, one hand up on the stem, a round shield on the other arm
    P, tz = viking(0.0, -18.8, DECK_Z, math.radians(-10), "tunic1", "stand")
    B.tube(P(0.85, 0, tz + 1.6), P(0.5, -1.2, tz + 3.6), 0.3, 0.26, "tunic1", seg=5)
    B.tube(P(-0.85, 0, tz + 1.6), P(-1.2, -0.6, tz + 0.7), 0.3, 0.26, "tunic1", seg=5)
    B.disc(P(-1.7, -0.6, tz + 1.0), (-1, -0.4, 0), 1.15, 0.2, "sh_ochre", seg=14)
    # a rower resting beside the mast
    P, tz = viking(2.2, MAST_Y + 3.6, DECK_Z, math.radians(70), "tunic3", "sit")
    B.tube(P(0.8, 0, tz + 1.6), P(1.0, -1.3, tz + 0.7), 0.3, 0.26, "tunic3", seg=5)
    B.tube(P(-0.8, 0, tz + 1.6), P(-1.0, -1.3, tz + 0.7), 0.3, 0.26, "tunic3", seg=5)


def build_shipped_oars(B, M):
    """Oars shipped (lying inboard along each side, blades aft), for the sailing and beached states."""
    for sgn in (1, -1):
        for r in range(4):
            x = sgn * (3.0 - 0.0 * r) + sgn * (-0.25 * (r % 2))
            z = DECK_Z + 1.2 + 0.35 * (r // 2) + 0.0
            x = sgn * (hull_x(0.0, v_of_z(0.0, z), 0.42) - 0.55 - 0.55 * (r % 2))
            B.tube((x, -13.0 + 0.4 * r, z + 0.2 * (r % 2)), (x * 0.92, 13.5, z + 0.2 * (r % 2)), 0.17, 0.17, "oak", seg=5)
            B.box((x * 0.9, 14.7, z + 0.2 * (r % 2)), (0.42, 3.2, 0.12), "oak")


def build_beach_props(B, M):
    for sgn in (1, -1):
        for y in (-7.0, 8.0):
            xs = hull_x(y, 0.7, 0.0) * sgn
            B.tube((xs, y, 3.0), (xs + sgn * 4.4, y, -0.2), 0.3, 0.3, "oak", seg=5)


# ---------------------------------------------------------------- dynamic parts
def sail_surface(Bn, t, M):
    """The set square sail as a grid, striped by columns, billowing toward the bow, with a travelling ripple."""
    nx, nz = 20, 10
    ph = 2 * math.pi * t
    grid = []
    for iz in range(nz + 1):
        r = iz / nz   # 0 at the yard, 1 at the foot
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            x = (u - 0.5) * SAIL_W * (1.0 - 0.08 * r)
            belly = 2.6 * (1 - (2 * u - 1) ** 2) ** 0.8 * math.sin(math.pi * min(r * 0.92 + 0.06, 1.0)) ** 0.7
            belly *= 1.0 + 0.10 * math.sin(ph)
            rip = 0.34 * math.sin(ph * 1.0 - 3.2 * u * math.pi + 2.2 * r) * (0.35 + r) * (1 - (2 * u - 1) ** 2 * 0.3)
            y = MAST_Y - 0.9 - belly - rip
            z = YARD_Z - 0.4 - r * SAIL_H
            row.append((x, y, z))
        grid.append(row)
    ids = [[Bn.vert(p) for p in row] for row in grid]
    for iz in range(nz):
        for ix in range(nx):
            m = "team" if (ix // 2) % 2 == 0 else "canvas"
            Bn.face([ids[iz][ix], ids[iz][ix + 1], ids[iz + 1][ix + 1], ids[iz + 1][ix]], m)


def pennant(Bn, t, M):
    """A team-coloured streamer at the masthead, blown aft (+Y), waving."""
    ph = 2 * math.pi * t
    n = 10
    L, H0 = 9.0, 1.7
    top = []
    for i in range(n + 1):
        u = i / n
        h = H0 * (1 - u * 0.85)
        wave = 0.9 * math.sin(ph * 2 - u * 5.0) * u
        x = wave
        y = MAST_Y + 0.3 + L * u
        z = MAST_TOP + 0.4 - 0.9 * u + 0.4 * math.sin(ph * 2 - u * 4.0) * u
        top.append(((x, y, z), (x, y, z - h)))
    ids = [(Bn.vert(a), Bn.vert(b)) for a, b in top]
    for i in range(n):
        Bn.face([ids[i][0], ids[i + 1][0], ids[i + 1][1], ids[i][1]], "team")
    Bn.tube((0, MAST_Y, MAST_TOP - 0.1), (0, MAST_Y, MAST_TOP + 1.2), 0.15, 0.05, "gold", seg=5)


def oars_out(Bn, t, M):
    """24 oars rowing: each pivots in its port; drive (blade in the water, sweeping aft) then recovery (blade up and forward)."""
    p = t % 1.0
    yaw = -math.radians(20.0) * math.cos(2 * math.pi * p)           # -20 (forward) -> +20 (aft)
    pitch = math.radians(2.0 + 9.5 * math.sin(2 * math.pi * p))      # blade down during the drive, up in the recovery
    for sgn in (1, -1):
        for y in PORT_Y:
            z = port_z(y)
            x = hull_x(y, v_of_z(y, z), 0.0) * sgn
            d = Vector((sgn * math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), -math.sin(pitch)))
            piv = Vector((x, y, z))
            inboard = piv - d * 2.8
            tip = piv + d * 10.4
            Bn.tube(inboard, tip, 0.2, 0.13, "oak", seg=5)
            q = d.to_track_quat("X", "Z").to_matrix().to_4x4()
            Bn.box(tip - d * 1.5, (3.4, 0.14, 0.95), "oak", rot=q)
            Bn.box(piv - d * 1.5, (0.7, 0.7, 0.7), "oak")   # the handle grip hangs inboard (cheap)
