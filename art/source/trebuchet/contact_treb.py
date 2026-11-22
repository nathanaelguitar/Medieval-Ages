#!/usr/bin/env python3
"""Contact sheet of the baked trebuchet: 8 directions (columns) x clips (rows: idle, fire frames 0/3/5(release)/8/12/15, wind 0/6/11, move 0/4,
death 0/6/11), blue on the left half and red on the right.  Needs Pillow only (the Spark).

    python3 art/source/trebuchet/contact_treb.py --sprites art/out/trebuchet_v1/sprites@2x --out /tmp/ow_preview/trebuchet_sprites.png
"""
import argparse, os
from PIL import Image, ImageDraw

ROWS = [("idle", 0), ("fire", 0), ("fire", 3), ("fire", 5), ("fire", 8), ("fire", 12), ("fire", 15), ("wind", 0), ("wind", 6), ("wind", 11),
        ("move", 0), ("move", 4), ("death", 0), ("death", 6), ("death", 11)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sprites", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--cell", type=int, default=150); ap.add_argument("--prefix", default="trebuchet"); ap.add_argument("--teams", default="blue,red")
    a = ap.parse_args()
    teams = a.teams.split(","); C = a.cell
    W = 8 * len(teams) * C + 70; H = len(ROWS) * C + 24
    sheet = Image.new("RGB", (W, H), (96, 116, 78)); dr = ImageDraw.Draw(sheet)
    for ti, team in enumerate(teams):
        for d in range(8):
            dr.text((70 + (ti * 8 + d) * C + 4, 4), "%s d%d" % (team, d), fill=(255, 255, 255))
        for ri, (clip, fi) in enumerate(ROWS):
            if ti == 0:
                dr.text((4, 24 + ri * C + 4), "%s %d" % (clip, fi), fill=(255, 255, 255))
            for d in range(8):
                fn = os.path.join(a.sprites, "%s_%s_%s_d%d_%d.png" % (a.prefix, team, clip, d, fi))
                if not os.path.exists(fn):
                    continue
                im = Image.open(fn).convert("RGBA"); s = min(C / im.width, C / im.height, 1.0)
                if s < 1: im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
                x = 70 + (ti * 8 + d) * C + (C - im.width) // 2; y = 24 + ri * C + C - im.height - 2
                sheet.paste(im, (x, y), im)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True); sheet.save(a.out); print("wrote", a.out, sheet.size)


if __name__ == "__main__":
    main()
