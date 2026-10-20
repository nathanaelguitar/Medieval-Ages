#!/usr/bin/env python3
"""Text for the springald Short, ES (the master: the Spanish Shorts lead) or EN (the adaptation), in the batch-2 caption style (../make_text_b2.py: gold Palatino bold over a soft
scrim, a small cream tag line at the top) inside the Shorts/Reels/TikTok safe zone (x 70..900, y 220..1500).
Usage: make_text_spr.py en|es OUTDIR     (Mac: Palatino)

  cap_<key>.png    the captions (two lines at most; long lines shrink until they fit 800 px)
  tag_<key>.png    the tag line at the top (y 236): GAMEPLAY, the history beats' place and century, the time-lapse
  title_text.png, title_soon.png   the end card over ../text/title_bg.jpg (the v2 layout: title, tagline, the site)

History (kept to what is safe to say): Greek engineers built the first torsion bolt-throwers (4th century BC); Rome fielded
them as the scorpio across the empire; the springald, a 13th-14th century bolt engine, carried the idea on. No "invented",
no claim that field armies used it as a standard anti-archer weapon. Spanish: Colombian (rolo), usted; "springald" is kept
as the unit's name (never "espingarda", which in Spanish is an early firearm).
"""
import os, sys
from PIL import ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import make_text as mt
from make_text import text_layer, font, REG, ITAL, BOLD, GOLD, GOLD_D, CREAM, CX

LANG = sys.argv[1]; assert LANG in ("en", "es")
OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
MAXW = 800

T = {
 # English: the adaptation of the Spanish cut below (same beats, same lengths)
 "en": dict(
    caps={"hook": "20 springalds|vs. 30 crossbowmen",
          "greek": "Greek engineers|built the first ones",
          "rome": "Rome fielded them|as the scorpion",
          "med": "The Middle Ages|brought it back",
          "fear": "Archers learned|to fear it",
          "tc": "Then the|Town Center",
          "fall": "Down it goes."},
    tags={"gameplay": "GAMEPLAY  ·  SCOTLAND VS FRANCEIS", "greek": "GREECE  ·  4TH CENTURY BC", "rome": "ROME  ·  THE SCORPIO",
          "med": "13TH–14TH CENTURY  ·  THE SPRINGALD", "lapse": "GAMEPLAY  ·  TIME-LAPSE"},
    tagline=("Build a village. Raise an army.", "Hold the realm."),
    cta=("PLAY FREE IN YOUR BROWSER", "medieval-ages.pages.dev", "iPhone beta on TestFlight")),
 "es": dict(
    caps={"hook": "20 springalds|contra 30 ballesteros",
          "greek": "Ingenieros griegos|armaron los primeros",
          "rome": "Roma los hizo suyos:|el escorpión",
          "med": "En la Edad Media|volvió a la carga",
          "fear": "Los arqueros|le cogieron miedo",
          "tc": "Ahora sí:|el Centro Urbano",
          "fall": "¡Y se vino abajo!"},
    tags={"gameplay": "GAMEPLAY  ·  ESCOCIA VS. FRANCEIS", "greek": "GRECIA  ·  SIGLO IV A. C.", "rome": "ROMA  ·  EL SCORPIO",
          "med": "SIGLOS XIII–XIV  ·  EL SPRINGALD", "lapse": "GAMEPLAY  ·  CÁMARA RÁPIDA"},
    tagline=("Construya una aldea. Levante un ejército.", "Defienda el reino."),
    cta=("JUEGUE GRATIS EN SU NAVEGADOR", "medieval-ages.pages.dev", "Beta para iPhone en TestFlight")),
}[LANG]


def width(text, sz, face, tr):
    d = ImageDraw.Draw(mt.Image.new("RGBA", (10, 10))); f = font(sz, face)
    return sum(d.textlength(ch, font=f) for ch in text) + tr * (len(text) - 1)


def fit(text, sz, face, tr, maxw=MAXW):
    while width(text, sz, face, tr) > maxw: sz -= 2
    return sz


def cap(key, text, size=86, y=290):
    lines = text.split("|")
    size = min(fit(t, size, BOLD, 2) for t in lines)
    text_layer([(t, size, BOLD, GOLD, y + i * int(size * 1.12), 2) for i, t in enumerate(lines)], scrim=120).save(os.path.join(OUT, f"cap_{key}.png"))
    return size


for k, t in T["caps"].items():
    s = cap(k, t, size=96 if k in ("hook", "fall") else 86)
    print(f"  cap_{k}: {s}px")
for k, t in T["tags"].items():
    text_layer([(t, fit(t, 34, REG, 7, 780), REG, CREAM, 236, 7)], scrim=90).save(os.path.join(OUT, f"tag_{k}.png"))

# end card: ../make_text_b2.py's v2 layout (title lifted 50 px, the call to action under it, all above y 1500)
a, b = T["tagline"]; ts = min(fit(a, 46, ITAL, 1), fit(b, 46, ITAL, 1))
title = text_layer([("MEDIEVAL", 132, BOLD, GOLD, 900, 6), ("AGES", 132, BOLD, GOLD_D, 1040, 40),
                    (a, ts, ITAL, CREAM, 1208, 1), (b, ts, ITAL, CREAM, 1264, 1)])
ImageDraw.Draw(title).line([(CX - 150, 1190), (CX + 150, 1190)], fill=GOLD_D + (200,), width=2)
title.save(os.path.join(OUT, "title_text.png"))
c1, c2, c3 = T["cta"]
text_layer([(c1, fit(c1, 38, REG, 5), REG, GOLD, 1350, 5),
            (c2, fit(c2, 42, BOLD, 1), BOLD, (240, 234, 220), 1400, 1),
            (c3, fit(c3, 32, REG, 2), REG, CREAM, 1452, 2)]).save(os.path.join(OUT, "title_soon.png"))
print("ok", LANG, OUT)
