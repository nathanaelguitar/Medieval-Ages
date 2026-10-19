#!/usr/bin/env python3
"""Spanish (neutral Latin American) narration for the longbow Short (a copy of
../hyw/make_vo_hyw_es.py with this Short's lines; the method is unchanged): Chatterbox Multilingual (language_id="es")
on the Spark, chosen by probe_es.py (see script.md, "Spanish voice"). Three steps, because the Spanish check
needs Whisper large-v3 (faster-whisper lives in the FastVideo venv) and the pitch/fricative measures need
librosa and a wav2vec2 phoneme recogniser (the voice venv):

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/longbow_epic/make_vo_lbe_es.py art/source/promo/wallace/phones_es.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_lbe_es.py gen out_lbe_es --takes 6'
    ssh spark 'cd ~/voice && CUDA_VISIBLE_DEVICES= nice ~/repos/FastVideo/.venv/bin/python make_vo_lbe_es.py asr out_lbe_es'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_lbe_es.py pick out_lbe_es'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_lbe_es.py trim out_lbe_es'
    rsync -a spark:~/voice/out_lbe_es/ art/out/promo/longbow_epic/vox_es/

TTS text: numbers as words; French names respelled the way a Latin American narrator says them, as HYW proved
(Kresí = Crécy, Puatié = Poitiers, Asincúr = Azincourt, as Spanish-language histories write it); "jenoveses" so the
g of "genoveses" is the Spanish [x]; seseo by spelling. Ranking: the large-v3 Spanish transcript must match (against the TTS text or a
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
    "l0": "No eran caballeros. Eran arqueros.",
    "l1": "Crécy. Mil trescientos cuarenta y seis.",
    "l2": "Disparaban tres veces más rápido que los ballesteros genoveses... y los hicieron huir.",
    "l3": "Y carga tras carga, los caballeros franceses se estrellaron contra las flechas.",
    "l4": "Poitiers. Mil trescientos cincuenta y seis. Hasta el rey de Francia cayó prisionero.",
    "l5": "Azincourt. Mil cuatrocientos quince.",
    "l6": "Barro. Estacas afiladas. Siete mil arqueros.",
    "l7": "Los franceses se hundieron hasta las rodillas... bajo una tormenta de flechas.",
    "l8": "Cayeron unos seis mil. El arco largo se volvió leyenda.",
    "l9": "En nuestro juego, los arqueros ingleses siguen defendiendo la línea.",
}
# French names as a Latin American narrator says them (Spanish "ll" in Castillon would be fine, but the French
# "-on" and the silent letters would not be)
NAMES = [("Crécy", "Kresí"), ("Poitiers", "Puatié"), ("Azincourt", "Asincúr"),
         # "genoveses": HYW's "gendarmes" once came out with a hard g ([k e n...]); spelled with "j" the model cannot
         # miss the Spanish [x]
         ("genoveses", "jenoveses")]
# what Whisper writes for the numbers
DIGITS = [("mil trescientos cuarenta y seis", "1346"), ("mil trescientos cincuenta y seis", "1356"),
          ("mil cuatrocientos quince", "1415"), ("siete mil", "7000"), ("seis mil", "6000")]


def tts(text):
    """The TTS spelling: the names above, and seseo by construction: every "ce/ci/z" is written with "s", so the
    model cannot read a Castilian [θ] off the spelling (Latin American Spanish says [s] there)."""
    for a, b in NAMES: text = text.replace(a, b)
    text = re.sub(r"c([eéiíEÉIÍ])", r"s\1", text); text = re.sub(r"C([eéiíEÉIÍ])", r"S\1", text)
    return text.replace("z", "s").replace("Z", "S").replace("ss", "s")     # dos-cientos -> dosientos


def gloss(text):
    for a, b in DIGITS: text = re.sub(a, b, text, flags=re.I)
    return text


LINES = {k: (tts(v), gloss(v)) for k, v in LINES_ES.items()}
REFS = os.environ.get("ES_REFS", "grave").split(",")             # the EN narrator's own voice (see script.md)
GRID = [(0.6, 0.3, 0.7), (0.5, 0.3, 0.7)]                        # (exaggeration, cfg_weight, temperature): the probe's cleanest
HOOK_GRID = [(1.4, 0.3, 0.8), (1.7, 0.3, 0.8), (1.2, 0.3, 0.8)]
FINISH = {"l0": 0.40, "l1": 0.20, "l2": 0.30, "l4": 0.30, "l5": 0.20, "l6": 0.30, "l7": 0.30, "l8": 0.40}
GAP_AT = {"l0": 3 / 5, "l1": 1 / 6, "l2": 9 / 13, "l4": 6 / 13, "l5": 1 / 4, "l6": 3 / 6, "l7": 7 / 12, "l8": 4 / 10}
# manual picks after reading the report: line -> (ref, take, finish?). l8: the ranked t2 says "ses mil" ([s e s], Whisper
# unsure of "seis" at 0.37); t4 has the full diphthong [s e i s]
PIN = {"l8": ("grave", 4, True)}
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
            text = LINES[ln][0]; grid = GRID                                   # no cry here: l0 is grave too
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


def trim(out):
    """A last pass over pick/: cut trailing silence (under -38 dB) past 0.12 s (the l4 pick, t0, the only take with a
    clean seseo, ended in 2.5 s of near-silence) and report every pick's length."""
    import soundfile as sf
    for p in sorted((out / "pick").glob("l*.wav")):
        tmp = p.with_name("_" + p.name)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(p), "-af",
                        "areverse,silenceremove=start_periods=1:start_threshold=-38dB:start_silence=0.12,areverse", str(tmp)], check=True)
        a, b = sf.info(p).duration, sf.info(tmp).duration
        tmp.replace(p); print(f"{p.stem}: {a:.2f}s -> {b:.2f}s")


if __name__ == "__main__":
    mode, out = sys.argv[1], Path(sys.argv[2])
    takes = int(sys.argv[sys.argv.index("--takes") + 1]) if "--takes" in sys.argv else 4
    {"gen": lambda: gen(out, takes), "asr": lambda: asr(out), "pick": lambda: pick(out), "trim": lambda: trim(out)}[mode]()
