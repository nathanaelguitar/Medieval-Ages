#!/usr/bin/env python3
"""SHIP GUNS (ios/WebGame/ships.js GUNS table, docs/SHIPS_GAMEPLAY.md "Ship guns"), headless WebKit against file:// in the roam world (England, Portsmouth).

    python3 tests/test_ships_guns.py [--browser webkit|chromium] [--out DIR]     (on the Spark: ~/bin/spark-claim -n 'medieval ship guns' -d 'ship guns test' -m 8 -- python3 tests/test_ships_guns.py)

a. The gun profiles from history: cog none, caravel falconet (ball, fast, light) + swivel (grape), carrack broadside (ball, heavy, slow) + castle swivels (grape); every profile has a `why`; DEFS carry the ball profile.
b. The guns SHOOT: a carrack beside a foe on the shore and a foe ship: balls spawn (counted), muzzle flashes and smoke at the ports, balls land, damage is dealt; grape hurts men, barely a building.
c. ATTACK GROUND: T / armGround for a carrack and a caravel, not for a cog; the tap picks a spot, the ship sails to WATER within gun range and shells it; friendly fire at full damage; the caravel's range is shorter.
d. An unreachable spot toasts; a normal attack order on a shore building works; double-click selects every carrack on screen.
e. A screenshot of a broadside in progress (ship_broadside.png); no page errors.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL
from test_ships_dock import CALM, JS_HELPERS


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
        ctx = br.new_context(viewport={"width": 1100, "height": 640}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + "#world"); p.wait_for_timeout(1500)
        ev("localStorage.removeItem('pe_roam_v1'); localStorage.setItem('pe_civ', 'eng'); PE_ROAM.begin({ fresh: true, civ: 'eng', start: 'en-portsmouth' })")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000); p.wait_for_timeout(1200)
        ev(CALM); ev(JS_HELPERS)
        ev("res[0].w = 9000; res[0].f = 9000; res[0].g = 9000; zoom = 0.8; paused = true; AGE[0] = 4; window.__noshift = true; 0")
        ev("""(() => { window.__water = (x, y) => tiles[Math.floor(y) * MAP + Math.floor(x)] === 2;
          let best = null, bd = 1e9; const me = units.find(u => u.team === 0);
          for (let y = 8; y < MAP - 8; y++) for (let x = 8; x < MAP - 8; x++) { if (tiles[y * MAP + x] !== 2) continue; let wet = 0, land = 99; for (let j = -6; j <= 6; j++) for (let i = -6; i <= 6; i++) { if (tiles[(y + j) * MAP + x + i] === 2) wet++; else land = Math.min(land, Math.hypot(i, j)); } if (wet >= 90 && land <= 2.3) { const d = Math.hypot(x - me.x, y - me.y); if (d < bd) { bd = d; best = [x, y]; } } }
          window.__coast = best; window.__ev = []; const ap = arrows.push.bind(arrows); arrows.push = (...a) => { a.forEach(r => __ev.push({ grape: !!r.grape, iron: !!r.iron, ship: !!r.ship, gnd: !!r.gnd })); return ap(...a); };
          window.__clear = () => { units.forEach(u => { if (u.team === 1 && !u.scenery) { u.dead = true; u.hp = 0; } }); arrows.length = 0; }; return best; })()""")
        check(ev("!!__coast"), "a coast water tile with open sea: %s" % ev("__coast"))
        # ---------------------------------------------------------------- a. the table
        g = ev("({ G: PE_SHIPS.GUNS, crk: DEFS.carrack, car: DEFS.caravel, cog: DEFS.cog })")
        G = g["G"]
        check(G["cog"] == [] and g["cog"]["atk"] == 0, "the cog has no guns")
        cb = [x for x in G["carrack"] if x["shot"] == "ball"][0]; cg = [x for x in G["carrack"] if x["shot"] == "grape"][0]
        vb = [x for x in G["caravel"] if x["shot"] == "ball"][0]; vg = [x for x in G["caravel"] if x["shot"] == "grape"][0]
        check(cb["rng"] == 10 and vb["rng"] == 6 and cb["cdr"] > vb["cdr"] * 2 and cb["atk"] > vb["atk"] * 2 and cb["n"] == 3, "carrack ball: range 10, slow, heavy, 3 ports; caravel ball: range 6, fast, light (%s / %s)" % (cb, vb))
        check(vg["cdr"] < vb["cdr"] and cg["rng"] < cb["rng"] and vg["vsBld"] <= 0.1 and cg["vsBld"] <= 0.1 and vg["rng"] < vb["rng"], "grape: faster, shorter range, almost nothing against buildings")
        check(all(len(x.get("why", "")) > 40 for k in ("caravel", "carrack", "galley", "nef", "galleon") for x in G[k]) and set(G) >= {"galley", "nef", "galleon"}, "every profile has a history `why`; galley / nef / galleon sit in the table for later")
        check(g["crk"]["rng"] == 10 and g["car"]["rng"] == 6 and g["crk"]["cdr"] == 6 and g["crk"]["splash"] == 1.2, "DEFS carry the ball profile (%s)" % json.dumps({k: g[k]["rng"] for k in ("crk", "car")}))
        bomb = ev("({ r: DEFS.cannon.rng, a: DEFS.cannon.atk, b: DEFS.cannon.bld, t: DEFS.treb.rng })")
        check(cb["rng"] < bomb["r"] < bomb["t"] and cb["atk"] * cb["vsBld"] < bomb["a"] * bomb["b"], "carrack range below the bombard's (%s) and a ball does less to a building than a bombard shot" % bomb["r"])
        # ---------------------------------------------------------------- b. the guns shoot
        r = ev("""(() => { __clear(); const sp = __coast; const s = mkUnit(0, 'carrack', sp[0] + 0.5, sp[1] + 0.5); window.__crk = s; s.hp = s.maxhp = 99999;
            let land = null, bd = 1e9; for (let y = 0; y < MAP; y++) for (let x = 0; x < MAP; x++) { if (tiles[y * MAP + x] === 2 || !passable(x, y, 0)) continue; const d = Math.hypot(x + 0.5 - s.x, y + 0.5 - s.y); if (d > 5 && d < 7 && d < bd) { bd = d; land = [x, y]; } }
            window.__land = land; const foe = mkUnit(1, 'swords', land[0] + 0.5, land[1] + 0.5); foe.hp = foe.maxhp = 9000; foe.stance = 'stand'; foe.order = { type: 'idle' }; window.__foe = foe;
            window.__shipIron = 0; window.__shipGrape = 0; window.__shipGnd = 0; window.__shipBalls = 0; window.__shipMuzzle = 0; window.__shipLands = 0; window.__shipDmg = 0; let maxp = 0;
            for (let i = 0; i < 160; i++) { __step(1, 0.1); maxp = Math.max(maxp, parts.length); }
            return { dist: Math.hypot(foe.x - s.x, foe.y - s.y), hp: foe.hp, balls: window.__shipBalls, muz: window.__shipMuzzle, lands: window.__shipLands, dmg: window.__shipDmg, maxp, iron: window.__shipIron, grape: window.__shipGrape }; })()""")
        check(r["balls"] >= 6 and r["muz"] >= 6 and r["iron"] >= 3 and r["lands"] >= 3, "a carrack fires at a foe on the shore: %d projectiles, %d muzzle flashes, %d landed in 16 s (%s)" % (r["balls"], r["muz"], r["lands"], json.dumps(r)))
        check(r["hp"] < 9000 and r["dmg"] > 0, "and it takes damage (hp %d of 9000)" % r["hp"])
        check(r["maxp"] > 20, "muzzle flash and smoke particles are present (%d at the peak)" % r["maxp"])
        fs = ev("""(() => { __clear(); const s = __crk; s.x = __coast[0] + 0.5; s.y = __coast[1] + 0.5; s.path = null; const e = mkUnit(1, 'carrack', s.x + 6, s.y); if (!__water(e.x, e.y)) { const w = PE_SHIPS.core.nearestWater((a, b) => tiles[b * MAP + a] === 2, MAP, MAP, e.x, e.y, 6, true); e.x = w[0] + 0.5; e.y = w[1] + 0.5; }
            e.hp = e.maxhp = 3000; e.order = { type: 'idle' }; window.__shipBalls = 0; for (let i = 0; i < 200; i++) { __step(1, 0.1); } return { hp: e.hp, d: Math.hypot(e.x - s.x, e.y - s.y), balls: window.__shipBalls }; })()""")
        check(fs["hp"] < 3000 and fs["balls"] > 0, "it also fires at an enemy ship (%s)" % json.dumps(fs))
        cv = ev("""(() => { __clear(); units.filter(u => u.ship).forEach(u => u.dead = true); const sp = __coast; const v = mkUnit(0, 'caravel', sp[0] + 0.5, sp[1] + 0.5); v.hp = v.maxhp = 99999; window.__cv = v;
            let land = null, bd = 1e9; for (let y = 0; y < MAP; y++) for (let x = 0; x < MAP; x++) { if (tiles[y * MAP + x] === 2 || !passable(x, y, 0)) continue; const d = Math.hypot(x + 0.5 - v.x, y + 0.5 - v.y); if (d > 2.4 && d < 3.4 && d < bd) { bd = d; land = [x, y]; } }
            const foe = mkUnit(1, 'swords', land[0] + 0.5, land[1] + 0.5); foe.hp = foe.maxhp = 9000; foe.stance = 'stand'; foe.order = { type: 'idle' };
            window.__shipIron = 0; window.__shipGrape = 0; window.__shipGnd = 0; for (let i = 0; i < 120; i++) __step(1, 0.1);
            return { grape: window.__shipGrape, iron: window.__shipIron, hp: foe.hp }; })()""")
        check(cv["grape"] >= 4 and cv["iron"] >= 3 and cv["hp"] < 9000, "a caravel: its swivel throws grape and its falconet balls at a man 3 tiles away (%s)" % json.dumps(cv))
        gb = ev("""(() => { __clear(); const v = __cv; const L = []; for (let y = 0; y < MAP; y++) for (let x = 0; x < MAP; x++) { const d = Math.hypot(x + 0.5 - v.x, y + 0.5 - v.y); if (tiles[y * MAP + x] !== 2 && passable(x, y, 0) && canPlace(x, y, 2) && d > 2.5 && d < 12) L.push([x, y]); }
            if (!L.length) return null; const q = L[0]; const b = mkBuilding(1, 'house', q[0], q[1], true); b.hp = b.maxhp = 9999; const m = mkUnit(1, 'swords', b.cx + 1.5, b.cy); m.hp = m.maxhp = 9999; m.stance = 'stand';
            const a = { ship: true, grape: true, tx: m.x, ty: m.y, R: 1.6, dmg: 5, bldm: 0.05, shipm: 0.1, team: 0, src: v }; const b0 = b.hp, m0 = m.hp; PE_SHIPS.land(a); const bg = b0 - b.hp, mg = m0 - m.hp;
            const a2 = { ship: true, iron: true, tx: b.cx, ty: b.cy, R: 1.2, dmg: 22, bldm: 1, team: 0, src: v }; const b1 = b.hp; PE_SHIPS.land(a2);
            return { bGrape: bg, mGrape: mg, bBall: b1 - b.hp }; })()""")
        check(gb is not None and gb["bGrape"] < 0.5 and gb["mGrape"] > 1 and gb["bBall"] >= 20, "grape does almost nothing to a building and hurts the man in it; a ball hurts the building (%s)" % json.dumps(gb))
        # ---------------------------------------------------------------- b2. arrows only from bows and from men aboard
        ev("""(() => { window.__sa = { n: 0 }; const sa0 = spawnArrow; spawnArrow = (src, t, d, k) => { __sa.n++; return sa0(src, t, d, k); }; window.__rig = (type, men) => { __clear(); units.filter(u => u.ship).forEach(u => u.dead = true);
              const sp = __coast, s = mkUnit(0, type, sp[0] + 0.5, sp[1] + 0.5); s.hp = s.maxhp = 99999; for (const m of men) { const a = mkUnit(0, m, s.x, s.y); enterGarrison(a, s); }
              let land = null, bd = 1e9; for (let y = 0; y < MAP; y++) for (let x = 0; x < MAP; x++) { if (tiles[y * MAP + x] === 2 || !passable(x, y, 0)) continue; const d = Math.hypot(x + 0.5 - s.x, y + 0.5 - s.y); if (d > 3 && d < 4.2 && d < bd) { bd = d; land = [x, y]; } }
              const f = mkUnit(1, 'swords', land[0] + 0.5, land[1] + 0.5); f.hp = f.maxhp = 99999; f.stance = 'stand'; f.order = { type: 'idle' };
              __sa.n = 0; window.__shipBalls = 0; window.__shipGrape = 0; window.__shipIron = 0; window.__shipBow = 0; window.__shipDeckArrow = 0; window.__shipDeckGun = 0; for (let i = 0; i < 200; i++) __step(1, 0.1);
              return { arrows: __sa.n, balls: window.__shipBalls, grape: window.__shipGrape, iron: window.__shipIron, bow: window.__shipBow, deckA: window.__shipDeckArrow, deckG: window.__shipDeckGun }; }; return true; })()""")
        for t in ("caravel", "carrack"):
            q = ev("(t) => __rig(t, [])", t)
            check(q["arrows"] == 0 and q["balls"] > 0 and q["grape"] > 0 and q["iron"] > 0, "an EMPTY %s over 20 s with a man 3 tiles off: no arrows, only guns (%s)" % (t, json.dumps(q)))
        lb = ev("() => __rig('longboat', [])")
        check(lb["arrows"] > 0 and lb["bow"] > 0 and lb["balls"] == 0, "an empty longboat (no guns) shoots arrows by itself (%s)" % json.dumps(lb))
        cg = ev("() => __rig('cog', [])")
        check(cg["arrows"] == 0 and cg["balls"] == 0, "an empty cog does nothing (it never had a weapon)")
        a1 = ev("() => __rig('caravel', ['archer'])"); a3 = ev("() => __rig('caravel', ['archer', 'archer', 'archer'])")
        check(a1["deckA"] > 0 and a3["deckA"] > a1["deckA"] * 1.8 and a3["balls"] > 0 and a3["arrows"] > 0, "archers aboard a caravel shoot arrows, three shoot about three times as many, and the guns fire as well (%d vs %d arrows; %s)" % (a3["deckA"], a1["deckA"], json.dumps(a3)))
        gn = ev("() => __rig('carrack', ['arquebusier', 'arquebusier', 'arquebusier'])")
        check(gn["deckG"] > 0 and gn["iron"] > 0, "gunners aboard a carrack add hand-gun fire from the deck on top of her guns (%s)" % json.dumps(gn))
        ia = ev("() => __rig('carrack', ['swords', 'swords', 'swords'])")
        check(ia["deckA"] == 0 and ia["deckG"] == 0, "infantry aboard do nothing")
        # ---------------------------------------------------------------- c. attack ground
        ev("__clear(); units.filter(u => u.ship).forEach(u => u.dead = true); 0")
        pl = ev("""(() => { const sp = __coast; const mk = t => { const s = mkUnit(0, t, sp[0] + 0.5, sp[1] + 0.5); s.hp = s.maxhp = 99999; return s; };
            const crk = mk('carrack'), car = mk('caravel'), cog = mk('cog'); window.__s = { crk, car, cog };
            selection = [cog]; const cg0 = canGround(cog), a0 = armGround(); groundPick = false;
            selection = [crk]; const a1 = armGround(), gp1 = groundPick; groundPick = false; refreshPanel(true);
            selection = [car]; const a2 = armGround(); groundPick = false;
            selection = [crk]; refreshPanel(true); const btn = !!document.querySelector('.abtn[data-a="ground"]');
            selection = [cog]; refreshPanel(true); const btnCog = !!document.querySelector('.abtn[data-a="ground"]');
            return { cog: cg0, a0, a1, gp1, a2, btn, btnCog, crk: canGround(crk), car: canGround(car) }; })()""")
        check(pl["crk"] and pl["car"] and not pl["cog"] and pl["a1"] and pl["a2"] and not pl["a0"] and pl["gp1"], "canGround / T arms for the carrack and the caravel, not the cog (%s)" % json.dumps(pl))
        check(pl["btn"] and not pl["btnCog"], "the Ground button shows for a selected gun ship, not for a cog")
        ev("units.forEach(u => { if (u.ship && u.type === 'cog') u.dead = true; }); 0")
        spot = ev("""(() => { const { crk, car } = __s; let best = null; for (let y = 4; y < MAP - 4 && !best; y++) for (let x = 4; x < MAP - 4; x++) { if (tiles[y * MAP + x] === 2 || !passable(x, y, 0)) continue;
              const d = Math.hypot(x + 0.5 - crk.x, y + 0.5 - crk.y); if (d < 13 || d > 18) continue; const a = PE_SHIPS.station(crk, x + 0.5, y + 0.5), b = PE_SHIPS.station(car, x + 0.5, y + 0.5);
              if (a && b) { best = [x, y]; break; } } return best; })()""")
        check(spot is not None, "a land spot 13-18 tiles away with sea in reach of both ships: %s" % spot)
        far = ev("""(() => { let best = null; const crk = __s.crk; for (let y = 4; y < MAP - 4 && !best; y++) for (let x = 4; x < MAP - 4; x++) { if (tiles[y * MAP + x] === 2 || !passable(x, y, 0)) continue; if (!PE_SHIPS.station(crk, x + 0.5, y + 0.5) && Math.hypot(x - crk.x, y - crk.y) < 40) { best = [x, y]; break; } } return best; })()""")
        res = ev("""(sp) => { const { crk, car } = __s; const mine = mkUnit(0, 'swords', sp[0] + 0.5, sp[1] + 0.5); mine.hp = mine.maxhp = 9999; mine.order = { type: 'idle' }; mine.stance = 'stand';
            const foe = mkUnit(1, 'swords', sp[0] + 0.7, sp[1] + 0.5); foe.hp = foe.maxhp = 9999; foe.stance = 'stand'; foe.order = { type: 'idle' }; window.__mine = mine; window.__gfoe = foe;
            __look(sp[0], sp[1]); const s2 = w2s(sp[0] + 0.5, sp[1] + 0.5), px = (s2[0] - camX) * zoom + cw / 2, py = (s2[1] - camY) * zoom + ch / 2;
            selection = [crk]; const armed = armGround(); window.__shipIron = 0; window.__shipGrape = 0; window.__shipGnd = 0; tap(px, py, 'cmd'); const ord = crk.order && crk.order.type;
            let t = 0, inr = null; const wetAll = []; for (let i = 0; i < 1200; i++) { __step(1, 0.05); t += 0.05; wetAll.push(__water(crk.x, crk.y)); const d = Math.hypot(crk.x - sp[0] - 0.5, crk.y - sp[1] - 0.5); if (inr === null && d <= 10) inr = t; }
            return { armed, ord, dist: Math.hypot(crk.x - sp[0] - 0.5, crk.y - sp[1] - 0.5), inr, wet: wetAll.every(x => x), mine: mine.hp, foe: foe.hp, balls: window.__shipIron, gnd: window.__shipGnd, ordAfter: crk.order && crk.order.type, pick: groundPick }; }""", spot)
        check(res["armed"] and res["ord"] == "agnd" and not res["pick"], "T, then a tap on the spot: the carrack takes an 'agnd' order (%s)" % json.dumps(res))
        check(res["dist"] <= 10 and res["wet"] and res["inr"] is not None, "she sailed to within 10 tiles of the spot, on water the whole way (dist %.1f, in range after %s s)" % (res["dist"], res["inr"]))
        check(res["balls"] >= 4 and res["gnd"] >= 4 and res["foe"] < 9999 and res["ordAfter"] == "agnd", "and shells it every reload until another order (%d balls; foe hp %d)" % (res["balls"], res["foe"]))
        check(res["mine"] < 9999, "friendly fire: my own man standing on the spot is hurt too (hp %d of 9999)" % res["mine"])
        res2 = ev("""(sp) => { const { car } = __s; selection = [car]; groundPick = false; armGround(); attackGround(sp[0] + 0.5, sp[1] + 0.5); let t = 0, inr = null; for (let i = 0; i < 1500; i++) { __step(1, 0.05); t += 0.05; const d = Math.hypot(car.x - sp[0] - 0.5, car.y - sp[1] - 0.5); if (inr === null && d <= 6) inr = t; }
            return { dist: Math.hypot(car.x - sp[0] - 0.5, car.y - sp[1] - 0.5), inr, wet: __water(car.x, car.y) }; }""", spot)
        check(res2["inr"] is not None and res2["dist"] <= 6.0 and res2["dist"] < res["dist"] and res2["wet"], "the caravel sails in closer, within 6 tiles (%.1f vs the carrack's %.1f)" % (res2["dist"], res["dist"]))
        # ---------------------------------------------------------------- d. out of reach, attack order, double-click
        if far:
            tt = ev("""(f) => { const { crk } = __s; window.__t = []; const t0 = toast; toast = m => { __t.push(String(m)); }; selection = [crk]; attackGround(f[0] + 0.5, f[1] + 0.5); for (let i = 0; i < 40; i++) __step(1, 0.1); toast = t0; return { t: __t, ord: crk.order && crk.order.type }; }""", far)
            check(any("Out of reach" in x for x in tt["t"]) and tt["ord"] == "idle", "a spot with no water in gun range: toast and the order is dropped (%s)" % json.dumps(tt))
        else:
            print("SKIP no unreachable spot found in this window")
        dd = ev("""() => { __clear(); units.filter(u => u.ship).forEach(u => u.dead = true); const sh = []; for (let i = 0; i < 3; i++) { const q = mkUnit(0, 'carrack', __coast[0] + 0.5 + i * 2.5, __coast[1] + 0.5 + i * 0.5); q.hp = q.maxhp = 99999; sh.push(q); }
            __look(sh[1].x, sh[1].y); const s2 = w2s(sh[1].x, sh[1].y), px = (s2[0] - camX) * zoom + cw / 2, py = (s2[1] - camY) * zoom + ch / 2 - 30;
            selection = []; groundPick = false; lastTap.ty = null; standardHits.length = 0; tap(px, py, 'sel'); const one = selection.length; standardHits.length = 0; tap(px, py, 'sel'); return { one, all: selection.length, ships: selection.every(u => u.type === 'carrack') }; }""")
        check(dd["one"] == 1 and dd["all"] == 3 and dd["ships"], "double-click on a carrack selects all carracks on screen (%s)" % json.dumps(dd))
        ab = ev("""(() => { __clear(); const q = units.filter(u => u.ship && u.team === 0 && !u.dead)[0]; units.filter(u => u.ship && u !== q).forEach(u => u.dead = true); q.x = __coast[0] + 0.5; q.y = __coast[1] + 0.5; q.path = null;
            let land = null, bd = 1e9; for (let y = 4; y < MAP - 4; y++) for (let x = 4; x < MAP - 4; x++) { if (tiles[y * MAP + x] === 2 || !canPlace(x, y, 2)) continue; const d = Math.hypot(x + 1 - q.x, y + 1 - q.y); if (d > 6.5 && d < 8.5 && d < bd) { bd = d; land = [x, y]; } }
            if (!land) return null; const b = mkBuilding(1, 'house', land[0], land[1], true); b.hp = b.maxhp = 4000; __look(b.cx, b.cy); const s2 = w2s(b.cx, b.cy), px = (s2[0] - camX) * zoom + cw / 2, py = (s2[1] - camY) * zoom + ch / 2;
            selection = [q]; tap(px, py, 'cmd'); const ord = q.order && q.order.type;
            for (let i = 0; i < 600; i++) __step(1, 0.1); return { ord, hp: b.hp, max: 4000, d1: Math.hypot(q.x - b.cx, q.y - b.cy) }; })()""")
        check(ab is not None and ab["ord"] == "attack" and ab["hp"] < ab["max"], "a right-click on an enemy building on the shore orders an attack and the carrack bombards it (%s)" % json.dumps(ab))
        # ---------------------------------------------------------------- d2. point blank: a raft touching the hull is not a blind spot
        # The order used to refuse to fire inside 1.2 tiles, so a hull could not shoot what was touching it. Now the ship fires at
        # any distance in range and the scatter closes to nothing at point blank, like the land gun model at distance 0.
        pb = ev("""(() => {
          __clear(); units.filter(u => u.ship).forEach(u => u.dead = true);
          const sp = __coast, s = mkUnit(0, 'carrack', sp[0] + 0.5, sp[1] + 0.5); s.hp = s.maxhp = 99999; s.order = { type: 'idle' };
          const foe = mkUnit(1, 'swords', s.x + 0.4, s.y + 0.4); foe.hp = foe.maxhp = 9999; foe.stance = 'stand'; foe.order = { type: 'idle' };
          const out = { sigma0: PE_SHIPS.sigma(s, 0), sigma05: PE_SHIPS.sigma(s, 0.5), sigma3: PE_SHIPS.sigma(s, 3) };
          window.__shipBalls = 0; window.__shipIron = 0; window.__shipDmg = 0;
          s.order = { type: 'attack', target: foe, auto: false, ok: false };
          for (let i = 0; i < 250; i++) { foe.x = s.x + 0.4; foe.y = s.y + 0.4; __step(1, 0.05); }
          out.balls = window.__shipBalls; out.dmg = window.__shipDmg; out.hp = foe.hp;
          out.d = Math.hypot(foe.x - s.x, foe.y - s.y); out.ord = s.order && s.order.type;
          return out; })()""")
        check(pb["sigma0"] == 0 and pb["sigma05"] < pb["sigma3"], "ship scatter closes to zero at point blank and opens with range (sd 0 / %.3f / %.3f tiles)" % (pb["sigma05"], pb["sigma3"]))
        check(pb["balls"] > 0 and pb["hp"] < 9999, "a carrack ordered at a target %.2f tiles away fires and hits (%d balls, %d damage)" % (pb["d"], pb["balls"], pb["dmg"]))
        check(pb["ord"] == "attack", "the point-blank order is kept, not dropped to idle (%s)" % pb["ord"])
        # ---------------------------------------------------------------- e. a screenshot of a broadside in progress
        ev("""(() => { __clear(); units.filter(u => u.ship).forEach(u => u.dead = true); buildings.filter(b => b.team === 1).forEach(b => b.dead = true); const sp = __coast, s = mkUnit(0, 'carrack', sp[0] + 0.5, sp[1] + 0.5); s.hp = s.maxhp = 99999; window.__sh = s;
            let land = null, bd = 1e9; for (let y = 0; y < MAP; y++) for (let x = 0; x < MAP; x++) { if (tiles[y * MAP + x] === 2 || !passable(x, y, 0)) continue; const d = Math.hypot(x + 0.5 - s.x, y + 0.5 - s.y); if (d > 6 && d < 8 && d < bd) { bd = d; land = [x, y]; } }
            for (let k = 0; k < 4; k++) { const f = mkUnit(1, 'swords', land[0] + 0.5 + k * 0.6, land[1] + 0.5); f.hp = f.maxhp = 9999; f.stance = 'stand'; f.order = { type: 'idle' }; }
            selection = [s]; attackGround(land[0] + 0.5, land[1] + 0.5); __look((s.x + land[0]) / 2, (s.y + land[1]) / 2); 0; })()""")
        ev("window.__shipMuzzle = 0; 0")
        for _ in range(400):
            ev("__step(1, 0.05); 0")
            if ev("window.__shipMuzzle >= 2"):
                ev("for (let i = 0; i < 2; i++) __step(1, 0.05); 0"); break
        p.wait_for_timeout(400); p.screenshot(path=str(out / "ship_broadside.png"))
        fb = ev("({ drawn: window.__shipDrawn | 0 })")
        check(fb["drawn"] > 0, "the baked hull is drawn")
        check(not errors, "no page errors %s" % errors[:3])
        br.close()
    print("\n%d failed" % len(fails) if fails else "\nall passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
