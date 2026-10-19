#!/usr/bin/env python3
"""Fallback pictures for the longbow Short: a slow push-in on a Codex keyframe (keys/kf/<name>.png, 768x1344), 6.5 s
at 24 fps, for any shot whose FastH3 take is not rendered (make_edl_lbe.py uses gen/<name>.mp4 when it exists, else
stills/<name>.mp4). Usage: make_stills_lbe.py name [name ...]   -> art/out/promo/longbow_epic/stills/<name>.mp4"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
K = os.path.join(ROOT, "art/out/promo/longbow_epic/keys/kf"); O = os.path.join(ROOT, "art/out/promo/longbow_epic/stills")
os.makedirs(O, exist_ok=True)
for n in sys.argv[1:]:
    # supersample 2x, then zoom 1.00 -> 1.08 about the centre, smooth (no zoompan jitter at this scale)
    vf = ("scale=1536:2688:flags=lanczos,zoompan=z='1+0.08*on/156':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=156:s=768x1344:fps=24,"
          "format=yuv420p")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", os.path.join(K, n + ".png"), "-vf", vf, "-frames:v", "156",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "14", os.path.join(O, n + ".mp4")], check=True)
    print(n)
