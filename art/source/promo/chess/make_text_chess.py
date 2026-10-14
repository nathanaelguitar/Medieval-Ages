#!/usr/bin/env python3
"""Text overlays for the chess short, in the promos' gold Palatino (../make_text.py) and inside the
TikTok/Shorts safe zone (x 70..900, y 220..1500).
Usage: make_text_chess.py OUTDIR [ENDCARD_STILL]
  -> cap_hook.png, sub_your_move.png, sub_checkmate.png, tag_gameplay.png,
     title_bg.jpg (from ENDCARD_STILL: the toppled king, darkened), title_text.png, title_soon.png
The end card stacks MEDIEVAL AGES, the tagline, FREE ON MOBILE · SOON and the studio crest
(art/source/brand/victors_conquerors_banner.png) above y 1500."""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from make_text import text_layer, font, REG, ITAL, BOLD, GOLD, GOLD_D, CREAM, CX, W, H

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
S = lambda n: os.path.join(OUT, n)

# opening hook, on frame 0 over the hall
text_layer([("Two kings.", 92, BOLD, GOLD, 300, 2), ("One board.", 92, BOLD, GOLD, 403, 2)], scrim=120).save(S("cap_hook.png"))
# burned-in subtitles for the two spoken lines (lower third, still above the caption block)
for key, line in (("your_move", "“Your move.”"), ("checkmate", "“Checkmate.”")):
    text_layer([(line, 80, ITAL, CREAM, 1320, 1)], scrim=130).save(S(f"sub_{key}.png"))
text_layer([("GAMEPLAY", 34, REG, CREAM, 236, 9)], scrim=90).save(S("tag_gameplay.png"))

# end card
title = text_layer([
    ("MEDIEVAL", 128, BOLD, GOLD, 820, 6),
    ("AGES", 128, BOLD, GOLD_D, 955, 40),
    ("Every move is a war.", 54, ITAL, CREAM, 1118, 1),
])
ImageDraw.Draw(title).line([(CX - 150, 1100), (CX + 150, 1100)], fill=GOLD_D + (200,), width=2)
title.save(S("title_text.png"))
soon = text_layer([("FREE ON MOBILE  ·  SOON", 38, REG, GOLD, 1200, 5)])
crest = Image.open(os.path.join(ROOT, "art/source/brand/victors_conquerors_banner.png")).convert("RGBA")
cw = 620; crest = crest.resize((cw, round(crest.height * cw / crest.width)), Image.LANCZOS)
# key out the crest's own blue-black backdrop (~(8,15,21)) by brightness and feather the edges, so it
# reads as a mark on the card, not a rectangle
r, g, b, _ = crest.split()
key = Image.merge("RGB", (r, g, b)).convert("HSV").split()[2].point(lambda v: max(0, min(255, int((v - 24) * 2.4))))
m = Image.new("L", crest.size, 0); ImageDraw.Draw(m).rounded_rectangle([18, 10, crest.width - 18, crest.height - 10], 40, fill=255)
from PIL import ImageChops
crest.putalpha(ImageChops.multiply(key, m.filter(ImageFilter.GaussianBlur(14))))
soon.alpha_composite(crest, (CX - cw // 2, 1272))
soon.save(S("title_soon.png"))

if len(sys.argv) > 2:   # background: the toppled king in candlelight, fading to black under the type
    st = Image.open(sys.argv[2]).convert("RGB")
    # cover-scaled and cropped low (the bottom runs into black), so the fallen king sits in the top half above the type
    s = 1.0 * max(W / st.width, H / st.height); st = st.resize((round(st.width * s), round(st.height * s)), Image.LANCZOS)
    y0 = int(st.height * 0.27); st = st.crop(((st.width - W) // 2, y0, (st.width - W) // 2 + W, y0 + H))
    st = ImageEnhance.Brightness(st).enhance(0.8)
    grad = Image.new("L", (W, H), 0); gd = ImageDraw.Draw(grad)
    for y in range(H):
        gd.line([(0, y), (W, y)], fill=int(255 * max(0.0, min(1.0, (y - 520) / 380))))
    dark = Image.new("RGB", (W, H), (9, 8, 6))
    Image.composite(dark, st, grad).save(S("title_bg.jpg"), quality=92)
print("ok")
