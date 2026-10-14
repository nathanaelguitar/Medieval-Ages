#!/usr/bin/env python3
"""FastH3 first(+last)-frame generation from a FastVideo YAML config (runs on the Spark).

`fastvideo generate --config` can carry a first frame (inputs.image_path) but not a last frame:
MiniMax-H3's FL2VA stage wants `last_image` as a PIL image. This loads the same YAML, attaches the
keyframes as PIL images (pre-sized to the request's width x height, so the stretch the stage applies
to the first frame is a no-op) and runs one request.

Usage (inside the FastVideo venv, env as in runner.sh):
    fl2va.py CONFIG.yaml --first A.png [--last B.png]
"""
import argparse
from PIL import Image
from fastvideo import VideoGenerator
from fastvideo.api.parser import load_run_config

ap = argparse.ArgumentParser()
ap.add_argument("config"); ap.add_argument("--first"); ap.add_argument("--last")
a = ap.parse_args()
run = load_run_config(a.config)
W, H = run.request.sampling.width, run.request.sampling.height

def load(p):
    im = Image.open(p).convert("RGB")
    if im.size != (W, H):   # cover-fit, centre crop
        s = max(W / im.width, H / im.height)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        l, t = (im.width - W) // 2, (im.height - H) // 2
        im = im.crop((l, t, l + W, t + H))
    return im

if a.first: run.request.inputs.pil_image = load(a.first)
if a.last: run.request.inputs.last_image = load(a.last)
gen = VideoGenerator.from_config(run.generator)
try:
    gen.generate(run.request)
finally:
    gen.shutdown()
