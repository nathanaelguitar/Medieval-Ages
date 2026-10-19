#!/usr/bin/env python3
"""The one shot taken from the user's Agincourt clip (art/source/promo/gemini_clips/gemini_bbc76b9c.mp4, 16:9, 24 fps):
6.1-7.35 s (the clip cuts to its field shot at ~7.4), the French charge breaking on the stakes (a horse goes down among the stakes, knights in bare plate). Its
riders' red-brown trapper trims and one red-clad rider at the right edge break the colour rule (France is blue), so the
frame is cropped to 9:16 on the stakes (x 330 of 1280: the red rider is outside it) and the reds/magentas are taken out
of the grade (huesaturation), leaving steel, mud and wood; then the cold grey-green is warmed a little so it sits with
the FastH3 takes, as ../hyw/make_glance_hyw.py did for the HYW Short's glance. No watermark in the frame (checked).
Usage: make_break_lbe.py  -> art/out/promo/longbow_epic/clips/break_9x16.mp4
"""
import os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "../../../.."))
SRC = os.path.join(ROOT, "art/source/promo/gemini_clips/gemini_bbc76b9c.mp4")
OUT = os.path.join(ROOT, "art/out/promo/longbow_epic/clips/break_9x16.mp4")
vf = ("crop=405:720:330:0,scale=1080:1920:flags=lanczos,"
      "huesaturation=colors=r+m:saturation=-1:strength=4,huesaturation=colors=y:saturation=-0.45:strength=2,"
      "colorbalance=rs=0.07:gs=0.01:bs=-0.10:rm=0.07:gm=0.02:bm=-0.09:rh=0.04:bh=-0.05,eq=saturation=1.0:contrast=1.08")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "6.1", "-t", "1.25", "-i", SRC, "-vf", vf, "-an",
                "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-pix_fmt", "yuv420p", OUT], check=True)
print(OUT)
