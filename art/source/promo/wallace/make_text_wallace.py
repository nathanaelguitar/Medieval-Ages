#!/usr/bin/env python3
"""Text for the Wallace short, EN or ES, in the promos' Palatino/gold style (../make_text.py), inside the
Shorts/TikTok safe zone (x 70..900, y 220..1500). Same layout as the Bannockburn short.
Usage: make_text_wallace.py en|es OUTDIR END_BG.png    (Mac: Palatino; END_BG = the w_face keyframe)

  hook.png                 the cry: WALLACE HAS COME! / ¡HA LLEGADO WALLACE! (over the first shot)
  myth_1..3.png            the legend's three inventions, listed one by one and struck through
  sub_<key>.png            burned-in subtitles for the narration (block bottom at ~1330)
  note_menteith.png        small note under the betrayal line (who and where)
  tag_<place>.png          place and date tags at the top (y 236); tag_gameplay.png
  end_bg.jpg, end_text.png, end_cta.png   the end card
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageChops
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from make_text import text_layer, font, REG, ITAL, BOLD, GOLD, GOLD_D, CREAM, CX, W, H

ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
LANG = sys.argv[1]; OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
S = lambda n: os.path.join(OUT, n)
MAXW = 800
WHITE = (240, 234, 220)

T = {
 "en": dict(
    hook=["WALLACE", "HAS COME!"],
    legend="THE LEGEND", myths=["War paint", "The kilt", "The princess"],
    subs={
        "l1": "You know the legend…",
        "l2a": "None of it happened.", "l2b": "Here's what did.",
        "l3a": "1297. Wallace kills the|English sheriff|of Lanark…", "l3b": "…and Scotland rises.",
        "l4a": "At Stirling Bridge,|he and Andrew Moray|wait…", "l4b": "…until the English|vanguard is across.",
        "l5": "Then they attack.",
        "l6a": "Wallace is knighted…", "l6b": "…and named|Guardian of Scotland.",
        "l7a": "Ten months later,|at Falkirk,", "l7b": "Edward I's archers|break his spearmen.",
        "l8a": "He fights on|for seven years…", "l8b": "…until a Scottish knight|hands him|to the English.",
        "l9a": "London, 1305.", "l9b": "Tried for treason,|he says he never swore|loyalty to Edward.",
        "l10": "He's executed|that same day.",
        "l11": "Nine years later,|Robert the Bruce|wins at Bannockburn.",
        "l12": "Coming soon:|lead Wallace|at Stirling Bridge.",
    },
    note_menteith="Sir John de Menteith  ·  Robroyston, near Glasgow",
    tags={"lanark": "LANARK  ·  MAY 1297", "bridge": "STIRLING BRIDGE  ·  11 SEPT 1297", "falkirk": "FALKIRK  ·  22 JULY 1298",
          "capture": "NEAR GLASGOW  ·  1305", "london": "LONDON  ·  23 AUGUST 1305", "bannock": "BANNOCKBURN  ·  1314",
          "gameplay": "GAMEPLAY  ·  STIRLING BRIDGE"},
    tagline=["Campaign coming soon:", "play Stirling Bridge as Wallace."],
    cta=["PLAY FREE IN YOUR BROWSER", "nathanaelguitar.github.io/Medieval-Ages", "iPhone beta on TestFlight"]),
 "es": dict(
    hook=["¡HA LLEGADO", "WALLACE!"],
    legend="LA LEYENDA", myths=["La cara pintada", "La falda escocesa", "La princesa"],
    subs={
        "l1": "Todos conocen|la leyenda…",
        "l2a": "Nada de eso ocurrió.", "l2b": "Esto sí.",
        "l3a": "1297. Wallace mata|al sheriff inglés|de Lanark…", "l3b": "…y Escocia se levanta.",
        "l4a": "En el puente de Stirling,|él y Andrew Moray|esperan…", "l4b": "…a que cruce|la vanguardia inglesa.",
        "l5": "Entonces atacan.",
        "l6a": "Wallace es armado|caballero…", "l6b": "…y nombrado|Guardián de Escocia.",
        "l7a": "Diez meses después,|en Falkirk,", "l7b": "los arqueros|de Eduardo I destrozan|a sus lanceros.",
        "l8a": "Resiste siete años más…", "l8b": "…hasta que un caballero|escocés lo entrega|a los ingleses.",
        "l9a": "Londres, 1305.", "l9b": "Acusado de traición,|responde que nunca juró|lealtad a Eduardo.",
        "l10": "Lo ejecutan|ese mismo día.",
        "l11": "Nueve años después,|Roberto Bruce|vence en Bannockburn.",
        "l12": "Próximamente:|guía a Wallace en|el puente de Stirling.",
    },
    note_menteith="Sir John de Menteith  ·  Robroyston, cerca de Glasgow",
    tags={"lanark": "LANARK  ·  MAYO DE 1297", "bridge": "PUENTE DE STIRLING  ·  11 SEPT. 1297", "falkirk": "FALKIRK  ·  22 JULIO 1298",
          "capture": "CERCA DE GLASGOW  ·  1305", "london": "LONDRES  ·  23 AGOSTO 1305", "bannock": "BANNOCKBURN  ·  1314",
          "gameplay": "GAMEPLAY  ·  STIRLING BRIDGE"},
    tagline=["Próximamente:", "la campaña de Stirling Bridge."],
    cta=["JUEGA GRATIS EN TU NAVEGADOR", "nathanaelguitar.github.io/Medieval-Ages", "Beta para iPhone en TestFlight"]),
}[LANG]


def width(text, sz, face, tr):
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10))); f = font(sz, face)
    return sum(d.textlength(ch, font=f) for ch in text) + tr * (len(text) - 1)


def fit(text, sz, face, tr, maxw=MAXW):
    while width(text, sz, face, tr) > maxw: sz -= 2
    return sz


def sub(key, text, size=68, y=1160):
    lines = text.split("|")
    size = min(fit(t, size, BOLD, 1) for t in lines)
    lh = int(size * 1.18); y0 = y + (2 - len(lines)) * lh     # the block's bottom stays at ~1330
    text_layer([(t, size, BOLD, WHITE, y0 + i * lh, 1) for i, t in enumerate(lines)], scrim=150).save(S(f"sub_{key}.png"))
    return size


for k, t in T["subs"].items():
    s = sub(k, t)
    if s < 68: print(f"  {k}: shrunk to {s}")
sz = fit(T["note_menteith"], 34, REG, 1)
text_layer([(T["note_menteith"], sz, REG, CREAM, 1372, 1)], scrim=110).save(S("note_menteith.png"))

# the hook: the cry, big
h1, h2 = T["hook"]; hs = min(fit(h1, 118, BOLD, 4), fit(h2, 118, BOLD, 4))
text_layer([(h1, hs, BOLD, GOLD, 600, 4), (h2, hs, BOLD, GOLD_D, 600 + int(hs * 1.1), 4)], scrim=140).save(S("hook.png"))

# the myths: "THE LEGEND" and the three inventions, added one by one, each struck through
def myth(n):
    lines = [(T["legend"], 32, REG, CREAM, 720, 8)]
    ys = [800 + i * 104 for i in range(3)]
    for i in range(n): lines.append((T["myths"][i], 78, ITAL, GOLD, ys[i], 1))
    im = text_layer(lines, scrim=140); d = ImageDraw.Draw(im)
    for i in range(n):
        w = width(T["myths"][i], 78, ITAL, 1); y = ys[i] + 50
        d.line([(CX - w / 2 - 18, y), (CX + w / 2 + 18, y - 6)], fill=(196, 52, 38, 235), width=7)
    im.save(S(f"myth_{n}.png"))
for n in (1, 2, 3): myth(n)

for k, t in T["tags"].items():
    text_layer([(t, fit(t, 32, REG, 7, 780), REG, CREAM, 236, 7)], scrim=90).save(S(f"tag_{k}.png"))

# ---- end card ----
a, b = T["tagline"]; ts = min(fit(a, 50, ITAL, 1), fit(b, 50, ITAL, 1))
title = text_layer([
    ("MEDIEVAL", 128, BOLD, GOLD, 760, 6),
    ("AGES", 128, BOLD, GOLD_D, 895, 40),
    (a, ts, ITAL, CREAM, 1058, 1), (b, ts, ITAL, CREAM, 1058 + int(ts * 1.2), 1),
])
ImageDraw.Draw(title).line([(CX - 150, 1040), (CX + 150, 1040)], fill=GOLD_D + (200,), width=2)
title.save(S("end_text.png"))
c1, c2, c3 = T["cta"]
cta = text_layer([(c1, fit(c1, 40, REG, 5), REG, GOLD, 1196, 5),
                  (c2, fit(c2, 36, BOLD, 1), BOLD, WHITE, 1252, 1),
                  (c3, fit(c3, 34, REG, 2), REG, CREAM, 1304, 2)])
crest = Image.open(os.path.join(ROOT, "art/source/brand/victors_conquerors_banner.png")).convert("RGBA")
cw = 440; crest = crest.resize((cw, round(crest.height * cw / crest.width)), Image.LANCZOS)
r, g, bb, _ = crest.split()
key = Image.merge("RGB", (r, g, bb)).convert("HSV").split()[2].point(lambda v: max(0, min(255, int((v - 24) * 2.4))))
m = Image.new("L", crest.size, 0); ImageDraw.Draw(m).rounded_rectangle([14, 8, crest.width - 14, crest.height - 8], 32, fill=255)
crest.putalpha(ImageChops.multiply(key, m.filter(ImageFilter.GaussianBlur(12))))
cta.alpha_composite(crest, (CX - cw // 2, 1352))
cta.save(S("end_cta.png"))
print("crest bottom at", 1352 + crest.height)

st = Image.open(sys.argv[3]).convert("RGB")   # background: the still's top half, fading to black under the type
s = max(W / st.width, H / st.height); st = st.resize((round(st.width * s), round(st.height * s)), Image.LANCZOS)
st = st.crop(((st.width - W) // 2, 0, (st.width - W) // 2 + W, H))
st = ImageEnhance.Brightness(st).enhance(0.75)
grad = Image.new("L", (W, H), 0); gd = ImageDraw.Draw(grad)
for y in range(H):
    gd.line([(0, y), (W, y)], fill=int(255 * max(0.0, min(1.0, (y - 420) / 380))))
Image.composite(Image.new("RGB", (W, H), (9, 8, 6)), st, grad).save(S("end_bg.jpg"), quality=92)
print("ok")
