#!/usr/bin/env python3
"""FastH3 yaml configs for the Hundred Years' War short (renders: runner.sh + ../chess/fl2va.py on the Spark).
Usage: gen_yaml_hyw.py OUTDIR [take1,take2,...]  -> OUTDIR/<take>.yaml
(the configs point at $REMOTE, default /home/nathanaelguitar/fasth3_hyw, where the Spark renders them)

One side per shot where possible (the chess lesson), every take first-frame anchored on a Codex keyframe
(prompts/, cropped to 768x1344). The world blocks describe only what IS in frame (H3 has no negative prompt
here, and naming a thing tends to summon it): England in red under the three gold lions, France in blue with
gold fleurs-de-lis (strewn all over in 1346-56, three lis from 1415).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "chess"))
from gen_yaml import TEMPLATE

def film(year): return (f"Live-action 35mm film, photorealistic, France in the year {year}, fine film grain, anamorphic lens, "
                        "shallow depth of field. No text, no modern objects, no blood. One single continuous shot, no cuts.")
EN = ("English longbowmen in deep red wool tunics and red padded jackets over mail shirts, steel caps, tall yew longbows; the "
      "only banner is the deep red royal banner with three gold lions. " + film(1346))
FA = ("French knights in mail and steel plates with royal blue surcoats and horse trappers strewn with small gold fleurs-de-lis; "
      "the only banner is royal blue strewn with small gold fleurs-de-lis. ")
FM = ("French men-at-arms in complete steel plate armour with royal blue tabards and horse trappers bearing three large gold "
      "fleurs-de-lis; every banner is royal blue with three large gold fleurs-de-lis. ")
VERT = "Vertical 9:16 portrait composition for a phone screen, tall frame. "

# name: (frames, seed, body, world)   frames = 17n+5, FL2VA needs 124..345 (124 = 5.2 s at 24 fps)
TAKES = {
    "h_archers": (124, 9101, "[Shot 1] Late afternoon after rain, golden light through grey cloud on a green hillside with a "
                  "wooden windmill. A long line of English longbowmen draws their tall bows to the ear and looses together "
                  "high into the sky; the arrows leap away in a great flight; they reach for the next arrow. Slow push in "
                  "along the line, low angle. Sound: creaking bows, the thrum of bowstrings, a rushing hiss of arrows.", EN),
    "f_crecy": (124, 9201, "[Shot 2] Evening after rain. A mass of French mounted knights charges uphill straight toward the "
                "camera across a wet green slope, lances lowered, warhorses straining and slipping in the mud, while a dark "
                "storm of arrows falls through the air onto them from above. Camera low, tracking backward. No blood. "
                "Sound: thundering hooves, the hiss of arrows, shouting.", FA + film(1346)),
    "f_john": (124, 9301, "[Shot 3] A hazy field near a wood. The French king, bareheaded, in a royal blue surcoat strewn with "
               "small gold fleurs-de-lis over mail and plate, holding his crowned helm at his side, stands surrounded by a "
               "close ring of soldiers in plain deep red surcoats with levelled spears; exhausted and grim, he slowly holds "
               "out his gauntlet in surrender. Very slow push in. No blood. Sound: wind, distant shouting, heavy breathing.",
               "Mail, steel plates and steel caps. " + film(1356)),
    "f_mud": (124, 9401, "[Shot 4] A grey rainy morning on a soaked ploughed field between two dark woods. French men-at-arms on "
              "foot in complete plate armour wade forward toward the camera through deep sticky brown mud, struggling, heads "
              "bowed, as arrows rain down around them and stick in the mud; a banner tilts above them. Camera low at ground "
              "level, slow push in. No blood. Sound: rain, squelching mud, clanking armour, the hiss of arrows.", FM + film(1415)),
    "c_ordinance": (158, 9501, "[Shot 5] A stone hall in a French royal chateau, daylight from tall windows. A long-faced king "
                    "of about forty in a deep blue robe embroidered with gold fleurs-de-lis and a dark fur hat presses his "
                    "great seal into red wax on a large parchment on an oak table, then lifts it; captains in plate armour "
                    "watch in silence. A royal blue banner with three gold fleurs-de-lis hangs on the wall. Very slow push in. "
                    "Mouths closed. Sound: a quiet hall, the seal pressing into wax.", film(1445)),
    "g_muster": (124, 9601, "[Shot 6] Dawn mist over a wide meadow. Long straight ranks of French heavy cavalry, gendarmes in "
                 "complete polished plate armour, visors up, lances upright with small blue pennons, sit perfectly still on "
                 "their warhorses; the horses shift and breathe steam; the pennons and a great banner stir in the wind. "
                 "Camera glides slowly along the front rank. Sound: horses snorting, harness jingling, wind.", FM + film(1445)),
    "g_charge": (124, 9701, "[Shot 7] A green Norman field in spring sun. French gendarmes in complete plate armour charge "
                 "straight toward the camera at full gallop, lances couched, visors down, clods of earth flying, a great "
                 "banner streaming above them. Camera low, tracking backward fast. No blood. Sound: thundering hooves, a "
                 "war cry, armour clanking.", FM + film(1450)),
    "a_field": (141, 9751, "[Shot 8] A green Norman field in spring sun, hedges and an orchard behind. Two long bronze culverins on "
                "two-wheeled wooden carriages stand in the grass; a gunner touches a smouldering match to the nearer gun and it fires "
                "with a burst of flame and a great rolling cloud of white smoke and recoils; another gunner rams powder into the second "
                "gun; a master gunner in a royal blue tabard with three gold fleurs-de-lis points across the field. Camera low beside "
                "the guns, slow push. No blood. Sound: a cannon blast, shouting, birds scattering.", film(1450)),
    "a_guns": (209, 9801, "[Shot 8] A summer afternoon inside a French fortified artillery camp. Behind a high earth rampart, "
               "ditch and wooden palisade, a long line of heavy bronze and iron cannon on wooden carriages fires one after "
               "another down the line, each with a burst of flame and a great cloud of white smoke rolling over the rampart; "
               "gunners in padded jackets and steel caps reload. A royal blue banner with three gold fleurs-de-lis flies "
               "over the rampart. Camera low along the guns, slow push. No blood. Sound: thunderous cannon blasts, shouting.",
               film(1453)),
    "f_banner": (175, 9901, "[Shot 9] Sunset after battle, golden light, smoke drifting over a quiet field. A French gendarme in "
                 "complete plate armour on a horse in blue trappers with gold fleurs-de-lis holds up a great royal blue "
                 "banner with three large gold fleurs-de-lis on a tall lance; the banner billows slowly in the wind. Camera "
                 "low, slow push in and tilt up. Solemn, victorious. Sound: wind, a flapping banner.", film(1453)),
}

if __name__ == "__main__":
    OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
    REMOTE = os.environ.get("REMOTE", "/home/nathanaelguitar/fasth3_hyw")
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TAKES)
    for name in only:
        frames, seed, body, world = TAKES[name]
        assert (frames - 5) % 17 == 0 and 124 <= frames <= 345, name
        prompt = " ".join(("integrated_multimodal_description: " + VERT + body + " " + world).split())
        open(os.path.join(OUT, name + ".yaml"), "w").write(
            TEMPLATE.format(prompt=prompt, seed=seed, frames=frames, name=name, out=REMOTE))
        print(name, frames, seed)
