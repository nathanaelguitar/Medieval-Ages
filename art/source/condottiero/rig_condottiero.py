# SPDX-License-Identifier: GPL-3.0-or-later
"""rig_body.py with one extra prop kind for the Condottiero, without editing the shared rig_body.py:

    blender --background --python art/source/condottiero/rig_condottiero.py -- <rig_body.py arguments>

Loads art/pipeline/rig_body.py as a module (its trailing `main()` call stripped), wraps build_prop() so that
`name=bastard` builds his sword, then runs rig_body's main() with the same arguments.

kind `bastard`: a long arming / bastard sword (hand-and-a-half, about 1.3 m at 4.2 units = 1.8 m). The same
conventions as rig_body's `greatsword`: origin at the right hand on the grip just below the cross-guard, the
blade along local +Y, the grip and pommel toward -Y (room for the left hand), the edges along local X, the
flats facing local Z. A plain STRAIGHT cross-guard (no parrying lugs, no ricasso: this is not the
Zweihander), a big gilt wheel pommel, a leather grip, a pale steel blade tapering to a point. Options:
size= overall length (default 3.05), grip= grip length behind the hand in units (default 0.36).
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


def build_prop(kind, name, size=None, opts=None):
    if kind != "bastard":
        return _orig_build_prop(kind, name, size, opts)
    import bmesh
    from mathutils import Vector
    _box, _tube, _prop_object = g["_box"], g["_tube"], g["_prop_object"]
    bm = bmesh.new()
    L = size or 3.05
    grip = float(opts.get("grip", 0.36)) if opts else 0.36
    y_g = 0.1                                                                # cross-guard line, just past the hand
    y_pom = -grip                                                            # grip end / pommel
    # grip: leather, slightly swelled in the middle (two short boxes)
    _box(bm, 0, (y_pom + y_g - 0.04) / 2, 0, 0.095, y_g - 0.04 - y_pom, 0.1, 1)
    _box(bm, 0, (y_pom + y_g) / 2 - 0.02, 0, 0.11, 0.12, 0.115, 1)
    # big wheel pommel (gilt): a disc of radius 0.11 in the X-Y plane, 0.09 thick, with a small button
    pts = [Vector((0.0, y_pom - 0.11, -0.045)), Vector((0.0, y_pom - 0.11, 0.045))]
    import math
    ring = []
    for k in range(14):
        a = 2 * math.pi * k / 14
        ring.append((0.11 * math.cos(a), y_pom - 0.11 + 0.11 * math.sin(a)))
    front = [bm.verts.new(Vector((x, y, 0.05))) for x, y in ring]
    back = [bm.verts.new(Vector((x, y, -0.05))) for x, y in ring]
    bm.faces.new(front).material_index = 2
    bm.faces.new(back[::-1]).material_index = 2
    n = len(ring)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], front[j], back[j], back[i])).material_index = 2
    _box(bm, 0, y_pom - 0.235, 0, 0.06, 0.05, 0.06, 2)                       # button
    # straight cross-guard, gilt ends
    _box(bm, 0, y_g, 0, 0.72, 0.065, 0.09, 0)
    for sx in (-1, 1):
        _box(bm, sx * 0.37, y_g, 0, 0.06, 0.09, 0.1, 2)
    # blade: from the guard to the point, 0.16 wide at the guard, diamond-ish section
    y0 = y_g + 0.035
    blade_len = L - (y0 - y_pom) - 0.22
    bv = _box(bm, 0, y0 + blade_len / 2, 0, 0.16, blade_len, 0.04, 0)
    for v in bv:
        t = min(1.0, max(0.0, (v.co.y - y0) / blade_len))
        v.co.x *= (1.0 - 0.88 * t ** 2.4)
        v.co.z *= (1.0 - 0.5 * t)
    del pts
    return _prop_object(name, bm, ["steel_lt", "leather", "brass"])


g["build_prop"] = build_prop
g["main"]()
