#!/usr/bin/env python3
"""Assemble the chess short from edl_chess.json: the same EDL schema, shot segments and grades as
../assemble_v.py (its segment() is reused, so the cache is shared), built to scale to two dozen shots.
assemble_v's single final filtergraph (a chain of concat filters, full-frame looped overlays, and an
xfade fed by the long concatenated body) crawled at ~1 frame/s and stalled at 24 shots; here:
  1. each text overlay is cropped to its bounding box and burned into only the shot segments it covers;
  2. the end card is cross-faded (fadeblack) onto the last shot inside one short tail segment;
  3. all segments are joined with the concat demuxer (stream copy: one shared encoding), and the frame
     count is checked against the edit;
  4. the sound is mixed to a WAV (the segments' own track + the pre-rendered music bed + every
     sfx/voice with 12 ms edge fades, limited at 0.8, so the AAC upload keeps true peaks under -1 dBTP), then the picture is re-encoded (CRF 18) and muxed.
Usage: assemble_chess.py EDL.json OUT.mp4
"""
import json, os, subprocess, sys
from PIL import Image

EDL, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(os.path.dirname(HERE), "assemble_v.py")).read()
ns = {"__file__": os.path.join(os.path.dirname(HERE), "assemble_v.py")}
argv0 = sys.argv; sys.argv = ["assemble_v.py", EDL, OUT]
exec(compile(src[:src.index('shots = cfg["shots"]')], "assemble_v.py", "exec"), ns)   # config, GRADES, segment()
sys.argv = argv0
cfg, segment, FPS, P, run = ns["cfg"], ns["segment"], ns["FPS"], ns["P"], ns["run"]
WORK = os.path.join(os.path.dirname(OUT), "work"); os.makedirs(WORK, exist_ok=True)

shots = cfg["shots"]; assert "title" in shots[-1]
segs = [segment(s, i) for i, s in enumerate(shots)]
durs = [s["dur"] for s in shots[:-1]]
starts = [sum(durs[:i]) for i in range(len(durs))]
xf = shots[-1].get("xf", 0.5); tdur = shots[-1]["title"]["dur"]
total = sum(durs) - xf + tdur
import hashlib
def cached(tag, parts, build):
    key = hashlib.md5(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:12]
    out = os.path.join(WORK, f"{tag}_{key}.mkv")
    if not os.path.exists(out): build(out)
    return out
ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "pcm_s16le"]

# 1) text overlays burned into the shot segments they cover (cropped to their bounding box)
crops = []
for j, o in enumerate(cfg.get("overlays", [])):
    im = Image.open(P(o["png"])).convert("RGBA"); bb = im.getchannel("A").getbbox()
    crop = os.path.join(WORK, f"ov_{os.path.basename(o['png'])}"); im.crop(bb).save(crop); crops.append((crop, bb))
for i in range(len(durs)):
    a, b = starts[i], starts[i] + durs[i]
    mine = [(j, o) for j, o in enumerate(cfg.get("overlays", [])) if o["at"] < b - 1e-3 and o["at"] + o["dur"] > a + 1e-3]
    if not mine: continue
    def build(out, i=i, a=a, mine=mine):
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", segs[i]]; fc = ["[0:v]format=yuv420p[m0]"]; cur = "m0"
        for n, (j, o) in enumerate(mine):
            crop, bb = crops[j]; fd = o.get("fade", 0.2)
            o0, o1 = o["at"] - a, o["at"] + o["dur"] - a          # overlay window in this segment's time
            cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{durs[i]:.3f}", "-i", crop]
            f = f"[{n + 1}:v]format=rgba"
            if fd > 0 and o0 > 0: f += f",fade=t=in:st={o0:.3f}:d={fd}:alpha=1"
            if fd > 0 and o1 < durs[i]: f += f",fade=t=out:st={o1 - fd:.3f}:d={fd}:alpha=1"
            fc.append(f + f"[q{n}]")
            fc.append(f"[{cur}][q{n}]overlay=x={bb[0]}:y={bb[1]}:enable='between(t,{max(0, o0):.3f},{min(durs[i], o1):.3f})':shortest=1[m{n + 1}]")
            cur = f"m{n + 1}"
        run(cmd + ["-filter_complex", ";".join(fc), "-map", f"[{cur}]", "-map", "0:a"] + ENC + ["-t", f"{durs[i]:.3f}", out])
    segs[i] = cached("ov", [segs[i], [(o, os.path.getmtime(P(o["png"]))) for _, o in mine], a], build)

# 2) the end card: cross-fade it onto the last shot inside one short tail segment
def build_tail(out):
    d0 = durs[-1]
    run(["ffmpeg", "-y", "-v", "error", "-i", segs[-2], "-i", segs[-1], "-filter_complex",
         f"[0:v][1:v]xfade=transition={shots[-1].get('xfk', 'fadeblack')}:duration={xf}:offset={d0 - xf:.4f},format=yuv420p[v];"
         f"[0:a][1:a]acrossfade=d={xf}:c1=tri:c2=tri[a]", "-map", "[v]", "-map", "[a]"] + ENC + ["-t", f"{d0 - xf + tdur:.3f}", out])
tail = cached("tail", [segs[-2], segs[-1], xf], build_tail)
parts = segs[:-2] + [tail]

# 3) join (stream copy) and check the frame count
body = os.path.join(WORK, "body.mkv")
lst = os.path.join(WORK, "body.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", body])
nf = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=nb_read_packets",
                         "-of", "csv=p=0", body], capture_output=True, text=True).stdout)
print(f"body {nf} frames = {nf / FPS:.3f}s, edit {total:.3f}s")
assert abs(nf / FPS - total) < 0.2, "frame count drifted from the edit"

# 4) final pass: re-encode the picture, mix the sound
inputs = ["-i", body]; fc = []
m = cfg["music"]
k = 1
inputs += ["-i", P(m["path"])]
fc.append(f"[{k}:a]atrim=start={m['start']}:duration={total:.3f},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo,volume={m.get('db', 0)}dB[mus]")
mix = ["[mus]", "[0:a]"]; k += 1
for j, x in enumerate(cfg.get("sfx", [])):
    inputs += ["-i", P(x["path"])]; ms = int(round(x["at"] * 1000))
    fc.append(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,afade=t=in:d=0.012,areverse,afade=t=in:d=0.012,areverse,"
              f"volume={x.get('db', -6)}dB,adelay={ms}|{ms}[s{j}]")
    mix.append(f"[s{j}]"); k += 1
fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,alimiter=limit=0.8:level=0,atrim=duration={total:.3f}[aout]")
mixwav = os.path.join(WORK, "mix.wav")
run(["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex", ";".join(fc), "-map", "[aout]", "-c:a", "pcm_s24le", mixwav])
# picture and sound in separate passes: in one graph the mix came out cut short (25 of 44 s)
cmd = ["ffmpeg", "-y", "-v", "error", "-stats", "-i", body, "-i", mixwav, "-map", "0:v", "-map", "1:a", "-vf", "setsar=1,format=yuv420p",
       "-c:v", "libx264", "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", "60",
       "-crf", str(cfg.get("crf", 18)), "-maxrate", "12M", "-bufsize", "24M",
       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-t", f"{total:.3f}", OUT]
open(EDL + ".cmd", "w").write(" ".join(cmd))
r = subprocess.run(cmd)
if r.returncode: sys.exit(r.returncode)
print("wrote", OUT, f"{total:.2f}s")
