#!/usr/bin/env python3
"""FastH3 yaml configs for the longbow Short (renders: runner.sh + ../chess/fl2va.py on the Spark).
Usage: gen_yaml_lbe.py OUTDIR [take1,take2,...]  -> OUTDIR/<take>.yaml
(the configs point at $REMOTE, default /home/nathanaelguitar/fasth3_lbe, where the Spark renders them)

The Hundred Years' War recipe (../hyw/gen_yaml_hyw.py): every take first-frame anchored on a Codex keyframe
(prompts/, cropped to 768x1344); the world blocks describe only what IS in frame (H3 has no negative prompt here,
and naming a thing tends to summon it): England in red under the three gold lions, France in blue with gold
fleurs-de-lis (strewn all over in 1346, three lis in 1415). Stakes only at Agincourt (Crécy had pits, not stakes).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "chess"))
from gen_yaml import TEMPLATE

def film(year): return (f"Live-action 35mm film, photorealistic, France in the year {year}, fine film grain, anamorphic lens, "
                        "shallow depth of field. No text, no modern objects, no blood. One single continuous shot, no cuts.")
EN = ("English longbowmen in deep red wool tunics and red padded jackets over mail shirts, steel caps, tall yew longbows. ")
FA = ("French soldiers in mail and steel plates with royal blue surcoats and horse trappers strewn with small gold fleurs-de-lis; "
      "the only banner is royal blue strewn with small gold fleurs-de-lis. ")
FM = ("French men-at-arms in complete steel plate armour with royal blue tabards bearing three large gold fleurs-de-lis; every "
      "French banner is royal blue with three large gold fleurs-de-lis. ")
LIONS = "The only English banner is deep red with three gold lions. "
VERT = "Vertical 9:16 portrait composition for a phone screen, tall frame. "

# name: (frames, seed, body, world)   frames = 17n+5, FL2VA needs 124..345 (124 = 5.2 s at 24 fps)
TAKES = {
    "x_sky": (124, 9111, "[Shot 1] A grey stormy day on a battlefield. Seen from the ground looking up past a line of English "
              "longbowmen who loose together high into the sky: thousands of arrows rise and fill the sky above them, a dense "
              "dark cloud of shafts streaking overhead until the sky goes dark; the archers reach for the next arrow. Camera low, "
              "slow tilt up into the sky full of arrows. Sound: the thrum of hundreds of bowstrings, a great rushing hiss.", EN + film(1415)),
    "c_ridge": (124, 9211, "[Shot 2] Late afternoon after a thunderstorm on a green ridge. Over the shoulders of a long line of "
                "English longbowmen who draw together and loose; a great flight of arrows arcs out and down over the wet valley "
                "toward a far line of crossbowmen in blue advancing up the slope. A red banner with three gold lions stirs among "
                "the archers. Slow push forward over the archers. Sound: bowstrings, the hiss of arrows, distant shouting.",
                EN + LIONS + film(1346)),
    "c_genoese": (124, 9311, "[Shot 3] Late afternoon after rain on a wet green slope. Crossbowmen in steel kettle hats "
                  "and royal blue tabards strewn with small gold fleurs-de-lis stand side-on with their crossbows; the nearest "
                  "man, foot in the stirrup, hauls back the string of his crossbow, as a dense storm of arrows falls on them "
                  "from the sky and sticks in the grass all around; the men behind flinch, then turn back down the slope. "
                  "Camera low at their side, slow push in. No blood. Sound: the hiss and thud of arrows, shouting.",
                  FA + film(1346)),
    "c_charge": (124, 9411, "[Shot 4] Evening under storm clouds. A mass of French mounted knights charges uphill toward the camera "
                 "through a dense storm of falling arrows; in the front rank a warhorse in blue trappers rears up and stumbles, its "
                 "knight thrown off balance, lances tumbling, the charge breaking apart in the mud. Camera low, tracking backward. "
                 "No blood. Sound: thundering hooves, horses screaming, the hiss of arrows.", FA + film(1346)),
    "a_stakes": (124, 9511, "[Shot 5] Cold grey dawn after a night of rain on a muddy ploughed field between two dark woods. A "
                 "slanting line of sharpened wooden stakes stands in the mud, points toward the enemy; behind it English "
                 "longbowmen wait with arrows on the string, breath steaming, then raise their bows together. Far across the "
                 "field a dark mass of French men-at-arms under small blue banners. Slow push along the stakes. Sound: rain, "
                 "wind, a distant drum, creaking bows.", EN + LIONS + film(1415)),
    "a_storm": (124, 9611, "[Shot 6] A grey rainy morning on a muddy ploughed field. French men-at-arms on foot in full plate "
                "armour, sunk to their knees in deep brown mud, struggle forward and look up as a black storm of arrows arcs down "
                "out of the sky toward them; the arrows rain down and stick in the mud all around. Camera low behind them, slow "
                "push in. No blood. Sound: rain, squelching mud, clanking armour, the rising hiss of arrows.", FM + film(1415)),
    "a_legend": (175, 9711, "[Shot 7] A dramatic sunset of gold and dark cloud over a muddy field. A lone English longbowman in a "
                 "deep red tunic, mail and a steel cap stands on a low rise, draws his tall yew longbow slowly to the ear against "
                 "the burning sky, holds, and looses. Behind him a red banner with three gold lions moves in the wind. Camera low, "
                 "slow push in and tilt up. Heroic, legendary. Sound: wind, the creak of the bow, the snap of the string.",
                 EN + LIONS + film(1415)),
}

if __name__ == "__main__":
    OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
    REMOTE = os.environ.get("REMOTE", "/home/nathanaelguitar/fasth3_lbe")
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TAKES)
    for name in only:
        frames, seed, body, world = TAKES[name]
        assert (frames - 5) % 17 == 0 and 124 <= frames <= 345, name
        prompt = " ".join(("integrated_multimodal_description: " + VERT + body + " " + world).split())
        open(os.path.join(OUT, name + ".yaml"), "w").write(
            TEMPLATE.format(prompt=prompt, seed=seed, frames=frames, name=name, out=REMOTE))
        print(name, frames, seed)
