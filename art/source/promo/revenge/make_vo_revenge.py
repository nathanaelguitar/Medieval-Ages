#!/usr/bin/env python3
"""Narration for the revenge short: an older man, first person, grave. Chatterbox on the Spark.

Voice: the game's narrator (Kokoro bm_george seed -> Chatterbox), in the delivery the user liked:
the grave "Godspeed... my liege." of tutorial step 24 (art/pipeline/narr_godspeed.py: exaggeration
0.8, cfg 0.25, temperature 0.75, no pitch shift). Two references are tried for every line:
  seed   ~/voice/out_narr/refs/narrator_seed.wav at the grave settings (the exact s24 recipe)
  grave  the grave half of the shipped take (art/source/narration/narrator_s24_final_24k.wav, after
         its last long pause), since Chatterbox copies its reference's delivery
Every take is transcribed (Whisper small.en); picks need a near-exact transcript, then rank by how
close their median pitch is to the s24 grave take (not deeper, not higher) and by pace.

    scp art/source/promo/revenge/make_vo_revenge.py art/source/narration/narrator_s24_final_24k.wav spark:~/voice/
    ssh spark 'cd ~/voice && nice -n 10 venv/bin/python make_vo_revenge.py --out out_revenge --takes 6'
    rsync -a spark:~/voice/out_revenge/ art/out/promo/revenge/vo/
Outputs: out/cand/<line>_<ref>_t<k>.wav (+json), out/pick/<line>.wav (24 kHz mono, trimmed, -3 dBFS),
out/report.txt.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np, soundfile as sf

HOME = Path.home()
sys.path.insert(0, str(HOME / "voice"))
from make_voices import gen_take, trim_fade_norm, Asr, match_score, SR_GEN, log   # noqa: E402

LINES = {
    "l1": "I was eight summers old when they came.",
    "l2": "Red cloaks. Three lions on their banners.",
    "l3": "They burned everything my father built.",
    "l4a": "I took his banner from the ashes...",
    "l4b": "and I swore an oath.",
    "l5": "Twenty winters I trained. I built. I waited.",
    "l6": "Now I ride beneath my father's lion.",
    "l7": "And now... they burn.",
}
# second pass: the same words phrased with pauses, which is where the s24 take's gravity came from
# ("Godspeed... my liege."); the first pass came out at ~0.27 s a word, too brisk for an old man
SLOW = {
    "l1s": "I was eight summers old... when they came.",
    "l2s": "Red cloaks... Three lions on their banners.",
    "l3s": "They burned everything... my father built.",
    "l4as": "I took his banner... from the ashes.",
    "l4bs": "And I swore... an oath.",
    "l5s": "Twenty winters, I trained... I built... I waited.",
    "l6s": "Now... I ride beneath my father's lion.",
    "l7s": "And now... they burn.",
}
LINES.update(SLOW)
# (exaggeration, cfg_weight, temperature): the s24 grave setting first, then two neighbours
GRID = [(0.8, 0.25, 0.75), (0.7, 0.3, 0.7), (0.65, 0.3, 0.75)]
GRID_SLOW = [(0.8, 0.25, 0.75), (0.7, 0.2, 0.7), (0.75, 0.22, 0.75)]


def f0_median(w, sr):
    import librosa
    f0, _, _ = librosa.pyin(w, fmin=55, fmax=300, sr=sr)
    f0 = f0[~np.isnan(f0)]
    return float(np.median(f0)) if len(f0) else 0.0


def grave_half(path, out):
    """The part of the s24 take after its last pause of >= 0.3 s (the grave "Godspeed... my liege.")."""
    w, sr = sf.read(path, dtype="float32")
    if w.ndim > 1: w = w.mean(1)
    win = int(0.02 * sr); env = np.sqrt(np.convolve(w ** 2, np.ones(win) / win, "same"))
    quiet = env < env.max() * 10 ** (-40 / 20)
    gaps, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]: j += 1
            if (j - i) / sr >= 0.3 and i > 0 and j < len(quiet) - sr * 0.5: gaps.append((i, j))
            i = j
        else: i += 1
    # the long pause before "Godspeed" sits in the last third of the take
    gaps = [g for g in gaps if g[0] > len(w) * 0.6] or gaps
    a = gaps[-1][1] if gaps else int(len(w) * 0.7)
    g = w[max(0, a - int(0.02 * sr)):]
    sf.write(out, g, sr); log("grave ref", out, f"{len(g) / sr:.2f}s from {a / sr:.2f}s")
    return out, g, sr


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="out_revenge"); ap.add_argument("--takes", type=int, default=6)
    ap.add_argument("--lines", default=""); ap.add_argument("--post-only", action="store_true")
    ap.add_argument("--finish", action="store_true", help="pick across both passes, open the phrasing pause, slow to TEMPO -> pick/")
    a = ap.parse_args()
    out = Path(a.out); (out / "cand").mkdir(parents=True, exist_ok=True); (out / "pick").mkdir(exist_ok=True)
    refs = {"seed": HOME / "voice/out_narr/refs/narrator_seed.wav"}
    gpath, gw, gsr = grave_half(HOME / "voice/narrator_s24_final_24k.wav", out / "grave_ref.wav")
    refs["grave"] = gpath
    target_f0 = f0_median(gw, gsr); log(f"s24 grave take median f0 {target_f0:.1f} Hz")
    (out / "target.json").write_text(json.dumps({"f0": target_f0}))
    if a.finish:
        finish(out); return
    lines = a.lines.split(",") if a.lines else list(LINES)
    if not a.post_only:
        from chatterbox.tts import ChatterboxTTS
        model = ChatterboxTTS.from_pretrained(device="cuda"); asr = Asr()
        for rname, rpath in refs.items():
            model.prepare_conditionals(str(rpath), exaggeration=0.8)
            for ln in lines:
                text = LINES[ln]
                for k in range(a.takes):
                    stem = f"{ln}_{rname}_t{k}"
                    if (out / "cand" / f"{stem}.json").exists(): continue
                    g = GRID_SLOW if ln in SLOW else GRID; ex, cw, tp = g[k % len(g)]
                    w = gen_take(model, text, ex, cw, tp, 900 + 37 * k + 7 * list(LINES).index(ln))
                    wt, _ = trim_fade_norm(w, SR_GEN, fade_out_ms=40.0)
                    tx = asr(wt, SR_GEN); m = match_score(tx, text, text)
                    meta = dict(line=ln, ref=rname, take=k, text=text, exaggeration=ex, cfg=cw, temp=tp, asr=tx, match=m,
                                dur=len(wt) / SR_GEN, f0=f0_median(wt, SR_GEN))
                    sf.write(out / "cand" / f"{stem}.wav", wt, SR_GEN, subtype="PCM_16")
                    (out / "cand" / f"{stem}.json").write_text(json.dumps(meta, indent=1))
                    log(f"{stem:18s} ex{ex} cfg{cw} {meta['dur']:.2f}s f0 {meta['f0']:.0f} m{m:.2f} :: {tx}")
    # rank: transcript first, then pitch closest to the s24 grave take, then a measured pace
    rep = [f"s24 grave take median f0 {target_f0:.1f} Hz"]
    for ln in lines:
        c = [json.loads(p.read_text()) for p in sorted((out / "cand").glob(f"{ln}_*_t*.json"))]
        if not c: continue
        words = len(LINES[ln].split())
        def score(m):
            pace = m["dur"] / words      # seconds per word: grave ~0.42-0.6
            return (3 * m["match"] - abs(np.log(max(m["f0"], 1) / target_f0)) * 6 - max(0, 0.42 - pace) * 6 - max(0, pace - 0.65) * 4)
        c.sort(key=lambda m: -score(m))
        best = c[0]; src = out / "cand" / f"{best['line']}_{best['ref']}_t{best['take']}.wav"
        w, sr = sf.read(src, dtype="float32"); sf.write(out / "pick" / f"{ln}.wav", w, sr, subtype="PCM_16")
        rep.append(f"{ln}: {LINES[ln]}")
        for m in c[:5]:
            rep.append(f"   {score(m):5.2f}  {m['ref']:5s} t{m['take']} ex{m['exaggeration']} {m['dur']:.2f}s f0 {m['f0']:.0f} m{m['match']:.2f} :: {m['asr']}")
    (out / "report.txt").write_text("\n".join(rep) + "\n"); print("\n".join(rep))


# finishing: the takes come out brisk (~0.3 s a word; Chatterbox ignores "..."), so the chosen take of
# each line gets its main phrasing gap opened to a set length and a gentle pitch-preserving slow-down.
# line: (pause after the Nth gap of the take, counted by position in the sentence, in seconds)
FINISH = {"l1": 0.30, "l2": 0.55, "l3": 0.25, "l4a": 0.25, "l4b": 0.0, "l5": 0.0, "l6": 0.30, "l7": 0.50}
# which word the gap follows (the gap is the internal pause nearest that point of the line, by time)
GAP_AT = {"l1": 5 / 8, "l2": 2 / 7, "l3": 3 / 6, "l4a": 4 / 7, "l6": 1 / 7, "l7": 2 / 4}
TEMPO = 0.93


def gaps(w, sr, thr_db=-38, min_ms=25):
    win = int(0.01 * sr); env = np.sqrt(np.convolve(w ** 2, np.ones(win) / win, "same")); q = env < env.max() * 10 ** (thr_db / 20)
    out, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]: j += 1
            if i > 0 and j < len(q) and (j - i) / sr * 1000 >= min_ms: out.append((i, j))
            i = j
        else: i += 1
    return out


def finish(out):
    import subprocess
    rep = []
    for ln, pause in FINISH.items():
        # re-rank both passes together with the same score as main()
        c = []
        for key in (ln, ln + "s"):
            c += [json.loads(p.read_text()) for p in sorted((out / "cand").glob(f"{key}_*_t*.json"))]
        tf0 = json.loads((out / "target.json").read_text())["f0"]
        words = len(LINES[ln].split())
        sc = lambda m: 3 * m["match"] - abs(np.log(max(m["f0"], 1) / tf0)) * 6 - max(0, 0.42 - m["dur"] / words) * 6
        c.sort(key=lambda m: -sc(m)); m = c[0]
        w, sr = sf.read(out / "cand" / f"{m['line']}_{m['ref']}_t{m['take']}.wav", dtype="float32")
        if pause > 0 and ln in GAP_AT:
            g = gaps(w, sr)
            if g:
                tgt = GAP_AT[ln] * len(w)
                i, j = min(g, key=lambda ij: abs((ij[0] + ij[1]) / 2 - tgt))
                have = (j - i) / sr
                if have < pause:
                    mid = (i + j) // 2
                    w = np.concatenate([w[:mid], np.zeros(int((pause - have) * sr), np.float32), w[mid:]])
        tmp = out / "pick" / f"_{ln}.wav"; sf.write(tmp, w, sr, subtype="PCM_16")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af", f"atempo={TEMPO}", "-ar", str(sr), str(out / "pick" / f"{ln}.wav")], check=True)
        tmp.unlink()
        d = sf.info(out / "pick" / f"{ln}.wav").duration
        rep.append(f"{ln}: {m['line']} {m['ref']} t{m['take']} ex{m['exaggeration']} f0 {m['f0']:.0f} -> {d:.2f}s :: {m['asr']}")
    (out / "finish.txt").write_text("\n".join(rep) + "\n"); print("\n".join(rep))


if __name__ == "__main__":
    main()
