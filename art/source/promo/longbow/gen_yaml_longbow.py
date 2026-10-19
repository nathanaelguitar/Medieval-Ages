#!/usr/bin/env python3
"""FastH3 yaml configs for the longbow short v2 (red English longbowmen; renders: runner.sh + ../chess/fl2va.py on the Spark).
Usage: gen_yaml_longbow.py OUTDIR [take1,take2,...]  -> OUTDIR/<take>.yaml
(the configs point at $REMOTE, default /home/nathanaelguitar/fasth3_longbow, where the Spark renders them)

Why: the batch-2 longbow cut (b_volley_hill, b_wall_archers, b_volley_hill_b) showed archers in BLUE lion surcoats
shooting at a red host, the reverse of the brief's colour logic (England = red). Every take here is first-frame
anchored on a Codex keyframe (prompts/longbow.txt, cropped 9:16 to 768x1344) of English archers in RED; the only
other side ever in frame is the French, in blue with gold fleurs-de-lis (lb_field), as at Crécy and Agincourt.
The world blocks describe only what IS in frame (H3 has no negative prompt). The third shot of the cut reuses the
Wallace short's e_archers (English archers under the red royal banner).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "chess"))
from gen_yaml import TEMPLATE

FILM = ("Live-action 35mm film, photorealistic, the Hundred Years' War in the 14th century, fine film grain, anamorphic "
        "lens, shallow depth of field. No text, no modern objects, no blood. One single continuous shot, no cuts.")
WR = ("Every English archer wears a deep red wool tunic over a padded jack, a steel bascinet, kettle hat or cloth cap, an "
      "arrow bag at the belt, and draws a tall pale yew longbow. Sharpened wooden stakes stand in the ground before them. " + FILM)
WRF = ("The English archers in the foreground wear deep red wool tunics over padded jacks and steel kettle hats and draw tall "
       "pale yew longbows among sharpened wooden stakes. Far across the field, French knights in steel armour on horseback "
       "ride under royal blue banners with gold fleurs-de-lis. " + FILM)
VERT = "Vertical 9:16 portrait composition for a phone screen, tall frame. "

# name: (frames, seed, body, world)   frames = 17n+5, FL2VA needs 124..345 (124 = 5.2 s at 24 fps)
TAKES = {
    "lb_volley": (124, 9101, "[Shot 1] A late summer afternoon on a green hillside in golden low sun. A long line of English "
                  "longbowmen draws their bows to the ear together, aims high into the sky and looses; the arrows leap away "
                  "upward and the archers reach for the next arrow. The nearest archer in the foreground in sharp focus. Slow "
                  "push in along the line, low angle. Sound: creaking bows, the snap of bowstrings, a rushing hiss of arrows.", WR),
    "lb_field": (124, 9201, "[Shot 2] A grey October morning on a wide muddy ploughed field between two woods, light rain. Seen "
                 "from behind, a rank of English longbowmen raises their bows high and looses a volley; a dark flight of arrows "
                 "arcs across the grey sky toward the French knights advancing slowly through the mud in the distance. Slow "
                 "push in over the archers' shoulders. Sound: bowstrings, the hiss of arrows, distant hooves in mud, rain.", WRF),
}

if __name__ == "__main__":
    OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
    REMOTE = os.environ.get("REMOTE", "/home/nathanaelguitar/fasth3_longbow")
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TAKES)
    for name in only:
        frames, seed, body, world = TAKES[name]
        assert (frames - 5) % 17 == 0 and 124 <= frames <= 345, name
        prompt = " ".join(("integrated_multimodal_description: " + VERT + body + " " + world).split())
        open(os.path.join(OUT, name + ".yaml"), "w").write(
            TEMPLATE.format(prompt=prompt, seed=seed, frames=frames, name=name, out=REMOTE))
        print(name, frames, seed)
