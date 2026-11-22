#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Arcabuzeiro v2: turn the hand cannoneer's TRELLIS body texture into a grey wool jerkin (no new body).

    python3 art/source/arquebusier/recolor_wool.py IN.glb OUT.glb [preview.png]     # numpy + Pillow (Spark ~/mp venv)

The cannoneer's tabard / cloth is a saturated navy (the team panel): it becomes a warm grey wool with the
texture's own shading. The brown leather / cloth bulk is NOT touched here: rig_arquebusier.py (ensure_wool) desaturates and lifts it in the
shader, weighted by a per-vertex zone (torso, arms, breeches; not the head, hands or boots). The team colour then
comes only from the procedural sash prop (material *_team), and the same texture is used for both teams.
"""
import io
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline"))
from recolor_glb import read_glb, replace_bufferview, write_glb  # noqa: E402


def smooth(lo, hi, x):
    t = np.clip((x - lo) / max(hi - lo, 1e-6), 0, 1)
    return t * t * (3 - 2 * t)


def wool(im):
    hsv = np.asarray(im.convert("RGB").convert("HSV"), dtype=np.float32)
    H, S, V = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2] / 255
    blue = smooth(0.35, 0.55, S) * smooth(185, 205, H) * (1 - smooth(265, 285, H))
    # blue cloth -> grey wool, texture shading kept
    Hn = H * (1 - blue) + 32 * blue
    Sn = S * (1 - blue) + 0.22 * blue
    Vn = V * (1 - blue) + np.clip(0.18 + 0.20 * V, 0, 0.30) * blue
    brown = np.zeros_like(blue)   # the brown cloth / leather is lightened per vertex zone in rig_arquebusier.py (ensure_wool)
    out = np.stack([Hn * 255 / 360, Sn * 255, Vn * 255], axis=-1)
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "HSV").convert("RGB"), blue, brown


def main():
    inp, outp = sys.argv[1], sys.argv[2]
    js, binchunk = read_glb(inp)
    mat = js["materials"][0]
    tex = js["textures"][mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
    img = js["images"][tex["source"]]
    bv = js["bufferViews"][img["bufferView"]]
    o = bv.get("byteOffset", 0)
    im = Image.open(io.BytesIO(binchunk[o: o + bv["byteLength"]]))
    alpha = im.getchannel("A") if im.mode == "RGBA" else None
    out, blue, brown = wool(im)
    if alpha is not None:
        out.putalpha(alpha)
    buf = io.BytesIO()
    out.save(buf, "PNG", optimize=True)
    binchunk = replace_bufferview(js, binchunk, img["bufferView"], buf.getvalue())
    write_glb(outp, js, binchunk)
    print(f"wrote {outp}: blue {blue.mean()*100:.1f}%  brown {brown.mean()*100:.1f}%")
    if len(sys.argv) > 3:
        s = 768
        sheet = Image.new("RGB", (2 * s, s))
        sheet.paste(im.convert("RGB").resize((s, s)), (0, 0))
        sheet.paste(out.convert("RGB").resize((s, s)), (s, 0))
        sheet.save(sys.argv[3])


if __name__ == "__main__":
    main()
