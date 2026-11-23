#!/usr/bin/env python3
"""Preview sheet of a baked siege set from its sprites@2x dir (blue and red, 8 facings idle, then walk / attack / death of facing 1 in both colours).
    ~/venv-art/bin/python art/source/imperial_siege/sheet.py art/out/imp_siege/onager/sprites@2x onager /tmp/ow_preview/onager_sprites.png"""
import sys
from pathlib import Path
from PIL import Image
d, s, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
C = 256
def tile(name):
    p = d / (name + ".png")
    im = Image.open(p).convert("RGBA") if p.exists() else Image.new("RGBA", (C, C))
    im.thumbnail((C, C)); t = Image.new("RGBA", (C, C), (150, 156, 150, 255)); t.alpha_composite(im, ((C - im.width) // 2, (C - im.height) // 2)); return t
rows = []
for team in ("blue", "red"):
    rows.append([f"{s}_{team}_idle_d{k}_0" for k in range(8)])
for team in ("blue", "red"):
    rows.append([f"{s}_{team}_attack_d1_{f}" for f in range(6)] + [f"{s}_{team}_walk_d1_{f}" for f in (0, 3)])
for team in ("blue", "red"):
    rows.append([f"{s}_{team}_death_d1_{f}" for f in range(6)] + [f"{s}_{team}_attack_d4_0", f"{s}_{team}_attack_d6_0"])
W = Image.new("RGBA", (8 * C, len(rows) * C))
for r, names in enumerate(rows):
    for c, n in enumerate(names): W.alpha_composite(tile(n), (c * C, r * C))
W.convert("RGB").save(out); print(out, W.size)
