#!/usr/bin/env python3
"""Measure the owner's Christ ist erstanden recording (needs librosa), same metrics as chant_check.py, plus an
alignment of its pitch track to the EG 99 first stanza (chant_synth.CHRIST) over all transpositions.
   python3 chant_owner_analyse.py owner.wav loop.wav [MELODY=CHRIST] [seconds=34]"""
import sys
from pathlib import Path

import librosa
import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).parent))
import chant_synth as cs

y, sr = librosa.load(sys.argv[1], sr=22050, mono=True)
dur = y.size / sr
hop = 256
f0, vf, vp = librosa.pyin(y, fmin=60, fmax=700, sr=sr, frame_length=4096, hop_length=hop, fill_na=np.nan)
t = np.arange(f0.size) * hop / sr
v = ~np.isnan(f0)
print(f"duration {dur:.1f} s; voiced frames {v.mean()*100:.0f}%; f0 median {np.nanmedian(f0):.0f} Hz "
      f"(midi {69+12*np.log2(np.nanmedian(f0)/440):.1f}); f0 5-95%: {np.nanpercentile(f0,5):.0f}-{np.nanpercentile(f0,95):.0f} Hz "
      f"= {12*np.log2(np.nanpercentile(f0,95)/np.nanpercentile(f0,5)):.1f} semitones")
# vibrato: contiguous voiced runs > 1.0 s
semi = 12 * np.log2(np.where(v, f0, np.nan) / 440) + 69
vibs, i = [], 0
fr = sr / hop
while i < v.size:
    if v[i]:
        j = i
        while j < v.size and v[j]:
            j += 1
        if (j - i) / fr > 1.0:
            c = (semi[i:j] - np.mean(semi[i:j])) * 100
            sos = signal.butter(2, [3.5, 7.0], "band", fs=fr, output="sos")
            vibs.append(np.sqrt(2) * np.std(signal.sosfiltfilt(sos, c)))
        i = j
    else:
        i += 1
print(f"vibrato amplitude 3.5-7 Hz on voiced runs >1 s (cents): n={len(vibs)} median {np.median(vibs):.1f} p90 {np.percentile(vibs,90):.1f} max {np.max(vibs):.1f}")
# alignment to the EG 99 first stanza (note-level), all transpositions
ref = []
MEL = sys.argv[3] if len(sys.argv) > 3 else "CHRIST"
WIN = float(sys.argv[4]) if len(sys.argv) > 4 else 34.0
for ph in getattr(cs, MEL):
    for m, b, _ in ph:
        ref += [m] * int(round(b * 4))
ref = np.array(ref, float)
q = semi[: int(WIN * fr)].copy()
idx = np.arange(q.size); ok = ~np.isnan(q)
q = np.interp(idx, idx[ok], q[ok])
q = signal.medfilt(q, 15)
best = None
for tr in range(-30, 31):
    C = np.abs(q[None, :] - (ref[:, None] + tr))
    D, wp = librosa.sequence.dtw(C=C, subseq=True)
    cost = D[-1, :].min() / ref.size
    if best is None or cost < best[0]:
        best = (cost, tr)
print(f"alignment to the %s melody (first %.0f s):" % (MEL, WIN) + f" best transposition {best[1]:+d} semitones, mean abs deviation {best[0]*100:.0f} cents per reference step")
# interval-only check (key independent): fraction of reference steps within 1 semitone after best transposition
sr1 = 44100
x, _ = librosa.load(sys.argv[2], sr=sr1, mono=True)
act = x[: int(dur * sr1)]
cent = librosa.feature.spectral_centroid(y=act, sr=sr1, n_fft=4096)[0]
w = int(0.4 * sr1)
lv = np.array([20 * np.log10(np.sqrt((act[i:i + w] ** 2).mean()) + 1e-9) for i in range(0, act.size - w, w // 2)])
lv = lv[lv > lv.max() - 30]
print(f"spectral centroid median {np.median(cent):.0f} Hz; short-term level range p95-p5 {np.percentile(lv,95)-np.percentile(lv,5):.1f} dB; "
      f"crest {20*np.log10(np.abs(act).max()/np.sqrt((act**2).mean())):.1f} dB")
fl = int(0.02 * sr1); r = np.sqrt(np.convolve(act ** 2, np.ones(fl) / fl, "same"))
lowfrac = (20 * np.log10(r + 1e-9) < np.median(20 * np.log10(r[r > 1e-5])) - 20)[: int(60 * sr1)].mean()
print(f"fraction of first 60 s more than 20 dB below the median level (gaps/breaths): {lowfrac*100:.1f}%")
