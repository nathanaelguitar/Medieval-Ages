# SPDX-License-Identifier: GPL-3.0-or-later
"""rig_body.py with three extra prop kinds for the Monk, without editing the shared rig_body.py:

    blender --background --python art/source/monk/rig_monk.py -- <rig_body.py arguments>

Same wrapper pattern as art/source/berserker/rig_berserker.py (loads rig_body.py as a module with its trailing `main()`
stripped, wraps build_prop(), runs main()). Kinds (origin at the hand, long axis local +Y, flats facing local Z):
  monkstaff   a plain ash walking staff, a little taller than the man; `size=` = length in units (default 3.7),
              `butt=` = length below the hand (default 1.9), a rounded top knob and an iron ferrule.
  prayerbook  a small thick book, cover brown leather with a brass clasp and cream page block; held open-ish at the
              chest in the heal clip. `size=` = height along Y (default 0.62); the origin is the middle of the spine.
  reliquary   a small gilt-brass reliquary casket (a house-shaped box on a base) carried in both hands (carry clip);
              `size=` = length along X... default 0.7.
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
g["PROP_MATS"]["staff_ash"] = ((0.30, 0.20, 0.10, 1), 0.0, 0.8)
g["PROP_MATS"]["cover"] = ((0.20, 0.10, 0.05, 1), 0.0, 0.75)
g["PROP_MATS"]["pages"] = ((0.62, 0.56, 0.42, 1), 0.0, 0.9)
g["PROP_MATS"]["gilt"] = ((0.50, 0.36, 0.10, 1), 0.7, 0.4)


def build_prop(kind, name, size=None, opts=None):
    if kind not in ("monkstaff", "prayerbook", "reliquary"):
        return _orig_build_prop(kind, name, size, opts)
    import bmesh
    from mathutils import Vector
    _box, _tube, _prop_object = g["_box"], g["_tube"], g["_prop_object"]
    bm = bmesh.new()
    if kind == "monkstaff":
        L = size or 3.7
        butt = float(opts.get("butt", 1.9)) if opts else 1.9
        y0, y1 = -butt, -butt + L
        _tube(bm, [Vector((0, y0 + 0.04, 0)), Vector((0, (y0 + y1) / 2, 0)), Vector((0, y1 - 0.05, 0))],
              [0.058, 0.05, 0.056], 0, sides=6)                                # ash shaft, a touch fat to read at 30 px
        _tube(bm, [Vector((0, y0, 0)), Vector((0, y0 + 0.1, 0))], [0.07, 0.07], 1, sides=6)   # iron ferrule
        _tube(bm, [Vector((0, y1 - 0.12, 0)), Vector((0, y1 + 0.07, 0))], [0.085, 0.085], 0, sides=6)  # knob
        return _prop_object(name, bm, ["staff_ash", "iron"])
    if kind == "prayerbook":
        H = size or 0.62
        W, T = H * 0.72, 0.13
        _box(bm, 0, 0, 0, W, H, T, 1)                                          # leather board, whole book
        _box(bm, 0.015, 0, 0, W * 0.9, H * 0.94, T * 0.78, 2)                  # cream page block, slightly inset
        _box(bm, -W * 0.5, 0, 0, 0.05, H, T * 1.05, 1)                         # spine
        _box(bm, W * 0.5, 0, 0, 0.035, H * 0.12, T * 1.1, 3)                   # brass clasp
        return _prop_object(name, bm, ["wood", "cover", "pages", "gilt"])
    L = size or 0.7                                                            # reliquary
    _box(bm, 0, 0, 0, L, 0.30, 0.34, 3)                                        # gilt casket body
    _box(bm, 0, 0.22, 0, L * 0.9, 0.16, 0.26, 3)                               # roof ridge block
    _box(bm, 0, -0.18, 0, L * 1.06, 0.07, 0.40, 1)                             # dark plinth
    _box(bm, 0, 0.03, 0.175, L * 0.5, 0.12, 0.02, 2)                           # a pale panel
    return _prop_object(name, bm, ["wood", "cover", "pages", "gilt"])


g["build_prop"] = build_prop
g["main"]()
