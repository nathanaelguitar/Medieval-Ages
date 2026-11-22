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


sys.path.insert(0, os.path.join(os.path.dirname(HERE), "halberdier"))
import polearm_heads
polearm_heads.install_materials(g)


def build_prop(kind, name, size=None, opts=None):
    if kind != "lochaber":
        return _orig_build_prop(kind, name, size, opts)
    return polearm_heads.build(g, "lochaber", name, size, opts)


g["build_prop"] = build_prop
g["main"]()
