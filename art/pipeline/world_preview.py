#!/usr/bin/env python3
"""Paint the baked overworld bundle as a stylized medieval map (PNG previews).

Reads only the bundle (art/source/world_out), so it also validates the file format.
    preview_overworld.png   whole map
    preview_fr_en.png       France + England crop, larger scale
    preview_lanes.png       sea lanes + ports on the same crop
Needs numpy + pillow.
"""
import argparse, json, math, os, sys, zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PAL = {
    0: (96, 140, 168),    # sea
    1: (128, 170, 190),   # coast shallows
    2: (104, 160, 196),   # lake
    3: (214, 205, 150),   # plains (parchment)
    4: (120, 150, 88),    # forest
    5: (186, 168, 108),   # hills
    6: (150, 128, 100),   # mountains
    7: (236, 234, 226),   # snow
    255: (58, 52, 44),    # void
}


def load(bundle):
    man = json.load(open(os.path.join(bundle, "manifest.json"), encoding="utf-8"))
    W, H = man["grid"]["width"], man["grid"]["height"]
    L = {}
    for k, m in man["layers"].items():
        if k == "lanes":
            continue
        L[k] = np.frombuffer(zlib.decompress(open(os.path.join(bundle, m["file"]), "rb").read()), np.uint8).reshape(H, W)
    L["elev"] = np.cumsum(L["elev"].astype(np.int64), axis=1).astype(np.uint8)
    nodes = json.load(open(os.path.join(bundle, "nodes.json"), encoding="utf-8"))
    geo = json.load(open(os.path.join(bundle, "geo.json"), encoding="utf-8"))
    lb = zlib.decompress(open(os.path.join(bundle, "lanes.z"), "rb").read())
    nv, ne = (int(v) for v in np.frombuffer(lb[:4], "<u2"))   # python ints: uint16 scalars overflow in the slice maths
    verts = np.frombuffer(lb[4:4 + nv * 4], "<u2").reshape(-1, 2)
    edges = np.frombuffer(lb[4 + nv * 4:4 + nv * 4 + ne * 4], "<u2").reshape(-1, 2)
    return man, L, nodes, geo, verts, edges


def font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default(sz)


def base_rgb(L):
    t = L["terrain"]
    H, W = t.shape
    rgb = np.zeros((H, W, 3), np.float32)
    for k, c in PAL.items():
        rgb[t == k] = c
    # plains: gentle green/parchment variation from elevation
    rng = np.random.default_rng(7)
    noise = rng.standard_normal((H, W)).astype(np.float32)
    rgb[t == 3] += noise[t == 3][:, None] * 4
    # hillshade from elevation (metres), light from the north-west
    m = 4800.0 * (L["elev"].astype(np.float32) / 255.0) ** 2
    gy, gx = np.gradient(m)
    shade = np.clip(1.0 + (-(gx) - gy) / 900.0, 0.78, 1.22)
    land = (t >= 3) & (t != 255)
    rgb[land] *= shade[land][:, None]
    # deep sea darkens a little away from the coast
    return np.clip(rgb, 0, 255).astype(np.uint8)


def render(man, L, nodes, geo, verts, edges, crop, scale, labels_top, lanes=False, seed=3):
    x0, y0, x1, y1 = crop
    t = L["terrain"]
    rgb = base_rgb(L)[y0:y1, x0:x1]
    h, w = rgb.shape[:2]
    img = Image.fromarray(rgb).resize((w * scale, h * scale), Image.BICUBIC)
    d = ImageDraw.Draw(img, "RGBA")
    rng = np.random.default_rng(seed)
    S = scale
    X = lambda cx: (cx - x0) * S
    Y = lambda cy: (cy - y0) * S
    # glyphs
    if S >= 4:
        for cy in range(y0, y1):
            for cx in range(x0, x1):
                c = t[cy, cx]
                if c == 4:
                    for _ in range(2):
                        px = X(cx) + rng.random() * S; py = Y(cy) + rng.random() * S
                        r = S * 0.22
                        d.polygon([(px, py - r * 1.3), (px - r, py + r * 0.7), (px + r, py + r * 0.7)], fill=(58, 96, 52, 220))
                elif c == 5 and rng.random() < 0.55:
                    px = X(cx) + S * 0.5; py = Y(cy) + S * 0.6; r = S * 0.34
                    d.arc([px - r, py - r, px + r, py + r], 200, 340, fill=(120, 96, 52, 220), width=max(1, S // 6))
                elif c in (6, 7):
                    px = X(cx) + S * 0.5; py = Y(cy) + S * 0.55; r = S * (0.42 if c == 6 else 0.5)
                    d.polygon([(px, py - r), (px - r, py + r * 0.6), (px + r, py + r * 0.6)], fill=(104, 86, 66, 235), outline=(60, 48, 38, 255))
                    d.polygon([(px, py - r), (px - r * 0.35, py - r * 0.35), (px + r * 0.35, py - r * 0.35)], fill=(250, 250, 246, 255))
    # kingdom borders
    reg = L["region"]
    bcol = (110, 40, 36, 150)
    for cy in range(y0, y1 - 1):
        for cx in range(x0, x1 - 1):
            a = reg[cy, cx]
            if a == 0:
                continue
            if reg[cy, cx + 1] not in (0, a):
                d.line([(X(cx + 1), Y(cy)), (X(cx + 1), Y(cy + 1))], fill=bcol, width=max(1, S // 4))
            if reg[cy + 1, cx] not in (0, a):
                d.line([(X(cx), Y(cy + 1)), (X(cx + 1), Y(cy + 1))], fill=bcol, width=max(1, S // 4))
    # lakes + rivers
    for lk in geo["lakes"]:
        p = np.array(lk["p"], float).reshape(-1, 2) / 4
        d.polygon([(X(a), Y(b)) for a, b in p], fill=(100, 156, 196, 255), outline=(70, 120, 170, 255))
    for rv in geo["rivers"]:
        p = np.array(rv["p"], float).reshape(-1, 2) / 4
        if p[:, 0].max() < x0 or p[:, 0].min() > x1 or p[:, 1].max() < y0 or p[:, 1].min() > y1:
            continue
        d.line([(X(a), Y(b)) for a, b in p], fill=(64, 122, 190, 255), width=max(1, S // 3) if rv["m"] else max(1, S // 6), joint="curve")
    if lanes:
        for a, b in edges:
            xa, ya = verts[a]; xb, yb = verts[b]
            d.line([(X(xa + .5), Y(ya + .5)), (X(xb + .5), Y(yb + .5))], fill=(255, 255, 255, 150), width=max(1, S // 5))
        for xv, yv in verts:
            d.ellipse([X(xv + .5) - 1, Y(yv + .5) - 1, X(xv + .5) + 1, Y(yv + .5) + 1], fill=(255, 255, 255, 220))
    # nodes
    ns = [n for n in nodes["nodes"] if x0 <= n["x"] < x1 and y0 <= n["y"] < y1]
    rad = {1: 0.9, 2: 0.7, 3: 0.55, 4: 0.42}
    for n in ns:
        r = max(2, S * rad[n["t"]] * 0.9)
        px, py = X(n["x"] + .5), Y(n["y"] + .5)
        d.ellipse([px - r, py - r, px + r, py + r], fill=(176, 36, 32, 255), outline=(250, 240, 220, 255), width=max(1, S // 5))
        if n["port"]:
            rr = r + max(2, S * 0.25)
            d.ellipse([px - rr, py - rr, px + rr, py + rr], outline=(30, 80, 160, 255), width=max(1, S // 6))
    top = sorted(ns, key=lambda n: (n["t"], -n["pop"], n["n"]))[:labels_top]
    f = font(max(9, int(S * 1.9)) if S >= 4 else 11)
    for n in top:
        px, py = X(n["x"] + .5), Y(n["y"] + .5)
        tx, ty = px + max(3, S * 0.6), py - f.size * 0.6
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            d.text((tx + ox, ty + oy), n["n"], font=f, fill=(250, 244, 226, 255))
        d.text((tx, ty), n["n"], font=f, fill=(48, 30, 20, 255))
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from world_bake import Lcc, LCC
    man, L, nodes, geo, verts, edges = load(a.bundle)
    g = man["grid"]; W, H = g["width"], g["height"]
    proj = Lcc(**LCC)

    def cell(lon, lat):
        x, y = proj.fwd(lon, lat)
        return (x - g["x0_km"]) / g["cell_km"], (g["ytop_km"] - y) / g["cell_km"]

    pts = [cell(lo, la) for lo in (-6, 9) for la in (43, 56)] + [cell(0, 43), cell(0, 56), cell(-6, 50), cell(9, 50)]
    cx0 = int(max(0, math.floor(min(p[0] for p in pts)))); cx1 = int(min(W, math.ceil(max(p[0] for p in pts))))
    cy0 = int(max(0, math.floor(min(p[1] for p in pts)))); cy1 = int(min(H, math.ceil(max(p[1] for p in pts))))
    os.makedirs(a.out, exist_ok=True)
    render(man, L, nodes, geo, verts, edges, (0, 0, W, H), 3, 40).save(os.path.join(a.out, "preview_overworld.png"), optimize=True)
    render(man, L, nodes, geo, verts, edges, (cx0, cy0, cx1, cy1), 8, 70).save(os.path.join(a.out, "preview_fr_en.png"), optimize=True)
    render(man, L, nodes, geo, verts, edges, (cx0, cy0, cx1, cy1), 6, 25, lanes=True).save(os.path.join(a.out, "preview_lanes.png"), optimize=True)
    # the east frontier: last ~110 columns, Baltic to the Balkans
    ey0 = int(max(0, math.floor(cell(30, 57)[1]))); ey1 = int(min(H, math.ceil(cell(23, 41)[1])))
    render(man, L, nodes, geo, verts, edges, (max(0, W - 110), ey0, W, ey1), 8, 40).save(os.path.join(a.out, "preview_east_edge.png"), optimize=True)
    print("previews written to", a.out, "crop", (cx0, cy0, cx1, cy1))


if __name__ == "__main__":
    main()
