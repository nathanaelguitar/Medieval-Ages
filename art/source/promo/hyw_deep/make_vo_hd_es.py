#!/usr/bin/env python3
"""Spanish narration (the lead cut) for "The Hundred Years' War, deeper" (hyw_deep): a copy of
../wallace2/make_vo_w2_es.py (the HYW ES method of ../longbow_epic/make_vo_lbe_es.py, unchanged) with this Short's lines.

    scp art/source/promo/revenge/make_vo_revenge.py art/source/promo/hyw_deep/make_vo_hd_es.py art/source/promo/wallace/phones_es.py spark:~/voice/
    ssh spark 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_hd_es.py gen out_hd_es --takes 6'
    ssh spark 'cd ~/voice && CUDA_VISIBLE_DEVICES= nice ~/repos/FastVideo/.venv/bin/python make_vo_hd_es.py asr out_hd_es'
    ssh spark 'cd ~/voice && venv/bin/python make_vo_hd_es.py pick out_hd_es && venv/bin/python make_vo_hd_es.py trim out_hd_es'
    rsync -a spark:~/voice/out_hd_es/ art/out/promo/hyw_deep/vox_es/

Register: Colombian (Bogotá) Spanish, spoken ("el campo era puro barro", "¿Usted de qué lado pelea?"), usted for the
viewer, standard spelling. French names as Spanish-language histories and the HYW ES cut say them: Kresí, Asincúr,
Orleán, Formiñí, Castiyón, Buró, Calé; "gendarmes" spelled "jendarmes" (the HYW lesson: a hard g otherwise).
The l10/l11 cannon beat (Formigny, Castillon) is self-contained: dropping those two keys drops it from the cut.
"""
import json, os, re, subprocess, sys, difflib, unicodedata
from pathlib import Path

HOME = Path.home()
# id: the line as written (what a transcript should read; numbers as words). The TTS text is derived by tts().
LINES_ES = {
    "l0": "Ciento dieciséis años de guerra... y todo empezó por una corona.",
    "l1": "Eduardo Tercero de Inglaterra era nieto de un rey de Francia. Y quiso la corona francesa.",
    "l2": "Crécy, mil trescientos cuarenta y seis. Tres flechas inglesas por cada tiro de ballesta.",
    "l3": "Carga tras carga, la caballería francesa cayó bajo las flechas.",
    "l4": "Azincourt, mil cuatrocientos quince. Llovió toda la noche: el campo era puro barro.",
    "l5": "Los arqueros clavaron estacas afiladas... y los caballeros franceses se estrellaron contra ellas.",
    "l6": "Francia parecía perdida... hasta que apareció una campesina de unos diecisiete años.",
    "l7": "Juana de Arco. En nueve días, levantó el sitio de Orléans.",
    "l8": "Entonces Francia se modernizó: un ejército permanente, pagado todo el año. Su caballería pesada: los gendarmes.",
    "l9": "Y la artillería de los hermanos Bureau.",
    "l10": "Formigny, mil cuatrocientos cincuenta: los cañones sacaron a los arqueros de sus puestos... y la caballería los arrolló.",
    "l11": "Castillon, mil cuatrocientos cincuenta y tres. Fin de la guerra. En Francia, a Inglaterra solo le quedó Calais.",
    "l12": "La campaña de la Guerra de los Cien Años ya se puede jugar, con los dos bandos. ¿Usted de qué lado pelea?",
}
NAMES = [("Crécy", "Kresí"), ("Azincourt", "Asincúr"), ("Orléans", "Orleán"), ("Formigny", "Formiñí"), ("Castillon", "Castiyón"),
         ("Bureau", "Buró"), ("Calais", "Calé"), ("gendarmes", "jendarmes")]
DIGITS = [("mil trescientos cuarenta y seis", "1346"), ("mil cuatrocientos quince", "1415"), ("mil cuatrocientos cincuenta y tres", "1453"),
          ("mil cuatrocientos cincuenta", "1450"), ("ciento dieciséis", "116"), ("diecisiete", "17"), ("Eduardo Tercero", "Eduardo III"),
          ("nueve días", "9 días")]


def tts(text):
    """The TTS spelling: the names above, and seseo by construction (every "ce/ci/z" written with "s")."""
    for a, b in NAMES: text = text.replace(a, b)
    text = re.sub(r"c([eéiíEÉIÍ])", r"s\1", text); text = re.sub(r"C([eéiíEÉIÍ])", r"S\1", text)
    return text.replace("z", "s").replace("Z", "S").replace("ss", "s")


def gloss(text):
    for a, b in DIGITS: text = re.sub(a, b, text, flags=re.I)
    return text


LINES = {k: (tts(v), gloss(v)) for k, v in LINES_ES.items()}
REFS = os.environ.get("ES_REFS", "grave").split(",")
GRID = [(0.6, 0.3, 0.7), (0.5, 0.3, 0.7)]
FINISH = {"l0": 0.35, "l1": 0.3, "l2": 0.3, "l4": 0.3, "l5": 0.35, "l6": 0.35, "l7": 0.3, "l8": 0.3, "l10": 0.3, "l11": 0.3, "l12": 0.3}
GAP_AT = {"l0": 5 / 12, "l1": 10 / 16, "l2": 6 / 15, "l4": 5 / 14, "l5": 5 / 13, "l6": 3 / 13, "l7": 3 / 10, "l8": 11 / 17, "l10": 5 / 19, "l11": 6 / 19, "l12": 15 / 20}
PIN = {}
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
        if os.environ.get("ASR_MAXT") and meta["take"] >= int(os.environ["ASR_MAXT"]): continue   # a quick first pass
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
