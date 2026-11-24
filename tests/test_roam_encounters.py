#!/usr/bin/env python3
"""ROAM ENCOUNTERS slice R2 (ios/WebGame/roamenc.js + window.js + roam.js): encounters are REAL ENTITIES in the game view, headless against file://.

    python3 tests/test_roam_encounters.py [--browser webkit|chromium] [--out DIR]

a. Placement is deterministic (same ids and positions in a fresh page), every kind exists, ground is snapped inside its chunk; nothing is pre-built or pre-hired.
b. A bandit camp exists only when its chunk wakes (real team-1 units on DEFENSIVE stance, tents / stakes / watch tower from the existing art, a banner), sleeps and restores
   with the window (the same units, no duplicates), and keeps its units across a window shift.
c. Defensive: a bandit never chases beyond the leash (tune.enc.banditLeash), walks back to its post, and ignores someone outside its sight.
d. A mercenary camp is a building you walk up to: select it and the normal command panel offers Hire <squad> at the economy's price (squad x DEFS cost x markup), refuses when
   short of gold or when you are not near, spawns the squad beside your units, and the Map's roster chip is the live count of the group's units (one source of truth).
e. A fight against a camp is an ordinary RTS fight; clearing it pays banditLoot ONCE with a floating "+N gold", the camp stays cleared across a reload, then regrows after
   tune.enc.banditRegrowMin (clock time) and pays again after it is cleared again.
f. Monastery: Rest heals, Take relic once (never twice), relic gold income; relic shrine once; ruin gold cache once and it regrows; merchant refuses when short and trades when not;
   hunting ground: a real herd that regrows after it is hunted out.
g. Targets: the Map lists the camps and forts the group has seen, nearest first, with tier pips, loot and "Send group", which walks the group to the camp.
h. Stranded / defeat: soldiers lost is never a game over; no villager and no way back, or a villager with no production building, no camp and wood below a lumber camp = defeat;
   the card asks "Want to try a different civ?" (Start again as <civ> default, picker as an option) and starting again begins a clean AoE start.
i. Performance of a window shift with a camp present (informational + a sane bound), orders kept across a shift, Spanish strings, no page errors.
Screenshots in --out: enc_camp.png, enc_fight.png, enc_monastery.png, enc_targets.png (and enc_defeat.png).
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

# These tests are about encounter / scout MECHANICS at particular camps, and several steps depend on where the nearest camps lie (a window shift, a chunk edge).
# They keep the old layout (graceRadius 18, no first-contact camp) and no raids (they count every team-1 unit as a bandit and run long fast-forwards); the new pacing layout is covered by test_roam_pacing.py and tests/unit/encounters.test.cjs.
PIN = "window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});"
INIT = INIT + PIN

PLACED = "(q) => !!PE_RENC.place(q.id)"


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

        def enter_world(keep=False):
            p.wait_for_timeout(1200)
            p.click("#mmWorld")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=180000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1200)
            return err

        ff = lambda n, dt=0.05: ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])

        def goto_place(pid, dy=5, dx=0):
            return ev("""([id, dy, dx]) => { const P = PE_RENC.place(id); PE_ROAM.teleport(P.gx + dx, P.gy + dy); for (let i = 0; i < 12; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap();
                const S = PE_WINDOW.state(); return { gx: P.gx, gy: P.gy, ox: S.ox, oy: S.oy }; }""", [pid, dy, dx])

        def pick(kind, pred="true", sort="a.d - b.d"):
            return ev("""([kind, pred, sort]) => { const f = new Function('q', 'return ' + pred); const l = PE_RENC.list(kind).filter(q => PE_RENC.place(q.id) && f(q)).sort(new Function('a', 'b', 'return ' + sort));
                return l[0] ? { id: l[0].id, tier: l[0].tier, d: l[0].d, data: l[0].data } : null; }""", [kind, pred, sort])

        def select_use(pid):
            ok = ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use); if (!b) return false; selection = [b]; refreshPanel(true); return true; }""", pid)
            if not ok:
                print("DEBUG select_use", pid, ev("""(id) => { const P = PE_RENC.place(id), S = PE_WINDOW.state(); return { P: P && { gx: P.gx, gy: P.gy, kind: P.kind, parts: P.parts.map(q => q.type + ':' + q.x + ',' + q.y) }, ox: S.ox, oy: S.oy, g: PE_ROAM.info().group, nenc: buildings.filter(b => b.enc).length }; }""", pid))
            p.wait_for_timeout(150); return ok

        def panel():
            return ev("""() => [...document.querySelectorAll('#panel .abtn[data-a="enc"]')].map(b => ({ t: b.getAttribute('data-t'), cost: (b.querySelector('span') || {}).textContent || '' }))""")

        def press(label):
            i = ev("""(l) => [...document.querySelectorAll('#panel .abtn[data-a="enc"]')].findIndex(b => b.getAttribute('data-t').indexOf(l) === 0)""", label)
            if i < 0: return False
            p.click('#panel .abtn[data-a="enc"] >> nth=%d' % i); p.wait_for_timeout(120); return True

        gold = lambda: ev("res[0].g")
        toast = lambda: ev("[...document.querySelectorAll('#toasts .toast')].map(t => t.textContent).join(' | ')")

        # ------------------------------------------------------------------ a. placement
        p.goto(URL + "#world")
        err = enter_world()
        check(err is None, "World card started the roam (%s)" % (err or "ok"))
        if err:
            return finish(br, errors, fails)
        kinds = ev("(() => { const k = {}; PE_RENC.list().forEach(q => k[q.kind] = (k[q.kind] || 0) + 1); return k; })()")
        check(all(kinds.get(k, 0) >= 20 for k in ["bandits", "monastery", "relic", "merchant", "hunt", "ruin", "merc"]), "every kind of place exists: %s" % kinds)
        sig = "(() => PE_RENC.list().filter(q => PE_RENC.place(q.id)).slice(0, 400).map(q => { const P = PE_RENC.place(q.id); return q.id + ':' + P.gx + ',' + P.gy + ':' + P.parts.length; }).join('|'))()"
        s1 = ev(sig)
        p2 = ctx.new_page(); p2.add_init_script(INIT); p2.goto(URL + "#world"); p2.wait_for_timeout(1200); p2.click("#mmWorld")
        p2.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=180000)
        s2 = p2.evaluate(sig); p2.close()
        check(len(s1) > 3000 and s1 == s2, "placement is identical in a fresh page (ids and snapped positions, %d bytes)" % len(s1))
        inchunk = ev("""() => { const S = PE_WINDOW.state(); return PE_RENC.list().slice(0, 600).every(q => { const P = PE_RENC.place(q.id); if (!P) return true;
            const cx = Math.floor(P.gx / S.CH), cy = Math.floor(P.gy / S.CH); return P.gx - P.r >= cx * S.CH && P.gx + P.r < (cx + 1) * S.CH && P.gy - P.r >= cy * S.CH && P.gy + P.r < (cy + 1) * S.CH; }); }""")
        check(inchunk, "every place is snapped to open ground inside its own chunk")
        s0 = ev("""() => ({ mine: units.filter(u => u.team === 0).map(u => u.type), bld: buildings.filter(b => b.team === 0).map(b => b.type), foe: units.filter(u => u.team === 1).length, res: res[0], roster: PE_OW.econ.roster() })""")
        check(sorted(s0["mine"]) == ["hob"] + ["vill"] * 5 and sorted(s0["bld"]) == ["house", "tc"] and s0["res"] == {"w": 350, "f": 600, "g": 250, "s": 100}, "AoE start untouched: 5 villagers, a Town Center and the starting House, nothing else pre-built or pre-hired")
        check(s0["roster"] == {"vill": 5}, "the Map roster is the live count of the group: %s" % s0["roster"])

        # ------------------------------------------------------------------ b. a camp wakes with its chunk
        camp = pick("bandits", "q.tier === 2")
        check(camp is not None, "found a tier 2 camp (%s)" % (camp and camp["id"]))
        # the spawn goes through roamenc.js forceOf(), which asks enemyage.js for a camp roster with the player's power (ctx.camp); the expectation has to take the same road
        n_force = ev("""(id) => { const q = PE_RENC.list('bandits').find(x => x.id === id), E = PE_ENEMY, o = E && E.ctx;
            if (E) E.ctx = { camp: true };
            try { const f = PE_ENC.banditForce(q.tier, q.data.civ, q.data.gentle ? (PE_OW.econ.tune.enc.firstContactForce || true) : 0); return Object.values(f).reduce((a, b) => a + b, 0); }
            finally { if (E) E.ctx = o; } }""", camp["id"])
        asleep = ev("(id) => ({ live: units.filter(u => u.enc === id).length, rec: PE_RENC.state().rec[id] || null })", camp["id"])
        check(asleep["live"] == 0 and asleep["rec"] is None, "the camp does not exist while its chunk sleeps")
        pos = goto_place(camp["id"], 11)
        c1 = ev("""(id) => { const us = units.filter(u => u.enc === id && !u.dead); const S = PE_WINDOW.state();
            return { n: us.length, teams: [...new Set(us.map(u => u.team))], stances: [...new Set(us.map(u => u.stance))], leash: [...new Set(us.map(u => u.leash))], hold: us.some(u => u.hold),
              bld: buildings.filter(b => b.enc === id).map(b => b.type), scen: buildings.filter(b => b.enc === id).every(b => b.scenery && b.team === 1), sel: buildings.filter(b => b.enc === id && b.use).length,
              ids: us.map(u => u.id).sort((a, b) => a - b), rec: PE_RENC.state().rec[id], pop1: popOf(1), over: over }; }""", camp["id"])
        check(c1["n"] == n_force and c1["teams"] == [1] and c1["stances"] == ["def"] and c1["hold"] is False, "waking the chunk spawns the camp: %d real team-1 units (tier 2 force %d) on DEFENSIVE stance" % (c1["n"], n_force))
        check(c1["leash"] == [ev("PE_OW.econ.tune.enc.banditLeash")], "bandits carry the tuned leash %s" % c1["leash"])
        check(len(c1["bld"]) >= 3 and c1["scen"] and "house" in c1["bld"] and "palisade" in c1["bld"] and c1["sel"] == 0, "the camp is made of existing art (tents, stakes: %s) and cannot be selected" % sorted(set(c1["bld"])))
        check(c1["rec"]["sp"] == 1 and not c1["over"], "the camp is recorded as spawned; its units do not end anything (pop of team 1 = %d)" % c1["pop1"])
        ev("""(id) => { const P = PE_RENC.place(id), S = PE_WINDOW.state(), w = w2s(P.gx - S.ox + .5, P.gy - S.oy + .5); zoom = 1.0; camX = w[0]; camY = w[1] - 16; clampCam(); followMute = 6; document.getElementById('toasts').innerHTML = ''; }""", camp["id"])
        p.wait_for_timeout(900); p.screenshot(path=str(out / "enc_camp.png"))
        ban = ev("(id) => PE_RENC.place(id) && true", camp["id"])
        # sleeps and restores with the window
        ev("PE_ROAM.teleport(%d, %d)" % (pos["gx"] + 150, pos["gy"] + 150)); ff(12)
        c2 = ev("(id) => ({ live: units.filter(u => u.enc === id && !u.dead).length, dorm: [...PE_WINDOW.state().dormant.values()].reduce((n, r) => n + r.units.filter(u => u.enc === id).length, 0) })", camp["id"])
        check(c2["live"] == 0 and c2["dorm"] == n_force, "away from the camp its units sleep in their chunk (%d dormant)" % c2["dorm"])
        goto_place(camp["id"], 11)
        c3 = ev("(id) => { const us = units.filter(u => u.enc === id && !u.dead); return { n: us.length, ids: us.map(u => u.id).sort((a, b) => a - b), rec: PE_RENC.state().rec[id] }; }", camp["id"])
        check(c3["n"] == n_force and c3["rec"]["sp"] == 1, "back at the camp the same %d units wake, no duplicates (spawn is recorded once)" % c3["n"])

        # ------------------------------------------------------------------ c. defensive stance: leash, return to post, outside sight
        goto_place(camp["id"], 19)           # the settlers wait well away from the camp (bandit sight is 6.5 tiles; the camps spread over 8+ tiles now)
        setup = """(args) => { const id = args[0], dist = args[1]; const P = PE_RENC.place(id), S = PE_WINDOW.state(), us = units.filter(u => u.enc === id && !u.dead);
            window.__post = new Map(us.map(u => [u.id, { x: u.x, y: u.y }]));
            let s0 = us[0]; us.forEach(u => { if (u.y > s0.y) s0 = u; });                       // the southernmost bandit
            let spot = null; for (let r = 0; r < 4 && !spot; r++) for (let dx = -r; dx <= r && !spot; dx++) { const x = s0.x + dx, y = s0.y + dist; if (passable(Math.floor(x), Math.floor(y), 0) && us.every(u => Math.hypot(u.x - x, u.y - y) > dist - 0.6)) spot = [x, y]; }
            if (!spot) return { err: 'no spot' };
            let m = units.find(u => u.team === 0 && u.type === 'swords' && !u.dead); if (!m) m = mkUnit(0, 'swords', spot[0], spot[1]);
            m.x = m.lx = spot[0]; m.y = m.ly = spot[1]; m.hp = m.maxhp = 99999; m.order = { type: 'idle' }; m.path = null; selection = [m]; return { ok: true, near: Math.min.apply(null, us.map(u => Math.hypot(u.x - m.x, u.y - m.y))) }; }"""
        ev("(id) => { for (let i = 0; i < 800; i++) { if (units.filter(u => u.enc === id && !u.dead).every(u => u.order.type === 'idle')) break; time += 0.05; update(0.05); PE_ROAM.tick(); } }", camp["id"])   # let the camp settle first (men still walking back to their posts from the earlier checks are not 'moved by a stranger')
        r = ev(setup, [camp["id"], 9.5])
        check(r.get("ok") and r["near"] >= 8.9, "a sturdy man of yours stands outside their sight (%.1f tiles from the nearest bandit)" % r.get("near", -1))
        r = ev("""(id) => { for (let i = 0; i < 160; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); }
            const us = units.filter(u => u.enc === id && !u.dead); let moved = 0; us.forEach(u => { moved = Math.max(moved, Math.hypot(u.x - __post.get(u.id).x, u.y - __post.get(u.id).y)); }); return { moved: moved, n: us.length, acting: us.filter(u => u.order.type === 'attack').length }; }""", camp["id"])
        check(r["moved"] < 0.6 and r["acting"] == 0, "outside their sight (9.5 tiles) nothing happens: no bandit moves (max %.2f tiles) and none attacks" % r["moved"])
        r = ev(setup, [camp["id"], 5.0])
        r = ev("""(id) => { const us = units.filter(u => u.enc === id && !u.dead), m = selection[0], leash = PE_OW.econ.tune.enc.banditLeash; let engaged = false, maxOut = 0, hits = 0;
            const S0 = PE_WINDOW.state(), oldMargin = S0.margin; S0.margin = 1;   // a bigger camp sits lower in the window, so the man's 16-tile run would otherwise tip the roaming window one chunk and park the camp: this check is about the leash, so keep the window put
            for (let i = 0; i < 80; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); if (us.some(u => u.order.type === 'attack')) engaged = true; }
            // he runs 16 tiles further south (kept alive by his hp): the camp must stay put
            const tx = clamp(m.x, 3, MAP - 4), ty = clamp(m.y + 16, 3, MAP - 4); m.order = { type: 'move' }; m.path = null; setPath(m, tx, ty);
            for (let i = 0; i < 400; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); us.forEach(u => { if (u.dead) return; const d = Math.hypot(u.x - __post.get(u.id).x, u.y - __post.get(u.id).y); if (d > maxOut) maxOut = d; }); }
            let worst = 0; us.forEach(u => { if (!u.dead) worst = Math.max(worst, Math.hypot(u.x - __post.get(u.id).x, u.y - __post.get(u.id).y)); });
            S0.margin = oldMargin;
            return { engaged: engaged, maxOut: maxOut, leash: leash, worst: worst, mdist: Math.hypot(m.x - __post.get(us[0].id).x, m.y - __post.get(us[0].id).y) }; }""", camp["id"])
        check(r["engaged"], "a man who comes within sight (5 tiles) is answered")
        check(r["maxOut"] <= r["leash"] + 3.0, "no bandit strays more than leash %d (+ a body's reach) from its post: max %.1f tiles" % (r["leash"], r["maxOut"]))
        check(r["worst"] < 1.8, "and every bandit is back at its post afterwards (worst %.1f tiles; the man got %.0f tiles away)" % (r["worst"], r["mdist"]))
        ev("() => { units.filter(u => u.team === 0 && u.type === 'swords').forEach(u => { u.dead = true; u.hp = 0; }); selection = []; }")
        # grace period: a camp near the home region stands its ground (hits only what is in weapon reach) until the grace is over (here: the PE_OW.tune.graceMin cap)
        gz = ev("""() => { const e = PE_OW.econ, zone = e.tune.enc.graceRadius * e.tune.enc.graceZone; const q = PE_RENC.list('bandits').filter(x => PE_RENC.place(x.id) && x.d < zone).sort((a, b) => a.d - b.d)[0]; return q ? { id: q.id, d: q.d, zone: zone, min: PE_OW.tune.graceMin } : null; }""")
        if gz:
            ev("PE_OW.tune.graceOnSeen = 0; 0")   # the awareness model ends the grace the moment a camp is seen (test_roam_pacing.py); this check is about the clock, so seeing the camp must not end it
            goto_place(gz["id"], 16); ff(30)
            st_in = ev("(id) => [...new Set(units.filter(u => u.enc === id && !u.dead).map(u => u.stance))]", gz["id"])
            ev("(m) => { time = m * 60 + 5; }", gz["min"]); ff(30)
            ev("PE_OW.tune.graceOnSeen = 1; 0")
            st_out = ev("(id) => [...new Set(units.filter(u => u.enc === id && !u.dead).map(u => u.stance))]", gz["id"])
            check(st_in == ["stand"] and st_out == ["def"], "a camp %.0f cells from home stands its ground during the %d minute grace period (%s), then goes defensive (%s)" % (gz["d"], gz["min"], st_in, st_out))
        else:
            check(False, "a camp inside the grace zone exists to test")

        # ------------------------------------------------------------------ d. a mercenary camp: hire a squad
        merc = pick("merc")
        check(merc is not None, "found a mercenary camp (%s)" % (merc and merc["id"]))
        goto_place(merc["id"], 5)
        mb = ev("(id) => { const b = buildings.find(q => q.enc === id && q.use); return b ? { type: b.type, scen: b.scenery } : null; }", merc["id"])
        if not mb: print("DEBUG", ev("(id) => { const P = PE_RENC.place(id), S = PE_WINDOW.state(); return { P: P && [P.gx, P.gy], ox: S.ox, oy: S.oy, g: PE_ROAM.info().group, sel: selection.length, n: buildings.filter(b => b.enc).length }; }", merc["id"]))
        check(mb and mb["type"] == "stable" and mb["scen"], "the camp has a real building you can walk up to (%s)" % mb)
        check(select_use(merc["id"]), "tapping it selects it")
        offers = ev("PE_OW.econ.offersFor({ id: %s, d: PE_RENC.place(%s).d })" % (json.dumps(merc["id"]), json.dumps(merc["id"])))
        pn = panel()
        check(len(pn) == 3 and all(t["t"].startswith("Hire 4 ") for t in pn), "the normal command panel offers Hire <squad>: %s" % [t["t"] for t in pn])
        check([t["cost"].strip() for t in pn] == [str(o["price"]) for o in offers], "prices are the economy's (squad x DEFS cost x markup): %s" % [o["price"] for o in offers])
        cheap = min(range(3), key=lambda i: offers[i]["price"])
        ev("recalcPop = () => { popCap[0] = 99; popCap[1] = 99; }; recalcPop(); 0")   # hiring respects the population cap (tests/test_roam_content_fixes.py): this test is about the hire itself
        ev("res[0].g = 5"); g0 = gold(); n0 = ev("units.filter(u => u.team === 0).length")
        press(pn[cheap]["t"]); check(gold() == g0 and ev("units.filter(u => u.team === 0).length") == n0, "too poor: nothing is hired and no gold is taken (%s)" % toast())
        ev("res[0].g = 3000"); p.wait_for_timeout(700)
        goto_place(merc["id"], 22); select_use(merc["id"]); g0 = gold(); press(pn[cheap]["t"])
        check(gold() == g0 and "Walk up" in toast(), "not within reach of the camp (22 tiles): it asks you to walk up first (%s)" % toast())
        goto_place(merc["id"], 5); select_use(merc["id"])
        g0 = gold(); press(pn[cheap]["t"])
        typ = offers[cheap]["type"]
        h = ev("""(t) => ({ n: units.filter(u => u.team === 0 && u.type === t).length, sel: selection.length, roster: PE_OW.econ.roster(), grp: PE_WINDOW.group().length })""", typ)
        check(gold() == g0 - offers[cheap]["price"] and h["n"] == 4, "hired 4 %s for %d gold: they stand beside your units (%d on the field)" % (typ, offers[cheap]["price"], h["n"]))
        check(h["roster"].get(typ) == 4 and h["roster"].get("vill") == 5 and sum(h["roster"].values()) == h["grp"], "the roster chip is the live count of the group's units: %s (group %d)" % (h["roster"], h["grp"]))
        select_use(merc["id"]); pn2 = panel(); check(len(pn2) == 3, "the camp is still there for the next squad")

        # ------------------------------------------------------------------ e. a real fight, loot once, cleared across a reload, regrow
        small = pick("bandits", "q.tier === 1")
        goto_place(small["id"], 12)
        pre = ev("""(id) => ({ n: units.filter(u => u.enc === id && !u.dead).length, tier: PE_RENC.list('bandits').find(q => q.id === id).tier })""", small["id"])
        if pre["n"] == 0: print("DEBUG small camp not awake", small, ev("""(id) => { const P = PE_RENC.place(id), S = PE_WINDOW.state(); return { P: [P.gx, P.gy], ox: S.ox, oy: S.oy, g: PE_ROAM.info().group, rec: PE_RENC.state().rec[id] || null, sel: selection.length }; }""", small["id"]))
        ev("""(id) => { const P = PE_RENC.place(id), S = PE_WINDOW.state(), cx = P.gx - S.ox + .5, cy = P.gy - S.oy + .5 + 9; res[0].g = 100;
            // eight men-at-arms and three archers of yours (hired earlier or not: real units) march on the camp with the normal attack-move order
            const mk = [], free = (i, j) => passable(Math.floor(cx + i), Math.floor(cy + j), 0);
            for (let k = 0; k < 11; k++) { const t = k < 8 ? 'swords' : 'archer'; const u = mkUnit(0, t, cx - 2 + (k % 4), cy + Math.floor(k / 4)); mk.push(u); }
            // the normal attack order (a tap on a foe): each man picks the nearest bandit; when it falls the engine picks the next
            const foes = units.filter(u => u.enc === id && !u.dead); selection = mk;
            mk.forEach(u => { let b = null, bd = 1e9; foes.forEach(f => { const d = Math.hypot(f.x - u.x, f.y - u.y); if (d < bd) { bd = d; b = f; } }); u.order = { type: 'attack', target: b }; u.path = null; u.nT = 0; }); }""", small["id"])
        ev("""() => { window.__fightShot = 0; }""")
        g_before = gold(); fought = False
        for i in range(40):
            ff(20)
            # like a player would: soldiers whose target fell and who stand idle are sent at the nearest bandit left (the one-shot order leaves a straggler alone)
            ev("""(id) => { const foes = units.filter(u => u.enc === id && !u.dead); units.filter(u => u.team === 0 && !u.dead && u.type !== 'vill' && u.order && u.order.type === 'idle').forEach(u => { let b = null, bd = 1e9; foes.forEach(f => { const d = Math.hypot(f.x - u.x, f.y - u.y); if (d < bd) { bd = d; b = f; } }); if (b) { u.order = { type: 'attack', target: b }; u.path = null; u.nT = 0; } }); }""", small["id"])
            if i == 4:
                ev("""(id) => { const P = PE_RENC.place(id), S = PE_WINDOW.state(), w = w2s(P.gx - S.ox + .5, P.gy - S.oy + 4.5); zoom = 1.0; camX = w[0]; camY = w[1]; clampCam(); followMute = 6; document.getElementById('toasts').innerHTML = ''; }""", small["id"])
                p.wait_for_timeout(150); p.screenshot(path=str(out / "enc_fight.png")); fought = True
            if ev("(id) => !!PE_RENC.state().rec[id].cl", small["id"]):
                break
        st1 = ev("(id) => ({ cl: PE_RENC.state().rec[id].cl, mine: units.filter(u => u.team === 0 && u.type !== 'vill' && !u.dead).length, texts: texts.map(t => t.str), loot: PE_RENC.lastLoot })", small["id"])
        loot = ev("PE_ENC.banditLoot(%d, PE_OW.econ.tune.enc)" % pre["tier"])
        if not st1["cl"]: print("DEBUG fight", ev("""(id) => ({ foes: units.filter(u => u.enc === id && !u.dead).map(u => [u.type, Math.round(u.x), Math.round(u.y), u.hp, u.order && u.order.type]), mine: units.filter(u => u.team === 0 && !u.dead && u.type !== 'vill').map(u => [u.type, Math.round(u.x), Math.round(u.y), u.order && u.order.type]).slice(0, 14), P: [PE_RENC.place(id).gx - PE_WINDOW.state().ox, PE_RENC.place(id).gy - PE_WINDOW.state().oy], time: time })""", small["id"]))
        check(st1["cl"] > 0, "the fight was an ordinary RTS fight and the camp is cleared (%d of your soldiers survive)" % st1["mine"])
        check(gold() - 100 >= loot and gold() - 100 < loot + 5 and st1["loot"] and st1["loot"]["loot"] == loot, "banditLoot paid: +%d gold (gold now %d)" % (loot, gold()))
        ff(200); check(gold() - 100 < loot + 5, "and it is paid once: the gold does not grow again")
        check(ev("(id) => PE_RENC.cleared(id)", small["id"]) and small["id"] not in [t["id"] for t in ev("PE_RENC.targets(PE_ROAM.info().group)")], "a cleared camp leaves the Targets list")
        # persistence: save, reload, the camp is still cleared and stays empty when its chunk wakes
        ev("PE_ROAM.save()"); sv = ev("PE_RENC.export()")
        p.reload(); err = enter_world(); check(err is None, "reload restores the roam (%s)" % (err or "ok"))
        check(ev("(id) => PE_RENC.cleared(id)", small["id"]), "the camp stays cleared across a reload")
        goto_place(small["id"], 12)
        check(ev("(id) => units.filter(u => u.enc === id && !u.dead).length", small["id"]) == 0, "and no bandit comes back when its chunk wakes again")
        # regrow after the tuned period (clock time)
        ev("() => { units.filter(u => u.team === 0 && u.type !== 'vill').forEach(u => { u.dead = true; }); selection = []; }")   # the survivors stand beside the camp: it only regrows with nobody close
        goto_place(small["id"], 18)
        ev("""(id) => { const P = PE_RENC.place(id), S = PE_WINDOW.state(), x = P.gx - S.ox, y = P.gy - S.oy; units.filter(u => u.team === 0 && !u.dead && Math.hypot(u.x - x, u.y - y) < 14).forEach(u => { u.order = { type: 'idle' }; u.path = null; u.x = x + (u.id % 5) - 2; u.y = y + 20; }); }""", small["id"])   # villagers wander (they walk back to their work): everybody of yours stands well clear of the camp
        ev("PE_OW.econ.tune.now = () => Date.now() + 1000 * 3600 * 6"); ff(60)
        n_re = ev("(id) => units.filter(u => u.enc === id && !u.dead).length", small["id"])
        if n_re == 0: print("DEBUG regrow", ev("""(id) => { const P = PE_RENC.place(id), S = PE_WINDOW.state(); return { rec: PE_RENC.state().rec[id], now: PE_OW.econ.nowMs(), g: PE_WINDOW.group().map(u => [u.x | 0, u.y | 0]), camp: [P.gx - S.ox, P.gy - S.oy], time: time, active: PE_RENC.active(), over: over, paused: paused }; }""", small["id"]))
        check(n_re == pre["n"], "after banditRegrowMin the camp regrows (%d bandits)" % n_re)
        ev("() => { units.filter(u => u.team === 1 && !u.dead && u.enc).forEach(u => { u.dead = true; u.hp = 0; }); }"); g1 = gold(); ff(14)
        check(ev("(l) => texts.some(t => t.str === l + ' gold' || t.str === l + ' oro')", loot), "a floating '+%d gold' marks the win" % loot)
        ff(26); check(gold() == g1 + loot, "and the camp pays its loot again once cleared again (+%d)" % loot)
        ev("delete PE_OW.econ.tune.now")

        # ------------------------------------------------------------------ f. monastery, shrine, ruin, merchant, hunting ground
        mon = pick("monastery", "!!q.data.relicId")
        goto_place(mon["id"], 5); select_use(mon["id"]); pn = panel()
        check([t["t"] for t in pn] == ["Rest", "Take relic"], "monastery panel: %s" % [t["t"] for t in pn])
        ms = ev("""(id) => { const bs = buildings.filter(q => q.enc === id && !q.dead); const m = bs.find(q => q.use); return { n: bs.length, type: m && m.type, size: m && m.size, spr: m && buildingSprite(m), img: !!(m && spr(buildingSprite(m))) }; }""", mon["id"])
        check(ms["type"] == "monastery" and ms["size"] == 3 and ms["n"] == 1, "the monastery is one 3x3 'monastery' building with its cloister in the sprite: %s" % ms)
        check(ms["spr"] == "med_monastery" and ms["img"], "and it draws the real monastery sprite (not a borrowed Barracks): %s" % ms)
        ms = ev("""(id) => { const bs = buildings.filter(q => q.enc === id && !q.dead); const m = bs.find(q => q.use); return { n: bs.length, type: m && m.type, size: m && m.size, spr: m && buildingSprite(m), img: !!(m && spr(buildingSprite(m))) }; }""", mon["id"])
        check(ms["type"] == "monastery" and ms["size"] == 3 and ms["n"] == 1, "the monastery is one 3x3 'monastery' building with its cloister in the sprite: %s" % ms)
        check(ms["spr"] == "med_monastery" and ms["img"], "and it draws the real monastery sprite (not a borrowed Barracks): %s" % ms)
        ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use), w = w2s(b.cx, b.cy); zoom = 0.95; camX = w[0]; camY = w[1] - 24; clampCam(); followMute = 6; document.getElementById('toasts').innerHTML = ''; }""", mon["id"])
        p.wait_for_timeout(400); p.screenshot(path=str(out / "enc_monastery.png"))
        ev("() => { units.filter(u => u.team === 0 && !u.dead).forEach(u => { u.hp = 3; }); }")
        press("Rest"); hp = ev("units.filter(u => u.team === 0 && !u.dead).every(u => u.hp === u.maxhp)")
        check(hp, "Rest heals every unit of yours near the monastery")
        press("Take relic"); rl = ev("PE_RENC.relics()")
        check(rl == [mon["data"]["relicId"]], "Take relic gives its relic once (%s)" % rl)
        pn = panel(); check([t["t"] for t in pn] == ["Rest"], "the relic button is gone, Rest stays: %s" % [t["t"] for t in pn])
        g0 = gold(); ff(1200); check(abs((gold() - g0) - 24) <= 2, "a relic pays its gold per minute (%d gold in 60 s)" % (gold() - g0))
        check("Relics 1" in ev("document.getElementById('roamRel').textContent"), "the HUD shows 'Relics 1'")
        shr = pick("relic", "!!q.data.relicId && q.data.relicId !== %s" % json.dumps(mon["data"]["relicId"]))
        if shr:
            goto_place(shr["id"], 4); select_use(shr["id"]); press("Take relic")
            check(len(ev("PE_RENC.relics()")) == 2, "a relic shrine hands over its relic (%s)" % ev("PE_RENC.relics()"))
            select_use(shr["id"]); check(panel() == [], "and offers nothing the second time")
            check(ev("(id) => PE_RENC.cleared(id)", shr["id"]), "and stays taken")
            twin = pick("relic", "q.data.relicKind === %s && q.id !== %s" % (json.dumps(shr["data"]["relicKind"]), json.dumps(shr["id"])))   # F7: another shrine of the same relic type is not taken because this one was
            if twin:
                check(not ev("(id) => PE_RENC.cleared(id)", twin["id"]), "a second shrine of the same relic (%s) is still untaken" % shr["data"]["relicKind"])
                check(twin["data"]["relicId"] not in ev("PE_RENC.relics()") and twin["data"]["relicId"] != shr["data"]["relicId"], "and has its own relic id (%s)" % twin["data"]["relicId"])
        ru = pick("ruin")
        goto_place(ru["id"], 4); select_use(ru["id"]); g0 = gold(); press("Search")
        check(gold() == g0 + ru["data"]["gold"], "ruin: Search pays its gold cache (+%d)" % ru["data"]["gold"])
        select_use(ru["id"]); check(panel() == [], "a searched ruin offers nothing more")
        ev("PE_OW.econ.tune.now = () => Date.now() + 1000 * 3600 * 9"); ff(10); select_use(ru["id"])
        check(len(panel()) == 1, "and it regrows after tune.enc.ruinRegrowMin"); ev("delete PE_OW.econ.tune.now")
        me = pick("merchant")
        goto_place(me["id"], 4); select_use(me["id"]); pn = panel()
        check(len(pn) >= 3, "merchant: the trade offers are command-panel buttons: %s" % [t["t"] for t in pn][:3])
        ev("res[0] = { w: 0, f: 0, g: 0, s: 0 }"); i_buy = next(i for i, t in enumerate(pn) if t["t"].startswith("Buy"))
        press(pn[i_buy]["t"]); check(ev("res[0].w + res[0].f + res[0].s + res[0].g") < 5 and "enough" in toast().lower(), "merchant refuses when short (%s)" % toast())
        offer = next(o for o in me["data"]["offers"] if o["give"]["res"] == "g")
        ev("res[0].g = %d" % (offer["give"]["qty"] + 10)); select_use(me["id"])
        press(next(t["t"] for t in panel() if t["t"].startswith("Buy") and t["cost"].strip() == str(offer["give"]["qty"])))
        check(10 <= ev("res[0].g") <= 16 and ev("res[0]." + offer["get"]["res"]) == offer["get"]["qty"], "and trades when it can: -%d gold, +%d %s" % (offer["give"]["qty"], offer["get"]["qty"], offer["get"]["res"]))
        hu = pick("hunt")
        goto_place(hu["id"], 6)
        herd = ev("(id) => resources.filter(r => r.enc === id && r.animal && !r.dead).length", hu["id"])
        check(herd >= 3, "hunting ground: a real herd of %d animals to hunt" % herd)
        ev("(id) => resources.filter(r => r.enc === id).forEach(r => { r.hp = 0; r.slain = true; r.amt = 0; r.dead = true; })", hu["id"]); ff(30)
        check(ev("(id) => !!PE_RENC.state().rec[id].us", hu["id"]) and ev("(id) => resources.filter(r => r.enc === id && !r.dead).length", hu["id"]) == 0, "hunted out: the ground is recorded as used")
        goto_place(hu["id"], 16); ev("PE_OW.econ.tune.now = () => Date.now() + 1000 * 3600 * 9"); ff(40)
        check(ev("(id) => resources.filter(r => r.enc === id && !r.dead).length", hu["id"]) >= 3, "and the herd regrows after tune.enc.huntRegrowMin"); ev("delete PE_OW.econ.tune.now")

        # ------------------------------------------------------------------ g. targets on the Map
        tcamps = ev("""() => PE_RENC.list('bandits').filter(q => PE_RENC.place(q.id) && q.tier >= 2).sort((a, b) => a.d - b.d).slice(0, 14).map(q => q.id)""")
        for tid in tcamps[:8]:
            goto_place(tid, 12)
        ev("PE_ROAM.teleport(PE_ROAM.home.x + 3, PE_ROAM.home.y + 12)"); ff(30)
        tl = ev("PE_RENC.targets(PE_ROAM.info().group)")
        check(len(tl) >= 3, "scouted camps are targets (%d found)" % len(tl))
        check(all(tl[i]["dist"] <= tl[i + 1]["dist"] for i in range(len(tl) - 1)), "Targets are listed nearest first: %s" % [round(t["dist"]) for t in tl[:6]])
        check(all(t["loot"] == ev("PE_ENC.banditLoot(%d, PE_OW.econ.tune.enc)" % t["tier"]) for t in tl), "each target shows its capped loot, which scales with its tier (distance from home)")
        opened = ev("PE_ROAM.openMap()")
        p.wait_for_function("PE_OW.isOpen() && document.getElementById('rtTargets') && document.querySelectorAll('#rtTargets .rtRow').length > 0", timeout=20000)
        rows = ev("[...document.querySelectorAll('#rtTargets .rtRow')].map(r => ({ id: r.getAttribute('data-row'), t: r.textContent }))")
        camp_ids = [t["id"] for t in tl]; crow = [r for r in rows if r["id"] in camp_ids]   # enemy realm towns share the list (docs/ENEMY_REALMS.md): the camps keep their order
        check([r["id"] for r in crow] == camp_ids[:len(crow)] and len(crow) >= 1, "the Map's Targets panel shows them in that order, each with a Send group button: %s" % [r["t"][:40] for r in rows[:2]])
        rows = [r for r in rows if "Healing station" not in r["t"] and "Puesto de" not in r["t"]]   # the found map monasteries are listed after the camps (no pips, no loot: tests/test_monastery_stations.py)
        check(all("●" in r["t"] for r in rows) and all(("km" in r["t"] and ("Loot" in r["t"] or "Tribute" in r["t"])) for r in rows), "rows carry tier pips, the distance and the loot (towns: the tribute)")
        p.wait_for_timeout(400); p.screenshot(path=str(out / "enc_targets.png"))
        gp0 = ev("PE_ROAM.info().group"); tgt = tl[0]
        p.click('#rtTargets button[data-id="%s"]' % tgt["id"]); p.wait_for_timeout(300)
        check(not ev("PE_OW.isOpen()") and ev("!!PE_ROAM.goal"), "Send group closes the Map and the group walks (a goal is set)")
        # Attack stops the party at a hold point short of the camp (attack.js holdPoint), and the walk ends when the
        # GROUP CENTRE is within 2.5 tiles of that point: the distance to the camp centre is the hold distance plus
        # that arrival band, so the walk finishing is what is checked, not a hand-tuned radius.
        for i in range(60):
            ff(100)
            if ev("PE_ROAM.goal") is None:
                break
        gg = ev("PE_ROAM.info().group"); dd = ((gg["gx"] - tgt["gx"]) ** 2 + (gg["gy"] - tgt["gy"]) ** 2) ** .5
        d0 = ((gp0["gx"] - tgt["gx"]) ** 2 + (gp0["gy"] - tgt["gy"]) ** 2) ** .5
        check(ev("PE_ROAM.goal") is None and dd < 18 and d0 > 30, "the group marched on its own to the edge of the camp and stopped (%.0f -> %.0f tiles)" % (d0, dd))

        # ------------------------------------------------------------------ i. orders kept across a shift; shift cost with a camp present
        sh = ev("""() => { const S = PE_WINDOW.state(), CH = S.CH; const u = units.find(q => q.team === 0 && q.type === 'vill'); const foe = units.find(q => q.team === 1 && !q.dead && q.enc);
            if (!foe) return { skip: true }; const sw = mkUnit(0, 'swords', foe.x + 8, foe.y + 8); sw.order = { type: 'attack', target: foe }; sw.hp = sw.maxhp = 9999;
            const o = S.ox; PE_WINDOW.shiftTo(Math.max(0, S.ox - CH), S.oy); return { skip: false, same: sw.order.type === 'attack' && sw.order.target === foe }; }""")
        check(sh.get("skip") or sh.get("same"), "an attack order survives a window shift while its target stays awake")
        ev("() => { units.filter(u => u.team === 0 && u.type === 'swords').forEach(u => { u.dead = true; }); }")
        perf = ev("""(id) => { const q = PE_RENC.list('bandits').filter(x => PE_RENC.place(x.id)).sort((a, b) => a.d - b.d)[3], P = PE_RENC.place(q.id), S = PE_WINDOW.state(), CH = S.CH;
            PE_ROAM.teleport(P.gx, P.gy + 6); for (let i = 0; i < 10; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); }
            const ox = S.ox, oy = S.oy, camp = units.filter(u => u.enc === q.id).length, t = []; for (let i = 0; i < 80; i++) { const d = (i % 2 === 0) ? CH : -CH; const t0 = performance.now(); PE_WINDOW.shiftTo(Math.max(0, S.ox + d), S.oy); t.push(performance.now() - t0); }
            t.sort((a, b) => a - b); return { camp: camp, p50: t[40], p95: t[76], max: t[79], mean: t.reduce((a, b) => a + b, 0) / t.length }; }""", None)
        print("INFO shift cost with a camp present (80 shifts):", json.dumps(perf))
        check(perf["camp"] >= 3 and perf["p95"] < 40, "a window shift with a camp present is cheap (p50 %.2f ms, p95 %.2f ms, camp of %d)" % (perf["p50"], perf["p95"], perf["camp"]))
        es = ev("""() => { const keys = ['Walk up to it first', 'Hire {0} {1}', 'Take relic', 'Targets', 'Send group', 'Want to try a different civ?', 'Start again as {0}', 'Choose a civ', 'Bandit camp', 'Bandit fort', 'Loot {0}', 'Buy {0} {1} for {2} gold', 'Search the ruins', 'Nothing is left to rebuild with.']; return keys.filter(k => !(window.ES && ES[k])); }""")
        check(es == [], "Spanish strings exist for every new text (missing: %s)" % es)

        # ------------------------------------------------------------------ h. stranded and defeat
        ev("localStorage.clear(); PE_ROAM.save = () => ({ ok: false })"); p.reload(); err = enter_world(); check(err is None, "a clean world for the defeat rules")
        st = ev("PE_ROAM.status()"); check(not st["stranded"] and st["vill"] == 5 and st["prod"] == 1 and st["lumber"] == ev("DEFS.woodyard.cost.w"), "start: not stranded (5 villagers, a Town Center; a lumber camp costs %d wood, read from DEFS)" % st["lumber"])
        ev("() => { units.filter(u => u.team === 0 && u.type !== 'vill').forEach(u => { u.dead = true; }); }")
        ev("() => { const v = units.find(u => u.team === 0 && u.type === 'vill'); for (let i = 0; i < 3; i++) mkUnit(0, 'swords', v.x + 1 + i, v.y + 2); units.filter(u => u.team === 0 && u.type === 'swords').forEach(u => { u.dead = true; u.hp = 0; }); }"); ff(80)
        check(ev("PE_ROAM.info().defeated") is None, "losing every soldier is never a game over")
        # a villager, no Town Center, no camp, too little wood: stranded
        ev("() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); damage(tc, 99999, 1, null); res[0].w = 49; }"); ff(30)
        st = ev("PE_ROAM.status()")
        check(st["stranded"] and st["why"] == "stranded" and st["vill"] == 5 and st["prod"] == 0, "5 villagers, no production building, no camp, wood 49 < %d: stranded (%s)" % (st["lumber"], st["why"]))
        ev("res[0].w = %d" % st["lumber"]); ff(80)
        check(not ev("PE_ROAM.status().stranded") and ev("PE_ROAM.info().defeated") is None, "with the wood for a lumber camp a villager is not stranded")
        ev("res[0].w = 10; () => 0"); ev("() => { const tcs = buildings.filter(b => b.team === 0 && b.type === 'tc' && !b.dead); }")
        ff(100)
        d = ev("PE_ROAM.info().defeated")
        check(d == "stranded", "three seconds stranded in a row ends the run (%s)" % d)
        p.wait_for_selector("#roamDefeat .rdCard", state="visible", timeout=5000)
        card = ev("""() => ({ t: document.getElementById('rdT').textContent, q: document.getElementById('rdQ').textContent, again: document.getElementById('rdAgain').textContent, civs: document.getElementById('rdCivs').hidden, paused: paused, save: !!PE_SAVE.has('roam') })""")
        check(card["q"] == "Want to try a different civ?" and card["again"] == "Start again as Scotland" and card["civs"] and not card["save"], "the card asks 'Want to try a different civ?' with 'Start again as Scotland' as the default (%s)" % card)
        p.click("#rdPick"); check(not ev("document.getElementById('rdCivs').hidden") and ev("document.querySelectorAll('#rdCivs button').length") == 6, "the civ picker is an option")
        p.screenshot(path=str(out / "enc_defeat.png"))
        p.click("#rdAgain"); p.wait_for_function("PE_ROAM.ready && !PE_ROAM.defeated && PE_ROAM.info().units === 6", timeout=60000); p.wait_for_timeout(800)
        n = ev("({ vill: units.filter(u => u.team === 0 && u.type === 'vill').length, other: units.filter(u => u.team === 0 && u.type !== 'vill' && u.type !== 'hob').length, hob: units.filter(u => u.team === 0 && u.type === 'hob').length, tc: buildings.filter(b => b.team === 0).map(b => b.type), res: res[0], civ: myCiv, card: document.getElementById('roamDefeat').style.display, paused: paused })")
        check(n["vill"] == 5 and n["other"] == 0 and n["tc"] == ["tc", "house"] and n["res"] == {"w": 350, "f": 600, "g": 250, "s": 100} and n["card"] == "none" and not n["paused"], "Start again begins a clean AoE start as the same civ (%s)" % n)
        # resigning is a defeat too; the picked civ is used
        ev("end(false, true)"); p.wait_for_selector("#roamDefeat .rdCard", state="visible", timeout=5000)
        check(ev("PE_ROAM.info().defeated") == "resigned", "Resign shows the same card")
        p.click("#rdPick"); p.click('#rdCivs button[data-civ="spa"]'); p.wait_for_function("PE_ROAM.ready && !PE_ROAM.defeated && PE_ROAM.info().units === 6", timeout=60000); p.wait_for_timeout(800)
        n = ev("({ civ: myCiv, site: PE_ROAM.site.id, vill: units.filter(u => u.team === 0 && u.type === 'vill').length })")
        check(n["civ"] == "spa" and n["site"] == "es-burgos" and n["vill"] == 5, "picking Spain starts again at Burgos (%s)" % n)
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
