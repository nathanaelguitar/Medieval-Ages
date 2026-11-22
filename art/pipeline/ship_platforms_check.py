#!/usr/bin/env python3
"""Draw the manifest's deck platform slots on a ship's sprites (blue, first frame of a clip) to check they sit on the deck.

    python3 art/pipeline/ship_platforms_check.py ios/WebGame/sprites caravel /tmp/ow_preview/caravel_platforms.png [--clip moored] [--dirs 0,1,3,5]
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw

COL = {"deck": (255, 230, 60), "fore": (255, 120, 60), "stern": (120, 255, 120), "half": (120, 255, 120), "poop": (120, 200, 255), "top": (255, 255, 255)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sprites")
    ap.add_argument("key")
    ap.add_argument("out")
    ap.add_argument("--clip", default="moored")
    ap.add_argument("--dirs", default="0,1,3,5,7")
    a = ap.parse_args()
    sp = Path(a.sprites)
    txt = (sp / f"manifest_{a.key}.js").read_text()
    m = json.loads(txt[txt.index("|| {}, ") + 7: txt.rindex(");")])
    head = m[a.key]
    ims = []
    for d in [int(x) for x in a.dirs.split(",")]:
        e = m[f"{a.key}_blue_{a.clip}_d{d}"]
        fr = m[e["files"][0].replace(".png", "")]
        im = Image.open(sp / fr["file"]).convert("RGBA")
        bg = Image.new("RGBA", im.size, (46, 96, 130, 255))
        bg.alpha_composite(im)
        dr = ImageDraw.Draw(bg)
        for name, per in head["platforms"].items():
            for dx, dy in per[f"d{d}"]:
                x, y = fr["fp_cx"] + dx, fr["fp_cy"] + dy
                dr.ellipse((x - 5, y - 3, x + 5, y + 3), outline=COL.get(name, (255, 0, 255)), width=2)
        ims.append(bg)
    W = sum(i.width for i in ims) + 10 * len(ims)
    sheet = Image.new("RGB", (W, max(i.height for i in ims)), (46, 96, 130))
    x = 0
    for i in ims:
        sheet.paste(i, (x, 0))
        x += i.width + 10
    sheet.save(a.out)
    print("wrote", a.out, sheet.size, "capacity", head.get("capacity"))


if __name__ == "__main__":
    main()
