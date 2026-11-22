"""Shared Blender mesh/material helpers for the procedural sailing ships (caravel, carrack). Runs inside Blender 4.0+ (no add-ons).

Same conventions as art/source/longboat/longboat_model.py (which it was lifted from, so other ship agents can change that file freely):
units are the game's bake units (1 game tile = 6.36 units), the ship points to -Y, +X is its port side, z = 0 is the water line.
Everything is built from python-side mesh builders (verts / faces / material per face / optional uv per vertex), so per-frame parts
(sails, pennants) are rebuilt cheaply per animation frame and the bake can frame itself from the vertex arrays.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

_mat_cache = {}


def lerp(a, b, t):
    return a + (b - a) * t


def smooth_interp(xs, ys):
    """Cubic Hermite through (xs, ys) with Catmull-Rom tangents; returns f(x) (clamped to the ends)."""
    xs, ys = list(xs), list(ys)
    n = len(xs)
    m = []
    for i in range(n):
        a, b = max(i - 1, 0), min(i + 1, n - 1)
        m.append((ys[b] - ys[a]) / max(xs[b] - xs[a], 1e-9))

    def f(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = max(j for j in range(n - 1) if xs[j] <= x)
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        return h00 * ys[i] + h10 * h * m[i] + h01 * ys[i + 1] + h11 * h * m[i + 1]
    return f


# ---------------------------------------------------------------- materials
def mat(name, rgb, rough=0.65, metal=0.0, spec=0.3, grain=False, grain_scale=(2.2, 0.35, 2.2), grain_amt=1.0):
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
        mp.inputs["Scale"].default_value = grain_scale
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 5.0
        nz.inputs["Detail"].default_value = 6.0
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.35
        ramp.inputs["From Max"].default_value = 0.75
        ramp.inputs["To Min"].default_value = 1.0 - 0.28 * grain_amt
        ramp.inputs["To Max"].default_value = 1.0 + 0.18 * grain_amt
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


def cloth(name, rgb, trans=0.38):
    """Plain cloth: diffuse plus a little translucency so a sail glows when the sun is behind it."""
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


def sail_image(name, arr):
    """arr: H x W x 4 floats, row 0 = TOP. Channels: R = red cross, G = team stripe, B = seam shade (1 = none), A = inner white cross."""
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.ascontiguousarray(arr[::-1], dtype=np.float32).ravel())
    img.update()
    return img


def painted_sail_mat(name, img, cream, red, white, team_rgb, trans=0.34):
    """A sail with a painted cross (R), team stripe (G), cloth seams (B) and the cross's white inner (A) from `img`.
    The team colour lives in the node named 'TEAM' (see set_painted_team)."""
    if name in _mat_cache and _mat_cache[name].name in bpy.data.materials:
        return _mat_cache[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    out = nt.nodes["Material Output"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    tex.extension = "EXTEND"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex.outputs["Color"], sep.inputs["Color"])

    def mixn(a_default, b_default, fac_socket, blend="MIX"):
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = blend
        mx.inputs[6].default_value = (*a_default, 1)
        mx.inputs[7].default_value = (*b_default, 1)
        if fac_socket is not None:
            nt.links.new(fac_socket, mx.inputs[0])
        return mx
    m1 = mixn(cream, red, sep.outputs["Red"])
    m2 = mixn(cream, white, tex.outputs["Alpha"])
    nt.links.new(m1.outputs[2], m2.inputs[6])
    team = nt.nodes.new("ShaderNodeRGB")
    team.name = team.label = "TEAM"
    team.outputs[0].default_value = (*team_rgb, 1)
    m3 = mixn(cream, cream, sep.outputs["Green"])
    nt.links.new(m2.outputs[2], m3.inputs[6])
    nt.links.new(team.outputs[0], m3.inputs[7])
    comb = nt.nodes.new("ShaderNodeCombineColor")
    for ch in ("Red", "Green", "Blue"):
        nt.links.new(sep.outputs["Blue"], comb.inputs[ch])
    m4 = mixn(cream, cream, None, "MULTIPLY")
    m4.inputs[0].default_value = 1.0
    nt.links.new(m3.outputs[2], m4.inputs[6])
    nt.links.new(comb.outputs[0], m4.inputs[7])
    d = nt.nodes.new("ShaderNodeBsdfDiffuse")
    t = nt.nodes.new("ShaderNodeBsdfTranslucent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = trans
    for n in (d, t):
        nt.links.new(m4.outputs[2], n.inputs["Color"])
    nt.links.new(d.outputs[0], mix.inputs[1])
    nt.links.new(t.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    _mat_cache[name] = m
    return m


def set_painted_team(m, rgb):
    for n in m.node_tree.nodes:
        if n.name == "TEAM":
            n.outputs[0].default_value = (*rgb, 1)


# ---------------------------------------------------------------- sail textures
def cross_patee(arr, cx, cy, size, ch_red=0, ch_white=3, arm=0.30, flare=0.55):
    """Paint the Order of Christ cross (red cross pattee, a thin white cross inside) centred at pixel (cx, cy), `size` px tall/wide.
    Arms are tapered: narrow at the centre, flared at the ends."""
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = (xx - cx) / size * 2.0, (yy - cy) / size * 2.0      # -1 .. 1 across the cross
    ax, ay = np.abs(dx), np.abs(dy)
    half = lambda t: arm * (1.0 + flare * t ** 2) * 0.5           # half-width of an arm at distance t from centre
    inx = (ax <= 1.0) & (ay <= half(ax))
    iny = (ay <= 1.0) & (ax <= half(ay))
    red = (inx | iny)
    inner = ((ax <= 0.82) & (ay <= half(ax) * 0.24)) | ((ay <= 0.82) & (ax <= half(ay) * 0.24))
    arr[..., ch_red] = np.where(red, 1.0, arr[..., ch_red])
    arr[..., ch_white] = np.where(inner & red, 1.0, arr[..., ch_white])


def sail_texture(w, h, span, seam=0.62, stripe=None, cross=None, ppu=18):
    """Texture for a sail covering a span x span (units) square of the sail plane (uv 0..1). Returns H x W x 4.
    stripe: (y_intercept_units, thickness_units, slope) a team stripe along the line y = slope*x + intercept (units from the span's vertical centre, + = up);
    cross: (cx, cy, size) in the same units; seams every `seam` units run vertically (cloth strips)."""
    arr = np.zeros((h, w, 4), np.float32)
    arr[..., 2] = 1.0
    xs = (np.arange(w) + 0.5) / w * span - span / 2
    ys = span / 2 - (np.arange(h) + 0.5) / h * span
    X, Y = np.meshgrid(xs, ys)
    ph = np.mod(X, seam)
    arr[..., 2] = np.where(np.minimum(ph, seam - ph) < 0.035, 0.80, 1.0)
    if stripe:
        yc, th, slope = stripe
        Yr = Y - slope * X
        e = (np.abs(Yr - yc) - th / 2)
        arr[..., 1] = np.clip(0.5 - e / 0.12, 0.0, 1.0)      # soft 0.12-unit edge
        # a thin cream pinstripe either side so the band reads as painted
        arr[..., 1] = np.where((np.abs(np.abs(Yr - yc) - th / 2 - 0.35) < 0.07), 0.0, arr[..., 1])
    if cross:
        cx, cy, size = cross
        pcx, pcy = (cx + span / 2) / span * w, (span / 2 - cy) / span * h
        cross_patee(arr, pcx, pcy, size / span * w)
    return arr


def plane_frame(pts, up=(0, 0, 1)):
    """Orthonormal frame (ex, ey, n) of the best-fit plane of 3+ points, ey = world-up projected into the plane."""
    P = [Vector(p) for p in pts]
    n = (P[1] - P[0]).cross(P[2] - P[0]).normalized()
    u = Vector(up)
    ey = (u - n * u.dot(n))
    if ey.length < 1e-5:
        ey = Vector((0, 1, 0)) - n * n.y
    ey.normalize()
    ex = ey.cross(n).normalized()
    return ex, ey, n


# ---------------------------------------------------------------- mesh builder
class Builder:
    def __init__(self, name, mats, smooth=False):
        self.name, self.mats, self.smooth = name, mats, smooth
        self.v, self.f, self.m = [], [], []
        self.uv = {}
        self.index = {mm.name: i for i, mm in enumerate(mats)}
        self.obj = None

    def vert(self, p, uv=None):
        self.v.append((float(p[0]), float(p[1]), float(p[2])))
        if uv is not None:
            self.uv[len(self.v) - 1] = (float(uv[0]), float(uv[1]))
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
                p = Vector((radii[0] * math.sin(th) * math.cos(ph), radii[1] * math.sin(th) * math.sin(ph), radii[2] * math.cos(th)))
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

    def beam(self, p0, p1, w, h, mname, up=(0, 0, 1)):
        """A rectangular timber from p0 to p1, w wide (horizontal-ish) and h tall."""
        p0, p1 = Vector(p0), Vector(p1)
        ax = p1 - p0
        if ax.length < 1e-6:
            return
        y = ax.normalized()
        x = y.cross(Vector(up))
        if x.length < 1e-5:
            x = Vector((1, 0, 0))
        x.normalize()
        z = x.cross(y).normalized()
        R = Matrix((x, y, z)).transposed().to_4x4()
        self.box((p0 + p1) / 2, (w, ax.length, h), mname, rot=R)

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

    def grid(self, rows, mname_fn, uvs=None):
        """rows: list of lists of points (a quad grid); mname_fn(i, j) -> material name; uvs: same shape of (u, v) or None."""
        ids = [[self.vert(p, uvs[i][j] if uvs else None) for j, p in enumerate(row)] for i, row in enumerate(rows)]
        for i in range(len(rows) - 1):
            for j in range(len(rows[0]) - 1):
                self.face([ids[i][j], ids[i][j + 1], ids[i + 1][j + 1], ids[i + 1][j]], mname_fn(i, j))
        return ids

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
        if self.uv:
            while me.uv_layers:
                me.uv_layers.remove(me.uv_layers[0])
            layer = me.uv_layers.new(name="UV")
            uvs = np.zeros((len(self.v), 2), np.float32)
            for i, (u, v) in self.uv.items():
                uvs[i] = (u, v)
            vidx = np.zeros(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", vidx)
            layer.data.foreach_set("uv", uvs[vidx].ravel())
        if self.obj is None:
            self.obj = bpy.data.objects.new(self.name, me)
            bpy.context.scene.collection.objects.link(self.obj)
            if parent is not None:
                self.obj.parent = parent
        return self.obj


# ---------------------------------------------------------------- hull loft
class Hull:
    """A carvel hull lofted from a plan (half-width controls along the length) and a sheer / keel profile.

    t = (y + HL) / 2HL runs 0 (stem) -> 1 (transom). wctrl = [(t, half beam fraction)]; the section is an elliptical bilge up to the belly
    height zb, then tumblehome above it. keel(y), sheer(y) are the profile curves; x_at(y, z) the half width of the outer skin."""

    def __init__(self, HL, beam, wctrl, depth, zb, sheer_fn, tumble=0.0, tumble_ref=8.0, keel_pow=2.2, stern_keel=0.5):
        self.HL, self.beam = HL, beam
        self.wf = smooth_interp([c[0] for c in wctrl], [c[1] for c in wctrl])
        self.depth, self.zb, self.sheer_fn = depth, zb, sheer_fn
        self.tumble, self.tumble_ref, self.keel_pow, self.stern_keel = tumble, tumble_ref, keel_pow, stern_keel

    def tt(self, y):
        return min(max((y + self.HL) / (2 * self.HL), 0.0), 1.0)

    def hw(self, y):
        return self.beam * max(self.wf(self.tt(y)), 0.0)

    def keel(self, y):
        s = abs(y) / self.HL
        d = self.depth * (self.stern_keel if y > 0 else 1.0)
        return -d * (1.0 - min(s, 1.0) ** self.keel_pow)

    def sheer(self, y):
        return self.sheer_fn(y)

    def x_at(self, y, z, inset=0.0):
        w = self.hw(y)
        k = self.keel(y)
        if z <= self.zb:
            u = min(max((self.zb - z) / max(self.zb - k, 1e-6), 0.0), 1.0)
            s = math.sqrt(max(1.0 - u ** 2, 0.0))
        else:
            u = (z - self.zb) / self.tumble_ref
            s = 1.0 - self.tumble * u ** 1.5
        return max(w * s - inset, 0.0)

    def stations(self, n=64):
        return [-self.HL + 2 * self.HL * (0.5 - 0.5 * math.cos(math.pi * i / n)) for i in range(n + 1)]

    def zv(self, y, v):
        k, s = self.keel(y), self.sheer(y)
        return k + (s - k) * v

    def strip(self, B, sgn, v0, v1, mname, out0=0.0, out1=0.0, n=64, ys=None, y0=None, y1=None):
        """A band of the outer skin between height parameters v0 and v1 (optionally standing proud by out0 / out1)."""
        ys = ys or self.stations(n)
        if y0 is not None:
            ys = [y for y in ys if y0 <= y <= y1]
        for a in range(len(ys) - 1):
            ya, yb = ys[a], ys[a + 1]
            pts = []
            for y in (ya, yb):
                za, zb_ = self.zv(y, v0), self.zv(y, v1)
                pts.append(((sgn * (self.x_at(y, za) + out0), y, za), (sgn * (self.x_at(y, zb_) + out1), y, zb_)))
            (lo_a, hi_a), (lo_b, hi_b) = pts
            if sgn > 0:
                B.quad(lo_a, lo_b, hi_b, hi_a, mname)
            else:
                B.quad(lo_b, lo_a, hi_a, hi_b, mname)


# ---------------------------------------------------------------- small fittings
def rope(B, p0, p1, r=0.09, sag=0.0, mname="rope", seg=4, n=1):
    """A rope from p0 to p1, optionally sagging (a catenary-ish droop in z) built from n segments."""
    p0, p1 = Vector(p0), Vector(p1)
    if sag == 0.0 or n < 2:
        B.tube(p0, p1, r, r, mname, seg=seg, caps=False)
        return
    pts = []
    for i in range(n + 1):
        t = i / n
        p = p0.lerp(p1, t)
        p.z -= sag * 4 * t * (1 - t)
        pts.append(p)
    for a, b in zip(pts[:-1], pts[1:]):
        B.tube(a, b, r, r, mname, seg=seg, caps=False)


def cannon(B, pos, yaw, length=3.6, bore=0.5, scale=1.0, bed=True, out=0.0):
    """Early wrought-iron breech-loading bombard on a timber bed (hooped stave barrel). pos = breech centre, firing direction yaw about Z
    (0 = toward +X). `out` slides the barrel along its axis."""
    R = Matrix.Rotation(yaw, 4, "Z")
    L = length * scale
    P = lambda dx, dy, dz: Vector(pos) + R.to_3x3() @ Vector((dx, dy, dz))
    b0, b1 = out - 0.15 * L, out + 0.85 * L
    B.tube(P(b0, 0, 0), P(b1, 0, 0), bore * 1.05 * scale, bore * 0.92 * scale, "iron", seg=8)
    B.tube(P(b1 - 0.02 * L, 0, 0), P(b1 + 0.05 * L, 0, 0), bore * 1.12 * scale, bore * 1.12 * scale, "iron", seg=8)   # muzzle swell
    B.disc(P(b1 + 0.055 * L, 0, 0), P(1, 0, 0) - P(0, 0, 0), bore * 0.45 * scale, 0.02, "tar", seg=8)                    # dark bore
    for i in range(1, 6):                                                                                                  # hoops
        x = b0 + (b1 - b0) * i / 6
        B.tube(P(x - 0.06 * scale, 0, 0), P(x + 0.06 * scale, 0, 0), bore * 1.2 * scale, bore * 1.2 * scale, "iron_dark", seg=8)
    B.tube(P(b0 - 0.5 * scale, 0, 0), P(b0, 0, 0), bore * 0.8 * scale, bore * 1.0 * scale, "iron", seg=8)               # breech block
    if bed:
        B.box(P(out - 0.1 * L, 0, -bore * 1.1 * scale), (0.7 * L, bore * 2.4 * scale, bore * 0.8 * scale), "oak", rot=R)
        for dx in (-0.25 * L, 0.35 * L):
            B.box(P(out + dx, 0, -bore * 0.8 * scale), (0.16 * scale, bore * 3.0 * scale, bore * 1.2 * scale), "oak_dark", rot=R)


def anchor(B, pos, yaw, size=1.0, tilt=0.0, lying=False):
    """A wrought-iron stock anchor: shank, ring, two curved arms with flukes, wooden stock. Hung with the shank along z (or along x if lying)."""
    R = Matrix.Rotation(yaw, 4, "Z") @ (Matrix.Rotation(math.pi / 2, 4, "Y") if lying else Matrix.Identity(4)) @ Matrix.Rotation(tilt, 4, "X")
    P = lambda dx, dy, dz: Vector(pos) + R.to_3x3() @ (Vector((dx, dy, dz)) * size)
    B.tube(P(0, 0, 0), P(0, 0, 3.6), 0.13 * size, 0.1 * size, "iron", seg=6)
    B.tube(P(0, 0, 3.7), P(0.25, 0, 3.9), 0.09 * size, 0.09 * size, "iron", seg=5)
    B.tube(P(0.18, 0, 3.7), P(0.18, 0.001, 3.95), 0.2 * size, 0.2 * size, "iron", seg=8)                     # ring (stub)
    B.tube(P(-1.55, 0, 0.0), P(1.55, 0, 0.0), 0.12 * size, 0.12 * size, "iron", seg=6)                       # crown bar / arms (curved by joints)
    for sx in (-1, 1):
        B.tube(P(sx * 1.55, 0, 0.0), P(sx * 1.7, 0, 0.7), 0.11 * size, 0.1 * size, "iron", seg=6)
        B.beam(P(sx * 1.55, 0, 0.5), P(sx * 1.85, 0, 0.95), 0.1 * size, 0.55 * size, "iron")                  # fluke
    B.box(P(0, 0, 3.1), (0.14 * size, 2.7 * size, 0.14 * size), "oak")                                       # stock (across the arms)


def barrel(B, pos, r=0.55, h=1.1):
    p = Vector(pos)
    B.tube(p, p + Vector((0, 0, h)), r * 0.92, r * 0.92, "oak", seg=8)
    for z in (0.15, 0.85):
        B.tube(p + Vector((0, 0, h * z)), p + Vector((0, 0, h * z + 0.07)), r * 0.98, r * 0.98, "iron_dark", seg=8)


def crows_nest(B, c, r=1.5, h=1.1, mast_r=0.45, mats=("oak", "oak_dark", "tar")):
    """A round fighting top: floor, flared planked parapet with a rim, struts underneath."""
    x, y, z = c
    seg = 14
    B.tube((x, y, z), (x, y, z + 0.16), r, r, mats[1], seg=seg)
    rows = []
    for k, (rr, zz) in enumerate(((r * 0.95, 0.12), (r * 1.12, h * 0.55), (r * 1.22, h))):
        rows.append([(x + rr * math.cos(2 * math.pi * i / seg), y + rr * math.sin(2 * math.pi * i / seg), z + zz) for i in range(seg + 1)])
    B.grid(rows, lambda i, j: mats[0] if (j % 2 == 0) else mats[1])
    B.tube((x, y, z + h), (x, y, z + h + 0.14), r * 1.24, r * 1.24, mats[1], seg=seg, caps=False)
    for i in range(seg):
        a = 2 * math.pi * (i + 0.5) / seg
        B.tube((x + 0.35 * math.cos(a), y + 0.35 * math.sin(a), z - 1.1), (x + r * 0.95 * math.cos(a), y + r * 0.95 * math.sin(a), z), 0.1, 0.1, mats[1], seg=4, caps=False)


# ---------------------------------------------------------------- cloth
def pennant(Bn, base, t, length=7.0, h0=1.5, mname="team", fork=0.35, phase=0.0, wind=(0.0, 1.0)):
    """A swallow-tailed pennant from `base`, streaming along `wind` (xy direction), waving with phase t."""
    ph = 2 * math.pi * t + phase
    n = 10
    wx, wy = wind
    side = (-wy, wx)
    top, bot = [], []
    for i in range(n + 1):
        u = i / n
        h = h0 * (1 - u * 0.55)
        wave = 0.8 * math.sin(ph * 2 - u * 5.0) * u
        x = base[0] + wx * length * u + side[0] * wave
        y = base[1] + wy * length * u + side[1] * wave
        z = base[2] - 0.9 * u + 0.35 * math.sin(ph * 2 - u * 4.0) * u
        top.append((x, y, z))
        bot.append((x, y, z - h))
    ids_t = [Bn.vert(p) for p in top]
    ids_b = [Bn.vert(p) for p in bot]
    # swallowtail notch: the last `fork` of the length is two points joined to the base of the notch
    m0 = int(round((1 - fork) * n))
    for i in range(m0):
        Bn.face([ids_t[i], ids_t[i + 1], ids_b[i + 1], ids_b[i]], mname)
    mid_x = (top[m0][0] + bot[m0][0]) / 2
    nmid = Bn.vert(((top[m0][0] + bot[m0][0]) / 2, (top[m0][1] + bot[m0][1]) / 2, (top[m0][2] + bot[m0][2]) / 2))
    Bn.face([ids_t[m0], ids_t[n], nmid], mname)
    Bn.face([nmid, ids_b[n], ids_b[m0]], mname)
    return top[-1]


def banner(Bn, base, t, w, h, mname, wind=(0.0, 1.0), phase=0.0, droop=0.0):
    """A rectangular banner on a horizontal pole sticking out of `base` toward `wind`, hanging down by h, rippling."""
    ph = 2 * math.pi * t + phase
    nx, nz = 8, 4
    wx, wy = wind
    side = (-wy, wx)
    rows = []
    for iz in range(nz + 1):
        r = iz / nz
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            wave = 0.45 * math.sin(ph * 2 - u * 4.5 + r * 1.3) * (0.3 + u)
            x = base[0] + wx * w * u + side[0] * wave
            y = base[1] + wy * w * u + side[1] * wave
            z = base[2] - r * h - droop * u * r
            row.append((x, y, z))
        rows.append(row)
    Bn.grid(rows, lambda i, j: mname)
