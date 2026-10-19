#!/usr/bin/env python3
"""Text for the Bannockburn short, in the promos' Palatino/gold style (../make_text.py), inside the
Shorts/TikTok safe zone (x 70..900, y 220..1500).
Usage: make_text_bannockburn.py text art/source/heraldry/scottish_banner_golden_hour.png   (Mac: Palatino)
       make_text_bannockburn.py text_es <same still> --lang es   (the Spanish cut: Spanish text, and an end card with
       the site CTA, PLAY FREE IN YOUR BROWSER / medieval-ages.pages.dev / TestFlight, as the Wallace short)
  (the end-card still is the user's art of the game's blue Scotland team, top half kept, fading to black)

  hook_comment.png        the viewer's comment, quoted (frame 0)
  title_place.png         BANNOCKBURN / 1314 (over the castle, on "Bannockburn... thirteen fourteen.")
  sub_<key>.png           burned-in subtitles for the narration (lower middle, block bottom at ~1330)
  note_numbers.png        the "estimates vary" note under the numbers line
  tag_day1/day2/gameplay.png   small tags at the top (y 236)
  end_bg.jpg, end_text.png, end_soon.png   the end card (MEDIEVAL AGES, tagline, FREE ON MOBILE · SOON,
                                           the Victors & Conquerors crest)
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageChops
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from make_text import text_layer, font, REG, ITAL, BOLD, GOLD, GOLD_D, CREAM, CX, W, H

ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
LANG = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "en"
ARGS = [a for i, a in enumerate(sys.argv) if a != "--lang" and (i == 0 or sys.argv[i - 1] != "--lang")]
OUT = ARGS[1]; os.makedirs(OUT, exist_ok=True)
S = lambda n: os.path.join(OUT, n)
MAXW = 800
WHITE = (240, 234, 220)

def width(text, sz, face, tr):
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10))); f = font(sz, face)
    return sum(d.textlength(ch, font=f) for ch in text) + tr * (len(text) - 1)

def sub(key, text, size=68, y=1160):
    """Subtitle: up to two lines; the block's bottom stays at ~1330 whatever the line count."""
    lines = text.split("|")
    while max(width(t, size, BOLD, 1) for t in lines) > MAXW: size -= 2
    lh = int(size * 1.18); y0 = y + (2 - len(lines)) * lh
    text_layer([(t, size, BOLD, WHITE, y0 + i * lh, 1) for i, t in enumerate(lines)], scrim=150).save(S(f"sub_{key}.png"))
    return size

# subtitles: key -> text. A line split at its pause has one key per part (render: SUBS maps line -> keys)
SUBS = {
    "l2": "Edward II marched north|to relieve Stirling Castle.",
    "l3": "His army outnumbered|Bruce's two, maybe|three to one.",
    "l4a": "Day one. Henry de Bohun|saw the Scottish king…", "l4b": "…and charged.",
    "l5a": "Bruce dodged the lance…", "l5b": "…and swung his axe.",
    "l6a": "Day two.", "l6b": "The Scots didn't wait.|Their spearmen attacked.",
    "l7a": "Walls of spears|drove the knights back", "l7b": "onto boggy ground|between the burns.",
    "l8a": "The English broke.", "l8b": "Edward fled the field.",
    "l9a": "The war went on.", "l9b": "In 1328, England|recognised Scotland's|independence.",
    "l10": "So yes…|England could lose|like that.",
    "l11": "Next update:|choose your banner.",
    "l12a": "Blue lion…", "l12b": "…or three lions?",
}
SUBS_ES = {
    "l2": "Eduardo II marchó al norte|para socorrer|el castillo de Stirling.",
    "l3": "Su ejército era dos,|tal vez tres veces más grande|que el de Bruce.",
    "l4a": "Primer día. Henry de Bohun|vio al rey escocés…", "l4b": "…y cargó.",
    "l5a": "Bruce esquivó la lanza…", "l5b": "…y levantó el hacha.",
    "l6a": "Segundo día.", "l6b": "Los escoceses no esperaron.|Sus lanceros atacaron.",
    "l7a": "Muros de lanzas|empujaron a los caballeros", "l7b": "hacia el terreno pantanoso|entre los arroyos.",
    "l8a": "Los ingleses|se desbandaron.", "l8b": "Eduardo huyó|del campo de batalla.",
    "l9a": "La guerra siguió.", "l9b": "En 1328, Inglaterra|reconoció a Escocia|como reino independiente.",
    "l10": "Así que sí…|Inglaterra sí podía|perder así.",
    "l11": "Y en el juego,|ya puedes elegir|tu bandera.",
    "l12a": "¿León azul…", "l12b": "…o tres leones?",
}
if LANG == "es": SUBS = SUBS_ES
for k, t in SUBS.items():
    s = sub(k, t)
    if s < 68: print(f"  {k}: shrunk to {s}")
text_layer([(('Estimates vary: c. 15–25,000 English, 6–8,000 Scots' if LANG == "en" else 'Las cifras varían: c. 15–25.000 ingleses, 6–8.000 escoceses'), 34 if LANG == "en" else 30, REG, CREAM, 1372, 1)], scrim=110).save(S("note_numbers.png"))

# the hook: the comment, quoted
text_layer([
    (('A COMMENT ON OUR LAST SHORT' if LANG == "en" else 'UN COMENTARIO EN NUESTRO SHORT DE AJEDREZ'), 30 if LANG == "en" else 26, REG, CREAM, 610, 6 if LANG == "en" else 3),
    (('“England would never' if LANG == "en" else '“Inglaterra jamás'), 74, ITAL, GOLD, 680, 1),
    (('lose like that.”' if LANG == "en" else 'perdería así.”'), 74, ITAL, GOLD, 770, 1),
], scrim=140).save(S("hook_comment.png"))
# place and year
t = text_layer([("BANNOCKBURN", 92, BOLD, GOLD, 650, 3), ("1314", 92, BOLD, GOLD_D, 770, 24)], scrim=130)
ImageDraw.Draw(t).line([(CX - 120, 760), (CX + 120, 760)], fill=GOLD_D + (200,), width=2)
t.save(S("title_place.png"))

tag = lambda name, text: text_layer([(text, 32, REG, CREAM, 236, 7)], scrim=90).save(S(f"tag_{name}.png"))
tag("day1", ('23 JUNE 1314  ·  DAY ONE' if LANG == "en" else '23 DE JUNIO DE 1314  ·  PRIMER DÍA'))
tag("day2", ('24 JUNE 1314  ·  DAY TWO' if LANG == "en" else '24 DE JUNIO DE 1314  ·  SEGUNDO DÍA'))
tag("gameplay", "GAMEPLAY")

# ---- end card ----
title = text_layer([
    ("MEDIEVAL", 128, BOLD, GOLD, 820, 6),
    ("AGES", 128, BOLD, GOLD_D, 955, 40),
    (('Choose your banner.' if LANG == "en" else 'Elige tu bandera.'), 54, ITAL, CREAM, 1118, 1),
])
ImageDraw.Draw(title).line([(CX - 150, 1100), (CX + 150, 1100)], fill=GOLD_D + (200,), width=2)
title.save(S("end_text.png"))
if LANG == "en":
    soon = text_layer([("FREE ON MOBILE  ·  SOON", 38, REG, GOLD, 1200, 5)])
else:   # the site CTA in the Wallace end-card style (../wallace/make_text_wallace.py), the crest smaller below it
    c1, c2, c3 = "JUEGA GRATIS EN TU NAVEGADOR", "medieval-ages.pages.dev", "Beta para iPhone en TestFlight"
    fit = lambda t, sz, face, tr: next(z for z in range(sz, 10, -2) if width(t, z, face, tr) <= MAXW)
    soon = text_layer([(c1, fit(c1, 40, REG, 5), REG, GOLD, 1198, 5), (c2, fit(c2, 36, BOLD, 1), BOLD, WHITE, 1254, 1),
                       (c3, fit(c3, 34, REG, 2), REG, CREAM, 1306, 2)])
crest = Image.open(os.path.join(ROOT, "art/source/brand/victors_conquerors_banner.png")).convert("RGBA")
cw = 620 if LANG == "en" else 440; CY = 1272 if LANG == "en" else 1352; crest = crest.resize((cw, round(crest.height * cw / crest.width)), Image.LANCZOS)
# key out the crest's own blue-black backdrop by brightness and feather the edges (as the chess short)
r, g, b, _ = crest.split()
key = Image.merge("RGB", (r, g, b)).convert("HSV").split()[2].point(lambda v: max(0, min(255, int((v - 24) * 2.4))))
m = Image.new("L", crest.size, 0); ImageDraw.Draw(m).rounded_rectangle([18, 10, crest.width - 18, crest.height - 10], 40, fill=255)
crest.putalpha(ImageChops.multiply(key, m.filter(ImageFilter.GaussianBlur(14))))
soon.alpha_composite(crest, (CX - cw // 2, CY))
soon.save(S("end_soon.png"))
print("crest bottom at", CY + crest.height)

if len(ARGS) > 2:   # background: a still, cover-scaled, its top half kept and fading to black under the type
    st = Image.open(ARGS[2]).convert("RGB")
    s = max(W / st.width, H / st.height); st = st.resize((round(st.width * s), round(st.height * s)), Image.LANCZOS)
    st = st.crop(((st.width - W) // 2, 0, (st.width - W) // 2 + W, H))
    st = ImageEnhance.Brightness(st).enhance(0.75)
    grad = Image.new("L", (W, H), 0); gd = ImageDraw.Draw(grad)
    for y in range(H):
        gd.line([(0, y), (W, y)], fill=int(255 * max(0.0, min(1.0, (y - 480) / 380))))
    Image.composite(Image.new("RGB", (W, H), (9, 8, 6)), st, grad).save(S("end_bg.jpg"), quality=92)
print("ok")
