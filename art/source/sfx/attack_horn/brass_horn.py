#!/usr/bin/env python3
"""The under-attack horn from Logic Pro / GarageBand's orchestral brass samples (user, 2026-10-19: "a dah-dune ...
it should scare/shock you", "try G4, D5", "use a trumpet from there"). dah = a staccato fortissimo stab on G4, DUUN
= a long fortissimo sustain on D5 that swells, the trumpet section doubled by French horns and trombones an octave
below in the fuller mixes, a short hall. Samples are the nearest recorded note, resampled to pitch (<= 1 semitone).
    ~/mp/bin/python brass_horn.py SRC_DIR OUT_DIR
"""
import os, re, sys, glob
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, butter, sosfilt, fftconvolve
from fractions import Fraction

SR = 44100
NOTE = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}
midi = lambda n: 12 * (int(n[-1]) + 1) + NOTE[n[:-1]]


def load(path):
    sr, w = wavfile.read(path); w = w.astype(np.float32) / 32768
    if w.ndim > 1: w = w.mean(1)
    return w


def sample(src, kind, note, secs):
    """Nearest sample of `kind` (a filename fragment) to `note`, pitch-shifted by resampling, cut to secs."""
    target = midi(note); best = None
    for f in glob.glob(os.path.join(src, f"*{kind}*.wav")):
        m = re.search(r"_([A-G]#?\d)\.wav$", f)
        if not m: continue
        d = target - midi(m.group(1))
        if best is None or abs(d) < abs(best[1]): best = (f, d)
    f, d = best
    w = load(f)
    # trim the leading silence so every layer speaks together
    on = np.argmax(np.abs(w) > 0.03 * np.abs(w).max()); w = w[max(0, on - 40):]
    if d:
        r = Fraction(2 ** (-d / 12)).limit_denominator(200)
        w = resample_poly(w, r.numerator, r.denominator)
    n = int(secs * SR)
    w = np.pad(w, (0, max(0, n - len(w))))[:n]
    print(f"   {note:3s} {kind:18s} <- {os.path.basename(f)} ({d:+d} st)")
    return w


def fade(w, att, rel):
    a = int(att * SR); r = int(rel * SR)
    if a: w[:a] *= np.linspace(0, 1, a)
    w[-r:] *= np.linspace(1, 0, r) ** 1.4
    return w


def hall(y, secs=1.8, mix=0.25, seed=3):
    rng = np.random.default_rng(seed); n = int(secs * SR); t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t * 3.8)
    ir = sosfilt(butter(2, 4000, "low", fs=SR, output="sos"), ir)
    wet = fftconvolve(y, ir); wet = np.pad(wet, (0, max(0, len(y) + n - len(wet))))[: len(y) + n]
    return np.pad(y, (0, n)) + mix * wet / (np.abs(wet).max() + 1e-9) * np.abs(y).max()


def horn(src, out, name, lo, hi, layers, dah=0.30, gap=0.03, duun=1.6, swell=0.5):
    print(name)
    a = sum(g * fade(sample(src, k, sh(lo), dah), 0, 0.06) for k, sh, g in layers["stac"])
    b = sum(g * fade(sample(src, k, sh(hi), duun), 0, 0.5) for k, sh, g in layers["sus"])
    t = np.arange(len(b)) / SR
    b = b * (1 + swell * np.clip(t / 0.9, 0, 1))          # the long note swells: the dread
    y = np.concatenate([a * 1.15, np.zeros(int(gap * SR)), b])
    y = sosfilt(butter(2, 50, "high", fs=SR, output="sos"), y)
    y = np.tanh(1.4 * y / np.abs(y).max())
    y = hall(y)
    y = y / np.abs(y).max() * 10 ** (-1 / 20)
    k = int(0.2 * SR); y[-k:] *= np.linspace(1, 0, k)
    wavfile.write(os.path.join(out, f"brass_{name}.wav"), SR, (y * 32767).astype(np.int16))


same = lambda n: n
down = lambda n: n[:-1] + str(int(n[-1]) - 1)
TR = {"stac": [("Tr-3_stac_f1", same, 1.0)], "sus": [("Tr-3L_nA_sus_f", same, 1.0)]}
TR_HO = {"stac": [("Tr-3_stac_f1", same, 1.0), ("HO-4_stac_f1", down, 0.8)],
         "sus": [("Tr-3L_nA_sus_f", same, 1.0), ("HO-4L_nA_sus_f", down, 0.8)]}
FULL = {"stac": [("Tr-3_stac_f1", same, 1.0), ("HO-4_stac_f1", down, 0.7), ("PO-3_nA_8-120_ff1", down, 0.8)],
        "sus": [("Tr-3L_nA_sus_f", same, 1.0), ("HO-4L_nA_sus_f", down, 0.7), ("PO-3L_nA_sus_ff", down, 0.8)]}

if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
    horn(src, out, "G4_D5_trumpets", "G4", "D5", TR)
    horn(src, out, "G4_D5_trumpets_horns", "G4", "D5", TR_HO)
    horn(src, out, "G4_D5_full_brass", "G4", "D5", FULL)
    horn(src, out, "G4_D5_full_brass_short", "G4", "D5", FULL, dah=0.22, duun=1.2, swell=0.3)
