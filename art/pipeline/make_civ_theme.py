#!/usr/bin/env python3
"""Encode a civ's theme track for the game (docs/SOUND_DESIGN.md "Civ themes"): source recording -> AAC m4a -> base64 registry script.

    python3 art/pipeline/make_civ_theme.py IN.wav KEY OUT_NAME [--kbps 112] [--end SECONDS] [--fade 0.3]

  IN.wav    the owner's recording (any ffmpeg-readable file)
  KEY       the track key (CIV.<id>.theme is 'music_' + KEY): writes ios/WebGame/audio/music_KEY.js, which registers window.PE_TRACKS[KEY]
  OUT_NAME  the compressed source kept in git: art/source/music/OUT_NAME.m4a (<= 3.5 MB; all tags stripped, so no tool name is in the file)
  --end     cut the tail here (seconds): the recording's own fade usually ends a little before the file does; --fade is the 0.3 s fade at the cut

AAC-LC stereo 44.1 kHz like the other tracks (iOS WebKit decodes AAC; Linux WebKit does not, tests only check the file exists). The recording is NOT
re-levelled: ebur128 prints the integrated loudness of the input and the output so it can be compared with the calm tracks (-14.5 to -14.6 LUFS);
apply a gain only if it is more than 1 LU off. Needs ffmpeg and ffprobe; run it on the Spark (no media work on the Mac).
"""
import argparse, base64, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def sh(*a):
    return subprocess.run(a, capture_output=True, text=True, check=True)


def lufs(path):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    s = r[r.rfind("Summary"):]
    m = re.search(r"I:\s+(-?[\d.]+) LUFS", s); lra = re.search(r"LRA:\s+([\d.]+) LU", s); pk = re.search(r"Peak:\s+(-?[\d.]+) dBFS", s)
    return float(m.group(1)), float(lra.group(1)), float(pk.group(1)) if pk else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("key"); ap.add_argument("name")
    ap.add_argument("--kbps", type=int, default=112); ap.add_argument("--end", type=float, default=0); ap.add_argument("--fade", type=float, default=0.3)
    ap.add_argument("--gain", type=float, default=0, help="dB, only if the loudness is off by more than 1 LU")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args()
    root = Path(a.root)
    dur = float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.inp).stdout)
    end = a.end or dur
    af = []
    if a.gain: af.append(f"volume={a.gain}dB")
    if a.fade > 0: af.append(f"afade=t=out:st={end - a.fade:.3f}:d={a.fade}")
    out = root / "art" / "source" / "music" / f"{a.name}.m4a"
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", a.inp, "-t", f"{end:.3f}", "-map", "0:a:0", "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact"]
    if af: cmd += ["-af", ",".join(af)]
    cmd += ["-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", f"{a.kbps}k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    size = out.stat().st_size
    assert size <= 3_500_000, f"{out} is {size} bytes (> 3.5 MB): lower --kbps or cut"
    raw = out.read_bytes()
    assert b"Lavf" not in raw and b"Lavc" not in raw, "an encoder tag is still in the file (container header or the AAC stream)"
    js = root / "ios" / "WebGame" / "audio" / f"music_{a.key}.js"
    b64 = base64.b64encode(raw).decode()
    js.write_text(f"/* music track '{a.key}' (AAC {a.kbps}k), from art/source/music/{a.name}.m4a (art/pipeline/make_civ_theme.py); base64 because fetch() is blocked under file:// */\n"
                  f"window.PE_TRACKS=window.PE_TRACKS||{{}};window.PE_TRACKS['{a.key}']='{b64}';\n")
    i = lufs(a.inp); o = lufs(out)
    print(json.dumps({"source_s": round(dur, 2), "cut_s": round(end, 2), "m4a": str(out), "m4a_bytes": size, "js": str(js), "js_bytes": js.stat().st_size,
                      "in_lufs": i[0], "out_lufs": o[0], "in_lra": i[1], "out_lra": o[1], "in_peak": i[2], "out_peak": o[2]}, indent=1))


if __name__ == "__main__":
    sys.exit(main())
