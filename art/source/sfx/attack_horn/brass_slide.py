#!/usr/bin/env python3
"""Under-attack horn, slide version (user, 2026-10-19: "hold first note for half a note and then slide up to the second
one. full brass"): full brass (trumpets, French horns and trombones an octave below) holds G4 for a half note, then
glides up a fifth to D5 and holds it, swelling. Each layer is one continuous voice: the G sustain sample read at a
rate that ramps up a fifth over the slide (a smooth glissando), crossfaded into the recorded D sustain as it lands.
    ~/mp/bin/python brass_slide.py SRC_DIR OUT_DIR
"""
import os, sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brass_horn import sample, hall, SR

LAYERS = [("Tr-3L_nA_sus_f", "G4", "D5", 1.0), ("HO-4L_nA_sus_f", "G3", "D4", 0.7), ("PO-3L_nA_sus_ff", "G3", "D4", 0.8)]


def voice(src, kind, lo, hi, hold, slide, top):
    a = sample(src, kind, lo, 8.0)                      # the low note, long enough to read faster through
    b = sample(src, kind, hi, top + slide + 0.3)
    n = int((hold + slide + top) * SR); t = np.arange(n) / SR
    s = np.clip((t - hold) / slide, 0, 1); s = s * s * (3 - 2 * s)   # smooth glide shape
    rate = 2 ** (7 / 12 * s)                            # up a fifth
    pos = np.cumsum(rate) - rate[0]
    glide = np.interp(pos, np.arange(len(a)), a)
    # land on the recorded high note: crossfade over the last 40% of the slide
    land = np.clip((t - hold - 0.6 * slide) / (0.4 * slide), 0, 1)
    bb = np.zeros(n); k0 = int((hold + 0.6 * slide) * SR); seg = b[: n - k0]; bb[k0:k0 + len(seg)] = seg
    # level-match the two recordings
    ra = np.sqrt(np.mean(glide[int(0.2 * SR):int(hold * SR)] ** 2)); rb = np.sqrt(np.mean(seg[int(0.3 * SR):] ** 2)) + 1e-9
    return glide * (1 - land) + bb * land * (ra / rb)


def build(src, out, name, hold, slide, top, swell=0.45):
    print(name)
    y = sum(g * voice(src, k, lo, hi, hold, slide, top) for k, lo, hi, g in LAYERS)
    t = np.arange(len(y)) / SR
    a = int(0.008 * SR); y[:a] *= np.linspace(0, 1, a)
    y *= 1 + swell * np.clip((t - hold) / (slide + 0.8), 0, 1)        # it swells as it climbs and lands
    r = int(0.45 * SR); y[-r:] *= np.linspace(1, 0, r) ** 1.4
    y = sosfilt(butter(2, 50, "high", fs=SR, output="sos"), y)
    y = np.tanh(1.4 * y / np.abs(y).max())
    y = hall(y)
    y = y / np.abs(y).max() * 10 ** (-1 / 20)
    k = int(0.2 * SR); y[-k:] *= np.linspace(1, 0, k)
    wavfile.write(os.path.join(out, f"slide_{name}.wav"), SR, (y * 32767).astype(np.int16))


if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
    build(src, out, "120bpm_half_note", hold=1.0, slide=0.3, top=1.5)      # half note at 120 bpm = 1.0 s
    build(src, out, "160bpm_half_note", hold=0.75, slide=0.25, top=1.3)    # quicker, for a game alert
    build(src, out, "120bpm_long_slide", hold=1.0, slide=0.55, top=1.4)    # a slower, more menacing glide
