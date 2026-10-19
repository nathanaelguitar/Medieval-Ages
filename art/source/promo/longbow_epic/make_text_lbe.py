#!/usr/bin/env python3
"""Text for the longbow Short, EN or ES (a copy of ../hyw/make_text_hyw.py with this Short's words), in the promos' Palatino/gold style (../make_text.py), inside the
Shorts/TikTok safe zone (x 70..900, y 220..1500). Same layout as the Wallace short (../wallace/make_text_wallace.py).
Usage: make_text_lbe.py en|es OUTDIR END_BG.png    (Mac: Palatino; END_BG = the a_legend keyframe)

  hook_1.png, hook_2.png   the hook: THEY WERE NOT KNIGHTS. / THEY WERE ARCHERS. (line 2 added)
  place_<battle>.png       big place + year titles for the three English victories (crecy, poitiers, agincourt)
  sub_<key>.png            burned-in subtitles for the narration (block bottom at ~1330)
  tag_<key>.png            date tags at the top (y 236); tag_gameplay.png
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
    hook=["THEY WERE", "NOT KNIGHTS.", "THEY WERE", "ARCHERS."],
    places={"crecy": ("CRÉCY", "1346"), "poitiers": ("POITIERS", "1356"), "agincourt": ("AGINCOURT", "1415")},
    subs={
        "l2a": "They out-shot the|Genoese crossbowmen…", "l2b": "…three arrows|to every bolt.",
        "l3": "Then charge after charge|of French knights|broke under the arrows.",
        "l4b": "The King of France|himself was taken.",
        "l6": "Mud. Sharpened stakes.|7,000 longbowmen.",
        "l7a": "The French sank|to their knees…", "l7b": "…into a storm|of arrows.",
        "l8a": "6,000 of them fell.", "l8b": "The longbow|became a legend.",
        "l9": "In Medieval Ages,|England's longbowmen|still hold the line.",
    },
    tags={"crecy": "26 AUGUST 1346", "poitiers": "19 SEPTEMBER 1356", "agincourt": "25 OCTOBER 1415",
          "gameplay": "GAMEPLAY  ·  ENGLAND VS FRANCEIS"},
    tagline=["Can your knights", "break the line?"],
    cta=["PLAY FREE IN YOUR BROWSER", "medieval-ages.pages.dev", "iPhone beta on TestFlight"]),
 "es": dict(
    hook=["NO ERAN", "CABALLEROS.", "ERAN", "ARQUEROS."],
    places={"crecy": ("CRÉCY", "1346"), "poitiers": ("POITIERS", "1356"), "agincourt": ("AZINCOURT", "1415")},
    subs={
        "l2a": "Disparaban tres veces|más rápido que los|ballesteros genoveses…", "l2b": "…y los hicieron huir.",
        "l3": "Y carga tras carga,|los caballeros franceses|se estrellaron|contra las flechas.",
        "l4b": "Hasta el rey de Francia|cayó prisionero.",
        "l6": "Barro. Estacas afiladas.|7000 arqueros.",
        "l7a": "Los franceses|se hundieron|hasta las rodillas…", "l7b": "…bajo una tormenta|de flechas.",
        "l8a": "Cayeron unos 6000.", "l8b": "El arco largo|se volvió leyenda.",
        "l9": "En nuestro juego,|los arqueros ingleses|siguen defendiendo|la línea.",
    },
    tags={"crecy": "26 DE AGOSTO DE 1346", "poitiers": "19 DE SEPTIEMBRE DE 1356", "agincourt": "25 DE OCTUBRE DE 1415",
          "gameplay": "GAMEPLAY  ·  INGLATERRA VS. FRANCEIS"},
    tagline=["¿Podrán sus caballeros", "romper la línea?"],
    cta=["JUEGUE GRATIS EN SU NAVEGADOR", "medieval-ages.pages.dev", "Beta para iPhone en TestFlight"]),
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

# the hook: line 1 alone, then lines 1+2 (the answer lands on the second)
h = T["hook"]; hs = min(fit(x, 104, BOLD, 3) for x in h)
y1 = 470; lh = int(hs * 1.12)
L1 = [(h[0], hs, BOLD, GOLD, y1, 3), (h[1], hs, BOLD, GOLD, y1 + lh, 3)]
L2 = [(h[2], hs, BOLD, GOLD_D, y1 + 2 * lh + 40, 3), (h[3], hs, BOLD, GOLD_D, y1 + 3 * lh + 40, 3)]
text_layer(L1, scrim=140).save(S("hook_1.png"))
text_layer(L1 + L2, scrim=140).save(S("hook_2.png"))

# the three battles: place + year, big
for k, (pl, yr) in T["places"].items():
    t = text_layer([(pl, fit(pl, 96, BOLD, 3), BOLD, GOLD, 600, 3), (yr, 96, BOLD, GOLD_D, 720, 24)], scrim=130)
    ImageDraw.Draw(t).line([(CX - 120, 712), (CX + 120, 712)], fill=GOLD_D + (200,), width=2)
    t.save(S(f"place_{k}.png"))

for k, t in T["tags"].items():
    text_layer([(t, fit(t, 32, REG, 7, 780), REG, CREAM, 236, 7)], scrim=90).save(S(f"tag_{k}.png"))

# ---- end card (the Wallace layout) ----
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
