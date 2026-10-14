"""The two kings' lines for the chess short (Chatterbox on the Spark, same recipe as the grave
narrator take the user liked: ~/voice/narr_godspeed.py -> grave_0st, no pitch shift).

  BLUE king (hero), "Checkmate."  <- the tutorial narrator's seed (Kokoro bm_george), unchanged voice
  RED king (enemy), "Your move."  <- a second Kokoro seed (bm_lewis), so the two kings sound different

Calm, low, never shouted: exaggeration 0.45-0.6, cfg 0.25-0.4. Every take is transcribed (Whisper small.en)
and its median f0 measured; the report lists them so a take near the seed's own pitch is chosen
(neither a Vader-deep nor a high one).

    scp art/source/promo/chess/voices_chess.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python voices_chess.py'
    -> ~/voice/out_chess/{red,blue}_t<n>.wav (24 kHz mono, trimmed, -3 dBFS peak) + report.json
"""
import json, sys
from pathlib import Path
import numpy as np, soundfile as sf
sys.path.insert(0, str(Path.home() / "voice"))
from make_voices import gen_take, trim_fade_norm, Asr, match_score, median_f0, SR_GEN, log

out = Path.home() / "voice/out_chess"; out.mkdir(exist_ok=True)
refs = Path.home() / "voice/out_narr/refs"
SEED_TEXT = ("Long ago, when the kingdom was young, a small village stood at the edge of the great forest. "
             "Its people were few, but their hearts were brave, and their lord was wise and patient.")

red_seed = out / "red_seed.wav"
if not red_seed.exists():
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="b", repo_id="hexgrad/Kokoro-82M")
    w = np.concatenate([np.asarray(a, dtype=np.float32) for _, _, a in pipe(SEED_TEXT, voice="bm_lewis")])
    sf.write(red_seed, w, SR_GEN); log("red seed", len(w) / SR_GEN)

from chatterbox.tts import ChatterboxTTS
model = ChatterboxTTS.from_pretrained(device="cuda"); asr = Asr()
rep = {}
for who, seed_wav, text, grid in (
        ("red", red_seed, "Your move.", [(0.45, 0.3, 0.7), (0.5, 0.4, 0.75), (0.6, 0.3, 0.7)]),
        ("blue", refs / "narrator_seed.wav", "Checkmate.", [(0.5, 0.3, 0.7), (0.6, 0.25, 0.75), (0.45, 0.4, 0.7)])):
    f0_seed = median_f0(sf.read(seed_wav, dtype="float32")[0], SR_GEN)
    rep[who] = {"seed_f0": f0_seed, "takes": []}
    n = 0
    for exag, cfg, temp in grid:
        model.prepare_conditionals(str(seed_wav), exaggeration=exag)
        for s in range(4):
            w = gen_take(model, text, exag, cfg, temp, 100 + 10 * n + s)
            tx = asr(w, SR_GEN); m = match_score(tx, text, text)
            wt, _ = trim_fade_norm(w, SR_GEN)
            f0 = median_f0(wt, SR_GEN)
            name = f"{who}_t{n:02d}.wav"; sf.write(out / name, wt, SR_GEN)
            rep[who]["takes"].append({"file": name, "exag": exag, "cfg": cfg, "temp": temp, "asr": tx, "match": round(m, 3),
                                      "dur": round(len(wt) / SR_GEN, 3), "f0": f0})
            log(who, name, exag, cfg, temp, f"{m:.2f}", f"{len(wt)/SR_GEN:.2f}s", f"f0 {f0}", tx)
            n += 1
json.dump(rep, open(out / "report.json", "w"), indent=1)
log("done")
