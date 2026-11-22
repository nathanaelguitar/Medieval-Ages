#!/usr/bin/env python3
"""Contact sheet of the knight line: 8 headings x idle / walk / attack for knight | cavalier | gendarme side by side (blue, frame 3 of each clip),
every frame anchored at its footprint centre (fp_cx / fp_cy) like the game does.
    python3 art/source/cavalier/knight_line_sheet.py [--sprites ios/WebGame/sprites] [--out /tmp/ow_preview/knight_line_sprites.png] [--frame 3] [--zoom 0.8]"""
import argparse, json, os
from PIL import Image, ImageDraw

def man(sp, s):
    t = open(os.path.join(sp, f"manifest_{s}.js")).read()
    return json.loads(t[t.index("{}, {") + 4 if "{}, {" in t else t.index("({") + 1:t.rindex("}") + 1])

ap = argparse.ArgumentParser()
ap.add_argument("--sprites", default="ios/WebGame/sprites"); ap.add_argument("--out", default="/tmp/ow_preview/knight_line_sprites.png")
ap.add_argument("--frame", type=int, default=3); ap.add_argument("--zoom", type=float, default=0.8)
ap.add_argument("--sets", default="knight,cavalier,gendarme"); ap.add_argument("--clips", default="idle,walk,attack")
a = ap.parse_args()
sets, clips = a.sets.split(","), a.clips.split(",")
M = {s: man(a.sprites, s) for s in sets}
CW, CH = int(300 * a.zoom), int(300 * a.zoom)
W, H = CW * len(sets) * len(clips) + 40, CH * 8 + 30
sheet = Image.new("RGB", (W, H), (95, 122, 75)); d = ImageDraw.Draw(sheet)
for si, s in enumerate(sets):
    for ci, c in enumerate(clips):
        col = si * len(clips) + ci
        d.text((40 + col * CW + 4, 6), f"{s} {c} f{a.frame}", fill=(255, 255, 255))
        for k in range(8):
            g = M[s].get(f"{s}_blue_{c}_d{k}")
            if not g: continue
            e = M[s][g["files"][min(a.frame, len(g["files"]) - 1)].replace(".png", "")]
            im = Image.open(os.path.join(a.sprites, e["file"])).convert("RGBA")
            im = im.resize((int(im.width * a.zoom), int(im.height * a.zoom)), Image.LANCZOS)
            ox, oy = 40 + col * CW + CW // 2, 30 + k * CH + CH - 60
            sheet.paste(im, (int(ox - e["fp_cx"] * a.zoom), int(oy - e["fp_cy"] * a.zoom)), im)
for k in range(8): d.text((6, 30 + k * CH + CH // 2), f"d{k}", fill=(255, 255, 255))
sheet.save(a.out); print(a.out, sheet.size)
