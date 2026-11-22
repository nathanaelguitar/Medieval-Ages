#!/usr/bin/env python3
"""Post-process bake_ship.py tiles (generic copy of post_ship.py: durations and the note come from the model via tiles.json) into game sprites (system python, needs Pillow + numpy).

    python3 art/pipeline/post_ship_sail.py --tiles art/out/longboat/_tiles --out art/out/longboat

For every (state, direction) the tiles of ALL frames and BOTH teams (with the contact shadow composited under them) are cropped to
the union of their opaque pixels plus a small margin, so an animation keeps one size and one anchor, then reduced by the bake's
supersample with Lanczos. Writes out/sprites/longboat_<team>_<clip>_d<dir>_<frame>.png and out/sprites/manifest_snippet.json in the
schema of sprites_post.py (installable with install_unit_sprites.py): per frame {file, w, h, fill, fp_w, fp_cx, fp_cy}, per clip
{group: animation, frames, files, clip, duration, fps, team, dir}, plus a 'longboat' header.

fp_w is the hull length in sprite pixels (a disc the same size from every direction, like the units), fp_cx/fp_cy the hull centre
on the water line. The game scales a frame by targetW / fp_w.
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageFilter

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ship_sail_js as SJ  # noqa: E402



def shadowed(tile, shadow, opacity, blur):
    sh = Image.open(shadow).convert("RGBA").getchannel("A")
    if blur > 0:
        sh = sh.filter(ImageFilter.GaussianBlur(blur))
    a = (np.asarray(sh, dtype=np.float32) * opacity).clip(0, 255).astype(np.uint8)
    layer = np.zeros(a.shape + (4,), dtype=np.uint8)
    layer[..., 3] = a
    out = Image.fromarray(layer, "RGBA")
    out.alpha_composite(Image.open(tile).convert("RGBA"))
    return out


def platform_px(meta, platforms):
    """Slot positions (model units) -> sprite px offsets from the anchor, per heading, in the bake's camera (same maths as post_cog.py)."""
    import math
    yr, pr = math.radians(meta["yaw0"]), math.radians(meta["pitch"])
    right = np.array([math.cos(yr), -math.sin(yr), 0.0])
    fwd = np.array([math.sin(yr), math.cos(yr), 0.0])
    view = fwd * math.cos(pr) - np.array([0, 0, 1.0]) * math.sin(pr)
    up = np.cross(right, view)
    up /= np.linalg.norm(up)
    out = {}
    for name, pts in platforms.items():
        per = {}
        for k in range(meta["dirs"]):
            yaw = math.radians(360.0 / meta["dirs"] * k)
            c, s_ = math.cos(yaw), math.sin(yaw)
            per[f"d{k}"] = [[round(float(np.array([c * x - s_ * y, s_ * x + c * y, z]) @ right) * meta["ppu"], 1),
                             round(-float(np.array([c * x - s_ * y, s_ * x + c * y, z]) @ up) * meta["ppu"], 1)] for x, y, z in pts]
        out[name] = per
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tiles", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shadow-opacity", type=float, default=0.42)
    ap.add_argument("--shadow-blur", type=float, default=1.2, help="pixels at the supersampled size")
    ap.add_argument("--margin", type=int, default=2, help="final pixels")
    ap.add_argument("--platforms", help="python file with platforms() -> {name: [(x, y, z)]} (model units) and CAPACITY: adds platforms + capacity to the header")
    ap.add_argument("--contrast", type=float, default=0.0)
    ap.add_argument("--saturation", type=float, default=1.0)
    a = ap.parse_args()
    meta = json.load(open(os.path.join(a.tiles, "tiles.json")))
    ss, ppu, name = meta["ss"], meta["ppu"], meta["name"]
    out = os.path.join(a.out, "sprites")
    os.makedirs(out, exist_ok=True)
    groups = {}
    for t in meta["tiles"]:
        groups.setdefault((t["state"], t["dir"]), []).append(t)
    manifest, clips = {}, {}
    hull_px = round(meta["hull_units"] * ppu, 2)
    for (state, d), tiles in sorted(groups.items()):
        comp = {}
        x0 = y0 = 10 ** 9
        x1 = y1 = -1
        for t in tiles:
            im = shadowed(os.path.join(a.tiles, t["file"]), os.path.join(a.tiles, t["shadow"]), a.shadow_opacity,
                          a.shadow_blur)
            comp[(t["team"], t["frame"])] = im
            bb = im.getchannel("A").point(lambda v: 255 if v > 3 else 0).getbbox()
            if bb:
                x0, y0, x1, y1 = min(x0, bb[0]), min(y0, bb[1]), max(x1, bb[2]), max(y1, bb[3])
        m = a.margin * ss
        x0, y0 = max(x0 - m, 0), max(y0 - m, 0)
        W0, H0 = tiles[0]["w"], tiles[0]["h"]
        x1, y1 = min(x1 + m, W0), min(y1 + m, H0)
        # make the crop a multiple of the supersample so the reduction is exact
        cw = (x1 - x0) // ss * ss
        ch = (y1 - y0) // ss * ss
        for t in tiles:
            im = comp[(t["team"], t["frame"])].crop((x0, y0, x0 + cw, y0 + ch))
            small = im.resize((cw // ss, ch // ss), Image.LANCZOS)
            key = f"{name}_{t['team']}_{state}_d{d}"
            fn = f"{key}_{t['frame']}.png"
            small.save(os.path.join(out, fn))
            opaque = int((np.asarray(small.getchannel("A")) > 128).sum())
            fpcx = round(t["fp_cx"] - x0 / ss, 2)
            fpcy = round(t["fp_cy"] - y0 / ss, 2)
            manifest[f"{key}_{t['frame']}"] = {"file": fn, "w": cw // ss, "h": ch // ss,
                                               "fill": round(opaque / (small.width * small.height), 4),
                                               "fp_w": hull_px, "fp_cx": fpcx, "fp_cy": fpcy}
            if t.get("front"):          # runtime sails: what stands in front of the cloth (art/pipeline/ship_sail_js.py)
                fim = SJ.post_front(meta["extra"]["sail_js"], state, d, t["frame"], os.path.join(a.tiles, t["front"]), (x0, y0, cw, ch), ss, (fpcx, fpcy))
                if fim is not None:
                    fim.save(os.path.join(out, t["front"]))
                    manifest[f"{key}_{t['frame']}"]["front"] = t["front"]
            c = clips.setdefault(key, {"clip": state, "files": [], "team": t["team"], "dir": d})
            c["files"].append((t["frame"], fn))
    for key, c in clips.items():
        files = [fn for _, fn in sorted(c["files"])]
        dur = meta.get("durations", {}).get(c["clip"], 1.0)
        manifest[key] = {"group": "animation", "frames": len(files), "files": files, "clip": c["clip"], "duration": dur,
                         "fps": round(len(files) / dur, 3), "team": c["team"], "dir": c["dir"]}
        if len(files) == 1:
            manifest[key]["loop"] = False
    manifest[name] = {"group": "directional_unit", "kind": "ship", "dirs": meta["dirs"], "yaw0": meta["yaw0"], "pitch": meta["pitch"],
                      "teams": sorted({c["team"] for c in clips.values()}), "clips": sorted({c["clip"] for c in clips.values()}),
                      "key_format": f"{name}_<team>_<clip>_d<dir>[_<frame>]", "ppu": ppu, "hull_units": meta["hull_units"],
                      "hull_tiles": round(meta["hull_units"] / 6.36, 2), "fp_w": hull_px,
                      "note": meta.get("note", "")}
    if a.platforms:
        import runpy
        pm = runpy.run_path(a.platforms)
        plats = pm["platforms"]()
        manifest[name]["platforms"] = platform_px(meta, plats)
        manifest[name]["capacity"] = pm["CAPACITY"]
        assert sum(len(v) for v in plats.values()) == pm["CAPACITY"], "slot count differs from CAPACITY"
        manifest[name]["note"] += ("; platforms: per heading dK, sprite-px offsets [dx, dy] from the anchor (fp_cx, fp_cy) of the ground point under each deck slot "
                                   f"({', '.join(f'{k} {len(v)}' for k, v in plats.items())}; capacity {pm['CAPACITY']}); scale them with targetW / fp_w")
    manifest[name].update(meta.get("extra", {}))      # runtime-sail anchors (sail_js)
    with open(os.path.join(a.out, "sprites", "manifest_snippet.json"), "w") as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"wrote {len(manifest)} manifest entries, {sum(len(c['files']) for c in clips.values())} sprites -> {out}")


if __name__ == "__main__":
    main()
