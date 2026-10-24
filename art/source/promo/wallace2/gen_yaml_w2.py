#!/usr/bin/env python3
"""FastH3 yaml configs for "Wallace: what came after the legend" (renders: runner.sh + ../chess/fl2va.py on the Spark).
Usage: gen_yaml_w2.py OUTDIR [take1,take2,...]  -> OUTDIR/<take>.yaml   (REMOTE, default ~/fasth3_w2, is where they render)

Every take is new for this Short (nothing from the 2026-10-17 Wallace Short) and first-frame anchored on a Codex
keyframe (prompts/, keys/<take>.png). One side per shot; the world blocks describe only what IS in frame (no negative
prompt here, and naming a thing summons it). Wallace has the same look as the Wallace Short (prompts/_wallace.txt).
Colours follow the game: the English archers in red under Edward I's banner (red, three gold lions) at Falkirk; no
flags at Stirling Bridge; Bruce's royal banner (gold, red lion rampant) only at Bannockburn.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "chess"))
from gen_yaml import TEMPLATE

def film(place): return (f"Live-action 35mm film, photorealistic, {place}, fine film grain, anamorphic lens, shallow depth of "
                         "field. Mail armour, padded jackets, plain wool clothing. No text, no modern objects, no blood. One "
                         "single continuous shot, no cuts.")
WW = ("William Wallace is a tall Scot of about 27 with shoulder-length dark-brown hair and a short beard, in mail over a "
      "padded jacket and a plain dark-brown surcoat, with a long straight sword. The Scots with him wear drab padded "
      "jackets and plain wool and carry very long wooden spears. There are no flags or banners. ")
WE = "The English wear mail and plain muted surcoats, great helms and kettle hats; there are no flags or banners. "
WEB = ("The English longbowmen wear deep red wool tunics and red padded jackets with steel caps; the only banner is the "
       "deep red royal banner with three gold lions. ")
WSB = ("The Scots wear drab padded jackets, mail and steel caps and carry very long wooden spears; the only banner is the "
       "gold royal banner of Scotland with one red lion rampant. ")
VERT = "Vertical 9:16 portrait composition for a phone screen, tall frame. "

# name: (frames, seed, body, world)   frames = 17n+5, FL2VA needs 124..345 (124 = 5.2 s at 24 fps)
TAKES = {
    "w2_hook": (124, 8101, "[Shot 1] Dusk on a black crag above a wide misty river valley. William Wallace stands alone at "
                "the edge, seen from low behind and to the side, the wind tearing at his hair and surcoat, looking down at a "
                "long narrow wooden bridge far below; he slowly lifts his long sword and grips it. A cold burning orange sky. "
                "Slow push in. Sound: strong wind.", WW + film("Scotland in 1297")),
    "w2_rise": (124, 8201, "[Shot 2] Early morning mist in a Scottish glen. William Wallace stands on a rock above a crowd of "
                "Scots with very long spears and points his sword south; the men below raise their spears and roar. Camera "
                "low among the crowd, slow push in toward him. Sound: a roar of men, wind.", WW + film("Scotland in 1297")),
    "s_bridge": (124, 8301, "[Shot 3] Morning mist over a wide river, seen from high on a crag. A long column of English "
                 "knights and foot soldiers crosses a very long narrow wooden bridge two abreast, packed tight; the head of "
                 "the column spreads out on flat green ground on the near bank; a stone castle on a black crag far away. "
                 "Slow push in and tilt down toward the bridgehead. Sound: hooves on timber, a river.", WE + film("Scotland in 1297")),
    "s_wait": (124, 8401, "[Shot 4] Morning haze at the wooded foot of a steep crag. William Wallace and a young clean-shaven "
               "nobleman in mail and a plain grey surcoat crouch side by side in the bracken among hidden spearmen, watching "
               "the distance; Wallace slowly raises his hand, holding the men back; their eyes narrow. Very slow push in. "
               "Silent tension. Sound: wind in bracken, a distant river.", WW + film("Scotland in 1297")),
    "f_horse": (124, 8501, "[Shot 5] A hazy summer morning on a battlefield. English mounted knights in mail charge into a "
                "dense ring of Scottish spearmen whose very long spears are levelled outward like a hedge; a warhorse rears "
                "up in front of the spear points and its knight is thrown back; the ring holds and the spearmen shout. Camera "
                "low beside the spear hedge. No blood. Sound: hooves, horses screaming, shouting, wood cracking.",
                "The English knights wear mail and plain muted surcoats; there are no flags. The Scots wear drab padded jackets "
                "and steel caps. " + film("Scotland in 1298")),
    "f_bows": (124, 8601, "[Shot 6] Hazy summer morning. A long line of English longbowmen in deep red tunics draws together "
               "and looses high into the sky; the arrows leap away; behind them a crowned king on horseback under the red "
               "royal banner with three gold lions watches. Camera low, slow push along the line. Sound: bowstrings, a rushing "
               "hiss of arrows.", WEB + film("Scotland in 1298")),
    "w2_taken": (124, 8701, "[Shot 7] Night outside a small stone farmhouse, torchlight and deep shadow. Soldiers in mail with "
                 "torches seize William Wallace in the doorway and pull his arms behind him; he does not struggle, his face "
                 "calm and defiant; a hooded knight in a dark cloak stands apart in the shadows and turns away. Slow push in. "
                 "No blood. Sound: crackling torches, scuffling boots.",
                 "William Wallace is a tall Scot of about 27 with shoulder-length dark-brown hair and a short beard, in a plain "
                 "shirt and cloak. There are no flags. " + film("Scotland in 1305")),
    "w2_hall": (124, 8801, "[Shot 8] A vast cold stone hall with high windows, grey daylight. William Wallace stands alone in "
                "the centre, hands bound with rope in front of him, head high, staring straight ahead without fear; rows of "
                "nobles and judges in rich robes sit in shadow around him. Very slow push in on his face. Silent, solemn. "
                "Sound: a murmur, footsteps echoing.",
                "William Wallace is a tall Scot of about 27 with shoulder-length dark-brown hair and a short beard, in a plain "
                "worn shirt. There are no flags. " + film("London in 1305")),
    "b_dawn": (124, 8901, "[Shot 9] Dawn mist over a boggy plain. A dense block of Scottish spearmen advances toward the "
               "camera with very long spears levelled; above them the gold royal banner with a red lion rampant catches the "
               "first sunlight and streams in the wind. Camera low, tracking slowly backward. Triumphant. Sound: marching "
               "feet, a war cry, wind.", WSB + film("Scotland in 1314")),
}

if __name__ == "__main__":
    OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
    REMOTE = os.environ.get("REMOTE", "/home/nathanaelguitar/fasth3_w2")
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TAKES)
    for name in only:
        frames, seed, body, world = TAKES[name]
        assert (frames - 5) % 17 == 0 and 124 <= frames <= 345, name
        prompt = " ".join(("integrated_multimodal_description: " + VERT + body + " " + world).split())
        open(os.path.join(OUT, name + ".yaml"), "w").write(
            TEMPLATE.format(prompt=prompt, seed=seed, frames=frames, name=name, out=REMOTE))
        print(name, frames, seed)
