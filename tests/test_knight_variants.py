#!/usr/bin/env python3
"""KNIGHT VARIANTS (ios/WebGame/knight_variants.js, wired in index.html's drawUnit). Headless WebKit against file://.

    python3 tests/test_knight_variants.py [--browser webkit|chromium] [--out DIR]

The one baked Gendarme body is made into the French / Spanish / Empire (HRE) looks at runtime: a plume at the per-frame head anchor, the steel grade
through the metal mask, the cloth recolour through the cloth mask (grown from its sparse speckle into one solid region, luminance-preserving: Spain crimson, Italy deep red). Four skirmishes (fra v spa, spa v hre, hre v fra, ita v hre) put every civ on both teams.
a. the script is loaded, the manifest carries head_x / head_y, the metal masks are in manifest_masks.js, and the sprite metadata table has the anchor.
b. variantFor: France blue/white team feathers, Spain red + gold, the Empire black + yellow with steel cloth; the Chevalier / knight have no variant.
c. for each civ and team: the Gendarme is drawn from the BAKED frame (PE_KNIGHTS.stat.drawn grows) with a plume (plumes grows); Spain and the Empire are graded
   (graded grows; the graded frames are built once per frame/civ/team and then cached: a second pass builds nothing new).
d. no page errors, window.__figFallback stays 0, the draw cost of 60 Gendarmes is not worse than the plain Knight's by more than 2x and a graded frame is built once and then drawn from the cache (builds are paced one per 60 ms on a slow device).
e. the Chevalier set draws without a plume (stat.plumes does not move for it).
Cloth: Spain and Italy tiles have a mean hue within 10 degrees of the target colour, a hue spread <= 9 degrees and under 2 % dark navy in the footprint (no blotches).
Screenshots: DIR/gendarme_variants.png (4 civs x 2 teams, 5 headings).
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, STEP, open_game

SETUP2 = SETUP.replace("advanceAge(0); advanceAge(1);", "advanceAge(0); advanceAge(1);")
TC = "buildings.find(b => b.team === 0 && b.type === 'tc' && !b.dead)"
OPEN = """(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); let best = null, bd = 1e9;
  for (let y = 8; y < MAP - 8; y += 2) for (let x = 8; x < MAP - 8; x += 2) { let ok = true;
    for (let j = -7; j <= 7 && ok; j++) for (let i = -7; i <= 7 && ok; i++) if (!passable(Math.floor(x + i), Math.floor(y + j), 0)) ok = false;
    const d = (x - tc.cx) ** 2 + (y - tc.cy) ** 2; if (ok && d < bd) { bd = d; best = [x + 0.5, y + 0.5]; } }
  return best; })()"""
# a row of Gendarmes per team at 5 headings, the upgrades granted to both teams (the French-line rule is a research gate, not a drawing one)
LINEUP = """(([x, y]) => { window.IMPERIAL_ON = true; for (const t of [0, 1]) { const u = PE_IMP.up()[t]; u.cavalier = 1; u.gendarme = 1; }
  units = units.filter(u => u.type === 'vill' && false); const ids = [];
  const hds = [0, 1, 3, 5, 7].map(d => d * Math.PI / 4);
  for (const t of [0, 1]) hds.forEach((hd, i) => { const u = mkUnit(t, 'knight', x - 4 + i * 2, y - 1.6 + t * 3.2); u.hold = true; u.order = { type: 'idle' }; u.hd = hd; ids.push(u.id); });
  const [cx, cy] = w2s(x, y + 0.2); camX = cx; camY = cy; zoom = 2.6; window.__kv = ids; return ids.length })"""


def plume_pixels(p, civ_of_team, lbl, check):
    """The plume is really on the picture: in the box above each Gendarme's head anchor the screenshot holds the civ's feather colours (not a floating
    blob elsewhere): France blue + white, Spain red + yellow, the Empire black + yellow; the colours' centre sits within 45 css px of the anchor."""
    import io
    from PIL import Image
    p.evaluate("() => { window.showHP = () => false; const k = document.getElementById('keyCard'); if (k) k.hidden = true; for (const e of document.querySelectorAll('#keyCardBackdrop')) e.hidden = true; return 0 }")
    p.wait_for_timeout(700)
    pts = p.evaluate("""(() => { const c = ctx.canvas, r = c.getBoundingClientRect(), k = r.width / c.width;
      return window.__kv.map((id, i) => { const q = PE_KNIGHTS.last[id]; const u = units.find(x => x.id === id); return q ? [u.team, i % 5, q.x * k + r.left, q.y * k + r.top] : null }) })()""")
    im = Image.open(io.BytesIO(p.screenshot())).convert("RGB"); W, H = im.size
    want = {"fra": (("blue", lambda r, g, b: b > r + 45 and b > g + 25), ("white", lambda r, g, b: min(r, g, b) > 205)),
            "spa": (("red", lambda r, g, b: r > 150 and g < 90 and b < 90), ("yellow", lambda r, g, b: r > 190 and g > 150 and b < 110)),
            "hre": (("black", lambda r, g, b: max(r, g, b) < 75), ("yellow", lambda r, g, b: r > 190 and g > 150 and b < 110))}
    MINS = {"fra": (25, 1), "spa": (12, 1), "hre": (8, 0)}   # the Empire's yellow is a thin edge of the feather that one idle frame can lose: summed over the headings below
    for team in (0, 1):
        civ = civ_of_team[team]
        if civ not in want: continue
        yel = [0, 0]   # (yellow pixels, headings measured) for the Empire
        for t_, i, ax, ay in [q for q in pts if q and q[0] == team]:
            if not (45 < ax < W - 45 and 80 < ay < H - 10): continue          # the unit is partly off screen
            cnt = {n: 0 for n, _ in want[civ]}; sx = sy = n_ = 0
            for y in range(int(ay - 75), int(ay - 5)):
                for x in range(int(ax - 55), int(ax + 55)):
                    r, g, b = im.getpixel((x, y))
                    for n, f in want[civ]:
                        if f(r, g, b): cnt[n] += 1; sx += x; sy += y; n_ += 1
            ok = all(cnt[n] >= m for (n, _), m in zip(want[civ], MINS[civ])) and n_ and abs(sx / n_ - ax) < 45 and abs(sy / n_ - ay) < 75
            check(ok, f"{lbl}: {civ} plume pixels above the head anchor of team {team} heading {i}: {cnt}, centre {(round(sx / n_ - ax), round(sy / n_ - ay)) if n_ else None} from the anchor")
            if civ == "hre": yel[0] += cnt["yellow"]; yel[1] += 1
        if civ == "hre" and yel[1]: check(yel[0] >= yel[1], f"{lbl}: hre yellow feather edge present on team {team} (%d px over %d headings)" % tuple(yel))


PLACE = """(([x, y, team, d, dx, dy]) => { window.IMPERIAL_ON = true; for (const t of [0, 1]) { const q = PE_IMP.up()[t]; q.cavalier = 1; q.gendarme = 1; }
  units = units.filter(u => false); window.showHP = () => false; if (typeof drawStandards === 'function') window.drawStandards = function () {}; const k = document.getElementById('keyCard'); if (k) k.hidden = true;
  zoom = 4.0; const [cx, cy] = w2s(x, y); camX = cx + (dx || 0); camY = cy - 40 + (dy || 0);
  if (team < 0) return -1; const u = mkUnit(team, 'knight', x, y); u.hold = true; u.order = { type: 'idle' }; u.hd = d * Math.PI / 4; return u.id })"""
CW, CH = 340, 440
RECOLOURED = {"spa": (179, 38, 46), "ita": (142, 31, 39)}   # the civs whose cloth is recoloured to a fixed colour (knight_variants.js CIV): the target colours
SPILL_MAX = 2.5   # measured after the fix: 0.1-0.2 % (Empire, red team), 0.7-1.2 % (Spain's red velvet); before it the Empire's red team read 4-6 %


def clean_crops(p, civs, o, tiles, out):
    """One Gendarme per screenshot (alone on the grass, same camera, a second shot of the empty ground beside it): the difference of the two is the unit's own footprint,
    so (a) the crop is centred on it with room to spare, never cutting a neighbour, and (b) a unit CLIPPED anywhere (by the graded-frame cache, the plume or lance tip against
    a cell edge) would touch the edge of its footprint box in a way the frame does not: the check is that the footprint sits well inside the crop and its plume rises above
    the head (non-empty rows above the anchor)."""
    import io
    from PIL import Image, ImageChops
    for team in (0, 1):
        p.evaluate(PLACE, [o[0], o[1], team, 0]); p.wait_for_timeout(4000)   # warm-up: the team's first frames and tint patches
        for d in (0, 1, 3, 5, 7):
            p.evaluate(PLACE, [o[0], o[1], team, d])
            for _ in range(24):   # the unit is held undrawn / plain until its frames decode and the team-colour patches are made in the background
                p.wait_for_timeout(500)
                if p.evaluate("TQ.length === 0 && units.every(u => u._dir !== false)"): break
            p.wait_for_timeout(700)
            dx = dy = 0
            for rnd in (0, 1):   # shot 1 finds the unit's footprint, the camera is then moved so it sits in the middle of the view, shot 2 is the one kept
                p.evaluate(PLACE, [o[0], o[1], team, d, dx, dy]); p.wait_for_timeout(500)
                a = Image.open(io.BytesIO(p.screenshot())).convert("RGB")
                p.evaluate(PLACE, [o[0], o[1], -1, d, dx, dy]); p.wait_for_timeout(250)
                b = Image.open(io.BytesIO(p.screenshot())).convert("RGB")
                m = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 28 else 0)
                R = (150, 90, 950, 520); bb = m.crop(R).getbbox()      # the game area only: the HUD (banner, bars, counters) changes between the two shots
                tries = 0
                while not bb and tries < 6:      # a frame that is not drawn yet on a loaded machine shows no difference: poll (new shots) instead of calling the crop empty
                    tries += 1; p.wait_for_timeout(700)
                    p.evaluate(PLACE, [o[0], o[1], team, d, dx, dy]); p.wait_for_timeout(500)
                    a = Image.open(io.BytesIO(p.screenshot())).convert("RGB")
                    p.evaluate(PLACE, [o[0], o[1], -1, d, dx, dy]); p.wait_for_timeout(250)
                    b = Image.open(io.BytesIO(p.screenshot())).convert("RGB")
                    m = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 28 else 0); bb = m.crop(R).getbbox()
                if bb: bb = (bb[0] + R[0], bb[1] + R[1], bb[2] + R[0], bb[3] + R[1])
                if not bb or rnd: break
                dx += ((bb[0] + bb[2]) / 2 - 550) / 4.0; dy += ((bb[1] + bb[3]) / 2 - 310) / 4.0
            if not bb:
                tiles.append((civs[team], team, d, None, None)); continue
            cx, cy = (bb[0] + bb[2]) // 2, (bb[1] + bb[3]) // 2
            box = (max(0, cx - CW // 2), max(0, cy - CH // 2)); box = (min(box[0], a.width - CW), min(box[1], a.height - CH))
            tiles.append((civs[team], team, d, a.crop((box[0], box[1], box[0] + CW, box[1] + CH)), (bb[0] - box[0], bb[1] - box[1], bb[2] - box[0], bb[3] - box[1])))


def sheet(tiles, path, check):
    from PIL import Image, ImageDraw
    rows = []
    for civ in ("fra", "spa", "ita", "hre"):
        for team in (0, 1):
            r = [t for t in tiles if t[0] == civ and t[1] == team]
            if r: rows.append(r)
    if not rows: return
    S = Image.new("RGB", (CW * 5, CH * len(rows)), (60, 90, 50)); dr = ImageDraw.Draw(S)
    bad = 0
    for ri, r in enumerate(rows):
        for ci, (civ, team, d, im, fb) in enumerate(r):
            if im is None: bad += 1; continue
            S.paste(im, (ci * CW, ri * CH)); dr.text((ci * CW + 5, ri * CH + 4), f"{civ} t{team} d{d}", fill=(255, 255, 255))
            if fb[0] < 6 or fb[1] < 6 or fb[2] > CW - 6 or fb[3] > CH - 6: bad += 1; print("  clipped by its crop:", civ, team, d, fb)
    # the red team's cloth recolour must not leak onto the steel (the horse's barding, the helm): the share of strongly red pixels in the unit's footprint, per tile,
    # is what the caparison and the surcoat alone give; the steel stays neutral. Measured on the real pictures: with the leak the Empire's red team read 6 % (heading 0) against
    # 2 % for Spain's, both wearing red velvet; the restore through the metal mask brings it down to the velvet's own share.
    spill = {}
    for ri, r in enumerate(rows):
        for civ, team, d, im, fb in r:
            if im is None: continue
            px = list(im.getdata()); fp = [q for q in px if not (q[1] > q[0] + 8 and q[1] > q[2] + 8)]
            red = [q for q in fp if q[0] > 150 and q[0] > q[1] + 45 and q[0] > q[2] + 45]
            spill.setdefault((civ, team), []).append(round(100 * len(red) / max(1, len(fp)), 1))
    for k, v in sorted(spill.items()): print("  red share of the footprint", k, v)
    for (civ, team), v in sorted(spill.items()):
        if civ in RECOLOURED: continue   # Spain / Italy: the cloth IS red now (a solid recolour): their check is the hue test below
        check(max(v) <= SPILL_MAX, f"{civ} team {team}: no red leak onto the steel (red share of the footprint {v}, max {SPILL_MAX} %)")
    # the recoloured cloth (Spain crimson, Italy deep red) is a CLEAN fabric colour: its mean hue sits on the target hue and the hue barely varies across the cloth (a blotchy
    # recolour, the old multiply over the dark navy velvet, left navy between pink patches: wide hue spread, a lot of navy in the footprint); gold dots / plume feathers (hue ~40) are
    # outside the +-25 degree window; the navy residue is the share of DARK blue-dominant pixels in the footprint (the blued steel is lighter than that)
    import colorsys, math
    for civ, target in RECOLOURED.items():
        th = colorsys.rgb_to_hsv(*[c / 255 for c in target])[0] * 360
        for team in (0, 1):
            r = [t for t in tiles if t[0] == civ and t[1] == team and t[3] is not None]
            if not r: continue
            hs = []; navy = 0; fpn = 0
            for civ_, team_, d, im, fb in r:
                for q in im.getdata():
                    if q[1] > q[0] + 8 and q[1] > q[2] + 8: continue
                    fpn += 1
                    if q[2] > q[0] + 10 and q[2] >= q[1] and max(q) < 95: navy += 1
                    if q[0] > 70 and q[0] > q[1] + 35 and q[0] > q[2] + 35:
                        h = colorsys.rgb_to_hsv(q[0] / 255, q[1] / 255, q[2] / 255)[0] * 360; dh = (h - th + 180) % 360 - 180
                        if abs(dh) <= 25: hs.append(dh)
            mean = sum(hs) / max(1, len(hs)); sd = math.sqrt(sum((x - mean) ** 2 for x in hs) / max(1, len(hs)))
            print(f"  cloth {civ} team {team}: {len(hs)} cloth pixels, mean hue offset {mean:.1f} deg, spread {sd:.1f} deg, navy residue {100 * navy / max(1, fpn):.2f} %")
            check(len(hs) >= 400 and abs(mean) <= 10 and sd <= 9, f"{civ} team {team}: the cloth is one clean colour ({len(hs)} px, hue {mean:+.1f} deg from the target {th:.0f}, spread {sd:.1f} deg)")
            check(navy / max(1, fpn) <= 0.02, f"{civ} team {team}: no navy showing through the recolour ({100 * navy / max(1, fpn):.2f} % of the footprint)")
    check(bad == 0, f"every Gendarme alone in its crop, whole and clear of the crop edges ({sum(len(r) for r in rows)} crops)")
    S.save(path); print("wrote", path)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    tiles = []
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        for civ, foe in (("fra", "spa"), ("spa", "hre"), ("hre", "fra"), ("ita", "hre")):
            ctx = br.new_context(viewport={"width": 1100, "height": 620})
            p = open_game(ctx, civ, foe, errors, "#menu")
            ev = lambda js, arg=None: run(p, js, arg)
            ev(SETUP2, [civ, foe, 2])
            check(ev("typeof PE_KNIGHTS === 'object' && typeof PE_KNIGHTS.unit === 'function'"), f"{civ}/{foe}: knight_variants.js is loaded and exposes PE_KNIGHTS.unit")
            if civ == "fra":
                check(ev("(() => { const m = (window.POCKET_EMPIRES_SPRITES || {}); const e = m['gendarme_blue_idle_d1_0']; return !!e && e.head_x > 0 && e.head_y > 0 })()"), "the manifest frames carry head_x / head_y")
                check(ev("!!((window.PE_TEAM_MASKS || {}).gendarme || {}).metal"), "PE_TEAM_MASKS.gendarme.metal is there (the steel mask)")
                check(ev("(() => { const f = Object.keys(SPRM).find(k => k.startsWith('gendarme_blue_idle_d1_')); return SPRM[f] && SPRM[f][6] > 0 && SPRM[f][7] > 0 })()"), "the sprite table SPRM holds the anchor (indexes 6, 7)")
                v = ev("(() => ({ f: PE_KNIGHTS.variantFor('fra', 'gendarme'), s: PE_KNIGHTS.variantFor('spa', 'gendarme'), h: PE_KNIGHTS.variantFor('hre', 'gendarme'), k: PE_KNIGHTS.variantFor('fra', 'cavalier'), n: PE_KNIGHTS.variantFor('hre', 'knight') }))()")
                check(v["f"]["plume"]["style"] == "fr" and "team" in v["f"]["plume"]["colors"], "France: ostrich plume in the team colour with white")
                check(v["s"]["plume"]["style"] == "spa" and v["s"]["metal"] == "blued", "Spain: short red and gold plume, blued steel")
                check(v["h"]["plume"]["style"] == "hre" and v["h"]["cloth"] == "team" and v["h"]["metal"] == "polished", "the Empire: black and yellow plume, its team colour on the cloth, polished steel")
                check(v["k"]["plume"] is None and v["n"]["plume"] is None, "the Chevalier and the knight: no plume")
            o = ev(OPEN); ev(LINEUP, o)
            ev(STEP, 0.1)
            for _ in range(10): p.wait_for_timeout(250)   # frames decode, the tint queue and the grade cache fill
            p.wait_for_timeout(1500)
            st0 = ev("Object.assign({}, PE_KNIGHTS.stat)")
            p.wait_for_timeout(1200)
            st1 = ev("Object.assign({}, PE_KNIGHTS.stat)")
            check(st1["drawn"] > st0["drawn"] and st1["plumes"] > st0["plumes"], f"{civ}/{foe}: the baked Gendarme frames and the plumes are drawn ({st1['drawn']} frames, {st1['plumes']} plumes)")
            civs = ev("[TEAM_CIV[0], TEAM_CIV[1]]")
            gr = civs[0] in ("spa", "hre", "ita") or civs[1] in ("spa", "hre", "ita")
            if gr:
                check(st1["graded"] > 0 and st1["built"] > 0, f"{civs}: graded frames were built ({st1['built']}) and drawn ({st1['graded']})")
                b1 = st1["built"]; p.wait_for_timeout(1500); b2 = ev("PE_KNIGHTS.stat.built")
                check(b2 - b1 <= 12, f"the grade is cached: only {b2 - b1} new frames in 1.5 s of idling (rest of the clip, not per draw)")
            per = st1["ms"] / max(1, st1["built"])
            check(st1["built"] == 0 or per < 90, f"a graded frame costs {per:.1f} ms to build, once (< 90: 30-50 alone, 52-116 when the Spark runs other jobs, software-canvas WebKit; builds are paced to one per 60 ms when slow)")
            check(ev("window.__figFallback|0") == 0, f"{civ}/{foe}: no figure-fallback draws")
            plume_pixels(p, civs, f"{civ}/{foe}", check)
            clean_crops(p, civs, o, tiles, out)
            if civ == "fra":
                # frame cost: 60 Gendarmes against 60 plain knights (draw only)
                ms = ev("""(() => { const n = 60, run = (name) => { units = units.filter(u => false); const o = (window.__kv0 = window.__kv0 || [])[0];
                    for (let i = 0; i < n; i++) { const u = mkUnit(i % 2, 'knight', 30 + (i % 10), 30 + Math.floor(i / 10)); u.hold = true; u.order = { type: 'idle' }; u.hd = (i % 8) * Math.PI / 4; if (name === 'plain') u.__plain = 1; }
                    const [cx, cy] = w2s(34, 33); camX = cx; camY = cy; zoom = 1.4; for (let k = 0; k < 8; k++) render(); const t = performance.now(); for (let k = 0; k < 30; k++) render(); return (performance.now() - t) / 30 };
                  const withK = run('g'); const K = window.PE_KNIGHTS; window.PE_KNIGHTS = null; const plain = run('p'); window.PE_KNIGHTS = K; return [withK, plain] })()""")
                check(ms[0] < ms[1] * 2 + 4, f"render cost with the variants {ms[0]:.1f} ms vs plain {ms[1]:.1f} ms per frame (60 Gendarmes)")
            ctx.close()
        # the Chevalier: no plume
        ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = open_game(ctx, "fra", "spa", errors, "#menu"); ev = lambda js, arg=None: run(p, js, arg)
        ev(SETUP2, ["fra", "spa", 2]); o = ev(OPEN)
        ev("""(([x, y]) => { window.IMPERIAL_ON = true; PE_IMP.up()[0].cavalier = 1; for (let i = 0; i < 6; i++) { const u = mkUnit(0, 'knight', x + i, y); u.hold = true; u.order = { type: 'idle' }; }
          const [cx, cy] = w2s(x + 2, y); camX = cx; camY = cy; zoom = 2 })""", o)
        p.wait_for_timeout(2500); s0 = ev("Object.assign({}, PE_KNIGHTS.stat)"); p.wait_for_timeout(800); s1 = ev("Object.assign({}, PE_KNIGHTS.stat)")
        check(s1["plumes"] == s0["plumes"], "the Chevalier draws without a plume (the plume count does not move)")
        check(ev("window.__figFallback|0") == 0, "the Chevalier: no figure-fallback draws")
        ctx.close(); br.close()
    check(not errors, "no page errors" + (": " + "; ".join(errors[:3]) if errors else ""))
    sheet(tiles, out / "gendarme_variants_game.png", check)
    print("FAILED: " + "; ".join(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
