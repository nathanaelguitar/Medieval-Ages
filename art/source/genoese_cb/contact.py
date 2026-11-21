#!/usr/bin/env python3
"""Contact sheet: 8 directions (rows) x [shipped crossbowman blue | Genoese blue | Genoese red] x idle/walk/attack(impact).
    python3 contact.py --gen art/out/genoese_cb_v1/sprites@2x --ref ios/WebGame/sprites --out /tmp/ow_preview/genoese_cb_sprites.png
The reference crossbowman in ios/WebGame/sprites is @2x already (the installed set). Frames per clip: idle 0, walk 3,
attack = the impact frame (2) and a mid-reload frame (7)."""
import argparse
import os
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("--gen", required=True)
ap.add_argument("--ref", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--frames", default="idle:0,walk:3,attack:2,attack:7")
ap.add_argument("--cell", type=int, default=200)
a = ap.parse_args()
fr = [tuple(x.split(":")) for x in a.frames.split(",")]
groups = [("crossbow", "blue", a.ref, "crossbow"), ("genoese_cb", "blue", a.gen, "genoese_cb"), ("genoese_cb", "red", a.gen, "genoese_cb")]
C = a.cell
W = len(groups) * len(fr) * C
sheet = Image.new("RGBA", (W, 8 * C + 24), (96, 120, 70, 255))
dr = ImageDraw.Draw(sheet)
for gi, (name, team, d, _) in enumerate(groups):
    for fi, (clip, k) in enumerate(fr):
        x0 = (gi * len(fr) + fi) * C
        dr.text((x0 + 4, 4), f"{name} {team} {clip}{k}", fill=(255, 255, 255, 255))
        for dirn in range(8):
            p = os.path.join(d, f"{name}_{team}_{clip}_d{dirn}_{k}.png")
            if not os.path.exists(p):
                continue
            im = Image.open(p).convert("RGBA")
            s = min(C / im.width, C / im.height, 1.0)
            if s < 1:
                im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
            sheet.alpha_composite(im, (x0 + (C - im.width) // 2, 24 + dirn * C + C - im.height - 6))
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
sheet.convert("RGB").save(a.out)
print("wrote", a.out, sheet.size)
