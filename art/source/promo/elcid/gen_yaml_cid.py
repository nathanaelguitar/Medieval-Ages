#!/usr/bin/env python3
"""FastH3 yaml configs for "El Cid Campeador" (renders: runner.sh + ../chess/fl2va.py on the Spark).
Usage: gen_yaml_cid.py OUTDIR [take1,...]  -> OUTDIR/<take>.yaml   (REMOTE, default ~/fasth3_cid)
Every take first-frame anchored on a Codex keyframe (prompts/). 11th-century kit: mail, nasal helms, kite shields;
no heraldry, no guns. Rodrigo: dark beard (grey-streaked from 1094), plain dark-red surcoat, white horse Babieca.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "chess"))
from gen_yaml import TEMPLATE

def film(year): return (f"Live-action 35mm film, photorealistic, Spain in the year {year}, fine film grain, anamorphic lens, "
                        "shallow depth of field. Mail armour, conical helmets with nose guards, kite shields, plain banners. "
                        "No text, no modern objects, no blood. One single continuous shot, no cuts.")
CID = ("Rodrigo is a tall Castilian knight with a full dark beard, in a mail hauberk and a plain dark-red surcoat, riding "
       "a powerful white horse. ")
VERT = "Vertical 9:16 portrait composition for a phone screen, tall frame. "
TAKES = {
    "c_legend": (124, 10101, "[Shot 1] Dawn mist before the open gate of a pale walled city by the sea. A knight in mail and "
                 "a conical helmet sits bolt upright and perfectly still on a white warhorse, his face pale and grey, eyes "
                 "fixed ahead, his sword strapped upright in his hand, a dark cloak streaming; the horse walks slowly out of "
                 "the gate toward the camera, mounted knights with lances following. Camera low, slow push in. Eerie, "
                 "legendary. Sound: hooves on stone, wind, a distant horn.", film(1099)),
    "c_young": (124, 10201, "[Shot 2] A dusty Castilian plain in summer. A young knight with a dark beard charges on a white "
                "horse at the head of a column of knights with couched lances and plain coloured pennons; dust rises. Camera "
                "low at the side, tracking with the charge. Heroic. Sound: thundering hooves, a war cry.", CID + film(1070)),
    "c_exile": (124, 10301, "[Shot 3] A cold grey morning at the closed gate of a walled Castilian town. A bearded knight in "
                "mail and a travelling cloak on a white horse turns in the saddle for a last look at the shut gate, then "
                "turns away and rides on; a small band of knights and pack mules wait on the road. Slow push in. "
                "Melancholy. Sound: wind, hooves on the road, a gate's bar dropping.", CID + film(1081)),
    "c_zaragoza": (124, 10401, "[Shot 4] A palace courtyard of carved Islamic arches and a still pool. An elegant emir in a "
                   "white turban and silk robes hands an ornate sheathed sword to a bearded Castilian knight in mail, who "
                   "takes it and bows his head; turbaned guards and Castilian knights stand side by side behind them. Slow "
                   "push in. Sound: a fountain, quiet voices.", CID + film(1082)),
    "c_valencia": (124, 10501, "[Shot 5] Late afternoon. From behind a bearded knight on a white horse on a low hill among his "
                   "knights and foot soldiers, looking out at a pale walled city with towers and minarets by the sea, smoke "
                   "rising from its outskirts, an army camp of tents below. Slow push forward over his shoulder. Sound: wind, "
                   "distant drums.", CID.replace("full dark beard", "full grey-streaked beard") + film(1094)),
    "c_death": (124, 10601, "[Shot 6] Night, a stone room lit by oil lamps. An old knight with a grey-streaked beard lies "
                "still on a bed, eyes closed; a dignified noblewoman in a dark gown and white veil sits beside him holding "
                "his hand, then slowly bows her head. Very slow push in. Silent grief. Sound: a lamp flame, a quiet room.",
                film(1099)),
    "c_flee": (124, 10701, "[Shot 7] Dawn on a dusty plain outside a city. An army of warriors in dark blue and black robes "
               "and face veils with round leather shields and spears breaks and runs away from the camera toward their tents, "
               "looking back in terror; horses rear; dust glows in the low sun. Camera low, slow push. No blood. Sound: "
               "panicked shouting, hooves, a horn.", film(1099)),
}

if __name__ == "__main__":
    OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
    REMOTE = os.environ.get("REMOTE", "/home/nathanaelguitar/fasth3_cid")
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TAKES)
    for name in only:
        frames, seed, body, world = TAKES[name]
        assert (frames - 5) % 17 == 0 and 124 <= frames <= 345, name
        prompt = " ".join(("integrated_multimodal_description: " + VERT + body + " " + world).split())
        open(os.path.join(OUT, name + ".yaml"), "w").write(
            TEMPLATE.format(prompt=prompt, seed=seed, frames=frames, name=name, out=REMOTE))
        print(name, frames, seed)
