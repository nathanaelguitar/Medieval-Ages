"""Gameplay scenes for the Hundred Years' War short, added to ../scenes.py's SCENES (skirmish only, never the
campaign): the Franceis (team 0, the player: blue with gold fleurs-de-lis, the colour the game gives them
against England) in the Castle Age, their Mounted Knights against England (team 1, always red), whose archers
are Longbowmen in the Castle Age. HUD hidden, so no unit names are on screen.
  hyw_volley  a line of red English longbowmen loosing at a column of Franceis knights charging in
  hyw_charge  the knights' charge, tracked, as it reaches the archers
Capture (Spark): capture_hyw.py SCENE OUTDIR   (same flags as ../capture.py; sets the civs before load)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scenes import SCENES, CLEAR

CIVS = r"""
setCivs('fra','eng'); AGE[0] = AGE[1] = 3;
window.__E = __army(1,'archer',15,22,30,5,0.85);
window.__K = __army(0,'knight',10,27,47,5,1.0);
"""
# the knights wait out the warm-up (sprites decode), then charge; the cut ends before contact (no blood)
GO = "__amove(__K, 22.5, 31.5);"
SCENES["hyw_volley"] = dict(dur=6, warm=1.5, setup=CLEAR + CIVS, after_warm=GO,
    cam="__look(__lerp(23.0, 24.4, __ease(f/6)), __lerp(32.0, 36.0, __ease(f/6)), __lerp(2.7, 2.55, f/6))")
SCENES["hyw_charge"] = dict(dur=6, warm=1.5, setup=CLEAR + CIVS, after_warm=GO,
    cam="__track(f, __K, __lerp(2.9, 3.1, f/6), -0.6, -1.4, 0.15)")
