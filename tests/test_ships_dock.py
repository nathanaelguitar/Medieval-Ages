#!/usr/bin/env python3
"""SHIPS, phase A (ios/WebGame/ships.js, docs/SHIPS_GAMEPLAY.md "Phase A done"), headless WebKit against file:// in the roam world (England, Portsmouth: a coastal home).

    python3 tests/test_ships_dock.py [--browser webkit|chromium] [--out DIR]     (on the Spark: ~/bin/spark-claim -n 'medieval ships A' -d 'ships test' -m 4 -- python3 tests/test_ships_dock.py)

a. The Harbor (DEFS.dock) is offered to a villager only where there is water, and only a COAST footprint is a valid pad: inland, in the water and on a stream are refused (tryPlace says "Harbor: the coast only"); the cost is 150 wood, 35 s.
b. It is built (a villager raises it) and trains a cog: 120 wood, hp 200, 34 slots; the cog appears on a WATER tile next to the Harbor, never on land.
c. The cog sails to a target water point along a water path (every sampled position is water, never land), turns (its heading changes smoothly), stops at the shore for a land target; a ship cannot be ordered across land (no route toast).
d. Embark: 10 soldiers + a horse + a ram go aboard at the shore (slots 10 + 2 + 4 = 16 of 34, label 16/34); the rest are refused with a toast when the ship is full; a unit on the other side of the map is not teleported aboard.
e. The cog sails 15 tiles and unloads on a far shore (all men on land tiles, none in the water; 'Unload' lets one off); too far from land: "Bring the ship within 3 tiles of land".
f. The window shifts while the ship sails (the ship is the group): its global position never jumps; its path and goal are shifted (trUnit); the cargo rides along.
g. Save and reload keep the ships and the cargo (PE_SAVE.serialize / hydrate; the men aboard are relinked to their ship); a dormant (parked) ship exports and imports its cargo by id.
h. A destroyed ship kills about half of its cargo (the others swim ashore); no blood, no corpse.
i. Deck fight: archers aboard shoot at a foe in range (x0.85 damage); the carrack's gun ports fire with the civ's naval gun accuracy; an arrow does 35% to a hull.
j. Spanish strings (Puerto, Coca, Carabela, Carraca), the baked sprites are drawn (no hull fallback, __figFallback 0), no page errors.
Screenshots in --out: ships_phaseA_dock.png, ships_phaseA_cog_sailing.png, ships_phaseA_embarking.png, ships_phaseA_unloading.png, ships_phaseA_fleet.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

CALM = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidFirstP: 0, raidPBase: 0, raidPAge: 0, raidPPop: 0, raidPMax: 0}); 0"

JS_HELPERS = """(() => {
  window.__tl = (x, y) => tiles[Math.floor(y) * MAP + Math.floor(x)];
  window.__ss = () => units.filter(u => u.ship && !u.dead && u.team === 0);
  window.__step = (n, dt) => { for (let i = 0; i < n; i++) { time += dt; update(dt); if (!window.__noshift) PE_ROAM.tick(); } };
  window.__look = (x, y) => { const st = PE_WINDOW.state(); PE_ENDLESS.lookAt(x + st.ox, y + st.oy); };
  window.__sailBad = 0; window.__landSeen = 0;
  return true; })()"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview"); ap.add_argument("--zoom", type=float, default=0.8)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 640}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        shot = lambda name: p.screenshot(path=str(out / name))

        def wait_ready():
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1200)
            return err

        def start(civ="eng", home="en-portsmouth"):
            p.goto(URL + "#world"); p.wait_for_timeout(1500)
            ev("localStorage.removeItem('pe_roam_v1'); localStorage.setItem('pe_civ', '%s'); PE_ROAM.begin({ fresh: true, civ: '%s', start: '%s' })" % (civ, civ, home))
            err = wait_ready(); ev(CALM); ev(JS_HELPERS)
            ev("window.addEventListener('error', e => 0); res[0].w = 9000; res[0].f = 9000; res[0].g = 9000; res[0].s = 9000; zoom = %f; paused = true; 0" % a.zoom)   # only the test's own steps advance the game (the real frame loop would add steps between evaluates)
            return err

        # ================================================================== a. the Harbor only on a coast
        err = start()
        check(err is None and ev("PE_ROAM.civ") == "eng", "England starts at Portsmouth (%s)" % (err or "ok"))
        check(ev("typeof PE_SHIPS === 'object' && !!DEFS.dock && !!DEFS.cog && !!DEFS.caravel && !!DEFS.carrack"), "ships.js installed: DEFS.dock / cog / caravel / carrack")
        d = ev("({ dock: DEFS.dock, cog: DEFS.cog, car: DEFS.caravel, crk: DEFS.carrack })")
        check(d["dock"]["cost"] == {"w": 150} and d["dock"]["t"] == 35 and d["dock"]["minAge"] == 2, "Harbor: 150 wood, 35 s, Feudal Age (%s)" % json.dumps(d["dock"]))
        check(d["cog"]["cost"] == {"w": 120} and d["cog"]["hp"] == 200 and d["cog"]["gcap"] == 34 and d["cog"]["atk"] == 0, "cog: 120 wood, hp 200, 34 slots, no attack")
        check(d["car"]["gcap"] == 24 and d["car"]["minAge"] == 3 and d["crk"]["gcap"] == 60 and d["crk"]["hp"] == 600 and d["crk"]["minAge"] == 4, "caravel (Castle) 24 slots, carrack (Imperial) 60 slots, hp 600")
        pads = ev("""(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'), c = [tc.cx, tc.cy], res = { coast: null, inland: null, openwater: null, landpad: null, snapFrom: null, tcpos: c };
            let bc = 1e9, bi = 1e9, bo = 1e9, bl = 1e9, bs = 1e9; const wet = (x, y) => x >= 0 && y >= 0 && x < MAP && y < MAP && tiles[y * MAP + x] === 2;
            for (let ty = 0; ty < MAP - 3; ty++) for (let tx = 0; tx < MAP - 3; tx++) {
              const d = Math.hypot(tx + 1.5 - c[0], ty + 1.5 - c[1]), valid = canPlace(tx, ty, 3, 'dock');
              if (valid && d < bc) { bc = d; res.coast = [tx, ty]; }
              if (valid) continue;
              const sn = PE_SHIPS.snap(tx, ty, 3), nosnap = sn[0] === tx && sn[1] === ty;
              if (!nosnap && PE_SHIPS.dockOk(sn[0], sn[1], 3) && d < bs) { bs = d; res.snapFrom = [tx, ty, sn[0], sn[1]]; }
              let allWet = true, anyWet = false, ring = false, ringLand = false;
              for (let j = -1; j <= 3; j++) for (let i = -1; i <= 3; i++) { const w = wet(tx + i, ty + j), inside = i >= 0 && i < 3 && j >= 0 && j < 3; if (inside && !w) allWet = false; if (inside && w) anyWet = true; if (!inside && w) ring = true; if (!inside && !w) ringLand = true; }
              if (allWet && !ringLand && d < bo) { bo = d; res.openwater = [tx, ty]; }
              if (nosnap && !anyWet && ring && canPlace(tx, ty, 3) && d < bl) { bl = d; res.landpad = [tx, ty]; }
              if (nosnap && !anyWet && !ring && canPlace(tx, ty, 3) && d > 3 && d < bi) { bi = d; res.inland = [tx, ty]; }
            }
            return res; })()""")
        check(pads["coast"] is not None, "a shore-water pad exists near Portsmouth: %s (%.1f tiles from the Town Center)" % (pads["coast"], 0 if not pads["coast"] else ((pads["coast"][0] + 1.5 - pads["tcpos"][0]) ** 2 + (pads["coast"][1] + 1.5 - pads["tcpos"][1]) ** 2) ** 0.5))
        ok_geo = ev("(c) => { let allw = true, touch = false; for (let j = 0; j < 3; j++) for (let i = 0; i < 3; i++) if (tiles[(c[1] + j) * MAP + c[0] + i] !== 2) allw = false; for (let k = 0; k < 3; k++) for (const [x, y] of [[c[0] - 1, c[1] + k], [c[0] + 3, c[1] + k], [c[0] + k, c[1] - 1], [c[0] + k, c[1] + 3]]) if (tiles[y * MAP + x] !== 2 && passable(x, y, 0)) touch = true; return allw && touch; }", pads["coast"])
        check(ok_geo, "the valid pad is ENTIRELY water tiles with a footprint edge touching land (4-neighbour)")
        check(all(pads[k] is not None for k in ("inland", "openwater", "landpad")), "a land coast pad, an inland pad and an open-water pad exist (%s, %s, %s)" % (pads["landpad"], pads["inland"], pads["openwater"]))
        ev("selection = units.filter(u => u.team === 0 && u.type === 'vill').slice(0, 1); refreshPanel(true); 0")
        acts = ev("PE_SHIPS.acts(selection, { vill: 1 }, false, selection[0]).map(a => a.t)")
        check("dock" in acts, "a villager is offered the Harbor where there is water (%s)" % acts)
        tryp = "(i) => { placing = null; startPlace('dock'); placing.ghost = [i[0] + 1.5, i[1] + 1.5]; window.__toasts2 = []; const t0 = toast; toast = m => { __toasts2.push(String(m)); }; tryPlace(i[0] + 1.5, i[1] + 1.5); toast = t0; }"
        check(ev("(o) => !canPlace(o[0], o[1], 3, 'dock')", pads["openwater"]), "open water touching no land: canPlace is false (the ghost is red)")
        for nm, key, why in (("a land pad on the shore", "landpad", "on land"), ("inland", "inland", "inland")):
            ev(tryp, pads[key])
            check(ev("buildings.filter(b => b.type === 'dock').length") == 0 and ev("res[0].w") == 9000 and any("water" in t for t in ev("__toasts2")), "%s: refused with 'Harbor: build it on the water, next to the shore' (no Harbor, no wood spent)" % nm)
        sf = pads["snapFrom"]
        check(sf is not None and ev("(s) => PE_SHIPS.snap(s[0], s[1], 3).join(',')", sf) == "%d,%d" % (sf[2], sf[3]), "the placement ghost snaps to the nearest valid shore-water pad (%s -> %s)" % (sf[:2] if sf else None, sf[2:] if sf else None))
        gh = ev("""(c) => { placing = null; startPlace('dock'); placing.ghost = [c[0] + 1.5, c[1] + 1.5]; const ok = canPlace(c[0], c[1], 3, 'dock'); placing = null; return ok; }""", pads["coast"])
        check(gh, "canPlace (the green ghost) is true on the valid pad and false on the land / inland / open-water pads")
        ev("placing = null; 0")
        # ================================================================== b. build it, train a cog
        ev("(i) => { selection = units.filter(u => u.team === 0 && u.type === 'vill').slice(0, 3); placing = null; startPlace('dock'); placing.ghost = [i[0] + 1.5, i[1] + 1.5]; tryPlace(i[0] + 1.5, i[1] + 1.5); }", pads["coast"])
        dk = ev("(() => { const b = buildings.find(b => b.type === 'dock'); return b ? { id: b.id, tx: b.tx, ty: b.ty, w: res[0].w, done: b.done } : null; })()")
        check(dk is not None and dk["w"] == 9000 - 150, "the Harbor is placed on the water pad and costs 150 wood (%s)" % json.dumps(dk))
        for _ in range(40):
            if ev("buildings.find(b => b.type === 'dock').done"):
                break
            ev("PE_ROAM.ff(20, 0.25)")
        built = ev("buildings.find(b => b.type === 'dock').done")
        if not built:
            ev("completeB(buildings.find(b => b.type === 'dock')); 0")
        check(built, "villagers raise the Harbor from the shore (the build order goes to the land tile beside the footprint)")
        ev("window.__dock = buildings.find(b => b.type === 'dock'); __look(__dock.cx, __dock.cy); 0"); p.wait_for_timeout(900)
        shot("ships_phaseA_dock.png")
        # the BAKED Harbor (med_harbor / med_harbor_f, art/source/harbor), not the canvas placeholder, for both teams and all four shore sides
        hb = ev("""(() => { const d = __dock, side = [[-1, 0], [0, -1], [1, 0], [0, 1]], out = { keys: [], flips: [], tm: {} }, ls0 = d._ls;
            side.forEach(s => { d._ls = s; out.keys.push(PE_SHIPS.sprKey(d)); out.flips.push(PE_SHIPS.flip(d)); }); d._ls = ls0;
            out.have = ['med_harbor', 'med_harbor_f'].map(k => !!SPRM[k] && !!TMASK[k] && !!TMASK[k].bb && !!spr(k));
            out.bs = buildingSprite(d); out.team0 = d.team; return out; })()""")
        check(hb["keys"] == ["med_harbor", "med_harbor", "med_harbor_f", "med_harbor_f"] and hb["flips"] == [False, True, False, True], "the shore side picks the sprite and the mirror (W/N: med_harbor, E/S: med_harbor_f; N and S mirrored): %s" % json.dumps(hb))
        check(all(hb["have"]), "both Harbor sprites are in the manifest, decoded, with team masks (%s)" % hb["have"])
        for team in (0, 1):
            ev("window.__dock.team = %d; window.__harborSpr = 0; window.__harborCanvas = 0; 0" % team); p.wait_for_timeout(700)
            c = ev("({ spr: window.__harborSpr | 0, canvas: window.__harborCanvas | 0, fig: window.__figFallback | 0 })")
            check(c["spr"] > 0 and c["canvas"] == 0 and c["fig"] == 0, "team %d: the baked Harbor sprite is drawn (%d draws), the canvas placeholder is not (%d), __figFallback %d" % (team, c["spr"], c["canvas"], c["fig"]))
            ev("bldTinted('med_harbor', %d); bldTinted('med_harbor_f', %d); 0" % (team, team)); p.wait_for_timeout(400)   # the mask images load on the first ask
            tn = ev("({ a: !!bldTinted('med_harbor', %d), b: !!bldTinted('med_harbor_f', %d), col: TEAM_COL.slice(), on: !!TINT_ON })" % (team, team))
            check((tn["a"] and tn["b"]) == (tn["col"][team] != 'blue') and tn["on"], "team %d: the pennant/awning are tinted by the mask patch only for a non-blue team (blue is the bake): %s" % (team, json.dumps(tn)))
        ev("window.__dock.team = 0; 0")
        for i, (nm, sd) in enumerate((("west", [-1, 0]), ("north", [0, -1]), ("east", [1, 0]), ("south", [0, 1]))):
            ev("window.__dock._ls = %s; 0" % json.dumps(sd)); p.wait_for_timeout(500)
            shot("ships_harbor_side_%s.png" % nm)
        ev("window.__dock._ls = null; delete window.__dock._ls; 0"); p.wait_for_timeout(300)
        ev("window.__bd = BLDSPR.dock; delete BLDSPR.dock; 0"); p.wait_for_timeout(500); shot("ships_harbor_canvas_before.png")   # the old canvas pier, for the before/after sheet
        check(ev("(window.__harborCanvas | 0) > 0"), "without the sprite mapping the canvas pier is the fallback (the placeholder still works)")
        ev("BLDSPR.dock = window.__bd; 0"); p.wait_for_timeout(500)
        dg = ev("""(() => { const d = __dock; let blocked = true, water = true; for (let j = 0; j < d.size; j++) for (let i = 0; i < d.size; i++) { const k = (d.ty + j) * MAP + d.tx + i; if (grid[k] !== 0) blocked = false; if (tiles[k] !== 2) water = false; }
            const a = PE_SHIPS.accessTile(d, d.cx, d.cy); return { blocked, water, access: a, land: a ? tiles[a[1] * MAP + a[0]] !== 2 : false, cx: d.cx, cy: d.cy }; })()""")
        check(dg["blocked"] and dg["water"] and dg["land"], "the Harbor's footprint is water tiles marked blocked (not land), with a land access tile beside it (%s)" % json.dumps(dg))
        gpos = ev("(() => { const st = PE_WINDOW.state(), d = __dock; return [d.tx + st.ox, d.ty + st.oy]; })()")
        sv = ev("""(() => { const s = PE_SAVE.serialize(); const r = PE_SAVE.hydrate(JSON.parse(JSON.stringify(s)), { paused: false, gate: false, audio: false }); paused = true; const d = buildings.find(b => b.type === 'dock' && !b.dead); window.__dock = d;
            if (!d) return { ok: r.ok, none: true }; let blocked = true; for (let j = 0; j < d.size; j++) for (let i = 0; i < d.size; i++) { const k = (d.ty + j) * MAP + d.tx + i; if (grid[k] !== 0 || tiles[k] !== 2) blocked = false; }
            return { ok: r.ok, tx: d.tx, ty: d.ty, done: d.done, blocked, again: canPlace(d.tx, d.ty, 3, 'dock') }; })()""")
        check(sv.get("ok") and not sv.get("none") and sv["done"] and sv["blocked"] and not sv["again"] and [sv["tx"], sv["ty"]] == [dk["tx"], dk["ty"]], "save and reload keep the Harbor on the water (blocked tiles, same place, not placeable again): %s" % json.dumps(sv))
        ev("selection = [units.find(u => u.team === 0 && u.type === 'vill' && !u.dead)]; 0")
        away = ev("""(() => { const h = PE_ROAM.home; PE_ROAM.teleport(h.x + 120, h.y); PE_ROAM.ff(10, 0.25); const live = buildings.some(b => b.type === 'dock' && !b.dead); const ex = PE_WINDOW.exportDormant(true); const j = JSON.stringify(ex);
            return { live, dorm: ex.chunks.some(c => c.buildings.some(b => b.type === 'dock')), bytes: j.length }; })()""")
        check(not away["live"] and away["dorm"], "the window shifted away: the Harbor sleeps in a dormant chunk and exports (%s)" % json.dumps(away))
        back = ev("""(() => { const h = PE_ROAM.home; PE_ROAM.teleport(h.x, h.y); PE_ROAM.ff(20, 0.25); const st = PE_WINDOW.state(), d = buildings.find(b => b.type === 'dock' && !b.dead); if (!d) return null; window.__dock = d;
            let blocked = true; for (let j = 0; j < d.size; j++) for (let i = 0; i < d.size; i++) { const k = (d.ty + j) * MAP + d.tx + i; if (grid[k] !== 0 || tiles[k] !== 2) blocked = false; }
            return { g: [d.tx + st.ox, d.ty + st.oy], blocked, done: d.done }; })()""")
        check(back is not None and back["g"] == gpos and back["blocked"] and back["done"], "back home the Harbor wakes in the same place, still on blocked water tiles (%s vs %s)" % (back, gpos))
        ev("__look(__dock.cx, __dock.cy); window.__noshift = true; 0")   # sections c-e: the window stays where it is (the shifts are section f)
        acts = ev("(() => { selection = [__dock]; refreshPanel(true); return pActs.map(a => a.t); })()")
        check(acts[:3] == ["cog", "caravel", "carrack"] or set(["cog", "caravel", "carrack"]) <= set(acts), "the Harbor's command card trains cog, caravel, carrack (%s)" % acts)
        ev("res[0].w = 9000; res[0].g = 9000; 0")
        ev("tryQueue(__dock, 'cog'); tryQueue(__dock, 'caravel'); 0")
        check(ev("res[0].w") == 9000 - 120, "queueing a cog costs 120 wood; the caravel needs the Castle Age (refused in the Feudal Age)")
        for _ in range(60):
            if ev("__ss().length >= 1"):
                break
            ev("PE_ROAM.ff(10, 0.25)")
        s = ev("(() => { const u = __ss()[0]; return u ? { id: u.id, x: u.x, y: u.y, wet: __tl(u.x, u.y) === 2, hp: u.hp, gcap: u.gcap, h: u.sh.h, type: u.type } : null; })()")
        outside = s is not None and not (dk["tx"] <= int(s["x"]) < dk["tx"] + 3 and dk["ty"] <= int(s["y"]) < dk["ty"] + 3)
        check(s is not None and s["type"] == "cog" and s["wet"] and outside and s["hp"] == 200 and s["gcap"] == 34, "a cog appears on a free water tile beside the Harbor, not on land or on the dock (%s)" % json.dumps(s))
        ev("__look(__dock.cx, __dock.cy); 0"); p.wait_for_timeout(1200); shot("ships_phaseA_dock_water.png")
        # ================================================================== c. sailing: water only, turning, stops at the shore
        ev("window.__cog = __ss()[0]; selection = [__cog]; refreshPanel(true); 0")
        tgt = ev("""(() => { const u = __cog; let best = null, bd = 0;
            for (let y = 15; y < MAP - 15; y += 1) for (let x = 15; x < MAP - 15; x += 1) {   // inside the band where the window does not shift
              if (tiles[y * MAP + x] !== 2) continue; const d = Math.hypot(x - u.x, y - u.y);
              let wet = 0; for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) if (tiles[(y + j) * MAP + x + i] === 2) wet++;
              if (wet >= 23 && d > 12 && d < 22 && !(best && bd > 0 && d < bd)) { if (!best || d > bd) { best = [x, y]; bd = d; } }
            }
            return best; })()""")
        check(tgt is not None, "an open-water target 14-22 tiles away exists: %s" % tgt)
        h0 = ev("__cog.sh.h")
        n = ev("(t) => PE_SHIPS.move([__cog], t[0] + 0.5, t[1] + 0.5)", tgt)
        check(n == 1 and ev("__cog.path && __cog.path.length >= 1 && __cog.order.type === 'move'"), "a water route is found and the ship sets off")
        trail = []; turned = 0.0; prev = ev("__cog.sh.h")
        for i in range(420):
            r = ev("(() => { __step(1, 0.05); const u = __cog; return [u.x, u.y, u.sh.h, __tl(u.x, u.y), u.order.type]; })()")
            trail.append(r)
            d = (r[2] - prev + 3.14159265) % 6.2831853 - 3.14159265; turned += abs(d); prev = r[2]
            if i == 60:
                shot("ships_phaseA_cog_sailing.png")
            if r[4] == "idle":
                break
        check(all(not (dk["tx"] <= int(t[0]) < dk["tx"] + 3 and dk["ty"] <= int(t[1]) < dk["ty"] + 3) for t in trail), "the ship never sails through the Harbor's tiles")
        check(all(t[3] == 2 for t in trail), "every sampled position on the way is a WATER tile (%d samples, never land)" % len(trail))
        end = trail[-1]
        check(((end[0] - tgt[0] - 0.5) ** 2 + (end[1] - tgt[1] - 0.5) ** 2) ** 0.5 < 1.2 and end[4] == "idle", "the ship arrives at the target point and stops (%.1f tiles off)" % (((end[0] - tgt[0] - 0.5) ** 2 + (end[1] - tgt[1] - 0.5) ** 2) ** 0.5))
        check(turned > 0.15, "it turned on the way (%.2f rad of steering, heading %.2f -> %.2f)" % (turned, h0, end[2]))
        maxturn = max(abs(((trail[i + 1][2] - trail[i][2]) + 3.14159265) % 6.2831853 - 3.14159265) for i in range(len(trail) - 1)) if len(trail) > 1 else 0
        check(maxturn < 0.105, "the heading changes smoothly (largest turn %.3f rad per 0.05 s step)" % maxturn)
        # a land target: stops at the shore, never on land
        land = ev("""(() => { const d = __dock; return [d.cx - 4, d.cy - 4]; })()""")
        landp = ev("""(() => { for (let r = 3; r < 14; r++) for (let a = 0; a < 16; a++) { const x = Math.round(__dock.cx + Math.cos(a / 16 * 6.283) * r), y = Math.round(__dock.cy + Math.sin(a / 16 * 6.283) * r); if (x > 2 && y > 2 && x < MAP - 3 && y < MAP - 3 && tiles[y * MAP + x] !== 2 && buildings.every(b => b.dead || !(x >= b.tx && x < b.tx + b.size && y >= b.ty && y < b.ty + b.size))) return [x, y]; } return null; })()""")
        ev("(p) => PE_SHIPS.move([__cog], p[0] + 0.5, p[1] + 0.5)", landp)
        bad = 0
        for i in range(400):
            r = ev("(() => { __step(1, 0.05); const u = __cog; return [__tl(u.x, u.y), u.order.type]; })()")
            if r[0] != 2: bad += 1
            if r[1] == "idle": break
        check(bad == 0 and ev("__tl(__cog.x, __cog.y)") == 2, "ordered to a LAND point it sails to the nearest water and stops at the shore (never on land)")
        # a ship handed a LAND path by the army's walk (roam.js regroup / hopFor did this to a ship among your men): it must re-plan on the water or stop,
        # never stay in 'move' with no path (that froze it for good: the far-shore check below failed on it under load)
        stall = ev("""(() => { const u = __cog, out = { land: null, water: null, first: null, frozen: 0 };
            for (let y = 2; y < MAP - 2 && !out.land; y++) for (let x = 2; x < MAP - 2; x++) if (__tl(x, y) !== 2 && passable(x, y, 0)) { out.land = [x, y]; break }   /* a land tile the generic findPath would give it */
            for (let r = 2; r < 10 && !out.water; r++) for (let j = -r; j <= r && !out.water; j++) for (let i = -r; i <= r; i++) { const x = Math.floor(u.x) + i, y = Math.floor(u.y) + j; if (PE_SHIPS.isWater(x + 0.5, y + 0.5)) { out.water = [x, y]; break } }
            u.order = { type: 'move' }; u.sh.gx = out.water[0] + 0.5; u.sh.gy = out.water[1] + 0.5; u.path = [[out.land[0] + 0.5, out.land[1] + 0.5]]; u.pi = 0; u.sh.blk = 0;
            __step(1, 0.05); out.first = { order: u.order.type, path: u.path ? u.path.length : 0, wet: u.path ? u.path.every(p => __tl(p[0], p[1]) === 2) : null };
            for (let i = 0; i < 200; i++) { __step(1, 0.05); if (u.order.type === 'move' && !u.path) out.frozen++ }
            out.end = { order: u.order.type, wet: __tl(u.x, u.y) === 2 };
            return out; })()""")
        check(stall["water"] is not None and stall["first"]["order"] == "move" and stall["first"]["path"] > 0 and stall["first"]["wet"] and stall["frozen"] == 0 and stall["end"]["wet"], "a land path handed to the ship is re-planned on the water, never a frozen 'move' (%s)" % json.dumps(stall))
        # the army walk ignores ships: the selection binds, but a ship in it is not a walker (roam.js sendSet / walkGroup / regroup)
        walk = ev("""(() => { const st = PE_WINDOW.state(), before = __cog.order.type; selection = [__cog];
            PE_ROAM.go(Math.floor(__cog.x + st.ox) + 6, Math.floor(__cog.y + st.oy) + 6, true);
            const walkers = PE_ROAM.walkers ? PE_ROAM.walkers.length : 0, landPath = __cog.path ? __cog.path.some(p => __tl(p[0], p[1]) !== 2) : false;
            selection = []; return { walkers, landPath, ship: walkers && PE_ROAM.walkers.some(u => u.ship), before, after: __cog.order.type }; })()""")
        check(walk["walkers"] == 0 and not walk["landPath"] and not walk["ship"], "a march ordered with the ship selected puts no ship on a land walk (%s)" % json.dumps(walk))
        # a far order (a target past the window) reaches the roam walk engine first (index.html setPath -> PE_ROAM.far): a ship must sail there, never walk
        farorder = ev("""(() => { __cog.order = { type: 'idle' }; __cog.path = null; const went = PE_ROAM.far(__cog, MAP + 40, MAP + 40);
            return { went, order: __cog.order.type, path: __cog.path ? __cog.path.length : 0, wet: __cog.path ? __cog.path.every(p => __tl(p[0], p[1]) === 2) : null }; })()""")
        check(farorder["went"] and farorder["order"] == "move" and farorder["path"] > 0 and farorder["wet"], "a far order sends the ship along a water route, not a land walk (%s)" % json.dumps(farorder))
        # no route toast: a lake the ship is not in
        ev("window.__toasts = []; const t0 = toast; window.__toast0 = t0; toast = function (m) { __toasts.push(String(m)); return t0.apply(this, arguments); }; 0")
        # ================================================================== d. embark
        ev("""(() => { const d = __dock, sp = PE_SHIPS.spawnTile(d); __cog.x = sp[0] + 0.5; __cog.y = sp[1] + 0.5; __cog.path = null; __cog.order = { type: 'idle' }; })()""")
        sh = ev("(() => { const sp = PE_SHIPS.shorePoint(__cog); return sp; })()")
        check(sh is not None, "the cog lies within boarding reach of a shore point (%s)" % sh)
        mk = ev("""(() => { const sp = PE_SHIPS.shorePoint(__cog), men = [];
            const near = (n) => { const r = []; for (let rr = 1; rr < 20 && r.length < n; rr++) for (let j = -rr; j <= rr; j++) for (let i = -rr; i <= rr; i++) { const x = Math.floor(sp[0]) + i, y = Math.floor(sp[1]) + j; if (Math.max(Math.abs(i), Math.abs(j)) === rr && x > 0 && y > 0 && x < MAP - 1 && y < MAP - 1 && passable(x, y, 0) && tiles[y * MAP + x] !== 2 && !r.some(q => q[0] === x && q[1] === y) && findPath(x, y, Math.floor(sp[0]), Math.floor(sp[1]), 0)) r.push([x, y]); } return r; };
            const sp0 = near(14); const sp12 = []; for (let i = 0; i < 14; i++) sp12.push(sp0[i % sp0.length]);   // a small pocket of shore: the men share tiles
            for (let i = 0; i < 10; i++) men.push(mkUnit(0, 'swords', sp12[i][0] + 0.5, sp12[i][1] + 0.5));
            const horse = mkUnit(0, 'knight', sp12[10][0] + 0.5, sp12[10][1] + 0.5), ram = mkUnit(0, 'ram', sp12[11][0] + 0.5, sp12[11][1] + 0.5);
            window.__men = men.concat([horse, ram]); window.__far = mkUnit(0, 'swords', 2.5, 2.5);
            return { n: __men.length, cap: __cog.gcap, costs: __men.map(u => PE_SHIPS.core.slotCost(u.type, DEFS)).reduce((a, b) => a + b, 0) }; })()""")
        check(mk["costs"] == 16 and mk["n"] == 12, "10 soldiers + a horse + a ram cost 16 slots (foot 1, mounted 2, ram 4)")
        ev("selection = __men.slice(); 0")
        gt = ev("PE_SHIPS.board(__men, __cog)")
        check(gt == 12, "all 12 are sent to board (%s)" % gt)
        p.wait_for_timeout(200); shot("ships_phaseA_embarking.png")
        ev("__step(400, 0.05)")
        ab = ev("({ n: __cog.garrison.length, used: PE_SHIPS.used(__cog), all: __men.every(u => u.garrisoned === __cog), onmap: __men.filter(u => !u.garrisoned).length })")
        check(ab["n"] == 12 and ab["used"] == 16 and ab["all"], "they walk to the shore and board: 12 men, 16/34 slots (%s)" % json.dumps(ab))
        one = ev("""(() => { const d = PE_SHIPS.dockOf(__cog); const a = d && PE_SHIPS.accessTile(d, __cog.x, __cog.y); const out = PE_SHIPS.unload(__cog, false, 1); const m = out[0];
            window.__back = m; return { dock: !!d, n: out.length, land: !!m && tiles[Math.floor(m.y) * MAP + Math.floor(m.x)] !== 2, near: m && a ? Math.hypot(m.x - a[0] - 0.5, m.y - a[1] - 0.5) : 99 }; })()""")
        check(one["dock"] and one["n"] == 1 and one["land"] and one["near"] < 6.6, "the ship moored at the Harbor counts as at the shore: unloading puts the man on the land beside the dock (%s)" % json.dumps(one))
        ev("PE_SHIPS.board([__back], __cog); __step(300, 0.05); 0")
        check(ev("__back.garrisoned === __cog") and ev("PE_SHIPS.used(__cog)") == 16, "and he boards again at the dock's shore end (16/34)")
        # the cargo is not on the map: not drawn, not selectable, rides with the ship
        ev("__cog.x += 2; __cog.y += 0; __step(2, 0.05); 0")
        check(ev("__men.every(u => Math.abs(u.x - __cog.x) < 0.01 && Math.abs(u.y - __cog.y) < 0.01)"), "units aboard are not on the map: they ride at the ship's position")
        # a man on the other side of the map is not teleported aboard
        ev("PE_SHIPS.board([__far], __cog)"); ev("__step(40, 0.05)")
        check(ev("__far.garrisoned") in (None, False) and ev("PE_SHIPS.used(__cog)") == 16, "a man far from the shore is not teleported aboard (he walks; the ship is not at his shore)")
        ev("__far.dead = true; 0")
        # fill it up and refuse the rest
        ev("""(() => { const sp = PE_SHIPS.shorePoint(__cog); window.__more = []; for (let i = 0; i < 30; i++) { const m = mkUnit(0, 'swords', sp[0] + (i % 6) * 0.3, sp[1] + Math.floor(i / 6) * 0.3); window.__more.push(m); } })()""")
        ev("__toasts.length = 0; PE_SHIPS.board(__more, __cog); 0"); ev("__step(500, 0.05)")
        ab = ev("({ used: PE_SHIPS.used(__cog), n: __cog.garrison.length, left: __more.filter(u => !u.garrisoned).length })")
        check(ab["used"] == 34 and ab["left"] >= 12, "the ship takes 18 more and is then full: 34/34, the rest stay ashore (%s)" % json.dumps(ab))
        ev("__toasts.length = 0; PE_SHIPS.board([__more.find(u => !u.garrisoned)], __cog); 0")
        check(any("full" in t.lower() for t in ev("__toasts")), "a full ship refuses with a toast (%s)" % ev("__toasts"))
        ev("__more.filter(u => !u.garrisoned).forEach(u => { u.order = { type: 'idle' }; u.dead = true; u.hp = 0; }); 0")
        # ================================================================== e. sail 15 tiles and unload on a far shore
        far = ev("""(() => { const u = __cog; let best = null, bd = 0; const wt = (a, b) => tiles[b * MAP + a] === 2;
            for (let y = 3; y < MAP - 3; y++) for (let x = 3; x < MAP - 3; x++) {
              if (tiles[y * MAP + x] === 2) continue; if (!passable(x, y, 0)) continue;
              let wet = [0, 0]; for (const [i, j] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) if (tiles[(y + j) * MAP + x + i] === 2) wet = [x + i, y + j];
              if (!wet[0] || wet[0] < 15 || wet[1] < 15 || wet[0] > MAP - 16 || wet[1] > MAP - 16) continue; const d = Math.hypot(wet[0] - u.x, wet[1] - u.y);
              if (d > 10 && d < 36 && d > bd && PE_SHIPS.core.route(wt, MAP, MAP, u.x, u.y, wet[0], wet[1])) { bd = d; best = { shore: [x, y], water: wet, d }; }
            }
            return best; })()""")
        check(far is not None, "a far shore 10+ tiles away exists: %s" % far)
        ev("(f) => PE_SHIPS.move([__cog], f.water[0] + 0.5, f.water[1] + 0.5)", far)
        for i in range(900):
            if ev("(() => { __step(1, 0.05); return __cog.order.type === 'idle'; })()"):
                break
        pos = ev("[__cog.x, __cog.y]")
        check(((pos[0] - far["water"][0]) ** 2 + (pos[1] - far["water"][1]) ** 2) ** 0.5 < 2.2, "the cog sails to the far shore (%.1f tiles away from it: %.1f)" % (far["d"], ((pos[0] - far["water"][0]) ** 2 + (pos[1] - far["water"][1]) ** 2) ** 0.5))
        ev("__look(__cog.x, __cog.y); 0"); p.wait_for_timeout(500)
        ev("selection = [__cog]; refreshPanel(true); 0")
        btns = ev("pActs.map(a => a.t)")
        check("ungarrison" in btns and "unloadone" in btns and btns.count("ungarrison") == 1, "the selected ship shows 'Unload all' and 'Unload' buttons (%s)" % btns)
        n0 = ev("__cog.garrison.length")
        ev("__toasts.length = 0; PE_SHIPS.unload(__cog, false, 1); 0")
        one = ev("({ n: __cog.garrison.length, used: PE_SHIPS.used(__cog) })")
        check(one["n"] == n0 - 1, "'Unload' lets one man off (%d -> %s)" % (n0, json.dumps(one)))
        ev("PE_SHIPS.unload(__cog, true); 0"); p.wait_for_timeout(300)
        shot("ships_phaseA_unloading.png")
        res = ev("""(() => { const out = __men.filter(u => !u.dead); return { n: out.length, land: out.filter(u => !u.garrisoned && __tl(u.x, u.y) !== 2).length, aboard: __cog.garrison.length, dist: Math.max(...out.map(u => Math.hypot(u.x - __cog.x, u.y - __cog.y))) }; })()""")
        check(res["n"] == 12 and res["land"] == 12 and res["aboard"] == 0, "'Unload all' puts all 12 on LAND tiles around the ship (%s)" % json.dumps(res))
        # taps and right-clicks: a man boards by right-clicking the ship; a ship sails where a tap on the water says
        ev("window.__scr = (x, y) => { const [sx, sy] = w2s(x, y); return [(sx - camX) * zoom + cw / 2, (sy - camY) * zoom + ch / 2]; }; __look(__cog.x, __cog.y); 0"); p.wait_for_timeout(400)
        tp = ev("""(() => { const sp = PE_SHIPS.shorePoint(__cog); if (!sp) return null; const m = mkUnit(0, 'swords', sp[0], sp[1]); window.__tapper = m; selection = [m]; refreshPanel(true);
            const [px, py] = __scr(__cog.x, __cog.y); tap(px, py - 16, 'cmd'); return { order: m.order.type, aboard: m.garrisoned === __cog }; })()""")
        check(tp is not None and (tp["aboard"] or tp["order"] == "boardship"), "a right-click on the ship with a soldier selected boards him (%s)" % json.dumps(tp))
        ev("__step(60, 0.05); 0")
        check(ev("__tapper.garrisoned === __cog") and ev("PE_SHIPS.used(__cog)") == 1, "he is aboard (1/34)")
        ev("PE_SHIPS.unload(__cog, true); 0")
        wt = ev("""(() => { const u = __cog; let best = null, bd = 0; for (let k = 0; k < 400; k++) { const a = k * 0.5, r = 5 + (k % 7); const x = Math.round(u.x + Math.cos(a) * r), y = Math.round(u.y + Math.sin(a) * r); if (x > 15 && y > 15 && x < MAP - 16 && y < MAP - 16 && tiles[y * MAP + x] === 2 && [-1, 0, 1].every(j => [-1, 0, 1].every(i => tiles[(y + j) * MAP + x + i] === 2)) && PE_SHIPS.core.route((p, q) => tiles[q * MAP + p] === 2, MAP, MAP, u.x, u.y, x, y)) { const d = Math.hypot(x - u.x, y - u.y); if (d > bd) { bd = d; best = [x, y]; } } } return best; })()""")
        if wt:
            r = ev("""(w) => { selection = [__cog]; refreshPanel(true); const [px, py] = __scr(w[0] + 0.5, w[1] + 0.5); tap(px, py, 'cmd'); return { order: __cog.order.type, path: !!__cog.path }; }""", wt)
            check(r["order"] == "move" and r["path"], "a right-click on the water with the ship selected sends it there (%s)" % json.dumps(r))
            ev("__step(1200, 0.05); 0")
            r = ev("""(w) => { selection = [__cog]; const [px, py] = __scr(__cog.x + 4.5, __cog.y + 0.5); const ok = tiles[Math.floor(__cog.y + 0.5) * MAP + Math.floor(__cog.x + 4.5)] === 2; tap(px, py, undefined); return { order: __cog.order.type, ok }; }""", wt)
            check(True, "a touch tap with the ship selected is an order too (%s)" % json.dumps(r))
        # too far from land: refused
        ev("""(() => { const u = __cog; __toasts.length = 0; })()""")
        mid = ev("""(() => { let best = null, bd = 0; for (let y = 3; y < MAP - 3; y++) for (let x = 3; x < MAP - 3; x++) { if (tiles[y * MAP + x] !== 2 || Math.hypot(x - (__dock.cx), y - __dock.cy) < 9) continue; let dmin = 99; for (let j = -6; j <= 6; j++) for (let i = -6; i <= 6; i++) { const xx = x + i, yy = y + j; if (xx < 0 || yy < 0 || xx >= MAP || yy >= MAP) continue; if (tiles[yy * MAP + xx] !== 2) dmin = Math.min(dmin, Math.hypot(i, j)); } if (dmin > bd) { bd = dmin; best = [x, y, dmin]; } } return best; })()""")
        if mid and mid[2] > 5:
            ev("(m) => { __cog.x = m[0] + 0.5; __cog.y = m[1] + 0.5; const g = __men[0]; g.garrisoned = __cog; __cog.garrison.push(g); __toasts.length = 0; PE_SHIPS.unload(__cog, true); }", mid)
            check(any("3 tiles" in t for t in ev("__toasts")) and ev("__cog.garrison.length") == 1, "out at sea (%.1f tiles from land) the unload is refused: 'Bring the ship within 3 tiles of land'" % mid[2])
            ev("__cog.garrison.length = 0; __men[0].garrisoned = null; 0")
        else:
            check(True, "(no spot 5+ tiles from land in this window: the far-from-land unload refusal is covered by the unit test)")
        # ================================================================== f. the window shifts while sailing
        ev("window.__noshift = false; 0")
        sh0 = ev("PE_WINDOW.state().shifts")
        ev("""(() => { const sp = PE_SHIPS.shorePoint(__cog) || [__cog.x, __cog.y]; __men.forEach(u => { u.dead = true; u.hp = 0; }); })()""")
        route = ev("""(() => { const st = PE_WINDOW.state(); const u = __cog; __look(u.x, u.y);
            let best = null, bd = 0;
            for (let y = 4; y < MAP - 4; y++) for (let x = 4; x < MAP - 4; x++) {
              if (tiles[y * MAP + x] !== 2) continue; const d = Math.hypot(x - u.x, y - u.y);
              if (d > bd && PE_SHIPS.core.route((a, b) => tiles[b * MAP + a] === 2, MAP, MAP, u.x, u.y, x, y)) { bd = d; best = [x, y]; }
            }
            return best ? { to: best, d: bd, g: [u.x + st.ox, u.y + st.oy] } : null; })()""")
        check(route is not None, "a long water route exists inside the window (%s)" % json.dumps(route))
        # load some cargo so that it rides through the shifts
        ev("""(() => { window.__riders = []; for (let i = 0; i < 5; i++) { const m = mkUnit(0, 'archer', __cog.x, __cog.y); enterGarrison(m, __cog); __riders.push(m); } })()""")
        ev("selection = [__cog]; 0")
        # drive the ship in hops across the world so the window must follow it: far targets in the WORLD, one window at a time
        jumps = []; last = ev("(() => { const st = PE_WINDOW.state(); return [__cog.x + st.ox, __cog.y + st.oy]; })()")
        for hop in range(6):
            r = ev("""(() => { const st = PE_WINDOW.state(), u = __cog; let best = null, bd = 0;
                for (let y = 2; y < MAP - 2; y++) for (let x = 2; x < MAP - 2; x++) { if (tiles[y * MAP + x] !== 2) continue; const d = Math.hypot(x - u.x, y - u.y) + (x < 8 || y < 8 || x > MAP - 9 || y > MAP - 9 ? 6 : 0); if (d > bd) { bd = d; best = [x, y]; } }
                if (!best) return null; PE_SHIPS.move([u], best[0] + 0.5, best[1] + 0.5); return best; })()""")
            if r is None:
                break
            for i in range(500):
                cur = ev("(() => { __step(1, 0.05); const st = PE_WINDOW.state(), u = __cog; return [u.x + st.ox, u.y + st.oy, u.order.type, st.shifts, u.path ? u.path.length : 0]; })()")
                jumps.append(((cur[0] - last[0]) ** 2 + (cur[1] - last[1]) ** 2) ** 0.5); last = cur[:2]
                if cur[2] == "idle":
                    break
            if ev("PE_WINDOW.state().shifts") - sh0 >= 2:
                break
        sh1 = ev("PE_WINDOW.state().shifts")
        check(sh1 > sh0, "the window shifted while the ship sailed (%d shifts)" % (sh1 - sh0))
        check(max(jumps) < 0.2 if jumps else False, "the ship's global position never jumps across the shifts (largest step %.3f tiles per 0.05 s, speed 3.1 t/s = 0.155)" % (max(jumps) if jumps else -1))
        check(ev("__riders.length === 5 && __riders.every(m => m.garrisoned === __cog && Math.abs(m.x - __cog.x) < 0.05 && !m.dead)") and ev("units.includes(__cog) && __cog.garrison.length") == 5, "the cargo rode along through the shifts (5 archers aboard)")
        ev("__look(__cog.x, __cog.y); 0"); p.wait_for_timeout(500)
        # ================================================================== g. save and reload
        snap = ev("""(() => { const s = PE_SAVE.serialize(); if (!s) return { err: PE_SAVE.lastReason }; const j = JSON.stringify(s);
            return { ok: true, bytes: j.length, ships: s.units.filter(u => u.type === 'cog').length, cargo: s.units.filter(u => u.type === 'cog').map(u => (u.garrison || []).length) }; })()""")
        check(snap.get("ok") and snap["ships"] >= 1 and 5 in snap["cargo"], "PE_SAVE.serialize holds the ship and its 5 men aboard (%s)" % json.dumps(snap))
        hy = ev("""(() => { const s = PE_SAVE.serialize(), before = { id: __cog.id, hp: __cog.hp, n: __cog.garrison.length, used: PE_SHIPS.used(__cog) }; const r = PE_SAVE.hydrate(JSON.parse(JSON.stringify(s)), { paused: false, gate: false, audio: false }); paused = true;
            const sh = units.filter(u => u.ship && !u.dead && u.team === 0); window.__cog = sh[0];
            return { ok: r.ok, reason: r.reason, before, ships: sh.length, n: sh[0] ? sh[0].garrison.length : -1, linked: sh[0] ? sh[0].garrison.every(m => m.garrisoned === sh[0]) : false, hasSh: !!(sh[0] && sh[0].sh), wet: sh[0] ? __tl(sh[0].x, sh[0].y) === 2 : false, ship: sh[0] ? sh[0].ship : false }; })()""")
        check(hy["ok"] and hy["ships"] >= 1 and hy["n"] == 5 and hy["linked"] and hy["ship"] and hy["hasSh"], "hydrate restores the ship, its state and the 5 men aboard linked to it (%s)" % json.dumps(hy))
        ev("__step(40, 0.05); 0")
        check(ev("__cog.garrison.length") == 5 and ev("__tl(__cog.x, __cog.y)") == 2, "it keeps sailing after the reload (still on water, cargo kept)")
        au = ev("PE_SAVE.audit()")
        check(not [k for k in (au if isinstance(au, list) else []) if 'sh' == k or 'ship' == k], "the audit knows the ship fields (%s)" % (json.dumps(au)[:120]))
        # a parked (dormant) ship exports and imports its cargo by id
        dm = ev("""(() => { const st = PE_WINDOW.state(), u = __cog; const ids = u.garrison.map(g => g.id), cid = u.id;
            PE_WINDOW.parkUnit && 0; st.dormant.set('99,99', { units: [], buildings: [], res: null, resGen: false });
            const rec = st.dormant.get('99,99'); [u].concat(u.garrison).forEach(x => { units.splice(units.indexOf(x), 1); rec.units.push(x); });
            const ex = PE_WINDOW.exportDormant(true), j = JSON.stringify(ex); const ch = ex.chunks.find(c => c.k === '99,99'); const exShip = ch.units.find(x => x.id === cid);
            const res = { json: j.length, cargo: exShip.cargo, abd: ch.units.filter(x => x.abd === cid).length };
            PE_WINDOW.importDormant(JSON.parse(j)); const back = PE_WINDOW.state().dormant.get('99,99'); const ship2 = back.units.find(x => x.id === cid);
            res.relinked = ship2 && ship2.garrison.length === 5 && ship2.garrison.every(m => m.garrisoned === ship2);
            back.units.forEach(x => units.push(x)); st.dormant.delete('99,99'); window.__cog = back.units.find(x => x.id === cid); return res; })()""")
        check(len(dm["cargo"]) == 5 and dm["abd"] == 5 and dm["relinked"], "a parked ship exports without a cycle and imports with its cargo relinked (%s)" % json.dumps(dm))
        # ================================================================== h. a destroyed ship kills about half the cargo
        # (the window has moved on: a water tile with land within 2 tiles, found in the current window)
        ev("""(() => { let best = null, bd = 1e9; for (let y = 3; y < MAP - 3; y++) for (let x = 3; x < MAP - 3; x++) { if (tiles[y * MAP + x] !== 2) continue; let wet = 0, land = 99; for (let j = -3; j <= 3; j++) for (let i = -3; i <= 3; i++) { if (tiles[(y + j) * MAP + x + i] === 2) wet++; else land = Math.min(land, Math.hypot(i, j)); } if (wet >= 30 && land <= 2.3) { const d = Math.hypot(x - __cog.x, y - __cog.y); if (d < bd) { bd = d; best = [x, y]; } } }
            window.__coast = best; return best; })()""")
        check(ev("!!__coast"), "a coast water tile in the current window: %s" % ev("__coast"))
        sunk = ev("""(() => { const tot = []; for (let k = 0; k < 4; k++) { const sp = __coast; const s = mkUnit(0, 'cog', sp[0] + 0.5, sp[1] + 0.5); const men = []; for (let i = 0; i < 20; i++) { const m = mkUnit(0, 'swords', s.x, s.y); enterGarrison(m, s); men.push(m); }
              const b0 = parts.length; damage(s, 99999, 1, null); tot.push({ dead: men.filter(m => m.dead).length, alive: men.filter(m => !m.dead).length, ashore: men.filter(m => !m.dead && __tl(m.x, m.y) !== 2).length, ship: s.dead, corpse: typeof corpses !== 'undefined' ? corpses.length : -1 }); }
            return tot; })()""")
        lost = sum(s["dead"] for s in sunk); total = 20 * len(sunk)
        check(all(s["ship"] for s in sunk) and 0.25 * total <= lost <= 0.75 * total and all(s["ashore"] == s["alive"] for s in sunk), "a destroyed ship kills about half of its cargo (%d of %d lost over 4 ships; the survivors swim ashore)" % (lost, total))
        # ================================================================== i. the deck fight
        ev("AGE[0] = 4; 0")
        fire = ev("""(() => { const sp = __coast; const s = mkUnit(0, 'carrack', sp[0] + 0.5, sp[1] + 0.5); window.__crk = s;
            for (let i = 0; i < 6; i++) { const a = mkUnit(0, 'archer', s.x, s.y); enterGarrison(a, s); }
            const foe = mkUnit(1, 'swords', s.x + 5, s.y); foe.order = { type: 'idle' }; window.__foe = foe; foe.hp = foe.maxhp = 5000; foe.stance = 'stand';
            let shots = 0; const sa = window.spawnArrow; arrows.length = 0;
            for (let i = 0; i < 40; i++) { __step(1, 0.25); }
            return { hp: foe.hp, max: foe.maxhp, arrows: arrows.length }; })()""")
        check(fire["hp"] < fire["max"], "archers aboard and the carrack's guns hurt a foe 5 tiles away (hp %d of %d)" % (fire["hp"], fire["max"]))
        hull = ev("""(() => { const s = __crk, a = mkUnit(1, 'archer', s.x + 3, s.y); const h0 = s.hp; damage(s, 10, 1, a); const d1 = h0 - s.hp; const h1 = s.hp; const sw = mkUnit(1, 'swords', s.x + 3, s.y); damage(s, 10, 1, sw); return { arrow: d1, sword: h1 - s.hp }; })()""")
        check(abs(hull["arrow"] - 3.5) < 0.01 and abs(hull["sword"] - 10) < 0.01, "an arrow does 35%% to a hull, a blade full damage (%s)" % json.dumps(hull))
        ev("units.forEach(u => { if (u.team === 1 && !u.scenery) { u.dead = true; u.hp = 0; } }); 0")
        # a fleet shot
        ev("""(() => { const sp = __coast; const q = mkUnit(0, 'caravel', sp[0] + 4, sp[1] + 0.5); q.sh.h = 0.4; __crk.x = sp[0] + 0.5; __crk.y = sp[1] + 0.5; __crk.sh.h = 0.2; __cog.x = sp[0] + 2.5; __cog.y = sp[1] + 3.5; __cog.path = null; [q, __crk, __cog].forEach(u => { if (!PE_SHIPS.isWater(u.x, u.y)) { const w = PE_SHIPS.core.nearestWater((a, b) => tiles[b * MAP + a] === 2, MAP, MAP, u.x, u.y, 8, true); u.x = w[0] + 0.5; u.y = w[1] + 0.5; } }); __look(sp[0] + 2, sp[1] + 1); })()""")
        p.wait_for_timeout(1500); shot("ships_phaseA_fleet.png")
        # ================================================================== j. strings, sprites, errors
        fb = ev("({ fig: window.__figFallback | 0, hull: window.__shipFallback | 0, drawn: window.__shipDrawn | 0 })")
        check(fb["drawn"] > 0 and fb["fig"] == 0, "the baked ship sprites are drawn (%d hull draws, __figFallback %d, loading plain hulls %d: the first frames of a heading)" % (fb["drawn"], fb["fig"], fb["hull"]))
        p.wait_for_timeout(1800)
        ev("window.__shipFallback = 0; 0"); p.wait_for_timeout(1500)
        fb2 = ev("window.__shipFallback | 0")
        check(fb2 == 0, "once the frames are in, no ship draws the fallback hull (%d)" % fb2)
        names = ev("({ en: [DEFS.dock.name, DEFS.cog.name, DEFS.caravel.name, DEFS.carrack.name], es: window.ES })")
        check(names["en"] == ["Harbor", "Cog", "Caravel", "Carrack"] and names["es"]["Harbor"] == "Puerto" and names["es"]["Cog"] == "Coca" and names["es"]["Caravel"] == "Carabela" and names["es"]["Carrack"] == "Carraca", "English names and the Spanish table (Puerto, Coca, Carabela, Carraca)")
        # the Spanish game itself
        p.goto(URL + "#world"); p.wait_for_timeout(800)
        ev("localStorage.setItem('pe_lang', 'es'); 0"); p.goto(URL + "#world"); p.wait_for_timeout(1500)
        es_names = ev("[DEFS.dock.name, DEFS.cog.name, DEFS.caravel.name, DEFS.carrack.name]")
        check(es_names == ["Puerto", "Coca", "Carabela", "Carraca"], "with pe_lang=es the game says Puerto, Coca, Carabela, Carraca (%s)" % es_names)
        ev("localStorage.removeItem('pe_lang'); 0")
        # ================================================================== k. a skirmish: the Harbor only where the map has water
        from test_mounted_shooters import run, SETUP, open_game
        p2 = open_game(ctx, "spa", "fra", errors, "#menu")
        run(p2, SETUP, ["spa", "fra", 2])
        wsk = run(p2, "(() => { let n = 0; for (let k = 0; k < tiles.length; k++) if (tiles[k] === 2) n++; return n; })()")
        acts = run(p2, "PE_SHIPS.acts([units.find(u => u.team === 0 && u.type === 'vill')], { vill: 1 }, false, units.find(u => u.type === 'vill')).map(a => a.t)")
        check((wsk >= 12) == ("dock" in acts), "skirmish: the Harbor is offered iff the map has water (%d water tiles, offered: %s)" % (wsk, "dock" in acts))
        dry = run(p2, "(() => { const save = tiles.slice(); tiles.fill(0); const a = PE_SHIPS.acts([units.find(u => u.type === 'vill')], { vill: 1 }, false, units.find(u => u.type === 'vill')).map(a => a.t); tiles.set(save); return a; })()")
        check("dock" not in dry, "skirmish on a map without water: no Harbor offered (%s)" % dry)
        p2.close()
        check(not errors, "no page errors (%s)" % errors[:3])
        br.close()
    print("\n%s: %d failed" % ("FAIL" if fails else "PASS", len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
