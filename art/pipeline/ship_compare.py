#!/usr/bin/env python3
"""Side-by-side sheet of two bakes of one ship set (old above, new below) at the game's draw scale: 8 headings x the clips.

    python3 art/pipeline/ship_compare.py OLD_SPRITES NEW_SPRITES longboat /tmp/ow_preview/longboat_v1_vs_v2.png [--scale 1.4] [--frame 0]

Each folder holds the PNGs and either manifest_<key>.js (installed) or manifest_snippet.json (fresh from post_ship.py).
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


def load(sp, key):
    js = sp / f"manifest_{key}.js"
    if js.exists():
        txt = js.read_text()
        i = txt.index("|| {}, ") + len("|| {}, ")
        return json.loads(txt[i:txt.rindex(");")])
    return json.loads((sp / "manifest_snippet.json").read_text())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("key")
    ap.add_argument("out")
    ap.add_argument("--frame", type=int, default=0)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--labels", default="v1,v2")
    ap.add_argument("--dirs", default="", help="only these headings, e.g. 0,1,3")
    ap.add_argument("--clips", default="", help="only these clips, e.g. sail")
    a = ap.parse_args()
    labels = a.labels.split(",")
    sets = []
    for d in (a.old, a.new):
        sp = Path(d)
        sets.append((sp, load(sp, a.key)))
    head = sets[1][1][a.key]
    dirs = [int(x) for x in a.dirs.split(",")] if a.dirs else list(range(head["dirs"]))
    cells = {}
    cw = ch = 0
    for si, (sp, m) in enumerate(sets):
        h = m[a.key]
        k = h["hull_tiles"] * 64 * 0.7071 / h["fp_w"] * a.scale
        for c in (a.clips.split(",") if a.clips else head["clips"]):
            for d in dirs:
                e = m[f"{a.key}_blue_{c}_d{d}"]
                fr = m[e["files"][min(a.frame, e["frames"] - 1)].replace(".png", "")]
                im = Image.open(sp / fr["file"]).convert("RGBA")
                im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
                cells[(si, c, d)] = (im, fr["fp_cx"] * k, fr["fp_cy"] * k)
                cw, ch = max(cw, im.width), max(ch, im.height)
    cw, ch = cw + 12, ch + 12
    clips = a.clips.split(",") if a.clips else head["clips"]
    sheet = Image.new("RGB", (cw * len(dirs), ch * len(clips) * 2), (46, 96, 130))
    dr = ImageDraw.Draw(sheet)
    for r, c in enumerate(clips):
        for si in (0, 1):
            y0 = (r * 2 + si) * ch
            if c == "beached":
                dr.rectangle((0, y0, sheet.width, y0 + ch), fill=(176, 158, 112))
            for n, d in enumerate(dirs):
                im, ax, ay = cells[(si, c, d)]
                sheet.paste(im, (int(n * cw + cw / 2 - ax), int(y0 + ch * 0.6 - ay)), im)
                dr.text((n * cw + 5, y0 + 4), f"{labels[si]} {c} d{d}", fill=(255, 255, 255))
        dr.line((0, (r * 2 + 2) * ch - 1, sheet.width, (r * 2 + 2) * ch - 1), fill=(20, 40, 60), width=2)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(a.out)
    print("wrote", a.out, sheet.size)


if __name__ == "__main__":
    main()
