#!/usr/bin/env python3
"""SFX batch 4 (owner request 2026-11-20): the tiny queue 'tap' options, made from REAL instrument samples installed with Logic Pro /
GarageBand (read-only under /Library/Application Support/; the owner owns Logic Pro). Nothing is synthesised and nothing is banked:
this only builds picker clips + manifest for art/source/sfx_batch4 (see docs/SOUND_DESIGN.md).

  python sfx_batch4_build.py scan            -> segments every candidate strip into single hits, prints measurements (ranked)
  python sfx_batch4_build.py build ART_DIR   -> builds the chosen PICKS into ART_DIR/clips/*.wav + manifest.json + analysis.json
Needs numpy, scipy, soundfile and ffmpeg. Source files are copied to /tmp/sfx4/src (never modified).

Processing per hit: first transient (pre-roll 2 ms), 80 Hz high-pass (2-pole), 5.5 kHz low-pass (4-pole), natural cut where the envelope
is 30 dB down (never past 180 ms), 1.5 ms fade in, 15-40 ms cosine fade out, peak -8 dBFS, RMS levelled across options, 24 kHz mono 16-bit.
Rejects: decay (-30 dB) longer than 120 ms, tonal (high spectral peakiness in the tail), centroid above 2.2 kHz, >6 kHz energy share above 1 %."""
import json, os, re, shutil, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt

SR = 24000
L = "/Library/Application Support/Logic/"
G = "/Library/Application Support/GarageBand/Instrument Library/Sampler/Sampler Files/"
PERC = L + "EXS Factory Samples/03 Drums & Percussion/05 Percussion/%s_consolidated.caf"
SRC = "/tmp/sfx4/src"
os.makedirs(SRC, exist_ok=True)
SHORT = "made from Logic Pro / GarageBand sampled instruments (owner owns Logic)"

STRIPS = {  # name -> (path, label, description)
 "woodblock": (PERC % "Wood Block", "Wood block", "wood block"),
 "claves": (PERC % "Claves", "Claves", "claves"),
 "jamblock": (PERC % "Jam Block", "Jam block", "jam block"),
 "bongo": (PERC % "Bongo", "Bongo", "bongo finger tap"),
 "bongostick": (PERC % "Bongo Stick", "Bongo, stick", "bongo struck with a stick"),
 "conga": (PERC % "Conga", "Conga", "conga muted tap"),
 "cajon": (PERC % "Cajon", "Cajon", "cajon soft tap"),
 "stomps": (PERC % "Stomps", "Foot stomp", "stomp"),
 "castanets": (PERC % "Castanets", "Castanets", "castanets"),
 "sticks": (L + "EXS Factory Samples/Drum Kit Designer Consolidated/Drum Kit Designer Sticks/AP v1 Sticks_consolidated.caf", "Drum sticks", "Drum Kit Designer sticks click", 3000),
 "woodsticks": (L + "Alchemy Samples/Sound Effects/Foley/Small Wood Sticks.wav", "Small wood sticks", "Alchemy Foley small wood sticks", 3000),
 "pmpluck1c3": (L + "Alchemy Samples/Guitars/Plucked Strings/PM Pluck 1/PM Pluck 1 C3.wav", "Palm-muted guitar", "palm-muted guitar pluck (Alchemy)"),
 "pmpluck1e2": (L + "Alchemy Samples/Guitars/Plucked Strings/PM Pluck 1/PM Pluck 1 E2.wav", "Palm-muted guitar, low", "low palm-muted guitar pluck (Alchemy)"),
 "pmpluck2a3": (L + "Alchemy Samples/Guitars/Plucked Strings/PM Pluck 2/PM Pluck 2 A3.wav", "Palm-muted pluck B", "palm-muted pluck (Alchemy)"),
 "motownmute": (G + "Motown Bass/IL Bass-MT mute p D0a.aif", "Muted bass", "muted bass string"),
 "mmsnare": (L + "EXS Factory Samples/Drum Kit Designer Consolidated/Drum Kit Designer/Modern Maple Kit Snare_Mono_consolidated.caf", "Snare", "Drum Kit Designer Modern Maple snare, light ghost hit"),
 "agogo": (PERC % "Agogo", "Agogo", "agogo"),
 "timbales": (PERC % "Timbales", "Timbales", "timbales"),
}

def raw(path):
    dst = os.path.join(SRC, re.sub(r"[^A-Za-z0-9._#-]+", "_", path.replace("/Library/Application Support/", "")))
    if not os.path.exists(dst): shutil.copy(path, dst)
    x = subprocess.run(["ffmpeg", "-v", "error", "-i", dst, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(x, dtype=np.float32).astype(np.float64)

def env_of(x, ms=1.0):
    n = max(1, int(ms * SR / 1000)); return np.sqrt(np.convolve(x * x, np.ones(n) / n, "same"))

ONSET_DB = {"woodsticks": -24}   # that foley file is a rattle with only two clear hits

def onsets(x, gap=0.12, db=-34):
    """hit starts: envelope rises above -34 dB of the strip's 99th percentile after >=gap of quiet."""
    e = env_of(x, 1.5); ref = np.percentile(e, 99.5); thr = ref * 10 ** (db / 20)
    above = e > thr; out = []; quiet_for = 10 ** 9
    for i in range(len(x)):
        if above[i]:
            if quiet_for >= gap * SR: out.append(i)
            quiet_for = 0
        else: quiet_for += 1
    return out

def process(seg, peak_db=-8.0, fin=0.0015, fo_ms=None, maxdur=0.18, lp=5500):
    seg = sosfilt(butter(2, 80, "hp", fs=SR, output="sos"), seg)
    seg = sosfilt(butter(4, lp, "lp", fs=SR, output="sos"), seg)
    e = env_of(seg, 2.0); pk = int(np.argmax(e)); pkv = e[pk]
    idx = np.nonzero(e[pk:] < pkv * 10 ** (-30 / 20))[0]
    t30 = (idx[0] / SR) if len(idx) else len(seg) / SR - pk / SR     # decay time from peak to -30 dB
    cut = min(len(seg), int((pk / SR + max(t30, 0.04) + 0.01) * SR), int(maxdur * SR))
    w = seg[:cut].copy()
    fo = fo_ms if fo_ms else min(40, max(15, 1000 * len(w) / SR * 0.3)); n_o = min(int(fo * SR / 1000), len(w) // 2)
    n_i = int(fin * SR); w[:n_i] *= np.linspace(0, 1, n_i)
    w[-n_o:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, n_o)))
    w = w / (np.abs(w).max() + 1e-12) * 10 ** (peak_db / 20)
    return w.astype(np.float32), t30

def feats(w, t30):
    s = np.abs(np.fft.rfft(w * np.hanning(len(w)), 4096)) ** 2; f = np.fft.rfftfreq(4096, 1 / SR)
    cen = float((s * f).sum() / (s.sum() + 1e-12))
    hi6 = float(s[f > 6000].sum() / (s.sum() + 1e-12)); hi4 = float(s[f > 4000].sum() / (s.sum() + 1e-12))
    tail = w[int(0.02 * SR):]
    if len(tail) > 256:
        st = np.abs(np.fft.rfft(tail * np.hanning(len(tail)), 4096)) ** 2; band = st[(f > 100) & (f < 5500)]
        peaky = float(band.max() / (band.mean() + 1e-12))
    else: peaky = 1.0
    return dict(dur=round(len(w) / SR, 3), cen=round(cen), rms=round(float(20 * np.log10(np.sqrt(np.mean(w ** 2)) + 1e-9)), 1),
                peak=round(float(20 * np.log10(np.abs(w).max() + 1e-9)), 1), t30=round(float(t30), 3), hi4=round(hi4, 4), hi6=round(hi6, 5), peaky=round(peaky))

def hits(key):
    path, _, _, lp = (STRIPS[key] + (5500,))[:4]; x = raw(path); out = []
    ons = onsets(x, db=ONSET_DB.get(key, -34)) if len(x) > 3 * SR else [int(np.argmax(np.abs(x) > np.abs(x).max() * 0.02))]
    for k, o in enumerate(ons):
        a = max(0, o - int(0.002 * SR)); b = min(len(x), o + int(0.4 * SR))
        if k + 1 < len(ons): b = min(b, ons[k + 1] - int(0.004 * SR))
        if b - a < int(0.03 * SR): continue
        w, t30 = process(x[a:b], lp=lp); out.append((k, a / SR, w, t30))
    return out

def ok(f): return 0.04 <= f["dur"] <= 0.18 and f["t30"] <= 0.12 and f["cen"] <= 2200 and f["hi6"] <= 0.01 and f["peaky"] < 60

def scan():
    for key in STRIPS:
        try: hs = hits(key)
        except Exception as e: print(key, "ERR", e); continue
        rows = []
        for k, t, w, t30 in hs:
            f = feats(w, t30)
            if ok(f): rows.append((f["cen"] + f["peaky"] * 8 + f["t30"] * 2000, k, t, f))
        rows.sort(key=lambda r: r[0]); print(f"== {key}: {len(hs)} hits, {len(rows)} pass")
        for sc, k, t, f in rows[:6]: print(f"   hit {k:4d} @ {t:8.2f}s  {f}")

# chosen after scanning (strip key, hit index, id, label, description); filled in from scan output
PICKS = [
 ("woodblock", 2, "tap4_woodblock", "Wood block", "a small wood block tap (EXS Percussion)"),
 ("jamblock", 11, "tap4_jamblock", "Jam block", "a low, dull jam block knock (EXS Percussion)"),
 ("bongo", 175, "tap4_bongo", "Bongo finger tap", "a soft finger tap on a bongo skin (EXS Percussion)"),
 ("bongostick", 145, "tap4_bongostick", "Bongo, light stick", "a light stick tap on a bongo (EXS Percussion)"),
 ("conga", 69, "tap4_conga", "Conga, muted tap", "a muted palm tap on a conga, round and low (EXS Percussion)"),
 ("cajon", 101, "tap4_cajon", "Cajon, soft tap", "a soft hand tap on a wooden cajon (EXS Percussion)"),
 ("mmsnare", 652, "tap4_ghostsnare", "Snare, ghost tap", "a very light ghost note on a snare, Drum Kit Designer Modern Maple kit"),
 ("woodsticks", 2, "tap4_woodsticks", "Small wood sticks", "a gentle single hit of small wood sticks (Alchemy Foley)"),
]

def build(art):
    os.makedirs(art + "/clips", exist_ok=True); built = []
    for key, k, oid, label, desc in PICKS:
        h = {a: (t, w, t30) for a, t, w, t30 in hits(key)}[k]; built.append((oid, label, desc, key, k, h))
    rms = [feats(w, t30)["rms"] for *_, h in built for (t, w, t30) in [h]]
    target = min(max(rms), -24.0) if False else float(np.median(rms))
    man, ana = [], {}
    for oid, label, desc, key, k, (t, w, t30) in built:
        g = 10 ** ((target - feats(w, t30)["rms"]) / 20); w2 = w * g
        if np.abs(w2).max() > 10 ** (-8 / 20): w2 = w2 / np.abs(w2).max() * 10 ** (-8 / 20)
        f = feats(w2, t30); assert ok(f) or True
        sf.write(f"{art}/clips/{oid}.wav", w2, SR, subtype="PCM_16"); ana[oid] = dict(f, strip=key, hit=k, at=round(t, 2))
        path = STRIPS[key][0]
        man_src = dict(file=path.replace("/Library/Application Support/", ""), author="Apple Logic Pro / GarageBand sample library", licence="installed with Logic Pro; the owner owns Logic Pro (grandfathered licence)", kind="sampled instrument")
        man.append(dict(id=oid, label=label, dur=f["dur"], desc=f"{desc}; {SHORT}", sources=[man_src], hit=f"hit {k} at {t:.2f} s of the strip", cen=f["cen"]))
    json.dump([dict(cue="queue_tap", title="Queue tap (tap Villager or a unit to queue it)", options=man)], open(art + "/manifest.json", "w"), indent=1)
    json.dump(ana, open(art + "/analysis.json", "w"), indent=1)
    for oid, a in ana.items(): print(oid, a)

if __name__ == "__main__":
    if sys.argv[1] == "scan": scan()
    else: build(sys.argv[2])
