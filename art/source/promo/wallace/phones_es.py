#!/usr/bin/env python3
"""Seseo check for the Spanish narration: a wav2vec2 phoneme recogniser (facebook/wav2vec2-lv-60-espeak-cv-ft,
IPA output) transcribes each take, and we count [θ] (Castilian "c/z") against [s]. A Latin American take has no
[θ]. Calibrated on Kokoro's Castilian (espeak "es") and Latin American (espeak "es-419") renderings.
Usage (voice venv, CPU is fine): phones_es.py FILE.wav [...]   -> prints  θ-count s-count  phones
"""
import sys, numpy as np, soundfile as sf, librosa, torch
from transformers import AutoProcessor, Wav2Vec2ForCTC
M = "facebook/wav2vec2-lv-60-espeak-cv-ft"
proc = AutoProcessor.from_pretrained(M); model = Wav2Vec2ForCTC.from_pretrained(M).eval()

def phones(path):
    y, sr = sf.read(path, dtype="float32")
    if y.ndim > 1: y = y.mean(1)
    y = librosa.resample(y, orig_sr=sr, target_sr=16000)
    with torch.inference_mode():
        ids = model(proc(y, sampling_rate=16000, return_tensors="pt").input_values).logits.argmax(-1)
    return proc.batch_decode(ids)[0]

if __name__ == "__main__":
    for p in sys.argv[1:]:
        ph = phones(p); print(f"θ{ph.count('θ'):2d} s{ph.count('s'):3d}  {p.split('/')[-1]:28s} {ph}", flush=True)
