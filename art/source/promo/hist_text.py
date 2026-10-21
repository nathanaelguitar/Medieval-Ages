#!/usr/bin/env python3
"""Shared text renderer for the history Shorts (wallace2, hyw_deep, elcid): the longbow Short's layout
(../longbow_epic/make_text_lbe.py: Palatino/gold, inside the Shorts safe zone x 70..900, y 220..1500), driven by a
spec dict so each Short only lists its words. Mac only (Palatino).
render(spec, OUTDIR, END_BG) writes:
  hook_1.png, hook_2.png      the hook, line pair 1 then 1+2
  place_<k>.png               big place + year titles
  sub_<k>.png                 burned-in narration subtitles ("|" = line break; block bottom at ~1330)
  tag_<k>.png                 small date tags at the top (y 236)
  end_bg.jpg, end_text.png, end_cta.png   the end card (MEDIEVAL AGES, tagline, CTA, the Victors & Conquerors crest)
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageChops
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from make_text import text_layer, font, REG, ITAL, BOLD, GOLD, GOLD_D, CREAM, CX, W, H
ROOT = os.path.abspath(os.path.join(HERE, "../../.."))
MAXW = 800
WHITE = (240, 234, 220)


def width(text, sz, face, tr):
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10))); f = font(sz, face)
    return sum(d.textlength(ch, font=f) for ch in text) + tr * (len(text) - 1)


def fit(text, sz, face, tr, maxw=MAXW):
    while width(text, sz, face, tr) > maxw: sz -= 2
    return sz


def render(T, OUT, end_bg):
    os.makedirs(OUT, exist_ok=True); S = lambda n: os.path.join(OUT, n)
    for key, text in T["subs"].items():
        lines = text.split("|"); size = min(fit(t, 68, BOLD, 1) for t in lines)
        lh = int(size * 1.18); y0 = 1160 + (2 - len(lines)) * lh
        text_layer([(t, size, BOLD, WHITE, y0 + i * lh, 1) for i, t in enumerate(lines)], scrim=150).save(S(f"sub_{key}.png"))
        if size < 68: print(f"  {key}: shrunk to {size}")
    h = T["hook"]; hs = min(fit(x, 104, BOLD, 3) for x in h)
    y1 = 470; lh = int(hs * 1.12)
    L1 = [(h[0], hs, BOLD, GOLD, y1, 3), (h[1], hs, BOLD, GOLD, y1 + lh, 3)]
    L2 = [(h[2], hs, BOLD, GOLD_D, y1 + 2 * lh + 40, 3), (h[3], hs, BOLD, GOLD_D, y1 + 3 * lh + 40, 3)]
    text_layer(L1, scrim=140).save(S("hook_1.png")); text_layer(L1 + L2, scrim=140).save(S("hook_2.png"))
    for k, (pl, yr) in T["places"].items():
        rows = pl.split("|"); ps = min(fit(r, 96, BOLD, 3) for r in rows); y = 600 - (len(rows) - 1) * int(ps * 1.1)
        L = [(r, ps, BOLD, GOLD, y + i * int(ps * 1.1), 3) for i, r in enumerate(rows)] + [(yr, 96, BOLD, GOLD_D, 720, 24)]
        t = text_layer(L, scrim=130); ImageDraw.Draw(t).line([(CX - 120, 712), (CX + 120, 712)], fill=GOLD_D + (200,), width=2)
        t.save(S(f"place_{k}.png"))
    for k, t in T["tags"].items():
        text_layer([(t, fit(t, 32, REG, 7, 780), REG, CREAM, 236, 7)], scrim=90).save(S(f"tag_{k}.png"))
    a, b = T["tagline"]; ts = min(fit(a, 50, ITAL, 1), fit(b, 50, ITAL, 1))
    title = text_layer([("MEDIEVAL", 128, BOLD, GOLD, 760, 6), ("AGES", 128, BOLD, GOLD_D, 895, 40),
                        (a, ts, ITAL, CREAM, 1058, 1), (b, ts, ITAL, CREAM, 1058 + int(ts * 1.2), 1)])
    ImageDraw.Draw(title).line([(CX - 150, 1040), (CX + 150, 1040)], fill=GOLD_D + (200,), width=2)
    title.save(S("end_text.png"))
    c1, c2, c3 = T["cta"]
    cta = text_layer([(c1, fit(c1, 40, REG, 5), REG, GOLD, 1196, 5), (c2, fit(c2, 36, BOLD, 1), BOLD, WHITE, 1252, 1),
                      (c3, fit(c3, 34, REG, 2), REG, CREAM, 1304, 2)])
    crest = Image.open(os.path.join(ROOT, "art/source/brand/victors_conquerors_banner.png")).convert("RGBA")
    cw = 440; crest = crest.resize((cw, round(crest.height * cw / crest.width)), Image.LANCZOS)
    r, g, bb, _ = crest.split()
    key = Image.merge("RGB", (r, g, bb)).convert("HSV").split()[2].point(lambda v: max(0, min(255, int((v - 24) * 2.4))))
    m = Image.new("L", crest.size, 0); ImageDraw.Draw(m).rounded_rectangle([14, 8, crest.width - 14, crest.height - 8], 32, fill=255)
    crest.putalpha(ImageChops.multiply(key, m.filter(ImageFilter.GaussianBlur(12))))
    cta.alpha_composite(crest, (CX - cw // 2, 1352)); cta.save(S("end_cta.png"))
    st = Image.open(end_bg).convert("RGB")
    s = max(W / st.width, H / st.height); st = st.resize((round(st.width * s), round(st.height * s)), Image.LANCZOS)
    st = st.crop(((st.width - W) // 2, 0, (st.width - W) // 2 + W, H)); st = ImageEnhance.Brightness(st).enhance(0.75)
    grad = Image.new("L", (W, H), 0); gd = ImageDraw.Draw(grad)
    for y in range(H): gd.line([(0, y), (W, y)], fill=int(255 * max(0.0, min(1.0, (y - 420) / 380))))
    Image.composite(Image.new("RGB", (W, H), (9, 8, 6)), st, grad).save(S("end_bg.jpg"), quality=92)
    print("text ->", OUT)

CTA = {"en": ["PLAY FREE IN YOUR BROWSER", "medieval-ages.pages.dev", "Mobile beta open now"],
       "es": ["JUEGUE GRATIS EN SU NAVEGADOR", "medieval-ages.pages.dev", "Beta para celular abierta"]}
