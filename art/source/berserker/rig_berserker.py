# SPDX-License-Identifier: GPL-3.0-or-later
"""rig_body.py with one extra prop kind for the Viking Berserker, without editing the shared rig_body.py:

    blender --background --python art/source/berserker/rig_berserker.py -- <rig_body.py arguments>

Same wrapper pattern as art/source/condottiero/rig_condottiero.py: loads art/pipeline/rig_body.py as a module (its
trailing `main()` call stripped), wraps build_prop() so that `name=daneaxe` builds his axe, then runs main().

kind `daneaxe`: a bearded Dane axe, two-handed. Same conventions as rig_body's `greatsword`: origin at the right
hand on the shaft, the long axis along local +Y (head end at +Y, the butt toward -Y), the blade edge toward local
+X, the flats facing local Z. An ash shaft (~1.5 m at 4.2 units = 1.8 m: `size=` is the overall length of the
shaft in units, default 3.5), an iron butt cap, an iron socket collar and two langets, and a big BEARDED steel
head: a flat polygon (upper horn, a convex edge, a long beard hooking down toward the shaft). Options:
size= shaft length (default 3.5), butt= shaft length behind the hand (default 0.75), head= head scale (default 1.0).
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
    if kind != "daneaxe":
        return _orig_build_prop(kind, name, size, opts)
    import bmesh
    from mathutils import Vector
    _box, _tube, _prop_object = g["_box"], g["_tube"], g["_prop_object"]
    bm = bmesh.new()
    L = size or 3.5
    butt = float(opts.get("butt", 0.75)) if opts else 0.75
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
    # the bearded head: outline in (x = toward the edge, y = along the shaft, relative to y_t), per-point half-thickness
    pts = [(0.0, 0.22, 0.05), (0.2, 0.36, 0.045), (0.52, 0.42, 0.04), (0.76, 0.38, 0.02),     # top: the upper horn
           (0.9, 0.16, 0.012), (0.95, -0.14, 0.012), (0.9, -0.46, 0.012), (0.72, -0.82, 0.014),  # edge to the beard tip
           (0.52, -0.78, 0.03), (0.36, -0.55, 0.04), (0.2, -0.34, 0.05), (0.0, -0.26, 0.05)]    # beard back to the socket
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
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _prop_object(name, bm, ["ash_dk", "steel_dk", "iron"])


g["build_prop"] = build_prop
g["main"]()
