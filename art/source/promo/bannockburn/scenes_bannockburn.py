"""Gameplay scene for the Bannockburn short, added to ../scenes.py's SCENES.
  faceoff  Scotland (blue, Lion Rampant standard) and England (red, Three Lions standard) march toward
           each other across the cleared ground and halt short of contact: both standards in one frame,
           no fighting, so no hit numbers and no blood splashes (the brief: no gore).
Capture (Spark): capture_bannockburn.py faceoff OUTDIR   (same flags as ../capture.py)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scenes import SCENES, CLEAR

# Portrait frame: the sides are stacked on the screen's vertical (iso x and y both grow downward), England
# (team 1, the AI, which COMMON_JS keeps idle) at the top, Scotland (team 0) at the bottom; both halt about
# ten tiles apart, outside the idle units' reach, so nobody fights.
SCENES["faceoff"] = dict(dur=6, warm=0.3, setup=CLEAR + r"""
    window.__R = __army(1,'swords',20,19,29,5,0.8); window.__B = __army(0,'swords',20,30,40,5,0.8);
    orderMove(__R, 21.0, 31.0); orderMove(__B, 28.0, 38.0);
    """,
    cam="__look(24.6, 34.4, __lerp(2.2, 2.4, f/6))")
