#!/usr/bin/env python3
"""ROAM WORLD slice R1 (ios/WebGame/roam.js + window.js + cities.js, behind the hidden World flag), headless against file://.

    python3 tests/test_roam_world.py [--browser webkit|chromium] [--out DIR]

a. The World card opens the game view (roam) at the civ's home settlement, never the overview map; the start is exactly an AoE Feudal start
   (Town Center + 5 villagers, 350/600/250/100, nothing else, no AI), the HUD names the place, the player-visible text has Spanish strings.
b. Settlements are real places: for each rank (hamlet, town, city, great city) the generator's parts exist in the engine as neutral scenery (the
   SCENERY RULE: a part exists iff its whole footprint is inside the window; the set is identical after shifting away and back), with the right
   name and rank, walls and gates from a town up, a keep and towers in cities, a quay where there is water; the layout is deterministic.
c. Scenery blocks movement (grid, passable, findPath goes round, no unit ends inside), is not selectable, shoots nobody, and does not touch
   pop, popCap[1], victory or defeat (losing the home Town Center in the open world ends nothing).
d. Walking from one city to another in the game view passes several window shifts and arrives (villagers and the Town Center preserved, dormant).
e. Persistence: a house built at home survives a reload (slot 'roam' + sidecar; never the Continue slot), the window origin, the dormant Town Center
   and the stock are restored, scenery is re-created, and walking home wakes the Town Center and the house.
f. One economy: gold mined by a villager lands in the home stock, and the Map's treasury chip IS that stock (and addGold writes it).
g. A tap on the minimap opens the overview (the army marker at the roam position, no Enter prompt), Back returns to roam, and a sent army makes the group walk.
h. The east frontier (beyond the baked data) is impassable wilderness, never water; the west is sea. No page errors.
Screenshots in --out: roam_home.png, roam_city.png, roam_walk.png, roam_map.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL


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
        p.add_init_script("window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});")   # legacy layout (no first-contact camp near home, which can kill a walker during a fast-forward) and no raids: both are covered by test_roam_pacing.py / test_roam_raids.py
        p.add_init_script("setInterval(() => { try { units.forEach(u => { if (u.team === 1 && !u.dead && !u.scenery) { u.hp = 0; u.dead = true } }) } catch (_) {} }, 200)")   # bandit camps are not under test here (test_roam_encounters covers them): they must not kill the walkers
        # The timer above only runs between evaluates, and PE_ROAM.ff() advances minutes of game time inside ONE evaluate, so a camp that woke mid-walk
        # got a free hand at the villagers (measured standing 10 tiles from bandits-219: 2 of 5 villagers lost inside a single ff(400)). The wrapper adds
        # the same sweep on the WORLD clock, once per second of game time inside a fast-forward, so a camp is never more dangerous there than in real time.
        p.add_init_script("""window.addEventListener('load', function () { setTimeout(function () {
          if (!window.PE_ROAM || typeof PE_ROAM.ff !== 'function') return;
          var sweep = function () { try { for (var i = 0; i < units.length; i++) { var u = units[i]; if (u.team === 1 && !u.dead && !u.scenery) { u.hp = 0; u.dead = true; } } } catch (_) {} };
          var f0 = PE_ROAM.ff;
          PE_ROAM.ff = function (steps, dt) { steps = steps || 0;
            for (var n = 0; n < steps; n += 20) { sweep(); f0.call(this, Math.min(20, steps - n), dt); }
            sweep(); return PE_WINDOW.state().shifts; };
        }, 0); });""")
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)

        def enter_world():
            p.wait_for_timeout(1200)
            p.click("#mmWorld")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1500)
            return err

        # ------------------------------------------------------------------ a. the card opens roam
        p.goto(URL + "#world")
        err = enter_world()
        check(err is None, "World card started the roam (%s)" % (err or "ok"))
        if err:
            return finish(br, errors, fails)
        s0 = ev("""({ map: MAP, open: PE_OW.isOpen(), owShown: !!document.getElementById('owOv') && document.getElementById('owOv').style.display !== 'none',
            site: PE_ROAM.site.id, civ: myCiv, vill: units.filter(u => u.team === 0 && u.type === 'vill').length, other: units.filter(u => !(u.team === 0 && (u.type === 'vill' || u.type === 'hob'))).length,
            bld0: buildings.filter(b => b.team === 0).map(b => b.type), foeBld: buildings.filter(b => b.team === 1 && !b.scenery).length, scen: buildings.filter(b => b.scenery).length,
            res: res[0], age: AGE[0], aiOff: ai.next > time + 1e8, started: started, over: over, popCap: popCap.slice(), startVisible: document.getElementById('startOv').style.display })""")
        check(not s0["open"] and not s0["owShown"], "the World card opened the game view, not the overview map")
        check(s0["site"] == "sc-stirling" and s0["civ"] == "sco", "starts at the civ's home settlement (Stirling for Scotland)")
        check(s0["vill"] == 5 and s0["other"] == 0 and s0["bld0"] == ["tc", "house"] and s0["foeBld"] == 0, "start: a Town Center, one House (so 5 villagers + the scout are not housed) and 5 villagers, nothing else, no rival")
        check(s0["res"] == {"w": 350, "f": 600, "g": 250, "s": 100} and s0["age"] == 2, "standard stock, Feudal Age")
        check(s0["aiOff"] and s0["started"] and not s0["over"], "no AI in the open world, the game is running")
        check(s0["scen"] >= 3 and s0["popCap"][1] == 0, "the home region has settlement scenery (%d parts) that adds no pop cap (popCap %s)" % (s0["scen"], s0["popCap"]))
        ev("if (PE_ROAM.hudNow) PE_ROAM.hudNow(); 0")
        try: p.wait_for_function("(document.getElementById('roamPlace') || {}).textContent", timeout=30000)   # the caption is filled by the 0.25 s HUD tick: poll, never read it blind
        except Exception: pass
        hud = ev("document.getElementById('roamPlace').textContent + ' | ' + document.getElementById('roamPos').textContent")
        check("Stirling" in hud and "home" in hud.lower(), "the HUD names the place (%s)" % hud)
        check(ev("(() => { const f = tr('Near {0}', 'Reims'); return typeof tr === 'function' && f.includes('Reims') && ['Map', 'Home', 'Open country', 'At home', '{0} km {1} of home', 'In {0}', 'Near {0}', 'north-east', 'Hamlet'].every(k => window.ES && ES[k]); })()"), "player-facing roam strings have Spanish entries")
        ev("zoom = 0.85; PE_ROAM.snap()"); p.wait_for_timeout(500)
        p.screenshot(path=str(out / "roam_home.png"))

        # ------------------------------------------------------------------ b. settlements as real places
        pick = """(want) => { const S = PE_WINDOW.state(); const c = (s) => PE_WINDOW.cityOf(S, s);
            const l = S.sites.filter(s => s.t === want.t && !!c(s).water === want.water && c(s).parts.length >= want.min && s.gx > 600 && s.gy > 400 && s.gx < 2200 && s.gy < 2200);
            const s = l[want.i || 0]; return s ? { id: s.id, name: s.name, gx: s.gx, gy: s.gy, idx: s.idx, parts: c(s).parts.length } : null; }"""
        cases = [({"t": 4, "water": False, "min": 3}, "Hamlet"), ({"t": 3, "water": False, "min": 40}, "Town"), ({"t": 2, "water": False, "min": 60}, "City"),
                 ({"t": 1, "water": False, "min": 80}, "Great city"), ({"t": 1, "water": True, "min": 60}, "Great city")]
        for want, rank in cases:
            site = ev(pick, want)
            if not site:
                check(False, "found a %s sample" % rank); continue
            ev("([gx, gy]) => PE_ROAM.teleport(gx, gy + 3)", [site["gx"], site["gy"]]); p.wait_for_timeout(1800)
            r = ev("""(idx) => { const S = PE_WINDOW.state(), s = S.sites[idx], c = PE_WINDOW.cityOf(S, s), inWin = PE_WINDOW.sceneryParts(S);
                const eng = buildings.filter(b => b.scenery && b.site === idx);
                const key = (x, y, t) => t + ':' + x + ',' + y;
                const want = new Set(c.parts.filter(q => inWin.includes(q)).map(q => key(q.x, q.y, q.type))), have = new Set(eng.map(b => key(b.tx + S.ox, b.ty + S.oy, b.type)));
                const cnt = (t) => c.parts.filter(q => q.type === t).length;
                if (PE_ROAM.hudNow) PE_ROAM.hudNow();   // the caption refreshes on a 0.25 s tick: force it (a loaded runner reads it stale)
                const label = document.getElementById('roamPlace').textContent;
                return { name: s.name, rank: c.rank, nParts: c.parts.length, nIn: inWin.filter(q => q.site === idx).length, nEng: eng.length, same: want.size === have.size && [...want].every(k => have.has(k)),
                  walls: cnt('stonewall'), gates: cnt('gate'), towers: cnt('tower'), keep: cnt('castle'), houses: cnt('house'), quay: c.parts.filter(q => q.role === 'quay').length, water: !!c.water,
                  inside: eng.every(b => b.tx >= 0 && b.ty >= 0 && b.tx + b.size <= MAP && b.ty + b.size <= MAP && b.done && b.team === 1 && b.hp === b.maxhp), label: label,
                  nonEdge: c.parts.filter(q => !inWin.includes(q)).every(q => q.x < S.ox || q.y < S.oy || q.x + q.size > S.ox + MAP || q.y + q.size > S.oy + MAP) }; }""", site["idx"])
            tag = "%s %s (%s)" % (rank, r["name"], "water" if r["water"] else "inland")
            check(r["rank"] == rank and r["same"] and r["inside"] and r["nonEdge"], "%s: %d parts, %d in the window, the engine holds exactly those (scenery rule), names/ranks right" % (tag, r["nParts"], r["nEng"]))
            check(r["name"] in r["label"], "%s: the HUD says '%s'" % (tag, r["label"]))
            if rank == "Hamlet":
                check(r["walls"] == 0 and r["houses"] >= 2, "hamlet has houses and no wall (%d houses)" % r["houses"])
            elif rank == "Town":
                check(r["walls"] >= 20 and r["gates"] >= 1 and r["houses"] >= 5, "town: wall %d, gate %d, houses %d" % (r["walls"], r["gates"], r["houses"]))
            elif rank == "City":
                check(r["walls"] >= 30 and r["gates"] >= 1 and r["keep"] == 1 and r["towers"] >= 3, "city: wall %d, gates %d, keep %d, towers %d" % (r["walls"], r["gates"], r["keep"], r["towers"]))
            else:
                check((r["keep"] == 1 or r["water"]) and r["towers"] >= 6 and r["gates"] >= (2 if r["water"] else 3) and r["houses"] >= 15, "great city: keep, %d towers, %d gates, %d houses" % (r["towers"], r["gates"], r["houses"]))
            if r["water"]:
                check(r["quay"] >= 1, "%s: a quay (market / wood yards) on the water side (%d)" % (tag, r["quay"]))
            if rank == "Great city" and not r["water"]:
                ev("zoom = 0.6; PE_ROAM.snap()"); p.wait_for_timeout(300)
                ev("""(idx) => { const S = PE_WINDOW.state(), s = S.sites[idx], c = PE_WINDOW.cityOf(S, s); const g = c.parts.filter(q => q.role === 'gate')[0];
                    if (g) { let dx = g.x - s.gx, dy = g.y - s.gy; const L = Math.hypot(dx, dy) || 1; PE_ROAM.teleport(g.x + dx / L * 4, g.y + dy / L * 4); zoom = 0.6; PE_ROAM.snap();
                      const a = w2s(s.gx - S.ox, s.gy - S.oy), b = w2s(g.x + dx / L * 4 - S.ox, g.y + dy / L * 4 - S.oy); camX = (a[0] + b[0]) / 2; camY = (a[1] + b[1]) / 2; clampCam(); } }""", site["idx"])
                p.wait_for_timeout(900); p.screenshot(path=str(out / "roam_city.png")); ev("zoom = 0.85; PE_ROAM.snap()")
        # determinism: a fresh instance gives the same layout checksum
        det = ev("""() => { const S0 = PE_WINDOW.state(), s0 = S0.sites.find(s => s.id === 'fr-paris'); const sum = (S) => { const s = S.sites.find(q => q.id === 'fr-paris'); return JSON.stringify(PE_WINDOW.cityOf(S, s).parts.map(q => [q.type, q.x, q.y, q.size])); };
            const a = sum(S0), S1 = PE_WINDOW.create(S0.world, { G: S0.G, F: S0.F, win: S0.WIN, cx: S0.world.W / 2, cy: S0.world.H / 2 }); const b = sum(S1); return [a === b, a.length]; }""")
        check(det[0] and det[1] > 500, "the city layout is a pure function of the world (fresh instance, same Paris, %d bytes)" % det[1])
        # the straddling rule survives shifts: away and back gives the same set
        sh = ev("""() => { const S = PE_WINDOW.state(); const snap = () => JSON.stringify(buildings.filter(b => b.scenery).map(b => [b.type, b.tx + S.ox, b.ty + S.oy]).sort());
            const a = snap(), ox = S.ox, oy = S.oy; PE_WINDOW.shiftTo(ox + S.CH, oy); const mid = snap(), edgeOk = buildings.filter(b => b.scenery).every(b => b.tx >= 0 && b.ty >= 0 && b.tx + b.size <= MAP && b.ty + b.size <= MAP);
            PE_WINDOW.shiftTo(ox, oy); return [a === snap(), a !== mid, edgeOk, buildings.filter(b => b.scenery).length, PE_WINDOW.sceneryParts(S).length]; }""")
        check(sh[0] and sh[1] and sh[2] and sh[3] == sh[4], "scenery after a shift away and back is identical; none ever crosses the window edge (%d parts)" % sh[3])

        # ------------------------------------------------------------------ c. blocking, no targeting, no pop / victory effects
        blk = ev("""() => { const S = PE_WINDOW.state(); const h = buildings.filter(b => b.scenery && b.type === 'house')[0], w = buildings.filter(b => b.scenery && b.type === 'stonewall')[0];
            const tw = buildings.filter(b => b.scenery && b.type === 'tower')[0];
            const o = { house: !!h, wall: !!w, tower: !!tw };
            if (h) { o.houseGrid = grid[h.ty * MAP + h.tx]; o.housePass = passable(h.tx, h.ty, 0); o.pick = entityAt(h.cx, h.cy) === h; }
            if (w) { o.wallGrid = grid[w.ty * MAP + w.tx]; o.wallPass = passable(w.tx, w.ty, 0); }
            for (const hh of buildings.filter(b => b.scenery && b.type === 'house')) { // a path to the far side of a house goes round it
              const sx = hh.tx - 2, sy = hh.ty, tx = hh.tx + 3, ty = hh.ty; if (!passable(sx, sy, 0) || !passable(tx, ty, 0)) continue; const pth = findPath(sx, sy, tx, ty, 0); if (!pth) continue;
              o.path = pth.length; o.pathHits = pth.filter(q => Math.floor(q[0]) >= hh.tx && Math.floor(q[0]) < hh.tx + hh.size && Math.floor(q[1]) >= hh.ty && Math.floor(q[1]) < hh.ty + hh.size).length; break; }
            if (tw) { const u = units.find(x => x.team === 0 && !x.dead); u.x = tw.tx - 1.2; u.y = tw.ty + 0.5; u.lx = u.x; u.ly = u.y; u.path = null; o.hp0 = u.hp; o.uid = u.id; o.twHp = tw.hp; }
            return o; }""")
        check(blk["house"] and blk["housePass"] is False and blk["houseGrid"] != 1 and not blk.get("pick"), "a scenery house blocks the grid and cannot be picked or selected")
        check(blk["wall"] and blk["wallPass"] is False, "a scenery wall blocks movement")
        check(blk.get("path", 0) > 0 and blk.get("pathHits", 1) == 0, "the path planner walks round a scenery house (%s steps, 0 inside)" % blk.get("path"))
        ev("PE_ROAM.ff(300)")
        after = ev("""(id) => { const u = units.find(x => x.id === id); const tw = buildings.filter(b => b.scenery && b.type === 'tower')[0]; return { hp: u.hp, max: u.maxhp, twHp: tw && tw.hp, arrows: arrows.length }; }""", blk["uid"])
        check(after["hp"] == after["max"] and after["arrows"] == 0, "a scenery tower never shoots the player's villagers (hp %s/%s)" % (after["hp"], after["max"]))
        ev("units.forEach(u => { if (u.team === 0) { u.order = { type: 'idle' }; u.path = null; } }); PE_ROAM.snap()")
        # walk a villager at a wall: it ends outside
        wall = ev("""() => { const S = PE_WINDOW.state(); const w = buildings.filter(b => b.scenery && b.type === 'stonewall')[0]; const u = units.find(x => x.team === 0 && !x.dead);
            u.x = w.tx + 0.5; u.y = w.ty - 3.5; u.path = null; u.order = { type: 'idle' }; orderMove([u], w.tx + 0.5, w.ty + 0.5); return { id: u.id, wx: w.tx, wy: w.ty }; }""")
        ev("PE_ROAM.ff(200)")
        wi = ev("(id) => { const u = units.find(x => x.id === id); return !buildings.some(b => b.scenery && u.x >= b.tx && u.x < b.tx + b.size && u.y >= b.ty && u.y < b.ty + b.size); }", wall["id"])
        check(wi, "a unit ordered into a wall stops outside it")
        # victory / defeat / pop: the home Town Center falling ends nothing in the open world
        vic = ev("""() => { const tcs = buildings.filter(b => b.team === 0 && b.type === 'tc'); const hadTc = tcs.length; let dormTc = PE_WINDOW.dormantCounts().buildings;
            return { hadTc: hadTc, dormTc: dormTc, over: over, popCap1: popCap[1], pop1: units.filter(u => u.team === 1 && !u.dead && !u.enc && !u.gar).length, popCap0: popCap[0], pop0: popOf(0) }; }""")
        check(vic["popCap1"] == 0 and vic["pop1"] == 0 and vic["over"] is False, "pop is unaffected by scenery (rival cap %s, rival pop %s), nobody has won" % (vic["popCap1"], vic["pop1"]))
        check(vic["popCap0"] >= 5, "the sleeping home Town Center still counts for the pop cap (%s)" % vic["popCap0"])

        # ------------------------------------------------------------------ d. walk from one city to another
        pair = ev("""() => { const S = PE_WINDOW.state(), P = PE_ROAM.info().home; const camps = PE_RENC.list('bandits');   // the walk is about the window shifts, not about a fight: no bandit camp within 16 tiles of the line
            const ok = (A, B) => { const n = 40; for (let i = 0; i <= n; i++) { const x = Math.round(A.gx + (B.gx - A.gx) * i / n), y = Math.round(A.gy + (B.gy - A.gy) * i / n);
              const cx = Math.floor(x / S.CH), cy = Math.floor(y / S.CH); PE_WINDOW.ensure(S, cx, cy); const gi = y * S.G + x; if (S.T[gi] === 2 || (S.FL[gi] & 4)) return false; if (camps.some(q => Math.hypot(q.gx - x, q.gy - y) < 16)) return false; } return true; };
            // not Paris: with its river inside the walls the group's greedy hop steering stalls there, which is not what this walk checks
            const big = S.sites.filter(s => s.t <= 3 && s.gx > 700 && s.gy > 300 && s.gx < 1500 && s.gy < 1500 && s.id !== 'fr-paris');
            for (const A of big) for (const B of big) { const d = Math.hypot(A.gx - B.gx, A.gy - B.gy); if (A !== B && d >= 70 && d <= 150 && ok(A, B)) return { a: { id: A.id, name: A.name, gx: A.gx, gy: A.gy }, b: { id: B.id, name: B.name, gx: B.gx, gy: B.gy }, d: d }; }
            return null; }""")
        check(pair is not None, "found two cities with a land route (%s)" % (pair and "%s to %s, %d tiles" % (pair["a"]["name"], pair["b"]["name"], pair["d"])))
        if pair:
            ev("([gx, gy]) => PE_ROAM.teleport(gx, gy + 12)", [pair["a"]["gx"], pair["a"]["gy"]]); p.wait_for_timeout(500)
            sh0 = ev("PE_WINDOW.state().shifts")
            ev("([gx, gy]) => PE_ROAM.go(gx, gy + 6)", [pair["b"]["gx"], pair["b"]["gy"]])
            mid_shot = False; arrived = False
            for i in range(60):
                ev("PE_ROAM.ff(120)")
                st = ev("""() => { const i = PE_ROAM.info(); const S = PE_WINDOW.state(); return { d: i.group.n ? 0 : 0, g: i.group, goal: i.goal, shifts: i.shifts, vill: units.filter(u => u.team === 0 && u.type === 'vill').length + S.dormant.size * 0 } }""")
                if not mid_shot and st["g"]["gx"] > min(pair["a"]["gx"], pair["b"]["gx"]) - 1000:
                    pass
                dd = ((st["g"]["gx"] - pair["b"]["gx"]) ** 2 + (st["g"]["gy"] - pair["b"]["gy"]) ** 2) ** .5
                if not mid_shot and dd < pair["d"] * 0.5:
                    ev("zoom = 0.85; PE_ROAM.snap()"); p.wait_for_timeout(500); p.screenshot(path=str(out / "roam_walk.png")); mid_shot = True
                if dd < 12:
                    arrived = True; break
            p.wait_for_timeout(2000)
            fin = ev("""(b) => { const i = PE_ROAM.info(), S = PE_WINDOW.state(); const dorm = [...S.dormant.values()]; const vills = units.filter(u => u.team === 0 && u.type === 'vill').length + dorm.reduce((n, r) => n + r.units.filter(u => u.team === 0 && u.type === 'vill').length, 0);
                const tcs = buildings.filter(x => x.type === 'tc' && !x.scenery).length + dorm.reduce((n, r) => n + r.buildings.filter(x => x.type === 'tc').length, 0);
                const sc = PE_WINDOW.sceneryParts(S).length; return { g: i.group, shifts: S.shifts, vills: vills, tcs: tcs, scen: buildings.filter(x => x.scenery).length, scenExp: sc, label: document.getElementById('roamPlace').textContent, over: over, err: PE_ROAM.err }; }""", pair["b"])
            dd = ((fin["g"]["gx"] - pair["b"]["gx"]) ** 2 + (fin["g"]["gy"] - pair["b"]["gy"]) ** 2) ** .5
            check(dd < 14, "walked from %s to %s in the game view (%.0f tiles from the gate of %s)" % (pair["a"]["name"], pair["b"]["name"], dd, pair["b"]["name"]))
            check(fin["shifts"] - sh0 >= 2, "the walk passed %d window shifts" % (fin["shifts"] - sh0))
            check(fin["vills"] == 5 and fin["tcs"] == 1 and not fin["over"], "villagers (5) and the Town Center (1, asleep) preserved across the walk")
            check(fin["scen"] == fin["scenExp"] and fin["scen"] > 0, "scenery of the destination is in place (%d parts); HUD: %s" % (fin["scen"], fin["label"]))
            check(pair["b"]["name"] in fin["label"], "the HUD says where we are")

        # ------------------------------------------------------------------ e. persistence of what was built at home
        for attempt in range(6):          # the hop steering can stop at a coast (a walk that cannot progress stops by itself, test_roam_goal): ask again from where it stopped
            ev("PE_ROAM.go(PE_ROAM.info().home.x, PE_ROAM.info().home.y, true)")
            for i in range(60):
                ev("PE_ROAM.ff(150)")
                # the walk is done only when there is no goal AND the group is home: with a party away, PE_ROAM.go() hands the order to
                # PE_HOME and leaves R.goal null, so a null goal alone read as "arrived" after one 7.5 s fast-forward of a 128 km walk
                st = ev("(() => { const i = PE_ROAM.info(); return { goal: i.goal, d: Math.hypot(i.group.gx - i.home.x, i.group.gy - i.home.y) }; })()")
                if st["goal"] is None and st["d"] < 15: break
            if ev("(() => { const i = PE_ROAM.info(); return Math.hypot(i.group.gx - i.home.x, i.group.gy - i.home.y); })()") < 15: break
        built = ev("""() => { const S = PE_WINDOW.state(); const tc = buildings.find(b => b.type === 'tc' && !b.scenery); if (!tc) return null;
            let spot = null; for (let r = 5; r < 14 && !spot; r++) for (let dy = -r; dy <= r && !spot; dy++) for (let dx = -r; dx <= r && !spot; dx++) { const x = tc.tx + dx, y = tc.ty + dy; if (canPlace(x, y, 2)) spot = [x, y]; }
            const h = mkBuilding(0, 'house', spot[0], spot[1], true); res[0].w = 123; res[0].g = 321; recalcPop();
            return { gx: h.tx + S.ox, gy: h.ty + S.oy, tc: [tc.tx + S.ox, tc.ty + S.oy], ox: S.ox, oy: S.oy, popCap: popCap[0], scen: buildings.filter(b => b.scenery).length }; }""")
        check(built is not None, "back home with the Town Center awake and a house built at %s" % (built and [built["gx"], built["gy"]]))
        # leave for a while so the home sleeps, then save
        ev("([gx, gy]) => PE_ROAM.teleport(gx + 120, gy + 10)", [built["gx"], built["gy"]])
        ev("units.forEach(u => { if (u.team === 1 && !u.dead) { u.hp = 0; u.dead = true } })")   # an English bandit camp lies out there: this test is about the sleeping village, not about the camp killing the walkers
        ev("PE_ROAM.ff(40)")
        away = ev("(() => { const S = PE_WINDOW.state(); return { ox: S.ox, oy: S.oy, vill: units.filter(u => u.team === 0 && u.type === 'vill').length + [...S.dormant.values()].reduce((n, r) => n + r.units.filter(u => u.team === 0 && u.type === 'vill').length, 0), dorm: PE_WINDOW.dormantCounts(), res: res[0], scen: buildings.filter(b => b.scenery).length, time: time }; })()")
        check(away["dorm"]["buildings"] >= 2, "the home (Town Center and house) sleeps in its chunk (%s)" % away["dorm"])
        ev("autosaveNow()")
        keys = ev("({ roam: !!localStorage.getItem('pe_save_v1:roam'), side: !!localStorage.getItem('pe_roam_v1'), cont: localStorage.getItem('pe_save_v1'), saves: PE_ROAM.saves, saveErr: PE_ROAM.saveErr })")
        check(keys["roam"] and keys["side"] and keys["cont"] is None, "autosave wrote the roam slot and the sidecar, not the Continue slot (%s)" % json.dumps(keys))
        p.reload(); err = enter_world()
        check(err is None, "re-entered after a reload (%s)" % (err or "ok"))
        back = ev("""() => { const S = PE_WINDOW.state(); return { restored: PE_ROAM.restored, ox: S.ox, oy: S.oy, dorm: PE_WINDOW.dormantCounts(), res: res[0], scen: buildings.filter(b => b.scenery).length, scenExp: PE_WINDOW.sceneryParts(S).length,
            vill: units.filter(u => u.team === 0 && u.type === 'vill').length + [...S.dormant.values()].reduce((n, r) => n + r.units.filter(u => u.team === 0 && u.type === 'vill').length, 0), over: over, open: PE_OW.isOpen(), cont: localStorage.getItem('pe_save_v1') }; }""")
        check(back["restored"] and back["ox"] == away["ox"] and back["oy"] == away["oy"], "the roam was restored at the same place (origin %s,%s)" % (back["ox"], back["oy"]))
        vchk = back["dorm"]["buildings"] == away["dorm"]["buildings"] and back["res"] == away["res"] and back["vill"] == away["vill"] == 5
        if not vchk:   # the villagers went missing before this point: print the dead ones and what is live, so the next failure is triaged from the log alone
            print("   diag villagers:", json.dumps(ev("""() => ({ live: units.filter(u => u.team === 0).map(u => ({ type: u.type, dead: !!u.dead, hp: Math.round(u.hp), ord: u.order && u.order.type })), dorm: [...PE_WINDOW.state().dormant.values()].reduce((n, r) => n + r.units.filter(u => u.team === 0 && u.type === 'vill').length, 0) })""")))
        check(vchk, "dormant home, the stock and the villagers came back (%s, %s, vill %s -> %s)" % (back["res"], back["dorm"], away["vill"], back["vill"]))
        check(back["scen"] == back["scenExp"] and back["scen"] == away["scen"] and not back["over"] and not back["open"] and back["cont"] is None, "scenery re-created, still no Continue slot, not the map")
        ev("PE_ROAM.teleport(PE_ROAM.info().home.x + 2, PE_ROAM.info().home.y + 8)"); ev("PE_ROAM.ff(20)")
        print("INFO home walk:", json.dumps(ev("(() => { const i = PE_ROAM.info(); return { g: i.group, home: i.home, goal: i.goal, ox: i.ox, oy: i.oy, tcs: buildings.filter(b => b.type === 'tc' && !b.scenery).length, dorm: i.dormant }; })()")))
        home = ev("""(h) => { const S = PE_WINDOW.state(); const b = buildings.find(x => x.type === 'house' && !x.scenery && x.tx + S.ox === h[0] && x.ty + S.oy === h[1]); const tc = buildings.find(x => x.type === 'tc' && !x.scenery);
            return { house: !!b, done: b && b.done, tc: !!tc && [tc.tx + S.ox, tc.ty + S.oy] }; }""", [built["gx"], built["gy"]])
        check(home["house"] and home["done"] and home["tc"] == built["tc"], "the house you built is still there at the same tile, next to the same Town Center")

        # ------------------------------------------------------------------ f. one economy
        gold = ev("""() => { const tc = buildings.find(x => x.type === 'tc' && !x.scenery); const u = units.find(x => x.team === 0 && x.type === 'vill' && !x.dead);
            let best = null, bd = 1e9; resources.forEach(r => { if (r.kind === 'gold' && !r.dead) { const d = Math.hypot(r.gx - tc.cx, r.gy - tc.cy); if (d < bd) { bd = d; best = r; } } });
            if (!best) return null; res[0].g = 100; setGather(u, best); return { d: bd, g0: res[0].g }; }""")
        check(gold is not None, "a gold deposit is in the home window (%.0f tiles from the Town Center)" % (gold and gold["d"] or -1))
        if gold:
            for i in range(80):
                ev("PE_ROAM.ff(150)")
                if ev("res[0].g") > gold["g0"]: break
            g1 = ev("res[0].g")
            if g1 <= gold["g0"]: print("   diag:", json.dumps(ev("units.filter(x => x.team === 0 && x.type === 'vill').map(x => ({dead: !!x.dead, hp: Math.round(x.hp), order: x.order && x.order.type, carry: x.carry, kind: x.carryKind || x.ckind, x: +x.x.toFixed(1), y: +x.y.toFixed(1)}))")))
            check(g1 > gold["g0"], "a villager mined gold into the home stock (%d -> %d)" % (gold["g0"], g1))

        # ------------------------------------------------------------------ g. the optional Map
        ev("PE_ROAM.teleport(PE_ROAM.info().home.x + 3, PE_ROAM.info().home.y + 5); PE_ROAM.snap()")
        p.click("#mm")                         # a short tap on the minimap opens the big map (the Map button is gone)
        p.wait_for_function("PE_OW.isOpen() && PE_OW.state().ready && PE_OW.state().frames > 0", timeout=120000); p.wait_for_timeout(1500)
        mp = ev("""() => { const S = PE_WINDOW.state(), g = PE_ROAM.info().group, st = PE_OW.state(); const cx = S.c0x + (g.gx + .5) / S.F, cy = S.c0y + (g.gy + .5) / S.F;
            return { army: st.army, cx: cx, cy: cy, chip: document.getElementById('owGoldN').textContent, g: res[0].g, prompt: document.getElementById('owEnterP').style.display, paused: paused, follow: st.follow, roster: PE_OW.econ.roster(), grp: PE_WINDOW.group().length, open: st.open }; }""")
        check(mp["open"] and abs(mp["army"]["x"] - mp["cx"]) < 2.5 and abs(mp["army"]["y"] - mp["cy"]) < 2.5, "a tap on the minimap opens the overview with the army marker at the roam position (%.1f,%.1f vs %.1f,%.1f)" % (mp["army"]["x"], mp["army"]["y"], mp["cx"], mp["cy"]))
        check(str(mp["g"]) == mp["chip"] and mp["paused"] and mp["prompt"] == "none" and sum(mp["roster"].values()) == mp["grp"] and mp["grp"] >= 1, "the treasury chip is the home stock (%s), the game waits, no Enter prompt, roster %s" % (mp["chip"], mp["roster"]))
        p.screenshot(path=str(out / "roam_map.png"))
        ev("PE_OW.econ.addGold(40)")
        check(ev("res[0].g") == mp["g"] + 40, "gold added on the map goes into the home stock (one economy)")
        ev("(() => { const a = PE_OW.econ.army(); PE_OW.orderTo(Math.floor(a.x) + 5, Math.floor(a.y)); PE_OW.advance(20); })()")
        before = ev("PE_ROAM.info().group")
        p.click("#owBack"); p.wait_for_timeout(400)
        cl = ev("({ open: PE_OW.isOpen(), paused: paused, goal: PE_ROAM.info().goal, mapOpen: PE_ROAM.mapOpen })")
        check(not cl["open"] and not cl["paused"] and not cl["mapOpen"], "Back returns to the roam and the game runs again")
        check(cl["goal"] is not None, "the army sent on the map makes the group walk there (goal %s)" % cl["goal"])
        ev("PE_ROAM.ff(900)"); after = ev("PE_ROAM.info().group")
        check(after["gx"] - before["gx"] > 6, "the group walked east (%.1f tiles)" % (after["gx"] - before["gx"]))

        # ------------------------------------------------------------------ h. the edges
        fr = ev("""() => { const S = PE_WINDOW.state(), w = S.world; const ex = Math.floor((w.W - S.c0x) * S.F), mid = Math.floor((w.H / 2 - S.c0y) * S.F); let water = 0, wild = 0, n = 0, rockLike = 0;
            for (let y = mid - 60; y <= mid + 60; y += 6) for (let x = ex + 12; x < Math.min(S.G - 2, ex + 70); x += 6) { PE_WINDOW.ensure(S, Math.floor(x / S.CH), Math.floor(y / S.CH)); const gi = y * S.G + x; n++; if (S.T[gi] === 2) water++; if (S.FL[gi] & 4) rockLike++; else wild += S.FD[gi] > 200 ? 1 : 0; }
            let wn = 0, ww = 0; for (let y = mid - 30; y <= mid + 30; y += 10) for (let x = 6; x < 60; x += 6) { PE_WINDOW.ensure(S, Math.floor(x / S.CH), Math.floor(y / S.CH)); wn++; if (S.T[y * S.G + x] === 2) ww++; }
            return { n: n, water: water, rockLike: rockLike, forest: wild, wn: wn, ww: ww, ex: ex, G: S.G, bgOk: true }; }""")
        check(fr["n"] > 20 and fr["water"] == 0 and (fr["rockLike"] + fr["forest"]) >= fr["n"] * 0.9, "beyond the baked data in the east: impassable mountain and forest, not water (%d tiles: %d rock, %d forest, %d water)" % (fr["n"], fr["rockLike"], fr["forest"], fr["water"]))
        check(fr["ww"] >= fr["wn"] * 0.8, "the west beyond the data is sea (%d/%d water)" % (fr["ww"], fr["wn"]))
        ev("PE_ROAM.teleport(%d, %d)" % (fr["ex"] + 30, 1300)); ev("zoom = 0.6; PE_ROAM.snap()"); p.wait_for_timeout(700)
        wild_px = ev("""() => { const c = document.getElementById('c') || document.querySelector('canvas'); return !!c; }""")
        p.screenshot(path=str(out / "roam_east_edge.png"))

        # ------------------------------------------------------------------ victory/defeat on a clean page: the home Town Center falling ends nothing
        ev("localStorage.clear(); PE_ROAM.save = () => ({ ok: false })"); p.reload(); err = enter_world()
        fin2 = ev("""() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); damage(tc, 99999, 1, null); for (let i = 0; i < 40; i++) { time += 0.05; update(0.05); } checkEnd();
            return { over: over, tcs: buildings.filter(b => b.type === 'tc' && !b.dead).length, endShown: document.getElementById('endOv') && document.getElementById('endOv').style.display }; }""")
        check(fin2["over"] is False and fin2["tcs"] == 0, "losing the home Town Center in the open world is not a defeat or a win (over=%s)" % fin2["over"])

        # ------------------------------------------------------------------ frame cost inside a big city (informational)
        ev("""() => { const S = PE_WINDOW.state(); const s = S.sites.find(x => x.name === 'London'); PE_ROAM.teleport(s.gx, s.gy + 3); zoom = 0.85; PE_ROAM.snap(); }""")
        p.wait_for_timeout(600)
        perf = ev("""() => { const N = 60, t0 = performance.now(); for (let i = 0; i < N; i++) render(); const r = (performance.now() - t0) / N; const t1 = performance.now(); for (let i = 0; i < 100; i++) update(0.016); return { render_ms: r, update_ms: (performance.now() - t1) / 100, scenery: buildings.filter(b => b.scenery).length }; }""")
        print("INFO London window:", json.dumps(perf))
        check(perf["render_ms"] < 120 and perf["update_ms"] < 20, "frame cost in the middle of London is sane (render %.1f ms, update %.2f ms, %d scenery parts)" % (perf["render_ms"], perf["update_ms"], perf["scenery"]))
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
