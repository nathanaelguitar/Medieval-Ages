#!/usr/bin/env python3
"""Battle cries from Gemini TTS, everything else from the local models (make_voices.py).

The user's call (2026-10-18): the local Chatterbox Multilingual takes are good enough for the calm
lines, but a war cry lives on tone and expression, so the soldiers' ``attack`` set comes from Gemini
2.5 Flash TTS with the prebuilt voice Charon. This script replaces <voice>_attack_<n>.wav in a
make_voices.py output (``out_fr/game``) with Gemini takes, keeping the local ones beside them.

Runs on the Spark, after ``make_voices.py ... post`` has written the game picks:

    scp art/pipeline/gemini_battlecries.py art/pipeline/make_voices.py spark:~/voice/
    ssh spark 'cd ~/voice && venv/bin/python gemini_battlecries.py --voice soldier_fr --out out_fr'
    rsync -a spark:~/voice/out_fr/ art/out/voice_fr/

GEMINI_API_KEY is read from ~/.openclaw/.env (or the environment) and never printed. The free tier
allows a few requests a minute, so requests are spaced; a 429 stops the run and a rerun continues
from the takes already on disk. Takes are scored with the multilingual Whisper (CPU) against the
TTS text and the gloss, like make_voices.py, and the best ``--picks`` per line become game files.
"""
import argparse
import base64
import difflib
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).parent))
import make_voices as mv  # noqa: E402

MODEL = "gemini-2.5-flash-preview-tts"
SR = 24000
# What Gemini is given per voice: the persona (how to say it) and the language for Whisper.
PERSONA = {
    "soldier_fr": ("You are a Frankish knight in the year 1100, charging into battle. Shout this Old French "
                   "war cry once, loud, hoarse and fierce, with a French accent: ", "fr"),
}
# Gemini reads the first spelling; Old French spellings it would misread get a modern stand-in that
# sounds the same, in the same order as the voice's attack lines (the file numbering follows it).
SAY = {
    "soldier_fr": ["Monjoie !", "Ferez, barons !", "Sur eux !", "Pour le roi !", "Avant !", "Occiez-les !",
                   "Aux armes !", "Dieu aïe !"],
}


def api_key():
    k = os.environ.get("GEMINI_API_KEY")
    if k:
        return k
    for line in (Path.home() / ".openclaw/.env").read_text().splitlines():
        m = re.match(r"\s*(?:export\s+)?GEMINI_API_KEY\s*=\s*(.*)$", line)
        if m:
            return m.group(1).split("#")[0].strip().strip("\"'")
    sys.exit("no GEMINI_API_KEY")


def tts(key, prompt, voice):
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    r = json.load(urllib.request.urlopen(req, timeout=120))
    pcm = base64.b64decode(r["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="soldier_fr")
    ap.add_argument("--out", default="out_fr")
    ap.add_argument("--gemini-voice", default="Charon")
    ap.add_argument("--takes", type=int, default=2)
    ap.add_argument("--picks", type=int, default=2)
    ap.add_argument("--gap", type=float, default=21.0, help="seconds between requests (free-tier rate limit)")
    a = ap.parse_args()

    out = Path(a.out)
    lines = mv.VOICES[a.voice]["lines"]["attack"]
    say, (persona, lang) = SAY[a.voice], PERSONA[a.voice]
    assert len(say) == len(lines)
    cand = out / "gemini" / a.voice
    cand.mkdir(parents=True, exist_ok=True)

    key = api_key()
    for i, text in enumerate(say):
        for t in range(a.takes):
            p = cand / f"{a.voice}_attack_{i}_g{t}.wav"
            if p.exists():
                continue
            try:
                w = tts(key, persona + text, a.gemini_voice)
            except urllib.error.HTTPError as e:
                mv.log("gemini", e.code, "- stopping; rerun later to continue" if e.code == 429 else e.read()[:200])
                if e.code == 429:
                    sys.exit(2)
                continue
            sf.write(p, w, SR)
            mv.log("take", p.name, f"{len(w) / SR:.2f}s")
            time.sleep(a.gap)

    from transformers import pipeline
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device="cpu")
    game = out / "game"
    keep = out / "game_local_attack"
    keep.mkdir(exist_ok=True)
    man_p = game / "voice_manifest.json"
    man = json.loads(man_p.read_text())
    files, report = [], []
    for i, (tts_text, display, gloss) in enumerate(lines):
        scored = []
        for p in sorted(cand.glob(f"{a.voice}_attack_{i}_g*.wav")):
            w, sr = sf.read(p, dtype="float32")
            heard = asr({"raw": w, "sampling_rate": sr}, generate_kwargs={"language": lang, "task": "transcribe"})["text"]
            s = max(difflib.SequenceMatcher(None, mv.norm_text(heard), mv.norm_text(x)).ratio()
                    for x in (say[i], display, gloss, *tts_text.split("|")))
            scored.append((s, p, heard))
        scored.sort(key=lambda x: -x[0])
        for k, (s, p, heard) in enumerate(scored[:a.picks]):
            n = i * a.picks + k + 1
            dst = game / f"{a.voice}_attack_{n}.wav"
            if dst.exists() and not (keep / dst.name).exists():
                shutil.copy2(dst, keep / dst.name)
            w, sr = sf.read(p, dtype="float32")
            w, _ = mv.trim_fade_norm(w, sr)
            sf.write(dst, mv.resample(w, sr, mv.SR_GAME), mv.SR_GAME, subtype="PCM_16")
            files.append(dst.name)
            report.append(f"{dst.name}  {s:.2f}  heard: {heard.strip()}  (from {p.name})")
    man["voices"][a.voice]["attack"]["files"] = files
    man.setdefault("models", {})[f"{a.voice}/attack"] = f"{MODEL}, prebuilt voice {a.gemini_voice}"
    man_p.write_text(json.dumps(man, indent=1, ensure_ascii=False))
    (out / "gemini" / f"{a.voice}_attack_report.txt").write_text("\n".join(report) + "\n")
    print("\n".join(report))


if __name__ == "__main__":
    main()
