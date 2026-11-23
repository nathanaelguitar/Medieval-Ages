#!/usr/bin/env python3
"""Structure of an owner chant recording (needs librosa): energy envelope, silences, phrase boundaries,
section changes, the ending, and loop-able windows (40-90 s) ranked by how well the end meets the start.
   python3 chant_structure.py recording.wav [min_loop=40] [max_loop=90] [json_out]
Runs on the Spark only (see docs/CHANT_AUDIO.md)."""
import json
import sys

import librosa
import numpy as np

path = sys.argv[1]
LMIN = float(sys.argv[2]) if len(sys.argv) > 2 else 40.0
LMAX = float(sys.argv[3]) if len(sys.argv) > 3 else 90.0
sr, hop = 22050, 512
y, _ = librosa.load(path, sr=sr, mono=True)
dur = y.size / sr
fr = sr / hop
rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0]
db = 20 * np.log10(rms + 1e-8)
ref = np.percentile(db, 90)
rel = db - ref
t = np.arange(rms.size) / fr
print(f"duration {dur:.1f} s; level p90 {ref:.1f} dBFS; frames below -20/-30/-40 dB rel: "
      f"{(rel<-20).mean()*100:.1f}% {(rel<-30).mean()*100:.1f}% {(rel<-40).mean()*100:.1f}%")


def runs(mask, minlen):
    out, i = [], 0
    while i < mask.size:
        if mask[i]:
            j = i
            while j < mask.size and mask[j]:
                j += 1
            if (j - i) / fr >= minlen:
                out.append((i / fr, j / fr))
            i = j
        else:
            i += 1
    return out


for thr in (-20, -30, -40):
    s = runs(rel < thr, 1.2)
    print(f"silences >= 1.2 s below {thr} dB rel p90: " + (", ".join(f"{a:.1f}-{b:.1f}" for a, b in s) or "none"))
# dips: smoothed envelope local minima, depth >= 6 dB under the 3 s neighbourhood max, >= 0.25 s long
k = int(0.3 * fr)
sm = np.convolve(rel, np.ones(k) / k, "same")
dips = []
i = k
while i < sm.size - k:
    w = sm[max(0, i - int(2 * fr)): i + int(2 * fr)]
    if sm[i] == w.min() and w.max() - sm[i] >= 6:
        dips.append((i / fr, float(sm[i]), float(w.max() - sm[i])))
        i += int(1.0 * fr)
    else:
        i += 1
print("phrase dips (t s, level dB rel p90, depth dB):")
print("  " + "; ".join(f"{a:.1f} ({b:.0f}, {c:.0f})" for a, b, c in dips))
# per 10 s section loudness and pitch (median f0)
f0, vf, vp = librosa.pyin(y, fmin=60, fmax=700, sr=sr, frame_length=4096, hop_length=hop, fill_na=np.nan)
print("per 10 s: t, rel level dB (mean), f0 median Hz, voiced %, centroid Hz")
cent = librosa.feature.spectral_centroid(y=y, sr=sr, n_fft=2048, hop_length=hop)[0]
n = min(f0.size, rms.size, cent.size)
for a in range(0, int(dur), 10):
    s, e = int(a * fr), min(n, int((a + 10) * fr))
    seg = f0[s:e]
    print(f"  {a:3d}-{min(a+10,dur):5.1f}: {rel[s:e].mean():6.1f}  "
          f"{np.nanmedian(seg) if np.isfinite(seg).any() else float('nan'):6.0f}  {np.isfinite(seg).mean()*100:3.0f}  {cent[s:e].mean():6.0f}")
# section boundaries: novelty from MFCC self-similarity (checkerboard) on 1 s blocks
mf = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=hop)
blk = int(fr)
nb = mf.shape[1] // blk
M = np.stack([mf[:, i * blk:(i + 1) * blk].mean(1) for i in range(nb)], 1)
M = (M - M.mean(1, keepdims=True)) / (M.std(1, keepdims=True) + 1e-6)
S = M.T @ M / M.shape[0]
L = 8
nov = np.zeros(nb)
for i in range(L, nb - L):
    a, b = S[i - L:i, i - L:i].mean(), S[i:i + L, i:i + L].mean()
    c = S[i - L:i, i:i + L].mean()
    nov[i] = (a + b) / 2 - c
pk = [i for i in range(L, nb - L) if nov[i] == nov[max(0, i - 4):i + 5].max() and nov[i] > 0.6 * np.percentile(nov[L:nb - L], 90)]
print("section changes (timbre/pitch-content novelty) at s: " + ", ".join(f"{p}" for p in pk))
# the ending
e = rel[-int(12 * fr):]
print("last 12 s, rel level dB each 1 s: " + " ".join(f"{e[i*blk:(i+1)*blk].mean():.0f}" for i in range(12) if (i + 1) * blk <= e.size))
last_loud = np.where(rel > -25)[0].max() / fr
print(f"last frame above -25 dB rel: {last_loud:.1f} s; file ends {dur:.1f} s; tail under -40 dB: "
      f"{(dur-np.where(rel>-40)[0].max()/fr):.1f} s")
print(f"final 0.5 s level {rel[-int(0.5*fr):].mean():.1f} dB rel; first 0.5 s {rel[:int(0.5*fr)].mean():.1f} dB rel")
# loop candidates: start and end on dips/quiet frames, similar timbre (mfcc) and level, pitch continuity
chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
cand = []
starts = [0.0] + [d[0] for d in dips]
ends = [d[0] for d in dips] + [dur]
for a in starts:
    for b in ends:
        L_ = b - a
        if L_ < LMIN or L_ > LMAX:
            continue
        ia, ib = int(a * fr), min(int(b * fr), n - 1)
        w = int(1.5 * fr)
        # similarity: chroma+mfcc of 1.5 s after a vs 1.5 s after b-boundary region (what follows the cut vs what follows the start)
        cs = np.corrcoef(chroma[:, ia:ia + w].mean(1), chroma[:, max(0, ib - w):ib].mean(1))[0, 1]
        lv = abs(rel[ia:ia + int(.3 * fr)].mean() - rel[max(0, ib - int(.3 * fr)):ib].mean())
        quiet = -(sm[ia] + sm[min(ib, sm.size - 1)]) / 2   # prefer both on quiet dips
        score = cs - 0.05 * lv + 0.01 * quiet
        cand.append((score, a, b, L_, cs, lv, sm[ia], sm[min(ib, sm.size - 1)]))
cand.sort(reverse=True)
print("loop candidates (score, start s, end s, length, chroma corr, level mismatch dB, start dip dB, end dip dB):")
for c in cand[:8]:
    print("  " + ", ".join(f"{v:.2f}" for v in c))
if len(sys.argv) > 4:
    json.dump(dict(dur=dur, dips=dips, cand=cand[:8], section=pk), open(sys.argv[4], "w"), default=float)
