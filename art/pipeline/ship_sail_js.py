"""Runtime sails for the baked ships: the bake side of ios/WebGame/ship_sail_render.js (numpy only; Blender is used when present).

A ship model describes its cloth as a list of ITEMS in ship space (bow = -Y, +X port, z up, bake units):

    square(name, c, arm, drop, n, belly)   a square sail: yard centre c, half-yard vector `arm`, yard-to-foot vector `drop`, unit
                                            vector n the belly goes along (down wind), belly depth in units
    lateen(name, tack, peak, clew, n, belly)  a triangular lateen: the three corners, the belly side, belly depth
    pennant(name, at, wind, length, h0)     a streamer from a point, along the unit vector `wind`
    banner(name, at, wind, w, h)            a rectangular flag on a staff

With `--no-cloth` a bake script (bake_ship.py, bake_cog.py) renders, for every frame of a clip that has items:
  * the ship WITHOUT cloth (the normal tile), and
  * a FRONT tile: the same ship with the sails present as holdouts (holdout_object below), so only what stands in front of a sail
    is left where a sail is. post_front() cuts it to the neighbourhood of the sails: the engine draws base, sails, front, flags,
    which puts masts, shrouds and castles correctly over or under the cloth from every heading;
and writes `sail_js` (export below) into tiles.json -> the manifest header: every item's basis projected to sprite pixels from
the anchor, per heading and frame. The projection is orthographic and the ship moves rigidly, so a sail point is always
    P(al, be) = o + e1 * al + e2 * be + n * depth(al, be, time)
with the four 2D vectors per item per frame; shape() is the reference of the depth functions that the JS mirrors.
"""
import math

import numpy as np

BREATH = 0.07


def _a(p):
    return np.array([float(p[0]), float(p[1]), float(p[2])])


def _unit(v):
    v = _a(v)
    return v / max(np.linalg.norm(v), 1e-9)


def square(name, c, arm, drop, n, belly=None, foot=1.05, roach=0.07, role="course", phase=0.0):
    arm = _a(arm)
    return {"kind": "square", "name": name, "role": role, "o": _a(c), "e1": arm, "e2": _a(drop), "n": _unit(n),
            "belly": float(belly if belly is not None else 0.29 * np.linalg.norm(arm)), "foot": foot, "roach": roach, "phase": phase}


def lateen(name, tack, peak, clew, n, belly=None, role="lateen", phase=0.0):
    t, p, c = _a(tack), _a(peak), _a(clew)
    return {"kind": "lateen", "name": name, "role": role, "o": t, "e1": p - t, "e2": c - t, "n": _unit(n),
            "belly": float(belly if belly is not None else 0.065 * np.linalg.norm(p - t)), "phase": phase}


def pennant(name, at, wind, length, h0=1.5, role="pennant", phase=0.0, dark=False):
    return {"kind": "pennant", "name": name, "role": role, "o": _a(at), "n": _unit(wind), "len": float(length), "h": float(h0), "phase": phase, "dark": dark}


def banner(name, at, wind, w, h, role="banner", phase=0.0, cross=False):
    return {"kind": "banner", "name": name, "role": role, "o": _a(at), "n": _unit(wind), "len": float(w), "h": float(h), "phase": phase, "cross": cross}


def items_of(model, state):
    """The model's cloth for a clip ([] when the clip has none or the model has no sail_spec)."""
    f = getattr(model, "sail_spec", None)
    return list(f(state)) if f else []


def is_sail(it):
    return it["kind"] in ("square", "lateen")


# ---------------------------------------------------------------- the shape (mirrored in ship_sail_render.js)
def depth(it, al, be, t):
    """Belly depth in units at sail coordinates (square: al = u in -1..1, be = r in 0..1; lateen: al, be >= 0, al + be <= 1)."""
    br = 1.0 + BREATH * math.sin(2 * math.pi * t + it.get("phase", 0.0))
    if it["kind"] == "square":
        cu = 1.0 - al * al
        f = math.sin(0.5 * math.pi * be / 0.55) if be < 0.55 else 1.0 - 0.22 * ((be - 0.55) / 0.45) ** 2
        return it["belly"] * max(cu, 0.0) ** 0.72 * f * br
    s = be / max(1.0 - al, 1e-6)
    return it["belly"] * math.sin(math.pi * min(s, 1.0)) ** 0.85 * (1 - 0.35 * al) * min(1.0, (1 - al) * 2.4) * br


def coords(it, al, be):
    """Coefficients of e1 and e2 for the flat cloth point."""
    if it["kind"] == "square":
        cu = 1.0 - al * al
        return al * (1.0 + (it["foot"] - 1.0) * be), be * (1.0 - it["roach"] * cu * be)
    return al, be


def point(it, al, be, t):
    k1, k2 = coords(it, al, be)
    return it["o"] + it["e1"] * k1 + it["e2"] * k2 + it["n"] * depth(it, al, be, t)


def shape(it, t, n=14):
    """(verts, faces) of a sail at phase t (holdout mesh and outline source)."""
    V, F, ids = [], [], {}
    if it["kind"] == "square":
        for j in range(n + 1):
            for i in range(n + 1):
                ids[(i, j)] = len(V)
                V.append(point(it, -1 + 2 * i / n, j / n, t))
        for j in range(n):
            for i in range(n):
                F.append((ids[(i, j)], ids[(i + 1, j)], ids[(i + 1, j + 1)], ids[(i, j + 1)]))
    else:
        for i in range(n + 1):
            for j in range(n + 1 - i):
                ids[(i, j)] = len(V)
                V.append(point(it, i / n, j / n, t))
        for i in range(n):
            for j in range(n - i):
                F.append((ids[(i, j)], ids[(i + 1, j)], ids[(i, j + 1)]))
                if i + j < n - 1:
                    F.append((ids[(i + 1, j)], ids[(i + 1, j + 1)], ids[(i, j + 1)]))
    return V, F


def outline(it, t, n=10):
    if it["kind"] == "square":
        q = [(-1 + 2 * i / n, 0.0) for i in range(n + 1)] + [(1.0, j / n) for j in range(1, n + 1)]
        q += [(1 - 2 * i / n, 1.0) for i in range(1, n + 1)] + [(-1.0, 1 - j / n) for j in range(1, n)]
    else:
        q = [(i / n, 0.0) for i in range(n + 1)] + [(1 - i / n, i / n) for i in range(1, n + 1)] + [(0.0, 1 - j / n) for j in range(1, n)]
    return [point(it, a, b, t) for a, b in q]


# ---------------------------------------------------------------- Blender: the holdout sails of the front pass
def holdout_object(items, t, parent=None, name="sail_holdout"):
    import bpy
    mat = bpy.data.materials.get("sail_js_holdout")
    if mat is None:
        mat = bpy.data.materials.new("sail_js_holdout")
        mat.use_nodes = True
        nt = mat.node_tree
        for nd in list(nt.nodes):
            if nd.type != "OUTPUT_MATERIAL":
                nt.nodes.remove(nd)
        ho = nt.nodes.new("ShaderNodeHoldout")
        nt.links.new(ho.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    V, F = [], []
    for it in items:
        if not is_sail(it):
            continue
        v, f = shape(it, t)
        off = len(V)
        V += [tuple(float(x) for x in p) for p in v]
        F += [tuple(i + off for i in fc) for fc in f]
    me = bpy.data.meshes.new(name + "_me")
    me.from_pydata(V, [], F)
    me.materials.append(mat)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    for attr in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
        if hasattr(ob, attr):
            setattr(ob, attr, False)
    return ob


def remove_object(ob):
    import bpy
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)


# ---------------------------------------------------------------- the manifest header
NOTE = ("runtime sails (ship_sail_render.js). items: the cloth, in draw data order. states.<clip>.dirs[k]: order = sail indices far to near; "
        "face[i] > 0: the bellied (down wind) side of item i faces the camera; lit[i] > 0: the sun is on that side; info[i]: mast_top / yard_len / "
        "sail_drop / tilt (deg on screen) of each sail, means over the clip; frames[f][i] = [ox, oy, e1x, e1y, e2x, e2y, nx, ny] for a sail "
        "(square: o = yard centre, e1 = half yard, e2 = yard to foot; lateen: o = tack, e1 = to the peak, e2 = to the clew; n = one unit down "
        "wind) or [ox, oy, wx, wy] for a flag (one unit along the wind); sprite px from the anchor (fp_cx, fp_cy), x right, y down. "
        "A frame entry with `front` names the tile of everything that stands in front of the sails: draw base, sails, front, flags.")


def export(items, states, ship_matrix, R, back, sun_from, ppu, dirs):
    """states: {clip: frame count}; ship_matrix(state, t, k) -> 4x4; R = [right, up] (2x3); returns the sail_js header."""
    R = np.array(R, dtype=float)
    back = np.array(back, dtype=float)
    sun = np.array(sun_from, dtype=float)

    def px(v):
        q = R @ v * ppu
        return np.array([q[0], -q[1]])
    out = {"v": 2, "ppu": ppu, "note": NOTE, "states": {},
           "items": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in it.items() if k not in ("o", "e1", "e2", "n")} for it in items]}
    for st, nf in states.items():
        dl = []
        for k in range(dirs):
            frames = []
            for i in range(nf):
                mm = np.array(ship_matrix(st, i / nf, k), dtype=float)
                Rm, T = mm[:3, :3], mm[:3, 3]
                row = []
                for it in items:
                    o = px(Rm @ it["o"] + T)
                    if is_sail(it):
                        vals = np.concatenate([o, px(Rm @ it["e1"]), px(Rm @ it["e2"]), px(Rm @ it["n"])])
                    else:
                        vals = np.concatenate([o, px(Rm @ it["n"])])
                    row.append([round(float(v), 1) for v in vals])
                frames.append(row)
            yaw = np.array(ship_matrix(st, 0.0, k), dtype=float)[:3, :3]
            face, lit, dep, info = [], [], [], []
            for idx, it in enumerate(items):
                nw = yaw @ it["n"]
                face.append(round(float(nw @ back), 3))
                lit.append(round(float(nw @ sun), 3))
                if is_sail(it):
                    cen = it["o"] + (it["e2"] * 0.5 if it["kind"] == "square" else (it["e1"] + it["e2"]) / 3.0)
                    dep.append((float((yaw @ cen) @ back), idx))
                    f0 = np.array([fr[idx] for fr in frames])
                    e1 = f0[:, 2:4].mean(axis=0)
                    info.append({"mast_top": [round(float(f0[:, 0].mean()), 1), round(float(f0[:, 1].mean()), 1)],
                                 "yard_len": round(float(np.hypot(*e1)) * (2 if it["kind"] == "square" else 1), 1),
                                 "sail_drop": round(float(np.hypot(*f0[:, 4:6].mean(axis=0))), 1),
                                 "tilt": round(math.degrees(math.atan2(-e1[1], e1[0])), 1)})
                else:
                    info.append(None)
            dl.append({"order": [i for _, i in sorted(dep)], "face": face, "lit": lit, "info": info, "frames": frames})
        out["states"][st] = {"dirs": dl}
    return out


# ---------------------------------------------------------------- post-process: the front tile
def post_front(sail_js, state, d, frame, front_path, crop, ss, anchor, margin=7):
    """Cut the supersampled front tile to the crop and to the neighbourhood of the sails; returns the final RGBA image or None when
    nothing stands in front of a sail. anchor = (fp_cx, fp_cy) of the cropped final tile."""
    from PIL import Image, ImageDraw, ImageFilter
    x0, y0, cw, ch = crop
    im = Image.open(front_path).convert("RGBA").crop((x0, y0, x0 + cw, y0 + ch)).resize((cw // ss, ch // ss), Image.LANCZOS)
    D = sail_js["states"][state]["dirs"][d]
    mask = Image.new("L", im.size, 0)
    dr = ImageDraw.Draw(mask)
    for idx, it in enumerate(sail_js["items"]):
        if it["kind"] not in ("square", "lateen"):
            continue
        ox, oy, ax, ay, bx, by, nx, ny = D["frames"][frame][idx]
        pts = []
        for tt in (0.0, 0.25):                                # the breath of the belly
            for a, b in _outline_ab(it):
                k1, k2 = coords(it, a, b)
                dp = depth(it, a, b, tt)
                pts.append((anchor[0] + ox + ax * k1 + bx * k2 + nx * dp, anchor[1] + oy + ay * k1 + by * k2 + ny * dp))
            dr.polygon(pts[-len(_outline_ab(it)):], fill=255)
        # the belly's cap: the outline is the rim, the bulge can pass it on screen
        for a, b in _inner_ab(it):
            k1, k2 = coords(it, a, b)
            dp = depth(it, a, b, 0.25)
            x, y = anchor[0] + ox + ax * k1 + bx * k2 + nx * dp, anchor[1] + oy + ay * k1 + by * k2 + ny * dp
            dr.ellipse((x - 4, y - 4, x + 4, y + 4), fill=255)
    mask = mask.filter(ImageFilter.MaxFilter(2 * margin + 1))
    a = np.asarray(im).copy()
    a[..., 3] = (a[..., 3].astype(np.float32) * (np.asarray(mask) > 0)).astype(np.uint8)
    if int((a[..., 3] > 8).sum()) == 0:
        return None
    a[a[..., 3] == 0] = 0
    return Image.fromarray(a, "RGBA")


def _outline_ab(it, n=10):
    if it["kind"] == "square":
        q = [(-1 + 2 * i / n, 0.0) for i in range(n + 1)] + [(1.0, j / n) for j in range(1, n + 1)]
        return q + [(1 - 2 * i / n, 1.0) for i in range(1, n + 1)] + [(-1.0, 1 - j / n) for j in range(1, n)]
    return [(i / n, 0.0) for i in range(n + 1)] + [(1 - i / n, i / n) for i in range(1, n + 1)] + [(0.0, 1 - j / n) for j in range(1, n)]


def _inner_ab(it, n=8):
    if it["kind"] == "square":
        return [(-1 + 2 * i / n, j / n) for i in range(n + 1) for j in range(n + 1)]
    return [(i / n, j / n) for i in range(n + 1) for j in range(n + 1 - i)]
