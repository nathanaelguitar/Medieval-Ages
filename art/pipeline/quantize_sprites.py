#!/usr/bin/env python3
"""Shrink baked sprite PNGs in place: 256-colour RGBA palettes through libimagequant (Pillow built with it,
as on the Spark), kept only where the result is smaller. Lossy but faithful at sprite scale; use it when a
unit set would push the app past its size budget (the knight: horse + rider frames are ~3x a foot soldier's).

    python3 art/pipeline/quantize_sprites.py art/out/knight_v1/sprites@2x knight_
"""
import os
import sys

from PIL import Image, features


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    d, prefix = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
    if not features.check("libimagequant"):
        sys.exit("Pillow has no libimagequant here (run it on the Spark)")
    before = after = 0
    for fn in sorted(os.listdir(d)):
        if not (fn.endswith(".png") and fn.startswith(prefix)):
            continue
        p = os.path.join(d, fn)
        b = os.path.getsize(p)
        im = Image.open(p).convert("RGBA")
        q = im.quantize(colors=256, method=Image.Quantize.LIBIMAGEQUANT, dither=Image.Dither.FLOYDSTEINBERG)
        tmp = p + ".q.png"
        q.save(tmp, optimize=True)
        a = os.path.getsize(tmp)
        if a < b:
            os.replace(tmp, p)
        else:
            os.remove(tmp)
            a = b
        before += b
        after += a
    print(f"{d}: {before / 1e6:.2f} MB -> {after / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
