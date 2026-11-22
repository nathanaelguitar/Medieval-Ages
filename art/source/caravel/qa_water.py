#!/usr/bin/env python3
"""In-game check of the caravel and carrack sprites on the roam world's sea (Playwright WebKit against file://, run on the Spark where the
test harness runs):

    python3 art/source/caravel/qa_water.py --repo ~/wt/ships_imp --out /tmp/ow_preview

The page is the real game (index.html is NOT edited): an init script merges manifest_caravel.js and manifest_carrack.js into the sprite manifest so the
game loads the images itself, the world is entered like tests/test_roam_world.py does, the camera is put on the western sea (and on
a stretch of coast), and render() is wrapped to draw the ships with the game's own drawSpr at the intended size (hull 6.9 tiles:
targetW = hullTiles * TW * 0.7071) on top of the water tiles: 8 sailing headings in a ring, a rowing boat and a beached one at the
shore. Screenshots: ships_imp_sea.png, ships_imp_coast.png. Exits 1 when a sprite did not load or the page threw.
"""
import argparse
import json
import sys
from pathlib import Path

try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", default="/tmp/ow_preview")
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--zoom", type=float, default=0.5)
    ap.add_argument("--keys", default="caravel,carrack")
    a = ap.parse_args()
    repo = Path(a.repo).expanduser()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(repo / "tests"))
    from test_overworld import INIT, URL  # noqa: E402
    keys = a.keys.split(",")
    manifests = [(repo / f"ios/WebGame/sprites/manifest_{k}.js").read_text() for k in keys]
    errors = []
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1900, "height": 1000}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        for mf in manifests:
            p.add_init_script(mf)          # the game builds SPR/SPRM from window.POCKET_EMPIRES_SPRITES: the ships are in
        p.add_init_script("window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});")
        p.add_init_script("setInterval(() => { try { units.forEach(u => { if (u.team === 1 && !u.dead && !u.scenery) { u.hp = 0; u.dead = true } }) } catch (_) {} }, 200)")
        p.goto(URL + "#world")
        p.wait_for_timeout(1200)
        p.click("#mmWorld")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
        p.wait_for_timeout(1500)
        info = p.evaluate("""() => { const S = PE_WINDOW.state(), w = S.world; const mid = Math.floor((w.H / 2 - S.c0y) * S.F);
            let coastX = -1; for (let x = 6; x < S.G - 8; x += 2) { PE_WINDOW.ensure(S, Math.floor(x / S.CH), Math.floor(mid / S.CH)); if (S.T[mid * S.G + x] !== 2) { coastX = x; break } }
            return { mid, coastX, c0x: S.c0x, c0y: S.c0y, F: S.F, G: S.G } }""")
        print(json.dumps(info))
        # the draw hook: boats = [{key, x, y(tile coordinates), hull tiles}]
        p.evaluate("""() => {
            window.QAB = { list: [], failed: [] }; const R0 = render;
            render = function () { R0(); if (!QAB.list.length) return;
              ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.save(); ctx.translate(cw / 2 - camX * zoom, ch / 2 - camY * zoom); ctx.scale(zoom, zoom);
              for (const b of QAB.list) { const [sx, sy] = w2s(b.x, b.y); const a = POCKET_EMPIRES_SPRITES[b.key]; if (!a) { QAB.failed.push(b.key); continue }
                const f = Math.floor(time * a.fps) % a.frames, key = a.files[f].replace('.png', ''), e = POCKET_EMPIRES_SPRITES[key];
                const c = (QAB.img = QAB.img || {}); if (!c[key]) { c[key] = new Image(); c[key].src = 'sprites/' + e.file }
                const im = c[key]; if (!(im.complete && im.naturalWidth)) { QAB.failed.push(key); continue }
                const kk = POCKET_EMPIRES_SPRITES[b.key.split('_')[0]].hull_tiles * TW * 0.7071 / e.fp_w;   /* what drawSpr(key, sx, sy, targetW) does */
                ctx.drawImage(im, sx - e.fp_cx * kk, sy - e.fp_cy * kk, im.width * kk, im.height * kk) }
              ctx.restore() } }""")
        # the camera: the sea, west of the data; the group is parked there so the camera snaps to it
        p.evaluate("(a) => { zoom = a; PE_ROAM.teleport(a2x, a2y); PE_ROAM.snap() }".replace("a2x", str(max(info['coastX'] - 60, 20))).replace("a2y", str(info['mid'])), a.zoom)
        p.wait_for_timeout(800)
        cam = p.evaluate("() => { const u = units.filter(u => u.team === 0); return { x: u[0].x, y: u[0].y } }")
        cx, cy = cam["x"], cam["y"]
        import math
        boats = []
        for ci, key in enumerate(keys):
            ox = cx + (-1 if ci == 0 else 1) * 17
            for k in range(8):
                ang = 2 * math.pi * k / 8
                boats.append({"key": f"{key}_blue_sail_d{k}", "x": ox + 12 * math.cos(ang), "y": cy + 8 * math.sin(ang)})
            boats.append({"key": f"{key}_blue_moored_d1", "x": ox, "y": cy})
        p.evaluate("(l) => { QAB.list = l }", boats)
        p.evaluate("""async (l) => { const S = POCKET_EMPIRES_SPRITES; QAB.img = QAB.img || {};
            await Promise.all(l.flatMap(b => { const a = S[b.key]; return a ? a.files.map(f => new Promise(r => { const k = f.replace('.png', ''); const i = new Image();
              i.onload = i.onerror = () => r(); i.src = 'sprites/' + S[k].file; QAB.img[k] = i })) : [] })) }""", boats)   # preload every frame so a lazy load is not a failure
        p.wait_for_timeout(12000)
        p.evaluate("QAB.failed = []")
        p.wait_for_timeout(500)
        p.screenshot(path=str(out / "ships_imp_sea.png"))
        failed = p.evaluate("QAB.failed")
        # coast: the camera on the shoreline, a beached boat on the sand and a sailing one just off it
        p.evaluate("() => { PE_ROAM.teleport(%d, %d); PE_ROAM.snap() }" % (info["coastX"] + 2, info["mid"]))
        p.wait_for_timeout(800)
        cam = p.evaluate("() => { const u = units.filter(u => u.team === 0); return { x: u[0].x, y: u[0].y } }")
        boats = [{"key": "caravel_blue_moored_d1", "x": cam["x"] + 1, "y": cam["y"] - 4},
                 {"key": "carrack_blue_moored_d7", "x": cam["x"] + 5, "y": cam["y"] + 9},
                 {"key": "caravel_blue_sail_d0", "x": cam["x"] - 9, "y": cam["y"] + 2},
                 {"key": "carrack_blue_sail_d5", "x": cam["x"] - 12, "y": cam["y"] - 9}]
        p.evaluate("(l) => { QAB.list = l }", boats)
        p.evaluate("""async (l) => { const S = POCKET_EMPIRES_SPRITES; QAB.img = QAB.img || {};
            await Promise.all(l.flatMap(b => { const a = S[b.key]; return a ? a.files.map(f => new Promise(r => { const k = f.replace('.png', ''); const i = new Image();
              i.onload = i.onerror = () => r(); i.src = 'sprites/' + S[k].file; QAB.img[k] = i })) : [] })) }""", boats)   # preload every frame so a lazy load is not a failure
        p.wait_for_timeout(12000)
        p.evaluate("QAB.failed = []")
        p.wait_for_timeout(500)
        p.screenshot(path=str(out / "ships_imp_coast.png"))
        failed += p.evaluate("QAB.failed")
        br.close()
    print("failed images:", failed[:10], "page errors:", errors[:5])
    ok = not failed and not errors
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
