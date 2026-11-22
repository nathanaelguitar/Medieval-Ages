# SPDX-License-Identifier: GPL-3.0-or-later
"""rig_body.py with one extra prop kind, `halberd`, without editing the shared rig_body.py:

    blender --background --python art/source/halberdier/rig_halberdier.py -- <rig_body.py arguments>

Same wrapper pattern as art/source/monk/rig_monk.py. Kind `halberd` (origin at the hand, long axis local +Y, the axe blade
points along local +X so `edge=` = where the blade faces, the rear fluke along -X, the flats of the blade in the X-Y plane):
  size=   overall length in units (default 5.5; 2.4 units = 1 m, so ~2.3 m)
  butt=   length below the hand (default 1.6)
  head=   scale of the head (blade, spike, fluke) (default 1.0; the pike's v2 trick: a bit oversized to read at ~30 px)
  radius= shaft radius (default 0.085)
Parts: ash shaft, long dark iron langets down the upper shaft, a steel crescent axe blade, a tall square-section top spike,
a downturned rear fluke (beak), an iron shoe at the butt.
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
# v2: the pike's pale steel blew out to a white disc at game scale (face-on blade over the torso): a mid-grey steel and a browner ash
g["PROP_MATS"]["steel_hal"] = ((0.46, 0.46, 0.48, 1), 0.35, 0.5)
g["PROP_MATS"]["ash_hal"] = ((0.36, 0.24, 0.12, 1), 0.0, 0.75)


def build_prop(kind, name, size=None, opts=None):
    if kind != "halberd":
        return _orig_build_prop(kind, name, size, opts)
    import bmesh
    from mathutils import Vector
    _tube, _prop_object = g["_tube"], g["_prop_object"]
    o = opts or {}
    L = size or 5.5
    butt = float(o.get("butt", 1.6))
    hk = float(o.get("head", 1.0))
    r = float(o.get("radius", 0.085))
    bm = bmesh.new()
    y0 = -butt
    y1 = y0 + L - 0.95 * hk                      # top of the shaft = the socket; the spike rises from here
    _tube(bm, [Vector((0, y0 + 0.14, 0)), Vector((0, (y0 + y1) / 2, 0)), Vector((0, y1, 0))],
          [r * 1.05, r, r * 0.92], 0, sides=6)                                   # ash shaft (mat 0)
    _tube(bm, [Vector((0, y0, 0)), Vector((0, y0 + 0.2, 0))], [r * 1.2, r * 1.2], 2, sides=6)   # iron shoe (mat 2)
    _tube(bm, [Vector((0, y1 - 0.22, 0)), Vector((0, y1 + 0.04, 0))], [r * 1.35, r * 1.35], 2, sides=6)  # socket
    # langets: long dark iron straps down both sides of the upper shaft, a collar at the foot (mat 2)
    for sx in (-1, 1):
        _tube(bm, [Vector((sx * r * 1.15, y1 - 1.35, 0)), Vector((sx * r * 1.15, y1 - 0.2, 0))],
              [0.03, 0.03], 2, sides=4)
    _tube(bm, [Vector((0, y1 - 1.4, 0)), Vector((0, y1 - 1.3, 0))], [r * 1.3, r * 1.3], 2, sides=6)
    # top spike: a long tapering square-section point (mat 1)
    _tube(bm, [Vector((0, y1 + 0.02, 0)), Vector((0, y1 + 0.42 * hk, 0)), Vector((0, y1 + 0.95 * hk, 0))],
          [0.075 * hk, 0.06 * hk, 0.006], 1, sides=4)
    # axe blade: a crescent / bearded plate in the local X-Y plane, thin along Z, edge at +X (mat 1)
    outline = [(0.03, 0.06), (0.40, 0.20), (0.74, 0.13), (0.92, -0.15), (0.90, -0.52), (0.76, -0.82), (0.52, -1.0),
               (0.25, -0.98), (0.03, -0.80)]
    zt = 0.045 * hk
    BX, BY = float(o.get("bw", 0.62)), float(o.get("bh", 0.8))        # blade width / height factors (a game-scale axe, not a disc)
    top = [bm.verts.new((x * hk * BX, y1 + y * hk * BY, zt)) for x, y in outline]
    bot = [bm.verts.new((x * hk * BX, y1 + y * hk * BY, -zt)) for x, y in outline]
    # a bevelled edge: pull the outer-edge points' z in
    for i, (x, y) in enumerate(outline):
        if x > 0.5:
            top[i].co.z *= 0.35
            bot[i].co.z *= 0.35
    n = len(outline)
    fs = [bm.faces.new(top), bm.faces.new(bot[::-1])]
    for i in range(n):
        fs.append(bm.faces.new((top[i], bot[i], bot[(i + 1) % n], top[(i + 1) % n])))
    for f in fs:
        f.material_index = 1
    # rear fluke / beak: a downturned hook opposite the blade (mat 1)
    _tube(bm, [Vector((-0.02, y1 - 0.32 * hk, 0)), Vector((-0.30 * hk, y1 - 0.30 * hk, 0)),
               Vector((-0.55 * hk, y1 - 0.42 * hk, 0)), Vector((-0.62 * hk, y1 - 0.72 * hk, 0))],
          [0.075 * hk, 0.065 * hk, 0.04 * hk, 0.006], 1, sides=4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _prop_object(name, bm, ["ash_hal", "steel_hal", "iron"])


g["build_prop"] = build_prop
g["main"]()
