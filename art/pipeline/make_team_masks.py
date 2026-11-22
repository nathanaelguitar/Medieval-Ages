#!/usr/bin/env python3
"""Derive team-colour masks from a baked blue + red sprite pair (runtime tinting, Castle Age step 2).

    python3 art/pipeline/make_team_masks.py knight                 # one unit, after install_unit_sprites.py
    python3 art/pipeline/make_team_masks.py knight --prune         # ... and delete its baked red set
    python3 art/pipeline/make_team_masks.py --all [--prune]        # every unit/building with a red set
    python3 art/pipeline/make_team_masks.py med_castle             # a single-image building (<key>_red.png)
    python3 art/pipeline/make_team_masks.py archer --preview DIR   # sheets: blue | red | tinted | mask

How the game tints (index.html, tintPatch). No getImageData: file:// taints every canvas on the
phone. Only the frame's cloth box is tinted, into a small patch drawn over the base frame:
  1. the base, drawn 4 times so its anti-aliased edge is (nearly) opaque;
  2. a neutral grey filled with globalCompositeOperation 'color': the box turns grey at its own
     luminance L (W3C Lum = .3R + .59G + .11B), so the blue's hue and chroma are gone;
  3. the team fill c with 'overlay': on a grey backdrop overlay is 2*L*c below L = .5 and a screen
     above it, so the cloth comes out proportional to its own shading;
  4. the mask, then that box 'source-in' (the patch takes the mask's alpha), then the base
     'destination-in'. Unit masks cover only opaque pixels, so the patch drawn over the frame adds
     no coverage; a building (the castle's soft-edged flags) instead gets a whole tinted copy, the
     patch laid on the base 'source-atop' (alpha exactly the base's).
Verified in WebKit (Playwright, Linux) and Chromium against a file:// page: identical to the
formulas simulated here to ~1/255, alpha exact, no exceptions with tainted canvases.
A plain 'color' blend (the first plan) cannot match the baked red: it gives every cloth pixel the
same chroma, and the blue texture is a muted navy with a third of the red texture's chroma, so the
best 'color' fill is a pinkish brown.

The mask: team cloth is where the base pixel has the blue cloth's hue and the red bake moved it the
cloth's way (median blue -> median red a*b*) to a pixel of the red cloth's hue. Steel, skin, wood and
the gold charges are the same in both bakes (only Cycles noise differs) and stay out, and so do
blue-grey steel highlights and cream panels that only caught a warm bounce in the red render.
Strongly saturated cloth-blue base pixels are cloth whatever the red bake shows (TRELLIS painted a
few patches differently per colour). Ramps give a soft edge; lone pixels are dropped.

Output, in ios/WebGame/sprites/:
  masks/<set>_<clip>_d<dir>.png   one strip per clip and facing: each frame's cloth box, cropped and
                                  packed left to right (manifest "bb": [fx, fy, w, h, strip x] per
                                  frame, zeros when a frame has no cloth); alpha-only 4-bit palette
                                  PNG (16 alpha levels, the colour is unused)
  masks/<key>.png                 single-image buildings (med_castle)
  manifest_masks.js               window.PE_TEAM_MASKS, merged per set (other sets are kept)
Per set, it also fits the overlay fill that best reproduces the baked red (the blends are simulated
here with the W3C formulas) and stores it as tint.red, so the runtime matches today's red.

--prune deletes the red PNGs and drops their entries from manifest_<set>.js (the bake stays in git
history and in art/out). Without --prune the baked set stays, and the runtime still prefers the mask.

After adding or removing files, re-run CMake with the OE_BUNDLE_ID/OE_DEVELOPMENT_TEAM flags: the app
bundle's file list is globbed at configure time.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SPRITES = ROOT / "ios" / "WebGame" / "sprites"
MANIFEST = "manifest_masks.js"
LEVELS = 16          # alpha levels kept in a mask (4-bit palette PNG)
GREY = 0.5           # the neutral fill of pass 1 (any grey works: 'color' keeps only its hue/sat)


# ---------------------------------------------------------------- colour maths
def lab(rgb):
    """CIELAB L*, a*, b* of sRGB values in 0..1 (D65)."""
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((np.maximum(rgb, 0) + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]],
                 np.float32)
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883], np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def lab_ab(rgb):
    """CIELAB a*, b* of sRGB values in 0..1 (D65)."""
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]],
                 np.float32)
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883], np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def lum(c):
    return c[..., 0] * 0.3 + c[..., 1] * 0.59 + c[..., 2] * 0.11


def clip_color(c):
    l = lum(c)[..., None]
    n = c.min(-1, keepdims=True)
    x = c.max(-1, keepdims=True)
    c = np.where(n < 0, l + (c - l) * l / np.maximum(l - n, 1e-6), c)
    c = np.where(x > 1, l + (c - l) * (1 - l) / np.maximum(x - l, 1e-6), c)
    return c


def blend_color(backdrop, source):
    """W3C 'color': SetLum(source, Lum(backdrop))."""
    d = lum(backdrop) - lum(source)
    return clip_color(source + d[..., None])


def blend_overlay(backdrop, source):
    """W3C 'overlay' (separable): HardLight(source, backdrop)."""
    b, s = backdrop, source
    return np.where(b <= 0.5, 2 * b * s, 1 - 2 * (1 - b) * (1 - s))


def mix(dst, layer, m):
    return dst * (1 - m[..., None]) + layer * m[..., None]


def blend_screen(backdrop, source):
    return 1 - (1 - backdrop) * (1 - source)


def blend_dodge(backdrop, source):
    """W3C 'color-dodge' (separable): min(1, Cb / (1 - Cs)), 0 where Cb is 0."""
    return np.where(backdrop <= 0, 0, np.minimum(1, backdrop / np.maximum(1 - source, 1e-6)))


def recipe(rc):
    """A team colour's recipe as arrays: (fill, lift, dodge grey). rc is {"fill", "lift", "dodge"}
    of #rrggbb strings (lift and dodge optional), or a bare fill."""
    if isinstance(rc, dict):
        z = np.zeros(3, np.float32)
        return (hexrgb(rc["fill"]), hexrgb(rc["lift"]) if rc.get("lift") else z,
                hexrgb(rc["dodge"]) if rc.get("dodge") else z)
    return np.asarray(rc, np.float32), np.zeros(3, np.float32), np.zeros(3, np.float32)


def apply_recipe(c, fill, lift, dodge):
    """The runtime passes on RGB c: grey at its own luminance ('color' with a neutral grey), then
    'screen' with the lift, 'overlay' with the fill and 'color-dodge' with the dodge grey."""
    full = lambda v: np.broadcast_to(np.asarray(v, np.float32), c.shape)
    t = blend_color(c, full([GREY] * 3))
    t = blend_screen(t, full(lift))
    t = blend_overlay(t, full(fill))
    return blend_dodge(t, full(dodge))


def tint(base, mask, rc, mode="recipe"):
    """What the runtime draws: base RGBA (0..1), mask (0..1) and a recipe (see recipe()). The
    runtime tints the whole cloth box at full strength and lays that patch over the base through
    the mask's alpha, so a partial mask is a linear mix. mode 'color': a plain 'color' blend."""
    out = base.copy()
    c = base[..., :3]
    if mode == "color":
        t = blend_color(c, np.broadcast_to(np.asarray(rc, np.float32), c.shape))
    else:
        t = apply_recipe(c, *recipe(rc))
    out[..., :3] = mix(c, t, mask)
    return out


def bbox(q):
    """[x, y, w, h] of the non-zero mask grown by 1px (inside the frame), or None. The empty rim
    keeps the scaled patch's filtering from smearing its edge texels."""
    ys, xs = np.nonzero(q)
    if not len(ys):
        return None
    x0, y0 = max(int(xs.min()) - 1, 0), max(int(ys.min()) - 1, 0)
    x1, y1 = min(int(xs.max()) + 2, q.shape[1]), min(int(ys.max()) + 2, q.shape[0])
    return [x0, y0, x1 - x0, y1 - y0]


def pack(qs):
    """Pack the masks' boxes left to right in one strip. Returns (strip, [[fx, fy, w, h, sx]]), an
    all-zero row for a frame without cloth (the runtime draws that frame untinted)."""
    boxes, x = [], 0
    for q in qs:
        b = bbox(q)
        boxes.append([0, 0, 0, 0, 0] if b is None else b + [x])
        if b:
            x += b[2] + 1                       # 1px gap: no bleed under filtering
    h = max([b[3] for b in boxes] + [1])
    strip = np.zeros((h, max(x, 1)), np.uint8)
    for q, b in zip(qs, boxes):
        if b[2]:
            strip[:b[3], b[4]:b[4] + b[2]] = q[b[1]:b[1] + b[3], b[0]:b[0] + b[2]]
    return strip, boxes


def hexrgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


def rgbhex(v):
    return "#%02x%02x%02x" % tuple(int(round(float(x) * 255)) for x in np.clip(v, 0, 1))


# ---------------------------------------------------------------- masks
def cloth_dirs(pairs, min_shift=30.0):
    """The set's cloth shift: unit vector of (median red - median blue) in a*b*, and the red
    cloth's own hue direction. pairs: [(blue, red)] RGBA frames (a sample is enough)."""
    ab_b, ab_r = [], []
    for fb, fr in pairs:
        A, B = lab_ab(fb[..., :3]), lab_ab(fr[..., :3])
        ok = (np.linalg.norm(A - B, axis=-1) > min_shift) & (np.minimum(fb[..., 3], fr[..., 3]) > 0.9)
        ab_b.append(A[ok])
        ab_r.append(B[ok])
    ab_b, ab_r = np.concatenate(ab_b), np.concatenate(ab_r)
    if len(ab_b) < 20:
        sys.exit("too few differing pixels (try --min-shift 8 for a dark, low-chroma cloth such as a tartan): are the two sets really different team colours?")
    mb, mr = np.median(ab_b, 0), np.median(ab_r, 0)
    u = (mr - mb) / np.linalg.norm(mr - mb)
    return u, mr / max(np.linalg.norm(mr), 1e-6), mb / max(np.linalg.norm(mb), 1e-6)


def box3(x):
    p = np.pad(x, [(1, 1), (1, 1)] + [(0, 0)] * (x.ndim - 2), mode="edge")
    return sum(p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx]
               for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9


def gate_mask(blue, red, lo, hi, dirs, opaque=True):
    """Where the cloth may be (0..1): the chroma moved the set's cloth way (median blue -> median
    red in a*b*) and the red pixel has the red cloth's hue. Cycles noise and specular glints move
    chroma in random directions and stay out."""
    u, rh = dirs[:2]
    A, B = lab_ab(blue[..., :3]), lab_ab(red[..., :3])
    t = np.clip(((B - A) @ u - lo) / (hi - lo), 0, 1)
    g = t * t * (3 - 2 * t)
    nr = np.linalg.norm(B, axis=-1)
    g *= np.clip(((B @ rh) / np.maximum(nr, 1e-6) - 0.25) / 0.3, 0, 1) * np.clip((nr - 2) / 4, 0, 1)
    # ... and the base pixel has the base cloth's hue: team cloth in the blue set is blue, so a cream
    # panel that only picked up a warm bounce in the red bake stays out
    na = np.linalg.norm(A, axis=-1)
    g *= np.clip(((A @ dirs[2]) / np.maximum(na, 1e-6) - 0.35) / 0.3, 0, 1) * np.clip((na - 2) / 4, 0, 1)
    # Strongly saturated base pixels of the cloth's own hue are team cloth whatever the red bake
    # shows (TRELLIS painted a few patches differently per colour, e.g. a grey strip in the red
    # man-at-arms where the blue one has team blue). Blue-grey steel highlights stay under 18.
    cb = (A @ dirs[2]) / np.maximum(na, 1e-6)
    g = np.maximum(g, np.clip((na - 18) / 8, 0, 1) * np.clip((cb - 0.8) / 0.1, 0, 1))
    g = np.minimum(g, np.clip(box3(g) * 2.2, 0, 1))      # lone pixels out
    # Units: a patch drawn over the frame would add coverage on a part-transparent edge pixel, so
    # only (near-)opaque pixels are cloth (the untinted rim is sub-pixel on screen). Buildings are
    # tinted as a whole sprite copy (source-atop, exact alpha), so their soft cut-out edges count.
    a = np.minimum(blue[..., 3], red[..., 3])
    return g * (np.clip((a - 0.85) / 0.13, 0, 1) if opaque else np.clip((a - 0.08) / 0.2, 0, 1))


def strong_samples(fb, fr, dirs, rng, n=150):
    """Blue/red RGB pairs on unmistakable cloth (a strong shift the cloth's way, from a pixel of the
    blue cloth's own hue), for fitting the fill."""
    A = lab_ab(fb[..., :3])
    cos_b = (A @ dirs[2]) / np.maximum(np.linalg.norm(A, axis=-1), 1e-6)
    sel = np.flatnonzero(((gate_mask(fb, fr, 25, 35, dirs) > 0.9) & (cos_b > 0.8)).ravel())
    pick = rng.choice(sel, min(n, sel.size), replace=False) if sel.size else sel
    return fb[..., :3].reshape(-1, 3)[pick], fr[..., :3].reshape(-1, 3)[pick]


def frame_err(fb, fr, q, rc, old=None):
    """rms (0..255) over the opaque sprite: tinted vs baked red, untinted blue vs red, and (with old
    = (mask, recipe) as shipped before) the previous tint vs red."""
    op = np.minimum(fb[..., 3], fr[..., 3]) > 0.5
    if not op.any():
        return 0.0, 0.0, 0.0
    f = lambda x: float(np.sqrt(((x[op] - fr[..., :3][op]) ** 2).sum(-1).mean()) * 255)
    t = tint(fb, (q / (LEVELS - 1)).astype(np.float32), rc)[..., :3]
    o = f(tint(fb, (old[0] / (LEVELS - 1)).astype(np.float32), old[1])[..., :3]) if old else 0.0
    return f(t), f(fb[..., :3]), o


def old_recipe(e, ref):
    """The recipe a masks-manifest entry ships for colour ref (or None)."""
    if not e or ref not in e.get("tint", {}):
        return None
    rc = {"fill": e["tint"][ref]}
    for k in ("lift", "dodge"):
        if ref in e.get(k, {}):
            rc[k] = e[k][ref]
    return rc


def old_mask(e, clip_key, i, shape):
    """Frame i's mask as shipped before (quantized levels), from its strip, or None."""
    try:
        c = e["clips"][clip_key] if clip_key else e
        fx, fy, w, h, sx = c["bb"][i] if clip_key else c["bb"]
        st = np.asarray(Image.open(SPRITES / c["file"]).convert("RGBA"))[..., 3]
    except (KeyError, TypeError, FileNotFoundError, IndexError, ValueError):
        return None
    q = np.zeros(shape, np.uint8)
    if w:
        q[fy:fy + h, fx:fx + w] = np.round(st[:h, sx:sx + w] / 255 * (LEVELS - 1))
    return q


def set_recipe(entry, rc, ref):
    entry["tint"] = {ref: rc["fill"]}
    for k in ("lift", "dodge"):
        if k in rc:
            entry[k] = {ref: rc[k]}


def edge_extension(blue, m, dirs, px, na_lo, na_hi, partial):
    """Pixels within px of the cloth whose own colour is clearly the base cloth's hue: the
    anti-aliased rim of a pennon or flag, mixed with the background in the red image, fails the
    red-side tests but is plainly team blue in the base."""
    A = lab_ab(blue[..., :3])
    na = np.linalg.norm(A, axis=-1)
    cb = (A @ dirs[2]) / np.maximum(na, 1e-6)
    near = m > 0.5
    for _ in range(px):
        near = box3(near.astype(np.float32)) > 0
    a = blue[..., 3]
    e = near * np.clip((na - na_lo) / (na_hi - na_lo), 0, 1) * np.clip((cb - 0.6) / 0.2, 0, 1) * np.clip(a / 0.1, 0, 1)
    return e * (a < 0.97) if partial else e


def derive_mask(blue, red, lo, hi, dirs):
    """Unit team-cloth mask (0..1) from aligned blue/red RGBA frames (0..1): the gated cloth, its
    part-transparent pixels included, plus its blue anti-aliased rim (2px, strongly blue only, so
    a blue-grey steel spearhead next to a pennon stays out). The runtime cuts a unit's patch by the
    frame's alpha, so a rim pixel of alpha a gets the tint at a and a little extra coverage
    (a(1-a) at most) instead of a blue edge.
    (A per-pixel least-squares mask level was tried: it gave partial tints mid-cloth wherever the
    red bake is darker than the blue, and a half-tinted blue reads purple. Full tint on certain
    cloth, soft only at its edge, looks right.)"""
    m = gate_mask(blue, red, lo, hi, dirs, opaque=False)
    return np.maximum(m, edge_extension(blue, m, dirs, 2, 14, 22, partial=True))


def quantize(m):
    return np.round(m * (LEVELS - 1)).astype(np.uint8)


def save_mask(q, path):
    """Alpha-only 4-bit palette PNG: index i = black at alpha i/15."""
    im = Image.fromarray(q, "P")
    im.putpalette([0, 0, 0] * LEVELS)
    trn = bytes(int(round(i * 255 / (LEVELS - 1))) for i in range(LEVELS))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, optimize=True, bits=4, transparency=trn)


def rgba(path):
    return np.asarray(Image.open(path).convert("RGBA"), np.float32) / 255


# ---------------------------------------------------------------- fits
def fit_recipe(b, r):
    """The recipe (fill, lift, dodge) whose output distribution matches the baked red's: the
    quantiles of the blue pixels' luminance, run through the recipe, against the red's per-channel
    quantiles. A pixel-wise least-squares fit regresses to the mean (the red bake's folds and gloss
    do not line up pixel for pixel with the blue's) and gives a flat, dull red; matching the
    distributions keeps the baked contrast and saturation. The values are quantized to 8 bits, as
    the runtime's fill colours are. Coordinate descent from fill 50% grey, no lift, no dodge."""
    q = np.linspace(0.01, 0.99, 99)
    L = np.repeat(np.quantile(lum(b), q)[:, None], 3, 1)
    rq = np.stack([np.quantile(r[:, k], q) for k in range(3)], -1)
    P = np.array([.5, .5, .5, 0, 0, 0, 0], np.float32)          # fill rgb, lift rgb, dodge grey
    out = lambda P: apply_recipe_L(L, P[:3], P[3:6], np.full(3, P[6], np.float32))
    err = lambda P: float(((out(P) - rq) ** 2).sum(-1).mean())
    for step in (1 / 32, 1 / 128, 1 / 255):
        for _ in range(4):
            for k in range(7):
                vs = np.clip(P[k] + np.arange(-8, 9) * step, 0, 0.9 if k >= 3 else 1)
                es = []
                for v in vs:
                    Q = P.copy()
                    Q[k] = v
                    es.append(err(Q))
                P[k] = vs[int(np.argmin(es))]
    rc = {"fill": rgbhex(P[:3])}
    if (np.round(P[3:6] * 255) > 0).any():
        rc["lift"] = rgbhex(P[3:6])
    if round(float(P[6]) * 255) > 0:
        rc["dodge"] = rgbhex([P[6]] * 3)
    return rc


def fit_overlay(b, r):
    """Pixel-wise least-squares overlay fill (no lift or dodge): the CIELAB error of
    overlay(grey L, c) against the baked red, coordinate descent over the three channels."""
    L = np.repeat(lum(b)[:, None], 3, 1)
    rl = lab(r)
    c = np.full(3, 0.5, np.float32)
    err = lambda c: float(((lab(blend_overlay(L, c)) - rl) ** 2).sum(-1).mean())
    for step in (1 / 32, 1 / 128, 1 / 255):
        for _ in range(3):
            for ch in range(3):
                vs = np.clip(c[ch] + np.arange(-8, 9) * step, 0, 1)
                es = []
                for v in vs:
                    cc = c.copy()
                    cc[ch] = v
                    es.append(err(cc))
                c[ch] = vs[int(np.argmin(es))]
    return {"fill": rgbhex(c)}


def apply_recipe_L(L, fill, lift, dodge):
    """apply_recipe() on an already grey luminance L (fitting)."""
    t = blend_screen(L, np.broadcast_to(lift, L.shape))
    t = blend_overlay(t, np.broadcast_to(fill, L.shape))
    return blend_dodge(t, np.broadcast_to(dodge, L.shape))


def fit_color(b, r):
    """Best fill for a plain 'color' blend (kept for comparison in the report)."""
    import colorsys
    best = None
    for h in np.arange(-30, 30.1, 1.0):
        for s in np.arange(0.1, 1.001, 0.025):
            rgb = np.array(colorsys.hsv_to_rgb((h % 360) / 360, s, 0.8), np.float32)
            e = float(((blend_color(b, np.broadcast_to(rgb, b.shape)) - r) ** 2).sum(-1).mean())
            if best is None or e < best[0]:
                best = (e, rgb)
    return best[1]


def rms(b, r, rc, mode="recipe"):
    """(CIELAB dE, RGB rms 0..255) of the tinted blue pixels b against the baked red r."""
    t = tint(np.dstack([b[None], np.ones((1, len(b), 1), np.float32)]), np.ones((1, len(b)), np.float32),
             rc, mode)[0, :, :3]
    return (float(np.sqrt(((lab(t) - lab(r)) ** 2).sum(-1).mean())),
            float(np.sqrt(((t - r) ** 2).sum(-1).mean()) * 255))


def fit_report(name, b, r, ref, old=None):
    """The candidate recipes, fitted on unmistakable cloth: [least-squares overlay fill, quantile
    recipe (fill + lift + dodge)]. The caller keeps the one with the lower whole-sprite error."""
    if len(b) > 40000:
        pick = np.random.default_rng(2).choice(len(b), 40000, replace=False)
        b, r = b[pick], r[pick]
    cands = [fit_overlay(b, r), fit_recipe(b, r)]
    cc = fit_color(b, r)
    ec = rms(b, r, cc, "color")
    for rc in cands + ([old] if old else []):
        e = rms(b, r, rc)
        print(f"  {name}: {ref} {'previous' if rc is old else 'candidate'} {rc}: on cloth dE {e[0]:.1f}, rgb {e[1]:.1f}/255")
    print(f"  {name}: (plain 'color' {rgbhex(cc)}: dE {ec[0]:.1f}, rgb {ec[1]:.1f})")
    return cands, rgbhex(cc)


def pick(cands, errs, name):
    """The candidate with the lower mean whole-sprite error (errs: one list per candidate)."""
    m = [float(np.mean(e)) for e in errs]
    k = int(np.argmin(m))
    print(f"  {name}: whole-sprite rms per candidate {[round(x, 1) for x in m]} -> {cands[k]}")
    return cands[k]


# ---------------------------------------------------------------- manifests
def read_manifest_js(path):
    if not path.exists():
        return {}
    s = path.read_text()
    i = s.index("{}, {") + 4
    return json.loads(s[i:s.rindex("}") + 1])


def write_masks_manifest(data):
    body = json.dumps(data, indent=1, sort_keys=True)
    (SPRITES / MANIFEST).write_text(
        "/* Generated by art/pipeline/make_team_masks.py: team-colour masks for runtime tinting */\n"
        "window.PE_TEAM_MASKS = Object.assign(window.PE_TEAM_MASKS || {}, " + body + ");\n")


def write_unit_manifest(path, data, note):
    body = json.dumps(data, indent=1, sort_keys=True)
    lines = [ln for ln in path.read_text().split("\n") if ln.startswith("/*")]
    head = "\n".join(dict.fromkeys(lines + [f"/* {note} */"]))
    path.write_text(head + "\n"
                    "window.POCKET_EMPIRES_SPRITES = Object.assign(window.POCKET_EMPIRES_SPRITES || {}, "
                    f"{body});\n")


# ---------------------------------------------------------------- per set
def anim_groups(man, set_, base):
    pat = re.compile(rf"^{re.escape(set_)}_{base}_(.+)_d(\d+)$")
    for k, v in sorted(man.items()):
        mm = pat.match(k)
        if mm and isinstance(v, dict) and v.get("group") == "animation":
            yield k, mm.group(1), int(mm.group(2)), v


def do_unit(set_, a):
    mpath = SPRITES / f"manifest_{set_}.js"
    man = read_manifest_js(mpath)
    groups = list(anim_groups(man, set_, a.base))
    if not groups:
        sys.exit(f"{set_}: no '{a.base}' animation groups in manifest_{set_}.js")
    rfile = lambda f: f.replace(f"{set_}_{a.base}_", f"{set_}_{a.ref}_", 1)
    if not all((SPRITES / rfile(f)).exists() for _, _, _, v in groups for f in v["files"]):
        if read_manifest_js(SPRITES / MANIFEST).get(set_):
            print(f"{set_}: the {a.ref} set is already pruned; keeping its masks")
            return None
        sys.exit(f"{set_}: {a.ref} frames are missing; bake and install blue + {a.ref} first")
    # the cloth's colour shift, from a sample of frames (frame 0 of every group)
    dirs = cloth_dirs([(rgba(SPRITES / v["files"][0]), rgba(SPRITES / rfile(v["files"][0])))
                       for _, _, _, v in groups], a.min_shift)
    entry = {"base": a.base, "clips": {}}
    rng = np.random.default_rng(1)
    # pass 1: the fill, fitted on unmistakable cloth (a strong shift the cloth's way)
    sb, sr = [], []
    for k, clip, d, v in groups:
        for f in v["files"][::2]:
            fb, fr = rgba(SPRITES / f), rgba(SPRITES / rfile(f))
            if fb.shape != fr.shape:
                sys.exit(f"{f}: {a.base} {fb.shape} and {a.ref} {fr.shape} differ in size")
            b_, r_ = strong_samples(fb, fr, dirs, rng)
            sb.append(b_)
            sr.append(r_)
    prev = read_manifest_js(SPRITES / MANIFEST).get(set_)
    prc = old_recipe(prev, a.ref)
    cands, colc = fit_report(set_, np.concatenate(sb), np.concatenate(sr), a.ref, prc)
    # pass 2: the masks, and each candidate's whole-sprite error
    sheets, cerr, base_err = [], [[] for _ in cands], []
    nbytes = nframes = npx = 0
    for k, clip, d, v in groups:
        files = v["files"]
        frames = [rgba(SPRITES / f) for f in files]
        reds = [rgba(SPRITES / rfile(f)) for f in files]
        qs = []
        for i, (fb, fr) in enumerate(zip(frames, reds)):
            m = derive_mask(fb, fr, a.lo, a.hi, dirs)
            q = quantize(m)
            qs.append(q)
            oq = old_mask(prev, f"{clip}_d{d}", i, q.shape) if prc else None
            for k, c in enumerate(cands):
                e3 = frame_err(fb, fr, q, c, (oq, prc) if (k == 0 and oq is not None) else None)
                cerr[k].append(e3[0])
                if k == 0:
                    base_err.append(e3[1:])
            if a.preview and i == 0 and d in (1, 7):
                sheets.append((fb, fr, m))
        strip, boxes = pack(qs)
        out = SPRITES / "masks" / f"{set_}_{clip}_d{d}.png"
        save_mask(strip, out)
        nframes += len(frames)
        nbytes += out.stat().st_size
        npx += sum(b[2] * b[3] for b in boxes)
        entry["clips"][f"{clip}_d{d}"] = {"file": f"masks/{out.name}", "bb": boxes}
    rc = pick(cands, cerr, set_)
    err = np.column_stack([cerr[cands.index(rc)], np.array(base_err)])
    print(f"{set_}: {nframes} frames -> {len(entry['clips'])} mask strips, {nbytes / 1e6:.2f} MB; "
          f"tinted vs baked red, rms over the opaque sprite: {err[:, 0].mean():.1f}/255 "
          f"(untinted blue vs red: {err[:, 1].mean():.1f}" + (f"; as shipped before: {err[:, 2].mean():.1f}"
                                                             if err[:, 2].any() else "")
          + f"); cloth boxes {npx * 4 / 1e6:.1f} MB as RGBA (all frames tinted)")
    set_recipe(entry, rc, a.ref)
    entry["fit_rms"] = {a.ref: round(float(err[:, 0].mean()), 1)}
    if a.preview:
        write_preview(set_, sheets, rc, colc, a.preview)
    if a.prune:
        prune_unit(set_, man, mpath, a)
    return entry


def do_building(key, a):
    base, ref = SPRITES / f"{key}.png", SPRITES / f"{key}_{a.ref}.png"
    if not ref.exists():
        if read_manifest_js(SPRITES / MANIFEST).get(key):
            print(f"{key}: {ref.name} is already pruned; keeping its mask")
            return None
        sys.exit(f"{key}: no {ref.name} (and no manifest_{key}.js: not a unit set either)")
    fb, fr = rgba(base), rgba(ref)
    dirs = cloth_dirs([(fb, fr)], a.min_shift)
    b_, r_ = strong_samples(fb, fr, dirs, np.random.default_rng(1), 40000)
    prev = read_manifest_js(SPRITES / MANIFEST).get(key)
    prc = old_recipe(prev, a.ref)
    cands, colc = fit_report(key, b_, r_, a.ref, prc)
    m = gate_mask(fb, fr, a.lo, a.hi, dirs, opaque=False)
    # A cut-out building's soft edge (the flags' rim): next to the cloth, the base's own cloth hue
    # decides (3px; the castle's slate roofs are far below this chroma)
    m = np.maximum(m, edge_extension(fb, m, dirs, 3, 6, 12, partial=False))
    out = SPRITES / "masks" / f"{key}.png"
    q = quantize(m)
    oq = old_mask(prev, None, 0, q.shape) if prc else None
    rc = pick(cands, [[frame_err(fb, fr, q, c)[0]] for c in cands], key)
    strip, boxes = pack([q])
    save_mask(strip, out)
    e_t, e_b, e_p = frame_err(fb, fr, q, rc, (oq, prc) if oq is not None else None)
    e_o = e_t
    print(f"{key}: mask {out.stat().st_size / 1e3:.1f} KB, {int((m > 0.5).sum())} cloth px; tinted vs "
          f"baked red rms {e_t:.1f}/255 (untinted {e_b:.1f}" + (f"; as shipped before {e_p:.1f}" if e_p else "") + ")")
    if a.preview:
        write_preview(key, [(fb, fr, m)], rc, colc, a.preview)
    if a.prune:
        ref.unlink()
        for mf in SPRITES.glob("manifest_*.js"):
            if mf.name == MANIFEST:
                continue
            man = read_manifest_js(mf)
            k = f"{key}_{a.ref}"
            if k in man:
                del man[k]
                write_unit_manifest(mf, man, f"{k} pruned by make_team_masks.py: tinted at runtime")
        print(f"{key}: pruned {ref.name}")
    e = {"file": f"masks/{out.name}", "bb": boxes[0], "fit_rms": {a.ref: round(e_o, 1)}}
    set_recipe(e, rc, a.ref)
    return e


def prune_unit(set_, man, mpath, a):
    pre = f"{set_}_{a.ref}_"
    n = 0
    for p in SPRITES.glob(f"{pre}*.png"):
        p.unlink()
        n += 1
    keep = {}
    for k, v in man.items():
        if k.startswith(pre):
            continue
        if k == set_ and isinstance(v, dict) and "teams" in v:
            v = dict(v, teams=[t for t in v["teams"] if t != a.ref], tinted=[a.ref])
        keep[k] = v
    write_unit_manifest(mpath, keep, f"{a.ref} set pruned by make_team_masks.py: tinted at runtime "
                                     f"from {a.base} + masks/{set_}_*.png")
    print(f"{set_}: pruned {n} {a.ref} PNGs and their manifest entries")


def write_preview(name, sheets, rc, colc, outdir):
    """Rows of: blue | baked red | tinted (overlay recipe) | tinted (plain 'color') | mask."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    rows = []
    for fb, fr, m in sheets:
        q = (quantize(m) / (LEVELS - 1)).astype(np.float32)
        bg = np.array([0.36, 0.43, 0.27], np.float32)
        over = lambda x: x[..., :3] * x[..., 3:] + bg * (1 - x[..., 3:])
        rows.append(np.concatenate([over(fb), over(fr), over(tint(fb, q, rc)),
                                    over(tint(fb, q, hexrgb(colc), "color")),
                                    np.repeat(q[..., None], 3, -1)], 1))
    w = max(r.shape[1] for r in rows)
    rows = [np.pad(r, ((0, 0), (0, w - r.shape[1]), (0, 0))) for r in rows]
    im = Image.fromarray((np.concatenate(rows, 0).clip(0, 1) * 255).astype(np.uint8))
    if im.width < 1600:
        im = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
    im.save(outdir / f"{name}_masks.png")


def main():
    global SPRITES
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="*", help="unit sets (manifest_<set>.js) or building keys (<key>_red.png)")
    ap.add_argument("--all", action="store_true", help="every unit set and building that has a red set")
    ap.add_argument("--base", default="blue")
    ap.add_argument("--ref", default="red")
    ap.add_argument("--lo", type=float, default=4.0, help="a*b* shift where the mask starts")
    ap.add_argument("--hi", type=float, default=10.0, help="a*b* shift where the mask is full")
    ap.add_argument("--min-shift", type=float, default=30.0, help="a*b* shift that counts a pixel as cloth when estimating the cloth direction (lower for dark, low-chroma cloth)")
    ap.add_argument("--prune", action="store_true", help="delete the baked ref set once masked")
    ap.add_argument("--preview", help="directory for blue | red | tinted | mask sheets")
    ap.add_argument("--sprites", help="sprites directory (default ios/WebGame/sprites)")
    a = ap.parse_args()
    if a.sprites:
        SPRITES = Path(a.sprites).resolve()
    sets = list(a.sets)
    if a.all:
        for mf in sorted(SPRITES.glob("manifest_*.js")):
            s = mf.stem[len("manifest_"):]
            if s != "masks" and any(SPRITES.glob(f"{s}_{a.ref}_*.png")):
                sets.append(s)
        sets += [p.stem[:-len(a.ref) - 1] for p in sorted(SPRITES.glob(f"*_{a.ref}.png"))]
    if not sets:
        ap.error("name at least one set, or pass --all")
    data = read_manifest_js(SPRITES / MANIFEST)
    for s in dict.fromkeys(sets):
        e = do_unit(s, a) if (SPRITES / f"manifest_{s}.js").exists() else do_building(s, a)
        if e is not None:
            data[s] = e
            write_masks_manifest(data)
    files = list((SPRITES / "masks").glob("*.png"))
    print(f"masks/: {sum(p.stat().st_size for p in files) / 1e6:.2f} MB in {len(files)} files")


if __name__ == "__main__":
    main()
