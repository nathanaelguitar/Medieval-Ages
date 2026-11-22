#!/usr/bin/env python3
"""Contact sheet of a baked ship set: 8 headings (columns) x the clips, on a sea-coloured (and a sand-coloured for beached) ground,
at the game's draw scale, plus a 100% blue/red pair.

    python3 art/pipeline/ship_contact.py ios/WebGame/sprites longboat /tmp/ow_preview/longboat_sprites.png [--frame N]

Reads manifest_<key>.js from the sprites folder (the Object.assign payload), draws every direction of each clip at the draw scale of
the game (targetW = hullTiles * 64 * 0.7071 screen px over fp_w) so what you look at is what the phone draws at zoom 1.
"""
import argparse
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw


def load_manifest(path):
    txt = Path(path).read_text()
    i = txt.index("|| {}, ") + len("|| {}, ")
    body = txt[i : txt.rindex(");")]
    return json.loads(body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sprites")
    ap.add_argument("key")
    ap.add_argument("out")
    ap.add_argument("--frame", type=int, default=0)
    ap.add_argument("--scale", type=float, default=1.0, help="extra magnification (1 = the game at zoom 1 on a 1x screen)")
    a = ap.parse_args()
    sp = Path(a.sprites)
    m = load_manifest(sp / f"manifest_{a.key}.js")
    head = m[a.key]
    tiles = head["hull_tiles"]
    clips = head["clips"]
    k = tiles * 64 * 0.7071 / head["fp_w"] * a.scale
    cells = {}
    for c in clips:
        for d in range(head["dirs"]):
            e = m[f"{a.key}_blue_{c}_d{d}"]
            f = min(a.frame, e["frames"] - 1)
            fr = m[e["files"][f].replace(".png", "")]
            cells[(c, d)] = (fr, Image.open(sp / fr["file"]).convert("RGBA"))
    cw = int(max(fr["w"] for fr, _ in cells.values()) * k) + 16
    ch = int(max(fr["h"] for fr, _ in cells.values()) * k) + 16
    sheet = Image.new("RGB", (cw * head["dirs"], ch * len(clips)), (46, 96, 130))
    dr = ImageDraw.Draw(sheet)
    for r, c in enumerate(clips):
        if c == "beached":
            dr.rectangle((0, r * ch, sheet.width, (r + 1) * ch), fill=(176, 158, 112))
        for d in range(head["dirs"]):
            fr, im = cells[(c, d)]
            im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
            sheet.paste(im, (d * cw + 8, r * ch + 8), im)
            dr.text((d * cw + 6, r * ch + 4), f"{c} d{d}", fill=(255, 255, 255))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(a.out)
    print("wrote", a.out, sheet.size, f"scale {k:.3f} (hull {tiles} tiles)")


if __name__ == "__main__":
    main()
