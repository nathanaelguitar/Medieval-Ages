#!/usr/bin/env python3
"""Spanish (neutral Latin American) narration for the Wallace short: Chatterbox Multilingual (language_id="es")
on the Spark, chosen by probe_es.py (see script.md, "Spanish voice"). Three steps, because the Spanish check
needs Whisper large-v3 (faster-whisper lives in the FastVideo venv) and the pitch/fricative measures need
librosa and a wav2vec2 phoneme recogniser (the voice venv):

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/wallace/{make_vo_wallace_es.py,phones_es.py} spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_wallace_es.py gen out_wallace_es2 --takes 6'
    ssh spark 'cd ~/voice && CUDA_VISIBLE_DEVICES= nice ~/repos/FastVideo/.venv/bin/python make_vo_wallace_es.py asr out_wallace_es2'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_wallace_es.py pick out_wallace_es2'
    rsync -a spark:~/voice/out_wallace_es2/ art/out/promo/wallace/vox_es/

TTS text: numbers as words; names respelled the way a Latin American narrator says them (Uálas = Wallace, since
Spanish "ll" reads "Wayas"; chérif = sheriff; Ándru Múrei = Andrew Moray, said "Murray"; Stírling, Lánark,
Fálkirk, Bánokbern; Roberto Brus). Ranking: the large-v3 Spanish transcript must match (against the TTS text or a
plain-spelling gloss); the IPA from phones_es.py (wav2vec2-lv-60-espeak) must show seseo, no [θ] (the Castilian
"c/z", which the probe caught in Kokoro's "es" seeds and now and then in Chatterbox takes), and no English-accent
vowels or r ([ɹ], [ə], [æ]); then pitch near the reference's, then a measured pace. The pick gets its main
phrasing pause opened and a gentle atempo, as the English recipe.
"""
import json, os, re, subprocess, sys, difflib, unicodedata
from pathlib import Path

HOME = Path.home()
# id: the line as written (what a transcript should read; numbers as words). The TTS text is derived by tts().
LINES_ES = {
    "l0": "¡Ha llegado Wallace!",
    "l1": "Todos conocen la leyenda: la cara pintada, la falda escocesa, la princesa.",
    "l2": "Nada de eso ocurrió. Esto sí.",
    "l3": "Mil doscientos noventa y siete. Wallace mata al sheriff inglés de Lanark... y Escocia se levanta.",
    "l4": "En el puente de Stirling, él y Andrew Moray esperan... a que cruce la vanguardia inglesa.",
    "l5": "Entonces atacan.",
    "l6": "Wallace es armado caballero... y nombrado Guardián de Escocia.",
    "l7": "Diez meses después, en Falkirk, los arqueros de Eduardo Primero destrozan a sus lanceros.",
    "l8": "Resiste siete años más... hasta que un caballero escocés lo entrega a los ingleses.",
    "l9": "Londres, mil trescientos cinco. Acusado de traición, responde que nunca juró lealtad a Eduardo.",
    "l10": "Lo ejecutan ese mismo día.",
    "l11": "Nueve años después, Roberto Bruce vence en Bannockburn.",
    "l12": "Ahora te toca a ti: guía a Wallace en el puente de Stirling.",   # was "Próximamente: ..." (the campaign is live on the site since 2026-10-18)
}
# names as a Latin American narrator says them (Spanish "ll" would make Wallace "Wayas"; Moray is said "Murray")
NAMES = [("Wallace", "Uálas"), ("sheriff", "chérif"), ("Andrew Moray", "Ándru Múrei"), ("Stirling", "Stírling"),
         ("Lanark", "Lánark"), ("Falkirk", "Fálkirk"), ("Bannockburn", "Bánokbern"), ("Bruce", "Brus")]
# what Whisper writes for the numbers
DIGITS = [("mil doscientos noventa y siete", "1297"), ("mil trescientos cinco", "1305"), ("Eduardo Primero", "Eduardo I")]


def tts(text):
    """The TTS spelling: the names above, and seseo by construction: every "ce/ci/z" is written with "s", so the
    model cannot read a Castilian [θ] off the spelling (Latin American Spanish says [s] there)."""
    for a, b in NAMES: text = text.replace(a, b)
    text = re.sub(r"c([eéiíEÉIÍ])", r"s\1", text)
    return text.replace("z", "s").replace("Z", "S").replace("ss", "s")     # dos-cientos -> dosientos


def gloss(text):
    for a, b in DIGITS: text = re.sub(a, b, text, flags=re.I)
    return text


LINES = {k: (tts(v), gloss(v)) for k, v in LINES_ES.items()}
REFS = os.environ.get("ES_REFS", "grave").split(",")             # the EN narrator's own voice (see script.md)
GRID = [(0.6, 0.3, 0.7), (0.5, 0.3, 0.7)]                        # (exaggeration, cfg_weight, temperature): the probe's cleanest
HOOK_GRID = [(1.4, 0.3, 0.8), (1.7, 0.3, 0.8), (1.2, 0.3, 0.8)]
FINISH = {"l1": 0.30, "l2": 0.30, "l3": 0.35, "l4": 0.30, "l6": 0.30, "l8": 0.30, "l9": 0.30, "l12": 0.25}
GAP_AT = {"l1": 4 / 12, "l2": 4 / 6, "l3": 10 / 16, "l4": 9 / 15, "l6": 4 / 9, "l8": 4 / 13, "l9": 4 / 15, "l12": 5 / 12}
# manual picks after listening-by-proxy: (ref, take, finish?)  l0: the shouted reference gives the cry (Whisper hears
# "¡Ha llegado Wallace!", f0 276, clean IPA); l11: after the speed-up large-v3 heard t2 as "Bannockville", t4 is clean
PIN = {"l0": ("shout", 3, False), "l11": ("grave", 4, True),
       "l12": ("grave", 1, True)}   # l12 (the live-campaign line): the top-ranked t2 drops the "a" ("guía Wallace"), t3 trails a syllable
TEMPO = 1.05      # Spanish runs ~15% longer than the English; a gentle speed-up keeps the cut close to the EN one


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


def refs(out):
    r = {"grave": out / "grave_ref.wav"}
    if not r["grave"].exists():
        import make_vo_revenge as R
        R.grave_half(HOME / "voice/narrator_s24_final_24k.wav", r["grave"])
    r["shout"] = HOME / "voice/out_narr/refs/narrator_shout_ref.wav"   # the narrator's own shouted reference (the hook)
    for k in ("alex", "santa"):
        p = HOME / "voice/out_es_probe" / f"seed419_{k}.wav"
        if p.exists(): r[k + "419"] = p
    return {k: v for k, v in r.items() if k in REFS}


def gen(out, takes):
    import numpy as np, soundfile as sf, torch
    sys.path.insert(0, str(HOME / "voice"))
    from make_voices import trim_fade_norm
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    (out / "cand").mkdir(parents=True, exist_ok=True)
    m = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
    only = os.environ.get("LINES", "").split(",") if os.environ.get("LINES") else list(LINES)
    for rk, rp in refs(out).items():
        m.prepare_conditionals(str(rp), exaggeration=0.6)
        for ln in only:
            text = LINES[ln][0]; grid = HOOK_GRID if ln == "l0" else GRID
            for k in range(takes):
                stem = f"{ln}_{rk}_t{k}"
                if (out / "cand" / f"{stem}.wav").exists(): continue
                ex, cw, tp = grid[k % len(grid)]; seed = 1300 + 37 * k + 7 * list(LINES).index(ln)
                torch.manual_seed(seed); torch.cuda.manual_seed_all(seed)
                w = m.generate(text, language_id="es", exaggeration=ex, cfg_weight=cw, temperature=tp).squeeze().cpu().numpy()
                w, _ = trim_fade_norm(w.astype(np.float32), m.sr, fade_out_ms=40.0)
                sf.write(out / "cand" / f"{stem}.wav", w, m.sr, subtype="PCM_16")
                (out / "cand" / f"{stem}.json").write_text(json.dumps(dict(line=ln, ref=rk, take=k, text=text, exaggeration=ex, cfg=cw,
                                                                           temp=tp, dur=len(w) / m.sr), indent=1, ensure_ascii=False))
                print(stem, f"{len(w) / m.sr:.2f}s", flush=True)


def asr(out):
    from faster_whisper import WhisperModel
    wm = WhisperModel("large-v3", device="cpu", compute_type="int8")
    for jp in sorted((out / "cand").glob("*.json")):
        meta = json.loads(jp.read_text())
        if "asr" in meta: continue
        wav = jp.with_suffix(".wav")
        segs, _ = wm.transcribe(str(wav), language="es", beam_size=5, word_timestamps=True)
        segs = list(segs); tx = " ".join(s.text.strip() for s in segs)
        t, gloss = LINES[meta["line"]]
        meta["asr"] = tx
        meta["match"] = max(difflib.SequenceMatcher(None, norm(tx), norm(x)).ratio() for x in (t, gloss or t))
        jp.write_text(json.dumps(meta, indent=1, ensure_ascii=False))
        print(f"{meta['match']:.2f} {jp.stem:18s} {tx}", flush=True)


def gaps(w, sr, thr_db=-38, min_ms=25):
    import numpy as np
    win = int(0.01 * sr); env = np.sqrt(np.convolve(w ** 2, np.ones(win) / win, "same")); q = env < env.max() * 10 ** (thr_db / 20)
    o, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]: j += 1
            if i > 0 and j < len(q) and (j - i) / sr * 1000 >= min_ms: o.append((i, j))
            i = j
        else: i += 1
    return o


def pick(out):
    import numpy as np, soundfile as sf
    sys.path.insert(0, str(HOME / "voice"))
    import make_vo_revenge as R, phones_es
    (out / "pick").mkdir(exist_ok=True)
    rf = refs(out); tf0 = {k: R.f0_median(*sf.read(p, dtype="float32")) for k, p in rf.items()}
    rep = ["reference median f0: " + ", ".join(f"{k} {v:.0f} Hz" for k, v in tf0.items())]
    for ln, (text, _) in LINES.items():
        c = [json.loads(p.read_text()) for p in sorted((out / "cand").glob(f"{ln}_*_t*.json"))]
        c = [m for m in c if "asr" in m and m["ref"] in rf]
        if not c: continue
        for m in c:
            wav = out / "cand" / f"{m['line']}_{m['ref']}_t{m['take']}.wav"
            if "f0" not in m:
                w, sr = sf.read(wav, dtype="float32"); m["f0"] = R.f0_median(w, sr)
            if "ipa" not in m:
                m["ipa"] = phones_es.phones(str(wav))
                (out / "cand" / f"{m['line']}_{m['ref']}_t{m['take']}.json").write_text(json.dumps(m, indent=1, ensure_ascii=False))
            m["theta"] = m["ipa"].count("θ"); m["eng"] = sum(m["ipa"].count(x) for x in ("ɹ", "ə", "æ"))
        words = len(text.split())
        def score(m):
            pace = m["dur"] / words
            s = 3 * m["match"] - abs(np.log(max(m["f0"], 1) / tf0[m["ref"]])) * 4 - max(0, 0.38 - pace) * 6 - max(0, pace - 0.48) * 4
            s -= 3 * m["theta"] + 1.5 * m["eng"]                                   # Castilian [θ], English vowels/r
            return s
        c.sort(key=lambda m: -score(m)); m = c[0]
        fin = True
        if ln in PIN:
            pr, pt, fin = PIN[ln]
            m = json.loads((out / "cand" / f"{ln}_{pr}_t{pt}.json").read_text()); m.setdefault("ipa", phones_es.phones(str(out / "cand" / f"{ln}_{pr}_t{pt}.wav")))
            rep.append(f"{ln}: PINNED {pr} t{pt} :: {m.get('asr')}")
        w, sr = sf.read(out / "cand" / f"{m['line']}_{m['ref']}_t{m['take']}.wav", dtype="float32")
        if not fin:
            sf.write(out / "pick" / f"{ln}.wav", w, sr, subtype="PCM_16"); continue
        if ln in FINISH:
            g = gaps(w, sr)
            if g:
                i, j = min(g, key=lambda ij: abs((ij[0] + ij[1]) / 2 - GAP_AT[ln] * len(w)))
                have = (j - i) / sr
                if have < FINISH[ln]:
                    mid = (i + j) // 2; w = np.concatenate([w[:mid], np.zeros(int((FINISH[ln] - have) * sr), np.float32), w[mid:]])
        tmp = out / "pick" / f"_{ln}.wav"; sf.write(tmp, w, sr, subtype="PCM_16")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", f"atempo={TEMPO}", "-ar", str(sr), str(out / "pick" / f"{ln}.wav")], check=True)
        tmp.unlink()
        rep.append(f"{ln}: {text}")
        for x in c[:4]:
            rep.append(f"   {score(x):5.2f}  {x['ref']:8s} t{x['take']} ex{x['exaggeration']} cfg{x['cfg']} {x['dur']:.2f}s f0 {x['f0']:.0f} θ{x['theta']} en{x['eng']} m{x['match']:.2f} :: {x['asr']}")
        rep.append(f"      ipa: {m['ipa']}")
    (out / "report.txt").write_text("\n".join(rep) + "\n"); print("\n".join(rep))


if __name__ == "__main__":
    mode, out = sys.argv[1], Path(sys.argv[2])
    takes = int(sys.argv[sys.argv.index("--takes") + 1]) if "--takes" in sys.argv else 4
    {"gen": lambda: gen(out, takes), "asr": lambda: asr(out), "pick": lambda: pick(out)}[mode]()
