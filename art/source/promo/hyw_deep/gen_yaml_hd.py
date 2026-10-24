#!/usr/bin/env python3
"""FastH3 yaml configs for "The Hundred Years' War, deeper" (renders: runner.sh + ../chess/fl2va.py on the Spark).
Usage: gen_yaml_hd.py OUTDIR [take1,...]  -> OUTDIR/<take>.yaml   (REMOTE, default ~/fasth3_hd)

Every take is new (nothing from the HYW or longbow Shorts), first-frame anchored on a Codex keyframe (prompts/).
England red under the three gold lions; France blue with gold fleurs-de-lis: FRANCE ANCIENT (strewn) in 1346,
FRANCE MODERN (three lis) from 1415. Joan's standard is white with gold lis and no lettering. The guns (b_guns,
x_castillon) are the Formigny/Castillon beat (the owner lifted the no-guns rule for this episode on 2026-10-20).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "chess"))
from gen_yaml import TEMPLATE

def film(place, year): return (f"Live-action 35mm film, photorealistic, {place} in the year {year}, fine film grain, anamorphic "
                               "lens, shallow depth of field. No text, no modern objects, no blood. One single continuous shot, no cuts.")
EN = "English longbowmen in deep red wool tunics and red padded jackets over mail shirts, steel caps, tall yew longbows. "
LIONS = "The only English banner is deep red with three gold lions. "
FA = ("French knights in mail and steel plates with royal blue surcoats and horse trappers strewn with small gold "
      "fleurs-de-lis; the only banner is royal blue strewn with small gold fleurs-de-lis. ")
FM = ("French soldiers in steel plate armour with royal blue tabards bearing three large gold fleurs-de-lis; every French "
      "banner is royal blue with three large gold fleurs-de-lis. ")
VERT = "Vertical 9:16 portrait composition for a phone screen, tall frame. "

TAKES = {
    "h_claim": (124, 9101, "[Shot 1] A great stone hall lit by tall windows and candles. A young English king with a gold "
                "crown, a short golden beard and a red surcoat with three gold lions stands at the head of a long table, "
                "slowly raises a second gold crown in his hand and stares at it, then looks up, hard and ambitious; lords "
                "watch from the shadows. Slow push in. Sound: a quiet hall, a crackling fire.", LIONS + film("England", 1337)),
    "c_ridge2": (124, 9201, "[Shot 2] Late afternoon after a thunderstorm on a green ridge. Down a long line of English "
                 "longbowmen who all draw to the ear together, bows bending in unison, and loose; the arrows fly out over "
                 "the valley toward French knights in blue far below. Camera low at the end of the line, slow push. Sound: "
                 "creaking bows, the snap of hundreds of strings, a rushing hiss.", EN + LIONS + film("France", 1346)),
    "c_fall": (124, 9301, "[Shot 3] Evening under storm clouds. French mounted knights in blue trappers charge uphill toward "
               "the camera under a dense rain of falling arrows; arrows thud into shields and grass; in front a horse "
               "stumbles to its knees and its knight lurches forward; the charge falters. Camera very low in the grass. No "
               "blood. Sound: thundering hooves, the hiss of arrows, horses screaming.", FA + film("France", 1346)),
    "a_mud2": (124, 9401, "[Shot 4] A grey rainy morning on a ploughed field of deep brown mud. Close behind a French man-at-arms "
               "in full plate sunk to his knees, dragging one leg forward; ahead, ranks of men in plate struggle through the "
               "mud toward a far line of stakes; rain falls. Camera low, slow push forward behind him. No blood. Sound: rain, "
               "squelching mud, clanking armour, heavy breathing.", FM + film("France", 1415)),
    "f_lost": (124, 9451, "[Shot 4b] Dusk after a lost battle, cold rain. A torn, muddied royal blue banner with three gold "
               "fleurs-de-lis lies trampled in the mud of an empty battlefield beside its broken lance and a dented steel helmet; "
               "rain falls on it and the wind lifts one corner of the cloth. Slow push in, low. No people. Sound: rain, wind.",
               film("France", 1428)),
    "j_joan": (124, 9501, "[Shot 5] Morning before the walls of a besieged medieval city. Joan of Arc, a slim young woman of "
               "about seventeen with short dark hair, bareheaded, in polished plate armour on a white horse, raises her long "
               "white standard strewn with small gold fleurs-de-lis and urges the soldiers behind her forward; they surge "
               "after her. Camera low in front of her, slow push up. Heroic, luminous. Sound: a rising cheer, hooves, wind "
               "in the banner.", FM + film("France", 1429)),
    "g_muster": (124, 9601, "[Shot 6] A cold bright morning on a green plain. Ranks upon ranks of French heavy cavalry in "
                 "complete polished plate on armoured horses with blue trappers, lances upright in perfect order; down the "
                 "line the lances lower together. Camera low at the end of the front rank, slow lateral move. Power, "
                 "discipline. Sound: horses snorting, harness, a trumpet.", FM + film("France", 1450)),
    "b_guns": (124, 9701, "[Shot 7] An open spring field. Two long bronze field guns on wooden carriages; a French gunner "
               "touches a glowing linstock to the touch-hole and the gun fires with a bright flash, recoils, and a great "
               "billow of white smoke rolls across the field; a grey-bearded master gunner in a dark gown watches. Camera "
               "low beside the guns. Sound: a deep boom, the gun carriage jolting, shouting.", FM + film("France", 1450)),
    "x_castillon": (124, 9801, "[Shot 8] A hot summer day inside a fortified camp. Behind an earthen rampart with a timber "
                    "palisade, a long line of bronze guns fires one after another in a rolling line of flashes and thick "
                    "white smoke out over the ditch; French gunners in blue tabards reload. Camera low behind the guns, slow "
                    "lateral move. No blood. Sound: rolling booms, shouts.", FM + film("France", 1453)),
    "x_calais": (124, 9901, "[Shot 9] Dusk over the grey stone walls and towers of a port town above a dark sea. On the highest "
                 "tower the deep red banner with three gold lions stirs in a cold wind; a lone sentry in red on the wall "
                 "looks out to sea. Slow push in. Melancholy. Sound: wind, waves, gulls.", LIONS + film("Calais, France", 1453)),
}

if __name__ == "__main__":
    OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
    REMOTE = os.environ.get("REMOTE", "/home/nathanaelguitar/fasth3_hd")
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TAKES)
    for name in only:
        frames, seed, body, world = TAKES[name]
        assert (frames - 5) % 17 == 0 and 124 <= frames <= 345, name
        prompt = " ".join(("integrated_multimodal_description: " + VERT + body + " " + world).split())
        open(os.path.join(OUT, name + ".yaml"), "w").write(
            TEMPLATE.format(prompt=prompt, seed=seed, frames=frames, name=name, out=REMOTE))
        print(name, frames, seed)
