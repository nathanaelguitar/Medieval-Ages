#!/usr/bin/env python3
"""Whisper check of the picked narration (the names: Crécy, Poitiers, Agincourt/Azincourt, Genoese/genoveses):
faster-whisper large-v3 on every pick/<line>.wav, word timestamps and probabilities, for EN and ES.
    rsync -a art/out/promo/longbow_epic/vox_en/pick art/out/promo/longbow_epic/vox_es/pick spark:~/lbe_verify/<lang>/
    ssh spark 'CUDA_VISIBLE_DEVICES= nice ~/repos/FastVideo/.venv/bin/python verify_vo_lbe.py ~/lbe_verify'
Writes <dir>/whisper_<lang>.txt."""
import sys
from pathlib import Path
from faster_whisper import WhisperModel
root = Path(sys.argv[1]); wm = WhisperModel("large-v3", device="cpu", compute_type="int8")
for lang in ("en", "es"):
    rep = []
    for p in sorted((root / lang / "pick").glob("l*.wav"), key=lambda q: int(q.stem[1:])):
        segs, _ = wm.transcribe(str(p), language=lang, beam_size=5, word_timestamps=True)
        words = [w for s in segs for w in s.words]
        rep.append(f"{p.stem}: " + "".join(w.word for w in words).strip())
        rep.append("    " + " ".join(f"{w.word.strip()}({w.probability:.2f})" for w in words))
    (root / f"whisper_{lang}.txt").write_text("\n".join(rep) + "\n"); print("\n".join(rep), flush=True)
