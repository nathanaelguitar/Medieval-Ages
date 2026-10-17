#!/usr/bin/env python3
"""FastH3 yaml configs for the Bannockburn short (renders: runner.sh + ../chess/fl2va.py on the Spark).
Usage: gen_yaml_bannockburn.py OUTDIR [take1,take2,...]  -> OUTDIR/<take>.yaml
(the configs point at $REMOTE, default /home/nathanaelguitar/fasth3_bannockburn, where the Spark renders them)

One side per shot (the chess lesson: a world block naming both sides bleeds colours and invents cuts).
Both sides are red and gold here, so the FIELD is the discriminator: the Scots' royal banner is GOLD with
ONE red lion rampant; the English royal banner is RED with THREE gold lions. Only the kings and their
banners carry the arms. No saltires (no evidence for saltire flags in 1314; see script.md).
Every take is first-frame anchored on a Codex keyframe (prompts/), s_axe also on a last frame.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "chess"))
from gen_yaml import TEMPLATE

FILM = ("Live-action 35mm film, photorealistic, Scotland in the year 1314, fine film grain, anamorphic lens, shallow depth "
        "of field. Mail armour, cloth surcoats, no plate armour. No text, no modern objects, no blood. One single continuous "
        "shot, no cuts.")
WS = ("The Scottish royal banner is gold-yellow with one red lion rampant inside a thin red border. The Scottish spearmen "
      "wear drab padded jackets and steel caps and carry very long wooden spears. " + FILM)
WE = ("The English royal banner is deep red with three gold lions. The English knights wear mail and plain muted surcoats "
      "on big warhorses. " + FILM)
WN = FILM
VERT = "Vertical 9:16 portrait composition for a phone screen, tall frame. "

# name: (frames, seed, body, world)   frames = 17n+5, FL2VA needs 124..345 (124 = 5.2 s at 24 fps)
TAKES = {
    "e_castle": (124, 5101, "[Shot 1] Dawn. A grim medieval stone fortress on a huge black crag rises above a flat misty plain; "
                 "low mist drifts slowly across the marshy ground below, a river glints, crows wheel over the walls. Very slow "
                 "push in toward the castle. Silent, ominous. Sound: wind, distant crows.", WN),
    "e_host": (124, 5201, "[Shot 2] A long column of the English army marches along a dusty road toward and past the camera: "
               "mounted knights on big warhorses at the head, the red royal banner with three gold lions streaming above them, "
               "endless ranks of foot soldiers behind. Camera low, slow pan with the column. Sound: hooves, marching feet, "
               "clinking mail.", WE),
    "s_bruce": (124, 5301, "[Shot 3] At the edge of a wood in the late golden sun, the Scottish king on a small grey palfrey "
                "turns his head and looks hard toward the right of frame, at something approaching; his horse shifts its weight; "
                "the gold circlet on his helmet catches the light. Slow push in. Mouth closed. Sound: a horse snorting, wind in "
                "the trees.", WS),
    "e_bohun": (124, 5401, "[Shot 4] High-speed slow motion, camera low at ground level. A single knight in a flat-topped great "
                "helm on a big warhorse gallops straight at the camera, his long lance lowered, turf and dust flying from the "
                "hooves. Sound: thundering hooves.", WN),
    "s_axe": (124, 5501, "[Shot 5] Slow motion. The Scottish king on his small grey palfrey grips his battle axe, turns his horse "
              "sharply aside to the left as something rushes past on the right, then rises in his stirrups and lifts the axe high "
              "above his head for a downward blow. Camera steady. No blood. Sound: hooves, a sharp breath, the whoosh of the axe.", WS),
    "s_kneel": (124, 5601, "[Shot 6] Dawn mist. The ranks of Scottish spearmen kneeling in prayer slowly rise to their feet "
                "together, lifting their very long spears, and begin to step forward; the royal banner with the red lion rampant "
                "on gold sways above them in the first sunlight. Slow push in. Sound: wind, the shuffle of many feet, a low murmur.", WS),
    "s_spears": (124, 5701, "[Shot 7] The front of the Scottish schiltron advances steadily straight toward the camera in step, "
                 "shoulder to shoulder, a dense hedge of long levelled spears reaching toward the lens. Camera slowly tracks "
                 "backward in front of them. Grim faces, mouths closed. Sound: marching feet, a war cry in the distance.", WS),
    "e_bog": (124, 5801, "[Shot 8] On a boggy stream bank, English knights' warhorses flounder in black mud and water, rearing "
              "and stumbling, riders struggling to stay mounted, lances swaying, the red banner with three gold lions tilting in "
              "the haze behind. Slow motion. No blood. Sound: horses whinnying, splashing mud, shouting.", WE),
    "e_flee": (124, 5901, "[Shot 9] The English king in a red surcoat with three gold lions and his bodyguard of knights gallop "
               "away from the camera into the smoke and haze across the marshy plain, mud flying from the hooves. Camera static, "
               "they shrink into the distance. Sound: galloping hooves fading.", WE),
    # retakes: e_flee grew St George's-cross flags from 1.5 s (not prompted; kept off screen), e_bog splashed
    # yellow blobs of mud; the only flag allowed is named, and the mud is named dark brown
    "e_flee2": (124, 5902, "[Shot 9] The English king in a red surcoat with three gold lions and his bodyguard of knights gallop "
                "away from the camera into the smoke and haze across the marshy plain, dark brown mud flying from the hooves. "
                "Camera static, they shrink into the distance. There are no flags or banners anywhere in the shot. Sound: "
                "galloping hooves fading.", WN),
    "e_bog2": (124, 5802, "[Shot 8] On a boggy stream bank, English knights' warhorses flounder in black mud and dark water, "
               "rearing and stumbling, riders struggling to stay mounted, lances swaying, dark brown mud splashing; the one red "
               "banner with three gold lions tilts in the haze behind. Slow motion. No blood. Sound: horses whinnying, splashing "
               "mud, shouting.", WE),
    "s_banner": (124, 6001, "[Shot 10] Sunrise over the smoking plain after the battle. The Scottish standard-bearer on the low "
                 "rise lifts the royal banner of gold with the red lion rampant high; it unfurls and streams in the wind against "
                 "the glowing sky; the spearmen below raise their spears. Slow push in, low angle. Sound: wind in the cloth, a "
                 "distant cheer.", WS),
    # the tie-in: the game's stylised blue Scotland team (the user's art, art/source/heraldry/scottish_banner_golden_hour.png), not history
    "g_scots": (124, 6101, "[Shot 11] Golden hour. The banner bearer and the soldiers in blue surcoats march slowly forward "
                "toward the camera; the great gold banner with the red lion rampant ripples in the wind; the blue and white "
                "flags behind them stream. Slow push in. Sound: wind in the cloth, marching feet.", WN.replace("Scotland in the year 1314", "medieval Scotland")),
}

if __name__ == "__main__":
    OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
    REMOTE = os.environ.get("REMOTE", "/home/nathanaelguitar/fasth3_bannockburn")
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TAKES)
    for name in only:
        frames, seed, body, world = TAKES[name]
        assert (frames - 5) % 17 == 0 and 124 <= frames <= 345, name
        prompt = " ".join(("integrated_multimodal_description: " + VERT + body + " " + world).split())
        open(os.path.join(OUT, name + ".yaml"), "w").write(
            TEMPLATE.format(prompt=prompt, seed=seed, frames=frames, name=name, out=REMOTE))
        print(name, frames, seed)
