#!/usr/bin/env python3
"""Text overlays for the batch-2 promos (ten daily posts), in the same gold Palatino style as
make_text.py and inside the same TikTok/Shorts safe zone (x 70..900, y 220..1500).
Usage: make_text_b2.py OUTDIR        -> OUTDIR/cap_<key>.png, tag_*.png, title_text_b2.png, title_soon_b2.png,
                                        title_text_b2_v2.png, title_soon_b2_v2.png (the v2 end card: the site URL),
                                        es/ the Spanish captions and end cards (same names; title_*_b2_es_v2.png = the usted card)
Long captions shrink until every line fits 800 px."""
import os, sys
from PIL import ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_text as mt
from make_text import text_layer, font, REG, ITAL, BOLD, GOLD, GOLD_D, CREAM, CX

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
MAXW = 800

def width(text, sz, face, tr):
    d = ImageDraw.Draw(mt.Image.new("RGBA", (10, 10))); f = font(sz, face)
    return sum(d.textlength(ch, font=f) for ch in text) + tr * (len(text) - 1)

def cap(key, text, size=86, y=290, face=BOLD, col=GOLD):
    lines = text.split("|")
    while max(width(t, size, face, 2) for t in lines) > MAXW: size -= 2
    text_layer([(t, size, face, col, y + i * int(size * 1.12), 2) for i, t in enumerate(lines)], scrim=120).save(os.path.join(OUT, f"cap_{key}.png"))
    return size

# key: text ("|" = line break). Grouped by promo; a key is reused wherever the same words appear.
CAPS = {
    # 01 hold the gate (question hook)
    "gate_q": "Could you|hold the gate?", "walls": "Raise the walls", "towers": "Man the towers", "hold": "Hold.",
    # 02 POV
    "pov": "POV: your villagers|just saw the red army", "bell": "Ring the bell", "banners": "Raise the banners", "realm": "Hold the realm",
    # 03 village in 15 s
    "v15": "Building a medieval|village in 15 seconds", "defend": "Now defend it.",
    # 04 cold open
    "coming": "The red army|is coming",
    # 05 mobile reveal
    "mobile_q": "This is a|mobile game?", "thumb": "One thumb|to command", "dbl": "Double-tap:|the whole army", "phone": "Yes. On your phone.",
    # 06 devlog
    "dev": "I'm making a medieval|RTS for mobile", "selbox": "Tap Select,|drag a box", "dbl_dev": "Double-tap a soldier:|whole army",
    "wall_dev": "Draw a wall|with one finger", "garr": "Garrison a tower:|+1 arrow per archer", "follow": "Follow the build",
    # 07 mills
    "mill_q": "How medieval mills|worked", "sails": "Wind turns the sails", "stones": "Millstones grind|grain into flour",
    "fields": "Farms feed the mill", "mill_game": "In my game, farmers|bring grain to the mill",
    # 08 longbows
    "longbow": "Longbows won|medieval battles", "crecy": "Crécy, 1346|Agincourt, 1415", "volley": "Volley after volley",
    "my_archers": "My archers|do the same",
    # 09 food
    "eat_q": "What did a medieval|village eat?", "bread": "Bread from the fields", "mutton": "Mutton from the flock",
    "lords": "Boar? Mostly|for the lords", "hunt_game": "In my game,|everyone hunts", "herd": "Herd the sheep home",
    # 10 king
    "king": "Every king|needs a plan", "march": "March", "conquer": "Conquer",
}
for k, t in CAPS.items():
    sz = cap(k, t)
    if sz < 86: print(f"  {k}: shrunk to {sz}")

# small honest tags for gameplay beats
text_layer([("GAMEPLAY", 34, REG, CREAM, 236, 9)], scrim=90).save(os.path.join(OUT, "tag_gameplay.png"))
text_layer([("GAMEPLAY  ·  6× SPEED", 34, REG, CREAM, 236, 7)], scrim=90).save(os.path.join(OUT, "tag_timelapse.png"))
text_layer([("REAL GAMEPLAY", 34, REG, CREAM, 236, 9)], scrim=90).save(os.path.join(OUT, "tag_real.png"))
text_layer([("GAMEPLAY  ·  4× SPEED", 34, REG, CREAM, 236, 7)], scrim=90).save(os.path.join(OUT, "tag_speed4.png"))

# end card: the batch-1 layout lifted 60 px so the channel handle also clears the caption block
title = text_layer([
    ("MEDIEVAL", 132, BOLD, GOLD, 950, 6),
    ("AGES", 132, BOLD, GOLD_D, 1090, 40),
    ("Build a village. Raise an army.", 46, ITAL, CREAM, 1258, 1),
    ("Hold the realm.", 46, ITAL, CREAM, 1314, 1),
])
ImageDraw.Draw(title).line([(CX - 150, 1240), (CX + 150, 1240)], fill=GOLD_D + (200,), width=2)
title.save(os.path.join(OUT, "title_text_b2.png"))
text_layer([("FREE ON MOBILE  ·  SOON", 38, REG, GOLD, 1398, 5),
            ("@nathanael_medieval", 30, ITAL, CREAM, 1452, 1)]).save(os.path.join(OUT, "title_soon_b2.png"))

# v2 end card (the site moved to medieval-ages.pages.dev): the title lifted 50 px and the "soon" line + handle replaced
# by the call to action, as the Wallace end card: PLAY FREE IN YOUR BROWSER / the URL / the TestFlight beta.
# Everything stays above y 1500 (the caption block).
def end_card_v2(suffix, tag, cta):
    title = text_layer([
        ("MEDIEVAL", 132, BOLD, GOLD, 900, 6),
        ("AGES", 132, BOLD, GOLD_D, 1040, 40),
        (tag[0], 46, ITAL, CREAM, 1208, 1),
        (tag[1], 46, ITAL, CREAM, 1264, 1),
    ])
    ImageDraw.Draw(title).line([(CX - 150, 1190), (CX + 150, 1190)], fill=GOLD_D + (200,), width=2)
    title.save(os.path.join(OUT, f"title_text_b2{suffix}.png"))
    c1, c2, c3 = cta
    fitw = lambda t, sz, face, tr: max(20, next(z for z in range(sz, 10, -2) if width(t, z, face, tr) <= MAXW))
    text_layer([(c1, fitw(c1, 38, REG, 5), REG, GOLD, 1350, 5),
                (c2, fitw(c2, 42, BOLD, 1), BOLD, (240, 234, 220), 1400, 1),
                (c3, fitw(c3, 32, REG, 2), REG, CREAM, 1452, 2)]).save(os.path.join(OUT, f"title_soon_b2{suffix}.png"))
end_card_v2("_v2", ("Build a village. Raise an army.", "Hold the realm."),
            ("PLAY FREE IN YOUR BROWSER", "medieval-ages.pages.dev", "iPhone beta on TestFlight"))

# ---- Spanish: OUT/es/, same file names as the English ----
# 08_longbow_es (posted first, tu register) keeps its captions and the "_es" end card. The other nine ES cuts
# (01..10 minus 08) use the CAPS_ES below in Colombian (rolo) Spanish with usted, and the "_es_v2" end card
# (usted, no platform named: "Beta para celular abierta", as the longbow_epic card).
ES = OUT; OUT = os.path.join(ES, "es"); os.makedirs(OUT, exist_ok=True)
CAPS_ES = {
    # 08 longbows (as posted)
    "longbow": "El arco largo ganó|batallas medievales", "crecy": "Crécy, 1346|Azincourt, 1415", "volley": "Andanada|tras andanada",
    "my_archers": "Mis arqueros|hacen lo mismo", "garr": "Arqueros en la torre:|+1 flecha por arquero",
    # 01 hold the gate
    "gate_q": "¿Usted aguanta|esta puerta?", "walls": "Levante las murallas", "towers": "Arqueros a las torres", "hold": "Aguante.",
    # 02 POV
    "pov": "POV: sus aldeanos|acaban de ver|al ejército rojo", "bell": "Toque la campana", "banners": "Alce las banderas",
    "realm": "Defienda el reino",
    # 03 village in 15 s
    "v15": "Una aldea medieval|en 15 segundos", "defend": "Ahora, defiéndala.",
    # 04 cold open
    "coming": "Ahí viene|el ejército rojo",
    # 05 mobile reveal
    "mobile_q": "¿Esto es un juego|de celular?", "thumb": "Un pulgar|para mandar", "dbl": "Doble toque:|todo el ejército",
    "phone": "Sí. En su celular.",
    # 06 devlog
    "dev": "Estoy haciendo|un RTS medieval|para celular", "selbox": "Toque Select|y arrastre un cuadro",
    "dbl_dev": "Doble toque|a un soldado:|todo el ejército", "wall_dev": "Dibuje la muralla|con un dedo",
    "follow": "Siga el proceso",
    # 07 mills
    "mill_q": "Así funcionaban|los molinos|medievales", "sails": "El viento|mueve las aspas",
    "stones": "Las piedras muelen|el grano en harina", "fields": "Los cultivos|alimentan el molino",
    "mill_game": "En mi juego,|los campesinos llevan|el grano al molino",
    # 09 food
    "eat_q": "¿Qué comía una|aldea medieval?", "bread": "Pan del campo", "mutton": "Carnero del rebaño",
    "lords": "¿Jabalí? Casi siempre|para los señores", "hunt_game": "En mi juego,|todos cazan", "herd": "Arree las ovejas|a casa",
    # 10 king
    "king": "Todo rey|necesita un plan", "march": "Marche", "conquer": "Conquiste",
}
for k, t in CAPS_ES.items():
    sz = cap(k, t)
    if sz < 86: print(f"  es {k}: shrunk to {sz}")
text_layer([("GAMEPLAY", 34, REG, CREAM, 236, 9)], scrim=90).save(os.path.join(OUT, "tag_gameplay.png"))
text_layer([("GAMEPLAY  ·  VELOCIDAD 6×", 34, REG, CREAM, 236, 7)], scrim=90).save(os.path.join(OUT, "tag_timelapse.png"))
text_layer([("GAMEPLAY REAL", 34, REG, CREAM, 236, 9)], scrim=90).save(os.path.join(OUT, "tag_real.png"))
text_layer([("GAMEPLAY  ·  VELOCIDAD 4×", 34, REG, CREAM, 236, 7)], scrim=90).save(os.path.join(OUT, "tag_speed4.png"))
end_card_v2("_es", ("Construye una aldea. Levanta un ejército.", "Defiende el reino."),
            ("JUEGA GRATIS EN TU NAVEGADOR", "medieval-ages.pages.dev", "Beta para iPhone en TestFlight"))   # 08_longbow_es only
end_card_v2("_es_v2", ("Construya una aldea. Levante un ejército.", "Defienda el reino."),
            ("JUEGUE GRATIS EN SU NAVEGADOR", "medieval-ages.pages.dev", "Beta para celular abierta"))
OUT = ES
print("ok", len(CAPS), "captions,", len(CAPS_ES), "es")
