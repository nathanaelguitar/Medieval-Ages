#!/usr/bin/env python3
"""Zoomed close-up: rows = directions, cols = arquebusier / mhcf at idle0, walk3, attack0,4,8,12, blue, 2x nearest.
    python3 zoom_sheet.py OUT.png DIR_ARQ DIR_MHCF [dirs=0,1,2,3,4,5,6,7]"""
import sys
from PIL import Image
out, da, dm = sys.argv[1:4]
dirs = [int(x) for x in (sys.argv[4] if len(sys.argv) > 4 else "0,1,2,3,4,5,6,7").split(",")]
cols = [("idle", 0), ("walk", 3), ("attack", 2), ("attack", 5), ("attack", 8), ("attack", 12)]
S, CW, CH = 1.0, 200, 230
sheet = Image.new("RGB", (CW * len(cols) * 2, CH * len(dirs)), (95, 122, 75))
for r, k in enumerate(dirs):
    for ci, (u, d) in enumerate((("arquebusier", da), ("mhcf", dm))):
        for j, (clip, f) in enumerate(cols):
            im = Image.open(f"{d}/{u}_blue_{clip}_d{k}_{f}.png").convert("RGBA")
            im = im.resize((int(im.width * S), int(im.height * S)), Image.LANCZOS)
            x = (ci * len(cols) + j) * CW + (CW - im.width) // 2
            sheet.paste(im, (x, r * CH + CH - im.height), im)
sheet.save(out); print(out, sheet.size, im.size)
