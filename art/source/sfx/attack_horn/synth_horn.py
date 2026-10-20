#!/usr/bin/env python3
"""Synthesized "dah-DUUN" under-attack horns (user, 2026-10-19: "it should be a dah-dune. it should scare/shock you"):
a short brass stab, then a long lower note that swells, layered in octaves with slight detune, a brass filter
envelope (brighter as it gets louder), a little growl, and a short hall. One file per interval.
    ~/mp/bin/python synth_horn.py OUTDIR
"""
import sys, os
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, fftconvolve

SR = 44100
rng = np.random.default_rng(7)


def brass(f0, dur, env, bright, growl=0.0):
    """Band-limited brass-ish tone: harmonics weighted by a brightness that follows the envelope."""
    n = int(dur * SR); t = np.arange(n) / SR
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.2 * t) * np.clip(t / 0.4, 0, 1)
    ph = 2 * np.pi * np.cumsum(f0 * vib) / SR
    y = np.zeros(n)
    for k in range(1, 40):
        if k * f0 > 9000: break
        # brightness: high harmonics come in with the envelope (the brass "blat")
        w = (1.0 / k) * np.clip(bright * env * 2.2 - (k - 1) / 18.0, 0, 1)
        y += w * np.sin(k * ph + rng.uniform(0, 2 * np.pi))
    if growl:
        y *= 1 + growl * np.sin(2 * np.pi * 31 * t + 0.3)
    return y * env


def envelope(dur, att, rel, swell=0.0):
    n = int(dur * SR); t = np.arange(n) / SR
    e = np.clip(t / att, 0, 1) ** 0.6
    e *= 1 + swell * np.clip(t / dur, 0, 1)
    r = int(rel * SR); e[-r:] *= np.linspace(1, 0, r) ** 1.5
    return e / e.max()


def note(f, dur, att, rel, swell, bright, growl):
    e = envelope(dur, att, rel, swell)
    y = 0
    for mult, det, g in ((1, 0, 1.0), (1, 1.006, 0.7), (0.5, 1.0, 0.8), (0.5, 0.996, 0.5), (2, 1.003, 0.25)):
        y = y + g * brass(f * mult * (det or 1), dur, e, bright, growl)
    return y


def hall(y, secs=1.6, mix=0.22):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t * 4.5)
    ir = sosfilt(butter(2, 3500, "low", fs=SR, output="sos"), ir)
    wet = fftconvolve(y, ir)[: len(y) + n]
    wet = np.pad(wet, (0, len(y) + n - len(wet)))
    out = np.pad(y, (0, n)) + mix * wet / np.abs(wet).max() * np.abs(y).max()
    return out


def horn(f1, f2, name, out):
    a = note(f1, 0.24, 0.012, 0.05, 0.0, 1.0, 0.0)
    gap = np.zeros(int(0.035 * SR))
    b = note(f2, 1.55, 0.03, 0.45, 0.6, 0.95, 0.06)
    y = np.concatenate([a, gap, b])
    y = sosfilt(butter(2, 60, "high", fs=SR, output="sos"), y)
    y = np.tanh(1.8 * y / np.abs(y).max())        # a little saturation: the bell blaring
    y = hall(y)
    y = y / np.abs(y).max() * 10 ** (-1 / 20)
    k = int(0.15 * SR); y[-k:] *= np.linspace(1, 0, k)
    wavfile.write(os.path.join(out, f"synth_{name}.wav"), SR, (y * 32767).astype(np.int16))


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    D3, A2, G2, F2 = 146.83, 110.0, 98.0, 87.31
    horn(D3, A2, "fourth_D3_A2", out)       # dah-DUUN down a fourth (D -> A)
    horn(D3, G2, "fifth_D3_G2", out)        # down a fifth
    horn(146.83, 103.83, "tritone_D3_Ab2", out)   # down a tritone: the most unsettling
    horn(220.0, 146.83, "high_A3_D3", out)  # an octave up, brighter
    # the user's notes (2026-10-19: "try G4, D5"): dah on G4, the long DUUN up a fifth on D5
    horn(392.0, 587.33, "G4_D5", out)
    horn(196.0, 293.66, "G3_D4", out)       # the same an octave lower, heavier
    print("ok")
