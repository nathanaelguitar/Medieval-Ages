#!/usr/bin/env python3
"""Narration for the first historical campaign, The Wars of Scottish Independence (Chatterbox on the Spark).

Voice: the game's narrator in the grave delivery the user liked (tutorial s24 "Godspeed... my liege.",
art/pipeline/narr_godspeed.py: exaggeration 0.8, cfg 0.25, temperature 0.75, no pitch shift), with the
same two references as the revenge / Bannockburn shorts (make_vo_revenge.py):
  seed   ~/voice/out_narr/refs/narrator_seed.wav   (Kokoro bm_george -> the tutorial narrator)
  grave  the grave half of the shipped s24 take    (~/voice/narrator_s24_final_24k.wav)

Every sentence is generated on its own (Chatterbox drifts on long inputs), several takes per reference.
Each take is scored on:
  transcript   Whisper small.en match to the text (near-exact required), extra words penalised (babble)
  pitch        median f0 against the s24 grave take (not deeper, not higher)
  pace         seconds per word inside the grave band (~0.38-0.62 s)
  CLAP         laion/clap-htsat-unfused, "a calm deep male narrator speaking slowly" minus the best of
               the negative prompts (robotic, shouting, noisy, music) -- a listen proxy for artefacts
  gaps         no internal silence over 0.9 s (dropped words), no clipping
The best take per sentence is kept; sentences are joined into each clip with fixed phrasing pauses and
a gentle atempo, loudness-normalised to -18 LUFS (-2 dBTP) so every clip sits at one level, then encoded mono AAC 64 kb/s (the music's path: base64 AAC decodes on iOS).

Numbers are read as words. Run per mission so the shared GPU lock is held for minutes, not an hour:

    scp art/source/campaign/make_vo_campaign.py spark:~/voice/
    for m in 1 2 3; do ssh spark "cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_campaign.py --out out_campaign --mission $m --takes 4"; done
    ssh spark 'cd ~/voice && nice -n 10 venv/bin/python make_vo_campaign.py --out out_campaign --finish'     # CPU: CLAP, rank, assemble
    ssh spark 'cd ~/voice && CUDA_VISIBLE_DEVICES= ~/repos/FastVideo/.venv/bin/python verify_vo_campaign.py out_campaign'   # large-v3 re-check
    rsync -a spark:~/voice/out_campaign/ art/out/campaign/vo/
    python3 art/pipeline/pack_audio.py camp art/out/campaign/vo/clips/camp_manifest.json   # -> audio/camp_m<n><s>_bank.js
"""
import argparse, json, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf

HOME = Path.home()
sys.path.insert(0, str(HOME / "voice"))
from make_voices import gen_take, trim_fade_norm, Asr, match_score, SR_GEN, log   # noqa: E402
import make_vo_revenge as R                                                          # noqa: E402

# sentence id -> text. Prefix = mission number; "s" Scotland, "e" England, b briefing, v victory, d defeat.
LINES = {
    # 1. Stirling Bridge, 11 September 1297
    "1_date": "Stirling Bridge... the eleventh of September, twelve ninety-seven.",
    "1s_b1": "The Earl of Surrey has brought an English army to the River Forth.",
    "1s_b2": "To reach you, it must cross a narrow wooden bridge, only two horsemen wide.",
    "1s_b3": "You command William Wallace and Andrew Moray, waiting on the high ground beyond.",
    "1s_b4": "Let the vanguard cross. Strike when only part of their army is over, and destroy it before the rest can follow.",
    "1s_b5": "Wallace must not fall.",
    "1e_b1": "You are John de Warenne, Earl of Surrey, commanding King Edward's army in Scotland.",
    "1e_b2": "The rebels William Wallace and Andrew Moray hold the high ground across the River Forth.",
    "1e_b3": "The only way over is a narrow wooden bridge, only two horsemen wide.",
    "1e_b4": "Get your army across and hold the far bank... or bring down Wallace himself.",
    "1e_b5": "Surrey must survive.",
    "1s_v": "The vanguard is destroyed, and the bridge is ours. Scotland has its victory.",
    "1s_d": "The English are across the river, and the day is lost.",
    "1e_v1": "The bridge is held, and the rebels are scattered.",
    "1e_v2": "But history records otherwise. At Stirling Bridge, the English vanguard was cut to pieces.",
    "1e_d": "Your vanguard is cut off and destroyed, just as it was in twelve ninety-seven.",
    # 2. Falkirk, 22 July 1298
    "2_date": "Falkirk... the twenty-second of July, twelve ninety-eight.",
    "2s_b1": "King Edward the First has marched north himself, after the defeat at Stirling Bridge.",
    "2s_b2": "Wallace has drawn up his spearmen in schiltrons, rings of spears that no horseman can break.",
    "2s_b3": "But Edward has archers. Stand still too long, and their arrows will thin your ranks.",
    "2s_b4": "Hold your ground until the English are spent. Wallace must survive.",
    "2e_b1": "You are King Edward the First, marching north to crush Wallace's rebellion.",
    "2e_b2": "His spearmen stand in schiltrons, rings of spears that will break any charge.",
    "2e_b3": "Do not throw your knights against them. Bring up your archers, shoot the rings apart... then charge.",
    "2e_b4": "Break the Scottish line. The king must survive.",
    "2s_v1": "The schiltrons stood, and the English withdrew.",
    "2s_v2": "But history records otherwise. At Falkirk, the English archers broke Wallace's army.",
    "2s_d": "The rings of spears are broken, as they were at Falkirk.",
    "2e_v": "The schiltrons are broken, and Wallace flees the field. Falkirk is yours.",
    "2e_d": "Your army is spent, and the Scots still stand.",
    # 3. Bannockburn, 23-24 June 1314
    "3_date": "Bannockburn... the twenty-third and twenty-fourth of June, thirteen fourteen.",
    "3s_b1": "King Edward the Second marches to relieve Stirling Castle, with an army two or three times the size of yours.",
    "3s_b2": "If he is not near the castle by midsummer, its garrison has agreed to surrender.",
    "3s_b3": "You are Robert the Bruce. Your spearmen hold the woods of the New Park.",
    "3s_b4": "Drive the English onto the boggy ground between the burns, and break them there. Bruce must survive.",
    "3e_b1": "You are King Edward the Second, at the head of a great English army.",
    "3e_b2": "Stirling Castle is besieged. Unless it is relieved by midsummer, its garrison has agreed to surrender.",
    "3e_b3": "Robert the Bruce bars the road, and the ground before you is soft and boggy.",
    "3e_b4": "Bring the king and your army to the castle. Edward must survive.",
    "3s_v": "The English army breaks, and King Edward flees the field. Bannockburn is won.",
    "3s_d": "The English reach the castle, and the Bruce's cause is lost.",
    "3e_v1": "Stirling Castle is relieved.",
    "3e_v2": "But history records otherwise. At Bannockburn, Edward's army was routed, and he fled the field.",
    "3e_d": "Your army is broken between the burns, and the king flees, as he did in thirteen fourteen.",
}
# clip -> sentences joined in order (pause after each, seconds; the date line gets a longer beat)
CLIPS = {}
for m in "123":
    for s in "se":
        CLIPS[f"camp_{m}{s}_brief"] = [f"{m}_date"] + sorted(k for k in LINES if k.startswith(f"{m}{s}_b"))
        CLIPS[f"camp_{m}{s}_win"] = sorted(k for k in LINES if k.startswith(f"{m}{s}_v"))
        CLIPS[f"camp_{m}{s}_lose"] = sorted(k for k in LINES if k.startswith(f"{m}{s}_d"))
PAUSE, PAUSE_DATE, TEMPO = 0.5, 0.8, 0.97
GRID = [(0.8, 0.25, 0.75), (0.7, 0.3, 0.7), (0.65, 0.3, 0.75), (0.75, 0.22, 0.75)]
CLAP_POS = "a calm deep male narrator speaking slowly and clearly, documentary voice over"
CLAP_NEG = ["a robotic distorted synthetic voice with glitches", "a man shouting loudly",
            "noisy crackling audio with static", "music playing"]


def f0_median(w, sr):
    return R.f0_median(w, sr)


def internal_gap(w, sr, thr_db=-40):
    win = int(0.02 * sr); env = np.sqrt(np.convolve(w ** 2, np.ones(win) / win, "same"))
    q = env < env.max() * 10 ** (thr_db / 20); best = run = 0
    for v in q:
        run = run + 1 if v else 0; best = max(best, run)
    return best / sr


def stage_gen(out, keys, takes):
    from chatterbox.tts import ChatterboxTTS
    refs = {"seed": HOME / "voice/out_narr/refs/narrator_seed.wav"}
    gpath, gw, gsr = R.grave_half(HOME / "voice/narrator_s24_final_24k.wav", out / "grave_ref.wav")
    refs["grave"] = gpath
    (out / "target.json").write_text(json.dumps({"f0": f0_median(gw, gsr)}))
    model = ChatterboxTTS.from_pretrained(device="cuda"); asr = Asr()
    for rname, rpath in refs.items():
        model.prepare_conditionals(str(rpath), exaggeration=0.8)
        for ln in keys:
            text = LINES[ln]
            for k in range(takes):
                stem = f"{ln}_{rname}_t{k}"
                if (out / "cand" / f"{stem}.json").exists():
                    continue
                ex, cw, tp = GRID[k % len(GRID)]
                w = gen_take(model, text, ex, cw, tp, 1300 + 37 * k + 11 * list(LINES).index(ln))
                wt, _ = trim_fade_norm(w, SR_GEN, fade_out_ms=40.0)
                tx = asr(wt, SR_GEN); m = match_score(tx, text, text)
                meta = dict(line=ln, ref=rname, take=k, text=text, exaggeration=ex, cfg=cw, temp=tp, asr=tx, match=m,
                            dur=len(wt) / SR_GEN, f0=f0_median(wt, SR_GEN), gap=internal_gap(wt, SR_GEN),
                            clip=float(np.mean(np.abs(w) > 0.99)))
                sf.write(out / "cand" / f"{stem}.wav", wt, SR_GEN, subtype="PCM_16")
                (out / "cand" / f"{stem}.json").write_text(json.dumps(meta, indent=1))
                log(f"{stem:20s} ex{ex} {meta['dur']:.2f}s f0 {meta['f0']:.0f} m{m:.2f} gap {meta['gap']:.2f} :: {tx}")


def clap_scores(paths):
    import librosa, torch
    from transformers import ClapModel, ClapProcessor
    T = lambda x: x if torch.is_tensor(x) else (x.pooler_output if getattr(x, "pooler_output", None) is not None else x[0])
    m = ClapModel.from_pretrained("laion/clap-htsat-unfused").eval(); p = ClapProcessor.from_pretrained("laion/clap-htsat-unfused")
    ti = p(text=[CLAP_POS] + CLAP_NEG, return_tensors="pt", padding=True)
    with torch.no_grad():
        te = T(m.get_text_features(**ti)); te = te / te.norm(dim=-1, keepdim=True)
    out = {}
    for f in paths:
        w, sr = sf.read(f, dtype="float32"); w = librosa.resample(w, orig_sr=sr, target_sr=48000)
        ai = p(audio=[w], sampling_rate=48000, return_tensors="pt")
        with torch.no_grad():
            ae = T(m.get_audio_features(**ai)); ae = ae / ae.norm(dim=-1, keepdim=True)
        s = (ae @ te.T)[0].numpy(); out[str(f)] = (float(s[0] - max(s[1:])), float(s[0]))
    return out


# Whisper writes what it hears as digits and regnal numbers; spell them out before matching
NUMS = [("1297", "twelve ninety-seven"), ("1298", "twelve ninety-eight"), ("1314", "thirteen fourteen"),
        ("11th", "eleventh"), ("22nd", "twenty-second"), ("23rd", "twenty-third"), ("24th", "twenty-fourth"),
        ("Edward II", "Edward the Second"), ("Edward I", "Edward the First"), ("2 or 3", "two or three"),
        ("two or 3", "two or three"), ("20 ", "twenty ")]


def spoken(tx):
    for a, b in NUMS:
        tx = tx.replace(a, b)
    return tx


def finish(out):
    import re
    tf0 = json.loads((out / "target.json").read_text())["f0"]
    cands = {}
    for p in sorted((out / "cand").glob("*.json")):
        meta = json.loads(p.read_text()); cands.setdefault(meta["line"], []).append(meta)
    cl = clap_scores([out / "cand" / f"{m['line']}_{m['ref']}_t{m['take']}.wav" for c in cands.values() for m in c])
    rep = [f"s24 grave take median f0 {tf0:.1f} Hz", f"CLAP + '{CLAP_POS}' vs {CLAP_NEG}", ""]
    pick_dir = out / "pick"; pick_dir.mkdir(exist_ok=True)
    picks = {}
    for ln in LINES:
        c = cands.get(ln, [])
        if not c:
            rep.append(f"{ln}: NO TAKES"); continue
        words = len(LINES[ln].split())
        for m in c:
            m["asr"] = spoken(m["asr"]); m["match"] = match_score(m["asr"], LINES[ln], LINES[ln])
            m["clap"] = cl[str(out / "cand" / f"{m['line']}_{m['ref']}_t{m['take']}.wav")][0]
            pace = m["dur"] / words
            extra = len(re.findall(r"[a-z']+", m["asr"].lower())) - words
            m["score"] = (3 * m["match"] - 6 * abs(np.log(max(m["f0"], 1) / tf0)) - 6 * max(0, 0.38 - pace)
                          - 4 * max(0, pace - 0.62) + 1.5 * m["clap"] - 0.6 * max(0, extra)
                          - 3 * max(0, m["gap"] - 0.9) - 20 * m["clip"] - (4 if m["match"] < 0.85 else 0))
        c.sort(key=lambda m: -m["score"]); best = c[0]; picks[ln] = best
        rep.append(f"{ln}: {LINES[ln]}")
        for m in c[:4]:
            rep.append(f"   {m['score']:6.2f} {m['ref']:5s} t{m['take']} ex{m['exaggeration']} {m['dur']:.2f}s "
                       f"f0 {m['f0']:.0f} m{m['match']:.2f} clap {m['clap']:+.3f} gap {m['gap']:.2f} :: {m['asr']}")
    clips_dir = out / "clips"; clips_dir.mkdir(exist_ok=True)
    manifest = {}
    for clip, keys in CLIPS.items():
        parts = []
        for k in keys:
            if k not in picks:
                parts = None; break
            m = picks[k]
            w, sr = sf.read(out / "cand" / f"{m['line']}_{m['ref']}_t{m['take']}.wav", dtype="float32")
            parts += [w, np.zeros(int((PAUSE_DATE if k.endswith("_date") else PAUSE) * sr), np.float32)]
        if not parts:
            rep.append(f"clip {clip}: missing sentences"); continue
        full = np.concatenate(parts[:-1]); full = full / (np.abs(full).max() + 1e-9) * 0.708
        tmp = clips_dir / f"_{clip}.wav"; sf.write(tmp, full, SR_GEN, subtype="PCM_16")
        wav = clips_dir / f"{clip}.wav"; m4a = clips_dir / f"{clip}.m4a"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", f"atempo={TEMPO},loudnorm=I=-18:TP=-2:LRA=11", "-ar", str(SR_GEN), str(wav)], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-ac", "1", "-ar", "44100", "-c:a", "aac", "-b:a", "64k",
                        "-movflags", "+faststart", str(m4a)], check=True)
        tmp.unlink()
        d = sf.info(wav).duration
        bank = clip.rsplit("_", 1)[0]          # camp_<m><s>
        manifest.setdefault(bank, {})[clip.rsplit("_", 1)[1]] = {"files": [m4a.name], "volume": 1.0}
        rep.append(f"clip {clip}: {d:.1f}s  <- " + " + ".join(f"{k}:{picks[k]['ref']}/t{picks[k]['take']}" for k in keys))
    (clips_dir / "camp_manifest.json").write_text(json.dumps(manifest, indent=1))
    (out / "picks.json").write_text(json.dumps({k: {"file": f"cand/{m['line']}_{m['ref']}_t{m['take']}.wav", "text": LINES[k]}
                                                for k, m in picks.items()}, indent=1))
    (out / "report.txt").write_text("\n".join(rep) + "\n"); print("\n".join(rep))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out_campaign"); ap.add_argument("--takes", type=int, default=4)
    ap.add_argument("--mission", default=""); ap.add_argument("--lines", default="")
    ap.add_argument("--finish", action="store_true")
    a = ap.parse_args()
    out = Path(a.out); (out / "cand").mkdir(parents=True, exist_ok=True)
    if a.finish:
        finish(out); return
    keys = a.lines.split(",") if a.lines else [k for k in LINES if not a.mission or k.startswith(a.mission)]
    stage_gen(out, keys, a.takes)


if __name__ == "__main__":
    main()
