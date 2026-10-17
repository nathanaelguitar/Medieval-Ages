#!/usr/bin/env python3
"""../chess/assemble_chess.py with every shot segment held to exactly round(dur * 30) frames.

The burned-in text pass of assemble_chess.py feeds each overlay PNG as a looped input of exactly the
segment's length, and with overlay shortest=1 that segment could lose its last frame; over this cut's 14 shots
the picture drifted 0.24 s against the sound and the subtitles. Here the PNG inputs get 0.2 s of slack (the
output is still cut at the segment's -t), and as a guard every shot segment's frame count is checked: a short
one gets its last frame held (tpad clone), a long one is trimmed, into a cached copy.
Everything else is assemble_chess.py unchanged (its source is run with the patched segment()).
Usage: assemble_bannockburn.py EDL.json OUT.mp4
"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); CHESS = os.path.join(os.path.dirname(HERE), "chess")
src = open(os.path.join(CHESS, "assemble_chess.py")).read()
anchor = 'shots = cfg["shots"]; assert "title" in shots[-1]'
assert anchor in src
patch = r'''
_seg0 = segment
def _frames(p):
    return int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries",
                               "stream=nb_read_packets", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)
def segment(s, i):
    p = _seg0(s, i)
    want = int(round((s["title"]["dur"] if "title" in s else s["dur"]) * FPS))
    have = _frames(p)
    if have == want: return p
    out = p[:-4] + f"_f{want}.mkv"
    if not os.path.exists(out):
        run(["ffmpeg", "-y", "-v", "error", "-i", p, "-vf", f"tpad=stop_mode=clone:stop=4,trim=end_frame={want},setpts=PTS-STARTPTS",
             "-af", f"apad,atrim=end_sample={int(round(want / FPS * 48000))}", "-c:v", "libx264", "-preset", "medium", "-crf", "14",
             "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "pcm_s16le", out])
    print(f"  segment {i}: {have} -> {want} frames", flush=True)
    return out
'''
src = src.replace(anchor, patch + anchor)
# the burned-in text: each looped PNG input ran exactly the segment's length, and with overlay shortest=1 the
# segment lost its last frame; give the PNG inputs 0.2 s of slack (the output is still cut at the segment's -t)
old = '"-t", f"{durs[i]:.3f}", "-i", crop]'
assert old in src
src = src.replace(old, '"-t", f"{durs[i] + 0.2:.3f}", "-i", crop]')
sys.argv[0] = os.path.join(CHESS, "assemble_chess.py")
exec(compile(src, os.path.join(CHESS, "assemble_chess.py"), "exec"), {"__file__": os.path.join(CHESS, "assemble_chess.py"), "__name__": "__main__"})
