#!/usr/bin/env python3
"""Build SFX batch 2 from Logic Pro / GarageBand-library recorded samples (read-only).
Run with a python that has numpy+scipy and ffmpeg on PATH:
  python sfx_batch2_build.py OUT_DIR   (OUT_DIR = art/source/sfx_batch2; writes clips/*.wav and manifest.json)
Nothing is synthesised except the short exponentially decaying noise impulse response used as a room (convolution reverb).
Source files are copied to /tmp/logic_sfx/src (never modified)."""
import json, os, re, shutil, subprocess, sys, wave
from fractions import Fraction
import numpy as np
from scipy.signal import butter, sosfilt, resample_poly, fftconvolve

SR = 24000
L = "/Library/Application Support/Logic/"
G = "/Library/Application Support/GarageBand/Instrument Library/Sampler/Sampler Files/"
SRC = "/tmp/logic_sfx/src"
os.makedirs(SRC, exist_ok=True)
_cache = {}

def raw(path):
    if path in _cache: return _cache[path]
    dst = os.path.join(SRC, re.sub(r"[^A-Za-z0-9._#-]+", "_", path.replace("/Library/Application Support/", "")))
    if not os.path.exists(dst): shutil.copy(path, dst)
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", dst, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                     capture_output=True, check=True).stdout, dtype=np.float32).astype(np.float64)
    _cache[path] = x
    return x

def pitch(x, semis):
    if abs(semis) < 1e-6: return x
    f = Fraction(2 ** (-semis / 12)).limit_denominator(400)   # resample = tape-style pitch shift (changes length)
    return resample_poly(x, f.numerator, f.denominator)

NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
def midi(name):
    m = re.match(r"([A-G])(#?)(-?\d)$", name); return 12 * (int(m.group(3)) + 1) + NOTE[m.group(1)] + (1 if m.group(2) else 0)
def bank(folder):
    d = {}
    for f in os.listdir(folder):
        m = re.search(r"_([A-G]#?-?\d)\.wav$", f)
        if m: d[midi(m.group(1))] = os.path.join(folder, f)
    return d
B = {
 "horn_stac": bank(G + "French Horns/French Horns_stac_mf1"), "horn_sus": bank(G + "French Horns/French Horns_nA_sus_mf"),
 "solo_sus": bank(G + "Horn Solo/French Horn-L_oV_nA_sus_mf"),
 "tbn_stac": bank(G + "Trombones/Trombones_stac_mf1"), "tbn_sus": bank(G + "Trombones/Trombones_nA_sus_mf"),
 "tuba": bank(G + "Tuba Solo/Tuba-L_nA_sus_mf"), "timp": bank(G + "Timpani/Timp_HA_ES_ff1"),
 "tbell": bank(G + "Tubular Bells/Tubular Bells_led_mf"),
}

class Mix:
    def __init__(self, length):
        self.y = np.zeros(int(length * SR)); self.src = []
    def add(self, path, t, dur, semis=0.0, gain=1.0, fi=0.01, fo=0.15, skip=0.0):
        x = pitch(raw(path), semis)[int(skip * SR):]
        n = min(len(x), int(dur * SR)); x = x[:n].copy()
        a, b = min(int(fi * SR), n), min(int(fo * SR), n)
        if a: x[:a] *= np.linspace(0, 1, a) ** 1.5
        if b: x[n - b:] *= np.linspace(1, 0, b) ** 1.5
        i = int(t * SR); e = min(len(self.y), i + n); self.y[i:e] += gain * x[:e - i]
        if path not in self.src: self.src.append(path)
    def pn(self, bank_name, target, t, dur, gain=1.0, semis_extra=0.0, **kw):  # play a pitched note from a sample bank
        k = min(B[bank_name], key=lambda m: abs(m - target)); self.add(B[bank_name][k], t, dur, target - k + semis_extra, gain, **kw)

def reverb(y, rt60, wet, seed):
    rng = np.random.default_rng(seed); n = int(rt60 * 1.1 * SR); t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-6.91 * t / rt60)
    ir = sosfilt(butter(2, 4500, "lp", fs=SR, output="sos"), ir); ir /= np.sqrt((ir ** 2).sum())
    w = fftconvolve(y, ir)[:len(y)]
    return (1 - wet) * y + wet * w * np.sqrt((y ** 2).sum() / ((w ** 2).sum() + 1e-12))

def finish(y, rt60, wet, seed, peak_db, rms_db=None, tail=0.0, fo=0.05):
    y = np.concatenate([y, np.zeros(int(tail * SR))])
    y = reverb(y, rt60, wet, seed)
    y = sosfilt(butter(2, 60, "hp", fs=SR, output="sos"), y)
    y = sosfilt(butter(4, 6500, "lp", fs=SR, output="sos"), y)
    # trim trailing silence, then fade
    env = np.abs(y); last = np.where(env > env.max() * 0.003)[0][-1]; y = y[:min(len(y), last + int(0.05 * SR))]
    a, b = int(0.008 * SR), int(fo * SR); y[:a] *= np.linspace(0, 1, a); y[-b:] *= np.linspace(1, 0, b)
    pk = 10 ** (peak_db / 20)
    if rms_db is not None:
        g = 10 ** (rms_db / 20) / np.sqrt((y ** 2).mean()); y = y * min(g, pk / np.abs(y).max())
    else: y = y * pk / np.abs(y).max()
    return y

def hi6k(y):
    h = sosfilt(butter(4, 6000, "hp", fs=SR, output="sos"), y); return 100 * (h ** 2).sum() / (y ** 2).sum()

def wavout(p, y):
    with wave.open(p, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())

# Helpers for source paths
ALCH = L + "Alchemy Samples/"
GONG1 = ALCH + "Drums/Single Samples/Gong 1.aif"
DRUM6 = ALCH + "Sound Effects/Impacts/Deep Drum 6.wav"
CBELL2 = ALCH + "Sound Effects/Instruments/Cinematic Bell 02.wav"
AHORN2 = ALCH + "Brass/Real Brass/French Horn/French Horn C2.wav"
KAL = lambda n: ALCH + f"Mallets/Wooden Mallets/Kalimba/Kalimba {n}.wav"
BELL1 = lambda n: ALCH + f"Mallets/Metal Mallets/Bell1/Bell 1 {n}.wav"
MALLET_C2 = ALCH + "Mallets/Metal Mallets/Mallet/Mallet C2.wav"
METHIT = ALCH + "Mallets/Metal Mallets/Metallic Hit/Metallic Hit C3.wav"
CHEAP = lambda n: ALCH + f"Mallets/Metal Mallets/Cheap Bell/Cheap Bell {n}.wav"
STICKS = ALCH + "Sound Effects/Foley/Small Wood Sticks.wav"

def stick_hit():  # loudest single transient in the foley file, with a little pre-roll, used via skip
    x = raw(STICKS); e = np.abs(x); i = int(e.argmax()); return max(0.0, i / SR - 0.01)

OPTS = []
def opt(cue, oid, label, desc, length, post, build):
    m = Mix(length); build(m); y = finish(m.y, **post)
    OPTS.append(dict(cue=cue, id=oid, label=label, desc=desc, y=y, src=m.src))

# ---------------------------------------------------------------- victory
def v1(m):
    for t, n in ((0.0, 48), (0.30, 55)): m.pn("horn_stac", n, t, 0.5, 0.8)
    m.pn("horn_stac", 60, 0.60, 0.6, 0.8)
    for n in (48, 55, 60): m.pn("horn_sus", n, 0.60, 2.6, 0.55, fi=0.08, fo=1.0)
    m.pn("timp", 39, 0.60, 2.6, 1.1, fo=1.4); m.pn("timp", 39, 0.0, 0.5, 0.35, fo=0.3)
    m.pn("tbell", 60, 0.62, 2.4, 0.35, fo=1.3)
def v2(m):
    for n in (48, 55): m.pn("tbn_stac", n, 0.0, 0.4, 0.85)
    for n in (48, 52, 55, 60): m.pn("tbn_sus", n, 0.45, 2.6, 0.5, fi=0.07, fo=1.0)
    for n in (48, 52, 55, 60): m.pn("tbn_stac", n, 0.45, 0.5, 0.5)
    m.pn("tuba", 36, 0.45, 2.4, 0.5, fi=0.1, fo=1.0); m.pn("timp", 39, 0.45, 2.6, 1.1, fo=1.4); m.pn("tbell", 64, 0.47, 2.4, 0.3, fo=1.3)
def v3(m):
    for t, n, d in ((0.0, 43, 0.38), (0.34, 48, 0.38), (0.68, 52, 0.38)): m.pn("solo_sus", n, t, d, 1.0, fi=0.05, fo=0.1)
    m.pn("solo_sus", 55, 1.02, 2.3, 1.0, fi=0.06, fo=1.0); m.add(AHORN2, 1.02, 2.3, 7, 0.4, fi=0.1, fo=1.0, skip=0.5)
    m.pn("timp", 40, 1.02, 2.4, 1.0, fo=1.2); m.add(BELL1("C5"), 1.04, 2.0, 0, 0.9, fo=1.2)
def v4(m):
    for t, n in ((0.0, 60), (0.24, 64), (0.48, 67)): m.pn("tbell", n, t, 2.8 - t, 0.5, fo=1.4)
    m.pn("solo_sus", 48, 0.4, 2.6, 0.5, fi=0.5, fo=1.0); m.pn("timp", 43, 0.70, 2.4, 0.9, fo=1.3); m.pn("tuba", 36, 0.7, 2.2, 0.35, fi=0.1, fo=1.0)
for oid, lab, d, f, ln in (("victory_horns", "Horn fanfare", "French horns rising C-G-C into a held chord, timpani and tubular bell on the last chord", v1, 3.4),
        ("victory_trombones", "Trombone chord", "two trombone stabs then a held C major chord with tuba, timpani and a soft bell", v2, 3.4),
        ("victory_solo", "Solo horn call", "solo horn call up a major arpeggio, held top note, timpani and a small bell", v3, 3.6),
        ("victory_bells", "Bells and timpani", "tubular bell arpeggio over a soft horn swell and one timpani stroke (gentler)", v4, 3.4)):
    opt("victory", oid, lab, d, ln, dict(rt60=0.8, wet=0.25, seed=11, peak_db=-3, rms_db=-19, tail=0.3, fo=0.4), f)

# ---------------------------------------------------------------- defeat
def d1(m):
    m.add(GONG1, 0.0, 3.4, -5, 1.0, fi=0.01, fo=1.8); m.pn("timp", 39, 0.0, 3.0, 1.0, semis_extra=-1, fo=1.6)
def d2(m):
    for t, g in ((0.0, 1.0), (1.35, 0.6)): m.pn("tbell", 54, t, 2.4 - 0.5 * t, g, semis_extra=-12, fo=1.0)
    m.pn("tuba", 28, 0.0, 3.0, 0.35, fi=0.4, fo=1.4); m.pn("timp", 39, 0.0, 3.0, 0.7, semis_extra=-2, fo=1.4)
def d3(m):
    m.pn("tbn_sus", 44, 0.0, 1.3, 1.0, fi=0.2, fo=0.3); m.pn("tbn_sus", 42, 1.1, 2.4, 1.0, fi=0.15, fo=1.0)
    m.pn("tuba", 28, 0.0, 3.4, 0.4, fi=0.4, fo=1.4); m.pn("timp", 39, 1.1, 2.4, 0.8, semis_extra=-2, fo=1.2); m.add(GONG1, 1.1, 2.4, -7, 0.35, fo=1.4)
def d4(m):
    m.add(DRUM6, 0.0, 3.2, -2, 1.0, fi=0.05, fo=1.2, skip=1.3); m.add(CBELL2, 0.0, 3.2, -7, 0.5, fo=1.5)
    m.pn("solo_sus", 36, 0.3, 2.8, 0.45, fi=0.8, fo=1.2)
for oid, lab, d, f in (("defeat_gong", "Gong and low drum", "gong dropped five semitones with a low timpani stroke", d1),
        ("defeat_toll", "Low bell toll", "tubular bell an octave down, tolled twice, tuba swell and timpani underneath", d2),
        ("defeat_trombones", "Falling trombones", "two long trombones falling a whole tone over tuba, timpani and a deep gong", d3),
        ("defeat_drum", "Deep drum and bell", "slow deep drum hit with a low cinematic bell and a horn pad", d4)):
    opt("defeat", oid, lab, d, 3.6, dict(rt60=1.0, wet=0.3, seed=21, peak_db=-3, rms_db=-21, tail=0.2, fo=0.5), f)

# ---------------------------------------------------------------- war horn
def h1(m):
    m.pn("tbn_sus", 40, 0.0, 2.0, 1.0, fi=0.18, fo=0.6); m.pn("solo_sus", 52, 0.05, 1.9, 0.35, fi=0.2, fo=0.6)
def h2(m):
    for t, d in ((0.0, 0.85), (1.0, 1.1)): m.pn("tbn_sus", 41, t, d, 1.0, fi=0.1, fo=0.3); m.pn("tuba", 29, t, d, 0.35, fi=0.1, fo=0.3)
def h3(m):
    m.pn("solo_sus", 36, 0.0, 2.2, 1.0, fi=0.3, fo=0.7); m.pn("tuba", 36, 0.0, 2.2, 0.7, fi=0.25, fo=0.7); m.add(AHORN2, 0.0, 2.2, 0, 0.4, fi=0.3, fo=0.7, skip=0.3)
def h4(m):
    for t, d in ((0.0, 0.85), (1.0, 1.1)): m.pn("tbn_sus", 40, t, d, 1.0, fi=0.1, fo=0.3); m.pn("timp", 39, t, 1.4, 0.9, fo=0.8)
for oid, lab, d, f, ln in (("horn_single", "One trombone blast", "single slow-swelling trombone note with a soft horn an octave up", h1, 2.3),
        ("horn_double", "Two horn blasts", "two trombone blasts with tuba under them", h2, 2.4),
        ("horn_tuba", "Deep horn and tuba", "one long low horn note, tuba and a second horn recording underneath", h3, 2.4),
        ("horn_drum", "Two blasts with low drum", "two trombone blasts, each hit with a low timpani stroke", h4, 2.4)):
    opt("horn", oid, lab, d, ln, dict(rt60=0.7, wet=0.22, seed=31, peak_db=-3, rms_db=-17, tail=0.2, fo=0.3), f)

# ---------------------------------------------------------------- building / unit finished (quiet)
def n1(m): m.add(KAL("D2"), 0, 0.4, -2, 1.0, fi=0.006, fo=0.25); m.add(KAL("D3"), 0, 0.2, -2, 0.25, fi=0.006, fo=0.12)
def n2(m): m.add(MALLET_C2, 0, 0.4, 0, 1.0, fi=0.008, fo=0.3)
def n3(m): m.add(CHEAP("13 C3"), 0, 0.55, -5, 1.0, fi=0.008, fo=0.35); m.add(BELL1("C4"), 0, 0.4, -12, 0.35, fi=0.008, fo=0.3)
def n4(m): s = stick_hit(); m.add(STICKS, 0, 0.25, -3, 1.0, fi=0.006, fo=0.12, skip=s); m.add(KAL("D2"), 0, 0.4, -4, 0.5, fi=0.006, fo=0.25)
for oid, lab, d, f in (("done_kalimba", "Soft wooden tock", "low kalimba (wooden mallet) tock with a faint upper layer", n1),
        ("done_mallet", "Soft metal mallet", "single low metal-mallet note, short", n2),
        ("done_bell", "Small low bell", "small low bell with a quiet bell layer an octave down", n3),
        ("done_sticks", "Wooden stick tock", "a wooden stick tap pitched down over a low kalimba", n4)):
    opt("done", oid, lab, d, 0.7, dict(rt60=0.3, wet=0.15, seed=41, peak_db=-9, tail=0.0, fo=0.06), f)

# ---------------------------------------------------------------- coin (quiet)
def c1(m): m.add(METHIT, 0, 0.4, 5, 1.0, fi=0.004, fo=0.2)
def c2(m): m.add(BELL1("C5"), 0, 0.5, 0, 1.0, fi=0.004, fo=0.3); m.add(METHIT, 0, 0.1, 7, 0.4, fi=0.003, fo=0.06)
def c3(m): m.add(METHIT, 0, 0.3, 7, 0.8, fi=0.004, fo=0.15); m.add(METHIT, 0.075, 0.35, 10, 1.0, fi=0.004, fo=0.2)
def c4(m): m.add(CHEAP("16 A3"), 0, 0.45, 4, 1.0, fi=0.004, fo=0.3); m.add(METHIT, 0, 0.1, 12, 0.35, fi=0.003, fo=0.06)
for oid, lab, d, f in (("coin_tick", "Soft metal tick", "short metallic hit raised a fifth", c1),
        ("coin_ting", "Small bell ting", "small bell with a tiny metal tick", c2),
        ("coin_double", "Double tick", "two soft metal ticks, a short step up", c3),
        ("coin_cheap", "Dull bell coin", "dull bell note with a high metal tick", c4)):
    opt("coin", oid, lab, d, 0.7, dict(rt60=0.25, wet=0.12, seed=51, peak_db=-7, tail=0.0, fo=0.06), f)

CUES = [("victory", "Victory sting"), ("defeat", "Defeat toll"), ("horn", "War horn (incoming attack)"),
        ("done", "Building or unit finished"), ("coin", "Coin")]
if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out + "/clips", exist_ok=True); man = []
    print(f"{'id':20s} dur  peakdB rmsdB hi6k%")
    for c, title in CUES:
        co = dict(cue=c, title=title, options=[])
        for o in [o for o in OPTS if o["cue"] == c]:
            y = o["y"]; wavout(f"{out}/clips/{o['id']}.wav", y)
            pk = 20 * np.log10(np.abs(y).max()); rms = 20 * np.log10(np.sqrt((y ** 2).mean())); hi = hi6k(y)
            print(f"{o['id']:20s} {len(y)/SR:4.2f} {pk:6.1f} {rms:6.1f} {hi:5.2f}")
            co["options"].append(dict(id=o["id"], label=o["label"], desc=o["desc"], dur=round(len(y) / SR, 2), hi6k_pct=round(hi, 2),
                                      peak_db=round(pk, 1), rms_db=round(rms, 1), sources=[p for p in o["src"]]))
        man.append(co)
    json.dump(man, open(out + "/manifest.json", "w"), indent=1)
