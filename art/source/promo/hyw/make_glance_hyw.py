#!/usr/bin/env python3
"""The one shot taken from the user's Agincourt clip (art/source/promo/gemini_clips/gemini_bbc76b9c.mp4, 16:9,
24 fps): 3.0-4.4 s, arrows glancing off a breastplate in sparks (bare plate, no colours; the clip's other shots
break the colour rule: undyed English archers, French horses in red trappers). Cropped to 9:16 on the impact
(x 500 of 1280) and warmed and the green cast taken out of the clip's cold grey-green so it sits with the FastH3 takes; the edit then
gives it the takes' own "default" grade.
Usage: make_glance_hyw.py  -> art/out/promo/hyw/clips/glance_9x16.mp4
"""
import os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
SRC = os.path.join(ROOT, "art/source/promo/gemini_clips/gemini_bbc76b9c.mp4")
OUT = os.path.join(ROOT, "art/out/promo/hyw/clips/glance_9x16.mp4")
vf = ("crop=405:720:500:0,scale=1080:1920:flags=lanczos,"
      "colorbalance=rs=0.10:gs=-0.04:bs=-0.10:rm=0.08:gm=-0.03:bm=-0.07:rh=0.05:gh=-0.01:bh=-0.05,eq=saturation=1.05:contrast=1.06")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "3.0", "-t", "1.4", "-i", SRC, "-vf", vf, "-an",
                "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-pix_fmt", "yuv420p", OUT], check=True)
print(OUT)
