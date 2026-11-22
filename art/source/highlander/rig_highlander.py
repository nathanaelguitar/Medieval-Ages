# SPDX-License-Identifier: GPL-3.0-or-later
"""rig_body.py with one extra prop kind for the Scottish Highlander, without editing the shared rig_body.py:

    blender --background --python art/source/berserker/rig_berserker.py -- <rig_body.py arguments>

Same wrapper pattern as art/source/condottiero/rig_condottiero.py: loads art/pipeline/rig_body.py as a module (its
trailing `main()` call stripped), wraps build_prop() so that `name=lochaber` builds his axe, then runs main().

kind `lochaber`: a Lochaber axe, two-handed (Scottish, c.1540s): an ash haft (`size=` length in units, default 4.0, ~1.7 m), an iron
butt cap, a socket collar with long langets, a broad CURVED axe blade on the edge side (+X) with a belly and a long lower point,
and an upswept hook at the top. Same conventions as the berserker's `daneaxe`: origin at the right hand on the haft, long axis
local +Y (head at +Y, butt toward -Y), edge toward local +X, flats facing local Z. Options: size=, butt= (default 0.85), head= (scale).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PIPE = os.path.join(ROOT, "art", "pipeline")
sys.path.insert(0, PIPE)

src_path = os.path.join(PIPE, "rig_body.py")
with open(src_path) as fh:
    src = fh.read()
tail = src.rstrip().rsplit("\n", 1)
assert tail[1].strip() == "main()", "rig_body.py no longer ends with main(); update this wrapper"
g = {"__name__": "rig_body", "__file__": src_path}
exec(compile(tail[0] + "\n", src_path, "exec"), g)

_orig_build_prop = g["build_prop"]
# a darker steel for the axe head than the pike / greatsword "steel_lt": that one blows out to white in the sun at ~30 px
g["PROP_MATS"]["steel_dk"] = ((0.15, 0.15, 0.16, 1), 0.0, 0.85)
g["PROP_MATS"]["ash_dk"] = ((0.17, 0.105, 0.055, 1), 0.0, 0.75)


def build_prop(kind, name, size=None, opts=None):
    if kind != "lochaber":
        return _orig_build_prop(kind, name, size, opts)
    import bmesh
    from mathutils import Vector
    _box, _tube, _prop_object = g["_box"], g["_tube"], g["_prop_object"]
    bm = bmesh.new()
    L = size or 4.0
    butt = float(opts.get("butt", 0.85)) if opts else 0.85
    hk = float(opts.get("head", 1.0)) if opts else 1.0
    y0 = -butt
    y_t = y0 + L                                                             # top of the shaft (socket)
    # ash shaft, a touch fatter than real so it reads at ~30 px; swelled slightly toward the butt
    _tube(bm, [Vector((0, y0 + 0.05, 0)), Vector((0, (y0 + y_t) / 2, 0)), Vector((0, y_t - 0.1, 0))],
          [0.062, 0.052, 0.05], 0, sides=6)
    _tube(bm, [Vector((0, y0, 0)), Vector((0, y0 + 0.12, 0))], [0.075, 0.075], 2, sides=6)       # butt cap, iron
    _tube(bm, [Vector((0, y_t - 0.34, 0)), Vector((0, y_t + 0.24, 0))], [0.088, 0.088], 2, sides=6)  # socket collar
    for sx in (-1, 1):                                                       # langets (iron straps down the haft)
        _box(bm, 0, y_t - 0.9, sx * 0.05, 0.025, 0.9, 0.012, 2)
    _box(bm, -0.11, y_t - 0.05, 0, 0.1, 0.16, 0.08, 2)                       # poll lug behind the eye
    # the Lochaber blade: a broad curved plate on the edge side with a belly and a long lower point (x = toward the edge,
    # y = along the haft relative to y_t), per-point half-thickness
    pts = [(0.0, 0.46, 0.05), (0.3, 0.6, 0.045), (0.66, 0.5, 0.03), (0.92, 0.14, 0.014), (1.0, -0.3, 0.012),
           (0.9, -0.78, 0.012), (0.64, -1.06, 0.016), (0.38, -0.9, 0.03), (0.2, -0.56, 0.045), (0.0, -0.42, 0.05)]
    top, bot = [], []
    for x, y, t in pts:
        top.append(bm.verts.new(Vector((x * hk, y_t + y * hk, t))))
        bot.append(bm.verts.new(Vector((x * hk, y_t + y * hk, -t))))
    bm.faces.new(top).material_index = 1
    bm.faces.new(bot[::-1]).material_index = 1
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i], bot[i], bot[j], top[j])).material_index = 1
    # the upswept hook above the blade: rises from the socket and curls back over the haft (toward -X)
    _tube(bm, [Vector((0, y_t, 0)), Vector((0, y_t + 0.5 * hk, 0)), Vector((-0.12 * hk, y_t + 0.8 * hk, 0)),
               Vector((-0.4 * hk, y_t + 0.86 * hk, 0)), Vector((-0.55 * hk, y_t + 0.62 * hk, 0))],
          [0.06, 0.05, 0.045, 0.04, 0.008], 1, sides=4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _prop_object(name, bm, ["ash_dk", "steel_dk", "iron"])


g["build_prop"] = build_prop
g["main"]()
