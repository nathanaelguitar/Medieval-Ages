# SPDX-License-Identifier: GPL-3.0-or-later
"""rig_body.py with one extra prop kind for the Portuguese Arcabuzeiro, without editing the shared rig_body.py:

    blender --background --python art/source/arquebusier/rig_arquebusier.py -- <rig_body.py arguments>

Loads art/pipeline/rig_body.py as a module (its trailing `main()` call stripped), wraps build_prop() so that
`name=arquebus` builds a matchlock arquebus, then runs rig_body's main() with the same arguments.

kind `arquebus` (early 1500s serpentine matchlock): origin at the right hand on the wrist of the stock, local +Y
forward to the muzzle, +X across (the lock side is +X), +Z the top; the same conventions as rig_body's
`handcannon`, so it drops into the same hand attachment and aim / fire / reload clips. About 1.2 m real
(drawn a little larger, like the hand cannon, so it reads at ~30 px) = 3.1 units, i.e. nearly twice the hand
cannon's 1.65: a long round iron barrel with a flared muzzle and a front sight, a wooden fore-stock with two
iron bands, a curved stock whose butt drops down and ends in a thick rounded butt (concept art
art/source/concepts/arcabuzeiro/arquebus_prop.png), an S-shaped serpentine lever on the lock side holding a slow
match (a glowing tip), a small flash pan with its cover on the barrel's side, a trigger guard. No flintlock
cock, no ramrod showing. Options: size= overall length (default 3.1); mirror=1 puts the lock on local -X.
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
    if kind != "arquebus":
        return _orig_build_prop(kind, name, size, opts)
    import bmesh
    from mathutils import Vector
    _box, _tube, _prop_object = g["_box"], g["_tube"], g["_prop_object"]
    bm = bmesh.new()
    k = (size or 3.1) / 3.1                          # authored at 3.1 units overall
    mx = -1.0 if (opts and str(opts.get("mirror", "0")) == "1") else 1.0   # mirror=1: lock on local -X (the aim pose flips the edge axis)
    V = lambda x, y, z: Vector((mx * x * k, y * k, z * k))
    # material slots: 0 wood stock, 1 dark iron, 2 brass / the slow match
    WOOD, IRON, BRASS = 0, 1, 2
    z0 = 0.2                                         # barrel axis above the hand
    ym, yb = 2.0, 0.0                                # muzzle, breech (the stock starts here)
    r = lambda x: x * k
    # barrel: octagonal, a touch thicker at the breech, flared at the muzzle
    _tube(bm, [V(0, yb, z0), V(0, 0.8, z0), V(0, 1.6, z0), V(0, ym - 0.08, z0), V(0, ym, z0)],
          [r(0.125), r(0.11), r(0.1), r(0.1), r(0.135)], IRON, sides=8)
    for yy in (0.62, 1.22):                          # barrel bands holding the barrel to the fore-stock
        _tube(bm, [V(0, yy - 0.035, z0 - 0.02), V(0, yy + 0.035, z0 - 0.02)], [r(0.17), r(0.17)], IRON, sides=8)
    _box(bm, 0, ym - 0.12, z0 + 0.12, r(0.035), r(0.07), r(0.08), IRON)                   # front sight
    # fore-stock: a wooden half-round under the barrel from the breech to ~2/3 of its length
    _tube(bm, [V(0, yb - 0.05, z0 - 0.08), V(0, 0.8, z0 - 0.09), V(0, 1.45, z0 - 0.07)],
          [r(0.15), r(0.145), r(0.13)], WOOD, sides=6)
    # stock: from the breech back, the wrist, then the butt dropping down in a curve and ending thick
    _tube(bm, [V(0, yb, z0 - 0.04), V(0, -0.3, z0 - 0.1), V(0, -0.62, z0 - 0.2), V(0, -0.9, z0 - 0.4),
               V(0, -1.08, z0 - 0.66), V(0, -1.14, z0 - 0.9)],
          [r(0.16), r(0.15), r(0.15), r(0.19), r(0.25), r(0.27)], WOOD, sides=6)
    # lock on the +X side: lock plate, the S-shaped serpentine lever, the flash pan, the slow match
    _box(bm, mx * r(0.15), -0.12, z0 - 0.08, r(0.05), r(0.55), r(0.2), IRON)                      # lock plate
    ser = [V(0.17, -0.02, z0 + 0.02), V(0.17, 0.12, z0 + 0.2), V(0.17, -0.02, z0 + 0.4), V(0.17, 0.12, z0 + 0.58),
           V(0.17, 0.0, z0 + 0.7)]
    _tube(bm, ser, [r(0.045)] * len(ser), IRON, sides=5)                                   # serpentine
    match = [V(0.17, 0.0, z0 + 0.7), V(0.17, 0.14, z0 + 0.82), V(0.17, 0.3, z0 + 0.86), V(0.17, 0.42, z0 + 0.98)]
    _tube(bm, match, [r(0.03)] * len(match), BRASS, sides=4)                               # slow match, its end glowing
    _box(bm, mx * r(0.17), 0.46, z0 + 1.02, r(0.07), r(0.07), r(0.07), BRASS)
    _box(bm, mx * r(0.16), 0.42, z0 + 0.05, r(0.12), r(0.3), r(0.07), IRON)                       # flash pan on the barrel's side
    _box(bm, mx * r(0.16), 0.42, z0 + 0.1, r(0.12), r(0.2), r(0.03), BRASS)                       # pan cover
    # trigger guard below the wrist
    tg = [V(0, -0.1, z0 - 0.26), V(0, 0.02, z0 - 0.4), V(0, 0.22, z0 - 0.42), V(0, 0.34, z0 - 0.26)]
    _tube(bm, tg, [r(0.03)] * len(tg), IRON, sides=4)
    # slide the gun forward through the hand (the hand holds the wrist, so the butt does not run back through the body)
    yo = float(opts.get("yo", 0.4)) * k if opts else 0.4 * k
    for v in bm.verts:
        v.co.y += yo
    return _prop_object(name, bm, ["walnut", "barrel", "brass"])


g["build_prop"] = build_prop
g["main"]()
