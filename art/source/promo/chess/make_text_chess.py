#!/usr/bin/env python3
"""Text overlays for the chess short, in the promos' gold Palatino (../make_text.py) and inside the
TikTok/Shorts safe zone (x 70..900, y 220..1500).
Usage: make_text_chess.py OUTDIR [ENDCARD_STILL] [--lang en|es]     (EN -> text/, ES -> text_es/)
  -> cap_hook.png, sub_your_move.png, sub_checkmate.png, tag_gameplay.png,
     title_bg.jpg (from ENDCARD_STILL: the toppled king, darkened), title_text.png,
     title_soon.png (the first cut's FREE ON MOBILE · SOON + crest; EN only, kept for the record),
     title_cta.png (v2: PLAY FREE IN YOUR BROWSER · medieval-ages.pages.dev · iPhone beta on TestFlight + crest)
The end card stacks MEDIEVAL AGES, the tagline, the call to action and the studio crest
(art/source/brand/victors_conquerors_banner.png) above y 1500 (Wallace's end_cta layout)."""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from make_text import text_layer, font, REG, ITAL, BOLD, GOLD, GOLD_D, CREAM, CX, W, H

LANG = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "en"
ARGS = [a for i, a in enumerate(sys.argv) if a != "--lang" and (i == 0 or sys.argv[i - 1] != "--lang")]
OUT = ARGS[1]; os.makedirs(OUT, exist_ok=True)
T = {"en": dict(hook=["Two kings.", "One board."], your_move="“Your move.”", checkmate="“Checkmate.”",
                tagline="Every move is a war.",
                cta=["PLAY FREE IN YOUR BROWSER", "medieval-ages.pages.dev", "iPhone beta on TestFlight"]),
     "es": dict(hook=["Dos reyes.", "Un tablero."], your_move="“Es tu turno.”", checkmate="“Jaque mate.”",
                tagline="Cada jugada es una guerra.",
                cta=["JUEGA GRATIS EN TU NAVEGADOR", "medieval-ages.pages.dev", "Beta para iPhone en TestFlight"])}[LANG]
WHITE = (240, 234, 220)
def width(text, sz, face, tr):
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10))); f = font(sz, face)
    return sum(d.textlength(ch, font=f) for ch in text) + tr * (len(text) - 1)
def fit(text, sz, face, tr, maxw=800):
    while width(text, sz, face, tr) > maxw: sz -= 2
    return sz
ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
S = lambda n: os.path.join(OUT, n)

# opening hook, on frame 0 over the hall
text_layer([(T["hook"][0], 92, BOLD, GOLD, 300, 2), (T["hook"][1], 92, BOLD, GOLD, 403, 2)], scrim=120).save(S("cap_hook.png"))
# burned-in subtitles for the two spoken lines (lower third, still above the caption block)
for key, line in (("your_move", T["your_move"]), ("checkmate", T["checkmate"])):
    text_layer([(line, 80, ITAL, CREAM, 1320, 1)], scrim=130).save(S(f"sub_{key}.png"))
text_layer([("GAMEPLAY", 34, REG, CREAM, 236, 9)], scrim=90).save(S("tag_gameplay.png"))

# end card
title = text_layer([
    ("MEDIEVAL", 128, BOLD, GOLD, 820, 6),
    ("AGES", 128, BOLD, GOLD_D, 955, 40),
    (T["tagline"], fit(T["tagline"], 54, ITAL, 1), ITAL, CREAM, 1118, 1),
])
ImageDraw.Draw(title).line([(CX - 150, 1100), (CX + 150, 1100)], fill=GOLD_D + (200,), width=2)
title.save(S("title_text.png"))
crest0 = Image.open(os.path.join(ROOT, "art/source/brand/victors_conquerors_banner.png")).convert("RGBA")
from PIL import ImageChops
def keyed_crest(cw, blur=14):
    """The crest, its own blue-black backdrop (~(8,15,21)) keyed out by brightness and the edges feathered, so it
    reads as a mark on the card, not a rectangle."""
    crest = crest0.resize((cw, round(crest0.height * cw / crest0.width)), Image.LANCZOS)
    r, g, b, _ = crest.split()
    key = Image.merge("RGB", (r, g, b)).convert("HSV").split()[2].point(lambda v: max(0, min(255, int((v - 24) * 2.4))))
    m = Image.new("L", crest.size, 0); ImageDraw.Draw(m).rounded_rectangle([18, 10, crest.width - 18, crest.height - 10], 40, fill=255)
    crest.putalpha(ImageChops.multiply(key, m.filter(ImageFilter.GaussianBlur(blur))))
    return crest
if LANG == "en":   # the first cut's line, kept so the original renders stay reproducible
    soon = text_layer([("FREE ON MOBILE  ·  SOON", 38, REG, GOLD, 1200, 5)])
    soon.alpha_composite(keyed_crest(620), (CX - 620 // 2, 1272))
    soon.save(S("title_soon.png"))
# v2 call to action (the site moved to medieval-ages.pages.dev), Wallace's end_cta layout
c1, c2, c3 = T["cta"]
cta = text_layer([(c1, fit(c1, 40, REG, 5), REG, GOLD, 1196, 5),
                  (c2, fit(c2, 36, BOLD, 1), BOLD, WHITE, 1252, 1),
                  (c3, fit(c3, 34, REG, 2), REG, CREAM, 1304, 2)])
crest = keyed_crest(440, 12); cta.alpha_composite(crest, (CX - 440 // 2, 1352))
cta.save(S("title_cta.png")); print("crest bottom at", 1352 + crest.height)

if len(ARGS) > 2:   # background: the toppled king in candlelight, fading to black under the type
    st = Image.open(ARGS[2]).convert("RGB")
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
