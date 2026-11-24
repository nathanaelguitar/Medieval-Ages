#!/usr/bin/env python3
"""THE OPEN WORLD'S REAL CHALLENGE (ios/WebGame/fortify.js, realm.js fortLevel / fortify, cities.js site.fort, docs/FORTIFIED_TOWNS.md), headless WebKit against file://.

    python3 tests/test_world_challenge.py [--browser webkit|chromium] [--out DIR]

a. LAZY RE-ROSTER at first contact: a camp / garrison spawned at Feudal, left behind, then approached at Castle / Imperial has the roster of the CURRENT age (stamp u.ea); an old save (no stamps) re-rosters on approach;
   a damaged group and a group in view are never touched; a live group out of sight follows a dev-switch age jump.
b. FORTIFIED TOWN GENERATION (pure layouts): walls / gates / towers / keep counts by level, a path through a gate, walls close the ring, deterministic; hamlets keep the old layout byte for byte.
c. PLACEMENT: 10 homes: the nearest fortified town is inside the guarantee, no fortress under 120 km, deterministic plan.
d. IN THE ENGINE: a fortified town has real walls / gates / towers / keep, a neutral town keeps open gates and quiet towers, the first blow flips the town to war and closes the gates, towers shoot, the garrison holds behind the walls,
   a ram party breaches quickly and an infantry party much more slowly, the keep falling ends the garrison, broken parts stay broken across a window shift, the town repairs when its garrison regrows.
e. DIFFICULTY: Easy / Medium / Hard change garrison, siege defenders and tower arrows. REWARDS and the Targets row ("needs siege").
No page errors. Screenshots in --out: world_fortified_t2.png, world_fortified_t3.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

TUNE_FAST = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidFirstP: 1, vikingEnabled: false, raidEnabled: false})"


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
        p.add_init_script(INIT.replace("'pe_civ','sco'", "'pe_civ','spa'"))
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + "#world"); p.wait_for_timeout(1200); p.click("#mmWorld")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
        err = ev("PE_ROAM.err"); p.wait_for_timeout(1200)
        check(err is None, "World card started the roam as Spain (%s)" % (err or "ok"))
        if err:
            return finish(br, errors, fails)
        ev(TUNE_FAST)
        check(ev("typeof PE_FORT === 'object' && typeof PE_REALM.fortOf === 'function' && PE_REALM.towns().some(t => t.ft >= 2)"), "PE_FORT loaded, realm towns carry a fort level")
        set_age = lambda n: ev("(n) => { AGE[0] = n; PE_ENEMY.sync(); return AGE[0]; }", n)
        ff = lambda n, dt=0.25: ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])
        home = ev("PE_ROAM.home")

        def rescue(x, y):
            # the camp section can end with the starting party wiped by a hostile camp; the sections after it are about towns,
            # so a fresh party is spawned at the spot the test wants to look at rather than skipping the rest of the file
            n = ev("() => PE_WINDOW.group().length")
            if n: return n
            ev("() => { const S = PE_WINDOW.state(); for (let i = 0; i < 8; i++) mkUnit(0, 'swords', S.ox + 26 + (i % 4) * 0.6, S.oy + 26 + Math.floor(i / 4) * 0.6); }")
            print("WARNING: the party was gone; spawned 8 swordsmen at %s,%s" % (round(x), round(y)))
            return ev("() => PE_WINDOW.group().length")

        def go(gx, gy, steps=40):
            # a teleport can refuse (the party was parked by the last shift): ask again rather than leave the window behind
            rescue(gx, gy)
            for i in range(6):
                ok = ev("([x, y]) => PE_ROAM.teleport(x, y)", [gx, gy]); ff(steps)
                if ok:
                    # the teleport returns true once the window has moved; confirm the party really is near the spot
                    far = ev("([x, y]) => { const S = PE_WINDOW.state(), us = units.filter(u => u.team === 0 && !u.dead && !u.garrisoned); if (!us.length) return 1e9; const mx = us.reduce((s, u) => s + u.x, 0) / us.length, my = us.reduce((s, u) => s + u.y, 0) / us.length; return Math.hypot(mx + S.ox - x, my + S.oy - y); }", [gx, gy])
                    if far < 24: return True
                    print("WARNING: teleport to %s,%s landed %.0f tiles off, retry %d" % (round(gx), round(gy), far, i + 1))
                p.wait_for_timeout(250); ff(6)
            print("WARNING: teleport to %s,%s refused six times" % (round(gx), round(gy)))
            return False

        # ------------------------------------------------------------------ a. lazy re-roster at first contact
        camps = ev("""() => PE_RENC.list('bandits').filter(q => PE_RENC.place(q.id) && !(q.data && q.data.gentle) && q.tier >= 2).slice(0, 40).map(q => ({ id: q.id, tier: q.tier, civ: (q.data && q.data.civ) || null }))""")
        check(len(camps) >= 5, "at least 5 non-gentle tier>=2 camps to test with (%d)" % len(camps))
        cA, cB, cC, cD, cE = camps[0], camps[1], camps[2], camps[3], camps[4]
        BY = """(id) => { const us = units.filter(u => u.enc === id && !u.dead), by = {}; us.forEach(u => by[u.type] = (by[u.type] || 0) + 1); return { by, n: us.length, ea: Array.from(new Set(us.map(u => u.ea))) }; }"""
        EXP = """(c) => { const r = PE_ENC.banditForce(c.tier, c.civ || 'default'), by = {}; Object.keys(r).forEach(k => by[k] = r[k]); return by; }"""
        # the arquebusier's sprites load lazily: a camp that spawns in the moment before they are in rolls them back into archers (enemyage.js)
        EXPF = """(c) => { const r = PE_ENC.banditForce(c.tier, c.civ || 'default'), by = {}; Object.keys(r).forEach(k => by[k] = r[k]); if (by.arquebusier) { by.archer = (by.archer || 0) + by.arquebusier; delete by.arquebusier; } return by; }"""
        def visit(c, dx=-22):
            rescue(ev("(id) => PE_RENC.place(id).gx", c["id"]), ev("(id) => PE_RENC.place(id).gy", c["id"]))
            ev("""([id, dx]) => { const P = PE_RENC.place(id); PE_ROAM.teleport(P.gx + dx, P.gy); }""", [c["id"], dx]); ff(40)
        def leave():
            ev("() => { const h = PE_ROAM.home; PE_ROAM.teleport(h.x, h.y); }"); ff(40)
        def sleeping(c):
            return ev("""(id) => { let n = 0; PE_WINDOW.state().dormant.forEach(r => r.units.forEach(u => { if (u.enc === id && !u.dead) n++; })); return n; }""", c["id"])
        set_age(2); visit(cA); r2 = ev(BY, cA["id"])
        check(r2["n"] > 0 and r2["ea"] == [2], "tier-%d camp met at Feudal: %d men stamped with the Feudal age (%s)" % (cA["tier"], r2["n"], json.dumps(r2["by"])))
        leave(); check(sleeping(cA) == r2["n"], "left behind, the camp sleeps with its men (%d)" % sleeping(cA))
        set_age(3); visit(cA); r3 = ev(BY, cA["id"]); e3 = ev(EXP, cA)
        check(r3["by"] == e3 and r3["ea"] == [3], "approached at Castle: the roster is the Castle table (%s) and stamped 3" % json.dumps(r3["by"]))
        check(r3["n"] > r2["n"], "the Castle camp is bigger than the Feudal one (%d -> %d)" % (r2["n"], r3["n"]))
        leave(); set_age(4); visit(cA); r4 = ev(BY, cA["id"]); e4 = ev(EXP, cA)
        f4 = ev(EXPF, cA)
        check(r4["by"] in (e4, f4) and r4["ea"] == [4] and r4["n"] > r3["n"], "approached at Imperial: the Imperial table, bigger again (%d men: %s, expected %s, stamps %s)" % (r4["n"], json.dumps(r4["by"]), json.dumps(e4), r4["ea"]))
        # an old save: men with no stamp re-roster on approach
        set_age(2); visit(cB); rB = ev(BY, cB["id"]); leave()
        ev("""(id) => PE_WINDOW.state().dormant.forEach(r => r.units.forEach(u => { if (u.enc === id) delete u.ea; }))""", cB["id"])
        set_age(3); visit(cB); rB3 = ev(BY, cB["id"]); eB = ev(EXP, cB)
        check(rB["n"] > 0 and rB3["by"] == eB and rB3["ea"] == [3], "an old save (no stamps) re-rosters when its camp is next approached (%d -> %d men)" % (rB["n"], rB3["n"]))
        # a damaged group is never refreshed (no free heal), a group in view is never touched
        set_age(2); visit(cC); rC = ev(BY, cC["id"]); leave()
        ev("""(id) => { let d = 0; PE_WINDOW.state().dormant.forEach(r => r.units.forEach(u => { if (u.enc === id && !d) { u.hp -= 5; d = 1; } })); }""", cC["id"])
        set_age(3); visit(cC); rC3 = ev(BY, cC["id"])
        check(rC3["by"] == rC["by"] and rC3["ea"] == [2], "a damaged camp keeps its roster (no free heal)")
        set_age(2); visit(cD, -8); rD = ev(BY, cD["id"]); set_age(4); ff(40); rD4 = ev(BY, cD["id"])
        check(rD4["by"] == rD["by"] and rD4["ea"] == [2], "a camp in view is never re-rostered while watched (%d men)" % rD["n"])
        # a live camp out of sight follows a dev-switch age jump
        ev("() => { PE_FORT.K.minOffMen = 18; }")
        leave(); set_age(2); visit(cE, -24); rE = ev(BY, cE["id"]); set_age(4); ff(40, 0.25); ff(40, 0.25); rE4 = ev(BY, cE["id"]); eE = ev(EXP, cE)
        fE = ev(EXPF, cE)
        check(rE["n"] > 0 and rE4["by"] in (eE, fE) and rE4["ea"] == [4], "a live camp out of sight takes the new age after a dev-switch jump (%d -> %d men)" % (rE["n"], rE4["n"]))
        # ------------------------------------------------------------------ the fortified towns of this world (Spain: Burgos)
        towns = ev("""() => PE_REALM.towns().filter(t => t.ft >= 2).slice(0, 8).map(t => { PE_REALM.posOf(t.id); return { id: t.id, name: t.name, rank: t.rank, tier: t.tier, gt: t.gt, ft: t.ft, km: Math.round(t.km), men: t.men, own: t.own, k: t.k, civ: t.civ }; })""")
        print("fortified towns: " + json.dumps(towns))
        t2 = next((t for t in towns if t["ft"] == 2), None); t3 = next((t for t in towns if t["ft"] >= 3), None)
        check(t2 is not None, "a fort-2 town exists near the Spanish start (%s)" % (t2 and "%s %d km %d men" % (t2["name"], t2["km"], t2["men"])))

        # garrisons: the same rule for a town
        if t2:
            gx = lambda: ev("(id) => PE_REALM.town(id).gx", t2["id"]); gy = lambda: ev("(id) => PE_REALM.town(id).gy", t2["id"])
            GB = """(id) => { const us = units.filter(u => u.gar === id && !u.dead), by = {}; us.forEach(u => by[u.type] = (by[u.type] || 0) + 1); return { by, n: us.length, ea: Array.from(new Set(us.map(u => u.ea))) }; }"""
            leave(); set_age(2); go(gx() - 22, gy(), 40); g2 = ev(GB, t2["id"]); leave()
            set_age(4); go(gx() - 22, gy(), 40); g4 = ev(GB, t2["id"])
            exp = ev("(id) => { const t = PE_REALM.town(id); return PE_FORT.roster(PE_REALM.garrisonRoster(t.rank, t.gt, t.civ), t); }", t2["id"])
            check(g2["n"] > 0 and g4["by"] == exp and g4["ea"] == [4] and g4["n"] > g2["n"], "a garrison met at Imperial after a Feudal first contact is the Imperial roster (%d -> %d men: %s, expected %s, stamps %s)" % (g2["n"], g4["n"], json.dumps(g4["by"]), json.dumps(exp), g4["ea"]))
        set_age(2); leave()

        # ------------------------------------------------------------------ b. fortified layouts (pure)
        lay = ev("""() => {
          const flat = () => 1, G = 4096, res = {};
          const L = (id, t, fort, cx, cy) => PE_CITY.layout({ id, t, gx: cx || 1000, gy: cy || 1000, G, fort }, flat, null);
          const cnt = (l) => { const c = { wall: 0, gate: 0, tower: 0, keep: 0, house: 0, bell: 0 }; l.parts.forEach(q => { if (c[q.role] !== undefined) c[q.role]++; }); return c; };
          res.f2 = cnt(L('fx-a', 3, 2)); res.f3 = cnt(L('fx-b', 2, 3)); res.f4 = cnt(L('fx-c', 1, 4)); res.v2 = cnt(L('fx-d', 4, 2)); res.t0 = cnt(L('fx-a', 3, 0)); res.t1 = cnt(L('fx-a', 3, 1));
          res.same0 = JSON.stringify(L('fx-a', 3, 0).parts) === JSON.stringify(PE_CITY.layout({ id: 'fx-a', t: 3, gx: 1000, gy: 1000, G }, flat, null).parts);
          res.same1 = JSON.stringify(L('fx-a', 3, 3).parts) === JSON.stringify(L('fx-a', 3, 3).parts);
          res.ham = JSON.stringify(L('fx-h', 4, 0).parts) === JSON.stringify(PE_CITY.layout({ id: 'fx-h', t: 4, gx: 1000, gy: 1000, G }, flat, null).parts);
          // a path from outside to the centre: through the gate tiles only; a ring closes when the gates are blocked
          const reach = (l, blockGates) => {
            const occ = new Set(); l.parts.forEach(q => { if (q.role === 'gate' && !blockGates) return; if (q.role === 'farm') return; for (let b = 0; b < q.size; b++) for (let a = 0; a < q.size; a++) occ.add((q.x + a) + ',' + (q.y + b)); });
            const R = l.r + 7, start = [1000 - R, 1000 - R], seen = new Set([start.join(',')]), q = [start];
            while (q.length) { const [x, y] = q.shift(); if (Math.abs(x - 1000) <= 1 && Math.abs(y - 1000) <= 1) return true; [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(d => { const nx = x + d[0], ny = y + d[1], k = nx + ',' + ny; if (Math.abs(nx - 1000) > R || Math.abs(ny - 1000) > R || seen.has(k) || occ.has(k)) return; seen.add(k); q.push([nx, ny]); }); }
            return false; };
          [['f2', 'fx-a', 3, 2], ['f3', 'fx-b', 2, 3], ['f4', 'fx-c', 1, 4], ['v2', 'fx-d', 4, 2]].forEach(([k, id, t, f]) => { const l = L(id, t, f); res['open_' + k] = reach(l, false); res['shut_' + k] = reach(l, true); res['r_' + k] = l.r; });
          return res; }""")
        print("layouts: " + json.dumps(lay))
        check(lay["f2"]["gate"] == 1 and lay["f2"]["tower"] == 2 and lay["f2"]["keep"] == 0 and lay["f2"]["wall"] >= 40, "fort 2: wall ring, 1 gate, 2 towers, no keep (%s)" % json.dumps(lay["f2"]))
        check(lay["f3"]["gate"] == 2 and lay["f3"]["tower"] == 8 and lay["f3"]["keep"] == 1 and lay["f3"]["wall"] >= 60, "fort 3: 2 gates, 8 towers (corners + gate flanks), a keep (%s)" % json.dumps(lay["f3"]))
        check(lay["f4"]["gate"] == 4 and lay["f4"]["tower"] == 12 and lay["f4"]["keep"] == 1 and lay["f4"]["wall"] >= 80, "fort 4: 4 gates, 12 towers, a keep (%s)" % json.dumps(lay["f4"]))
        check(lay["v2"]["gate"] == 1 and lay["v2"]["tower"] == 2 and lay["v2"]["wall"] >= 30 and lay["r_v2"] == 6, "a promoted village gets a small walled fort 2 (r %d: %s)" % (lay["r_v2"], json.dumps(lay["v2"])))
        check(lay["same0"] and lay["ham"] and lay["t0"] == lay["t1"], "fort 0 / 1 and hamlets: the layout is byte for byte the old one")
        check(lay["same1"], "a fortified layout is deterministic")
        check(all(lay["open_" + k] and not lay["shut_" + k] for k in ("f2", "f3", "f4", "v2")), "a path from outside to the centre exists through a gate and only through a gate (walls close the ring)")

        # ------------------------------------------------------------------ c. placement over 10 homes
        pl = ev("""async () => {
          const w = await PE_ROAM.getWorld(), nodes = w.nodes, K = PE_REALM.tune(), fold = k => ({ 13: 12, 20: 16 })[k] || k;
          const homes = ['sc-stirling', 'en-winchester', 'fr-tours', 'es-burgos'].map(id => nodes.find(n => n.id === id)).filter(Boolean);
          const cand = nodes.filter(n => n.t <= 3 && n.k > 0 && n.k !== 18).sort((a, b) => (a.id < b.id ? -1 : 1)); for (let i = 3; homes.length < 10 && i < cand.length; i += Math.floor(cand.length / 7)) if (!homes.includes(cand[i])) homes.push(cand[i]);
          const rows = homes.map(h => { const plan = PE_REALM.plan(nodes, { x: h.x, y: h.y }, fold(h.k), K), plan2 = PE_REALM.plan(nodes, { x: h.x, y: h.y }, fold(h.k), K), f = plan.filter(t => t.ft >= 2);
            return { id: h.id, n: plan.length, nearest: f[0] ? { name: f[0].name, km: Math.round(f[0].km), ft: f[0].ft, rank: f[0].rank, own: f[0].own, promoted: !!f[0].promoted, men: f[0].men } : null, f2in150: f.filter(t => t.km <= 150).length, f2in300: f.filter(t => t.km <= 300).length,
              bigNear: f.filter(t => t.ft >= 3 && t.km < 120).length, det: JSON.stringify(plan.map(t => [t.id, t.ft, t.gt, t.men])) === JSON.stringify(plan2.map(t => [t.id, t.ft, t.gt, t.men])), nearestBandit: null }; });
          return rows; }""")
        for r in pl:
            print("home %-16s nearest fort: %s" % (r["id"], json.dumps(r["nearest"])))
        check(len(pl) >= 10, "placement checked for %d homes" % len(pl))
        check(all(r["nearest"] and r["nearest"]["km"] <= 150 for r in pl), "the nearest fortified town is inside the guarantee (150 km) for every home (max %s km)" % max(r["nearest"]["km"] for r in pl))
        check(all(r["f2in300"] >= 2 for r in pl), "at least 2 fortified towns within 300 km of every home (min %d)" % min(r["f2in300"] for r in pl))
        check(all(r["bigNear"] == 0 for r in pl), "never a fort 3+ closer than 120 km of home")
        check(all(r["det"] for r in pl), "the plan (fort level, garrison tier, men) is deterministic")

        def view(tid, name, dist=9):
            return ev("""([id, name, dist]) => { const S = PE_WINDOW.state(), T = PE_REALM.town(id), cx = T.gx - S.ox, cy = T.gy - S.oy;
              const gate = buildings.filter(b => b.fort && b.gar === id && b.frole === 'gate').sort((a, b) => a.cx - b.cx)[0] || { cx: cx, cy: cy + 8 };
              const dx = gate.cx - cx, dy = gate.cy - cy, L = Math.hypot(dx, dy) || 1, ax = gate.cx + dx / L * dist, ay = gate.cy + dy / L * dist;
              return { ax: ax + S.ox, ay: ay + S.oy, cx: T.gx, cy: T.gy }; }""", [tid, name, dist])

        def settle_view(tid, shotname, z=0.9):
            v = view(tid, shotname)
            go(v["ax"], v["ay"], 30)
            ev("""([id, z]) => { const S = PE_WINDOW.state(), T = PE_REALM.town(id), w = w2s(T.gx - S.ox + .5, T.gy - S.oy + .5); zoom = z; camX = w[0]; camY = w[1] + 40; clampCam(); followMute = 8; }""", [tid, z])
            p.wait_for_timeout(900); p.screenshot(path=str(out / shotname))

        # ------------------------------------------------------------------ d. a fortified town in the engine
        go_t = lambda t, d=20: go(ev("(id) => PE_REALM.town(id).gx", t["id"]) - d, ev("(id) => PE_REALM.town(id).gy", t["id"]), 40)
        if t2 and go_t(t2):
            st = ev("(id) => PE_FORT.stats(id)", t2["id"])
            print("fort-2 stats: " + json.dumps(st))
            check(st["walls"] >= 30 and st["gates"] == 1 and st["towers"] == 2, "%s (fort 2): real walls, 1 gate, 2 towers in the window (%s)" % (t2["name"], json.dumps(st)))
            b = ev("""(id) => { const w = buildings.find(b => b.fort && b.gar === id && b.frole === 'wall'), g = buildings.find(b => b.fort && b.gar === id && b.frole === 'gate'), tw = buildings.find(b => b.fort && b.gar === id && b.frole === 'tower');
              return { wall: [w.maxhp, DEFS.stonewall.hp, w.scenery, w.neu, w.peace], gate: [g.maxhp, DEFS.gate.hp, !!gateAt.get(g.ty * MAP + g.tx), g.fclosed], tower: [tw.maxhp, tw.xarr, tw.peace] }; }""", t2["id"])
            check(b["wall"][0] == round(b["wall"][1] * 1.6) and b["wall"][2] and b["wall"][3], "walls: x1.6 hit points, still scenery (never pop or victory), neutral at first (%s)" % json.dumps(b["wall"]))
            check(not b["gate"][2] and not b["gate"][3], "a NEUTRAL town's gate is open (an arch anybody walks through)")
            # quiet towers and nobody auto-attacks the walls of a neutral town
            ev("""(id) => { const S = PE_WINDOW.state(), T = PE_REALM.town(id); window.__neutral = []; for (let i = 0; i < 4; i++) { const u = mkUnit(0, 'swords', T.gx - S.ox - 14 + i, T.gy - S.oy + 0.5); u.order = { type: 'amove', x: u.x, y: u.y, tgt: null }; window.__neutral.push(u); } }""", t2["id"])
            ff(24)
            q = ev("""(id) => ({ hurt: buildings.filter(b => b.fort && b.gar === id && b.hp < b.maxhp).length, mine: window.__neutral.filter(u => u.hp < u.maxhp).length, hostile: PE_REALM.hostile(id) })""", t2["id"])
            check(q["hurt"] == 0 and q["mine"] == 0 and not q["hostile"], "a neutral town: nothing is attacked, nobody shot, no war (%s)" % json.dumps(q))
            # the first blow flips the town to war, closes the gate, opens the surprise hold
            ev("""(id) => { const w = buildings.find(b => b.fort && b.gar === id && b.frole === 'wall'); damage(w, 5, 0, null); }""", t2["id"])
            ff(4)
            h = ev("""(id) => { const g = buildings.find(b => b.fort && b.gar === id && b.frole === 'gate'); return { war: PE_REALM.hostile(id), closed: !!gateAt.get(g.ty * MAP + g.tx), team: gateAt.get(g.ty * MAP + g.tx), hold: !!(PE_REALM.recRef(id).hold > time), towerPeace: buildings.filter(b => b.fort && b.gar === id && b.frole === 'tower').map(b => b.peace) }; }""", t2["id"])
            check(h["war"] and h["closed"] and h["team"] == 1, "the first blow on a wall flips the town to war and CLOSES the gate (%s)" % json.dumps(h))
            check(h["hold"] and all(h["towerPeace"]), "the surprise hold: towers stay quiet for the first seconds (%s)" % json.dumps(h["towerPeace"]))
            # after the hold the towers shoot; the garrison holds behind the walls (leash inside the ring)
            ev("(id) => { PE_REALM.recRef(id).hold = 0; }", t2["id"])
            # men at a wall tower: a tower's reach is 5.5 tiles (docs/FORTIFIED_TOWNS.md), so they stand at its foot, not at the far end of the wall
            ev("""(id) => { const tw = buildings.find(b => b.fort && b.gar === id && b.frole === 'tower'); window.__post = units.filter(u => u.gar === id && !u.dead).map(u => [u.px, u.py, u.leash]); window.__stand = []; for (let i = 0; i < 6; i++) { const u = mkUnit(0, 'swords', tw.cx + 2.4 + (i % 3) * 0.7, tw.cy + 1.6 + Math.floor(i / 3) * 0.7); window.__stand.push(u); } }""", t2["id"])
            far = 0; shot = 0
            for _ in range(24):
                ff(4, 0.25)
                far = max(far, ev("""(id) => Math.max(0, ...units.filter(u => u.gar === id && !u.dead && u.px !== undefined).map(u => Math.hypot(u.x - u.px, u.y - u.py) - (u.leash || 0)))""", t2["id"]))
            sh = ev("""() => window.__stand.filter(u => u.hp < u.maxhp).length""")
            leash = ev("(id) => (units.find(u => u.gar === id && !u.dead) || {}).leash", t2["id"])
            check(leash and leash <= 6, "the garrison's leash sits inside the wall ring (%s tiles, ring half size 8)" % leash)
            check(far <= 3.0, "the garrison holds behind the walls: nobody strays more than %.1f tiles past its leash in 24 s" % far)
            check(sh > 0, "after the hold the towers / garrison shoot men standing at the wall (%d of 6 hurt)" % sh)
            ev("() => { window.__stand.forEach(u => { u.dead = true; u.hp = 0; }); window.__stand = []; }")

            # -------------------------------------------------------------- siege: rams breach, infantry is slow
            def siege(kind, n, gate=False):
                return ev("""([id, kind, n, gate]) => { const S = PE_WINDOW.state(), T = PE_REALM.town(id);
                  // heal the target wall; every unit the test spawns starts fresh outside the ring on the open side of the gate
                  const walls = buildings.filter(b => b.fort && b.gar === id && b.frole === (gate ? 'gate' : 'wall') && !b.dead);
                  const tgt = walls.sort((a, b) => Math.hypot(a.cx - (T.gx - S.ox), a.cy - (T.gy - S.oy)) - Math.hypot(b.cx - (T.gx - S.ox), b.cy - (T.gy - S.oy)))[walls.length > 3 ? 1 : 0];
                  tgt.hp = tgt.maxhp; const cx = T.gx - S.ox, cy = T.gy - S.oy, dx = tgt.cx - cx, dy = tgt.cy - cy, L = Math.hypot(dx, dy) || 1, party = [];
                  for (let i = 0; i < n; i++) { const u = mkUnit(0, kind, tgt.cx + dx / L * 4 + (i % 4) * 0.8, tgt.cy + dy / L * 4 + Math.floor(i / 4) * 0.8); u.hp = u.maxhp = 100000; party.push(u); u.order = { type: 'attack', target: tgt }; u.path = null; u.nT = 0; }
                  window.__sg = { tgt, party, t0: time, maxhp: tgt.maxhp }; return { maxhp: tgt.maxhp, type: tgt.type }; }""", [t2["id"], kind, n, gate])
            def siege_run(limit=240):
                for i in range(limit):
                    ff(1, 0.25)
                    d = ev("() => window.__sg.tgt.dead || window.__sg.tgt.hp <= 0")
                    if d:
                        break
                tm = ev("() => time - window.__sg.t0"); hp = ev("() => window.__sg.tgt.hp / window.__sg.maxhp")
                ev("() => { window.__sg.party.forEach(u => { u.dead = true; u.hp = 0; }); }")
                return tm, hp
            # fortress hit points make the test deterministic: the party cannot die (hp 100000), so this measures the structure
            hasram = ev("typeof DEFS.ram === 'object' && DIR_UNIT && !!DIR_UNIT.ram")
            info = siege('swords', 12); tinf, hinf = siege_run()
            print("12 swordsmen vs a wall (%s hp): %.0f s, wall left %.0f%%" % (info["maxhp"], tinf, hinf * 100))
            if hasram:
                ev("(id) => { buildings.filter(b => b.fort && b.gar === id && b.dead).length; }", t2["id"])
                siege('ram', 3); tram, hram = siege_run()
                print("3 rams vs a wall: %.0f s, wall left %.0f%%" % (tram, hram * 100))
                check(hram <= 0 and tram < 90, "a party of 3 rams breaches a fortified wall (%.0f s)" % tram)
                check(hinf > 0 or tinf > 2 * tram, "12 swordsmen without siege are much slower than 3 rams (%.0f s, %.0f%% left against %.0f s)" % (tinf, hinf * 100, tram))
            else:
                check(False, "the ram has its baked set in the roam world")
            # a breach is remembered: a window shift does not rebuild the broken wall
            nb = ev("(id) => PE_FORT.stats(id).broken", t2["id"]); check(nb >= 1, "broken parts are recorded (%d)" % nb)
            before = ev("(id) => PE_FORT.stats(id).walls", t2["id"])
            far_pt = (home["x"] + 0, 2190)
            go(far_pt[0], far_pt[1], 40); go_t(t2)
            after = ev("(id) => PE_FORT.stats(id).walls", t2["id"])
            check(after == before, "after leaving and returning the breach is still there (%d walls before, %d after)" % (before, after))
            saved = ev("(id) => { const s = PE_REALM.exportState(); return s && s.fo && s.fo[id] ? Object.keys(s.fo[id].b).length : 0; }", t2["id"])
            check(saved >= 1, "the breach is saved with the realm sidecar (fo: %d parts)" % saved)
            # breach, then walk in: the breach is a doorway, so a soldier standing outside THAT wall walks
            # through the gap to the heart of the town. Pick a wall whose gap really opens the ring -- a breach
            # with a tower's footprint right behind it is a pocket, not a way in, and testing that would assert
            # against the town layout rather than against the breach.
            spot = ev("""(id) => { const S = PE_WINDOW.state(), T = PE_REALM.town(id);
              const cx = Math.floor(T.gx - S.ox), cy = Math.floor(T.gy - S.oy);
              /* the ring as if nothing were broken yet: the ram's breach already leaks, so flood with every
                 wall tile (standing or broken) and every gate treated as solid */
              const ring = new Set();
              buildings.forEach(b => { if (b.fort && b.gar === id && (b.frole === 'wall' || b.frole === 'gate') && b.tx !== undefined) ring.add(b.ty * MAP + b.tx); });
              /* the sidecar records broken parts in GLOBAL tiles; the flood works in window tiles */
              const st = PE_FORT.state()[id];
              if (st && st.b) Object.keys(st.b).forEach(k => { const s = k.split(','); ring.add((+s[1] - S.oy) * MAP + (+s[0] - S.ox)); });
              const open = (x, y) => !ring.has(y * MAP + x) && passable(x, y, 0);
              const seen = new Set(), q = [cy * MAP + cx]; seen.add(q[0]);
              while (q.length) { const k = q.pop(), x = k % MAP, y = (k - x) / MAP;
                for (const [dx, dy] of [[1,0],[-1,0],[0,1],[0,-1]]) { const nx = x + dx, ny = y + dy;
                  if (nx < 0 || ny < 0 || nx >= MAP || ny >= MAP) continue; const nk = ny * MAP + nx;
                  if (seen.has(nk) || !open(nx, ny)) continue; seen.add(nk); q.push(nk); } }
              /* a wall tile whose inner side is part of that ground: breaking it joins the outside to the centre */
              const N4 = [[1,0],[-1,0],[0,1],[0,-1]], ws = buildings.filter(b => b.fort && b.gar === id && b.frole === 'wall' && !b.dead);
              for (const b of ws) {
                const x = b.tx, y = b.ty;
                const inner = N4.filter(([dx, dy]) => seen.has((y + dy) * MAP + x + dx));
                if (!inner.length) continue;
                const outer = N4.filter(([dx, dy]) => !seen.has((y + dy) * MAP + x + dx) && open(x + dx, y + dy));
                if (outer.length) return { tx: x, ty: y, ox: x + outer[0][0], oy: y + outer[0][1] };
              }
              return null; }""", t2["id"])
            check(spot is not None, "a wall of the town can be breached into a way inside")
            if spot:
                ev("""([id, s]) => { const b = buildings.find(b => b.fort && b.gar === id && b.frole === 'wall' && !b.dead && b.tx === s.tx && b.ty === s.ty);
                  b.hp = 1; damage(b, 1e9, 0, null); PE_ROAM.ff(2, 0.25); }""", [t2["id"], spot])
                ev("""([id, s]) => { const S = PE_WINDOW.state(), T = PE_REALM.town(id), cx = T.gx - S.ox + 0.5, cy = T.gy - S.oy + 0.5;
                  window.__w = mkUnit(0, 'swords', s.ox + 0.5, s.oy + 0.5); window.__w.hp = window.__w.maxhp = 100000;
                  window.__w.order = { type: 'move', x: cx, y: cy }; setPath(window.__w, cx, cy); }""", [t2["id"], spot])
                startdist = ev("""(id) => { const S = PE_WINDOW.state(), T = PE_REALM.town(id); return Math.hypot(window.__w.x - (T.gx - S.ox + .5), window.__w.y - (T.gy - S.oy + .5)); }""", t2["id"])
                ff(80)
                dist = ev("""(id) => { const S = PE_WINDOW.state(), T = PE_REALM.town(id); return Math.hypot(window.__w.x - (T.gx - S.ox + .5), window.__w.y - (T.gy - S.oy + .5)); }""", t2["id"])
                check(dist < startdist - 4, "through the breach a soldier walks inside the town (%.1f tiles left, was %.1f, gap at %s)" % (dist, startdist, spot))
                ev("() => { window.__w.dead = true; window.__w.hp = 0; }")

            settle_view(t2["id"], "world_fortified_t2.png")

            # -------------------------------------------------------------- the town repairs when its garrison regrows
            ev("""(id) => { const r = PE_REALM.recRef(id); r.cl = 1; }""", t2["id"])   # a garrison cleared long ago: regrowDue
            ev("() => { PE_OW.econ.tune.realmRegrowMin = 0; }")
            go(far_pt[0], far_pt[1], 40); go_t(t2)
            rep = ev("(id) => PE_FORT.stats(id)", t2["id"])
            check(rep["broken"] == 0 and rep["walls"] >= 30, "a regrown garrison repairs the walls (%s)" % json.dumps(rep))
            ev("() => { delete PE_OW.econ.tune.realmRegrowMin; }")
        elif t2:
            check(False, "could not reach %s to test a fortified town in the engine (teleport refused)" % t2["name"])

        # ------------------------------------------------------------------ a fortress: keep, siege defenders, surrender
        set_age(3)
        # the whole ring must be inside the window (56 tiles): stand 14 tiles out, not 22, or the far wall is off the window and absent by design
        if t3 and go_t(t3, 14):
            ff(4)
            st3 = ev("(id) => PE_FORT.stats(id)", t3["id"]); print("fort-3 stats: " + json.dumps(st3))
            check(st3["keep"] == 1 and st3["gates"] == 2 and st3["towers"] >= 6, "%s (fort %d): a keep, 2 gates and wall towers (%s)" % (t3["name"], t3["ft"], json.dumps(st3)))
            sg = ev("""(id) => { const us = units.filter(u => u.gar === id && !u.dead), by = {}; us.forEach(u => by[u.type] = (by[u.type] || 0) + 1); return by; }""", t3["id"])
            check(sg.get("springald", 0) + sg.get("mangonel", 0) >= 1 or not ev("!!DIR_UNIT.springald"), "a fortress at the Castle Age fields siege defenders (%s)" % json.dumps(sg))
            settle_view(t3["id"], "world_fortified_t3.png", 0.8)
            ev("(id) => { damage(buildings.find(b => b.fort && b.gar === id && b.frole === 'wall'), 1, 0, null); PE_REALM.recRef(id).hold = 0; }", t3["id"])
            n0 = ev("(id) => units.filter(u => u.gar === id && !u.dead).length", t3["id"])
            kp = ev("(id) => { const k = buildings.find(b => b.fort && b.gar === id && b.frole === 'keep'); if (!k) return 'missing keep'; damage(k, 1e9, 0, null); return 'ok'; }", t3["id"]); ff(4)
            n1 = ev("(id) => units.filter(u => u.gar === id && !u.dead).length", t3["id"])
            check(n0 > 0 and n1 == 0 and kp == "ok", "the keep falling ends the garrison's resistance (%d -> %d men, keep %s)" % (n0, n1, kp))

        # ------------------------------------------------------------------ e. difficulty, rewards, Targets
        if t3:
            dd = ev("""(id) => { const t = PE_REALM.town(id), o = {}; ['easy', 'medium', 'hard'].forEach(l => { PE_ENEMY.setLevel(l); [3, 4].forEach(a => { AGE[0] = a; PE_ENEMY.sync(); const ros = PE_FORT.roster(PE_REALM.garrisonRoster(t.rank, t.gt, t.civ), t), n = Object.values(ros).reduce((s, v) => s + v, 0);
                o[l + a] = { n, siege: (ros.springald || 0) + (ros.mangonel || 0) }; }); }); PE_ENEMY.setLevel('medium'); AGE[0] = 2; PE_ENEMY.sync(); return o; }""", t3["id"])
            print("difficulty: " + json.dumps(dd))
            check(dd["easy3"]["n"] < dd["medium3"]["n"] < dd["hard3"]["n"] and dd["easy4"]["n"] < dd["medium4"]["n"] < dd["hard4"]["n"], "garrison size by difficulty: Easy < Medium < Hard at Castle and Imperial")
            check(dd["easy3"]["siege"] == 0 and dd["easy4"]["siege"] == 0 and dd["medium4"]["siege"] >= 1 and dd["hard4"]["siege"] >= dd["medium4"]["siege"], "siege defenders: none on Easy, more on Hard (%s)" % json.dumps({k: v["siege"] for k, v in dd.items()}))
            xa = ev("""() => { const o = {}; ['easy', 'medium', 'hard'].forEach(l => { PE_ENEMY.setLevel(l); AGE[0] = 3; PE_ENEMY.sync(); const b = buildings.find(b => b.fort && b.frole === 'tower'); PE_FORT._t = 0; PE_FORT.tick(); o[l] = b ? b.xarr : null; }); PE_ENEMY.setLevel('medium'); AGE[0] = 2; PE_ENEMY.sync(); return o; }""")
            check(xa["easy"] is not None and xa["easy"] <= xa["medium"] <= xa["hard"] and xa["hard"] > xa["easy"], "tower arrows by difficulty (%s)" % json.dumps(xa))
        rw = ev("""() => { const t = PE_REALM.towns().find(t => t.ft >= 2), pl = PE_REALM.plunderOf(t.id), flat = PE_REALM.stockAvail(t.rank, 1, 0, Date.now()); return { name: t.name, gt: t.gt, tier: t.tier, plunder: pl.g, flat: flat.g, purse: PE_REALM.purseFor(t.id), purse1: PE_REALM.subjugatePurse(t.rank, 1), tr: PE_REALM.tributeOf(t.rank, t.gt).gold, tr1: PE_REALM.tributeOf(t.rank, 1).gold }; }""")
        check(rw["plunder"] >= rw["flat"] and rw["purse"] >= rw["purse1"] and rw["tr"] >= rw["tr1"] and (rw["plunder"] > rw["flat"] or rw["tr"] > rw["tr1"]), "a fortified town pays more than a tier-1 town of its rank (%s)" % json.dumps(rw))
        row = ev("""() => { const t = PE_REALM.targets({ gx: PE_ROAM.site.gx, gy: PE_ROAM.site.gy }).find(r => r.fort >= 2); const f = PE_REALM.towns().find(t => t.ft >= 2); return t ? { html: PE_REALM.rowHtml(t), card: PE_REALM.cardLine(t.id) } : { card: PE_REALM.cardLine(f.id) }; }""")
        check("needs siege" in (row.get("html") or row.get("card") or ""), "the Targets row / card of a fortified town says it needs siege")
        check(len(errors) == 0, "no page errors (%s)" % "; ".join(errors[:3]))
    return finish(br, errors, fails)


def finish(br, errors, fails):
    try: br.close()
    except Exception as e: print("WARNING: browser close: %s" % e)
    print("page errors: %d" % len(errors))
    for e in errors[:5]:
        print("  " + e[:200])
    print("FAILED: %d" % len(fails)) if fails else print("ALL PASSED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
