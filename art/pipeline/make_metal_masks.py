#!/usr/bin/env python3
"""METAL mask channel for a baked mounted knight set (the Cavalier and the Gendarme): where the BLUE frames show bright steel, so the game can
grade the steel per civ at runtime (bright / blued with a gold edge / polished), next to the cloth mask of make_team_masks.py.

    python3 art/pipeline/make_metal_masks.py gendarme [--sprites DIR] [--preview DIR]

Steel is low-saturation and not dark (HSV s < ~0.18, v > ~0.30): plate, helm, chamfron, crinet, peytral, lance head. Everything saturated (cloth, gold braid,
leather, the bay coat) and the dark mane / tail / shadow stays out; soft ramps give an anti-aliased edge. Same packed format as the cloth masks (one
strip per clip and facing, boxes in "bb" per frame), written as masks/<set>_metal_<clip>_d<dir>.png and tagged in manifest_masks.js as
PE_TEAM_MASKS.<set>.metal = {clips: {<clip>_d<dir>: {file, bb}}}. Run after make_team_masks.py (it keeps the existing entry and adds the key).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_team_masks as M  # noqa: E402


def metal_mask(fb, s_lo=0.14, s_hi=0.24, v_lo=0.26, v_hi=0.40):
    a = fb[..., 3]
    rgb = fb[..., :3]
    mx, mn = rgb.max(-1), rgb.min(-1)
    s = (mx - mn) / np.maximum(mx, 1e-6)
    ramp = lambda x, lo, hi: np.clip((x - lo) / (hi - lo), 0, 1)
    m = (1 - ramp(s, s_lo, s_hi)) * ramp(mx, v_lo, v_hi) * (a > 0.9)
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("set")
    ap.add_argument("--sprites", default=None)
    ap.add_argument("--base", default="blue")
    ap.add_argument("--preview", default=None, help="directory for a metal-mask preview sheet")
    a = ap.parse_args()
    if a.sprites:
        M.SPRITES = Path(a.sprites)
    sp = M.SPRITES
    man = M.read_manifest_js(sp / f"manifest_{a.set}.js")
    masks = M.read_manifest_js(sp / M.MANIFEST)
    entry = masks.get(a.set)
    if not entry:
        sys.exit(f"{a.set}: no cloth mask entry yet; run make_team_masks.py first")
    metal = {"clips": {}}
    nb = 0
    prev = []
    for k, clip, d, v in M.anim_groups(man, a.set, a.base):
        qs = []
        for i, f in enumerate(v["files"]):
            fb = M.rgba(sp / f)
            m = metal_mask(fb)
            qs.append(M.quantize(m))
            if a.preview and i == 0 and d in (1, 7):
                prev.append((fb, m))
        strip, boxes = M.pack(qs)
        out = sp / "masks" / f"{a.set}_metal_{clip}_d{d}.png"
        M.save_mask(strip, out)
        nb += out.stat().st_size
        metal["clips"][f"{clip}_d{d}"] = {"file": f"masks/{out.name}", "bb": boxes}
    entry["metal"] = metal
    masks[a.set] = entry
    M.write_masks_manifest(masks)
    print(f"{a.set}: {len(metal['clips'])} metal strips, {nb / 1e6:.2f} MB")
    if a.preview and prev:
        out = Path(a.preview)
        out.mkdir(parents=True, exist_ok=True)
        rows = []
        for fb, m in prev[:6]:
            bg = np.full(fb.shape[:2] + (3,), 0.35, np.float32)
            base = bg * (1 - fb[..., 3:4]) + fb[..., :3] * fb[..., 3:4]
            red = base.copy()
            red[..., 0] = np.where(m > 0.5, 1.0, red[..., 0])
            rows.append(np.concatenate([base, red, np.repeat(m[..., None], 3, -1)], 1))
        W = max(r.shape[1] for r in rows)
        rows = [np.pad(r, ((0, 0), (0, W - r.shape[1]), (0, 0))) for r in rows]
        Image.fromarray((np.concatenate(rows, 0) * 255).astype(np.uint8)).save(out / f"{a.set}_metal_preview.png")


if __name__ == "__main__":
    main()
