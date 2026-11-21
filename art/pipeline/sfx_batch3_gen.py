#!/usr/bin/env python3
"""SFX batch 3, Spark side: raw Chatterbox takes of the villager-created 'ssh-ha' in the English villager voices.

Reuses the vill_m / vill_f seed references from make_voices.py (out/refs/<voice>_seed.wav, Kokoro am_michael / af_bella).
Non-words are spelled phonetically; several seeds per spelling; Whisper (small.en) transcript stored for a sanity look.
Run on the Spark through the claim wrapper:
  ssh spark 'cd ~/voice && ~/bin/spark-claim -g -n "medieval sfx3" -d "villager spawn grunts" -m 10 -- nice -n 10 venv/bin/python sfx_batch3_gen.py --out ~/voice/sfx3'
Output: OUT/<voice>/<slug>_s<seed>.wav (raw 24 kHz) + takes.json. The Mac side (sfx_batch3_build.py) trims, shapes and ranks.
"""
import argparse, json, re
from pathlib import Path
import numpy as np, soundfile as sf

LINES = [  # (slug, spelling)
    ("sshha", "Shh-hah!"), ("sshha2", "Sshh... hah!"), ("shha", "Sh, ha!"),
    ("heha", "Heh-ha!"), ("hupha", "Hup-ha!"), ("hah", "Hah!"), ("huh", "Huh-ha!"), ("hup", "Hup!"),
]
GRID = [(0.6, 0.4, 0.8), (0.8, 0.3, 0.9)]
SEEDS = range(4)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--refs", default=str(Path.home() / "voice/out/refs"))
    a = ap.parse_args()
    import torch
    from chatterbox.tts import ChatterboxTTS
    from transformers import pipeline
    import librosa
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    model = ChatterboxTTS.from_pretrained(device="cuda")
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small.en", device="cuda")
    meta = []
    for v in ("vill_m", "vill_f"):
        (out / v).mkdir(exist_ok=True)
        model.prepare_conditionals(str(Path(a.refs) / f"{v}_seed.wav"), exaggeration=0.5)
        for slug, text in LINES:
            for gi, (ex, cfg, temp) in enumerate(GRID):
                for seed in SEEDS:
                    torch.manual_seed(1000 + seed); torch.cuda.manual_seed_all(1000 + seed)
                    w = model.generate(text, exaggeration=ex, cfg_weight=cfg, temperature=temp).squeeze().cpu().numpy().astype(np.float32)
                    tx = asr({"raw": librosa.resample(w, orig_sr=24000, target_sr=16000), "sampling_rate": 16000})["text"].strip()
                    name = f"{slug}_g{gi}_s{seed}"
                    sf.write(out / v / f"{name}.wav", w, 24000)
                    meta.append(dict(voice=v, name=name, text=text, exaggeration=ex, cfg_weight=cfg, temperature=temp, seed=1000 + seed, asr=tx))
                    print(v, name, f"{len(w)/24000:.2f}s", repr(tx), flush=True)
    (out / "takes.json").write_text(json.dumps(meta, indent=1))

if __name__ == "__main__":
    main()
