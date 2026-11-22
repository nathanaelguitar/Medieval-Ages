#!/usr/bin/env python3
"""QA strips for the arquebusier v2 (needs Pillow; run in the Spark's ~/mp venv).

    python3 qa_strips.py SPRITES_DIR OUT_STRIPS.png [OUT_VS_REF.png REFERENCE.jpeg] [dir=1] [team=blue]

OUT_STRIPS: rows idle (12) / walk (12) / attack (16) of one direction, side by side, 3x nearest, with the frame
numbers and the engine impact frame outlined. OUT_VS_REF: the owner's 4x4 game-camera reference sheet (left) beside
the 16 attack frames of the same direction laid out in the same 4x4 grid (right), for the beat-by-beat comparison.
"""
import sys
from PIL import Image, ImageDraw

d, out = sys.argv[1], sys.argv[2]
vs = sys.argv[3] if len(sys.argv) > 3 else None
ref = sys.argv[4] if len(sys.argv) > 4 else None
k = int(sys.argv[5]) if len(sys.argv) > 5 else 1
team = sys.argv[6] if len(sys.argv) > 6 else "blue"
BG = (95, 122, 75)
IMPACT = 7


def frames(clip, n):
    return [Image.open(f"{d}/arquebusier_{team}_{clip}_d{k}_{i}.png").convert("RGBA") for i in range(n)]


rows = [("idle", frames("idle", 12)), ("walk", frames("walk", 12)), ("attack", frames("attack", 16))]
S = 3
cw = max(f.width for _, fs in rows for f in fs)
ch = max(f.height for _, fs in rows for f in fs)
ncol = max(len(fs) for _, fs in rows)
sheet = Image.new("RGB", (ncol * cw * S, len(rows) * (ch * S + 14)), BG)
dr = ImageDraw.Draw(sheet)
for r, (name, fs) in enumerate(rows):
    y0 = r * (ch * S + 14)
    dr.text((4, y0 + 1), f"{name} d{k} {team}: {len(fs)} frames" + (f", impact frame {IMPACT} outlined" if name == "attack" else ""), fill=(255, 255, 255))
    for i, f in enumerate(fs):
        big = f.resize((f.width * S, f.height * S), Image.NEAREST)
        x = i * cw * S + (cw * S - big.width) // 2
        y = y0 + 14 + ch * S - big.height
        sheet.paste(big, (x, y), big)
        dr.text((i * cw * S + 4, y0 + 14), str(i), fill=(255, 255, 160))
        if name == "attack" and i == IMPACT:
            dr.rectangle([i * cw * S, y0 + 14, (i + 1) * cw * S - 1, y0 + 14 + ch * S - 1], outline=(255, 220, 60), width=2)
sheet.save(out)
print(out, sheet.size)

if vs and ref:
    R = Image.open(ref).convert("RGB")
    af = frames("attack", 16)
    gw, gh = 4 * cw * S, 4 * ch * S
    sc = gh / R.height
    R = R.resize((int(R.width * sc), gh), Image.LANCZOS)
    grid = Image.new("RGB", (gw, gh), BG)
    gd = ImageDraw.Draw(grid)
    for i, f in enumerate(af):
        big = f.resize((f.width * S, f.height * S), Image.NEAREST)
        cx, cy = (i % 4) * cw * S, (i // 4) * ch * S
        grid.paste(big, (cx + (cw * S - big.width) // 2, cy + ch * S - big.height), big)
        gd.text((cx + 4, cy + 4), str(i) + (" FIRE" if i == IMPACT else ""), fill=(255, 255, 160))
    both = Image.new("RGB", (R.width + gw + 10, gh), (20, 20, 20))
    both.paste(R, (0, 0))
    both.paste(grid, (R.width + 10, 0))
    both.save(vs)
    print(vs, both.size)
