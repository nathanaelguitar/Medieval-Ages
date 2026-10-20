#!/usr/bin/env python3
"""Regenerate the adaptive launcher icon foreground from art/source/icon/icon_b_king.png.
The art is full-bleed, so it fills the whole 108 dp layer; the launcher mask shows the centre
(crown and face). Run from the android/ directory: python3 tools/make_icon.py"""
from pathlib import Path
from PIL import Image
src = Image.open(Path(__file__).resolve().parents[2] / "art/source/icon/icon_b_king.png").convert("RGB")
for d, px in {"mdpi": 108, "hdpi": 162, "xhdpi": 216, "xxhdpi": 324, "xxxhdpi": 432}.items():
    out = Path("app/src/main/res") / f"mipmap-{d}" / "ic_launcher_foreground.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    src.resize((px, px), Image.LANCZOS).save(out, optimize=True)
    print(out)
