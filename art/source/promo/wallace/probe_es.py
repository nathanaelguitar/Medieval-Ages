#!/usr/bin/env python3
"""Can the narrator pipeline speak convincing Latin American Spanish? A small probe before the Wallace
short's ES voice-over (Spark, ~/voice venv).

Candidates (each line x setting x 2 seeds):
  grave   Chatterbox Multilingual (language_id="es") cloned from the English narrator's grave s24 half
          (the EN voice; cross-lingual, so it may carry an English accent; cfg 0 is the documented mitigation)
  alex / santa   Chatterbox Multilingual cloned from a native Spanish seed (Kokoro em_alex / em_santa)
  kokoro_alex / kokoro_santa   plain Kokoro Spanish (the fallback)

Every take is transcribed by Whisper large-v3 (faster-whisper, CPU int8; run from the FastVideo venv, which
has it) twice: forced Spanish (match against the text, digits allowed) and with language detection (a
leaking English accent tends to show as a lower Spanish probability).

    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python probe_es.py gen out_es_probe'
    ssh spark 'cd ~/voice && CUDA_VISIBLE_DEVICES= nice ~/repos/FastVideo/.venv/bin/python probe_es.py asr out_es_probe'
"""
import json, re, sys, difflib, unicodedata
from pathlib import Path

HOME = Path.home()
LINES = {
    "p1": ("Mil doscientos noventa y siete. Wallace mata al sheriff inglés de Lanark... y Escocia se levanta.",
           "1297. Wallace mata al sheriff inglés de Lanark y Escocia se levanta."),
    "p2": ("Londres, agosto de mil trescientos cinco. Acusado de traición, responde que jamás juró lealtad a Eduardo.",
           "Londres, agosto de 1305. Acusado de traición, responde que jamás juró lealtad a Eduardo."),
}
SEEDS = {"alex": ("em_alex", "Esta es la historia de un hombre que se negó a arrodillarse. Escuchen con atención, porque así fue como sucedió."),
         "santa": ("em_santa", "Esta es la historia de un hombre que se negó a arrodillarse. Escuchen con atención, porque así fue como sucedió.")}
GRID = [(0.6, 0.5, 0.75), (0.7, 0.0, 0.75)]   # (exaggeration, cfg_weight, temperature)


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


def gen(out):
    import numpy as np, soundfile as sf
    sys.path.insert(0, str(HOME / "voice"))
    from make_voices import trim_fade_norm
    import torch
    from kokoro import KPipeline
    out.mkdir(parents=True, exist_ok=True)
    kp = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M")
    refs = {"grave": out / "grave_ref.wav"}
    if not refs["grave"].exists():
        import make_vo_revenge as R
        R.grave_half(HOME / "voice/narrator_s24_final_24k.wav", refs["grave"])
    for k, (voice, text) in SEEDS.items():
        w = np.concatenate([np.asarray(a, dtype=np.float32) for _, _, a in kp(text, voice=voice)])
        sf.write(out / f"seed_{k}.wav", w, 24000); refs[k] = out / f"seed_{k}.wav"
        for ln, (t, _) in LINES.items():   # plain Kokoro, the fallback
            w = np.concatenate([np.asarray(a, dtype=np.float32) for _, _, a in kp(t, voice=voice, speed=0.9)])
            sf.write(out / f"{ln}_kokoro_{k}.wav", trim_fade_norm(w, 24000)[0], 24000)
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    m = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
    for rk, rp in refs.items():
        m.prepare_conditionals(str(rp), exaggeration=0.6)
        for ln, (t, _) in LINES.items():
            for gi, (ex, cw, tp) in enumerate(GRID):
                for s in range(2):
                    torch.manual_seed(500 + 31 * s + gi); torch.cuda.manual_seed_all(500 + 31 * s + gi)
                    w = m.generate(t, language_id="es", exaggeration=ex, cfg_weight=cw, temperature=tp).squeeze().cpu().numpy()
                    sf.write(out / f"{ln}_{rk}_c{gi}_s{s}.wav", trim_fade_norm(w, m.sr)[0], m.sr)
                    print(ln, rk, gi, s, flush=True)


def asr(out):
    from faster_whisper import WhisperModel
    wm = WhisperModel("large-v3", device="cpu", compute_type="int8")
    rows = []
    for p in sorted(out.glob("p*_*.wav")):
        ln = p.name.split("_")[0]; t, gloss = LINES[ln]
        segs, _ = wm.transcribe(str(p), language="es", beam_size=5)
        tx = " ".join(s.text.strip() for s in segs)
        _, info = wm.transcribe(str(p), language=None)
        r = max(difflib.SequenceMatcher(None, norm(tx), norm(x)).ratio() for x in (t, gloss))
        import subprocess
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout)
        rows.append(dict(file=p.name, match=round(r, 3), lang=info.language, p=round(info.language_probability, 3), dur=round(d, 2), asr=tx))
        print(f"{r:.2f} {info.language} {info.language_probability:.2f} {d:5.2f}s {p.name:24s} {tx}", flush=True)
    (out / "probe.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))




# ---- round 2 -----------------------------------------------------------------------------------------------
# Round 1 showed Kokoro's Spanish ('e') phonemizes with espeak "es" = Castilian: "Escocia" -> eskˈoθja, so the
# alex/santa seeds (and plain Kokoro) carry the Spain "th" (distinción), which the brief rules out. Round 2 makes
# the seeds with espeak "es-419" (Latin American seseo: eskˈosja) and measures every take for distinción on
# "Escocia": the peak 4-11 kHz energy of the fricative in "-cia" against the "s" in "Es-" (a [θ] is ~15 dB
# weaker than an [s]; seseo gives about the same level). Calibrated on Kokoro es (θ) and es-419 (s).
# RESULT: that energy measure did not separate the calibration (only ~3-7 dB, and the next word's "s" leaks into
# the window), so the decision was made with phones_es.py (an IPA phoneme recogniser), which separates it cleanly.
# Names are respelled the way a Latin American narrator says them: Uálas (Wallace; Spanish "ll" would read
# "Wayas"), chérif (sheriff), Lánark, Fálkirk.
LINES2 = {
    "q1": ("Mil doscientos noventa y siete. Uálas mata al chérif inglés de Lánark... y Escocia se levanta.",
           "1297. Wallace mata al sheriff inglés de Lanark y Escocia se levanta."),
    "q2": ("Diez meses después, en Fálkirk, los arqueros de Eduardo Primero destrozan a sus lanceros.",
           "Diez meses después, en Falkirk, los arqueros de Eduardo I destrozan a sus lanceros."),
}
GRID2 = [(0.6, 0.5, 0.75), (0.7, 0.0, 0.75), (0.5, 0.3, 0.7)]


def gen2(out):
    import numpy as np, soundfile as sf, torch
    sys.path.insert(0, str(HOME / "voice"))
    from make_voices import trim_fade_norm
    from kokoro import KPipeline
    from misaki import espeak
    out.mkdir(parents=True, exist_ok=True)
    kp = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M")
    g_es, g_la = kp.g2p, espeak.EspeakG2P(language="es-419")
    refs = {"grave": out / "grave_ref.wav"}
    if not refs["grave"].exists():
        import make_vo_revenge as R
        R.grave_half(HOME / "voice/narrator_s24_final_24k.wav", refs["grave"])
    def kok(text, voice, g2p, speed=1.0):
        kp.g2p = g2p
        return np.concatenate([np.asarray(a, dtype=np.float32) for _, _, a in kp(text, voice=voice, speed=speed)])
    for k, (voice, text) in SEEDS.items():
        sf.write(out / f"seed419_{k}.wav", kok(text, voice, g_la), 24000); refs[k + "419"] = out / f"seed419_{k}.wav"
        for ln, (t, _) in LINES2.items():
            sf.write(out / f"{ln}_kok419_{k}.wav", trim_fade_norm(kok(t, voice, g_la, 0.9), 24000)[0], 24000)
            sf.write(out / f"{ln}_kokES_{k}.wav", trim_fade_norm(kok(t, voice, g_es, 0.9), 24000)[0], 24000)
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    m = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
    for rk, rp in refs.items():
        m.prepare_conditionals(str(rp), exaggeration=0.6)
        for ln, (t, _) in LINES2.items():
            for gi, (ex, cw, tp) in enumerate(GRID2):
                for s in range(2):
                    torch.manual_seed(700 + 31 * s + gi); torch.cuda.manual_seed_all(700 + 31 * s + gi)
                    w = m.generate(t, language_id="es", exaggeration=ex, cfg_weight=cw, temperature=tp).squeeze().cpu().numpy()
                    sf.write(out / f"{ln}_{rk}_c{gi}_s{s}.wav", trim_fade_norm(w, m.sr)[0], m.sr)
                    print(ln, rk, gi, s, flush=True)


def escocia_span(wav, wm):
    """Whisper word times of 'Escocia' (faster-whisper venv)."""
    segs, _ = wm.transcribe(str(wav), language="es", word_timestamps=True)
    hit = [w for s in segs for w in s.words if "escocia" in norm(w.word)]
    return (hit[0].start, hit[0].end) if hit else None


def theta(wav, span):
    """dB of the '-cia' fricative minus the 'Es-' [s] in 'Escocia' (voice venv: librosa)."""
    import numpy as np, librosa
    y, sr = librosa.load(str(wav), sr=24000)
    a, b = int(max(0, span[0] - 0.04) * sr), int(min(len(y) / sr, span[1] + 0.06) * sr)
    S = np.abs(librosa.stft(y[a:b], n_fft=512, hop_length=120)) ** 2
    f = librosa.fft_frequencies(sr=sr, n_fft=512)
    hb = 10 * np.log10(S[(f >= 4000) & (f <= 11000)].sum(0) + 1e-10)
    n = len(hb)
    return float(hb[int(n * 0.5):].max() - hb[: int(n * 0.4)].max())


def theta2(out):
    rows = json.loads((out / "probe2.json").read_text())
    for r in rows:
        if r.get("span"): r["theta_db"] = round(theta(out / r["file"], r["span"]), 1)
        print(f"{r['match']:.2f} th {r.get('theta_db', '-')!s:>5} {r['dur']:5.2f}s {r['file']:26s} {r['asr']}")
    (out / "probe2.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))


def asr2(out):
    import subprocess
    from faster_whisper import WhisperModel
    wm = WhisperModel("large-v3", device="cpu", compute_type="int8")
    rows = []
    for p in sorted(out.glob("q*_*.wav")):
        ln = p.name.split("_")[0]; t, gloss = LINES2[ln]
        segs, info = wm.transcribe(str(p), language="es", beam_size=5)
        tx = " ".join(s.text.strip() for s in segs)
        r = max(difflib.SequenceMatcher(None, norm(tx), norm(x)).ratio() for x in (t, gloss))
        sp = escocia_span(p, wm) if ln == "q1" else None
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout)
        rows.append(dict(file=p.name, match=round(r, 3), span=sp, dur=round(d, 2), asr=tx))
        print(f"{r:.2f} {d:5.2f}s {p.name:26s} {tx}", flush=True)
    (out / "probe2.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    {"gen": gen, "asr": asr, "gen2": gen2, "asr2": asr2, "theta2": theta2}[sys.argv[1]](Path(sys.argv[2]))
