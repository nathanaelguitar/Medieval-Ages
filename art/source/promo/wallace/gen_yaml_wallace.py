#!/usr/bin/env python3
"""FastH3 yaml configs for the Wallace short (renders: runner.sh + ../chess/fl2va.py on the Spark).
Usage: gen_yaml_wallace.py OUTDIR [take1,take2,...]  -> OUTDIR/<take>.yaml
(the configs point at $REMOTE, default /home/nathanaelguitar/fasth3_wallace, where the Spark renders them)

One side per shot (the chess lesson). Every take is first-frame anchored on a Codex keyframe (prompts/).
The world blocks never mention kilts, tartan, paint or crosses even as negatives (H3 has no negative prompt
here and naming a thing tends to summon it); they describe only what IS there. No flags anywhere except
Edward I's royal banner at Falkirk (e_archers), see script.md.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "chess"))
from gen_yaml import TEMPLATE

FILM = ("Live-action 35mm film, photorealistic, Scotland in the 1290s, fine film grain, anamorphic lens, shallow depth "
        "of field. Mail armour, padded jackets, plain wool clothing. No text, no modern objects, no blood. One single "
        "continuous shot, no cuts.")
WW = ("William Wallace is a tall Scot of about 27 with shoulder-length dark-brown hair and a short beard, in mail over a "
      "padded jacket and a plain dark-brown surcoat, with a long straight sword. The Scots with him wear drab padded "
      "jackets and plain wool and carry very long wooden spears. There are no flags or banners. " + FILM)
WE = ("The English wear mail and plain muted surcoats, great helms and kettle hats; there are no flags or banners. " + FILM)
WEB = ("The English archers wear plain wool tunics and padded jackets; the only banner is the deep red royal banner with "
       "three gold lions. " + FILM.replace("Scotland in the 1290s", "Scotland in the year 1298"))
WL = FILM.replace("Scotland in the 1290s", "London in the year 1305")
VERT = "Vertical 9:16 portrait composition for a phone screen, tall frame. "

# name: (frames, seed, body, world)   frames = 17n+5, FL2VA needs 124..345 (124 = 5.2 s at 24 fps)
TAKES = {
    "w_hook": (124, 7101, "[Shot 1] Dawn on a misty hillside. William Wallace, at the head of his spearmen, thrusts his long "
               "sword up into the sky and roars a battle cry; behind him the spearmen raise their very long spears and roar "
               "with him; golden light breaks through the mist. Slow push in, low angle. Sound: a great roar of many men, wind.", WW),
    "w_face": (124, 7201, "[Shot 2] Close-up. William Wallace stands on a misty hillside above a river valley, the wind moving "
               "his long dark hair; he slowly turns his head and looks straight into the lens, grim and calm, his mouth closed. "
               "Very slow push in. Sound: wind.", WW),
    "w_lanark": (124, 7301, "[Shot 3] Night in a small medieval town of timber and thatch, lit by torches. William Wallace "
                 "strides straight toward the camera up the muddy street, his sword drawn and held low, armed men with "
                 "spears and torches following close behind him; smoke drifts through the torchlight. The camera tracks "
                 "slowly backward in front of him. Mouths closed. Sound: footsteps in mud, crackling torches.", WW),
    "e_bridge": (124, 7401, "[Shot 4] Morning mist over a wide river. A long column of English knights on horseback and foot "
                 "soldiers crosses a long, narrow wooden bridge two abreast, slowly, packed tight, the column stretching "
                 "back onto the far bank; a grim stone castle on a black crag in the distance. Slow lateral camera move along "
                 "the bridge, high angle. Sound: hooves on timber, the creak of the bridge, a river.", WE),
    "w_charge": (124, 7501, "[Shot 5] Mid-morning haze. A mass of Scottish spearmen charges straight toward the camera across "
                 "soft green ground at the foot of a wooded crag, very long spears levelled, roaring; William Wallace runs at "
                 "their front with his sword raised. Turf and mud fly. Camera low, tracking backward fast. No blood. Sound: "
                 "a war cry, running feet.", WW),
    "w_knight": (124, 7601, "[Shot 6] Inside a small dim stone church in a forest, candlelight and a shaft of daylight. "
                 "William Wallace kneels, head bowed; an older grey-bearded nobleman in mail and a plain green surcoat slowly "
                 "lowers the flat of his sword onto Wallace's shoulder, then lifts it; the watching men stand still. Very "
                 "slow push in. Silent and solemn. Sound: a quiet church, a candle flame.", WW),
    "e_archers": (124, 7701, "[Shot 7] A summer battlefield in haze. A long line of English archers draws tall longbows and "
                  "looses together high into the sky; the arrows leap away; behind them a crowned king on horseback in mail "
                  "under the red royal banner with three gold lions. Slow push in along the line. Sound: bowstrings, a "
                  "rushing hiss of arrows.", WEB),
    "e_arrows": (124, 7801, "[Shot 8] Looking up from inside a dense ring of Scottish spearmen, past their very long upright "
                 "spears, at a dark sky full of arrows falling toward them; the spearmen hunch and brace. Slow motion. No "
                 "blood. Sound: the rising whistle of arrows, wind.", WW.replace("There are no flags or banners. ", "There are no flags or banners and Wallace is not in this shot. ")),
    "w_forest": (124, 7901, "[Shot 9] A cold rainy day in a dark ancient forest. A small band of worn, mud-stained Scots with "
                 "spears on their shoulders walk away from the camera up a wet forest track, William Wallace at their head "
                 "in a plain brown cloak; rain falls through the mist between the trees. The camera follows slowly. Sound: "
                 "rain, footsteps in mud.", WW),
    "w_capture": (124, 8001, "[Shot 10] Night outside a small stone farmhouse, torchlight, rain-wet ground. Armed men in mail "
                  "and kettle hats seize William Wallace and wrestle his arms behind his back as he struggles against them, "
                  "furious; a man holds a torch high. Handheld camera. No blood, no weapons drawn. Sound: shouting, rain, a "
                  "struggle.", WW),
    "w_london": (124, 8101, "[Shot 11] An overcast day in a narrow medieval London street beside a great stone hall. William "
                 "Wallace, bareheaded and dirty, his hands bound with rope, walks steadily toward the camera, led by English "
                 "soldiers in mail and kettle hats who hold back a jeering crowd of Londoners in plain wool hoods. He looks "
                 "straight ahead, unbowed. The camera tracks slowly backward. No flags. Sound: a jeering crowd.", WL),
    # retake: w_london grew a Victorian street lamp on a bracket, drainpipes and chimney pots on the hall (modern
    # objects); the new keyframe (prompts/wallace_london2.txt) is a street of timber-framed houses
    "w_london2": (124, 8102, "[Shot 11] An overcast day in a narrow medieval London street of timber-framed houses with "
                  "wooden shutters, a plain grey stone hall beyond. William Wallace, bareheaded and dirty, his hands bound "
                  "with rope, walks steadily toward the camera, led by English soldiers in mail and kettle hats who hold back "
                  "a jeering crowd of Londoners in plain wool hoods. He looks straight ahead, unbowed. The camera tracks "
                  "slowly backward. Sound: a jeering crowd.", WL),
}

if __name__ == "__main__":
    OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
    REMOTE = os.environ.get("REMOTE", "/home/nathanaelguitar/fasth3_wallace")
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TAKES)
    for name in only:
        frames, seed, body, world = TAKES[name]
        assert (frames - 5) % 17 == 0 and 124 <= frames <= 345, name
        prompt = " ".join(("integrated_multimodal_description: " + VERT + body + " " + world).split())
        open(os.path.join(OUT, name + ".yaml"), "w").write(
            TEMPLATE.format(prompt=prompt, seed=seed, frames=frames, name=name, out=REMOTE))
        print(name, frames, seed)
