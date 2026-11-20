#!/usr/bin/env python3
"""Second-opinion ranking of the UI / event cue candidates (make_sfx.py --ui) with CLAP (laion/clap-htsat-unfused), since nobody can listen to
200 clips: each master is scored as similarity to a description of the sound minus the best of the negatives (electronic beeps, a notification chime,
a voice, glitch noise). Runs in the sa3-sfx image, after `make_sfx.py post`:

    scp art/pipeline/clap_rank_ui.py spark:~/ma_snd/
    ssh spark 'cd ~/ma_snd && HF_HUB_OFFLINE=1 ./run.sh python /work/clap_rank_ui.py --out /work/out_ui'

Prints the ranking per sound and writes out_ui/clap_rank.json ({sound: [[candidate id, score, positive similarity], ...]}); feed the winners to
`make_sfx.py post --pick sound=p0_s3,p1_s2`.
"""
import argparse
import glob
import json
import os
import warnings

warnings.filterwarnings("ignore")
import numpy as np
import soundfile as sf
import torch
import torchaudio
from transformers import ClapModel, ClapProcessor

DESC = {
    "ui_select": "a single soft wooden tap, a short dry tick of a fingertip on wood",
    "ui_ok": "a muted wooden knock, a quill click on parchment",
    "ui_no": "a dull low wooden thud, a muffled thump",
    "ui_coin": "coins clinking in a leather pouch",
    "ui_pause": "a soft cloth and leather rustle, a gentle drum thump",
    "ui_resume": "a light cloth snap and leather creak, a soft tap",
    "ui_attack": "a low war drum hit with a sword scrape",
    "ui_done": "wooden mallet knocks on a timber beam, carpentry hammering",
    "war_horn": "a medieval war horn blast, an animal horn blown once",
    "ui_victory": "a triumphant medieval brass horn fanfare",
    "ui_defeat": "slow low drum beats fading away, a distant rumble",
    "hand_gonne_shot": "a single gunshot, a black powder gun firing",
}
# the gun is judged against what a noise burst can be mistaken for
NEG_SOUND = {"hand_gonne_shot": ["a snare drum hit", "a door slamming", "white noise, static, rain", "an electronic beep", "applause", "a firework whistle"]}
NEG = ["an electronic beep, a pure sine wave tone", "a computer notification chime", "a human voice speaking", "digital glitch static noise"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out_ui")
    ap.add_argument("--sounds", nargs="*", default=list(DESC))
    ap.add_argument("--top", type=int, default=6)
    a = ap.parse_args()
    m = ClapModel.from_pretrained("laion/clap-htsat-unfused").eval()
    p = ClapProcessor.from_pretrained("laion/clap-htsat-unfused")

    def T(x):
        if torch.is_tensor(x):
            return x
        return x.pooler_output if getattr(x, "pooler_output", None) is not None else x[0]

    out = {}
    for name in a.sounds:
        files = sorted(glob.glob(os.path.join(a.out, "masters", f"{name}_*p*.wav")))
        if not files:
            continue
        negs = NEG_SOUND.get(name, NEG)
        ti = p(text=[DESC[name]] + negs, return_tensors="pt", padding=True)
        with torch.no_grad():
            te = T(m.get_text_features(**ti))
            te = te / te.norm(dim=-1, keepdim=True)
        rows = []
        for f in files:
            w, sr = sf.read(f, dtype="float32")
            w = w.mean(1) if w.ndim > 1 else w
            w = torchaudio.transforms.Resample(sr, 48000)(torch.from_numpy(w)).numpy()
            ai = p(audio=[w], sampling_rate=48000, return_tensors="pt")
            with torch.no_grad():
                ae = T(m.get_audio_features(**ai))
                ae = ae / ae.norm(dim=-1, keepdim=True)
            s = (ae @ te.T)[0].numpy()
            rows.append([os.path.basename(f)[len(name) + 1:-4], float(s[0] - max(s[1:])), float(s[0])])
        rows.sort(key=lambda r: -r[1])
        out[name] = rows
        print(name, flush=True)
        for r in rows[:a.top]:
            print(f"  {r[1]:+.3f} pos {r[2]:.3f} {r[0]}", flush=True)
    json.dump(out, open(os.path.join(a.out, "clap_rank.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
