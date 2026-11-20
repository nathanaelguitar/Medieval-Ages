#!/usr/bin/env python3
"""Generate the game's combat/work foley with Stable Audio 3 (small-sfx) on the Spark.

Engines (``--engine``), all self-hosted on the Spark:
  sa3        Stable Audio 3 via --model: small-sfx-base (default) or medium-base, both ungated,
             Stability AI Community License (free commercial use under US$1M/yr revenue, register
             at https://stability.ai/community-license, keep the Notice file + "Powered by
             Stability AI"). The post-trained small-sfx / medium repos are gated: once accepted
             on Hugging Face, --model small-sfx|medium (8 steps, cfg 1; cfg only matters on -base).
             Runs in fp32: fp16 gives NaN latents on the GB10 / torch 2.10 stack. Base defaults are
             50 steps, cfg 4, APG on: the model card's cfg 7 overdrives the decoder (clipped,
             hissy output) and a negative prompt makes it explode (latent std ~250 vs 1), so
             --negative is opt-in and cfg > 5 is not recommended.
  tangoflux  declare-lab/TangoFlux (non-commercial research weights; needs the sa3-sfx:tf image).
Candidates from every engine land in the same out/candidates tree (stem tag: none = small-sfx-base,
mb_ = medium-base, tf_ = TangoFlux) and are ranked together in the post stage.

Runs inside the sa3-sfx image (art/pipeline/docker/sfx/Dockerfile) — the exact invocation,
from the repo root on the Mac:

    scp art/pipeline/make_sfx.py spark:~/sfx/make_sfx.py
    ssh spark 'HF_HUB_OFFLINE=1 ~/sfx/run.sh python /work/make_sfx.py gen --out /work/out --seeds 8'
    ssh spark 'HF_HUB_OFFLINE=1 ~/sfx/run.sh python /work/make_sfx.py gen --out /work/out --seeds 8 --model medium-base'
    ssh spark 'HF_HUB_OFFLINE=1 IMG=sa3-sfx:tf ~/sfx/run.sh python /work/make_sfx.py gen --out /work/out --seeds 8 --engine tangoflux'
    ssh spark '~/sfx/run.sh python /work/make_sfx.py post --out /work/out'
    rsync -a --delete spark:~/sfx/out/ art/out/sfx/

The UI / game-event cues (ui_select ... hand_gonne_shot, UI_SOUNDS) replace the beeps index.html used to synthesise. They are their own run, with
their own --out so the main bank's game/ folder is untouched, and pack into audio/ui_bank.js:

    ssh spark 'HF_HUB_OFFLINE=1 ~/sfx/run.sh python /work/make_sfx.py gen --ui --out /work/out_ui --seeds 6'
    ssh spark '~/sfx/run.sh python /work/make_sfx.py post --ui --out /work/out_ui'
    python3 art/pipeline/pack_audio.py ui art/out/sfx_ui/game/sfx_manifest.json

Stages (``all`` runs them in order; each can be rerun alone):
    gen   GPU: every prompt x seed -> out/candidates/<sound>/<sound>_p<i>_s<seed>.wav (+ .json)
    post  CPU: mono, attack-tight trim (cut at the zero crossing just before the transient,
          1.5 ms fade-in), short fade-out, -3 dBFS peak -> out/masters/*.wav + metrics,
          heuristic ranking -> picks copied to out/game/<sound>_<n>.wav (16-bit PCM mono
          44.1 kHz; --rate22 <sounds> stores those at 22.05 kHz), out/game/sfx_manifest.json
          and out/preview.html.

Picks are heuristic (duration inside the target band, crest factor, short tail, plausible
spectral centroid, no clipping, tonal similarity to the top pick so a random +-2 semitone
shift in game keeps them a family) — audition in preview.html and override with
``post --pick sound=p1_s3,p0_s2,...``.
"""
import argparse
import html
import json
import os
import sys
import time
from pathlib import Path

NEGATIVE = ("reverb, echo, hall, room ambience, music, melody, speech, words, crowd, wind, "
            "distant, muffled, low quality, noise, hiss, hum, looping, repeated")

# name -> (prompts, target seconds (lo, hi), generate seconds, centroid band Hz (lo, hi),
#          loudness target dBFS RMS used for the suggested relative volume, number of picks)
SOUNDS = {
    "bow_release": (
        ["Arrow loosed from a wooden longbow: a soft dull bowstring thump and a fast airy whoosh, no ringing, no musical tone, single shot, dry",
         "Quick arrow whoosh flying through the air with a muted string slap, one shot, natural recording, no metallic ring",
         "Archer shoots: low thud of the bow then a short swish of the arrow, dry foley, no beep, no tone"],
        (0.35, 0.75), 2.0, (1500, 7000), -19, 5),
    "arrow_hit": (
        ["Arrow thudding into a wooden target, single short impact, close mic, dry, no reverb",
         "Arrow hits flesh with a wet thud, one short impact, foley, dry",
         "Arrow strikes a wooden plank with a thunk and a brief shaft vibration, single hit, dry foley"],
        (0.18, 0.42), 1.5, (300, 4000), -17, 5),
    "sword_swing": (
        ["Fast sword swing whoosh through the air, single slash, dry, no reverb, foley",
         "Blade slash whoosh, one quick swing of a steel sword, close mic, dry",
         "Short sharp metallic sword swipe whoosh, one swing, dry recording"],
        (0.25, 0.55), 1.5, (1500, 8000), -20, 5),
    "sword_hit": (
        ["Sword striking a steel shield, sharp metallic clang with impact, single hit, short decay, dry, no reverb",
         "Steel blade hits plate armour, metallic clank and thud, one impact, close mic, dry",
         "Sword clash on metal, a single short ringing clang, dry foley"],
        (0.25, 0.65), 1.5, (1500, 8000), -17, 5),
    "death_grunt": (
        ["Short pained grunt of a man being hit, single ugh, no words, close mic, dry",
         "Male warrior death grunt, one short groan of pain, no speech, dry recording"],
        (0.25, 0.65), 1.5, (300, 3000), -19, 3),
    "axe_chop": (
        ["Axe chopping into a tree trunk, single wood chop impact, close mic, dry, no reverb",
         "Hatchet biting into a log, one solid chop, foley, dry",
         "Woodcutter's axe hits a tree, single sharp thock, dry recording"],
        (0.18, 0.5), 1.5, (300, 4000), -18, 3),
    "pick_hit": (
        ["Pickaxe striking rock, single metallic clink with a stone chip, close mic, dry",
         "Iron pick hits stone in a quarry, one sharp strike, short, dry foley",
         "Mining pick on rock, single clink and crumble, dry, no reverb"],
        (0.15, 0.5), 1.5, (1000, 7000), -18, 3),
    "hammer_hit": (
        ["Wooden mallet hitting a wooden peg, single knock, close mic, dry, no reverb",
         "Hammer strikes a wooden beam, one solid thock, carpentry foley, dry",
         "Carpenter's hammer on timber, single hit, short, dry"],
        (0.12, 0.45), 1.5, (300, 4000), -18, 3),
    "building_collapse": (
        ["Wooden building collapsing, timber cracking and stones tumbling, short rubble crash, dry, no reverb",
         "Stone wall crumbles and wooden beams snap, short collapse crash, foley",
         "Medieval house falls apart: splintering wood and falling masonry, one short crash, dry"],
        (0.9, 2.2), 3.0, (200, 3000), -15, 2),
    # hunting: animals, not steel (added 2026-10-10)
    "arrow_flesh": (
        ["Arrow hitting an animal's hide, a soft dull thud, single short impact, close mic, dry, no reverb, no metal",
         "Arrow strikes a wild boar's body, muffled fleshy thump, one hit, foley, dry",
         "Soft thump of an arrow sinking into an animal, single short impact, no clang, dry"],
        (0.12, 0.4), 1.2, (200, 2500), -19, 4),
    "boar_grunt": (
        ["Angry wild boar grunting and snorting as it charges, one short burst, close mic, dry, no reverb",
         "Wild pig aggressive snort and grunt, single short sound, animal foley, dry",
         "Boar huffing grunt while attacking, short guttural snort, dry recording"],
        (0.3, 0.9), 1.6, (150, 2500), -18, 4),
    "boar_squeal": (
        ["Wild boar squealing in pain after being hit, one short high squeal, close mic, dry, no reverb",
         "Wounded pig shriek, single short painful squeal, animal foley, dry",
         "Boar yelps and squeals when struck by an arrow, short, dry recording"],
        (0.3, 0.9), 1.6, (500, 4500), -18, 4),
    "boar_death": (
        ["Wild boar's dying squeal fading into a last low groan, single sound, close mic, dry, no reverb",
         "Wounded wild pig gives a final long squeal and collapses with a grunt, animal foley, dry",
         "Boar death cry, a drawn-out squeal ending in a weak snort, dry recording"],
        (0.7, 1.8), 2.4, (300, 4000), -17, 3),
    "sheep_bleat": (
        ["A single sheep bleating baa, one short call, close mic, dry, no reverb, farm animal",
         "Sheep bleat, one natural baa from a woolly ewe, dry recording",
         "Lamb bleating once, short gentle baa, animal foley, dry"],
        (0.4, 1.2), 1.8, (400, 3500), -19, 4),
    "javelin_throw": (
        ["Heavy wooden javelin hurled by hand: a deep forceful whip and low airy whoosh of a heavy spear shaft cutting through the air, no bowstring twang, no metallic ring, single throw, close mic, dry",
         "Throwing a heavy spear: a sharp arm whip and low-pitched wooden shaft whoosh rushing through the air, one throw, natural foley, dry, no bowstring",
         "Forceful overhand javelin throw, deep heavy whoosh of a wooden shaft slicing the air, single throw, close mic, dry foley, no string snap"],
        (0.28, 0.65), 1.8, (500, 4200), -18, 4),
    "lance_hit": (
        ["Heavy wooden cavalry lance thrusting into a shield and mail armour: a quick low thrust whoosh into a deep heavy wooden thud and crunch, no sword clang, no ringing steel, single impact, close mic, dry",
         "Knight's couched lance driving into a wooden shield, heavy punchy wood-and-iron thump with a short splintering crunch, one thrust impact, close foley, dry, no reverb",
         "Spear or lance point thrusting hard into padded armour and wood, deep solid thud and brief wooden shaft stress, single impact, dry recording, no high metallic ring"],
        (0.22, 0.58), 1.6, (350, 3800), -17, 4),
    # ---- UI and game-event cues (added 2026-11-19): every beep the game used to synthesise at run time (sfx() / gunShot() in
    # index.html) is a real foley clip instead. Run with --ui (see the docstring); they pack into ui_bank.js, not sfx_bank.js.
    # Short tactile medieval taps and thuds, never a tone: the post stage rejects a clip whose spectrum is one sinusoidal peak.
    "ui_select": (
        ["Soft single tap of a fingertip on a wooden table, a short dry wooden tick, close mic, no reverb, no ringing, one tap",
         "Light leather strap tick: one quiet tap of a leather pouch against wood, very short, dry foley, one hit",
         "A single light tick of a quill tip touching parchment on a desk, a tiny dry papery tap, close mic, one tick"],
        (0.04, 0.16), 2.0, (500, 6500), -22, 3),
    "ui_ok": (
        ["A muted wooden knock: one firm but soft knuckle knock on an oak door, short and dry, no ring, close mic",
         "Quill pressed onto vellum with a crisp small scratch and click, a single confirm stamp feel, dry foley, no tone",
         "A wooden stamp pressed down on parchment: a soft dull thock with a faint paper rustle, one hit, dry"],
        (0.08, 0.26), 1.5, (400, 5000), -20, 3),
    "ui_no": (
        ["Dull low wooden thud, a closed fist dropping onto a thick oak table once, heavy and dead, no echo, no buzz, no ring, dry",
         "Heavy leather-wrapped mallet hitting a padded wooden block with one dead muffled thump, close mic, dry foley",
         "A single muffled thump of a wooden crate set down on a dirt floor, dull and short, no ring, dry"],
        (0.1, 0.28), 1.5, (120, 2500), -19, 3),
    "ui_coin": (
        ["A few copper coins clinking together once inside a small leather pouch, a short soft metallic jingle, no ringing tone, close mic, dry",
         "A single coin dropped into a leather purse of coins, one quick clink and a muffled jingle, foley, dry",
         "A handful of old silver pennies jingling briefly in a cloth bag, short dry foley, one shake"],
        (0.1, 0.3), 1.5, (1200, 9000), -21, 3),
    "ui_pause": (
        ["A soft cloth and leather rustle, a quiet quick fabric movement as a cloak is drawn closed, short, gentle, dry foley, no tone",
         "A single gentle low thump of a hand on a stretched leather war drum, soft and short, dry, no ringing",
         "A soft leather pouch set down on a wooden table, a short gentle rustle and low thud, dry foley"],
        (0.12, 0.38), 1.5, (150, 4000), -22, 3),
    "ui_resume": (
        ["A quick light cloth snap and leather creak, a cloak lifted and tossed over a shoulder, short, dry foley, no tone",
         "Two soft quick taps on a leather drum skin, gentle, short, dry, no ringing",
         "A short leather strap pulled tight with a faint creak and a soft tap, dry foley"],
        (0.12, 0.38), 1.5, (150, 4500), -22, 3),
    "ui_attack": (
        ["A single low war drum hit with a short metallic sword scrape, quick and punchy, dry, no melody, no ringing tone",
         "A sword half drawn from a leather scabbard with one short scrape and a dull thump, a single quick foley hit, dry",
         "A short deep hide drum strike with a brief steel rasp, single hit, close mic, dry"],
        (0.15, 0.5), 1.5, (200, 5000), -18, 3),
    "ui_done": (
        ["Two quick carpenter's mallet knocks on a timber beam, hollow wooden thock thock, short, dry, close mic, no ringing tone",
         "A wooden peg hammered home with a mallet, two crisp thocks, carpentry foley, dry",
         "A hammer taps twice on the edge of an anvil with a soft iron clink, short, dry foley"],
        (0.2, 0.6), 1.5, (300, 5000), -19, 3),
    "war_horn": (
        ["A single short blast of a medieval war horn, one low brassy bellow with a natural breathy attack, outdoors, no melody, no music, dry",
         "A ram's horn blown once: a raw, rough, low horn call with harmonics and breath noise, about one second, a single note, no reverb",
         "A cavalry battle horn call, one strong brass-like blast, hoarse and breathy, medieval, single sound, close mic, dry"],
        (0.9, 2.0), 3.0, (150, 2800), -19, 3),
    "ui_victory": (
        ["A short triumphant medieval fanfare on two natural brass horns, three rising notes ending on a held note, no drums, dry, no reverb",
         "A sword pommel hammering a steel shield three times in victory, ringing metallic clangs fading out, dry foley",
         "A short heroic call of a medieval herald trumpet, two rising notes then a long held note, one fanfare, dry"],
        (1.2, 2.6), 4.0, (200, 4000), -19, 3),
    "ui_defeat": (
        ["A slow low war drum roll fading away, deep muffled hide drum beats slowing down and dying out, somber, dry",
         "A distant masonry collapse: a deep rumble of falling stones and a final dull thud, fading, dry foley",
         "Three slow heavy drum thuds on a big leather drum, each one quieter, mournful, no melody, close mic"],
        (1.0, 2.4), 3.5, (80, 2500), -20, 3),
    # the Spanish Conquistador's report: the owner's audition priority. Varied takes on the same event: the dry crack, the flash-in-the-pan hiss before
    # the boom, a close mic vs a distant one, and a short stone-walled echo tail (a hand gonne is a bang, never a tone)
    "hand_gonne_shot": (
        ["A single black powder hand cannon shot: a sharp loud crack and boom of an early firearm with a short rolling echo tail, outdoors, no music",
         "A medieval hand gonne fired once: an explosive muzzle blast and a deep boom, followed by a brief smoke hiss and distant echo, one shot, outdoor foley",
         "A single arquebus gunshot, loud flat crack with a low boom and a short tail in an open field, one shot, no voices",
         "Flash in the pan: a short sharp hiss of priming powder igniting, then a heavy boom of a black powder handgun a split second later, one shot, close mic, dry",
         "A muzzle crack of a medieval black powder hand cannon with a short echo bouncing off stone castle walls, one shot, a quick slapback tail, no music",
         "A distant black powder gun shot across a battlefield: a dull deep boom with a soft crack and a long low rolling echo, single shot, outdoor",
         "A heavy iron hand gonne firing: one thunderous low boom and a snapping crack with a burst of smoky hiss, no echo, close mic, dry, single shot",
         "A single flintlock musket blast in an empty courtyard: a loud bang with a brief ringing echo from stone walls, one shot, no voices, no music"],
        (0.35, 1.3), 1.5, (200, 3800), -15, 3),
}
UI_SOUNDS = ["ui_select", "ui_ok", "ui_no", "ui_coin", "ui_pause", "ui_resume", "ui_attack", "ui_done", "war_horn", "ui_victory", "ui_defeat",
             "hand_gonne_shot"]
# sounds with a long tail / several hits by design: the dryness and single-onset score terms do not apply
HIT_WINDOW = {"ui_select", "ui_ok", "ui_no", "ui_coin", "ui_pause", "ui_resume", "ui_attack", "ui_done"}
TONAL_OK = {"war_horn", "ui_victory"}
TAIL_OK = {"war_horn", "ui_victory", "ui_defeat", "hand_gonne_shot"}
ONSETS = {"bow_release": 2, "building_collapse": 2, "ui_done": 2, "ui_resume": 2}
FADE_OUT_MS = {"building_collapse": 80, "boar_death": 60, "war_horn": 120, "ui_victory": 150, "ui_defeat": 200, "hand_gonne_shot": 120}
TAGS = {"small-sfx-base": "", "small-sfx": "ss_", "medium-base": "mb_", "medium": "md_", "tangoflux": "tf_"}
LICENSES = {
    "stabilityai/stable-audio-3-*": "Stability AI Community License: commercial use permitted under US$1M annual "
                                    "revenue; register at https://stability.ai/community-license; credit 'Powered by Stability AI'",
    "declare-lab/TangoFlux": "NON-COMMERCIAL research use only (Stable Audio Open + WavCaps terms)",
}


# ----------------------------------------------------------------------------- generation
def load_model(name, device="cuda", half=False):
    """StableAudioModel.from_pretrained, but with the text encoder pointed at the repo we can
    actually download (the -base config references the gated small-sfx repo for t5gemma) and
    with fp32 weights by default (fp16 -> NaN latents on the Spark)."""
    from stable_audio_3.model import StableAudioModel
    from stable_audio_3.model_configs import all_models
    from stable_audio_3.loading_utils import load_diffusion_cond
    cfg = all_models[name]
    local_config, local_ckpt = cfg.resolve()
    model_config = json.load(open(local_config))
    for c in model_config["model"].get("conditioning", {}).get("configs", []):
        if c.get("type") == "t5gemma" and c["config"].get("repo_id"):
            c["config"]["repo_id"] = cfg.repo_id
    model = load_diffusion_cond(model_config, local_ckpt, device=device, model_half=half)
    model.use_lora = False
    model.lora_names = []
    return StableAudioModel(model, model_config, device, half)


def make_engine(args):
    """Returns (model_id, tag, gen(prompt, seconds, seed) -> (samples (n, ch) float32, sr), params)."""
    import torch
    t0 = time.time()
    if args.engine == "tangoflux":
        from tangoflux import TangoFluxInference
        tf = TangoFluxInference(name="declare-lab/TangoFlux")
        steps, cfg = args.steps or 50, args.cfg if args.cfg is not None else 4.5

        def gen(prompt, seconds, seed):
            # TangoFluxInference.generate() reseeds inference_flow with seed=0 every call, so the
            # flow is driven directly to get distinct seeds (decode copied from generate()).
            dur = max(seconds, 3)
            with torch.no_grad():
                lat = tf.model.inference_flow(prompt, duration=dur, num_inference_steps=steps, guidance_scale=cfg, seed=seed)
                w = tf.vae.decode(lat.transpose(2, 1)).sample.cpu()[0]
            w = w[:, :int(dur * tf.vae.config.sampling_rate)]
            return w.float().numpy().T, tf.vae.config.sampling_rate
        print(f"TangoFlux loaded in {time.time() - t0:.0f}s, steps={steps}, cfg={cfg}", flush=True)
        return "declare-lab/TangoFlux", TAGS["tangoflux"], gen, {"steps": steps, "cfg": cfg, "negative": None}
    base = args.model.endswith("-base")
    steps = args.steps or (50 if base else 8)
    cfg = args.cfg if args.cfg is not None else (4.0 if base else 1.0)
    model = load_model(args.model, half=args.half)
    sr = model.model.sample_rate
    neg = NEGATIVE if (base and args.negative) else None

    def gen(prompt, seconds, seed):
        audio = model.generate(prompt=prompt, negative_prompt=neg, duration=seconds, steps=steps, cfg_scale=cfg, seed=seed)
        return audio[0].float().cpu().numpy().T, sr
    print(f"model {args.model} loaded in {time.time() - t0:.0f}s, sr={sr}, steps={steps}, cfg={cfg}", flush=True)
    return f"stabilityai/stable-audio-3-{args.model}", TAGS[args.model], gen, {"steps": steps, "cfg": cfg, "negative": neg}


def stage_gen(args):
    import soundfile as sf
    import torch
    model_id, tag, gen, params = make_engine(args)
    cand = Path(args.out) / "candidates"
    for name in args.sounds:
        prompts, _, gen_sec, _, _, _ = SOUNDS[name]
        d = cand / name
        d.mkdir(parents=True, exist_ok=True)
        for pi, prompt in enumerate(prompts):
            for seed in range(args.seed0, args.seed0 + args.seeds):
                stem = f"{name}_{tag}p{pi}_s{seed}"
                wav = d / f"{stem}.wav"
                if wav.exists() and not args.force:
                    continue
                t1 = time.time()
                a, sr = gen(prompt, gen_sec, seed)
                import numpy as np
                a = np.nan_to_num(a).clip(-1, 1)
                if not (abs(a).max() > 0):
                    print(f"  {stem}: silent/NaN output, skipped", flush=True)
                    continue
                sf.write(wav, a, sr, subtype="PCM_16")
                json.dump({"sound": name, "prompt": prompt, "seed": seed, "model": model_id, "engine": args.engine,
                           **params, "gen_seconds": gen_sec, "sample_rate": sr}, open(d / f"{stem}.json", "w"), indent=1)
                print(f"  {stem}  {time.time() - t1:.1f}s", flush=True)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    print("gen done", flush=True)


# ----------------------------------------------------------------------------- post
def db(x):
    import numpy as np
    return 20 * np.log10(max(float(x), 1e-9))


def envelope(x, sr, win_ms=8, hop_ms=2):
    import numpy as np
    w, h = int(sr * win_ms / 1000), int(sr * hop_ms / 1000)
    n = max(1, (len(x) - w) // h + 1)
    idx = np.arange(w)[None, :] + h * np.arange(n)[:, None]
    env = np.sqrt((x[idx] ** 2).mean(axis=1) + 1e-12)
    return env, h


def trim(x, sr, lo, hi, fade_out_ms, hit=False):
    """Attack-tight trim: the first sample above -30 dB re peak is the transient; cut at the last
    zero crossing before it (at most 2 ms earlier) and fade in over 1.5 ms, so the hit lands
    within ~2 ms of t=0. End where the 8 ms RMS envelope stays under -45 dB re peak for 50 ms;
    cap at hi seconds, fade out, peak-normalise to -3 dBFS. The end threshold is lifted to 6 dB
    above the clip's own noise floor when that floor sits above -45 dB."""
    import numpy as np
    # onset = walk back from the envelope peak until it drops 24 dB (so a creak or pre-echo before
    # the main hit does not anchor the cut), then the first sample above -30 dB re peak from there
    env0, hop0 = envelope(x, sr)
    pk0 = int(np.argmax(env0))
    i = pk0
    # hit=True (UI taps and thuds, HIT_WINDOW): the model often returns a bed of room noise with several little events; a single hit is wanted, so
    # the clip starts at the loudest event, walking back only until it falls 10 dB (not 24), at most 12 ms
    walk = 10 if hit else 24
    while i > 0 and env0[i] > env0[pk0] * 10 ** (-walk / 20) and (not hit or (pk0 - i) * hop0 < 0.012 * sr):
        i -= 1
    region = max(0, i * hop0 - int(0.01 * sr))
    peak = np.abs(x).max() + 1e-9
    on = region + int(np.argmax(np.abs(x[region:]) > peak * 10 ** (-30 / 20)))
    start = max(0, on - int(0.002 * sr))
    sign = np.sign(x[start:on + 1])
    zc = np.nonzero(sign[:-1] * sign[1:] <= 0)[0]
    if len(zc):
        start = start + int(zc[-1]) + 1
    x = x[start:]
    env, hop = envelope(x, sr)
    # end threshold: -45 dB re peak, or 6 dB above the clip's own noise floor (median envelope of
    # its last 20 %) when the model leaves a hiss bed that never reaches -45 dB (TangoFlux does)
    floor = float(np.median(env[int(len(env) * 0.8):])) if len(env) > 10 else 0.0
    thr = max(env.max() * 10 ** (-45 / 20), floor * 10 ** (6 / 20))
    below = env < thr
    run = int(0.05 * sr / hop)
    end = len(x)
    pk = int(np.argmax(env))
    for i in range(pk, len(below) - run):
        if below[i:i + run].all():
            end = i * hop
            break
    end = min(end, int(hi * sr), len(x))
    end = max(end, min(len(x), int(lo * 0.6 * sr)))
    x = x[:end].copy()
    fi, fo = int(0.0015 * sr), min(int(fade_out_ms / 1000 * sr), len(x) // 2)
    x[:fi] *= np.linspace(0, 1, fi)
    if fo > 0:
        x[-fo:] *= np.linspace(1, 0, fo) ** 2
    x *= 10 ** (-3 / 20) / (np.abs(x).max() + 1e-9)
    return x, start


def metrics(x, sr, raw):
    import numpy as np
    peak = np.abs(x).max() + 1e-9
    rms = np.sqrt((x ** 2).mean() + 1e-12)
    env, hop = envelope(x, sr)
    pk = int(np.argmax(env))
    thr = env[pk] * 10 ** (-30 / 20)
    dec = next((i for i in range(pk, len(env)) if env[i] < thr), len(env)) - pk
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    freqs = np.fft.rfftfreq(len(x), 1 / sr)
    centroid = float((spec * freqs).sum() / (spec.sum() + 1e-9))
    # distinct onsets: envelope peaks above -12 dB re max, at least 80 ms apart
    gate = env > env.max() * 10 ** (-12 / 20)
    onsets, last = 0, -10 ** 9
    for i in range(1, len(env) - 1):
        if gate[i] and env[i] >= env[i - 1] and env[i] > env[i + 1] and (i - last) * hop > 0.08 * sr:
            onsets += 1
            last = i
    # first sample above -30 dB re peak, in ms, after the trim (attack tightness)
    attack_ms = round(float(np.argmax(np.abs(x) > peak * 10 ** (-30 / 20))) / sr * 1000, 2)
    clip = float((np.abs(raw) >= 0.999).mean())
    # pure-tone guard: share of the spectral power within +-4 % of the strongest peak, and how many distinct peaks stand within 30 dB of it.
    # A sine (a synthesised beep) is one peak holding nearly all the power; foley and brass have several or none.
    pw = spec ** 2
    pi = int(np.argmax(pw))
    band = (freqs > freqs[pi] * 0.96) & (freqs < freqs[pi] * 1.04)
    tone_frac = float(pw[band].sum() / (pw.sum() + 1e-12))
    lg = 20 * np.log10(spec / (spec.max() + 1e-12) + 1e-9)
    pk_idx = [i for i in range(2, len(lg) - 2) if lg[i] > -30 and lg[i] == lg[i - 2:i + 3].max()]
    tone_peaks, last_f = 0, -1e9
    for i in pk_idx:
        if freqs[i] - last_f > 60:
            tone_peaks += 1
            last_f = freqs[i]
    return {"tone_frac": round(tone_frac, 3), "tone_peaks": tone_peaks, "duration": round(len(x) / sr, 3), "peak_db": round(db(peak), 1), "rms_db": round(db(rms), 1),
            "crest_db": round(db(peak / rms), 1), "decay30_ms": int(dec * hop / sr * 1000),
            "centroid_hz": int(centroid), "onsets": onsets, "attack_ms": attack_ms,
            "clip_pct": round(clip * 100, 2)}


def score(m, name):
    (_, (lo, hi), _, (clo, chi), _, _) = SOUNDS[name]
    s = 0.0
    d = m["duration"]
    if d < lo:
        s -= (lo - d) / lo * 6
    elif d > hi:
        s -= (d - hi) / hi * 6
    s += min(m["crest_db"], 24) / 4                       # punchy
    if name not in TAIL_OK:
        s -= max(0, m["decay30_ms"] - 150) / 100          # dry
    if name in TONAL_OK:                                   # a horn / brass line is tonal by nature: reject only a bare sine (one peak)
        if m["tone_peaks"] <= 1 and m["tone_frac"] > 0.35:
            s -= 12
    elif m["tone_frac"] > 0.6 or (m["tone_peaks"] <= 1 and m["tone_frac"] > 0.35):
        s -= 12                                            # one sinusoidal peak = a beep: never picked
    c = m["centroid_hz"]
    if c < clo:
        s -= (clo - c) / clo * 3
    elif c > chi:
        s -= (c - chi) / chi * 3
    want = ONSETS.get(name, 1)
    if name not in TAIL_OK:
        s -= abs(m["onsets"] - want) * 1.5
    s -= min(m["clip_pct"], 5) * 1.0                      # decoder clipping = distortion
    s -= max(0, m["attack_ms"] - 3) * 0.5                 # hit must land within a few ms of t=0
    if m["rms_db"] < -30:
        s -= 3                                             # mostly silence / thin
    return round(s, 2)


def pick_family(rows, n, floor=-6.0):
    """One model per sound: rank models by the mean score of their best n candidates, take the
    winner's top n (re-ranked with a centroid-similarity term against its best so the set stays
    one timbral family under the game's random pitch shift); backfill from the runner-up only if
    the winner has fewer than n candidates above the score floor."""
    import math
    by = {}
    for r in rows:
        by.setdefault(r["model"], []).append(r)
    if not by:
        return []
    order = sorted(by, key=lambda m: -sum(r["score"] for r in by[m][:n]) / min(n, len(by[m])))
    picked = []
    for m in order:
        cands = [r for r in by[m] if r["score"] >= floor] or (by[m][:1] if not picked else [])
        if not cands:
            continue
        top = cands[0]
        rest = sorted(cands[1:], key=lambda r: -(r["score"] - 1.5 * abs(math.log2((r["centroid_hz"] + 1) / (top["centroid_hz"] + 1)))))
        picked += [top] + rest
        if len(picked) >= n:
            break
    return picked[:n]


def stage_post(args):
    import numpy as np
    import soundfile as sf
    out = Path(args.out)
    cand, masters, game = out / "candidates", out / "masters", out / "game"
    masters.mkdir(parents=True, exist_ok=True)
    game.mkdir(parents=True, exist_ok=True)
    for old in game.glob("*.wav"):
        old.unlink()
    overrides = {}
    for p in args.pick or []:
        k, v = p.split("=")
        overrides[k] = v.split(",")
    manifest = {"generated": time.strftime("%Y-%m-%d"), "models": {}, "licenses": LICENSES,
                "format": "16-bit PCM WAV, mono, 44.1 kHz (22.05 kHz where noted); attack within ~2 ms of t=0; peak -3 dBFS",
                "sounds": {}}
    total = 0
    for name in args.sounds:
        prompts, (lo, hi), _, _, target_rms, npick = SOUNDS[name]
        rows = []
        for wav in sorted((cand / name).glob("*.wav")):
            meta = json.load(open(wav.with_suffix(".json")))
            x, sr = sf.read(wav, dtype="float32", always_2d=True)
            if sr != 44100:
                sys.exit(f"{wav}: sample rate {sr}")
            model_id = meta.get("model", "small-sfx-base")
            if "/" not in model_id:
                model_id = f"stabilityai/stable-audio-3-{model_id}"
            manifest["models"][model_id] = next((v for k, v in LICENSES.items() if k.rstrip("*") in model_id), "unknown")
            x = x.mean(axis=1)
            y, start = trim(x, sr, lo, hi, FADE_OUT_MS.get(name, 25), hit=name in HIT_WINDOW)
            mwav = masters / f"{wav.stem}.wav"
            sf.write(mwav, y, sr, subtype="PCM_16")
            m = metrics(y, sr, x)
            m["score"] = score(m, name)
            rows.append({"id": wav.stem.replace(name + "_", ""), "master": f"masters/{mwav.name}", "model": model_id,
                         "prompt": meta["prompt"], "seed": meta["seed"], "cut_ms": round(start / sr * 1000, 1), **m})
        rows.sort(key=lambda r: -r["score"])
        want = overrides.get(name)
        picked = [r for r in rows if r["id"] in want] if want else pick_family(rows, args.npick or npick)
        rate = 22050 if name in (args.rate22 or []) else 44100
        files = []
        for n, r in enumerate(picked, 1):
            y, sr = sf.read(masters / Path(r["master"]).name, dtype="float32")
            if rate != sr:
                import torch
                import torchaudio
                y = torchaudio.transforms.Resample(sr, rate)(torch.from_numpy(y)).numpy()
                y *= 10 ** (-3 / 20) / (np.abs(y).max() + 1e-9)
            gw = game / f"{name}_{n}.wav"
            sf.write(gw, y, rate, subtype="PCM_16")
            r["picked"] = n
            total += gw.stat().st_size
            files.append({"file": f"game/{gw.name}", "candidate": r["id"], "model": r["model"], "seed": r["seed"], "prompt": r["prompt"],
                          "duration": r["duration"], "rate": rate, "bytes": gw.stat().st_size})
        rms = np.mean([r["rms_db"] for r in picked]) if picked else -20
        vol = float(10 ** ((target_rms - rms) / 20))        # gain that brings the set to its loudness target
        manifest["sounds"][name] = {"volume": vol, "model": picked[0]["model"] if picked else None,
                                    "files": files, "candidates": rows}
        print(f"{name}: {len(rows)} candidates, picked {[r['id'] for r in picked]}, volume {vol:.2f}", flush=True)
    # relative volumes: the loudest-needed sound gets 1.0, the rest sit below it at their targets
    vmax = max((s["volume"] for s in manifest["sounds"].values()), default=1.0)
    for s in manifest["sounds"].values():
        s["volume"] = round(max(0.1, s["volume"] / vmax), 2)
    manifest["total_game_bytes"] = total
    json.dump(manifest, open(game / "sfx_manifest.json", "w"), indent=1)
    write_preview(out, manifest)
    print(f"post done, game files total {total / 1024:.0f} KB", flush=True)


def write_preview(out, manifest):
    parts = ["<!doctype html><meta charset=utf-8><title>SFX preview</title>",
             "<style>body{font:14px/1.4 system-ui;margin:20px;background:#1b1a17;color:#eee}h2{margin:22px 0 6px}"
             "table{border-collapse:collapse}td,th{padding:3px 8px;border-bottom:1px solid #333;text-align:left;font-size:13px}"
             ".pick{background:#2d3a22}button{font-size:15px;padding:2px 10px}small{color:#999}.prompt{color:#bbb;max-width:520px}</style>",
             "<h1>Medieval Ages SFX</h1><ul>",
             *[f"<li><b>{html.escape(k)}</b> — {html.escape(v)}</li>" for k, v in manifest["models"].items()],
             "</ul><p>Green rows are the heuristic picks (copied to game/*.wav, %d KB total). Other rows play the trimmed WAV master."
             % (manifest["total_game_bytes"] // 1024),
             "<p>Preview volume <input id=v type=range min=0 max=1 step=0.05 value=1> &nbsp; "
             "<label><input id=rr type=checkbox checked> round-robin the picks when clicking the sound name</label></p>",
             "<script>function p(u){var a=document.getElementById('a');a.src=u;a.volume=parseFloat(document.getElementById('v').value)||1;a.play()}"
             "var rr={};function rot(name,files){rr[name]=((rr[name]||0)+1)%files.length;p(files[rr[name]])}</script>",
             "<audio id=a></audio>"]
    for name, s in manifest["sounds"].items():
        files = json.dumps([f["file"] for f in s["files"]])
        parts.append(f"<h2><a href=# onclick=\"rot('{name}',{html.escape(files)});return false\">{name}</a> "
                     f"<small>suggested volume {s['volume']} · {html.escape((s.get('model') or '').split('/')[-1])}</small></h2>")
        for f in s["files"]:
            parts.append(f"<button onclick=\"p('{f['file']}')\">&#9654; {Path(f['file']).name}</button> "
                         f"<small>{f['duration']}s · {f['bytes'] // 1024 + 1} KB · {f['rate']} Hz · {html.escape(f['model'].split('/')[-1])}</small> &nbsp;")
        parts.append("<table><tr><th></th><th>id</th><th>model</th><th>dur</th><th>attack</th><th>crest</th><th>decay</th><th>centroid</th>"
                     "<th>onsets</th><th>clip</th><th>score</th><th>prompt</th></tr>")
        for r in s["candidates"]:
            cls = " class=pick" if r.get("picked") else ""
            parts.append(f"<tr{cls}><td><button onclick=\"p('{r['master']}')\">&#9654;</button></td><td>{r['id']}</td>"
                         f"<td>{html.escape(r['model'].split('/')[-1])}</td><td>{r['duration']}s</td><td>{r['attack_ms']} ms</td><td>{r['crest_db']} dB</td><td>{r['decay30_ms']} ms</td>"
                         f"<td>{r['centroid_hz']} Hz</td><td>{r['onsets']}</td><td>{r['clip_pct']}%</td><td>{r['score']}</td>"
                         f"<td class=prompt>{html.escape(r['prompt'])}</td></tr>")
        parts.append("</table>")
    (out / "preview.html").write_text("\n".join(parts))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["gen", "post", "all"])
    ap.add_argument("--out", default="out")
    ap.add_argument("--engine", choices=["sa3", "tangoflux"], default="sa3")
    ap.add_argument("--model", default="small-sfx-base", choices=list(TAGS), help="sa3 checkpoint")
    ap.add_argument("--sounds", nargs="*", help="default: every sound except UI_SOUNDS (or UI_SOUNDS with --ui)")
    ap.add_argument("--ui", action="store_true", help="only the UI / game-event cues (UI_SOUNDS): use with --out /work/out_ui --rate22 <all of them>")
    ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--seed0", type=int, default=1)
    ap.add_argument("--steps", type=int)
    ap.add_argument("--cfg", type=float)
    ap.add_argument("--half", action="store_true", help="fp16 weights (NaN on the Spark; off by default)")
    ap.add_argument("--negative", action="store_true", help="use the NEGATIVE prompt on -base models (blows up guidance; off)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--npick", type=int, help="override the per-sound pick count")
    ap.add_argument("--rate22", nargs="*", help="sounds to store at 22.05 kHz (low-frequency thuds)")
    ap.add_argument("--pick", nargs="*", help="override picks: sound=p0_s3,p1_s2")
    args = ap.parse_args()
    if not args.sounds:
        args.sounds = list(UI_SOUNDS) if args.ui else [n for n in SOUNDS if n not in UI_SOUNDS]
    if args.ui:
        if not args.rate22:
            args.rate22 = list(UI_SOUNDS)          # short clips: 22.05 kHz mono keeps the bank small
    for s in args.sounds:
        if s not in SOUNDS:
            sys.exit(f"unknown sound {s}; have {list(SOUNDS)}")
    if args.stage in ("gen", "all"):
        stage_gen(args)
    if args.stage in ("post", "all"):
        stage_post(args)


if __name__ == "__main__":
    main()
