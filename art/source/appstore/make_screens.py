#!/usr/bin/env python3
"""App Store screenshots: captioned frames around real gameplay captures (runs on the Mac: Palatino).

Input: PNG stills from capture.py (Spark), captured at --vw 956 --vh 440 --dpr 3 = 2868x1320, the
landscape viewport of a 6.9" iPhone, in the game's phone layout. Each frame is shown whole and
unretouched inside a dark heraldic plate, under a two-line caption set in the game's own title style
(Palatino, gold #e3c27a over cream #e4dcc6, from index.html's title screen).

Layout choice: Apple's 2.3.3 guidance asks that overlays not "crowd out your app" and that most
screenshots show the app in use, so the caption sits in its own band and never covers the HUD.

Output: OUT/<W>x<H>/NN_slug.png for each accepted iPhone size (RGB, no alpha):
  2868x1320  6.9" (iPhone with Dynamic Island, large display)    <- upload this set
  2778x1284  6.5" (iPhone with Face ID, large display)           <- only if ASC asks for 6.5"
  2622x1206  6.3" (iPhone with Dynamic Island, medium display)   <- only if ASC asks for it
Sizes: https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications
Usage: make_screens.py FRAMES_DIR [OUT]   (FRAMES_DIR holds frames_<scene>/<frame>.png)
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "../../.."))
SRC = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "art/out/appstore/screenshots")
PAL = "/System/Library/Fonts/Palatino.ttc"; REG, ITAL, BOLD = 0, 1, 2
GOLD, GOLD_D, CREAM, SHADOW = (227, 194, 122), (201, 156, 79), (228, 220, 198), (62, 46, 14)
BG_TOP, BG_BOT = (16, 21, 33), (7, 9, 14)            # the crest's night-blue field (brand banner)
SIZES = [(2868, 1320), (2778, 1284), (2622, 1206)]

# order = the order on the product page; the first three carry the conversion (Apple: "the first one
# to three images will appear in search results when no app preview is available")
SHOTS = [
    ("01_command",  "frames_charge/00060.png",      "COMMAND A MEDIEVAL ARMY",  "Real-time strategy, built for touch"),
    ("02_thumb",    "frames_phone_army/00090.png",  "STEER IT WITH YOUR THUMB", "One stick moves the whole army"),
    ("03_village",  "frames_village/00225.png",     "BUILD A LIVING VILLAGE",   "Wood, food, gold and stone. Farms, mills, markets."),
    ("04_gate",     "frames_gate/00054.png",        "HOLD THE GATE",            "Stone walls, gates and garrisoned towers"),
    ("05_build",    "frames_phone_build/00168.png", "TAP, PLACE, BUILD",        "Every building is two taps away"),
    ("06_banners",  "frames_banners/00105.png",     "MARCH UNDER YOUR BANNER",  "Men-at-arms and archers, company by company"),
    ("07_conquer",  "frames_victory/00045.png",     "TAKE THEIR TOWN CENTER",   "Ten levels, from The Quiet Border to No Mercy"),
    ("08_levels",   "frames_title/00003.png",       "TEN LEVELS. NO ACCOUNT.",  "A narrated tutorial. Plays fully offline."),
]

def font(px, face): return ImageFont.truetype(PAL, px, index=face)

def tw(text, f, tr):
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    return sum(d.textlength(c, font=f) for c in text) + tr * (len(text) - 1)

def tracked(d, x, y, text, f, fill, tr):
    for c in text:
        d.text((x, y), c, font=f, fill=fill); x += d.textlength(c, font=f) + tr

def background(W, H):
    g = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / (H - 1); g.putpixel((0, y), tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOT)))
    bg = g.resize((W, H))
    # soft vignette and a faint grain so the plate reads as material, not flat fill
    v = Image.new("L", (W, H), 0); ImageDraw.Draw(v).ellipse([-W * 0.15, -H * 0.4, W * 1.15, H * 1.25], fill=255)
    v = v.filter(ImageFilter.GaussianBlur(W // 12))
    bg = Image.composite(bg, Image.new("RGB", (W, H), (3, 4, 7)), v)
    noise = Image.effect_noise((W // 2, H // 2), 18).resize((W, H)).convert("RGB")
    return ImageChops.add(bg, ImageChops.subtract(noise, Image.new("RGB", (W, H), (128, 128, 128))), 1.0, 0)

def compose(W, H, shot):
    slug, rel, head, sub = shot
    k = W / 2868.0
    im = background(W, H).convert("RGBA")
    band = round(254 * k); pad = round(36 * k)
    # gameplay, whole, scaled to the space under the caption band
    fr = Image.open(os.path.join(SRC, rel)).convert("RGB")
    gh = H - band - pad; gw = round(gh * fr.width / fr.height)
    fr = fr.resize((gw, gh), Image.LANCZOS)
    gx, gy = (W - gw) // 2, band
    r = round(26 * k)                                    # the phone screen's rounded corners, roughly
    mask = Image.new("L", (gw, gh), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, gw - 1, gh - 1], r, fill=255)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sm = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sm).rounded_rectangle([gx, gy + round(10 * k), gx + gw, gy + gh + round(14 * k)], r, fill=200)
    sh.putalpha(sm.filter(ImageFilter.GaussianBlur(round(28 * k)))); im.alpha_composite(sh)
    im.paste(fr, (gx, gy), mask)
    # gold hairline round the screen
    ln = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ln).rounded_rectangle([gx - round(5 * k), gy - round(5 * k), gx + gw + round(4 * k), gy + gh + round(4 * k)],
                                          r + round(5 * k), outline=GOLD_D + (230,), width=max(2, round(3 * k)))
    im.alpha_composite(ln)
    # caption: gold tracked capitals over a cream italic line, centred in the band
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(txt)
    f1 = font(round(118 * k), BOLD); tr1 = round(8 * k)
    f2 = font(round(58 * k), ITAL)
    w1 = tw(head, f1, tr1); w2 = d.textlength(sub, font=f2)
    y1 = round(26 * k); y2 = round(160 * k)
    tracked(d, (W - w1) / 2, y1, head, f1, GOLD + (255,), tr1)
    d.text(((W - w2) / 2, y2), sub, font=f2, fill=CREAM + (255,))
    a = txt.split()[3]
    hard = Image.new("RGBA", (W, H), SHADOW + (0,)); hard.putalpha(a); im.alpha_composite(hard, (0, max(2, round(4 * k))))
    im.alpha_composite(txt)
    # small fleur-free ornament: two gold rules flanking the subtitle line
    d2 = ImageDraw.Draw(im); cy = y2 + round(38 * k); gap = round(40 * k); L = round(150 * k)
    for x0 in ((W - w2) / 2 - gap - L, (W + w2) / 2 + gap):
        d2.line([(x0, cy), (x0 + L, cy)], fill=GOLD_D + (200,), width=max(1, round(2 * k)))
    return im.convert("RGB")

def main():
    for W, H in SIZES:
        od = os.path.join(OUT, f"{W}x{H}"); os.makedirs(od, exist_ok=True)
        for shot in SHOTS:
            p = os.path.join(od, shot[0] + ".png")
            compose(W, H, shot).save(p, optimize=True)
            print("wrote", p)

if __name__ == "__main__":
    main()
