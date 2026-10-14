"""Rank the chess-short foley masters with CLAP (laion/clap-htsat-unfused) and reject tonal takes.

Score = similarity to the sound's description minus the best similarity to a set of negatives
(beeps, electronic tones, music, speech). A take is also rejected when its spectrum has one dominant
narrow peak (peak / median magnitude over 0.1-8 kHz above 60x): that is the signature of the 172 Hz
beep an earlier promo shipped. Run on the Spark after `sfx_chess.py post`:

    ~/voice/venv/bin/python clap_chess.py ~/sfx/out_chess   -> clap_chess.json (+ top 4 per sound printed)
"""
import glob, json, os, sys, warnings; warnings.filterwarnings("ignore")
import numpy as np, soundfile as sf, librosa, torch
from transformers import ClapModel, ClapProcessor

OUT = sys.argv[1]
D = {"piece_click": "a heavy wooden chess piece knocked down on a wooden board",
     "piece_slide": "a wooden chess piece sliding across a wooden board",
     "piece_topple": "a wooden chess piece falling over and clattering on a wooden board",
     "hall_fire": "a quiet room with a crackling fireplace",
     "hooves": "horses galloping, thundering hooves",
     "volley": "many arrows whooshing through the air",
     "march": "soldiers marching with clinking armour",
     "boom": "a deep heavy wooden impact boom",
     "fire_roar": "a large fire roaring with cracking wood",
     "cheer": "a crowd of men cheering"}
NEG = ["an electronic beep tone", "a pure sine wave tone", "music with a melody", "a person speaking words",
       "static hiss and distorted digital noise"]
T = lambda x: x if torch.is_tensor(x) else (x.pooler_output if getattr(x, "pooler_output", None) is not None else x[0])
m = ClapModel.from_pretrained("laion/clap-htsat-unfused").eval(); p = ClapProcessor.from_pretrained("laion/clap-htsat-unfused")

def tonal(w, sr):
    S = np.abs(np.fft.rfft(w * np.hanning(len(w)))); f = np.fft.rfftfreq(len(w), 1 / sr)
    band = (f > 100) & (f < 8000); s = S[band]
    return float(s.max() / (np.median(s) + 1e-9))

res = {}
for k, desc in D.items():
    fs = sorted(glob.glob(os.path.join(OUT, "masters", f"{k}_*.wav")))
    if not fs: continue
    ti = p(text=[desc] + NEG, return_tensors="pt", padding=True)
    with torch.no_grad(): te = T(m.get_text_features(**ti)); te = te / te.norm(dim=-1, keepdim=True)
    rows = []
    for f in fs:
        w, sr = sf.read(f, dtype="float32"); w = w.mean(1) if w.ndim > 1 else w
        tn = tonal(w, sr)
        a = librosa.resample(w, orig_sr=sr, target_sr=48000)
        ai = p(audio=[a], sampling_rate=48000, return_tensors="pt")
        with torch.no_grad(): ae = T(m.get_audio_features(**ai)); ae = ae / ae.norm(dim=-1, keepdim=True)
        s = (ae @ te.T)[0].numpy()
        rows.append({"file": os.path.basename(f), "score": round(float(s[0] - s[1:].max()), 4), "pos": round(float(s[0]), 4),
                     "tonal": round(tn, 1), "dur": round(len(w) / sr, 3), "reject": tn > 60})
    rows.sort(key=lambda r: (r["reject"], -r["score"]))
    res[k] = rows
    print(k); [print(f"   {r['score']:+.3f} pos {r['pos']:.3f} tonal {r['tonal']:6.1f} {r['dur']:.2f}s {'REJECT ' if r['reject'] else ''}{r['file']}") for r in rows[:4]]
json.dump(res, open(os.path.join(OUT, "clap_chess.json"), "w"), indent=1)
