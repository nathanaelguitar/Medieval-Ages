#!/usr/bin/env python3
"""QA composites of the baked cog: a lineup next to the other ships at the game's draw scale, and a sea composite.

    python3 art/source/cog/qa_composites.py ios/WebGame/sprites /tmp/ow_preview

Writes cog_lineup.png (every ship set found: longboat, nef, galley, caravel, carrack, cog; heading d1 and d0 side by side, plus a man-at-arms
for scale) and cog_sea.png (eight sailing headings in a ring and a moored cog on a sea-coloured ground with a soft wave texture).
"""
import json
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def load_manifest(path):
    txt = Path(path).read_text()
    i = txt.index("|| {}, ") + len("|| {}, ")
    return json.loads(txt[i: txt.rindex(");")])


def sprite(sp, m, key, clip, d, frame=0, team="blue"):
    e = m[f"{key}_{team}_{clip}_d{d}"]
    fr = m[e["files"][min(frame, e["frames"] - 1)].replace(".png", "")]
    return fr, Image.open(sp / fr["file"]).convert("RGBA")


def scale_of(m, key):
    h = m[key]
    return h["hull_tiles"] * 64 * 0.7071 / h["fp_w"]


def place(canvas, sp, m, key, clip, d, anchor, frame=0, mul=1.0):
    fr, im = sprite(sp, m, key, clip, d, frame)
    k = scale_of(m, key) * mul
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    canvas.alpha_composite(im, (round(anchor[0] - fr["fp_cx"] * k), round(anchor[1] - fr["fp_cy"] * k)))


def main():
    sp = Path(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    m = {}
    sets = []
    for key, clip in (("nef", "sail"), ("galley", "sail"), ("longboat", "sail"), ("cog", "sail"), ("caravel", "sail"), ("carrack", "sail")):
        f = sp / f"manifest_{key}.js"
        if f.exists():
            m.update(load_manifest(f))
            sets.append((key, clip))
    print("sets:", [s[0] for s in sets])
    # lineup
    W = 420 * len(sets) + 40
    img = Image.new("RGBA", (W, 760), (46, 96, 130, 255))
    dr = ImageDraw.Draw(img)
    for i, (key, clip) in enumerate(sets):
        x = 40 + 420 * i + 200
        place(img, sp, m, key, clip, 1, (x, 260))
        place(img, sp, m, key, clip, 0, (x, 560))
        dr.text((x - 190, 8), f"{key} ({m[key]['hull_tiles']} tiles)", fill=(255, 255, 255))
    img.convert("RGB").save(out / "cog_lineup.png")
    # sea
    random.seed(4)
    sea = Image.new("RGBA", (1500, 900), (44, 94, 128, 255))
    d2 = ImageDraw.Draw(sea)
    for _ in range(1100):
        x, y = random.randrange(1500), random.randrange(900)
        d2.line((x, y, x + random.randrange(10, 28), y), fill=(60, 114, 148, 255), width=1)
    cx, cy = 750, 450
    for k in range(8):
        a = 2 * math.pi * k / 8
        place(sea, sp, m, "cog", "sail", k, (cx + 470 * math.cos(a), cy + 250 * math.sin(a)), frame=k)
    place(sea, sp, m, "cog", "moored", 1, (cx, cy))
    sea.convert("RGB").save(out / "cog_sea.png")
    print("wrote", out / "cog_lineup.png", out / "cog_sea.png")


if __name__ == "__main__":
    main()
