"""Gameplay scenes for the longbow Short, added to ../scenes.py's SCENES (skirmish only, never the campaign): the
Franceis (team 0: blue with gold fleurs-de-lis, the colour the game gives them against England) in the Castle Age,
their Mounted Knights charging England (team 1, always red), whose archers are Longbowmen in the Castle Age.
HUD hidden. Staged for the camera (as every promo scene is): a deep line of longbowmen and knights with lowered hp,
a longer reach for the longbow (10.5 tiles) and a
slower charge, so the volleys bring the charge down before it reaches the line; no damage numbers (texts never take a push) and
no blood decals (bleed/addStain are no-ops); the knights' corpses and the game's own death bursts stay.
  lbe_wide   the whole fight: the red line at the top of the frame, the blue charge coming up at it and falling
  lbe_break  the charge, tracked, as the volleys cut it down
  lbe_line   close on the longbowmen loosing, the last knights falling short of the line
Capture (Spark): capture_lbe.py SCENE OUTDIR [--still] --game ~/medieval/promo_longbow/WebGame
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scenes import SCENES, CLEAR

NOFX = r"""
class __NoPush extends Array { push() { return this.length; } }
texts = new __NoPush();                         // texts = texts.filter(..) keeps the class (Symbol.species)
bleed = function () {}; addStain = function () {};
"""
CIVS = r"""
setCivs('fra','eng'); AGE[0] = AGE[1] = 3;
window.__E = __army(1,'archer',36,22,29.6,6,0.8);
__E.forEach(u => { u.acq = 10.5; });   // idle archers pick targets this far out (default 6.5)
window.__K = __army(0,'knight',15,32.2,40.8,5,1.05);
__K.forEach(u => { u.hp = u.maxhp = 7; u.spd = 2.7; });
{ const r0 = urng; urng = u => (u && u.type === 'archer' && u.team === 1) ? 10.5 : r0(u); }   // the longbow reaches out
0;   // the setup's completion value (Playwright returns it): not the function above
"""
GO = "__amove(__K, 22.6, 32.2);"
SCENES["lbe_wide"] = dict(dur=7, warm=1.5, setup=CLEAR + NOFX + CIVS, after_warm=GO,
    cam="__look(__lerp(25.5, 24.6, __ease(f/7)), __lerp(34.5, 33.6, __ease(f/7)), __lerp(2.55, 2.75, f/7))")
SCENES["lbe_break"] = dict(dur=6, warm=1.5, setup=CLEAR + NOFX + CIVS, after_warm=GO,
    cam="__track(f, __K, __lerp(2.9, 3.2, f/6), -0.6, -1.6, 0.12)")
SCENES["lbe_line"] = dict(dur=6, warm=1.5, setup=CLEAR + NOFX + CIVS, after_warm=GO,
    cam="__look(__lerp(23.0, 23.5, __ease(f/6)), __lerp(32.4, 32.9, __ease(f/6)), __lerp(3.3, 3.6, f/6))")
