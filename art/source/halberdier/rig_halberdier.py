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
sys.path.insert(0, HERE)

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


import polearm_heads
polearm_heads.install_materials(g)


def build_prop(kind, name, size=None, opts=None):
    if kind != "halberd":
        return _orig_build_prop(kind, name, size, opts)
    return polearm_heads.build(g, "halberd", name, size, opts)


g["build_prop"] = build_prop
g["main"]()
