#!/usr/bin/env python3
"""FastH3 run configs for the revenge short ("They burned his village. He came back with an army.").
Usage: gen_yaml_revenge.py OUTDIR [take1,take2,...]  -> OUTDIR/<take>.yaml, and prints queue lines
        "<take> <first|-> <last|->" for runner.sh (keyframes live in OUTDIR/kf/, 768x1344).

Team colours are the whole point of the world blocks, so each block names ONE side only:
  HERO   deep royal-blue surcoats and banners with a single GOLD lion rampant (the studio logo, the
         game's player banner img/herald_lion.png). Never mentions red.
  RAID   red cloaks/surcoats and red banners with THREE gold lions (img/herald_lions3.png). Never
         mentions blue.
  CIVIL / ASH / TRAIN  no soldiers or heraldry at all (the boy carries the blue banner only as a prop
         described in the shot itself).
No shot has arrows in flight (the backwards-arrow failure mode never comes up).
"""
import os, sys

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
FILM = "Live-action 35mm film, photorealistic, fine film grain, anamorphic lens, shallow depth of field."
W = {
    "CIVIL": f"{FILM} A small English village in the 1360s. Ordinary villagers in simple undyed wool and linen; no soldiers, no armour, "
             "no banners, no weapons. No text, no modern objects.",
    "RAID": f"{FILM} England in the 1360s. The raiders wear red cloaks and red surcoats with three gold lions over mail and steel "
            "helmets, and carry red banners with three gold lions. No text, no modern objects, no blood, no gore.",
    "ASH": f"{FILM} England in the 1360s, a burned village at a grey dawn; no soldiers, no people but the boy. No text, no modern "
           "objects, no blood.",
    "TRAIN": f"{FILM} England in the 1370s, a lone young man in plain linen and wool; no armour, no banners. No text, no modern objects.",
    "HERO": f"{FILM} England in the 1380s. Every soldier wears a deep royal-blue surcoat with a single gold lion rampant over mail and "
            "plate and a steel helmet; every banner is deep royal blue with a single gold lion rampant. No text, no modern objects.",
}
VERT = "Vertical 9:16 portrait composition for a phone screen, tall frame, subject centred. "
WARM = " Warm amber light, rich cinematic colour."

# name: (frames, seed, world, first keyframe, last keyframe, warm suffix, shot text)
TAKES = {
    "r_village": (141, 31101, "CIVIL", "kf_village_dusk.png", None, True,
        "[Shot 1] Dusk in a small thatched English village, slow push in. The eight-year-old boy in an oatmeal wool tunic walks toward "
        "the camera down the muddy lane guiding four white sheep with a hazel stick; behind him his father hammers glowing iron at the "
        "open forge, sparks rising, chimney smoke drifting into the amber sky. Peaceful, gentle. Sound: sheep bleating, a hammer ringing "
        "on an anvil, evening birds."),
    "r_forge": (141, 31201, "CIVIL", "kf_forge.png", None, True,
        "[Shot 2] Inside the open village forge at dusk, slow push in. The bearded blacksmith strikes the glowing iron on the anvil twice, "
        "sparks fly, then he looks down at his young son beside him and smiles; the boy smiles back up at him. Warm firelight. Sound: a "
        "hammer ringing on the anvil, the crackling forge."),
    "r_riders": (141, 31301, "RAID", "kf_riders.png", None, False,
        "[Shot 3] Low angle, slow motion. The mounted raiders in red cloaks gallop straight toward and past the camera down the hillside, "
        "torches streaming flame, red banners with three gold lions snapping in the wind, mud flying from the hooves. Ominous dusk, cold "
        "blue sky and orange torchlight. Sound: thundering hooves, a war horn."),
    "r_burning": (141, 31401, "RAID", None, None, False,
        "[Shot 4] Night. Wide shot of a small village of thatched cottages engulfed in roaring orange flames, burning thatch collapsing, "
        "embers swirling up into the black sky; mounted raiders in red cloaks ride past in silhouette against the fire holding torches. "
        "Slow push in. Sound: roaring fire, hooves, distant shouts."),
    "r_cart": (141, 31501, "RAID", "kf_cart.png", None, False,
        "[Shot 5] Night, close-up at ground level under a wooden cart. The boy lies hidden in the mud, trembling, staring out, tears "
        "running down his dirty cheeks, orange firelight flickering across his face; out of focus behind him horses' hooves pass and a "
        "cottage burns. He holds his breath. Sound: crackling fire, hooves passing close, his shaky breathing."),
    "r_father": (141, 31601, "RAID", None, None, False,
        "[Shot 6] Night, seen from far away through drifting smoke. In front of a burning village forge a burly bearded blacksmith in a "
        "leather apron stands his ground holding a smith's hammer as a raider on horseback in a red cloak rides past him; the blacksmith "
        "staggers, sinks to his knees and falls forward into the smoke, a dark silhouette against the flames. No blood, no wounds shown. "
        "Slow motion. Sound: roaring fire, a horse, a muffled cry."),
    # (Codex's moderation blocks any still of the boy kneeling in the ruins, so the find is an insert on his hands)
    "r_ashes": (141, 31701, "ASH", "kf_ashes_hands.png", None, False,
        "[Shot 7] Grey cold dawn, tight close-up looking down at ash. The small hands lift the folded blue cloth out of the grey ash; ash "
        "slides off it and it falls open, revealing the embroidered gold lion rampant on the deep-blue banner. Very slow push in, "
        "desaturated, solemn. Sound: wind, soft crackle of embers."),
    "r_oath": (141, 31801, "ASH", "kf_oath.png", None, False,
        "[Shot 8] Grey dawn, ash falling like snow, tight close-up, very slow push in. The soot-streaked boy clutches the scorched blue "
        "banner with the gold lion against his chest; his jaw tightens and his eyes harden with resolve. He does not cry. Sound: wind."),
    "r_training": (141, 31901, "TRAIN", "kf_training.png", None, False,
        "[Shot 9] Heavy rain, a muddy farmyard, cold grey light. The young man of nineteen with soaked dark-brown hair and a soaked linen "
        "shirt swings a wooden practice sword two-handed into a straw-padded post again and again, mud splashing, rain streaming down, "
        "relentless. Medium shot, slow push in. Sound: pouring rain, the thud of the wooden blade on the post, his hard breathing."),
    "r_hero": (141, 32001, "HERO", "kf_hero.png", None, True,
        "[Shot 10] Overcast morning with low golden sun, slow push in. The bearded man in mail and a deep royal-blue surcoat with a gold "
        "lion rampant rides a dark warhorse at a slow walk toward the camera at the head of an army; behind him rows of knights and "
        "soldiers in the same blue surcoats and many tall blue banners with the gold lion stream in the wind. Grave, resolute. Sound: "
        "hooves, jingling mail, wind in the banners."),
    "r_army": (141, 32101, "HERO", "kf_army.png", None, True,
        "[Shot 11] Dawn, low angle from the misty valley floor. The army in blue surcoats under dozens of tall blue banners with gold "
        "lions crests the ridge and marches down toward the camera, a lone rider in front. Epic, grave. Sound: marching feet, drums, a "
        "distant horn."),
    "r_keep": (141, 32201, "RAID", "kf_keep.png", None, False,
        "[Shot 12] Night, slow motion. The red banner with three gold lions hanging from the gallery of the burning timber hall catches "
        "fire: flames climb the cloth, it blackens and burns, embers swirl, and it tears loose and falls. No people. Sound: roaring fire, "
        "cracking timber."),
}
# second seeds for the risky takes
for base, n in [("r_father", 2), ("r_ashes", 2), ("r_riders", 2), ("r_burning", 2)]:
    for i in range(2, n + 1):
        t = list(TAKES[base]); t[1] += i - 1; TAKES[f"{base}_{chr(96 + i)}"] = tuple(t)

TEMPLATE = """generator:
  model_path: /home/nathanaelguitar/Downloads/FastH3-local
  engine:
    num_gpus: 1
    use_fsdp_inference: false
    parallelism:
      tp_size: 1
      sp_size: 1
    offload:
      dit: false
      dit_layerwise: false
      text_encoder: true
      vae: true
      pin_cpu_memory: true
      lazy_module_load: true
    compile:
      enabled: false
      vae_enabled: true
  pipeline:
    experimental:
      attention_backend: VIDEO_SPARSE_ATTN_H3
      VSA_sparsity: 0.9
      VSA_tile_size: 64
      inference_torch_compile: true
      vae_parallel_decode: true
      vae_parallel_decode_strategy: gather
request:
  prompt: >-
    {prompt}
  negative_prompt: ""
  sampling:
    seed: {seed}
    height: 1344
    width: 768
    num_frames: {frames}
    fps: 24
    num_inference_steps: 5
    guidance_scale: 1.0
    batch_cfg: false
  output:
    output_path: {out}/out/{name}/
    save_video: true
    return_frames: false
"""

only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TAKES)
for name in only:
    frames, seed, world, first, last, warm, body = TAKES[name]
    assert (frames - 5) % 17 == 0 and frames <= 345, name
    prompt = " ".join(("integrated_multimodal_description: " + VERT + body + (WARM if warm else "") + " " + W[world]).split())
    with open(os.path.join(OUT, name + ".yaml"), "w") as f:
        f.write(TEMPLATE.format(prompt=prompt, seed=seed, frames=frames, name=name, out=os.path.abspath(OUT)))
    print(name, first or "-", last or "-")
