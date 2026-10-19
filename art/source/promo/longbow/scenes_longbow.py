"""Gameplay scenes for the longbow short v2, added to ../scenes.py's SCENES: the batch-1/2 tower, garrison and
battle scenes replayed with the player as ENGLAND (red, Three Lions standards) against the FRANCEIS (blue, gold
fleurs-de-lis), via the game's own setCivs('eng','fra') (the skirmish banner picker; no campaign). The original
cut showed the player's archers in blue (Scotland), which broke the brief's colour logic for a longbow promo.
  lb_volley  a line of twelve red English archers loosing at a Franceis column marching down on them (archers visible,
             unlike the tower shot where they are inside)
Capture (Spark): capture_longbow.py lb_volley|lb_tower|lb_garrison|lb_battle OUTDIR   (same flags as ../capture.py)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scenes import SCENES, CLEAR

ENG = "setCivs('eng','fra');\n"     # team 0 (the player) England in red, team 1 the Franceis (the game's French) in blue
for src, dst in (("tower", "lb_tower"), ("garrison", "lb_garrison"), ("battle", "lb_battle")):
    s = dict(SCENES[src]); s["setup"] = ENG + s["setup"]; SCENES[dst] = s

# portrait frame: screen y follows (tx + ty), screen x (tx - ty); the Franceis come down from the top of the frame
SCENES["lb_volley"] = dict(dur=8, warm=0.3, setup=ENG + CLEAR + r"""
    window.__A = __army(0,'archer',15,25.2,34.2,5,0.8);
    window.__F = __army(1,'swords',15,17.8,26.8,5,0.8);
    __amove(__F, 24.4, 33.2);
    """,
    cam="__look(23.6, 32.4, __lerp(2.9, 3.1, f/8))")
