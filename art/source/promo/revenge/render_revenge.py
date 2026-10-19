#!/usr/bin/env python3
"""Render the revenge short end to end (on the Spark: numpy + ffmpeg).

1. make_edl_revenge.build() gives shots, SFX, VO cue times and the three music sections.
2. The music bed: the sections cut from the score and joined with equal-power crossfades, then ducked
   under every VO line (a smooth gain envelope, deeper where the music is loud), with the VO mixed on
   top -> OUT/work/bed.wav. Subtitles are timed from the VO files themselves (a split line such as
   "Red cloaks. / Three lions..." changes caption at its pause).
3. assemble_v.py (unchanged) cuts picture, overlays, the FastH3 ambience and SFX over that bed; the bed
   level is trimmed until the master is -14 LUFS (+-0.4), as render_b2.py does.
4. Upload copy <= 9.5 MB (2-pass H.264 High, AAC 128k) and a tail report (clicks, last 300 ms level).
   The 1 fps contact sheet is made on the Mac (sheets.py needs its Arial).

Usage: render_revenge.py [--params JSON] [--suffix _v2] [--no-upload]
  params as make_edl_revenge.build(): {"lang": "es"} for the Spanish cut, {"card": "soon"} for the first cut's end
  card (the default is the v2 call to action with medieval-ages.pages.dev), {"vo_off": {...}} to re-place lines.
Outputs: art/out/promo/revenge/medieval_ages_revenge_9x16<suffix>.mp4, upload/…, work/bed.wav, work/edl.json;
         ES: art/out/promo/revenge/es/medieval_ages_revenge_es_9x16<suffix>.mp4, es/upload/, es/work/
         (es/.seg_cache is a symlink to ../.seg_cache: segments are keyed on their content)
"""
import argparse, json, os, re, subprocess, sys
import numpy as np, soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__)); PROMO = os.path.dirname(HERE)
OUTD0 = os.path.normpath(os.path.join(HERE, "../../../out/promo/revenge"))
OUTD, WORK, MASTER, DB_FILE = OUTD0, os.path.join(OUTD0, "work"), os.path.join(OUTD0, "medieval_ages_revenge_9x16.mp4"), os.path.join(HERE, "bed_db.json")

def set_out(lang, suffix):
    global OUTD, WORK, MASTER, DB_FILE
    OUTD = OUTD0 if lang == "en" else os.path.join(OUTD0, lang)
    WORK = os.path.join(OUTD, "work"); os.makedirs(WORK, exist_ok=True); os.makedirs(os.path.join(OUTD, "upload"), exist_ok=True)
    if lang != "en" and not os.path.exists(os.path.join(OUTD, ".seg_cache")):
        os.symlink(os.path.join(OUTD0, ".seg_cache"), os.path.join(OUTD, ".seg_cache"))
    tag = "revenge" if lang == "en" else f"revenge_{lang}"
    MASTER = os.path.join(OUTD, f"medieval_ages_{tag}_9x16{suffix}.mp4")
    DB_FILE = os.path.join(HERE, "bed_db.json" if lang == "en" else f"bed_db_{lang}.json")
SR = 48000
sys.path.insert(0, HERE)
import make_edl_revenge as M

# subtitles per VO line: one PNG, or several, split where the words split (fraction of the line's words)
SUBS = {"l1": (["sub_l1"], []), "l2": (["sub_l2a", "sub_l2b"], [2 / 7]), "l3": (["sub_l3"], []), "l4a": (["sub_l4a"], []),
        "l4b": (["sub_l4b"], []), "l5": (["sub_l5a", "sub_l5b", "sub_l5c"], [4 / 8, 6 / 8]), "l6": (["sub_l6"], []),
        "l7": (["sub_l7a", "sub_l7b"], [2 / 4])}
SUBS_LANG = {"es": dict(SUBS, l5=(["sub_l5a", "sub_l5b", "sub_l5c"], [8 / 14, 11 / 14]))}   # "Veinte inviernos entrené. | Construí. | Esperé.": by syllables (by words, 3/5 landed on the stop inside "con-struí")
VO_DB = -1.0       # VO level in the bed (files are -3 dBFS peak)
MUSIC_REL = -3.0   # music under the VO, before ducking (the score is -16 LUFS, the VO peaks at -4 dBFS)

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print(" ".join(cmd)); print(r.stdout[-2000:], r.stderr[-3000:]); sys.exit(1)
    return r

def P(p): return p if os.path.isabs(p) else os.path.normpath(os.path.join(HERE, p))

def decode(path, t0=0.0, t1=None):
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t0:.4f}", "-i", P(path)]
    if t1 is not None: cmd += ["-t", f"{t1 - t0:.4f}"]
    raw = subprocess.run(cmd + ["-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()

def gaps(w, thr_db=-38, min_ms=20):
    """Internal silences of a VO take, as (start, end) in seconds."""
    m = np.abs(w).max(1) if w.ndim > 1 else np.abs(w); win = int(0.01 * SR)
    env = np.sqrt(np.convolve(m ** 2, np.ones(win) / win, "same")); q = env < env.max() * 10 ** (thr_db / 20)
    out, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]: j += 1
            if i > 0 and j < len(q) and (j - i) / SR * 1000 >= min_ms: out.append((i / SR, j / SR))
            i = j
        else: i += 1
    return out

def split_points(w, fracs):
    """For each expected split (fraction of the words), the centre of the nearest internal silence."""
    d = len(w) / SR; g = gaps(w); out = []
    for f in fracs:
        c = min(g, key=lambda ab: abs((ab[0] + ab[1]) / 2 - f * d)) if g else (f * d, f * d)
        out.append((c[0] + c[1]) / 2)
    return sorted(out)

def build_bed(e, bed_db):
    n = int(round(e["total"] * SR)); bed = np.zeros((n, 2), np.float32)
    # music sections with equal-power crossfades
    for k, s in enumerate(e["music"]):
        x = decode(s["src"], s["t0"], s["t1"]); a = int(round(s["at"] * SR)); x = x[: max(0, n - a)]
        g = np.ones(len(x), np.float32)
        if s["xf"] > 0:
            f = int(s["xf"] * SR); ramp = np.sin(np.linspace(0, np.pi / 2, f)) ; g[:f] = ramp
            bed[a:a + f] *= np.cos(np.linspace(0, np.pi / 2, f))[:, None]     # the outgoing section fades under it
            bed[a + f:] = 0.0                                                  # and stops
        else:
            f = int(0.05 * SR); g[:f] = np.linspace(0, 1, f)
        bed[a:a + len(x)] += x * g[:, None]
    bed *= 10 ** (MUSIC_REL / 20)
    # VO: place every line, collect its span for ducking and its subtitle timing
    vo = np.zeros_like(bed); spans, subs = [], []
    for v in e["vo"]:
        w, sr = sf.read(P(M.VO + v["line"] + ".wav"), dtype="float32")
        if w.ndim == 1: w = np.stack([w, w], 1)
        if sr != SR:
            w = decode(M.VO + v["line"] + ".wav")
        keys, fracs = SUBS[v["line"]]; d = len(w) / SR
        bounds = [0.0] + split_points(w, fracs) + [d]
        if "parts" in v:      # each part of the line (split at its pauses) goes to its own cue
            pieces = [(v["parts"][i], w[int(bounds[i] * SR): int(bounds[i + 1] * SR)]) for i in range(len(keys))]
        else:
            pieces = [(v["at"], w)]
        for at, piece in pieces:
            piece = piece.copy(); k = min(len(piece) // 4, int(0.012 * SR))
            if k: piece[:k] *= np.linspace(0, 1, k)[:, None]; piece[-k:] *= np.linspace(1, 0, k)[:, None]
            a = int(round(at * SR)); piece = piece[: n - a]; vo[a:a + len(piece)] += piece * 10 ** (VO_DB / 20)
            spans.append((at, at + len(piece) / SR))
        for i, key in enumerate(keys):
            # a caption is up from its words (a hair early) until the next caption or 0.35 s after the line
            if "parts" in v:
                a0 = v["parts"][i] - 0.1; a1 = (v["parts"][i + 1] - 0.1) if i < len(keys) - 1 else v["parts"][i] + (bounds[i + 1] - bounds[i]) + 0.35
            else:
                a0 = v["at"] + bounds[i] - (0.08 if i else 0.12); a1 = v["at"] + (bounds[i + 1] if i < len(keys) - 1 else d + 0.35)
            subs.append({"png": M.TXT + key + ".png", "at": round(a0, 3), "dur": round(a1 - a0, 3), "fade": 0.08 if i else 0.12})
    # captions never overlap: each one ends 0.06 s before the next one comes up
    subs.sort(key=lambda o: o["at"])
    for k in range(len(subs) - 1):
        lim = subs[k + 1]["at"] - 0.06
        if subs[k]["at"] + subs[k]["dur"] > lim: subs[k]["dur"] = round(lim - subs[k]["at"], 3)
    # ducking: -dB scaled by how loud the music is locally (quiet passages are barely touched)
    t = np.arange(n) / SR; duck = np.zeros(n, np.float32)
    mono = np.abs(bed).max(1); win = int(0.4 * SR)
    c = np.concatenate([[0.0], np.cumsum(mono.astype(np.float64) ** 2)]); h = win // 2
    idx = np.arange(n); lo_i, hi_i = np.clip(idx - h, 0, n), np.clip(idx + h, 0, n)
    loud = np.sqrt((c[hi_i] - c[lo_i]) / np.maximum(1, hi_i - lo_i)); loud_db = 20 * np.log10(loud + 1e-9)
    for a, b in spans:
        a -= 0.12; b += 0.25
        r = np.clip(np.minimum((t - (a - 0.15)) / 0.15, ((b + 0.35) - t) / 0.35), 0, 1)
        duck = np.maximum(duck, r)
    depth = np.clip((loud_db + 34) / 14, 0.2, 1.0) * 11.0         # up to 11 dB under the loud climax, ~2 dB in the quiet
    bed *= (10 ** (-duck * depth / 20))[:, None]
    out = (bed + vo) * 10 ** (bed_db / 20)          # the loudness loop trims music and VO together
    path = os.path.join(WORK, "bed.wav"); sf.write(path, out, SR, subtype="FLOAT")
    return path, subs, spans

def lufs(p):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1))

def dur(p): return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).stdout)

def tail_report(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-sseof", "-3", "-i", p, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    return f"tail jump {float(np.abs(np.diff(x)).max()):.3f}  last300ms peak {20*np.log10(float(np.abs(x[-14400:]).max())+1e-9):.0f} dBFS"

def upload(src, dst, target=9.3e6):
    d = dur(src); vb = int(min(8000, (target * 8 / d - 128000) / 1000))
    log = os.path.join(WORK, ".2pass")
    base = ["ffmpeg", "-y", "-v", "error", "-i", src, "-c:v", "libx264", "-preset", "veryslow", "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-b:v", f"{vb}k", "-maxrate", f"{int(vb*1.5)}k", "-bufsize", f"{vb*2}k", "-passlogfile", log]
    run(["nice"] + base + ["-pass", "1", "-an", "-f", "mp4", "/dev/null"])
    run(["nice"] + base + ["-pass", "2", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", dst])
    for f in os.listdir(WORK):
        if f.startswith(".2pass"): os.remove(os.path.join(WORK, f))
    return os.path.getsize(dst), vb

def main():
    global SUBS
    ap = argparse.ArgumentParser(); ap.add_argument("--params", default="{}"); ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--suffix", default="")
    a = ap.parse_args()
    params = json.loads(a.params); lang = params.get("lang", "en")
    set_out(lang, a.suffix); SUBS = SUBS_LANG.get(lang, SUBS)
    e = M.build(params)
    db = json.load(open(DB_FILE)) if os.path.exists(DB_FILE) else {"bed": 0.0}
    edl_path = os.path.join(HERE, "edl_revenge.json" if lang == "en" else f"edl_revenge_{lang}.json")
    for attempt in range(4):
        bed, subs, spans = build_bed(e, db["bed"])
        cfg = {"amb_db": -17, "crf": 18,
               "music": {"path": bed, "start": 0, "db": 0, "fade_in": 0.02, "fade_out": 0.6, "tail": 0.3},
               "shots": e["shots"], "overlays": e["overlays"] + subs, "sfx": e["sfx"]}
        json.dump(cfg, open(edl_path, "w"), indent=1)
        run([sys.executable, os.path.join(PROMO, "assemble_v.py"), edl_path, MASTER])
        I, pk = lufs(MASTER)
        print(f"  pass {attempt}: {I:.1f} LUFS, peak {pk:.1f} dBFS (music+VO bed {db['bed']:+.1f} dB)", flush=True)
        if abs(I + 14) <= 0.4: break
        db["bed"] = round(db["bed"] + (-14 - I), 1); json.dump(db, open(DB_FILE, "w"))
    json.dump({"vo": e["vo"], "spans": spans, "subs": subs, "music": e["music"], "marks": e["marks"], "total": e["total"]},
              open(os.path.join(WORK, "timeline.json"), "w"), indent=1)
    msg = f"master {dur(MASTER):.2f}s  {I:.1f} LUFS  peak {pk:.1f} dBFS  {tail_report(MASTER)}"
    if not a.no_upload:
        size, vb = upload(MASTER, os.path.join(OUTD, "upload", os.path.basename(MASTER)))
        msg += f"  upload {size/1e6:.2f} MB @ {vb}k"
    print(msg)

if __name__ == "__main__":
    main()
