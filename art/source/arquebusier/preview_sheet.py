#!/usr/bin/env python3
"""Contact sheet: per unit (arquebusier, hand cannoneer mhcf, man-at-arms) 8 directions x idle f0 / walk f3 / attack f8, blue then red.
    python3 preview_sheet.py OUT.png arquebusier=DIR mhcf=DIR man_at_arms=DIR   (DIR holds <unit>_<team>_<clip>_d<k>_<f>.png)"""
import sys
from PIL import Image, ImageDraw
out = sys.argv[1]
units = [a.split("=", 1) for a in sys.argv[2:]]
cols = [("idle", 0), ("walk", 3), ("attack", 8)]
CW, CH = 150, 170
nc = len(units) * 2 * len(cols)
W, H = nc * CW + 30, 8 * CH + 30
sheet = Image.new("RGB", (W, H), (95, 122, 75))
dr = ImageDraw.Draw(sheet)
ci = 0
for team in ("blue", "red"):
    for u, d in units:
        for clip, f in cols:
            dr.text((30 + ci * CW + 4, 8), f"{u[:8]} {team[0]} {clip}{f}", fill=(255, 255, 255))
            for k in range(8):
                try:
                    im = Image.open(f"{d}/{u}_{team}_{clip}_d{k}_{f}.png").convert("RGBA")
                except FileNotFoundError:
                    continue
                s = 0.5 if im.width > 150 else 1.0
                im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
                # bottom-centre align (cells of one unit share a scale)
                x = 30 + ci * CW + (CW - im.width) // 2
                y = 30 + k * CH + CH - im.height
                sheet.paste(im, (x, y), im)
            ci += 1
sheet.save(out)
print(out, sheet.size)
