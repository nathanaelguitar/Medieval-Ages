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
    "soldier_de": ("You are a Landsknecht of about 1500, a Doppelsoeldner of the Holy Roman Empire, charging into battle. "
                   "Shout this German war cry once, as loud as you can, hoarse and fierce, epic, with a German accent: ", "de"),
    "soldier_es": ("You are a Castilian soldier of about 1400-1500, charging into battle. Shout this Spanish "
                   "war cry once, as loud as you can, hoarse and fierce, epic, with a Castilian accent: ", "es"),
    "soldier_pt": ("You are a Portuguese soldier of about 1400-1500, charging into battle. Shout this Portuguese "
                   "war cry once, loud, hoarse and fierce, epic, with a European Portuguese accent: ", "pt"),
    "soldier_it": ("You are an Italian condottiero / Genoese crossbowman of about 1400, charging into battle. Shout this Italian "
                   "war cry once, loud, hoarse and fierce, epic, with an Italian accent: ", "it"),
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
    "soldier_de": dict(
        name="Landsknecht veteran", gender="male", lang="de-DE",
        voice="A hoarse, battle-hardened German Landsknecht mercenary in his thirties, deep gravelly voice with a strong "
              "German accent, built for roaring war cries.",
        style="a furious battle roar of a charging Landsknecht, shouted at the top of the lungs, hoarse, fierce and epic, "
              "one single cry"),
    "soldier_pt": dict(
        name="Portuguese soldier c. 1400", gender="male", lang="pt-PT",
        voice="A hoarse, battle-hardened Portuguese man-at-arms in his thirties, deep gravelly chest voice with a strong "
              "European Portuguese accent, built for roaring war cries; powerful but never shrill or piercing.",
        style="a furious battle roar of a charging Portuguese soldier, shouted at the top of the lungs, hoarse, fierce and epic, "
              "deep and full-chested, never shrill, one single cry"),
    "soldier_it": dict(
        name="Italian condottiero/crossbowman c. 1400", gender="male", lang="it-IT",
        voice="A hoarse, battle-hardened Italian condottiero and crossbowman in his thirties, c. 1400, deep gravelly chest voice with a "
              "strong northern Italian accent, built for roaring war cries; powerful but never shrill or piercing.",
        style="a furious battle roar of a charging Italian mercenary soldier, shouted at the top of the lungs, hoarse, fierce and epic, "
              "deep and full-chested, never shrill, one single cry"),
}
# --engine prebuilt38: a prebuilt voice (--gemini-voice) on a 3.8 model through the same interactions call; STYLE is its delivery.
STYLE = {
    "soldier_de": "a furious battle roar of a charging Landsknecht, shouted at the top of the lungs, hoarse, fierce and epic, "
                  "with a German accent, one single cry",
    "soldier_es": DESIGN["soldier_es"]["style"] + ", with a Castilian accent",
}
MODEL_DESIGN = "gemini-3.8-flash-tts"
API = "https://generativelanguage.googleapis.com/v1beta/"
# Gemini reads the first spelling; Old French spellings it would misread get a modern stand-in that
# sounds the same, in the same order as the voice's attack lines (the file numbering follows it).
SAY = {
    "soldier_fr": ["Monjoie !", "Ferez, barons !", "Sur eux !", "Pour le roi !", "Avant !", "Occiez-les !",
                   "Aux armes !", "Dieu aïe !"],
    # same order as ES_SOLDIER_LINES["attack"] in make_voices.py
    # same order as DE_SOLDIER_LINES["attack"] in make_voices.py (the TTS reads the modern spelling)
    "soldier_de": ["Hier, gut kaiserlich!", "Drauf, Brüder!", "Haut sie nieder!", "Für den Kaiser!", "Vorwärts!",
                   "Stecht sie nieder!", "Zu den Waffen!", "Gott mit uns!", "Sassa!"],
    "soldier_es": ["¡Santiago!", "¡Santiago y cierra, España!", "¡A ellos!", "¡Por el rey!", "¡Adelante!",
                   "¡Matadlos!", "¡A las armas!", "¡Dios nos ayude!"],
    # same order as PT_SOLDIER_LINES["attack"] in make_voices.py
    "soldier_pt": ["Portugal! Portugal!", "São Jorge!", "Pelo rei!", "Por Portugal!", "Aviz!", "Avante!",
                   "Matai-os!", "Às armas!", "Deus nos ajude!"],
    # same order as IT_SOLDIER_LINES["attack"] in make_voices.py
    "soldier_it": ["Avanti!", "San Giorgio!", "Per Genova!", "Viva San Marco!", "Per la Repubblica!", "Addosso!", "Ammazzateli!",
                   "Alle armi!", "Dio lo vuole!", "Dio ci aiuti!", "Mira!", "Scoccate!"],
}


# One styled direction per charged cry (what is being shouted, the feeling, the physical delivery): a specific prompt per cry gets a far better
# take than one generic "shout this" line, and the free/paid quota is spent on few, well-aimed requests.
CRY_STYLE = {
    ("soldier_es", 0): "one thunderous, full-chested war cry of a Castilian soldier invoking Saint James as he charges, hoarse and raw, "
                       "almost religious in its fervour, triumphant, a single shout carrying across a battlefield",
    ("soldier_es", 1): "the legendary Spanish charge cry, building from a roar on 'Santiago' into a ringing, defiant shout on 'cierra, España', "
                       "fierce and exalted, shouted to hundreds of men at once",
    ("soldier_es", 3): "a loud, proud, hard shout of loyalty to the king, deep chest voice, disciplined fury, one cry",
    ("soldier_es", 5): "a savage, snarling command bellowed at the top of the lungs, 'kill them', hoarse with rage, short and brutal",
    ("soldier_es", 7): "a desperate yet fierce prayer roared as the lines collide, 'God help us', voice cracking with emotion and courage",
    ("soldier_de", 0): "the Landsknecht rally shout for the emperor, booming and almost gleeful, a hardened mercenary roaring his pride and loyalty",
    ("soldier_de", 3): "a thunderous, proud shout of loyalty to the emperor, deep chest voice, disciplined fury, one cry",
    ("soldier_de", 7): "a deep, roaring, almost fanatical shout of faith, 'God is with us', solemn power and fury as the lines meet",
    ("soldier_de", 8): "the short, ferocious Teutonic hunting-and-battle cry, a sharp explosive 'Sa-sa!', wild, eager and bloodthirsty",
    ("soldier_pt", 0): "the national rally cry of Portugal roared twice, 'Portugal! Portugal!', proud and defiant, the second shout louder than the first, "
                       "a deep chest voice carrying across the field at Aljubarrota",
    ("soldier_pt", 1): "a thunderous, devout war cry invoking Saint George as the line charges, deep and raw, almost religious in its fervour, "
                       "triumphant, a single shout, full-chested and never shrill",
    ("soldier_pt", 2): "a loud, proud, hard shout of loyalty to the king, deep chest voice, disciplined fury, one short cry",
    ("soldier_pt", 4): "the rallying shout of the house of Aviz, King John's men, a sharp ringing 'A-viz!' roared with pride and fury, "
                       "deep and hoarse, one cry",
    ("soldier_pt", 8): "a desperate yet fierce prayer roared as the lines collide, 'God help us', voice cracking with emotion and courage, deep and hoarse",
    ("soldier_it", 1): "a thunderous, devout war cry invoking Saint George, the patron of Genoa, as the line charges, deep and raw, almost religious "
                       "in its fervour, triumphant, a single shout, full-chested and never shrill",
    ("soldier_it", 2): "a proud, ringing shout for the city of Genoa, 'Per Genova!', deep chest voice, civic pride and disciplined fury, one cry",
    ("soldier_it", 3): "the great Venetian rally cry, 'Viva San Marco!', roared with pride and exultation, the 'San Marco' rolling out long and ringing, "
                       "deep and hoarse, shouted to hundreds of men at once",
    ("soldier_it", 4): "a loud, solemn and defiant shout for the Republic, 'Per la Repubblica!', deep chest voice, stern civic fury, one cry",
    ("soldier_it", 8): "the crusaders' cry 'Dio lo vuole!', roared in fierce, near-fanatical conviction, solemn power and fury, deep and hoarse",
    ("soldier_it", 9): "a desperate yet fierce prayer roared as the lines collide, 'God help us', voice cracking with emotion and courage, deep and hoarse",
}


# Owner (2026-11-20): only the CHARGED cries need Gemini (a custom designed voice, never the prebuilt ones): religious words and anything
# about the king or emperor, plus the Teutonic Sassa!. Plain action cries (A ellos, Adelante, Matadlos, Vorwaerts, Drauf, Stecht ...)
# stay on the local Chatterbox takes. Indices follow SAY above.
CHARGED = {
    "soldier_es": [0, 1, 3, 5, 7],     # ¡Santiago!, ¡Santiago y cierra, España!, ¡Por el rey!, ¡Matadlos! (KILL THEM, owner), ¡Dios nos ayude!
    "soldier_de": [0, 3, 7, 8],        # Hier, gut kaiserlich!, Für den Kaiser!, Gott mit uns!, Sassa!
    "soldier_pt": [0, 1, 2, 4, 8],     # Portugal! Portugal!, São Jorge!, Pelo rei!, Aviz!, Deus nos ajude!  (custom designed voice only, never Charon)
    "soldier_it": [1, 2, 3, 4, 8, 9],  # San Giorgio!, Per Genova!, Viva San Marco!, Per la Repubblica!, Dio lo vuole!, Dio ci aiuti!  (custom designed voice only)
    "soldier_fr": [0, 3, 7],           # Monjoie !, Pour le roi !, Dieu aïe !  (already rendered)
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


def tts(key, prompt, voice, model=MODEL):
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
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


def tts_design(key, text, style, voice_id, model=MODEL_DESIGN):
    """voice_id is a designed ``voice_...`` id or a prebuilt voice name; both go in speech_config."""
    r = _post(key, "interactions", {
        "model": model, "response_format": {"type": "audio"},
        "input": [{"type": "user_input", "content": [
            {"type": "text", "text": text, "annotations": [{"type": "speech_metadata", "style": style}]}
            if "3.8" in model else {"type": "text", "text": "Shout this as " + style + ": " + text}]}],   # 3.1 has no speech_metadata
        "generation_config": {"speech_config": [{"voice": voice_id}]}})
    for st in r.get("steps", []):
        for c in st.get("content", []) if st.get("type") == "model_output" else []:
            if c.get("type") == "audio" or "data" in c:
                import io
                raw = base64.b64decode(c["data"])
                if raw[:4] == b"RIFF":
                    w, sr = sf.read(io.BytesIO(raw), dtype="float32")
                else:                              # 3.1 sends headerless 16-bit 24 kHz PCM
                    w, sr = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0, SR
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


def _env_db(w, sr, ms=5.0):
    n = max(1, int(sr * ms / 1000))
    e = np.sqrt(np.convolve(w ** 2, np.ones(n) / n, mode="same"))
    return 20 * np.log10(e / (np.abs(w).max() + 1e-9) + 1e-9)


def finish_clip(w, sr, exp_end=None, fade_ms=18.0, gap_cut=True):
    """End a clip the way a sound editor would (owner's rule).  Returns (wave, note, uncertain).

    * Extra speech after the real line: leave the real line's natural decay alone and cut ~10 ms BEFORE the extra speech
      begins (its onset: the envelope rises above -35 dB re peak after a dip below -45 dB), on the nearest zero crossing
      earlier than that point, then a 8 ms fade.  The scan starts at exp_end (seconds, the last expected word's end from
      Whisper) or, without it, at the first dip of > 0.45 s.  An extra line with no dip below -45 dB cannot be cut cleanly:
      the clip is kept and flagged uncertain (cut by hand).
    * No extra speech: keep the tail until the envelope falls below -50 dB, then a fade of ``fade_ms``.
    """
    w = w.astype(np.float32).copy()
    db = _env_db(w, sr)
    loud = np.nonzero(db > -35)[0]
    if len(loud) == 0:
        return w, "silent", True
    note, unc, cut = "", False, None
    quiet = db < -45
    k = int((exp_end if exp_end is not None else 0) * sr)
    k = min(max(k, loud[0]), len(w) - 1)
    # first dip after the real line's end (or, with no expected end, after the first sound)
    while k < len(w) and not quiet[k]:
        k += 1
    dip0 = k
    while k < len(w):
        if db[k] > -35:                                    # an onset after a dip
            if exp_end is not None or (gap_cut and (k - dip0) > 0.45 * sr):
                cut = k
            break
        k += 1
    if cut is not None:
        c = max(loud[0], cut - int(sr * 0.010))
        zc = np.nonzero(np.signbit(w[:c]) != np.signbit(w[1:c + 1]))[0]
        c = int(zc[-1]) if len(zc) else c
        w = w[:c]
        f = int(sr * 0.008)
        w[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
        return w, f"cut extra speech at {c / sr:.2f}s (onset {cut / sr:.2f}s)", False
    if exp_end is not None and loud[-1] > (exp_end + 0.25) * sr and not np.any(quiet[int(exp_end * sr):loud[-1]]):
        note, unc = "extra speech runs into the line with no gap: cut by hand", True
    below = np.nonzero(db > -50)[0]
    end = min(len(w), below[-1] + 1 if len(below) else len(w))
    w = w[:end]
    f = min(len(w) // 2, int(sr * fade_ms / 1000))
    abrupt = np.sqrt(np.mean(w[-int(sr * 0.008):] ** 2)) / (np.abs(w).max() + 1e-9) > 0.05
    w[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    return w, (note + ("; " if note else "") + ("abrupt end faded" if abrupt else "")).strip("; "), unc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="soldier_fr")
    ap.add_argument("--out", default="out_fr")
    ap.add_argument("--gemini-voice", default="Charon")
    ap.add_argument("--engine", choices=["prebuilt", "design", "prebuilt38"], default="prebuilt")
    ap.add_argument("--model", default=MODEL_DESIGN, help="design/prebuilt38 engines; gemini-3.8-flash-lite-tts has its own free quota")
    ap.add_argument("--takes", type=int, default=2)
    ap.add_argument("--picks", type=int, default=2)
    ap.add_argument("--pick-from", default="", help="comma list of take tags that may become game files (default: the engine's own tag)")
    ap.add_argument("--min-score", type=float, default=0.75, help="Whisper match a take needs to become a game file")
    ap.add_argument("--no-pick", action="store_true", help="only generate takes and write audition clips; leave the game files alone")
    ap.add_argument("--keep-local", action="store_true", help="a cry with no take of the picked tag keeps its local Chatterbox game files (instead of being dropped)")
    ap.add_argument("--no-gen", action="store_true", help="skip the API; just score / pick the takes on disk")
    ap.add_argument("--only", default="", help="comma list of cry indices to render (default all); --charged renders the CHARGED table")
    ap.add_argument("--charged", action="store_true")
    ap.add_argument("--start", type=int, default=0, help="first take number (use 10 to add fresh takes beside older ones)")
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
    voice_id = design_voice(key, a.voice, out / "gemini" / f"{a.voice}_voice_id.txt") if design else (
        a.gemini_voice if a.engine == "prebuilt38" else None)
    tag = ("l" if "lite" in a.model else "g") if design else (a.gemini_voice if a.engine == "prebuilt38" else "g")
    if a.engine == "prebuilt38" and "lite" in a.model:
        tag += "Lt"
    if a.engine == "prebuilt" and "2.5" in a.model:
        tag = a.gemini_voice + ("Pro" if "pro" in a.model else "Fl")
    only = set(CHARGED.get(a.voice, [])) if a.charged else {int(x) for x in a.only.split(",") if x.strip()}
    for i, text in enumerate(say):
        if only and i not in only:
            continue
        for t in range(a.start, a.start + (0 if a.no_gen else a.takes)):
            p = cand / f"{a.voice}_attack_{i}_{tag}{t}.wav"
            if p.exists():
                continue
            try:
                if a.engine != "prebuilt":
                    style = CRY_STYLE.get((a.voice, i)) or (DESIGN[a.voice]["style"] if design else STYLE[a.voice])
                    w, SR_ = tts_design(key, text, style, voice_id, a.model)
                else:
                    w = tts(key, persona + text, a.gemini_voice, a.model if "2.5" in a.model else MODEL)
            except urllib.error.HTTPError as e:
                mv.log("gemini", e.code, e.read()[:400], "- stopping; rerun later to continue" if e.code == 429 else "")
                sys.exit(2)                      # 429 or anything else: stop, never hammer
            except (KeyError, IndexError, RuntimeError) as e:     # the model answered without audio (it sometimes does)
                mv.log("no audio for", p.name, repr(e))
                time.sleep(a.gap)
                continue
            sr_out = SR_ if a.engine != "prebuilt" else SR
            sf.write(p, w, sr_out)
            mv.log("take", p.name, f"{len(w) / sr_out:.2f}s")
            time.sleep(a.gap)

    from transformers import pipeline
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device="cpu")
    game = out / "game"
    keep = out / "game_local_attack"
    aud = out / "gemini" / "audition"
    aud.mkdir(exist_ok=True)
    pick_tags = [t for t in (a.pick_from.split(",") if a.pick_from else [tag]) if t]
    files, report, pending_local = [], [], []
    for i, (tts_text, display, gloss) in enumerate(lines):
        scored = []
        for p in sorted(cand.glob(f"{a.voice}_attack_{i}_*.wav")):
            w, sr = sf.read(p, dtype="float32")
            w, note, _unc = finish_clip(w, sr)
            heard = asr({"raw": w, "sampling_rate": sr}, generate_kwargs={"language": lang, "task": "transcribe"})["text"]
            s = max(difflib.SequenceMatcher(None, mv.norm_text(heard), mv.norm_text(x)).ratio()
                    for x in (say[i], display, *tts_text.split("|")))   # not the English gloss: a cry read in English must not pass
            dur, gap, rms, clip = quality(w, sr)
            # whisper match first; then a take that is too long, has a long silence inside, clips or is quiet loses
            s -= 0.15 * (dur > 4.0) + 0.15 * (gap > 0.5) + 0.3 * clip + 0.004 * max(0.0, -22.0 - rms)
            scored.append((s, p, heard, w, sr, note))
        scored.sort(key=lambda x: -x[0])

        def render(w, sr, dst):
            w, _ = mv.trim_fade_norm(w, sr)
            sf.write(dst, mv.resample(w, sr, mv.SR_GAME), mv.SR_GAME, subtype="PCM_16")

        seen = set()                          # the best take of every voice tag for the audition page
        for s, p, heard, w, sr, note in scored:
            t = p.stem.rsplit("_", 1)[1].rstrip("0123456789")
            if t not in seen:
                seen.add(t)
                render(w, sr, aud / f"{a.voice}_attack_{i}_{t}.wav")
                report.append(f"audition {a.voice}_attack_{i}_{t}  {s:.2f}  heard: {heard.strip()}  {note}  (from {p.name})")
        if a.no_pick:
            continue
        pool = [x for x in scored if x[1].stem.rsplit("_", 1)[1].rstrip("0123456789") in pick_tags]
        good = [x for x in pool if x[0] >= a.min_score] or pool[:1]       # a take Whisper cannot recognise is not a pick
        if a.keep_local and not pool and not a.no_pick:
            keep.mkdir(exist_ok=True)
            for old in sorted(game.glob(f"{a.voice}_attack_*.wav")):    # local files of this cry: numbered 2i+1, 2i+2 by make_voices.py post
                if int(old.stem.rsplit("_", 1)[1]) in (2 * i + 1, 2 * i + 2) and not (keep / old.name).exists():
                    shutil.copy2(old, keep / old.name)
            for old_n in (2 * i + 1, 2 * i + 2):
                src = keep / f"{a.voice}_attack_{old_n}.wav"
                if src.exists():
                    n = len(files) + 1
                    dst = game / f"{a.voice}_attack_{n}.wav"
                    w0, sr0 = sf.read(src, dtype="float32")
                    sf.write((game / ("pending_" + dst.name)), w0, sr0, subtype="PCM_16")
                    pending_local.append((dst, (game / ("pending_" + dst.name))))
                    files.append(dst.name)
                    report.append(f"{dst.name}  local take kept (from {src.name})")
        for k, (s, p, heard, w, sr, note) in enumerate(good[:a.picks]):
            n = len(files) + 1
            dst = game / f"{a.voice}_attack_{n}.wav"
            keep.mkdir(exist_ok=True)
            for old in game.glob(f"{a.voice}_attack_*.wav"):           # the local takes stay beside the Gemini ones
                if not (keep / old.name).exists():
                    shutil.copy2(old, keep / old.name)
            render(w, sr, dst)
            files.append(dst.name)
            report.append(f"{dst.name}  {s:.2f}  heard: {heard.strip()}  {note}  (from {p.name})")
    if not a.no_pick:
        for dst, tmp in pending_local:        # written last: the numbering shifts, so never overwrite a file another cry still has to copy
            tmp.replace(dst)
        for stale in game.glob(f"{a.voice}_attack_*.wav"):             # numbering is sequential; drop leftovers (backed up in keep)
            if stale.name not in files:
                stale.unlink()
        man_p = game / "voice_manifest.json"
        man = json.loads(man_p.read_text())
        man["voices"][a.voice]["attack"]["files"] = files
        man.setdefault("models", {})[f"{a.voice}/attack"] = (
            f"{a.model}, designed voice {voice_id}" if design else f"{a.model if a.engine == 'prebuilt38' else MODEL}, "
            f"prebuilt voice {a.gemini_voice}")
        man_p.write_text(json.dumps(man, indent=1, ensure_ascii=False))
    (out / "gemini" / f"{a.voice}_attack_report.txt").write_text("\n".join(report) + "\n")
    print("\n".join(report))


if __name__ == "__main__":
    main()
