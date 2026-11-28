#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Finish 7b52f00e's silver Berserker axe head on every frame where the head is visible.

    python3 art/source/berserker/recolour_axe_head.py --report          # what would change
    python3 art/source/berserker/recolour_axe_head.py --write           # rewrite the sprites

The 2026-11-22 recolour (7b52f00e) changed every frame, but its colour-threshold head mask
missed the head in 27 of them and left 13 other frames only partly covered.
`docs/BERSERKER_AXE_FRAMES.md` has the history.

Instead of guessing the head from colour, this reads the head's own geometry: `--masks` is the
material-ID pass of the rig, one tile per frame where the head material `*_steel_dk` is white and
every other surface black (`bake_sprites.py --id-head _steel_dk --id-only`). A frame is recoloured
when its head core is more than 18/255 darker than the per-channel affine map that 7b52f00e
applied (see `art/pipeline/axe_head_colour.py` for the numbers and the measured reason a material
re-bake cannot replace it). Frames whose head is hidden, and frames that are already silver, are
not opened for writing at all.

The write is palette-level: a head pixel keeps its index when its palette entry is used only by
head pixels, so the 8-bit index stream and every pixel outside the head stay byte-identical, and
only the palette grows (89 to 155 entries are used out of 256, so there is room). That keeps the
files at their shipped size.

--masks default is tests/data/berserker_axe_head_masks.npz (the fixture test_berserker_axe reads).
Rebuild it from a fresh ID bake with:

    docker run --rm -v <rig dir>:/rig:ro -v "$PWD":/work medieval-blender:latest bash -lc \
      'PYTHONPATH=/work/art/pipeline blender -b /rig/berserker_rig.blend \
       --python /work/art/pipeline/bake_sprites.py -- --name berserker --teams blue \
       --clip idle=12:88 --clip walk=12:88 --clip attack=10:124 --clip death=12:104 \
       --size 72 --supersample 2 --px-per-unit 14.34 --contrast 0.35 --samples 1 \
       --id-head _steel_dk --id-only --out /work/axe_id'
    python3 art/source/berserker/recolour_axe_head.py --fixture \
      tests/data/berserker_axe_head_masks.npz --id-dir axe_id/_tiles_id
"""
import argparse
import io
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "art" / "pipeline"))
import axe_head_colour as C  # noqa: E402

MASK_DEFAULT = ROOT / "tests" / "data" / "berserker_axe_head_masks.npz"
SYSTEMS = ("berserker_blue_", "berserker_red_")


def load_masks(path):
    """{name: bool mask} from the npz written by --fixture."""
    z = np.load(path, allow_pickle=False)
    names = [str(n) for n in z["names"]]
    offs = z["offs"]
    bits = z["bits"]
    out = {}
    for i, n in enumerate(names):
        h, w = int(z["sizes"][i, 0]), int(z["sizes"][i, 1])
        nbytes = (h * w + 7) // 8
        out[n] = np.unpackbits(bits[offs[i]:offs[i] + nbytes])[:h * w].astype(bool).reshape(h, w)
    return out


def save_masks(path, masks, pred=None, old=None):
    names = sorted(masks)
    bits, offs, sizes = [], [0], []
    for n in names:
        m = masks[n]
        b = np.packbits(m.reshape(-1).astype(np.uint8))
        bits.append(b)
        offs.append(offs[-1] + len(b))
        sizes.append(m.shape)
    extra = {}
    if pred is not None:
        extra["pred"] = np.array([pred[n] for n in names], np.float32)
    if old is not None:
        extra["old"] = np.array([old[n] for n in names], np.float32)
    np.savez_compressed(path, names=np.array(names), bits=np.concatenate(bits) if bits else np.zeros(0, np.uint8),
                        offs=np.array(offs, np.int64), sizes=np.array(sizes, np.int16), **extra)
    return len(names)


def masks_from_id_dir(id_dir):
    masks = {}
    for p in sorted(Path(id_dir).glob("*.png")):
        a = np.asarray(Image.open(p).convert("RGBA"))
        masks[p.name] = a[..., 0] > 128
    return masks


def git_sprites(rev, dest):
    out = subprocess.run(["git", "-C", str(ROOT), "archive", rev, "ios/WebGame/sprites"],
                         check=True, stdout=subprocess.PIPE).stdout
    got = 0
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(out)) as tf:
        for m in tf.getmembers():
            if m.isfile() and Path(m.name).name.startswith("berserker_blue_") and m.name.endswith(".png"):
                dest.joinpath(Path(m.name).name).write_bytes(tf.extractfile(m).read())
                got += 1
    if not got:
        sys.exit(f"{rev}: no berserker_blue_*.png under ios/WebGame/sprites")
    return got


def palette_rgba(im):
    """(palette Nx3, alpha N) of a P-mode PNG."""
    pal = np.array(im.getpalette(), np.uint8).reshape(-1, 3)
    alpha = np.full(len(pal), 255, np.uint8)
    trns = im.info.get("transparency")
    if isinstance(trns, (bytes, bytearray)):
        a = np.frombuffer(bytes(trns), np.uint8)
        alpha[:min(len(a), len(alpha))] = a[:len(alpha)]
    elif isinstance(trns, int):
        alpha[trns] = 0
    return pal, alpha


def recolour_pixels(idx, pal, alpha, pre_rgba, mask):
    """Point every head pixel at a palette entry of its silver colour.

    Returns (idx, px, appended, out_of_room): the new index image, how many pixels changed,
    how many palette entries were appended, and how many wanted colours had no free entry.
    Entries are only appended, never rewritten, so every pixel outside `sel` keeps both its
    index and its palette entry, byte for byte. The most any of the 31 unfinished frames needs
    is 52 new entries (measured) against at least 117 free of the 256.
    """
    rgb = pal[idx].astype(np.int16)
    al = alpha[idx].astype(np.int16)
    pre_rgb = pre_rgba[..., :3].astype(np.float32)
    pre_a = pre_rgba[..., 3]

    inside = mask & (al > 0) & (pre_a > 0)
    ring = C.dilate(mask, 1) & ~mask & (al > 0) & (pre_a > 0)
    ring &= (pre_rgb[..., 0] - pre_rgb[..., 2]) <= C.WARM_GUARD
    sel = inside | ring
    if not sel.any():
        return idx, 0, 0, 0

    target = np.rint(C.map_rgb(pre_rgb)).astype(np.int16)
    want = ((target[..., 0].astype(np.int64) * 256 + target[..., 1]) * 256
            + target[..., 2]) * 256 + al
    have = ((rgb[..., 0].astype(np.int64) * 256 + rgb[..., 1]) * 256 + rgb[..., 2]) * 256 + al
    change = (want != have) & sel
    if not change.any():
        return idx, 0, 0, 0

    def key_of(j):
        return (((int(pal[j, 0]) * 256 + int(pal[j, 1])) * 256 + int(pal[j, 2])) * 256
                + int(alpha[j]))

    entry_of = {}
    for j in range(len(pal)):
        entry_of.setdefault(key_of(j), j)
    appended = out_of_room = 0
    wanted = np.unique(want[change])
    for k in wanted:
        k = int(k)
        if k in entry_of:
            continue
        free = None
        for j in range(len(pal)):
            if key_of(j) == 0 and j not in entry_of.values():
                free = j
                break
        if free is None:
            out_of_room += 1
            continue
        pal[free] = ((k >> 24) & 255, (k >> 16) & 255, (k >> 8) & 255)
        alpha[free] = k & 255
        entry_of[k] = free
        appended += 1

    keys = want[change]
    lut_keys = np.array(sorted(entry_of), np.int64)
    lut_vals = np.array([entry_of[k] for k in lut_keys], np.int32)
    pos = np.clip(np.searchsorted(lut_keys, keys), 0, max(len(lut_keys) - 1, 0))
    mapped = np.where(lut_keys[pos] == keys, lut_vals[pos], -1)
    keep = mapped >= 0
    out = idx.copy()
    out[change] = np.where(keep, mapped, idx[change]).astype(out.dtype)
    return out, int((keep & change[change]).sum()), appended, out_of_room


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sprites", default=str(ROOT / "ios" / "WebGame" / "sprites"))
    ap.add_argument("--masks", default=str(MASK_DEFAULT), help="material-ID mask npz (--fixture output)")
    ap.add_argument("--id-dir", help="a bake_sprites --id-only output's _tiles_id directory")
    ap.add_argument("--fixture", help="write the test fixture (masks from --id-dir, the silver core "
                                      "predicted from --pre, the pre-fix core from --old-rev) to this "
                                      "path and exit")
    ap.add_argument("--pre", help="pre-recolour frame directory (default: --pre-rev from git)")
    ap.add_argument("--pre-rev", default="7b52f00e^")
    ap.add_argument("--old", help="pre-fix frame directory (default: --old-rev from git)")
    ap.add_argument("--old-rev", default="9dd832ad",
                    help="the partial recolour the test counts finished frames against")
    ap.add_argument("--report", action="store_true", help="report only (the default; --write applies)")
    ap.add_argument("--write", action="store_true", help="rewrite the sprites (default: report only)")
    ap.add_argument("--frames", help="comma-separated name fragments to limit the run")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    sprites = Path(a.sprites)
    if a.fixture:
        if not a.id_dir:
            sys.exit("--fixture needs --id-dir (the material-ID tiles)")
        masks = masks_from_id_dir(a.id_dir)
        pre_dir = Path(a.pre) if a.pre else ROOT / "art" / "out" / "_axe_pre"
        if not a.pre and not (pre_dir.exists() and len(list(pre_dir.glob("berserker_blue_*.png"))) == 368):
            print(f"extracting {a.pre_rev} -> {pre_dir}")
            git_sprites(a.pre_rev, pre_dir)
        old_dir = Path(a.old) if a.old else ROOT / "art" / "out" / "_axe_old"
        if not a.old and not (old_dir.exists() and len(list(old_dir.glob("berserker_blue_*.png"))) == 368):
            print(f"extracting {a.old_rev} -> {old_dir}")
            git_sprites(a.old_rev, old_dir)
        pred = {}
        old = {}
        for n, m in masks.items():
            pre = np.asarray(Image.open(pre_dir / n).convert("RGBA"))
            core, _ = C.head_core(pre[..., :3].astype(np.float32), pre[..., 3].astype(np.float32), m)
            pred[n] = np.zeros(3, np.float32) if core is None else C.map_rgb(core)
            before = np.asarray(Image.open(old_dir / n).convert("RGBA"))
            core, _ = C.head_core(before[..., :3].astype(np.float32), before[..., 3].astype(np.float32), m)
            old[n] = np.zeros(3, np.float32) if core is None else core
        num = save_masks(a.fixture, masks, pred, old)
        print(f"wrote {num} masks + predicted silver cores + pre-fix cores -> {a.fixture}")
        return 0

    masks = load_masks(a.masks)
    pre_dir = Path(a.pre) if a.pre else ROOT / "art" / "out" / "_axe_pre"
    if not a.pre and not (pre_dir.exists() and len(list(pre_dir.glob("berserker_blue_*.png"))) == 368):
        print(f"extracting {a.pre_rev} -> {pre_dir}")
        git_sprites(a.pre_rev, pre_dir)

    names = sorted(p.name for p in sprites.glob("berserker_blue_*.png"))
    if a.frames:
        want = [w for w in a.frames.split(",") if w]
        names = [n for n in names if any(w in n for w in want)]
    missing = [n for n in names if n not in masks]
    if missing:
        sys.exit(f"{len(missing)} sprites have no ID mask, e.g. {missing[:3]}; rebuild --masks")
    if not names:
        sys.exit(f"no berserker sprites in {sprites}")

    rows, changed = [], 0
    for n in names:
        im = Image.open(sprites / n)
        if im.mode != "P":
            sys.exit(f"{n}: expected a P-mode palette PNG, got {im.mode}")
        pal, alpha = palette_rgba(im)
        idx = np.array(im)
        rgba = np.asarray(im.convert("RGBA"))
        pre = np.asarray(Image.open(pre_dir / n).convert("RGBA"))
        mask = masks[n]
        if mask.shape != idx.shape:
            sys.exit(f"{n}: mask {mask.shape} vs sprite {idx.shape}")
        core, ncore = C.head_core(rgba[..., :3].astype(np.float32), rgba[..., 3].astype(np.float32), mask)
        pre_core, _ = C.head_core(pre[..., :3].astype(np.float32), pre[..., 3].astype(np.float32), mask)
        pred = None if pre_core is None else C.map_rgb(pre_core)
        todo = C.is_unfinished(pred, core) if pred is not None else False
        px = app = oor = 0
        if todo:
            idx, px, app, oor = recolour_pixels(idx, pal, alpha, pre, mask)
            if px and a.write:
                out = Image.fromarray(idx, "P")
                out.putpalette(pal.reshape(-1).tolist())
                out.info["transparency"] = bytes(alpha) if len(alpha) > 1 else int(alpha[0])
                out.save(sprites / n)
            changed += int(px > 0)
        rows.append((n, ncore, None if core is None else tuple(int(round(float(x))) for x in core),
                     None if pred is None else tuple(int(round(float(x))) for x in pred),
                     None if core is None else round(float((pred - core).mean()), 1),
                     todo, px, app, oor))

    if not a.quiet:
        print(f"{'frame':<30} {'core px':>7} {'core':>16} {'map(pre)':>16} {'darker':>7}  {'action':<10}")
        for n, ncore, core, pred, dk, todo, px, app, oor in rows:
            act = "left" if not todo else ("recolour" if px else "no px")
            print(f"{n[:-4]:<30} {ncore:7d} {str(core):>16} {str(pred):>16} {('' if dk is None else f'{dk:7.1f}'):>7}"
                  f"  {act:<10} {px:4d} px  +{app} palette")
    vis = [r for r in rows if r[1] > 0]
    silent = len(rows) - len(vis)
    still = sum(1 for r in rows if r[5])
    print(f"== {len(rows)} frames: {len(vis)} with a visible head ({len(vis) - still} silver, {still} to do),"
          f" {silent} with none; {changed} recoloured{'' if a.write else ' (report only; pass --write)'}")
    oor = sum(r[8] for r in rows)
    if oor:
        print(f"== WARNING {oor} head colours had no free palette entry")
    return 0


if __name__ == "__main__":
    sys.exit(main())
