#!/usr/bin/env python3
"""Lineup of every installed ship set at ONE scale (the game's draw scale: hullTiles * 64 * 0.7071 screen px over fp_w), on a sea ground.

    python3 art/pipeline/ships_lineup.py ios/WebGame/sprites /tmp/ow_preview/ships_lineup_all.png [--scale 1.5] [--clip sail] [--dirs 1,3,5,7]

Looks for manifest_<key>.js for the known ship keys (longboat, galley, nef, cog, caravel, carrack), draws each in the chosen headings
(columns) with the man-at-arms-sized 5 unit scale bar (a man = 5 bake units = 7.12 screen px per unit at 1x) and its hull length in tiles.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw

KEYS = ["nef", "galley", "longboat", "cog", "caravel", "carrack"]


def load_manifest(path):
    txt = Path(path).read_text()
    i = txt.index("|| {}, ") + len("|| {}, ")
    return json.loads(txt[i: txt.rindex(");")])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sprites")
    ap.add_argument("out")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--clip", default="sail")
    ap.add_argument("--dirs", default="0,1,3,5")
    ap.add_argument("--team", default="blue")
    a = ap.parse_args()
    sp = Path(a.sprites)
    dirs = [int(x) for x in a.dirs.split(",")]
    rows = []
    for key in KEYS:
        mp = sp / f"manifest_{key}.js"
        if not mp.exists():
            continue
        m = load_manifest(mp)
        head = m[key]
        clip = a.clip if a.clip in head["clips"] else head["clips"][0]
        k = head["hull_tiles"] * 64 * 0.7071 / head["fp_w"] * a.scale
        ims = []
        for d in dirs:
            e = m[f"{key}_{a.team}_{clip}_d{d}"]
            fr = m[e["files"][0].replace(".png", "")]
            im = Image.open(sp / fr["file"]).convert("RGBA")
            ims.append((im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS), fr, k))
        rows.append((key, head, clip, ims))
    if not rows:
        raise SystemExit("no ship manifests found")
    cw = max(im.width for _, _, _, ims in rows for im, _, _ in ims) + 12
    rh = [max(im.height for im, _, _ in ims) + 26 for _, _, _, ims in rows]
    sheet = Image.new("RGB", (cw * len(dirs) + 150, sum(rh)), (46, 96, 130))
    dr = ImageDraw.Draw(sheet)
    y = 0
    for (key, head, clip, ims), h in zip(rows, rh):
        dr.text((8, y + 8), f"{key}", fill=(255, 255, 255))
        dr.text((8, y + 22), f"hull {head['hull_tiles']} tiles", fill=(220, 230, 240))
        dr.text((8, y + 36), f"clip {clip}", fill=(220, 230, 240))
        for c, (im, fr, k) in enumerate(ims):
            sheet.paste(im, (150 + c * cw + 6, y + 18), im)
        y += h
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(a.out)
    print("wrote", a.out, sheet.size, [r[0] for r in rows])


if __name__ == "__main__":
    main()
