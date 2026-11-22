#!/usr/bin/env python3
"""Measured checks for a rendered chant (needs librosa): pitch vs the planned melody, vibrato depth, legato,
timing statistics, spectral centroid, dynamic range.   python3 chant_check.py OUTDIR clip_name"""
import json
import sys
from pathlib import Path

import librosa
import numpy as np
from scipy import signal
from scipy.io import wavfile

out, name = Path(sys.argv[1]), sys.argv[2]
plan = json.loads((out / f"{name}_plan.json").read_text())
sr, dry = wavfile.read(out / f"{name}_dry.wav")
y = dry.astype(np.float32).mean(axis=1)
y = librosa.resample(y, orig_sr=sr, target_sr=22050); sr = 22050
hop = 256
f0, vf, vp = librosa.pyin(y, fmin=70, fmax=400, sr=sr, frame_length=4096, hop_length=hop, fill_na=np.nan)
t = np.arange(f0.size) * hop / sr
errs, vibs, rows = [], [], []
for n in plan["notes"]:
    a, b = n["t0"] + 0.25 * (n["t1"] - n["t0"]) + 0.1, n["t1"] - 0.25 * (n["t1"] - n["t0"])
    if b - a < 0.08:
        continue
    m = (t > a) & (t < b) & ~np.isnan(f0)
    if m.sum() < 4:
        continue
    cents = 1200 * np.log2(f0[m] / (440 * 2 ** ((n["midi"] - 69) / 12)))
    errs.append(np.median(cents))
    if (n["t1"] - n["t0"]) > 1.2 and m.sum() > 40:   # vibrato band 3.5-7 Hz on long notes
        fr = sr / hop
        c = cents - np.mean(cents)
        sos = signal.butter(2, [3.5, 7.0], "band", fs=fr, output="sos")
        vibs.append(np.sqrt(2) * np.std(signal.sosfiltfilt(sos, c)))
errs = np.array(errs)
print(f"[{name}] notes tracked {len(errs)}/{len(plan['notes'])}")
print(f"  pitch error vs melody (median per note, cents): mean {errs.mean():+.1f}  mean|.| {np.abs(errs).mean():.1f}  "
      f"p90|.| {np.percentile(np.abs(errs), 90):.1f}  max|.| {np.abs(errs).max():.1f}   within 20c: {(np.abs(errs) <= 20).mean()*100:.0f}%")
print(f"  vibrato amplitude 3.5-7 Hz on notes >1.2 s (cents): " + (f"median {np.median(vibs):.1f} max {np.max(vibs):.1f}" if vibs else "n/a"))
durs = np.array([n["t1"] - n["t0"] for n in plan["notes"]])
fin = np.array([n["final"] for n in plan["notes"]])
print(f"  syllable/note lengths s: short(<0.7) mean {durs[(durs<0.7)].mean():.2f}, accented mean {durs[(durs>=0.7)&~fin].mean():.2f}, "
      f"final mean {durs[fin].mean():.2f} (n={fin.sum()});  phrase lengths {[round(b-a,1) for a,b in plan['phrases']]}")
# legato: 20 ms RMS inside phrases
sr0, d0 = wavfile.read(out / f"{name}_dry.wav"); m0 = d0.astype(np.float32).mean(axis=1)
fl = int(0.02 * sr0); r = np.sqrt(np.convolve(m0 ** 2, np.ones(fl) / fl, "same"))
worst = []
for a, b in plan["phrases"]:
    seg = r[int((a + 0.2) * sr0):int((b - 0.3) * sr0)]
    worst.append(20 * np.log10(seg.min() / np.median(seg)))
print(f"  legato: deepest dip inside each phrase re median level (dB): {[round(w,1) for w in worst]}  (silence gaps would be < -20)")
sr1, fx = wavfile.read(out / f"{name}_loop.wav"); fm = fx.astype(np.float32).mean(axis=1) / 32768
act = fm[: int((plan["chant_end"]) * sr1)]
cent = librosa.feature.spectral_centroid(y=act, sr=sr1, n_fft=4096)[0]
st = 0.4; w = int(st * sr1)
lv = np.array([20 * np.log10(np.sqrt((act[i:i + w] ** 2).mean()) + 1e-9) for i in range(0, act.size - w, w // 2)])
lv = lv[lv > lv.max() - 30]
print(f"  spectral centroid (active part, Hz): median {np.median(cent):.0f}   short-term level range p95-p5: {np.percentile(lv,95)-np.percentile(lv,5):.1f} dB   "
      f"crest (peak/RMS): {20*np.log10(np.abs(act).max()/np.sqrt((act**2).mean())):.1f} dB")
tail = fm[int((plan['chant_end'] + 1.0) * sr1):]
print(f"  rest before loop point: level over last {tail.size/sr1:.1f} s = {20*np.log10(np.sqrt((tail**2).mean())+1e-9):.0f} dBFS (active part {20*np.log10(np.sqrt((act**2).mean())):.0f})")
