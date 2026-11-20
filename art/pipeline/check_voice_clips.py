#!/usr/bin/env python3
"""Check every clip of a make_voices.py game dir against its line with the multilingual Whisper (language from the voice suffix).

For each <voice>_<set>_<n>.wav: best match against the set's lines (and which line), extra words after the best-matching prefix
(the TTS kept talking), the length of the quiet tail after the last real word, and whether the last 8 ms are still loud (abrupt end).
Prints one line per clip and a summary; exit code 1 when a clip fails (score < --min, extra words, abrupt end).

    venv/bin/python check_voice_clips.py --dir out_pt/game --voices soldier_pt,vill_m_pt,vill_f_pt
"""
import argparse
import difflib
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).parent))
import make_voices as mv  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--voices", required=True)
    ap.add_argument("--min", type=float, default=0.7)
    a = ap.parse_args()
    from transformers import pipeline
    import torch
    torch.set_grad_enabled(False)
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small", device="cpu")
    d = Path(a.dir)
    bad, n = [], 0
    for v in a.voices.split(","):
        lang = v.rsplit("_", 1)[1]
        for p in sorted(d.glob(f"{v}_*.wav"), key=lambda q: (q.stem.rsplit("_", 1)[0], int(q.stem.rsplit("_", 1)[1]))):
            kind = p.stem[len(v) + 1:].rsplit("_", 1)[0]
            if kind not in mv.VOICES[v]["lines"]:
                continue
            n += 1
            w, sr = sf.read(p, dtype="float32")
            w = w.mean(axis=1) if w.ndim > 1 else w
            r = asr({"raw": w, "sampling_rate": sr}, return_timestamps="word",
                    generate_kwargs={"language": lang, "task": "transcribe", "max_new_tokens": 48})
            ch = [c for c in r.get("chunks", []) if c["timestamp"][1] is not None]
            lines = [[mv.norm_text(x) for x in (*t.split("|"), disp)] for t, disp, g in mv.VOICES[v]["lines"][kind]]
            best, bl, bk = 0.0, -1, len(ch)
            for k in range(1, len(ch) + 1):
                txt = mv.norm_text("".join(c["text"] for c in ch[:k]))
                for li, vs in enumerate(lines):
                    sc = max(difflib.SequenceMatcher(None, txt, x).ratio() for x in vs if x)
                    if sc > best + 1e-6 or (abs(sc - best) < 1e-6 and li == bl):
                        best, bl, bk = sc, li, k
            extra = "".join(c["text"] for c in ch[bk:]).strip()
            end = ch[bk - 1]["timestamp"][1] if ch and bk else 0.0
            dur = len(w) / sr
            tail = np.sqrt(np.mean(w[-int(sr * 0.008):] ** 2)) / (np.abs(w).max() + 1e-9)
            fail = best < a.min or bool(extra) or tail > 0.05
            if fail:
                bad.append(p.name)
            print(f"{'FAIL' if fail else 'ok  '} {p.name:28s} line {bl} score {best:.2f} dur {dur:.2f}s end {end:.2f}s tail {tail * 100:.1f}%"
                  f"{'  EXTRA: ' + extra if extra else ''}  heard: {r['text'].strip()}", flush=True)
    print(f"{n} clips, {len(bad)} failing: {', '.join(bad) or 'none'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
