#!/usr/bin/env python3
"""Add an Empty `HeadAnchor` to a combined mounted-knight .blend (the rider's helmet crest), saved in place. bake_sprites.py projects it per frame and
direction into the manifest as head_x / head_y (cell pixels, same convention as fp_cx / fp_cy), for ios/WebGame/knight_variants.js (per-civ plumes and head layers).

    blender --background art/models/gendarme_v3_v1/gendarme_rig.blend --python art/pipeline/add_head_anchor.py -- [--up 0.0] [--bone Biped_head]

The Empty is bone-parented to the rider's deform armature `RiderRig`: at the head bone's TAIL (the crown of the head), moved --up rig units along the bone (crest height).
"""
import argparse
import sys

import bpy


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--bone", default=None)
    ap.add_argument("--up", type=float, default=0.0)
    a = ap.parse_args(argv)
    rig = bpy.data.objects.get("RiderRig")
    if rig is None:
        sys.exit("no RiderRig armature in this file")
    names = [b.name for b in rig.data.bones]
    bone = a.bone or next((n for n in names if n.lower().endswith("head")), None) or next((n for n in names if "head" in n.lower()), None)
    if bone is None:
        sys.exit(f"no head bone in {names}")
    old = bpy.data.objects.get("HeadAnchor")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    e = bpy.data.objects.new("HeadAnchor", None)
    e.empty_display_type = "SPHERE"
    e.empty_display_size = 0.05
    bpy.context.scene.collection.objects.link(e)
    e.parent, e.parent_type, e.parent_bone = rig, "BONE", bone
    e.location = (0.0, a.up, 0.0)
    bpy.context.view_layer.update()
    print(f"== HeadAnchor on {bone} of RiderRig, up {a.up}; world {tuple(round(v, 3) for v in e.matrix_world.translation)}")
    bpy.ops.wm.save_mainfile()


main()
