#!/usr/bin/env python3
"""Writes the Codex image prompts for the Cavalier and the Gendarme (Imperial Phase 1 knight line): four A-pose rider views and
four side/front/back horse views per key, blue team only (red views by red_views.py).
    python3 art/source/cavalier/gen_prompts.py      # -> art/source/{cavalier,gendarme}/prompts/*.txt"""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TAIL_R = """
The lance and the shield are NOT in this image: BOTH HANDS ARE EMPTY, open, fingers relaxed (gauntlets where the harness has them). No lance, no spear, no shield, no weapon in hand, no cloak, no horse. NO sword and NO scabbard (nothing on the hips but a plain brown belt).

POSE AND FRAMING (match the attached A-POSE reference image exactly): a rigging A-pose, standing straight, feet a little apart and flat on the ground, arms straight and held out and down at about 45 degrees from the body, palms facing down/back, head level, looking straight ahead. Whole figure visible from the top of the helm (and plume) to the soles of the boots, centred, the same size and position in the frame as the reference (leave headroom for the plume), plain flat mid-grey studio background with a soft floor shadow, soft even studio light, orthographic-looking camera at chest height (no top-down angle). Photoreal pre-rendered 3D game-character look, the same render style as the reference. Slim, tall, adult proportions (about 7.5 heads tall).

NO text, NO letters, NO labels, NO watermark, no blood, no scenery, no heraldry, no pattern on any cloth.
Use your image generation tool to create ONE image and save it in the current working directory under the exact file name given below. Portrait 1024x1536.
"""
RIDER = {
 "cavalier": """SUBJECT: a mounted knight of about 1350-1400, standing on foot WITHOUT his horse, in a HEAVIER HARNESS than the attached A-POSE reference knight (who is in mail only): keep the FULL MAIL HAUBERK, mail sleeves and mail skirt visible, and ADD polished PLATE ARMOUR OVER THE MAIL: a steel BREASTPLATE (globose, plain) under a short split team-coloured SURCOAT is NOT used; instead plate PAULDRONS (pauldrons with a lame), REREBRACES and VAMBRACES on both arms with plate COUTERS at the elbows, steel GAUNTLETS (hourglass), plate CUISSES, POLEYNS (knee cops) and GREAVES on the legs over the mail, steel sabatons; a plain rounded SALLET-style open-faced steel helm with a short brim and a small RIDGED CREST on top (a low fan-shaped crest of PLAIN SOLID ROYAL BLUE cloth/feather fixed along the crown, about 8 cm tall), the face visible. A short split tunic skirt of mail shows below the breastplate to mid-thigh. The ONLY coloured thing is the small crest (plain solid flat royal blue); steel, mail and leather are neutral with no blue and no red. Weathered real polished-but-used steel, brown leather straps. Look: """ ,
 "gendarme": """SUBJECT: a French man-at-arms (gendarme) of about 1450-1500 standing on foot WITHOUT his horse, in a COMPLETE FULL WHITE HARNESS, FULL POLISHED STEEL from head to foot like the attached plate man-at-arms reference: a CLOSED ARMET / visored sallet-and-bevor HELM with a horizontal visor slit and breath holes (face NOT visible, visor DOWN), fluted globose BREASTPLATE with a fauld and tassets of lames, large fluted PAULDRONS with lames, full plate REREBRACES, couters, VAMBRACES, steel GAUNTLETS, plate cuisses, fluted poleyns, greaves, steel sabatons, a short MAIL SKIRT showing between the tassets and cuisses. NO surcoat, NO tabard, NO cloth anywhere on the body except a TALL FEATHER PLUME on the crown of the helm: a big curved bunch of ostrich feathers rising about 25 cm above the helm and curving back, in PLAIN SOLID FLAT ROYAL BLUE. The plume is the ONLY coloured thing (plain solid flat royal blue); all steel is bright polished white-silver, mail dark, leather brown, none of it blue or red. Clean bright steel with light wear. Look: """,
}
HORSE = {
 "cavalier": """Subject: a medieval knight's warhorse, about 1380, with NO RIDER: an athletic courser (the same horse as the attached reference: bay, black mane and tail, long clean slender legs, small hooves), now in LIGHT HORSE BARDING over the cloth: a steel CHAMFRON (a plain steel plate protecting the face, with eye holes and two ear cups, a short spike-free plate), a CRINET (a row of overlapping steel lames covering the top of the neck under the mane), over a SHORT CLOTH CAPARISON in PLAIN SOLID FLAT ROYAL BLUE wool that covers the body and hindquarters and falls to just above the knees and hocks (open at the chest, the breast shows a leather strap), the war saddle (tall cantle and pommel, brown leather, empty), stirrups, brown reins. Bare legs below the cloth. No other armour. The caparison is the ONLY coloured cloth (plain solid flat royal blue, no heraldry, no pattern, no trim); steel, leather and coat contain no blue and no red.""",
 "gendarme": """Subject: a FULLY BARDED French war horse of about 1470, with NO RIDER: the same athletic courser as the attached reference (bay, black mane and tail, long clean slender legs, small hooves), now in FULL STEEL HORSE BARDING over a trapper cloth: a full steel CHAMFRON covering the face with ear cups and a small central spike, a CRINET of overlapping steel lames over the whole neck, a big steel PEYTRAL (breast plate) covering the chest and shoulders, steel FLANCHARDS on the flanks beside the saddle, a steel CROUPIERE (rump armour) over the hindquarters, the tail hanging free; between the plates and under them a TRAPPER CLOTH in PLAIN SOLID FLAT ROYAL BLUE wool hanging in soft folds from under the saddle to just above the knees and hocks on both sides; a steel-plated war saddle with a high steel-faced pommel and cantle, empty; stirrups; steel-studded reins. Legs below the knees and hocks bare and clearly visible. The trapper cloth is the ONLY coloured thing (plain solid flat royal blue, no heraldry, no pattern, no trim, no fringe); all the plate is bright polished white-silver steel and the leather and coat contain no blue and no red.""",
}
VIEWS = {"front": "FRONT: the knight faces the camera directly.", "back": "BACK: the knight faces directly away from the camera.",
         "left": "LEFT SIDE: strict profile, the knight faces the LEFT of the frame (his left shoulder toward the camera).",
         "right": "RIGHT SIDE: strict profile, the knight faces the RIGHT of the frame (his right shoulder toward the camera)."}
HVIEWS = {"right": ("strict pure side profile, the horse facing to the RIGHT of the frame", 1), "left": ("strict pure side profile, the horse facing to the LEFT of the frame (the mirror view, its other flank to the camera)", 1),
          "front": ("strict FRONT view, the horse facing the camera directly, standing square", 1), "back": ("strict REAR view, the horse facing directly away from the camera, standing square", 1)}
LOOK = {"cavalier": "the attached steel-captain reference (plate over mail, bascinet-style helm).",
        "gendarme": "the attached PLATE MAN-AT-ARMS reference (fluted full harness, closed helm, mail skirt)."}

for key in ("cavalier", "gendarme"):
    d = os.path.join(ROOT, key, "prompts"); os.makedirs(d, exist_ok=True)
    for v, vt in VIEWS.items():
        name = f"rider_blue_apose_{v}"
        t = RIDER[key] + LOOK[key] + "\n" + TAIL_R + f"\nVIEW: {vt}\nAttached images: the FIRST is the A-POSE reference (pose, framing, background, render style only; ignore its clothing and colours), the SECOND is the ARMOUR LOOK reference (armour style only).\nSave as exactly: {name}.png\nWhen done, print the file path.\n"
        open(os.path.join(d, name + ".txt"), "w").write(t)
    for v, (vt, _) in HVIEWS.items():
        name = f"horse_blue_{v}"
        t = f"""Use your image generation tool to create ONE photoreal image and save it in the current directory as {name}.png (PNG). Square 1024x1024.

{HORSE[key]}

Framing: {vt}, camera level with the horse's shoulder (orthographic-like, no perspective tilt), standing square and still on all four legs with the legs clearly separated, head held naturally, ears forward. The whole horse in frame with margin around it, centred, filling about 80% of the frame. Background: perfectly flat uniform solid magenta #FF00FF everywhere, no floor, no horizon, no cast shadow, no gradient. Even soft studio lighting, no rim light, no magenta reflections on the horse. Photoreal natural detail, NOT cartoon. The attached reference image is the horse, saddle and framing to match; keep the same horse. NO text, NO watermark.
Save as exactly: {name}.png
"""
        open(os.path.join(d, name + ".txt"), "w").write(t)
print("ok")
