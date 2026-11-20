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
    "soldier_es": ("You are a Castilian soldier of about 1400-1500, charging into battle. Shout this Spanish "
                   "war cry once, as loud as you can, hoarse and fierce, epic, with a Castilian accent: ", "es"),
}
# --engine design (gemini-3.8-flash-tts): a voice the Gemini API designs from a description (POST /v1beta/voices,
# type "prompted", stored in the project; the id is cached in <out>/gemini/<voice>_voice_id.txt), and the delivery goes
# in a speech_metadata ``style`` annotation while the text stays the verbatim cry.  Permanent traits (age, accent,
# timbre) belong in the voice description, the situational delivery in the style.
DESIGN = {
    "soldier_es": dict(
        name="Castilian war veteran", gender="male", lang="es-ES",
        voice="A hoarse, battle-hardened Castilian man-at-arms in his thirties, deep gravelly voice with a strong "
              "Castilian Spanish accent, built for roaring war cries.",
        style="a furious battle roar of a charging soldier, shouted at the top of the lungs, hoarse, fierce and epic, "
              "one single cry"),
}
MODEL_DESIGN = "gemini-3.8-flash-tts"
API = "https://generativelanguage.googleapis.com/v1beta/"
# Gemini reads the first spelling; Old French spellings it would misread get a modern stand-in that
# sounds the same, in the same order as the voice's attack lines (the file numbering follows it).
SAY = {
    "soldier_fr": ["Monjoie !", "Ferez, barons !", "Sur eux !", "Pour le roi !", "Avant !", "Occiez-les !",
                   "Aux armes !", "Dieu aïe !"],
    # same order as ES_SOLDIER_LINES["attack"] in make_voices.py
    "soldier_es": ["¡Santiago!", "¡Santiago y cierra, España!", "¡A ellos!", "¡Por el rey!", "¡Adelante!",
                   "¡Matadlos!", "¡A las armas!", "¡Dios nos ayude!"],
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


def _post(key, path, body):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    return json.load(urllib.request.urlopen(req, timeout=180))


def design_voice(key, voice, cache):
    """The stored designed voice id for this voice (created once, then reused from the cache file)."""
    if cache.exists():
        return cache.read_text().strip()
    d = DESIGN[voice]
    r = _post(key, "voices", {"store": True, "voice": {
        "model": MODEL_DESIGN, "type": "prompted", "display_name": d["name"], "gender": d["gender"],
        "language_code": d["lang"], "prompted": {"input": d["voice"]}}})
    cache.write_text(r["id"])
    return r["id"]


def tts_design(key, text, style, voice_id):
    r = _post(key, "interactions", {
        "model": MODEL_DESIGN, "response_format": {"type": "audio"},
        "input": [{"type": "user_input", "content": [{"type": "text", "text": text, "annotations": [
            {"type": "speech_metadata", "style": style}]}]}],
        "generation_config": {"speech_config": [{"voice": voice_id}]}})
    for st in r.get("steps", []):
        for c in st.get("content", []) if st.get("type") == "model_output" else []:
            if c.get("type") == "audio" or "data" in c:
                import io
                w, sr = sf.read(io.BytesIO(base64.b64decode(c["data"])), dtype="float32")
                return (w.mean(axis=1) if w.ndim > 1 else w), sr
    raise RuntimeError("no audio in response")


def quality(w, sr):
    """(duration s, longest silence inside the cry s, loudness dBFS RMS of the voiced part, clipped?)"""
    env = np.sqrt(np.convolve(w ** 2, np.ones(int(sr * 0.02)) / int(sr * 0.02), mode="same"))
    on = np.nonzero(env > env.max() * 10 ** (-40 / 20))[0]
    if len(on) < 2:
        return 0.0, 0.0, -99.0, False
    seg = env[on[0]:on[-1]] > env.max() * 10 ** (-40 / 20)
    gap = best = 0
    for v in seg:
        gap = 0 if v else gap + 1
        best = max(best, gap)
    voiced = w[on[0]:on[-1]]
    rms = 20 * np.log10(np.sqrt(np.mean(voiced ** 2)) + 1e-9)
    return (on[-1] - on[0]) / sr, best / sr, float(rms), bool(np.abs(w).max() >= 0.999)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="soldier_fr")
    ap.add_argument("--out", default="out_fr")
    ap.add_argument("--gemini-voice", default="Charon")
    ap.add_argument("--engine", choices=["prebuilt", "design"], default="prebuilt")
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
    design = a.engine == "design"
    voice_id = design_voice(key, a.voice, out / "gemini" / f"{a.voice}_voice_id.txt") if design else None
    for i, text in enumerate(say):
        for t in range(a.takes):
            p = cand / f"{a.voice}_attack_{i}_g{t}.wav"
            if p.exists():
                continue
            try:
                if design:
                    w, SR_ = tts_design(key, text, DESIGN[a.voice]["style"], voice_id)
                else:
                    w = tts(key, persona + text, a.gemini_voice)
            except urllib.error.HTTPError as e:
                mv.log("gemini", e.code, "- stopping; rerun later to continue" if e.code == 429 else e.read()[:200])
                if e.code == 429:
                    sys.exit(2)
                continue
            sr_out = SR_ if design else SR
            sf.write(p, w, sr_out)
            mv.log("take", p.name, f"{len(w) / sr_out:.2f}s")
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
            dur, gap, rms, clip = quality(w, sr)
            # whisper match first; then a take that is too long, has a long silence inside, clips or is quiet loses
            s -= 0.15 * (dur > 4.0) + 0.15 * (gap > 0.5) + 0.3 * clip + 0.004 * max(0.0, -22.0 - rms)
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
    man.setdefault("models", {})[f"{a.voice}/attack"] = (f"{MODEL_DESIGN}, designed voice {voice_id}" if design
                                                  else f"{MODEL}, prebuilt voice {a.gemini_voice}")
    man_p.write_text(json.dumps(man, indent=1, ensure_ascii=False))
    (out / "gemini" / f"{a.voice}_attack_report.txt").write_text("\n".join(report) + "\n")
    print("\n".join(report))


if __name__ == "__main__":
    main()
