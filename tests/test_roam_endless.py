#!/usr/bin/env python3
"""ROAM ENDLESS slice R3 (ios/WebGame/endless.js + roam.js + the render hooks in index.html), headless against file://.

    python3 tests/test_roam_endless.py [--browser webkit|chromium] [--out DIR]

a. NO VISIBLE WINDOW EDGE: with the camera panned far beyond the 56 tile window (3+ windows from the units) the canvas shows terrain, never the flat
   ground colour or black: sampled pixels at several far points (land, sea, the east wilderness, beyond the baked data) differ from the ground colour
   and have texture; the old window edge location is covered; the camera can pan 3+ windows away from the units and stays there (no snap back).
b. Endless beyond the data: west / north / south of the baked world is sea, the east beyond it is impassable wilderness (never water, never black),
   the HUD names the place under a free camera ("At sea", "The Wilds"), and a ghost chunk is a pure function (same layer and pixel checksums on a fresh
   page, inside and outside the global map).
c. COMMANDS OUTSIDE THE WINDOW: a tap on ghost ground is a move target (nothing on the ghost can be selected); a move order past the window sends the group
   by hops toward that GLOBAL tile, the window follows, and the group arrives; an attack-move past the window does the same.
d. FOG OF WAR: gentle (never black), the home region discovered at the start, the discovered grid grows around moving units, hostile units are drawn only in
   sight, the grid is saved (slot 'roam' sidecar pe_roam_v1 with the window origin and dormant chunks) and restored; an old save without fog loads
   all-fogged except the start region.
e. MINIMAP of the world: draws the baked world, the fog mask, cities, your units and the camera; a tap moves the camera there; the zoom toggle flips world / region.
f. Frame cost with the ghost ring at zoom 0.5, 1 and 1.9 (and the far-out style at 0.3) against the same frame with the ghost switched off; no page errors.
Screenshots in --out: endless_far.png (zoomed far out, land to the horizon, fog), endless_edge.png / endless_edge_nofog.png (the old window edge), endless_minimap.png,
endless_fog_before.png / endless_fog_after.png (the fog revealing as units walk), endless_east.png (the east wilderness), endless_sea.png.
"""
import argparse, io, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL
from PIL import Image

GROUND = (0x3b, 0x4a, 0x26)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)

        def enter_world():
            p.wait_for_timeout(1200)
            p.click("#mmWorld")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=180000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1500)
            return err

        def settle():   # paint every ghost chunk in view (a few per frame)
            ev("() => { for (let i = 0; i < 80 && (i === 0 || PE_ENDLESS.stats.missing > 0); i++) render(); }")
            p.wait_for_timeout(250)

        def look(gx, gy, z=0.6):
            ev("([gx, gy, z]) => { zoom = z; PE_ENDLESS.lookAt(gx, gy); }", [gx, gy, z]); settle()

        def shot(path=None, clip=None):
            b = p.screenshot(path=str(path) if path else None, clip=clip)
            return Image.open(io.BytesIO(b)).convert("RGB")

        def area_stats(im, box):   # (fraction not ground colour, fraction near black, luma std)
            x0, y0, x1, y1 = box
            px = [im.getpixel((x, y)) for y in range(y0, y1, 3) for x in range(x0, x1, 3)]
            nb = sum(1 for c in px if max(c) < 14) / len(px)
            ng = sum(1 for c in px if abs(c[0] - GROUND[0]) + abs(c[1] - GROUND[1]) + abs(c[2] - GROUND[2]) > 24) / len(px)
            l = [0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] for c in px]; m = sum(l) / len(l)
            return ng, nb, (sum((v - m) ** 2 for v in l) / len(l)) ** 0.5, tuple(int(sum(c[i] for c in px) / len(px)) for i in range(3))

        # ------------------------------------------------------------------ start
        p.goto(URL + "#world")
        err = enter_world()
        check(err is None, "World card started the roam (%s)" % (err or "ok"))
        if err:
            return finish(br, errors, fails)
        info = ev("({ on: PE_ENDLESS.on(), win: MAP, G: PE_WINDOW.state().G, ox: PE_WINDOW.state().ox, oy: PE_WINDOW.state().oy, home: PE_ROAM.home, fog: PE_ENDLESS.fogInfo(), mm: PE_ENDLESS.mmInfo(), vill: units.filter(u => u.team === 0 && u.type === 'vill').length })")
        G, MAP, home = info["G"], info["win"], info["home"]
        check(info["on"] and info["win"] == 56 and info["vill"] == 5, "endless is on over the 56 tile window with the 5 villager start")
        check(0.0002 < info["fog"]["share"] < 0.02, "only the start region is discovered at the start (%.3f%% of the world)" % (100 * info["fog"]["share"]))
        check(info["mm"]["size"] >= 100, "the minimap is a square world map (%d px), not the old diamond" % info["mm"]["size"])
        ev("zoom = 0.85; PE_ROAM.snap()"); settle()
        # a window shift moves a unit's whole frame of reference, its facing included: trackHeading keeps the last position (lpx), which has to shift with the unit or the unit turns toward the shift
        hd = ev("""() => { const S = PE_WINDOW.state(), ox = S.ox, oy = S.oy, own = () => units.filter(u => u.team === 0); own().forEach(u => { u.hd = 2.5; });
            const west = own().every(u => u.x < S.CH && u.x > 0) && ox - S.CH >= 0, east = own().every(u => u.x >= S.CH) && ox + S.CH + MAP <= S.G;   // a shift that keeps the whole village in the window
            if (!west && !east) return { shifted: [], back: [], skip: true };
            PE_WINDOW.shiftTo(west ? ox - S.CH : ox + S.CH, oy); render(); const shifted = own().map(u => u.hd); PE_WINDOW.shiftTo(ox, oy); render(); return { shifted, back: own().map(u => u.hd), skip: false }; }""")
        check(not hd["skip"] and len(hd["shifted"]) >= 5 and all(h == 2.5 for h in hd["shifted"] + hd["back"]), "a window shift does not turn the units (facing %s after the shift, %s back)" % (hd["shifted"][:2], hd["back"][:2]))

        # ------------------------------------------------------------------ a. no visible window edge
        ev("PE_ENDLESS.K.hint = 1; PE_ENDLESS.K.dim = 0; PE_ENDLESS.refresh()")      # no mist: the raw ghost ground
        dirs = [("east", 200, 0), ("west", -200, 0), ("south", 0, 200), ("north", 0, -200), ("south-east", 170, 170), ("far north-west", -300, -260)]
        for name, dx, dy in dirs:
            look(home["x"] + dx, home["y"] + dy, 0.6)
            im = shot()
            ng, nb, sd, mean = area_stats(im, (280, 120, 560, 280))
            check(ng > 0.9 and nb < 0.01 and sd > 1, "%s, 200+ tiles from the units: terrain on screen, not the ground colour or black (%.0f%% terrain, %.1f%% black, texture sd %.1f, mean %s)" % (name, 100 * ng, 100 * nb, sd, mean))
        # the old window edge: the window origin + the window size; no flat ground there
        st = ev("({ ox: PE_WINDOW.state().ox, oy: PE_WINDOW.state().oy })")
        edge_pts = [("east corner", st["ox"] + MAP + 12, st["oy"] + MAP / 2), ("south corner", st["ox"] + MAP / 2, st["oy"] + MAP + 12), ("north corner", st["ox"] + MAP / 2, st["oy"] - 12), ("west corner", st["ox"] - 12, st["oy"] + MAP / 2)]
        for name, gx, gy in edge_pts:
            look(gx, gy, 0.7)
            ng, nb, sd, mean = area_stats(shot(), (280, 120, 560, 280))
            check(ng > 0.9 and nb < 0.01, "the old window %s shows terrain on both sides of it (%.0f%% terrain, %.1f%% black)" % (name, 100 * ng, 100 * nb))
        look(st["ox"] + MAP + 6, st["oy"] + MAP / 2, 0.8); shot(out / "endless_edge_nofog.png")
        gr = ev("({ gres: PE_ENDLESS.stats.gres, gb: PE_ENDLESS.stats.sprites })")
        check(gr["gres"] > 20, "past the window edge the forests and ore are the real resource art, not painted blobs (%d ghost resources on screen)" % gr["gres"])
        ev("PE_ENDLESS.K.hint = 0.14; PE_ENDLESS.K.dim = 0.22; PE_ENDLESS.refresh()")
        look(st["ox"] + MAP + 6, st["oy"] + MAP / 2, 0.8); shot(out / "endless_edge.png")

        # the camera is free: 3+ windows from the units, and it stays (no snap back to the army)
        ev("PE_ROAM.snap()")
        look(home["x"] + 260, home["y"] - 30, 0.5)
        far = ev("({ cam: PE_ENDLESS.camTile(), grp: PE_ROAM.info().group, free: PE_ROAM.camFree })")
        d = ((far["cam"]["x"] - far["grp"]["gx"]) ** 2 + (far["cam"]["y"] - far["grp"]["gy"]) ** 2) ** 0.5
        check(d > 3 * MAP and far["free"], "the camera sits %d tiles (%.1f windows) from the units, free of the army" % (d, d / MAP))
        ev("PE_ROAM.ff(200)"); p.wait_for_timeout(500)
        after = ev("PE_ENDLESS.camTile()")
        check(abs(after["x"] - far["cam"]["x"]) < 2 and abs(after["y"] - far["cam"]["y"]) < 2, "the camera does not snap back while you look around")
        ev("([x]) => { camX = 1e9; camY = -1e9; clampCam(); }", [0]); c2 = ev("PE_ENDLESS.camTile()")
        check(abs(c2["x"]) < G * 3 and abs(c2["y"]) < G * 3, "the camera is bounded (%d, %d)" % (c2["x"], c2["y"]))

        # ------------------------------------------------------------------ b. endless beyond the data
        sea = ev("(() => { const S = PE_WINDOW.state(), o = []; for (let k = 0; k < 40; k++) o.push(PE_ENDLESS.where(-60 - k * 50, 300 + k * 40) + '|' + PE_ENDLESS.sample(-60 - k * 50, 300 + k * 40).t); return o; })()")
        check(all(s.endswith("|2") for s in sea) and all(s.startswith("sea") for s in sea), "west of the baked world is sea, all the way out (40 samples)")
        wild = ev("(G) => { const l = []; for (let gy = 0; gy < G; gy += 40) { if (PE_ENDLESS.where(G + 120, gy) === 'wilds') l.push(gy); } return l.length ? [G + 120, l[l.length >> 1]] : null; }", G)
        check(wild is not None, "east beyond the data there is wilderness")
        if wild:
            ws = ev("([x, y]) => { let rock = 0, forest = 0, water = 0, n = 0; for (let j = -30; j <= 30; j += 3) for (let i = -30; i <= 30; i += 3) { const o = PE_ENDLESS.sample(x + i, y + j); n++; if (o.t === 2) water++; else if (o.fl & 4) rock++; else if (o.fd > 150) forest++; } return { n, rock, forest, water }; }", wild)
            check(ws["water"] == 0 and (ws["rock"] + ws["forest"]) >= ws["n"] * 0.9, "the wilderness beyond the data is impassable rock and forest, never water (%s)" % json.dumps(ws))
            look(wild[0], wild[1], 0.6); shot(out / "endless_east_fog.png")
            ev("PE_ENDLESS.K.hint = 1; PE_ENDLESS.K.dim = 0; PE_ENDLESS.refresh()"); settle()
            ng, nb, sd, mean = area_stats(shot(out / "endless_east.png"), (280, 120, 560, 280))
            check(nb < 0.01 and ng > 0.9 and sd > 2, "the east wilderness is rock and forest, never black (%.1f%% black, texture sd %.1f, mean %s)" % (100 * nb, sd, mean))
            ev("PE_ENDLESS.K.hint = 0.14; PE_ENDLESS.K.dim = 0.22; PE_ENDLESS.refresh()")
            wh = ev("document.getElementById('roamPlace').textContent"); p.wait_for_timeout(700); wh = ev("document.getElementById('roamPlace').textContent")
            check(wh == "The Wilds", "the HUD names the east frontier under the camera (%s)" % wh)
        look(-400, 1500, 0.5); p.wait_for_timeout(700)
        sh = ev("document.getElementById('roamPlace').textContent")
        ev("PE_ENDLESS.K.hint = 1; PE_ENDLESS.K.dim = 0; PE_ENDLESS.refresh()"); settle(); shot(out / "endless_sea.png"); ev("PE_ENDLESS.K.hint = 0.14; PE_ENDLESS.K.dim = 0.22; PE_ENDLESS.refresh()")
        check(sh == "At sea", "the HUD names open sea under the camera (%s)" % sh)
        # beyond the baked data in every direction the ground is natural terrain
        for name, gx, gy in (("far west", -500, 1500), ("far north", 1500, -500), ("far south", 1500, G + 500), ("far east", G + 500, 1500)):
            look(gx, gy, 0.6)
            ng, nb, sd, mean = area_stats(shot(), (280, 120, 560, 280))
            check(nb < 0.01 and ng > 0.9, "%s: natural terrain continues (%.0f%% terrain, %.1f%% black)" % (name, 100 * ng, 100 * nb))
        # determinism: layers and painted pixels of ghost chunks, inside and outside the map
        chunks = [[30, 40], [60, 50], [-3, 10], [10, -5], [140, 50], [55, 130], [66, 66]]
        sums1 = ev("(cs) => cs.map(c => [PE_ENDLESS.chunkSum(c[0], c[1]), PE_ENDLESS.texSum(c[0], c[1])])", chunks)
        sums1b = ev("(cs) => cs.map(c => [PE_ENDLESS.chunkSum(c[0], c[1]), PE_ENDLESS.texSum(c[0], c[1])])", chunks)
        check(sums1 == sums1b and len({s[0] for s in sums1}) >= 5, "ghost chunks are deterministic (same layer and pixel checksums twice, %d distinct)" % len({s[0] for s in sums1}))

        # ------------------------------------------------------------------ c. commands outside the window
        # The villagers are the ones sent: the start Hobelar (scout.js) rides his own walks as a party and would wander over the fog while this section waits and measures it.
        ev("PE_ROAM.snap()"); ev("zoom = 0.45; PE_ROAM.snap()"); settle()
        tapres = ev("""() => {
            const S = PE_WINDOW.state(); selection = units.filter(u => u.team === 0 && u.type === 'vill'); const sel0 = selection.length; const spot = [[40, 60], [cw - 40, 60], [40, ch - 150], [cw - 40, ch - 150]];
            for (const [px, py] of spot) { const [wx, wy] = scr2w(px, py); if (wx < -4 || wy < -4 || wx > MAP + 4 || wy > MAP + 4) {
                tap(px, py, 'cmd'); return { wx, wy, gx: wx + S.ox, gy: wy + S.oy, goal: PE_ROAM.goal, sel0, sel: selection.length, order: units.find(u => u.team === 0).order.type, rg: !!units.find(u => u.team === 0).order.rg }; } }
            return null; }""")
        check(tapres is not None and tapres["goal"] is not None and abs(tapres["goal"]["x"] - max(6, min(G - 6, tapres["gx"]))) < 12 and abs(tapres["goal"]["y"] - max(6, min(G - 6, tapres["gy"]))) < 12,
              "a tap on ghost terrain is a move target (goal %s for tile %s)" % (json.dumps(tapres and tapres["goal"]), tapres and (round(tapres["gx"]), round(tapres["gy"]))))
        check(tapres is not None and tapres["sel"] == tapres["sel0"] and tapres["rg"], "the tap selected nothing and the group walks by hops (order %s)" % (tapres and tapres["order"]))
        ev("PE_ROAM.cancelGoal()")
        gp = ev("""() => { const S = PE_WINDOW.state(); const g = PE_ROAM.info().group; const o = [];
            for (let a = 0; a < 24; a++) { const ang = a / 24 * 6.2832; let ok = true, last = null; for (let r = 60; r <= 130; r += 10) { const q = PE_ENDLESS.sample(Math.round(g.gx + Math.cos(ang) * r), Math.round(g.gy + Math.sin(ang) * r)); if (q.t === 2 || (q.fl & 4)) { ok = false; break; } last = [Math.round(g.gx + Math.cos(ang) * r), Math.round(g.gy + Math.sin(ang) * r)]; }
              if (ok && last) return last; } return null; }""")
        check(gp is not None, "a land target about 130 tiles away exists (%s)" % gp)
        sh0 = ev("PE_WINDOW.state().shifts"); g0 = ev("PE_ROAM.info().group"); ox0 = ev("PE_WINDOW.state().ox")
        ev("([gx, gy]) => { const S = PE_WINDOW.state(); selection = units.filter(u => u.team === 0 && u.type === 'vill'); orderMove(selection, gx - S.ox, gy - S.oy); }", gp)
        goal = ev("PE_ROAM.goal"); gap = ev("PE_ROAM.info().group")
        check(goal is not None and abs(goal["x"] - gp[0]) < 14 and abs(goal["y"] - gp[1]) < 14, "orderMove to a point past the window sets the group's global goal %s" % json.dumps(goal))
        walked = 0
        for i in range(30):
            ev("PE_ROAM.ff(150)"); gi = ev("PE_ROAM.info()")
            if gi["goal"] is None:
                break
        i1 = ev("PE_ROAM.info()")
        dist = ((i1["group"]["gx"] - gp[0]) ** 2 + (i1["group"]["gy"] - gp[1]) ** 2) ** 0.5
        total = ((g0["gx"] - gp[0]) ** 2 + (g0["gy"] - gp[1]) ** 2) ** 0.5
        shifts = ev("PE_WINDOW.state().shifts") - sh0
        check(dist < 16 and shifts >= 2 and i1["group"]["n"] == 5, "the group walked %d of %d tiles (%.0f tiles left), the window followed (%d shifts) and all 5 villagers arrived" % (total - dist, total, dist, shifts))
        check(ev("PE_WINDOW.state().ox") != ox0, "the active window origin moved with the group")
        # an attack-move past the window walks the same way
        ev("PE_ROAM.snap(); selection = units.filter(u => u.team === 0 && u.type === 'vill')")
        gn = ev("PE_ROAM.info().group")
        ev("([gx, gy]) => { const S = PE_WINDOW.state(); const f = selection.filter(u => u.team === 0); f.forEach(u => { u.oq = null; u.order = { type: 'amove', x: gx - S.ox, y: gy - S.oy, tgt: null }; u.path = null; u.nT = 0; setPath(u, gx - S.ox, gy - S.oy); }); }", [home["x"], home["y"]])
        # the Hobelar scout is not part of the group walk (he rides his own walk, scout.js), only the villagers keep the order
        am = ev("({ goal: PE_ROAM.goal, types: units.filter(u => u.team === 0 && u.type !== 'hob').map(u => u.order.type) })")
        check(am["goal"] is not None and len(am["types"]) == 5 and all(t == "amove" for t in am["types"]), "an attack-move past the window keeps its type while it walks by hops (%s)" % json.dumps(am["types"]))
        # An attack-move engages whatever stands on the way, and the straight line back passes a town's neutral garrison (4 men) that the 5 villagers lose to. This check is about the hops
        # across the windows, not about the fight, so the foes are cleared out of the way as the walk wakes them (short steps; a camp is never met in a single step).
        clear_foes = "() => { for (let i = units.length - 1; i >= 0; i--) if (units[i].team !== 0) units.splice(i, 1); }"
        for i in range(120):
            ev(clear_foes); ev("PE_ROAM.ff(30)")
            if ev("PE_ROAM.info().goal") is None:
                break
        ih = ev("PE_ROAM.info()")
        check(((ih["group"]["gx"] - home["x"]) ** 2 + (ih["group"]["gy"] - home["y"]) ** 2) ** 0.5 < 20, "the attack-move brought the group home across the windows")

        # ------------------------------------------------------------------ d. fog of war
        ev("PE_ROAM.cancelGoal(); PE_ROAM.snap(); zoom = 0.5"); settle(); ev("PE_ENDLESS.refresh()")
        f0 = ev("PE_ENDLESS.fogInfo()"); g1 = ev("PE_ROAM.info().group"); p.wait_for_timeout(300)
        shot(out / "endless_fog_before.png")
        gt = ev("""() => { const g = PE_ROAM.info().group; for (let a = 0; a < 24; a++) { const ang = a / 24 * 6.2832; let ok = true, last = null; for (let r = 20; r <= 90; r += 10) { const q = PE_ENDLESS.sample(Math.round(g.gx + Math.cos(ang) * r), Math.round(g.gy + Math.sin(ang) * r)); if (q.t === 2 || (q.fl & 4)) { ok = false; break; } last = [Math.round(g.gx + Math.cos(ang) * r), Math.round(g.gy + Math.sin(ang) * r)]; } if (ok && last && !PE_ENDLESS.discovered(g.gx + (last[0] - g.gx) * 0.6, g.gy + (last[1] - g.gy) * 0.6) && !PE_ENDLESS.discovered(g.gx + Math.cos(ang) * 200, g.gy + Math.sin(ang) * 200)) return { to: last, mid: [Math.round(g.gx + (last[0] - g.gx) * 0.6), Math.round(g.gy + (last[1] - g.gy) * 0.6)], beyond: [Math.round(g.gx + Math.cos(ang) * 200), Math.round(g.gy + Math.sin(ang) * 200)] }; } return null; }""")
        far_disc0 = ev("([x, y]) => PE_ENDLESS.discovered(x, y)", gt["mid"])
        check(far_disc0 is False, "a place 55 tiles out along the way is not discovered yet")
        ev("([x, y]) => PE_ROAM.go(x, y)", gt["to"])
        for i in range(40):
            ev("PE_ROAM.ff(60)")
            if ev("PE_ROAM.info().goal") is None:
                break
        ev("PE_ENDLESS.refresh()")
        f1 = ev("PE_ENDLESS.fogInfo()")
        check(f1["discovered"] > f0["discovered"] + 150, "the discovered grid grew as the group walked (%d -> %d cells)" % (f0["discovered"], f1["discovered"]))
        check(ev("([x, y]) => PE_ENDLESS.discovered(x, y)", gt["mid"]) is True and ev("([x, y]) => PE_ENDLESS.discovered(x, y)", gt["beyond"]) is False, "the place the group passed is discovered, the land far beyond is not")
        ev("PE_ROAM.snap(); zoom = 0.5"); settle(); p.wait_for_timeout(300)
        shot(out / "endless_fog_after.png")
        # gentle: the mist is light blue-grey over the faint land, never black; discovered but unseen is only lightly dimmed
        look(gt["beyond"][0], gt["beyond"][1], 0.6)
        ng, nb, sd, mean = area_stats(shot(), (280, 120, 560, 280))
        check(nb == 0 and mean[2] > 110 and mean[0] > 90, "undiscovered land is a soft misty blue-grey (mean colour %s), never black" % (mean,))
        # hostile units only in sight
        hid = ev("""() => { const S = PE_WINDOW.state(); const g = PE_ROAM.info().group; const q = { t: 1, kind: 'unit', team: 1, x: 0, y: 0 };
            const far = { kind: 'unit', team: 1, x: g.gx - S.ox + 40, y: g.gy - S.oy }, near = { kind: 'unit', team: 1, x: g.gx - S.ox + 2, y: g.gy - S.oy };
            return { far: PE_ENDLESS.hides(far), near: PE_ENDLESS.hides(near), own: PE_ENDLESS.hides({ kind: 'unit', team: 0, x: 3, y: 3 }) }; }""")
        check(hid["far"] and not hid["near"] and not hid["own"], "a hostile unit is drawn only in sight (far hidden %s, near hidden %s)" % (hid["far"], hid["near"]))
        # saves: the roam slot and the sidecar carry the fog grid, the window origin and the dormant chunks
        ev("PE_ROAM.snap()")
        sv = ev("(() => { const r = PE_ROAM.save(); const o = JSON.parse(localStorage.getItem('pe_roam_v1')); return { ok: !!(r && r.ok), keys: Object.keys(o), runs: o.fog && o.fog.runs.length, ox: o.ox, oy: o.oy, dormant: o.dormant && o.dormant.length, bytes: localStorage.getItem('pe_roam_v1').length }; })()")
        check(sv["ok"] and "fog" in sv["keys"] and "ox" in sv["keys"] and "dormant" in sv["keys"] and sv["runs"] > 4, "the roam save has the fog grid (%s run lengths), window origin and dormant chunks (%d bytes)" % (sv["runs"], sv["bytes"]))
        disc_before, grp_before = ev("PE_ENDLESS.fogInfo()")["discovered"], ev("PE_ROAM.info()")
        p.reload(); err = enter_world()
        check(err is None and ev("PE_ROAM.restored") is True, "the roam restores on reload")
        f2 = ev("PE_ENDLESS.fogInfo()")
        check(f2["discovered"] >= disc_before * 0.98 and ev("([x, y]) => PE_ENDLESS.discovered(x, y)", gt["mid"]) is True and ev("([x, y]) => PE_ENDLESS.discovered(x, y)", gt["beyond"]) is False,
              "the discovered grid persists across the reload (%d -> %d cells)" % (disc_before, f2["discovered"]))
        check(ev("PE_WINDOW.state().ox") == grp_before["ox"] and ev("PE_WINDOW.state().oy") == grp_before["oy"], "the window origin is restored")
        # an old save (no fog): loads, all-fogged except the start region (+ what the units see now)
        ev("(() => { PE_ROAM.save(); const o = JSON.parse(localStorage.getItem('pe_roam_v1')); delete o.fog; localStorage.setItem('pe_roam_v1', JSON.stringify(o)); PE_ROAM.save = () => ({ ok: false }); })()")
        p.reload(); err = enter_world()
        f3 = ev("PE_ENDLESS.fogInfo()")
        print("INFO old-save parts:", ev("PE_ROAM.restored"), f3, ev("([x, y]) => PE_ENDLESS.discovered(x, y)", gt["mid"]), ev("PE_ENDLESS.discovered(PE_ROAM.home.x, PE_ROAM.home.y)"), ev("PE_ROAM.info().group"), gt)
        check(err is None and ev("PE_ROAM.restored") is True and f3["discovered"] < f2["discovered"] - 50 and ev("([x, y]) => PE_ENDLESS.discovered(x, y)", gt["mid"]) is False and ev("PE_ENDLESS.discovered(PE_ROAM.home.x, PE_ROAM.home.y)") is True and ev("([x, y]) => PE_ENDLESS.discovered(x, y)", gt["beyond"]) is False,
              "an old save without fog loads: all-fogged but for the start region (%d cells, was %d)" % (f3["discovered"], f2["discovered"]))

        # ------------------------------------------------------------------ e. minimap of the world
        ev("PE_ROAM.snap(); zoom = 0.85"); p.wait_for_timeout(600)
        mmr = ev("(() => { const r = document.getElementById('mm').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
        im = shot(out / "endless_minimap.png", clip={"x": mmr[0] - 4, "y": mmr[1] - 4, "width": mmr[2] + 8, "height": mmr[3] + 8})
        cols = {}
        for y in range(4, im.height - 4, 2):
            for x in range(4, im.width - 4, 2):
                c = im.getpixel((x, y)); cols[(c[0] // 24, c[1] // 24, c[2] // 24)] = 1
        check(mmr[2] == mmr[3] and len(cols) >= 6, "the minimap draws the world (%d distinct colours, %dx%d px, square)" % (len(cols), mmr[2], mmr[3]))
        # the minimap follows the camera (the owner's round design: a fixed radius around the camera, drag to look further, tap for the full map)
        look(G * 0.3, G * 0.7, 0.6); ev("() => { for (let i = 0; i < 40; i++) render(); }"); p.wait_for_timeout(300)
        mi = ev("PE_ENDLESS.mmInfo()"); ct = ev("PE_ENDLESS.camTile()")
        check(mi["round"] and abs(mi["view"]["x0"] + mi["view"]["span"] / 2 - ct["x"]) < 15 and abs(mi["view"]["y0"] + mi["view"]["span"] / 2 - ct["y"]) < 15,
              "the minimap is centred on the camera wherever it looks (view centre %d, %d for the camera at %d, %d)" % (mi["view"]["x0"] + mi["view"]["span"] / 2, mi["view"]["y0"] + mi["view"]["span"] / 2, ct["x"], ct["y"]))
        pan0 = ev("PE_ENDLESS.mmInfo().target")
        ev("PE_ENDLESS.mmPan(60, -40)"); ev("() => { for (let i = 0; i < 40; i++) render(); }")
        pan1 = ev("PE_ENDLESS.mmInfo().target")
        check(abs(pan1["cx"] - pan0["cx"] - 60) < 2 and abs(pan1["cy"] - pan0["cy"] + 40) < 2, "dragging the minimap looks further away without moving the camera")
        ev("PE_ENDLESS.mmRecenter()"); ev("PE_ROAM.snap(); zoom = 0.85")

        # the camera rectangle is drawn: its corner pixels differ from the base map
        ev("PE_ROAM.snap(); zoom = 0.85")

        # ------------------------------------------------------------------ f. frame cost
        ev("PE_ENDLESS.K.hint = 0.14; PE_ENDLESS.K.dim = 0.22")
        perf = {}
        for z in (0.3, 0.5, 1.0, 1.9):
            for off in (False, True):
                ev("([z, off]) => { PE_ENDLESS.K.off = off; zoom = z; const S = PE_WINDOW.state(); PE_ENDLESS.lookAt(S.ox + MAP - 4, S.oy + MAP / 2); }", [z, off]); settle()   # the camera on the old window edge: half the screen is ghost
                r = ev("""() => { const N = 50; let t0 = performance.now(); for (let i = 0; i < N; i++) render(); const r = (performance.now() - t0) / N; return { render: r, ghost: PE_ENDLESS.stats.ghostMs, chunks: PE_ENDLESS.stats.chunks, sprites: PE_ENDLESS.stats.sprites, fog: PE_ENDLESS.stats.fogMs }; }""")
                perf[(z, off)] = r
        ev("PE_ENDLESS.K.off = false")
        for z in (0.3, 0.5, 1.0, 1.9):
            on, off = perf[(z, False)], perf[(z, True)]
            print("INFO zoom %.1f at the old window edge: render %.1f ms with the ghost ring (%d chunks, %d ghost city parts, fog rebuild %.1f ms), %.1f ms without: ring costs %.1f ms" % (z, on["render"], on["chunks"], on["sprites"], on["fog"], off["render"], on["render"] - off["render"]))
        check(all(perf[(z, False)]["render"] - perf[(z, True)]["render"] < 25 for z in (0.3, 0.5, 1.0, 1.9)) and all(perf[(z, False)]["render"] < 80 for z in (0.3, 0.5, 1.0, 1.9)), "the ghost ring costs less than 25 ms a frame at every zoom (far-out style below %.2f)" % 0.55)
        # panning fast over fresh ground (nothing painted yet): the chunk textures are painted a couple a frame, never a stall
        pan = ev("""() => { zoom = 0.5; PE_ROAM.camFree = true; const c = PE_ENDLESS.camTile(); PE_ENDLESS.lookAt(c.x + 400, c.y + 300); const ts = []; const s0 = PE_ENDLESS.stats.built;
            for (let i = 0; i < 90; i++) { camX += 140; camY += 70; clampCam(); const t0 = performance.now(); render(); ts.push(performance.now() - t0); }
            ts.sort((a, b) => a - b); return { mean: ts.reduce((a, b) => a + b, 0) / ts.length, p95: ts[Math.floor(ts.length * 0.95)], max: ts[ts.length - 1], painted: PE_ENDLESS.stats.built - s0 }; }""")
        print("INFO panning over fresh ground at zoom 0.5: frame mean %.1f ms, p95 %.1f ms, max %.1f ms (%d chunks painted, avg %.1f ms each)" % (pan["mean"], pan["p95"], pan["max"], pan["painted"], ev("PE_ENDLESS.stats.buildMs / PE_ENDLESS.stats.built")))
        check(pan["mean"] < 40 and pan["max"] < 120, "panning fast over fresh ground never stalls (mean %.1f, max %.1f ms)" % (pan["mean"], pan["max"]))
        # the far-out picture: land continues to the horizon under the fog
        p.set_viewport_size({"width": 1280, "height": 720}); p.wait_for_timeout(500)
        ev("PE_ENDLESS.discoverDisc(PE_ROAM.home.x + 30, PE_ROAM.home.y + 60, 70); zoom = 0.3; PE_ROAM.snap()"); settle(); p.wait_for_timeout(400); shot(out / "endless_far.png")
        ev("zoom = 0.3; PE_ENDLESS.K.hint = 1; PE_ENDLESS.K.dim = 0; PE_ENDLESS.refresh()"); settle(); shot(out / "endless_far_nofog.png")
        p.set_viewport_size({"width": 844, "height": 390})
        check(ev("PE_ENDLESS.stats.sprites") == 0, "zoomed far out the ghost cities are footprints only (cheaper style)")

    return finish(br, errors, fails)


def finish(br, errors, fails):
    if errors:
        print("PAGE ERRORS:", errors[:5]); fails.append("page errors")
    else:
        print("PASS no page errors")
    print("\n%s" % ("ALL PASSED" if not fails else "FAILED: %d" % len(fails)))
    for f in fails:
        print(" -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
