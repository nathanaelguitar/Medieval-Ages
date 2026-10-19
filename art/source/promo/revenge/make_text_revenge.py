#!/usr/bin/env python3
"""Text for the revenge short, in the promo's Palatino/gold style (art/source/promo/make_text.py).
Usage: make_text_revenge.py OUTDIR [--lang en|es]   (Mac: needs /System/Library/Fonts/Palatino.ttc)
       EN -> ../text/revenge/, ES -> ../text/revenge_es/

  sub_<key>.png   burned-in subtitles for the narration: cream bold on a soft dark pool, lower middle
                  (lines at y ~1150..1330), inside the Shorts/TikTok safe zone (x 70..900, y 220..1500)
                  and clear of the bottom caption block, so the film's faces (upper/middle) stay clean
  tag_*.png       small honest tags on gameplay shots (top, y 236)
  end_bg.jpg, end_text.png, end_soon.png   the end card: the lion banner fading into dark, the title,
                  the tagline, FREE ON MOBILE · SOON, and the Victors & Conquerors banner logo (end_soon: the
                  first cut, EN only)
  end_cta.png     v2 lower block: PLAY FREE IN YOUR BROWSER · medieval-ages.pages.dev · iPhone beta on TestFlight
                  (the site moved, Oct 2026), the logo below it
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import make_text as mt
from make_text import text_layer, font, REG, ITAL, BOLD, GOLD, GOLD_D, CREAM, CX, W, H

ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
LANG = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "en"
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
MAXW = 800
WHITE = (240, 234, 220)

def width(text, sz, face, tr):
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10))); f = font(sz, face)
    return sum(d.textlength(ch, font=f) for ch in text) + tr * (len(text) - 1)

def sub(key, text, size=70, y=1160):
    """Subtitle: up to two lines; the block's bottom stays at ~1330 whatever the line count."""
    lines = text.split("|")
    while max(width(t, size, BOLD, 1) for t in lines) > MAXW: size -= 2
    lh = int(size * 1.18); y0 = y + (2 - len(lines)) * lh
    text_layer([(t, size, BOLD, WHITE, y0 + i * lh, 1) for i, t in enumerate(lines)], scrim=150).save(os.path.join(OUT, f"sub_{key}.png"))
    return size

SUBS = {
 "en": {
    "l1": "I was eight summers old|when they came.",
    "l2a": "Red cloaks.", "l2b": "Three lions|on their banners.",
    "l3": "They burned everything|my father built.",
    "l4a": "I took his banner|from the ashes…",
    "l4b": "…and I swore an oath.",
    "l5a": "Twenty winters I trained.", "l5b": "I built.", "l5c": "I waited.",
    "l6": "Now I ride beneath|my father's lion.",
    "l7a": "And now…", "l7b": "And now…|they burn.",
 },
 "es": {
    "l1": "Tenía ocho veranos|cuando llegaron.",
    "l2a": "Capas rojas.", "l2b": "Tres leones|en sus estandartes.",
    "l3": "Quemaron todo lo que|mi padre construyó.",
    "l4a": "Saqué su estandarte|de entre las cenizas…",
    "l4b": "…y juré venganza.",
    "l5a": "Veinte inviernos entrené.", "l5b": "Construí.", "l5c": "Esperé.",
    "l6": "Ahora cabalgo bajo|el león de mi padre.",
    "l7a": "Y ahora…", "l7b": "Y ahora…|arden ellos.",
 }}[LANG]
TX = {"en": dict(timelapse="GAMEPLAY  ·  6× SPEED", tagline=["Build. Rise.", "Take back what's yours."],
                 cta=["PLAY FREE IN YOUR BROWSER", "medieval-ages.pages.dev", "iPhone beta on TestFlight"]),
      "es": dict(timelapse="GAMEPLAY  ·  6× MÁS RÁPIDO", tagline=["Construye. Levántate.", "Recupera lo que es tuyo."],
                 cta=["JUEGA GRATIS EN TU NAVEGADOR", "medieval-ages.pages.dev", "Beta para iPhone en TestFlight"])}[LANG]
def fit(text, sz, face, tr, maxw=MAXW):
    while width(text, sz, face, tr) > maxw: sz -= 2
    return sz
for k, t in SUBS.items():
    s = sub(k, t)
    if s < 70: print(f"  {k}: shrunk to {s}")

text_layer([("GAMEPLAY", 34, REG, CREAM, 236, 9)], scrim=90).save(os.path.join(OUT, "tag_gameplay.png"))
text_layer([(TX["timelapse"], 34, REG, CREAM, 236, 7)], scrim=90).save(os.path.join(OUT, "tag_timelapse.png"))

# ---- end card -------------------------------------------------------------------------------
# background: the blue lion banner (the hero's, from the keyframe set) large at the top, fading to dark
bg = Image.new("RGB", (W, H), (8, 9, 12))
ban_p = os.path.join(ROOT, "art/out/promo/revenge/keyframes/ref_banner_blue.png")
if os.path.exists(ban_p):
    ban = Image.open(ban_p).convert("RGB")
    s = W / ban.width; ban = ban.resize((W, int(ban.height * s)), Image.LANCZOS)
    ban = ImageEnhance.Brightness(ban).enhance(0.62); ban = ImageEnhance.Color(ban).enhance(0.9)
    bg.paste(ban, (0, -120))
    grad = Image.new("L", (W, H), 0); gd = ImageDraw.Draw(grad)
    for yy in range(H):
        t = (yy - 520) / 520.0   # banner fully visible to ~y 520, dark by ~y 1040
        gd.line([(0, yy), (W, yy)], fill=int(255 * max(0.0, min(1.0, t))))
    bg = Image.composite(Image.new("RGB", (W, H), (8, 9, 12)), bg, grad)
    vig = Image.new("L", (W, H), 0); ImageDraw.Draw(vig).rectangle([0, 0, W, 160], fill=170)
    bg = Image.composite(Image.new("RGB", (W, H), (8, 9, 12)), bg, vig.filter(ImageFilter.GaussianBlur(80)))
bg.save(os.path.join(OUT, "end_bg.jpg"), quality=92)

title = text_layer([
    ("MEDIEVAL", 132, BOLD, GOLD, 800, 6),
    ("AGES", 132, BOLD, GOLD_D, 940, 40),
    (TX["tagline"][0], 50, ITAL, CREAM, 1108, 1),
    (TX["tagline"][1], 50, ITAL, CREAM, 1166, 1),
])
ImageDraw.Draw(title).line([(CX - 150, 1090), (CX + 150, 1090)], fill=GOLD_D + (200,), width=2)
title.save(os.path.join(OUT, "end_text.png"))

logo0 = Image.open(os.path.join(ROOT, "art/source/brand/victors_conquerors_banner.png")).convert("RGBA")
def keyed_logo(lw):
    """The logo sits on its own near-black navy field: key that out by luminance so only the gold, steel and
    blue of the crest and lettering land on the card (a soft ramp keeps the anti-aliased edges)."""
    logo = logo0.resize((lw, int(logo0.height * lw / logo0.width)), Image.LANCZOS)
    lum = logo.convert("L").point(lambda v: max(0, min(255, (v - 34) * 5)))
    logo.putalpha(lum.filter(ImageFilter.GaussianBlur(0.6)))
    return logo
if LANG == "en":   # the first cut's line, kept so the original render stays reproducible
    soon = text_layer([("FREE ON MOBILE  ·  SOON", 40, REG, GOLD, 1248, 5)])
    logo = keyed_logo(480); soon.alpha_composite(logo, (CX - 480 // 2, 1318))
    soon.save(os.path.join(OUT, "end_soon.png"))
# v2: the call to action with the site's new address; three lines where the one was, the logo a little smaller
c1, c2, c3 = TX["cta"]
cta = text_layer([(c1, fit(c1, 38, REG, 5), REG, GOLD, 1236, 5),
                  (c2, fit(c2, 36, BOLD, 1), BOLD, WHITE, 1288, 1),
                  (c3, fit(c3, 32, REG, 2), REG, CREAM, 1338, 2)])
lw = 390; logo = keyed_logo(lw); cta.alpha_composite(logo, (CX - lw // 2, 1366))
cta.save(os.path.join(OUT, "end_cta.png"))
print("ok", len(SUBS), "subtitles; logo", logo.size, "-> bottom at", 1366 + logo.height)
