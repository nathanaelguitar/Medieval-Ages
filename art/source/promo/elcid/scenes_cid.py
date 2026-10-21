"""Skirmish captures for the El Cid Short (there is no El Cid campaign or Castilian civ; the owner, 2026-10-20: stage it
with the existing 12th-century knights, men-at-arms and crossbowmen). Added to ../scenes.py's SCENES; recorded by
../capture.py through capture_cid.py. Rodrigo's side = team 0, blue (Feudal Age: the 12th-century men-at-arms with
swords, plus Mounted Knights, the 12th-century panel); the foe = team 1, red (Castle Age, so its archers carry
crossbows). The standards' arms are blanked to the plain team-colour cloth (no heraldry existed in the 1080s-90s).
HUD hidden, no damage numbers, no blood decals (as ../longbow_epic/scenes_lbe.py).
  cid_charge   the blue knights' charge, tracked, into a red line of crossbowmen and men-at-arms (the Campeador)
  cid_field    the whole fight, wide: knights and men-at-arms against the red line (the soldier of fortune)
  cid_rout     the red army breaks and runs from the blue knights (the besiegers flee, as the legend tells it)
  cid_kingdom  a village with its army marching out (the close: build your own kingdom)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scenes import SCENES, CLEAR, VILLAGE

NOFX = r"""
class __NoPush extends Array { push() { return this.length; } }
texts = new __NoPush();
bleed = function () {}; addStain = function () {};
"""
CIVS = r"""
setCivs('sco','fra'); AGE[0] = 2; AGE[1] = 3;
ARMS[0] = ARMS[1] = { complete: false };      // plain team-colour standards: no heraldry in the 11th century
0;
"""
ARMY = r"""
window.__R = __army(1,'archer',12,22.5,29.5,6,0.85).concat(__army(1,'swords',12,23.5,30.6,6,0.85));
window.__K = __army(0,'knight',14,31.5,40.5,5,1.05);
window.__M = __army(0,'swords',12,33.0,42.5,6,0.85);
__K.forEach(u => { u.spd = 2.6; });
__R.forEach(u => { if (u.type === 'archer') { u.hp = u.maxhp = Math.round(u.maxhp * 0.6); } });
0;
"""
GO = "__amove(__K, 23.0, 30.0); __amove(__M, 23.5, 31.0);"
SCENES["cid_charge"] = dict(dur=6, warm=1.5, setup=CLEAR + NOFX + CIVS + ARMY, after_warm=GO,
    cam="__track(f, __K, __lerp(2.7, 3.0, f/6), -0.5, -1.4, 0.12)")
SCENES["cid_field"] = dict(dur=7, warm=1.5, setup=CLEAR + NOFX + CIVS + ARMY, after_warm=GO,
    cam="__look(__lerp(27.5, 26.0, __ease(f/7)), __lerp(35.5, 34.0, __ease(f/7)), __lerp(2.2, 2.4, f/7))")
SCENES["cid_rout"] = dict(dur=6, warm=1.5, setup=CLEAR + NOFX + CIVS + ARMY,
    after_warm=GO + " __R.forEach(u => { u.order = { type: 'move' }; u.path = null; u.nT = 0; setPath(u, u.x - 9, u.y - 9); });",
    events=[(0.8, "__amove(__K, 17.0, 24.0);")],
    cam="__look(__lerp(25.5, 22.0, __ease(f/6)), __lerp(32.5, 29.0, __ease(f/6)), __lerp(2.3, 2.5, f/6))")
SCENES["cid_kingdom"] = dict(dur=7, warm=4, setup=VILLAGE + NOFX + CIVS,
    cam="__pan(f, 7, [23.0,26.4,1.45], [23.6,26.9,1.8])")
