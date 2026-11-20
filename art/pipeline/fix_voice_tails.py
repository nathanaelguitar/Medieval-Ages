#!/usr/bin/env python3
"""Clean the ends of the clips in a make_voices.py game dir (the German and Spanish banks).

Two faults were heard on some clips: an extra second "line" after the real one (the TTS kept talking) and an abrupt
cut (the clip stops while it is still loud).  For every <voice>_<set>_<n>.wav:
  1. Whisper (word timestamps, language from the voice suffix) transcribes it; the prefix of the words that best matches
     one of the voice's lines for that set is the real line (its last word's end = exp_end);
  2. finish_clip() (gemini_battlecries.py): extra speech is cut ~10 ms before its onset on a zero crossing (the real
     line's decay is kept), an extra line with no gap is flagged "cut by hand"; otherwise the natural tail is kept down
     to -50 dB and faded over 18 ms; then the peak goes back to -3 dBFS.
The original is kept in <dir>/tails_orig/.  Prints one line per changed clip.

    venv/bin/python fix_voice_tails.py --dir out_de/game --voices soldier_de,vill_m_de,vill_f_de
"""
import argparse
import difflib
import shutil
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).parent))
import make_voices as mv  # noqa: E402
import gemini_battlecries as gb  # noqa: E402


def expected(voice, kind):
    lines = mv.VOICES[voice]["lines"][kind]
    return [norm for t, d, g in lines for x in (*t.split("|"), d) if (norm := mv.norm_text(x))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--voices", required=True)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    from transformers import pipeline
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device="cpu")
    import torch
    torch.set_grad_enabled(False)
    d = Path(a.dir)
    orig = d / "tails_orig"
    if not a.dry:
        orig.mkdir(exist_ok=True)
    fixed = total = 0
    uncertain = []
    for v in a.voices.split(","):
        lang = v.rsplit("_", 1)[1]
        for p in sorted(d.glob(f"{v}_*.wav")):
            kind = p.stem[len(v) + 1:].rsplit("_", 1)[0]
            if kind not in mv.VOICES[v]["lines"]:
                continue
            total += 1
            src = orig / p.name if (orig / p.name).exists() else p       # idempotent: always start from the original
            w, sr = sf.read(src, dtype="float32")
            w = w.mean(axis=1) if w.ndim > 1 else w
            r = asr({"raw": w, "sampling_rate": sr}, return_timestamps="word",
                    generate_kwargs={"language": lang, "task": "transcribe", "max_new_tokens": 48})   # a looping decode must not eat memory
            chunks = [c for c in r.get("chunks", []) if c["timestamp"][1] is not None]
            notes, exp_end = [], None
            exp = expected(v, kind)
            if chunks and exp:
                best, bk = 0.0, len(chunks)
                for k in range(1, len(chunks) + 1):
                    sc = max(difflib.SequenceMatcher(None, mv.norm_text("".join(c["text"] for c in chunks[:k])), e).ratio() for e in exp)
                    if sc >= best - 1e-6:                 # an exact tie keeps the longer prefix ("Drauf, Brueder!" is a valid line)
                        best, bk = max(best, sc), k
                if bk < len(chunks):
                    exp_end = chunks[bk - 1]["timestamp"][1]
                    notes.append(f"extra words: '{''.join(c['text'] for c in chunks[bk:]).strip()}'")
            w2, note, unc = gb.finish_clip(w, sr, exp_end, gap_cut=False)
            if unc:
                uncertain.append(p.name)
            if note:
                notes.append(note)
            tail = np.sqrt(np.mean(w[-int(sr * 0.008):] ** 2)) / (np.abs(w).max() + 1e-9)
            if tail > 0.05:
                notes.append(f"abrupt end (last 8 ms at {tail * 100:.0f}% of peak)")
            if not notes:
                continue
            fixed += 1
            print(f"{p.name}: {'; '.join(notes)}  ({len(w) / sr:.2f}s -> {len(w2) / sr:.2f}s)  heard: {r['text'].strip()}", flush=True)
            if not a.dry:
                if not (orig / p.name).exists():
                    shutil.copy2(p, orig / p.name)
                w2 = w2 * (10 ** (-3 / 20) / (np.abs(w2).max() + 1e-9))
                sf.write(p, w2, sr, subtype="PCM_16")
    print(f"{fixed} of {total} clips changed")
    print("UNCERTAIN (extra speech with no gap, cut by hand in Logic):", ", ".join(uncertain) or "none")


if __name__ == "__main__":
    main()
