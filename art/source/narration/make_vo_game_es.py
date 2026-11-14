#!/usr/bin/env python3
"""Spanish (neutral Latin American) narration for the game "Medieval Ages": tutorial narrator (27 clips, keys
narrator_sNN) and the Scottish campaign's briefing / victory / defeat narration (18 clips, keys camp_<m><s>_<brief|win|lose>).

Voice and method = the Spanish Shorts (art/source/promo/hyw/make_vo_hyw_es.py, see its script.md "Spanish voice"):
Chatterbox Multilingual (language_id="es") with the English narrator's grave reference, seseo by construction, names
respelled as a Latin American narrator says them; the best of N takes per SENTENCE is picked on a Whisper large-v3
transcript match + wav2vec2 phone check (no [th], no English vowels) + pitch + pace. Sentences are joined into each clip
with fixed pauses (as art/source/campaign/make_vo_campaign.py), loudness-normalised to -18 LUFS, MP3 mono 24 kHz 48 kb/s (decodes in every browser engine and on iOS/Android WebViews, so the
banks can be tested headless; the English camp banks are AAC, which Playwright's engines cannot decode).

Script source: the tutorial clips read the Spanish of the step's on-screen caption (ios/WebGame/lang_es.js, touch variant;
digits and the cross sign spelled out) so voice and text agree; the briefing clips read the Spanish brief lines from
lang_es.js verbatim; the date lines and the victory/defeat lines had no Spanish and are written here.

    scp art/source/narration/make_vo_game_es.py art/source/promo/wallace/phones_es.py ios/WebGame/lang_es.js spark-ts:~/voice/
    ssh spark-ts 'cd ~/voice && flock ~/fasth3_promo.lock nice -n 10 venv/bin/python make_vo_game_es.py gen out_game_es --takes 6'
    ssh spark-ts 'cd ~/voice && CUDA_VISIBLE_DEVICES= nice ~/repos/FastVideo/.venv/bin/python make_vo_game_es.py asr out_game_es'
    ssh spark-ts 'cd ~/voice && venv/bin/python make_vo_game_es.py pick out_game_es'        # -> pick/, clips/*.m4a, manifests
    ssh spark-ts 'cd ~/voice && CUDA_VISIBLE_DEVICES= nice ~/repos/FastVideo/.venv/bin/python make_vo_game_es.py verify out_game_es'
    rsync -a spark-ts:~/voice/out_game_es/clips/ art/out/narr_es/ ; python3 art/pipeline/pack_audio.py es_narr art/out/narr_es/narr_manifest.json
                                                                   ; python3 art/pipeline/pack_audio.py es_camp art/out/narr_es/camp_manifest.json
"""
import json, os, re, subprocess, sys, difflib, unicodedata
from pathlib import Path

HOME = Path.home()

# ---------- script ----------
# tutorial: clip sNN -> Spanish text (what the narrator says; the on-screen caption of that step, with numbers/signs spoken)
TUT_ES = {
 "s00": "¡Bienvenido, mi señor! Cada lección avanza en cuanto la completas. Toca Siguiente cuando estés listo.",
 "s01": "Tus aldeanos están seleccionados. Empuja el joystick para hacerlos caminar.",
 "s02": "Toca la equis roja para borrar la selección.",
 "s03": "Sin nada seleccionado, el joystick o un dedo arrastrado por el mapa mueve la vista. Mira a tu alrededor.",
 "s04": "El minimapa muestra todo el reino: toca el minimapa para ir a cualquier parte. Pellizca para hacer zoom.",
 "s05": "Toca el botón Seleccionar, luego arrastra un recuadro alrededor de tus aldeanos, o toca solo uno.",
 "s06": "Ahora toca un jabalí para cazarlo y conseguir comida. Las bayas y las ovejas también sirven.",
 "s07": "La madera lo construye todo. Selecciona un aldeano y toca un árbol.",
 "s08": "El oro paga a los soldados y la piedra, los muros. Envía un aldeano a cualquiera de los dos.",
 "s09": "Tus reservas: madera, comida, oro y piedra, y luego la población.",
 "s10": "Una Casa aloja a cinco personas más. Selecciona un aldeano, toca Casa y luego toca terreno libre para colocarla.",
 "s11": "Toca terreno libre para colocarla. Verde significa que cabe; la equis roja cancela.",
 "s12": "Los puntos de entrega ahorran largas caminatas. Construye un Aserradero junto a los árboles.",
 "s13": "Las granjas nunca se agotan. Toca Granja y luego toca el suelo: una granja por aldeano.",
 "s14": "Con aldeanos seleccionados, el martillo los devuelve al trabajo o a ayudar a construir.",
 "s15": "Toca tu Centro urbano. Luego toca Aldeano para entrenar uno, por cincuenta de comida.",
 "s16": "Con el Centro urbano seleccionado, toca un árbol o unas bayas: los nuevos aldeanos irán directo a trabajar.",
 "s17": "¿Saqueadores? Selecciona aldeanos, toca Guarnecer y luego toca el Centro urbano. Cada uno dentro suma una flecha.",
 "s18": "El botón Inactivo encuentra aldeanos sin nada que hacer.",
 "s19": "Ahora un ejército. Selecciona un aldeano y construye un Cuartel.",
 "s20": "Toca el Cuartel para entrenar soldados: hombres de armas, con comida y oro, o arqueros, con madera y oro.",
 "s21": "Da dos toques a un soldado para seleccionar a todos los de su tipo y luego pulsa la espada para cargar.",
 "s22": "Los soldados mantienen su posición: combaten a quien se acerca, pero nunca persiguen lejos.",
 "s23": "El engranaje pausa el juego: sonido, música y esta lección de nuevo.",
 "s24": "Destruye el Centro urbano del enemigo, muy al este. El enemigo despierta ahora. Que Dios te guíe, mi señor.",
 "s25": "Para sacarlos, toca el Centro urbano y luego toca Sacar. Caminan hasta su bandera.",
 "s26": "Toca el Cuartel y luego toca el suelo para plantar su bandera de reunión.",
}
# campaign: the English sentence ids of make_vo_campaign.py; briefing lines come from lang_es.js (see brief_es()), the rest is new text
NEW_CAMP = {
 "1_date": "Puente de Stirling... el once de septiembre de mil doscientos noventa y siete.",
 "2_date": "Falkirk... el veintidós de julio de mil doscientos noventa y ocho.",
 "3_date": "Bannockburn... el veintitrés y el veinticuatro de junio de mil trescientos catorce.",
 "1s_v": "La vanguardia ha sido destruida y el puente es nuestro. Escocia tiene su victoria.",
 "1s_d": "Los ingleses han cruzado el río, y el día está perdido.",
 "1e_v1": "El puente está en nuestras manos, y los rebeldes están dispersos.",
 "1e_v2": "Pero la historia dice otra cosa. En el Puente de Stirling, la vanguardia inglesa fue despedazada.",
 "1e_d": "Tu vanguardia ha quedado aislada y destruida, igual que en mil doscientos noventa y siete.",
 "2s_v1": "Los schiltrons resistieron, y los ingleses se retiraron.",
 "2s_v2": "Pero la historia dice otra cosa. En Falkirk, los arqueros ingleses quebraron el ejército de Wallace.",
 "2s_d": "Los anillos de lanzas están rotos, como lo estuvieron en Falkirk.",
 "2e_v": "Los schiltrons están rotos, y Wallace huye del campo. Falkirk es tuyo.",
 "2e_d": "Tu ejército está agotado, y los escoceses siguen en pie.",
 "3s_v": "El ejército inglés se quiebra, y el rey Eduardo huye del campo. Bannockburn está ganada.",
 "3s_d": "Los ingleses llegan al castillo, y la causa del Bruce está perdida.",
 "3e_v2": "Pero la historia dice otra cosa. En Bannockburn, el ejército de Eduardo fue derrotado, y él huyó del campo.",
 "3e_d": "Tu ejército está deshecho entre los arroyos, y el rey huye, como lo hizo en mil trescientos catorce.",
}
PAUSE, PAUSE_DATE, PAUSE_TUT = 0.5, 0.8, 0.4


def load_es():
    es = (HOME / "voice/lang_es.js" if (HOME / "voice/lang_es.js").exists() else Path(__file__).resolve().parents[3] / "ios/WebGame/lang_es.js").read_text()
    d = {}
    for m in re.finditer(r'^"((?:[^"\\]|\\.)*)":"((?:[^"\\]|\\.)*)",?$', es, re.M):
        d[json.loads('"' + m.group(1) + '"')] = json.loads('"' + m.group(2) + '"')
    return d


def english_camp_lines():
    """LINES / CLIPS of make_vo_campaign.py (the English ids), read from the source so the ids cannot drift."""
    import ast
    here = Path(__file__).resolve().parent
    p = here.parent / "campaign/make_vo_campaign.py"
    if not p.exists(): p = HOME / "voice/make_vo_campaign.py"
    src = p.read_text(); i = src.index("LINES = {"); j = src.index("\n}\n", i)
    return ast.literal_eval(src[i + 8:j + 2])


def sentences(t):
    out = []
    for s in (x for x in re.split(r"(?<=[.!?…])\s+", t.strip()) if x):
        if out and len(out[-1].split()) < 3: out[-1] += " " + s      # a one- or two-word sentence ("¿Saqueadores?") joins the next
        else: out.append(s)
    return out


def build():
    """-> (SENT: sentence id -> Spanish text, CLIPS: clip name -> [sentence ids], PAUSES: clip name -> pause)"""
    en = english_camp_lines(); es = load_es()
    n = lambda s: re.sub(r"[^a-z0-9]", "", s.lower().replace("’", "'"))
    N = {n(k): v for k, v in es.items()}
    SENT, CLIPS, PAUSES = {}, {}, {}
    for sid, t in TUT_ES.items():
        ids = []
        for j, s in enumerate(sentences(t)):
            SENT[f"{sid}.{j}"] = s; ids.append(f"{sid}.{j}")
        CLIPS[f"narrator_{sid}"] = ids; PAUSES[f"narrator_{sid}"] = PAUSE_TUT
    CAMPTXT = {}
    for k, t in en.items():
        txt = NEW_CAMP.get(k) or N.get(n(t))
        if not txt: raise SystemExit(f"no Spanish for {k}: {t}")
        if not txt.rstrip().endswith((".", "!", "?", "…")): txt = txt.rstrip() + "."
        CAMPTXT[k] = txt
    for m in "123":
        for s in "se":
            for part, pre in (("brief", f"{m}{s}_b"), ("win", f"{m}{s}_v"), ("lose", f"{m}{s}_d")):
                keys = sorted(k for k in en if k.startswith(pre))
                if part == "brief": keys = [f"{m}_date"] + keys
                name = f"camp_{m}{s}_{part}"
                for k in keys: SENT[k] = CAMPTXT[k]       # one sentence per id (the English ids are already one sentence each)
                CLIPS[name] = keys; PAUSES[name] = PAUSE
    return SENT, CLIPS, PAUSES


# ---------- TTS spelling ----------
NAMES = [("William Wallace", "Uíliam Uálas"), ("Wallace", "Uálas"), ("Andrew Moray", "Ándru Múrei"), ("John de Warenne", "Yon de Uáren"),
         ("Surrey", "Sárri"), ("Stirling", "Stírling"), ("Falkirk", "Fálkirk"), ("Bannockburn", "Bánokbern"), ("Forth", "Fors"),
         ("Robert the Bruce", "Roberto Brus"), ("Bruce", "Brus"), ("schiltrons", "squíltrons"), ("joystick", "yóistik"),
         ("zoom", "sum"), ("Eduardo II", "Eduardo Segundo"), ("Eduardo I", "Eduardo Primero")]
# what Whisper writes: digits, roman numerals and the English spellings of the names
GLOSS = [("Eduardo Primero", "Eduardo I"), ("Eduardo Segundo", "Eduardo II"), ("mil doscientos noventa y siete", "1297"),
         ("mil doscientos noventa y ocho", "1298"), ("mil trescientos catorce", "1314"), ("once de septiembre", "11 de septiembre"),
         ("veintidós", "22"), ("veintitrés", "23"), ("veinticuatro", "24"), ("cincuenta", "50"), ("cinco", "5"), ("ciento veinticinco", "125"),
         ("dos o tres", "2 o 3"), ("Ándru Múrei", "Andrew Moray")]


def tts(text):
    for a, b in NAMES: text = text.replace(a, b)
    text = text.replace("¿", "").replace("¡", "")
    text = re.sub(r"c([eéiíEÉIÍ])", r"s\1", text); text = re.sub(r"C([eéiíEÉIÍ])", r"S\1", text)
    return text.replace("z", "s").replace("Z", "S").replace("ss", "s")


def glosses(text):
    out = [text]
    g = text
    for a, b in GLOSS: g = re.sub(a, b, g, flags=re.I)
    out.append(g)
    return out


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


SENT, CLIPS, PAUSES = build()
LINES = {k: (tts(v), glosses(v)) for k, v in SENT.items()}
GRID = [(0.6, 0.3, 0.7), (0.5, 0.3, 0.7), (0.55, 0.3, 0.75)]
# manual picks after reading the first report (take number): 3s_b2 t5 said "guarmision" (m for n), 3e_b3 t2 has a stutter
# ("corta y camino, y pantan..."), 3_date t5 said "Bannerburn"; the pinned takes are clean in the transcript and the phones
PIN = {"3s_b2": 4, "3e_b3": 3, "3_date": 0}


def refs(out):
    r = {"grave": out / "grave_ref.wav"}
    if not r["grave"].exists():
        sys.path.insert(0, str(HOME / "voice"))
        import make_vo_revenge as R
        R.grave_half(HOME / "voice/narrator_s24_final_24k.wav", r["grave"])
    return r


def gen(out, takes):
    import numpy as np, soundfile as sf, torch
    sys.path.insert(0, str(HOME / "voice"))
    from make_voices import trim_fade_norm
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    (out / "cand").mkdir(parents=True, exist_ok=True)
    m = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
    only = os.environ.get("LINES", "").split(",") if os.environ.get("LINES") else list(LINES)
    only = [x for x in only if any(x.startswith(p) for p in os.environ.get("PREFIX", "").split(",") if p)] if os.environ.get("PREFIX") else only
    for rk, rp in refs(out).items():
        m.prepare_conditionals(str(rp), exaggeration=0.6)
        for ln in only:
            text = LINES[ln][0]
            for k in range(takes):
                stem = f"{ln}_{rk}_t{k}"
                if (out / "cand" / f"{stem}.wav").exists(): continue
                ex, cw, tp = GRID[k % len(GRID)]; seed = 1300 + 37 * k + 7 * list(LINES).index(ln)
                torch.manual_seed(seed); torch.cuda.manual_seed_all(seed)
                w = m.generate(text, language_id="es", exaggeration=ex, cfg_weight=cw, temperature=tp).squeeze().cpu().numpy()
                w, _ = trim_fade_norm(w.astype(np.float32), m.sr, fade_out_ms=40.0)
                sf.write(out / "cand" / f"{stem}.wav", w, m.sr, subtype="PCM_16")
                (out / "cand" / f"{stem}.json").write_text(json.dumps(dict(line=ln, ref=rk, take=k, text=text, exaggeration=ex, cfg=cw,
                                                                           temp=tp, dur=len(w) / m.sr), indent=1, ensure_ascii=False))
                print(stem, f"{len(w) / m.sr:.2f}s", flush=True)


def match(tx, ln):
    t, gl = LINES[ln]
    return max(difflib.SequenceMatcher(None, norm(tx), norm(x)).ratio() for x in [t] + gl)


def asr(out):
    from faster_whisper import WhisperModel
    wm = WhisperModel("large-v3", device="cpu", compute_type="int8")
    for jp in sorted((out / "cand").glob("*.json"), reverse=bool(os.environ.get("ASR_REV"))):
        meta = json.loads(jp.read_text())
        if "asr" in meta: continue
        segs, _ = wm.transcribe(str(jp.with_suffix(".wav")), language="es", beam_size=5)
        tx = " ".join(s.text.strip() for s in segs)
        meta["asr"] = tx; meta["match"] = match(tx, meta["line"])
        jp.write_text(json.dumps(meta, indent=1, ensure_ascii=False))
        print(f"{meta['match']:.2f} {jp.stem:18s} {tx}", flush=True)


def gaps(w, sr, thr_db=-38, min_ms=25):
    import numpy as np
    win = int(0.01 * sr); env = np.sqrt(np.convolve(w ** 2, np.ones(win) / win, "same")); q = env < env.max() * 10 ** (thr_db / 20)
    best = run = 0
    for v in q:
        run = run + 1 if v else 0; best = max(best, run)
    return best / sr


def pick(out):
    import numpy as np, soundfile as sf
    sys.path.insert(0, str(HOME / "voice"))
    import make_vo_revenge as R, phones_es
    (out / "pick").mkdir(exist_ok=True); (out / "clips").mkdir(exist_ok=True)
    rf = refs(out); tf0 = {k: R.f0_median(*sf.read(p, dtype="float32")) for k, p in rf.items()}
    rep = ["reference median f0: " + ", ".join(f"{k} {v:.0f} Hz" for k, v in tf0.items())]
    picks = {}
    for ln, (text, _) in LINES.items():
        c = [json.loads(p.read_text()) for p in sorted((out / "cand").glob(f"{ln}_*_t*.json"))]
        c = [m for m in c if "asr" in m]
        if not c: rep.append(f"{ln}: NO TAKES"); continue
        for m in c:
            wav = out / "cand" / f"{m['line']}_{m['ref']}_t{m['take']}.wav"
            m["match"] = match(m["asr"], ln)
            if "f0" not in m:
                w, sr = sf.read(wav, dtype="float32"); m["f0"] = R.f0_median(w, sr)
                m["gap"] = gaps(w, sr)
            if "ipa" not in m: m["ipa"] = phones_es.phones(str(wav))
            (out / "cand" / f"{m['line']}_{m['ref']}_t{m['take']}.json").write_text(json.dumps(m, indent=1, ensure_ascii=False))
            m["theta"] = m["ipa"].count("θ"); m["eng"] = sum(m["ipa"].count(x) for x in ("ɹ", "ə", "æ"))
        words = len(text.split())
        def score(m):
            pace = m["dur"] / words
            s = 8 * m["match"] - abs(np.log(max(m["f0"], 1) / tf0[m["ref"]])) * 4 - max(0, 0.38 - pace) * 6 - max(0, pace - 0.52) * 4
            s -= 3 * m["theta"] + 1.5 * m["eng"] + 3 * max(0, m.get("gap", 0) - 0.9) + (3 if m["match"] < 0.8 else 0)
            return s
        c.sort(key=lambda m: -score(m)); m = c[0]
        if ln in PIN: m = [x for x in c if x["take"] == PIN[ln]][0]; rep.append(f"{ln}: PINNED t{PIN[ln]}")
        picks[ln] = m
        rep.append(f"{ln}: {text}")
        for x in c[:3]:
            rep.append(f"   {score(x):5.2f} t{x['take']} ex{x['exaggeration']} {x['dur']:.2f}s f0 {x['f0']:.0f} th{x['theta']} en{x['eng']} m{x['match']:.2f} :: {x['asr']}")
        rep.append(f"      ipa: {m['ipa']}")
    # assemble: sentences -> clips (pauses, loudnorm -18 LUFS / -2 dBTP, MP3 mono 24 kHz 48k)
    narr, camp = {}, {}
    for clip, ids in CLIPS.items():
        if any(i not in picks for i in ids): rep.append(f"clip {clip}: missing sentences"); continue
        parts = []
        for i in ids:
            m = picks[i]; w, sr = sf.read(out / "cand" / f"{m['line']}_{m['ref']}_t{m['take']}.wav", dtype="float32")
            parts += [w, np.zeros(int((PAUSE_DATE if i.endswith("_date") else PAUSES[clip]) * sr), np.float32)]
        full = np.concatenate(parts[:-1]); full = full / (np.abs(full).max() + 1e-9) * 0.708
        tmp = out / "pick" / f"_{clip}.wav"; sf.write(tmp, full, sr, subtype="PCM_16")
        wav = out / "pick" / f"{clip}.wav"; m4a = out / "clips" / f"{clip}.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", "loudnorm=I=-18:TP=-2:LRA=11", "-ar", str(sr), str(wav)], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-ac", "1", "-ar", "24000", "-c:a", "libmp3lame", "-b:a", "48k", str(m4a)], check=True)
        tmp.unlink()
        ent = {"files": [m4a.name], "volume": 1.0}
        if clip.startswith("narrator_"): narr[clip] = ent
        else: camp.setdefault(clip.rsplit("_", 1)[0], {})[clip.rsplit("_", 1)[1]] = ent
        rep.append(f"clip {clip}: {sf.info(wav).duration:.1f}s")
    (out / "clips" / "narr_manifest.json").write_text(json.dumps(narr, indent=1))
    (out / "clips" / "camp_manifest.json").write_text(json.dumps(camp, indent=1))
    (out / "report.txt").write_text("\n".join(rep) + "\n"); print("\n".join(rep))


def verify(out):
    """large-v3 transcript of every ASSEMBLED clip against its script (the shipped audio, not the candidates)."""
    from faster_whisper import WhisperModel
    import wave
    wm = WhisperModel("large-v3", device="cpu", compute_type="int8")
    rep, bad = [], 0
    for clip, ids in CLIPS.items():
        wav = out / "clips" / f"{clip}.mp3"          # the shipped file
        if not wav.exists(): continue
        segs, _ = wm.transcribe(str(wav), language="es", beam_size=5)
        tx = " ".join(s.text.strip() for s in segs)
        scripts = [" ".join(LINES[i][0] for i in ids)] + [" ".join(LINES[i][1][1] for i in ids), " ".join(SENT[i] for i in ids)]
        r = max(difflib.SequenceMatcher(None, norm(tx), norm(x)).ratio() for x in scripts)
        wf = wave.open(str(out / 'pick' / f'{clip}.wav')); d = wf.getnframes() / wf.getframerate(); flag = "" if r >= 0.85 else "  <-- CHECK"; bad += r < 0.85
        rep.append(f"{clip:14s} {d:5.1f}s match {r:.2f}{flag}\n    script: {' '.join(SENT[i] for i in ids)}\n    heard : {tx}")
    rep.append(f"{bad} clip(s) below 0.85")
    (out / "verify.txt").write_text("\n".join(rep) + "\n"); print("\n".join(rep))


if __name__ == "__main__":
    mode, out = sys.argv[1], Path(sys.argv[2])
    takes = int(sys.argv[sys.argv.index("--takes") + 1]) if "--takes" in sys.argv else 6
    {"gen": lambda: gen(out, takes), "asr": lambda: asr(out), "pick": lambda: pick(out), "verify": lambda: verify(out)}[mode]()
