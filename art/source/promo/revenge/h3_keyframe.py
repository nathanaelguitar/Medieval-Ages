#!/usr/bin/env python3
"""Run one FastH3 (MiniMax H3) take from a run-config YAML, optionally anchored on a first and/or
last frame. The YAML can carry `request.inputs.image_path` (first frame) itself, but the last
frame is a PIL image in FastVideo's request schema, so it is attached here.

Usage (on the Spark, inside ~/repos/FastVideo/.venv, under the shared GPU lock):
    flock ~/fasth3_promo.lock nice -n 10 python h3_keyframe.py TAKE.yaml [--first F.png] [--last L.png]

Keyframes should already be 768x1344 (9:16 portrait): the pipeline stretches the first frame to the
canvas and centre-crops the last one, so any other aspect squashes or crops faces.
"""
import argparse

from PIL import Image

from fastvideo import VideoGenerator
from fastvideo.entrypoints.cli.inference_config import build_generate_run_config

ap = argparse.ArgumentParser()
ap.add_argument("config")
ap.add_argument("--first")
ap.add_argument("--last")
a = ap.parse_args()

rc = build_generate_run_config(argparse.Namespace(config=a.config), overrides=None)
if a.first:
    rc.request.inputs.image_path = None
    rc.request.inputs.pil_image = Image.open(a.first).convert("RGB")
if a.last:
    rc.request.inputs.last_image = Image.open(a.last).convert("RGB")
print("keyframes:", "first" if (a.first or rc.request.inputs.image_path) else "-", "last" if a.last else "-", flush=True)
gen = VideoGenerator.from_config(rc.generator)
gen.generate(rc.request)
