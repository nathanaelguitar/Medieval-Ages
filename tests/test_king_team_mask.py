#!/usr/bin/env python3
"""The king's entry in sprites/manifest_masks.js (team-colour tinting, index.html teamAnim/tintRecipe).

No browser: every check reads the generated manifest the way the runtime does, plus the committed PNG
headers. A red king is the blue frame plus a mask patch over his cloth, so a missing or malformed entry
makes him draw untinted blue (index.html teamAnim falls back to the base frame when TMASK.king is null).

  python3 tests/test_king_team_mask.py

The entry was regenerated from the raw blue + red bake (work/king2/out_king_br) with
art/pipeline/make_team_masks.py; the strips it wrote are pixel-identical to sprites/masks/king_*.png.
Checks:
  a. TMASK.king exists, base is blue, tint.red is a hex fill (and any lift/dodge carries red);
  b. the manifest's clips are exactly the masks/king_<clip>_d<dir>.png strips, all present;
  c. every clip's bb has one box per blue frame (manifest_king.js), each box 5 ints,
     [0,0,0,0,0] when the frame has no cloth, otherwise inside the 300x300 frame and the strip,
     packed left to right with the generator's 1px gap, the strip width equal to the packing total.
"""
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "ios" / "WebGame"
SPRITES = WEB / "sprites"
FRAME_WH = 300
fails = []


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def js_object(path):
    """The JSON body of a generated `window.X = Object.assign(window.X || {}, {...});` file."""
    s = path.read_text()
    return json.loads(s[s.index("{}, {") + 4:s.rindex("}") + 1])


def png_size(path):
    """Width and height from the IHDR chunk, so the test needs no image library."""
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise ValueError(f"{path}: not a PNG")
    return struct.unpack(">II", head[16:24])


def main():
    masks = js_object(SPRITES / "manifest_masks.js")
    sprites = js_object(SPRITES / "manifest_king.js")
    strips = sorted(p.stem[len("king_"):] for p in (SPRITES / "masks").glob("king_*.png"))
    check(len(strips) == 24, f"24 king mask strips committed in masks/: {len(strips)}")

    # a. the entry itself
    k = masks.get("king")
    check(k is not None, "TMASK.king exists")
    if not k:
        print(f"\n{len(fails)} failure(s); cannot check the rest without the entry")
        sys.exit(1)
    check(k.get("base") == "blue", f"base is blue: {k.get('base')!r}")
    tint = k.get("tint") or {}
    is_rgb = lambda v: isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) is not None
    check(is_rgb(tint.get("red")), f"tint.red is the #rrggbb fill the runtime reads: {tint.get('red')!r}")
    for extra in ("lift", "dodge"):
        if extra in k:
            check(is_rgb((k[extra] or {}).get("red")), f"{extra}.red is a #rrggbb overlay: {(k[extra] or {}).get('red')!r}")
    check(not any(f in k for f in ("bb", "file")), "no building-style top-level bb/file (the king is a unit)")

    # b. clips: one per strip, no strays
    clips = k.get("clips") or {}
    check(sorted(clips) == strips, f"manifest clips are exactly the committed strips: "
                                   f"extra {sorted(set(clips) - set(strips))}, missing {sorted(set(strips) - set(clips))}")

    # c. boxes against the blue frames and the strip
    groups = {}
    for key, v in sprites.items():
        m = re.fullmatch(r"king_blue_(.+)_d(\d+)", key)
        if m and isinstance(v, dict) and v.get("group") == "animation":
            groups[f"{m.group(1)}_d{m.group(2)}"] = v
    check(len(groups) == 24, f"24 blue animation groups in manifest_king.js: {len(groups)}")
    total = zeros = 0
    nboxes = 0
    for clip in sorted(strips):
        e = clips.get(clip)
        if not e:
            continue
        bb, file = e.get("bb"), e.get("file", "")
        g = groups.get(clip)
        n = len(g["files"]) if g else -1
        have = len(bb) if isinstance(bb, list) else "no"
        check(isinstance(bb, list) and len(bb) == n, f"{clip}: {n} frames, bb has {have} boxes")
        check(file == f"masks/king_{clip}.png", f"{clip}: file is masks/king_{clip}.png: {file!r}")
        if not isinstance(bb, list):
            continue
        nboxes += len(bb)
        path = SPRITES / file
        if not path.exists():
            check(False, f"{clip}: strip {file} is missing")
            continue
        sw, sh = png_size(path)
        x, ok = 0, True
        for i, b in enumerate(bb):
            if not (isinstance(b, list) and len(b) == 5 and all(type(v) is int for v in b)):
                check(False, f"{clip} frame {i}: box is five ints: {b!r}")
                ok = False
                continue
            fx, fy, w, h, sx = b
            if not w and not h:
                if b != [0, 0, 0, 0, 0]:
                    check(False, f"{clip} frame {i}: a cloth-less frame must be [0,0,0,0,0]: {b}")
                    ok = False
                else:
                    zeros += 1
                continue
            if w <= 0 or h <= 0:
                check(False, f"{clip} frame {i}: empty box with a strip x: {b}")
                ok = False
                continue
            total += 1
            if sx != x:
                check(False, f"{clip} frame {i}: strip x {sx} but the pack puts it at {x}")
                ok = False
            x += w + 1
            if not (0 <= fx and 0 <= fy and fx + w <= FRAME_WH and fy + h <= FRAME_WH):
                check(False, f"{clip} frame {i}: box {b[:4]} outside the {FRAME_WH}x{FRAME_WH} frame")
                ok = False
            if h > sh:
                check(False, f"{clip} frame {i}: box height {h} taller than the strip ({sh})")
                ok = False
        check(x == sw, f"{clip}: strip is {sw} px wide, the boxes pack to {x}")
        check(ok, f"{clip}: every box is well formed and inside its frame")

    check(total > 250, f"most frames carry cloth: {total} of {nboxes}")
    print(f"cloth boxes {total}, cloth-less frames {zeros}")
    print(f"\n{len(fails)} failure(s)")
    sys.exit(1 if fails else 0)


main()
