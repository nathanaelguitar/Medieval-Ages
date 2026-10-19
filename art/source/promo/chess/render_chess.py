#!/usr/bin/env python3
"""Render the chess short end to end (same recipe as ../render_b2.py).

make_edl_chess.build() -> assemble_chess.py -> integrated loudness; if more than 0.4 LU off -14 LUFS the
whole mix (music bed + sfx + voices) is shifted via a final gain (segments are cached, so only the mix
re-runs) -> 2-pass upload copy (<= 9.3 MB, H.264 High, AAC 128k) -> 1 fps contact sheet -> a report of
the last 3 s (peak sample jump, final 300 ms level: must be true silence).

Usage: render_chess.py [--lang en|es] [--suffix _v2] [--end soon|cta] [--no-upload]
Outputs: art/out/promo/chess/medieval_ages_chess_9x16<suffix>.mp4, upload/(same name), sheets/chess<suffix>_1fps.jpg;
         ES: art/out/promo/chess/es/medieval_ages_chess_es_9x16<suffix>.mp4, es/upload/, es/sheets/
  (v2, Oct 2026: the end card's FREE ON MOBILE · SOON became the call to action with medieval-ages.pages.dev; the
   first cut is rendered with --end soon and no suffix. The ES cut shares the EN segment cache: es/.seg_cache is a
   symlink to ../.seg_cache, segments are keyed on their content.)
"""
import json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import make_edl_chess as M
def opt(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default
LANG, SUFFIX, END = opt("--lang", "en"), opt("--suffix", ""), opt("--end", "cta")
OUTD = M.OUTD if LANG == "en" else os.path.join(M.OUTD, LANG)
for d in ("upload", "sheets"): os.makedirs(os.path.join(OUTD, d), exist_ok=True)
if LANG != "en" and not os.path.exists(os.path.join(OUTD, ".seg_cache")):
    os.symlink(os.path.join(M.OUTD, ".seg_cache"), os.path.join(OUTD, ".seg_cache"))
PY = sys.executable
TAG = "chess" if LANG == "en" else f"chess_{LANG}"
OUT = os.path.join(OUTD, f"medieval_ages_{TAG}_9x16{SUFFIX}.mp4")
EDL = os.path.join(HERE, "edl_chess.json" if LANG == "en" else f"edl_chess_{LANG}.json")
GAIN_FILE = os.path.join(HERE, "chess_gain.json" if LANG == "en" else f"chess_gain_{LANG}.json")

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print(" ".join(cmd)[:3000]); print(r.stdout[-2000:], r.stderr[-3000:]); sys.exit(1)
    return r

def lufs(p):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1))

def dur(p): return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).stdout)

def tail_report(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{dur(p) - 3:.3f}", "-i", p, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout
    import array
    x = array.array("f"); x.frombytes(raw)
    jump = max(abs(x[i + 1] - x[i]) for i in range(len(x) - 1)); end = max(abs(v) for v in x[-14400:])
    import math
    return f"tail jump {jump:.3f}  last300ms peak {20 * math.log10(end + 1e-9):.0f} dBFS"

def upload(src, dst):
    d = dur(src); vb = int(min(8000, (9.3e6 * 8 / d - 128000) / 1000))
    log = os.path.join(OUTD, "upload", ".2pass")
    base = ["ffmpeg", "-y", "-v", "error", "-i", src, "-c:v", "libx264", "-preset", "veryslow", "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-b:v", f"{vb}k", "-maxrate", f"{int(vb * 1.5)}k", "-bufsize", f"{vb * 2}k", "-passlogfile", log]
    run(["nice"] + base + ["-pass", "1", "-an", "-f", "mp4", "/dev/null"])
    run(["nice"] + base + ["-pass", "2", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", dst])
    for f in os.listdir(os.path.join(OUTD, "upload")):
        if f.startswith(".2pass"): os.remove(os.path.join(OUTD, "upload", f))
    return os.path.getsize(dst), vb

gain = json.load(open(GAIN_FILE))["db"] if os.path.exists(GAIN_FILE) else 0.0
for attempt in range(4):
    cfg = M.build(lang=LANG, card=END)
    # one gain for the whole mix: scale the music bed and every sfx/voice together
    cfg["music"]["db"] = round(cfg["music"].get("db", 0) + gain, 2)
    for x in cfg["sfx"]: x["db"] = round(x.get("db", -6) + gain, 2)
    json.dump(cfg, open(EDL, "w"), indent=1)
    run([PY, os.path.join(HERE, "assemble_chess.py"), EDL, OUT])
    I, pk = lufs(OUT)
    print(f"  pass {attempt}: {I} LUFS, peak {pk} dBFS (gain {gain:+.1f})", flush=True)
    if abs(I + 14) <= 0.4: break
    gain = round(gain + (-14 - I), 1); json.dump({"db": gain}, open(GAIN_FILE, "w"))
if "--no-upload" not in sys.argv:
    size, vb = upload(OUT, os.path.join(OUTD, "upload", os.path.basename(OUT)))
else:
    size, vb = 0, 0
run([PY, os.path.join(os.path.dirname(HERE), "sheets.py"), OUT, os.path.join(OUTD, "sheets", f"{TAG}{SUFFIX}_1fps.jpg")])
print(f"{TAG}{SUFFIX}: {dur(OUT):.2f}s  {I:.1f} LUFS  peak {pk:.1f} dBFS  upload {size / 1e6:.2f} MB @ {vb}k  {tail_report(OUT)}", flush=True)
