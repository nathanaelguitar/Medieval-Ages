#!/usr/bin/env python3
"""Text for the Bannockburn short, in the promos' Palatino/gold style (../make_text.py), inside the
Shorts/TikTok safe zone (x 70..900, y 220..1500).
Usage: make_text_bannockburn.py text art/source/heraldry/scottish_banner_golden_hour.png   (Mac: Palatino)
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
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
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
for k, t in SUBS.items():
    s = sub(k, t)
    if s < 68: print(f"  {k}: shrunk to {s}")
text_layer([("Estimates vary: c. 15–25,000 English, 6–8,000 Scots", 34, REG, CREAM, 1372, 1)], scrim=110).save(S("note_numbers.png"))

# the hook: the comment, quoted
text_layer([
    ("A COMMENT ON OUR LAST SHORT", 30, REG, CREAM, 610, 6),
    ("“England would never", 74, ITAL, GOLD, 680, 1),
    ("lose like that.”", 74, ITAL, GOLD, 770, 1),
], scrim=140).save(S("hook_comment.png"))
# place and year
t = text_layer([("BANNOCKBURN", 92, BOLD, GOLD, 650, 3), ("1314", 92, BOLD, GOLD_D, 770, 24)], scrim=130)
ImageDraw.Draw(t).line([(CX - 120, 760), (CX + 120, 760)], fill=GOLD_D + (200,), width=2)
t.save(S("title_place.png"))

tag = lambda name, text: text_layer([(text, 32, REG, CREAM, 236, 7)], scrim=90).save(S(f"tag_{name}.png"))
tag("day1", "23 JUNE 1314  ·  DAY ONE")
tag("day2", "24 JUNE 1314  ·  DAY TWO")
tag("gameplay", "GAMEPLAY")

# ---- end card ----
title = text_layer([
    ("MEDIEVAL", 128, BOLD, GOLD, 820, 6),
    ("AGES", 128, BOLD, GOLD_D, 955, 40),
    ("Choose your banner.", 54, ITAL, CREAM, 1118, 1),
])
ImageDraw.Draw(title).line([(CX - 150, 1100), (CX + 150, 1100)], fill=GOLD_D + (200,), width=2)
title.save(S("end_text.png"))
soon = text_layer([("FREE ON MOBILE  ·  SOON", 38, REG, GOLD, 1200, 5)])
crest = Image.open(os.path.join(ROOT, "art/source/brand/victors_conquerors_banner.png")).convert("RGBA")
cw = 620; crest = crest.resize((cw, round(crest.height * cw / crest.width)), Image.LANCZOS)
# key out the crest's own blue-black backdrop by brightness and feather the edges (as the chess short)
r, g, b, _ = crest.split()
key = Image.merge("RGB", (r, g, b)).convert("HSV").split()[2].point(lambda v: max(0, min(255, int((v - 24) * 2.4))))
m = Image.new("L", crest.size, 0); ImageDraw.Draw(m).rounded_rectangle([18, 10, crest.width - 18, crest.height - 10], 40, fill=255)
crest.putalpha(ImageChops.multiply(key, m.filter(ImageFilter.GaussianBlur(14))))
soon.alpha_composite(crest, (CX - cw // 2, 1272))
soon.save(S("end_soon.png"))
print("crest bottom at", 1272 + crest.height)

if len(sys.argv) > 2:   # background: a still, cover-scaled, its top half kept and fading to black under the type
    st = Image.open(sys.argv[2]).convert("RGB")
    s = max(W / st.width, H / st.height); st = st.resize((round(st.width * s), round(st.height * s)), Image.LANCZOS)
    st = st.crop(((st.width - W) // 2, 0, (st.width - W) // 2 + W, H))
    st = ImageEnhance.Brightness(st).enhance(0.75)
    grad = Image.new("L", (W, H), 0); gd = ImageDraw.Draw(grad)
    for y in range(H):
        gd.line([(0, y), (W, y)], fill=int(255 * max(0.0, min(1.0, (y - 480) / 380))))
    Image.composite(Image.new("RGB", (W, H), (9, 8, 6)), st, grad).save(S("end_bg.jpg"), quality=92)
print("ok")
