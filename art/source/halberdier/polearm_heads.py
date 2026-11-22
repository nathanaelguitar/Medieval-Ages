# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared procedural polearm heads for the Halberdier (`halberd`) and the Highlander (`lochaber`), used by rig_halberdier.py and
rig_highlander.py (both exec rig_body.py as a module and pass its namespace `g`). v2 (owner: "the axe head looks bad": a pale flat oval
disc floating off the haft): a real crescent blade with a convex bevelled cutting edge, a concave back and two horns (not a disc), a bright
edge highlight line, a tang that joins it to the haft, a socket collar with riveted langets down the haft, a top spike and a hook / fluke,
mid-dark brushed steel (the pale steel blew out to white at game scale) and a brown ash haft.

    build(g, kind, name, size, opts)   kind: 'halberd' | 'lochaber'; origin at the hand, long axis local +Y, blade edge toward local +X.
Options (all in rig units, 2.4 units = 1 m): size= overall length, butt= length below the hand, head= blade scale, radius= haft radius.
"""


import os

DEFAULT_GLB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "concepts", "halberd_neon", "halberd_head_swiss_tex.glb")


def install_materials(g):
    pm = g["PROP_MATS"]
    pm["ash_ax"] = ((0.20, 0.115, 0.05, 1), 0.0, 0.75)          # brown ash
    pm["steel_ax"] = ((0.20, 0.20, 0.205, 1), 0.2, 0.55)       # mid-dark brushed steel
    pm["edge_ax"] = ((0.72, 0.72, 0.72, 1), 0.5, 0.35)        # the bright honed edge line
    pm["iron_ax"] = ((0.11, 0.11, 0.12, 1), 0.5, 0.6)          # dark socket, langets, shoe


MATS = ["ash_ax", "steel_ax", "edge_ax", "iron_ax"]            # material indices 0..3


def _plate(g, bm, pts, t_back, t_edge, edge_idx, y_off, scale_x, scale_y):
    """A flat blade plate in the local X-Y plane from outline pts, half thickness t_back at the back, t_edge on the points in edge_idx
    (a bevelled edge); returns the edge points (3D) for the highlight line."""
    from mathutils import Vector
    top, bot, edge = [], [], []
    for i, (x, y) in enumerate(pts):
        t = t_edge if i in edge_idx else t_back
        P = (x * scale_x, y_off + y * scale_y)
        top.append(bm.verts.new((P[0], P[1], t)))
        bot.append(bm.verts.new((P[0], P[1], -t)))
        if i in edge_idx:
            edge.append(Vector((P[0], P[1], 0.0)))
    n = len(pts)
    fs = [bm.faces.new(top), bm.faces.new(bot[::-1])]
    for i in range(n):
        j = (i + 1) % n
        fs.append(bm.faces.new((top[i], bot[i], bot[j], top[j])))
    for f in fs:
        f.material_index = 1
    return edge


def _trellis_head(g, bm, glb, y1, L, o):
    """Append a TRELLIS.2 halberd head (a GLB made from a Gemini Neon reference, art/source/concepts/halberd_neon) into bmesh bm as material 1
    (steel_ax), flat in the X-Y plane: spike along +Y (tip up), blade toward +X, fluke toward -X, thickness in Z. The mesh is auto-oriented
    (longest bbox axis = spike axis; the tip is the end away from the mass centroid; the blade is the side the centroid leans to), scaled so
    its length is `hlen` (default 0.24 of the haft length L) and placed with its bottom `sock` below the haft top y1. opts: hlen, sock, depth (z squash)."""
    import bpy
    from mathutils import Vector
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    new = [ob for ob in bpy.data.objects if ob not in before]
    pts, tris, cols = [], [], {}
    for ob in new:
        if ob.type != "MESH":
            continue
        me = ob.data
        base = len(pts)
        pts += [ob.matrix_world @ v.co for v in me.vertices]
        me.calc_loop_triangles()
        tris += [tuple(base + i for i in t.vertices) for t in me.loop_triangles]
        img = None                                                   # the TRELLIS base-colour texture -> per-vertex colour (hammered steel breakup)
        for slot in ob.material_slots:
            if slot.material and slot.material.use_nodes:
                for nd in slot.material.node_tree.nodes:
                    if nd.type == "TEX_IMAGE" and nd.image:
                        img = nd.image
                        break
        if img is not None and me.uv_layers.active is not None and os.environ.get("HALBERD_NO_TEX") is None:
            import numpy as np
            w, h = img.size
            arr = np.empty(w * h * 4, dtype=np.float32)
            img.pixels.foreach_get(arr)
            arr = arr.reshape(h, w, 4)
            uvd = me.uv_layers.active.data
            for t in me.loop_triangles:
                for vi, li in zip(t.vertices, t.loops):
                    if base + vi not in cols:
                        u, v = uvd[li].uv
                        cols[base + vi] = tuple(float(c) for c in arr[min(h - 1, max(0, int(v * h))), min(w - 1, max(0, int(u * w))), :3])
    for ob in new:
        bpy.data.objects.remove(ob, do_unlink=True)
    n = len(pts)
    mn = [min(p[i] for p in pts) for i in range(3)]
    mx = [max(p[i] for p in pts) for i in range(3)]
    ext = [mx[i] - mn[i] for i in range(3)]
    order = sorted(range(3), key=lambda i: -ext[i])
    ia, iw, idp = order[0], order[1], order[2]          # spike axis, width axis, depth axis
    cen = [sum(p[i] for p in pts) / n for i in range(3)]
    sa = 1.0 if cen[ia] < (mn[ia] + mx[ia]) / 2 else -1.0   # mass low (blade) -> tip is the other end
    sw = 1.0 if cen[iw] >= (mn[iw] + mx[iw]) / 2 else -1.0  # blade side = +X
    sd = sa * sw                                            # keep a right-handed mapping (no mirroring)
    hlen = float(o.get("hlen", float(os.environ.get("HALBERD_HLEN_FRAC", "0.37")) * L))
    k = hlen / ext[ia]
    sock = float(o.get("sock", 0.3))
    depth = float(o.get("depth", 1.0))
    lo = mn[ia] if sa > 0 else mx[ia]
    # x origin: the spike centre (median width coordinate of the top 30% along the spike axis)
    top = sorted((p for p in pts), key=lambda p: -sa * p[ia])[: max(8, n // 3)]
    xs = sorted(p[iw] for p in top)
    wc = xs[len(xs) // 2]
    dc = (mn[idp] + mx[idp]) / 2
    bw = float(o.get("bladew", os.environ.get("HALBERD_BLADE_W", "1.15")))      # widen the blade side only (+X)
    verts = [bm.verts.new((sw * (p[iw] - wc) * k * (bw if sw * (p[iw] - wc) > 0 else 1.0), y1 - sock + sa * (p[ia] - lo) * k, sd * (p[idp] - dc) * k * depth)) for p in pts]
    if cols and not os.environ.get("HALBERD_NO_BEVEL"):    # Neon round-4: a honed edge glint: brighten the outer 12% of the blade, the fluke tip and the spike tip
        vx = [v.co.x for v in verts]
        vy = [v.co.y for v in verts]
        xmax, xmin, ymax = max(vx), min(vx), max(vy)
        for i in list(cols):
            x, y = vx[i], vy[i]
            if x > 0.88 * xmax or x < 0.88 * xmin or y > ymax - 0.08 * (ymax - (y1 - sock)):
                cols[i] = tuple(min(1.0, c + 0.22) for c in cols[i])
    lay = bm.loops.layers.color.new("Col") if cols else None
    for a, b, c in tris:
        try:
            f = bm.faces.new((verts[a], verts[b], verts[c]))
            f.material_index = 1
            if lay is not None:
                for lp, vi in zip(f.loops, (a, b, c)):
                    cc = cols.get(vi, (0.3, 0.3, 0.3))
                    lp[lay] = (cc[0], cc[1], cc[2], 1.0)
        except ValueError:
            pass
    return hlen, bool(cols)


def build(g, kind, name, size=None, opts=None):
    import bmesh
    from mathutils import Vector
    _tube, _box, _prop_object = g["_tube"], g["_box"], g["_prop_object"]
    o = opts or {}
    hl = kind == "lochaber"
    # The owner picked the Neon-directed TRELLIS head (2026-11-22): it is the DEFAULT; HALBERD_PROCEDURAL=1 selects the old procedural head
    glb = None if (hl or os.environ.get("HALBERD_PROCEDURAL")) else (o.get("trellis") or os.environ.get("HALBERD_TRELLIS_GLB") or DEFAULT_GLB)
    if glb and not os.path.exists(glb):
        glb = None
    L = size or (4.0 if hl else 5.5)
    butt = float(o.get("butt", 0.85 if hl else 1.6))
    hk = float(o.get("head", 0.75 if hl else 0.7))
    r = float(o.get("radius", 0.06 if hl else 0.085))
    bm = bmesh.new()
    _tex = False
    lg = 1.0                                                   # langet / rivet scale
    if glb:       # Neon round-1 critique: neutral dark forged steel (no blue tint), slimmer langets, darker small rivets
        pm = g["PROP_MATS"]
        pm["steel_ax"] = (tuple(float(c) for c in os.environ.get("HALBERD_STEEL", "0.20,0.19,0.18").split(",")) + (1,), float(os.environ.get("HALBERD_METAL", "0.88")), float(os.environ.get("HALBERD_ROUGH", "0.28")))
        pm["iron_ax"] = ((0.30, 0.30, 0.31, 1), 0.7, 0.30)            # round 3: langets must read as steel straps on the wood
        pm["edge_ax"] = ((0.55, 0.55, 0.55, 1), 0.8, 0.25)            # round 3: domed rivet heads catch a glint
        pm["ash_ax"] = ((0.14, 0.08, 0.035, 1), 0.0, 0.75)            # round 3: weathered dark walnut / ash like the museum haft
        lg = 0.75
    y0 = -butt
    y1 = y0 + L - (0.45 if hl else 0.5) * hk * 1.4           # top of the haft (the socket); everything above is the head
    _tube(bm, [Vector((0, y0 + 0.14, 0)), Vector((0, (y0 + y1) / 2, 0)), Vector((0, y1, 0))], [r * 1.05, r, r * 0.92], 0, sides=6)  # haft
    _tube(bm, [Vector((0, y0, 0)), Vector((0, y0 + 0.2, 0))], [r * 1.25, r * 1.25], 3, sides=6)                                      # iron shoe
    # socket collar (flared top) and the langets: four riveted iron straps down the haft, long enough to read at game scale
    if not glb:
        _tube(bm, [Vector((0, y1 - 0.42, 0)), Vector((0, y1 - 0.1, 0)), Vector((0, y1 + 0.06, 0))], [r * 1.5, r * 1.6, r * 2.0], 3, sides=6)
    for sx in (-1, 1):
        _box(bm, sx * (r * 1.1 + 0.012), y1 - 0.75, 0, 0.034 * lg, 1.5, 0.075 * lg, 3)
        _box(bm, 0, y1 - 0.75, sx * (r * 1.1 + 0.012), 0.075 * lg, 1.5, 0.034 * lg, 3)
        for k in range(4):
            _box(bm, sx * (r * 1.1 + (0.02 if glb else 0.03)), y1 - 0.25 - k * 0.32, 0, 0.03 * (1.2 if glb else 1.0), 0.045 * (1.2 if glb else 1.0), 0.045 * (1.2 if glb else 1.0), 2)   # rivet heads
    if glb:
        _tex = _trellis_head(g, bm, glb, y1, L, o)[1]
        edge = []
    elif hl:
        # Lochaber axe: a broad CRESCENT blade on the edge side (+X): convex cutting edge, concave back, a horn at each end, joined to the
        # haft by a tang; a hook curling up and back from the socket.
        outline = [(0.55, 0.60), (0.80, 0.42), (0.97, 0.10), (1.00, -0.25), (0.92, -0.62), (0.72, -0.95),     # 0-5 the outer (cutting) arc
                   (0.66, -0.66), (0.56, -0.40), (0.52, -0.10), (0.54, 0.25), (0.58, 0.50)]                   # 6-10 the concave back
        edge = _plate(g, bm, outline, 0.055 * hk / 0.75, 0.014, {0, 1, 2, 3, 4, 5}, y1 + 0.05, hk / 0.75 * 0.85, hk / 0.75 * 0.85)
        s = hk / 0.75
        _box(bm, 0.21 * s, y1 + 0.05 - 0.12 * s, 0, 0.34 * s, 0.38 * s, 0.075, 1)                              # the tang joining blade and haft
        _tube(bm, [Vector((0, y1, 0)), Vector((0, y1 + 0.40 * s, 0)), Vector((-0.08 * s, y1 + 0.68 * s, 0)),
                   Vector((-0.30 * s, y1 + 0.74 * s, 0)), Vector((-0.40 * s, y1 + 0.54 * s, 0))],
              [0.07, 0.055, 0.045, 0.035, 0.008], 1, sides=4)                                                  # the top hook / beak
    else:
        # Halberd: spike + axe blade (horns, convex edge, concave back) + a downturned rear fluke.
        # v3 (owner's museum reference photo): a long square-section spike on a faceted shoulder, a squat notched axe blade (rising top horn,
        # convex edge, a long lower beard, scalloped bites cut into the back by the haft) with a central rib, and a FLAT downcurved fluke
        # with its own bite instead of the old tube.
        s = hk / 0.7
        sc = 0.95 * s
        _tube(bm, [Vector((0, y1 + 0.02, 0)), Vector((0, y1 + 0.55 * s, 0)), Vector((0, y1 + 1.22 * s, 0))], [0.092, 0.062, 0.008], 1, sides=4)  # long spike
        _tube(bm, [Vector((0, y1 + 0.02, 0)), Vector((0, y1 + 0.16 * s, 0)), Vector((0, y1 + 0.24 * s, 0))], [0.12, 0.13, 0.092], 3, sides=4)    # faceted shoulder
        outline = [(0.05, 0.30), (0.34, 0.34), (0.60, 0.50), (0.70, 0.20), (0.82, -0.08), (0.82, -0.40), (0.72, -0.74), (0.58, -1.04),       # 0-7 edge side (top horn, long lower beard)
                   (0.50, -0.72), (0.40, -0.54), (0.32, -0.50), (0.24, -0.62), (0.16, -0.52), (0.14, -0.36), (0.05, -0.28)]                  # 8-14 back: two scalloped bites
        edge = _plate(g, bm, outline, 0.05 * s, 0.014, {2, 3, 4, 5, 6, 7}, y1 - 0.05, sc, sc)
        _box(bm, 0.34 * sc, y1 - 0.05 + 0.04 * sc, 0, 0.62 * sc, 0.075 * sc, 0.05 * s * 2 + 0.05, 1)                                   # central rib along the blade
        fluke = [(-0.04, -0.10), (-0.30, -0.08), (-0.52, -0.16), (-0.64, -0.36), (-0.70, -0.70), (-0.58, -0.54), (-0.50, -0.42),       # 0-6 fluke, hooked tip at 4
                 (-0.40, -0.44), (-0.32, -0.36), (-0.04, -0.34)]                                                                        # 7-9 its bite and root
        edge2 = _plate(g, bm, fluke, 0.045 * s, 0.012, {2, 3, 4}, y1 - 0.05, sc, sc)
        if len(edge2) >= 2:
            _tube(bm, edge2, [0.018] * len(edge2), 2, sides=4)
    if len(edge) >= 2:                                                                                          # the bright edge highlight
        _tube(bm, edge, [0.02] * len(edge), 2, sides=4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    obj = _prop_object(name, bm, MATS)
    if glb:                                  # the TRELLIS head (material 1) shades smooth; the haft / straps stay faceted
        for pl in obj.data.polygons:
            if pl.material_index == 1:
                pl.use_smooth = True
        try:                                  # crisp facets: smooth only below a crease angle (Blender <= 4.0)
            obj.data.use_auto_smooth = True
            obj.data.auto_smooth_angle = 0.44 if "HALBERD_CREASE" not in os.environ else float(os.environ["HALBERD_CREASE"])
        except Exception:
            pass
        if _tex:                              # steel base colour = the baked photo colour (vertex colours) x a gain, so the forged breakup shows
            mat = obj.data.materials[1]
            nt = mat.node_tree
            bsdf = nt.nodes["Principled BSDF"]
            vc = nt.nodes.new("ShaderNodeVertexColor")
            vc.layer_name = "Col"
            mx = nt.nodes.new("ShaderNodeMixRGB")
            mx.blend_type = "MULTIPLY"
            mx.inputs[0].default_value = 1.0
            gain = float(os.environ.get("HALBERD_TEX_GAIN", "1.0"))
            mx.inputs[2].default_value = (gain, gain, gain, 1.0)
            nt.links.new(vc.outputs["Color"], mx.inputs[1])
            nt.links.new(mx.outputs["Color"], bsdf.inputs["Base Color"])
    return obj
