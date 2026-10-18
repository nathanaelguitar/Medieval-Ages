#!/usr/bin/env python3
"""Derive team-colour masks from a baked blue + red sprite pair (runtime tinting, Castle Age step 2).

    python3 art/pipeline/make_team_masks.py knight                 # one unit, after install_unit_sprites.py
    python3 art/pipeline/make_team_masks.py knight --prune         # ... and delete its baked red set
    python3 art/pipeline/make_team_masks.py --all [--prune]        # every unit/building with a red set
    python3 art/pipeline/make_team_masks.py med_castle             # a single-image building (<key>_red.png)
    python3 art/pipeline/make_team_masks.py archer --preview DIR   # sheets: blue | red | tinted | mask

How the game tints (index.html, tintFrame). No getImageData: file:// taints every canvas on the
phone. The base frame (blue) is drawn, then two masked layers, each the mask filled with one colour
(`source-in`):
  1. a neutral grey with globalCompositeOperation 'color': the cloth becomes grey at its own
     luminance L (W3C Lum = .3R + .59G + .11B), so the blue's hue and chroma are gone;
  2. the team fill c with 'overlay': on a grey backdrop overlay is 2*L*c below L = .5 and a screen
     above it, so the cloth comes out proportional to its own shading, L * 2c.
A plain 'color' blend (the first plan) cannot match the baked red: it gives every cloth pixel the
same chroma, and the blue texture is a muted navy with a third of the red texture's chroma, so the
best 'color' fill is a brown (rms 32-37/255 on the man-at-arms against 20-26 with this recipe).

The mask: where the blue and red bakes differ in CIELAB a*b*, the pixel is team cloth. Steel, skin,
wood and the gold charges are the same in both bakes, so only Cycles noise differs there. To keep
specular glints on blades and mail out, the difference must point the way the set's cloth moves
(median blue -> median red chroma) and the red pixel must have the red cloth's hue. A LO..HI ramp
gives the soft edge, and only near-opaque base pixels are masked, so the tint never adds coverage
to the anti-aliased silhouette.

Output, in ios/WebGame/sprites/:
  masks/<set>_<clip>_d<dir>.png   one strip per clip and facing, frames left to right; alpha-only
                                  4-bit palette PNG (16 alpha levels, the colour is unused)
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


def tint(base, mask, rgb, mode="overlay"):
    """What the runtime draws: base RGBA (0..1), mask (0..1), fill colour rgb (0..1)."""
    out = base.copy()
    c = base[..., :3]
    full = lambda v: np.broadcast_to(np.asarray(v, np.float32), c.shape)
    if mode == "color":
        c = mix(c, blend_color(c, full(rgb)), mask)
    else:
        c = mix(c, blend_color(c, full([GREY] * 3)), mask)
        c = mix(c, blend_overlay(c, full(rgb)), mask)
    out[..., :3] = c
    return out


def hexrgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


def rgbhex(v):
    return "#%02x%02x%02x" % tuple(int(round(float(x) * 255)) for x in np.clip(v, 0, 1))


# ---------------------------------------------------------------- masks
def cloth_dirs(pairs):
    """The set's cloth shift: unit vector of (median red - median blue) in a*b*, and the red
    cloth's own hue direction. pairs: [(blue, red)] RGBA frames (a sample is enough)."""
    ab_b, ab_r = [], []
    for fb, fr in pairs:
        A, B = lab_ab(fb[..., :3]), lab_ab(fr[..., :3])
        ok = (np.linalg.norm(A - B, axis=-1) > 30) & (np.minimum(fb[..., 3], fr[..., 3]) > 0.9)
        ab_b.append(A[ok])
        ab_r.append(B[ok])
    ab_b, ab_r = np.concatenate(ab_b), np.concatenate(ab_r)
    if len(ab_b) < 20:
        sys.exit("too few differing pixels: are the two sets really different team colours?")
    mb, mr = np.median(ab_b, 0), np.median(ab_r, 0)
    u = (mr - mb) / np.linalg.norm(mr - mb)
    return u, mr / max(np.linalg.norm(mr), 1e-6)


def box3(x):
    p = np.pad(x, [(1, 1), (1, 1)] + [(0, 0)] * (x.ndim - 2), mode="edge")
    return sum(p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx]
               for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9


def gate_mask(blue, red, lo, hi, dirs):
    """Where the cloth may be (0..1): the chroma moved the set's cloth way (median blue -> median
    red in a*b*) and the red pixel has the red cloth's hue. Cycles noise and specular glints move
    chroma in random directions and stay out."""
    u, rh = dirs
    A, B = lab_ab(blue[..., :3]), lab_ab(red[..., :3])
    t = np.clip(((B - A) @ u - lo) / (hi - lo), 0, 1)
    g = t * t * (3 - 2 * t)
    nr = np.linalg.norm(B, axis=-1)
    g *= np.clip(((B @ rh) / np.maximum(nr, 1e-6) - 0.55) / 0.25, 0, 1) * np.clip((nr - 4) / 6, 0, 1)
    g = np.minimum(g, np.clip(box3(g) * 2.2, 0, 1))      # lone pixels out
    # The runtime tints an opaque copy and puts it back source-atop, so alpha stays exact; nearly
    # transparent pixels carry too little colour to judge.
    a = np.minimum(blue[..., 3], red[..., 3])
    return g * np.clip((a - 0.08) / 0.2, 0, 1)


def strong_samples(fb, fr, dirs, rng, n=150):
    """Blue/red RGB pairs on unmistakable cloth, for fitting the fill."""
    sel = np.flatnonzero(gate_mask(fb, fr, 25, 35, dirs).ravel() > 0.9)
    pick = rng.choice(sel, min(n, sel.size), replace=False) if sel.size else sel
    return fb[..., :3].reshape(-1, 3)[pick], fr[..., :3].reshape(-1, 3)[pick]


def frame_err(fb, fr, q, rgb):
    """rms (0..255) over the opaque sprite: tinted vs baked red, and untinted blue vs red."""
    op = np.minimum(fb[..., 3], fr[..., 3]) > 0.5
    if not op.any():
        return 0.0, 0.0
    t = tint(fb, (q / (LEVELS - 1)).astype(np.float32), rgb)[..., :3]
    f = lambda x: float(np.sqrt(((x[op] - fr[..., :3][op]) ** 2).sum(-1).mean()) * 255)
    return f(t), f(fb[..., :3])


def derive_mask(blue, red, lo, hi, dirs, rgb=None):
    """Team-cloth mask (0..1) from aligned blue/red RGBA frames (0..1). With a fill rgb, each pixel
    takes the mask level (of the 16 stored) whose runtime result is closest to the baked red,
    judged on the 3x3 neighbourhood so Cycles noise does not speckle it, capped by the gate. A
    warm bounce on a cream panel then gets a faint tint, not a full one."""
    g = gate_mask(blue, red, lo, hi, dirs)
    if rgb is None:
        return g
    best_e, best_m = None, np.zeros_like(g)
    b, r = blue[..., :3], red[..., :3]
    for k in range(LEVELS):
        m = np.full(g.shape, k / (LEVELS - 1), np.float32)
        e = box3((((tint(blue, m, rgb)[..., :3] - r) ** 2).sum(-1)))
        if best_e is None:
            best_e = e
        else:
            better = e < best_e - 1e-5
            best_e = np.where(better, e, best_e)
            best_m = np.where(better, m, best_m)
    return np.minimum(best_m, g)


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
def fit_overlay(b, r):
    """Overlay fill c (per channel; the channels are independent) minimising the error of
    overlay(grey L, c) against the baked red, L being the blue pixel's luminance."""
    L = np.repeat(lum(b)[:, None], 3, 1)
    cs = np.linspace(0, 1, 256, dtype=np.float32)
    c = np.zeros(3, np.float32)
    for ch in range(3):
        e = [float(((blend_overlay(L[:, ch], v) - r[:, ch]) ** 2).mean()) for v in cs]
        c[ch] = cs[int(np.argmin(e))]
    return c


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


def rms(b, r, rgb, mode):
    t = tint(np.dstack([b[None], np.ones((1, len(b), 1), np.float32)]), np.ones((1, len(b)), np.float32),
             rgb, mode)[0, :, :3]
    return float(np.sqrt(((t - r) ** 2).sum(-1).mean()) * 255)


def fit_report(name, b, r, ref):
    if len(b) > 40000:
        pick = np.random.default_rng(2).choice(len(b), 40000, replace=False)
        b, r = b[pick], r[pick]
    c = fit_overlay(b, r)
    cc = fit_color(b, r)
    e_o, e_c = rms(b, r, c, "overlay"), rms(b, r, cc, "color")
    print(f"  {name}: {ref} overlay fill {rgbhex(c)} rms {e_o:.1f}/255 on cloth "
          f"(plain 'color' best {rgbhex(cc)} rms {e_c:.1f})")
    return rgbhex(c), e_o, rgbhex(cc)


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
                       for _, _, _, v in groups])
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
    col, e_o, colc = fit_report(set_, np.concatenate(sb), np.concatenate(sr), a.ref)
    rgb = hexrgb(col)
    # pass 2: the masks, each pixel at the level that best reproduces the baked red
    sheets, err = [], []
    nbytes = nframes = 0
    for k, clip, d, v in groups:
        files = v["files"]
        frames = [rgba(SPRITES / f) for f in files]
        reds = [rgba(SPRITES / rfile(f)) for f in files]
        h = max(f.shape[0] for f in frames)
        w = max(f.shape[1] for f in frames)
        strip = np.zeros((h, w * len(frames)), np.uint8)
        cells = []
        for i, (fb, fr) in enumerate(zip(frames, reds)):
            m = derive_mask(fb, fr, a.lo, a.hi, dirs, rgb)
            q = quantize(m)
            strip[:q.shape[0], i * w:i * w + q.shape[1]] = q
            cells.append([i * w, 0, q.shape[1], q.shape[0]])
            err.append(frame_err(fb, fr, q, rgb))
            if a.preview and i == 0 and d in (1, 7):
                sheets.append((fb, fr, m))
        out = SPRITES / "masks" / f"{set_}_{clip}_d{d}.png"
        save_mask(strip, out)
        nframes += len(frames)
        nbytes += out.stat().st_size
        e = {"file": f"masks/{out.name}", "n": len(cells), "w": w, "h": h}
        if not all(c[2] == w and c[3] == h for c in cells):
            e["cells"] = cells
        entry["clips"][f"{clip}_d{d}"] = e
    err = np.array(err)
    print(f"{set_}: {nframes} frames -> {len(entry['clips'])} mask strips, {nbytes / 1e6:.2f} MB; "
          f"tinted vs baked red, rms over the opaque sprite: {err[:, 0].mean():.1f}/255 "
          f"(untinted blue vs red: {err[:, 1].mean():.1f})")
    entry["tint"] = {a.ref: col}
    entry["fit_rms"] = {a.ref: round(float(err[:, 0].mean()), 1)}
    if a.preview:
        write_preview(set_, sheets, col, colc, a.preview)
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
    dirs = cloth_dirs([(fb, fr)])
    b_, r_ = strong_samples(fb, fr, dirs, np.random.default_rng(1), 40000)
    col, e_o, colc = fit_report(key, b_, r_, a.ref)
    m = derive_mask(fb, fr, a.lo, a.hi, dirs, hexrgb(col))
    out = SPRITES / "masks" / f"{key}.png"
    q = quantize(m)
    save_mask(q, out)
    e_t, e_b = frame_err(fb, fr, q, hexrgb(col))
    e_o = e_t
    print(f"{key}: mask {out.stat().st_size / 1e3:.1f} KB, {int((m > 0.5).sum())} cloth px; tinted vs "
          f"baked red rms {e_t:.1f}/255 (untinted {e_b:.1f})")
    if a.preview:
        write_preview(key, [(fb, fr, m)], col, colc, a.preview)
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
    return {"file": f"masks/{out.name}", "w": fb.shape[1], "h": fb.shape[0],
            "tint": {a.ref: col}, "fit_rms": {a.ref: round(e_o, 1)}}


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


def write_preview(name, sheets, col, colc, outdir):
    """Rows of: blue | baked red | tinted (overlay recipe) | tinted (plain 'color') | mask."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    rows = []
    for fb, fr, m in sheets:
        q = (quantize(m) / (LEVELS - 1)).astype(np.float32)
        bg = np.array([0.36, 0.43, 0.27], np.float32)
        over = lambda x: x[..., :3] * x[..., 3:] + bg * (1 - x[..., 3:])
        rows.append(np.concatenate([over(fb), over(fr), over(tint(fb, q, hexrgb(col))),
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
    ap.add_argument("--lo", type=float, default=7.0, help="a*b* shift where the mask starts")
    ap.add_argument("--hi", type=float, default=20.0, help="a*b* shift where the mask is full")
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
