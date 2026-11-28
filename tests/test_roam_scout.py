#!/usr/bin/env python3
"""THE STARTING HOBELAR and his AUTO-EXPLORE (ios/WebGame/scout.js + roam.js walks + window.js group/parkUnit + home.js), headless against file://.

    python3 tests/test_roam_scout.py [--browser webkit|chromium] [--out DIR]

a. The roam start is a Town Center, 5 villagers and ONE Hobelar beside it (the unit waits for his sprite set), and an old save without a Hobelar loads without making one.
b. Explore sends only him: the villagers keep their build orders, the fog discovered around home grows outward over simulated time, he never leaves the radius
   (ECON scoutRadius), he rides on as his own marching party while the window stays with the village, and the fog is revealed along his path as a party.
c. He keeps the margin (scoutCampMargin) from a bandit camp he has seen (one is placed on his way).
d. A manual order, a long walk and 'Go there' cancel Explore; a villager's build order does not cancel the Hobelar's long walk, and a Hobelar's Explore does not cancel the
   villagers' walk (a long walk applies only to the units that were sent).
e. When everything inside the radius is explored he rides home and idles (the Idle count shows him only then); Explore resumes.
f. Save / reload keeps the mission (exploring flag, target, radius), live or as a party. The Explore button and the state line are in the panel, Spanish strings exist.
Screenshots in --out: scout_start.png, scout_explore_button.png, scout_fog.png, scout_camp.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

INIT = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;"

# These tests are about encounter / scout MECHANICS at particular camps, and several steps depend on where the nearest camps lie (a window shift, a chunk edge).
# They keep the old layout (graceRadius 18, no first-contact camp) and no raids (they count every team-1 unit as a bandit and run long fast-forwards); the new pacing layout is covered by test_roam_pacing.py and tests/unit/encounters.test.cjs.
PIN = "window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});"
INIT = INIT + PIN

STATE = """() => {
    const E = PE_ENDLESS, S = PE_WINDOW.state(), home = PE_ROAM.info().home, sc = PE_SCOUT.info()[0] || null;
    const fi = E.fogInfo(); let far = 0;
    for (let a = 0; a < 360; a += 6) for (let d = 30; d < 140; d += 2) { if (E.discovered(home.x + Math.cos(a / 57.3) * d, home.y + Math.sin(a / 57.3) * d)) far = Math.max(far, d); }
    return { sc, disc: fi.discovered, far, ox: S.ox, oy: S.oy, t: time, d: sc ? Math.hypot(sc.x - home.x, sc.y - home.y) : null, home };
}"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        ff = lambda n, dt=0.1: ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])
        shot = lambda name: p.screenshot(path=str(out / ("scout_%s.png" % name)))

        def start(fresh=True):
            p.goto(URL + "#world"); p.wait_for_timeout(1800)
            if fresh: ev("try { localStorage.removeItem('pe_roam_v1'); } catch (_) {} 0")
            ev("PE_ROAM.begin(%s)" % ("{ fresh: true }" if fresh else "")); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=90000)
            check(ev("PE_ROAM.err") is None, "the roam world starts (%s)" % ev("PE_ROAM.err"))

        def wait_hob(n=1):
            p.wait_for_function("units.filter(u => u.team === 0 && u.type === 'hob').length >= %d" % n, timeout=60000)

        def sim(steps, dt=0.1, chunk=100, until=None):
            """simulate; returns the samples [(t, x, y, live, m, disc)]"""
            rows = []
            for _ in range(0, steps, chunk):
                ff(chunk, dt); st = ev(STATE)
                if st["sc"]: rows.append((st["t"], st["sc"]["x"], st["sc"]["y"], st["sc"]["live"], st["sc"]["m"], st["disc"], st["far"], st["ox"], st["oy"]))
                if until and ev(until): break
            return rows

        # ------------------------------------------------------------------ a. the start kit
        start(); wait_hob(); p.wait_for_timeout(600)
        kit = ev("""() => ({ vill: units.filter(u => u.team === 0 && u.type === 'vill').length, hob: units.filter(u => u.team === 0 && u.type === 'hob').length, all: units.filter(u => u.team === 0).length,
            tc: buildings.filter(b => b.team === 0 && b.type === 'tc' && !b.scenery).length, other: buildings.filter(b => b.team === 0 && !b.scenery && b.type !== 'tc').length,
            hobSc: units.filter(u => u.team === 0 && u.type === 'hob' && u.sc && u.sc.m === '').length, near: (() => { const h = units.find(u => u.team === 0 && u.type === 'hob'), tc = buildings.find(b => b.team === 0 && b.type === 'tc'); return Math.hypot(h.x - tc.cx, h.y - tc.cy); })(),
            ready: PELoad.typeReady('hob', 0), idle: idleOf(0) })""")
        check(kit["tc"] == 1 and kit["vill"] == 5 and kit["hob"] == 1 and kit["all"] == 6 and kit["other"] == 1, "the start is a Town Center, the starting House, 5 villagers and ONE Hobelar: %s" % kit)
        check(kit["ready"] and kit["near"] < 8 and kit["hobSc"] == 1, "he stands beside the Town Center (%.1f tiles), his sprite set is loaded, he carries the scout state" % kit["near"])
        check(kit["idle"] >= 1, "he shows in the Idle count while he is idle (%d)" % kit["idle"])
        ev("PE_ROAM.ensureTcInView(); 0"); shot("start")

        # ------------------------------------------------------------------ the panel: Explore button, state line, hotkey, Spanish
        # the raiders' own Hobelars are team 1 and stand in the same window: only YOUR scout carries the Explore command
        ev("selection = [units.find(u => u.team === 0 && u.type === 'hob')]; refreshPanel(true); 0"); p.wait_for_timeout(200)
        pan = ev("""() => ({ btn: !![...document.querySelectorAll('#panel .abtn')].find(b => b.getAttribute('data-a') === 'explore'), hk: HK.explore, es: ES['Explore'], es2: ES['Exploring...'], es3: ES['Returning'], es4: ES['btn::Explore'] })""")
        check(pan["btn"] and pan["hk"] == "Q", "the Hobelar's command panel has the Explore button and a hotkey %s" % pan)
        check(pan["es"] and pan["es2"] and pan["es3"] and pan["es4"], "Spanish strings exist for Explore, Exploring..., Returning")
        ev("PE_ROAM.camFree = true; 0"); shot("explore_button")
        ev("selection = units.filter(u => u.team === 0 && u.type === 'vill'); refreshPanel(true); 0")
        check(not ev("!![...document.querySelectorAll('#panel .abtn')].find(b => b.getAttribute('data-a') === 'explore')"), "villagers selected: no Explore button")

        # ------------------------------------------------------------------ b. explore with a villager building
        ev("""() => { PE_OW.econ.tune.scoutRadius = 54; const v = units.find(u => u.team === 0 && u.type === 'vill'); res[0].w += 500; window.__v = v.id;
            for (let r = 6; r < 18; r++) for (let a = 0; a < 24; a++) { const tx = Math.round(v.x + Math.cos(a / 24 * 6.283) * r), ty = Math.round(v.y + Math.sin(a / 24 * 6.283) * r);
              if (canPlace(tx, ty, 2)) { const b = mkBuilding(0, 'house', tx, ty, false, DEFS.house.cost); assignBuild(v, b); window.__house = b.id; return } } }""")
        d0 = ev(STATE); win0 = (d0["ox"], d0["oy"])
        ev("selection = [units.find(u => u.team === 0 && u.type === 'hob')]; refreshPanel(true); 0")
        p.click("#panel .abtn[data-a='explore']")
        sc = ev("PE_SCOUT.info()[0]")
        check(sc["m"] == "x", "Explore puts only the Hobelar on a mission (m=%s)" % sc["m"])
        check(ev("units.filter(u => u.type === 'vill' && u.sc).length") == 0 and ev("units.find(u => u.id === window.__v).order.type") in ("build", "move"), "the villager keeps his build order")
        info = ev("(() => { const h = units.find(u => u.team === 0 && u.type === 'hob'); return PE_SCOUT.label(h) })()")
        check(bool(info), "the state line says what he does ('%s')" % info)
        ev("selection = [units.find(u => u.team === 0 && u.type === 'hob')]; refreshPanel(true); 0"); p.wait_for_timeout(150)
        check("Exploring" in ev("document.getElementById('panel').textContent"), "his info line shows Exploring...")
        check(ev("idleOf(0)") == ev("units.filter(u => u.team === 0 && u.type === 'vill' && u.order.type === 'idle').length"), "while he explores he is not in the Idle count")
        rows = sim(60)   # a few seconds: he rides out of the window
        rows += sim(2400, until="PE_SCOUT.info()[0] && PE_SCOUT.info()[0].m !== 'x'")
        mx = max(((r[1] - d0["home"]["x"]) ** 2 + (r[2] - d0["home"]["y"]) ** 2) ** 0.5 for r in rows)
        radius = 54
        check(mx <= radius + 6, "he never leaves the radius (max %.1f tiles of %d)" % (mx, radius))
        check(any(not r[3] for r in rows), "he rode on as his own marching party (parked samples: %d of %d)" % (sum(1 for r in rows if not r[3]), len(rows)))
        check(all((r[7], r[8]) == win0 for r in rows), "the window stayed with the village the whole time")
        discs = [r[5] for r in rows]; fars = [r[6] for r in rows]
        check(discs[-1] > d0["disc"] + 400 and all(discs[i] <= discs[i + 1] for i in range(len(discs) - 1)), "the discovered fog grows over time (%d -> %d cells)" % (d0["disc"], discs[-1]))
        check(fars[-1] > fars[0] + 6, "it grows outward (farthest discovered ring %d -> %d tiles from home)" % (fars[0], fars[-1]))
        par = [r for r in rows if not r[3]]
        check(len(par) >= 3 and par[-1][5] > par[0][5], "the fog is revealed along his path while he is a party (%d -> %d cells)" % (par[0][5] if par else 0, par[-1][5] if par else 0))
        vstate = ev("(() => { const v = units.find(u => u.id === window.__v), h = buildings.find(b => b.id === window.__house); return { order: v && v.order.type, done: h && h.done, prog: h && h.progress } })()")
        check(vstate["done"] or vstate["order"] in ("build", "gather"), "the villager kept building while the Hobelar rode (%s)" % vstate)
        ev("(() => { const h = PE_SCOUT.units()[0]; const g = PE_SCOUT.info()[0]; PE_ENDLESS.lookAt(PE_ROAM.info().home.x, PE_ROAM.info().home.y); zoom = Math.max(zMin(), 0.32); render(); })()"); p.wait_for_timeout(300); shot("fog")
        # ------------------------------------------------------------------ e. when done: home + idle
        rows2 = sim(3000, until="PE_SCOUT.info()[0] && PE_SCOUT.info()[0].m === ''")
        end = ev(STATE)
        check(end["sc"]["m"] == "" and end["d"] < 9, "when the area is explored he rides home and idles (m='%s', %.1f tiles from home)" % (end["sc"]["m"], end["d"]))
        check(end["sc"]["live"], "he is back as a live unit beside the Town Center")
        check(ev("idleOf(0)") >= 1, "back home and idle he shows in the Idle count again")
        # resume on command
        ev("PE_SCOUT.explore(PE_SCOUT.units()); 0"); check(ev("PE_SCOUT.info()[0].m") == "x", "Explore resumes the mission")

        # ------------------------------------------------------------------ d. manual orders cancel; walks belong to the walkers
        ev("PE_SCOUT.stop(PE_SCOUT.units()[0]); 0"); ff(10)
        ev("""() => { const h = PE_SCOUT.units()[0], st = PE_WINDOW.state(); if (!units.includes(h)) PE_WINDOW.wakeUnits([h]); PE_SCOUT.explore([h]); }""")
        ff(5); ev("""() => { const h = PE_SCOUT.units()[0]; if (units.includes(h)) { h.order = { type: 'move' }; h.path = null; setPath(h, Math.min(MAP - 6, Math.round(h.x) + 3), Math.round(h.y)); } }""")
        check(ev("PE_SCOUT.info()[0].m") == "", "the move order clears Explore at once, without waiting for the scout tick")
        ff(10); check(ev("PE_SCOUT.info()[0].m") == "", "a manual move order cancels Explore")
        ev("""() => { const h = PE_SCOUT.units()[0]; selection = [h]; const g = PE_ROAM.info().home; PE_ROAM.go(g.x + 44, g.y); }""")
        check(ev("PE_SCOUT.info()[0].m") == "w", "'Go there' for the Hobelar is his own long walk")
        ev("""() => { const v = units.find(u => u.team === 0 && u.type === 'vill' && u.order.type !== 'build'); res[0].w += 500;
            for (let r = 6; r < 18; r++) for (let a = 0; a < 24; a++) { const tx = Math.round(v.x + Math.cos(a / 24 * 6.283) * r), ty = Math.round(v.y + Math.sin(a / 24 * 6.283) * r);
              if (canPlace(tx, ty, 2)) { const b = mkBuilding(0, 'house', tx, ty, false, DEFS.house.cost); assignBuild(v, b); return } } }""")
        ff(60); check(ev("PE_SCOUT.info()[0].m") == "w", "a villager's build order does not cancel the Hobelar's long walk")
        # a villager group's walk is not cancelled by a build order given to ANOTHER villager, nor by the scout
        ev("PE_SCOUT.stop(PE_SCOUT.units()[0]); 0")
        # The Hobelar was the only selected unit on his 'Go there' walk, so the window followed him (a 28 tile shift) and the villagers who stood west of the new window sleep in
        # their chunk (by design: the window follows the selected group). Bring the window back to the village so the villagers are live again before the next checks.
        ev("() => { selection = [PE_SCOUT.units()[0]]; const h = PE_ROAM.info().home; PE_ROAM.teleport(h.x, h.y); }")
        p.wait_for_function("units.filter(u => u.team === 0 && u.type === 'vill' && u.order.type === 'idle').length >= 2", timeout=10000)
        ev("""() => { const vs = units.filter(u => u.team === 0 && u.type === 'vill' && u.order.type === 'idle'); window.__w = vs.slice(0, 1).map(u => u.id); selection = vs.slice(0, 1); const g = PE_ROAM.info().group; PE_ROAM.go(g.gx + 30, g.gy + 6); }""")
        check(ev("!!PE_ROAM.info().goal") and len(ev("PE_ROAM.walkers || []")) == 1, "a long walk of one villager has exactly one walker")
        ev("""() => { const o = units.find(u => u.team === 0 && u.type === 'vill' && !window.__w.includes(u.id)); const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); const r = resources.find(q => !q.dead && q.kind === 'tree'); if (r) setGather(o, r); }""")
        ff(20); check(ev("!!PE_ROAM.info().goal"), "a gather order given to another villager does not cancel his walk")
        ev("""() => { PE_SCOUT.explore(PE_SCOUT.units()); }"""); ff(20)
        check(ev("!!PE_ROAM.info().goal"), "the Hobelar's Explore does not cancel the villager's walk")
        ev("""() => { const u = units.find(q => window.__w.includes(q.id)); if (u) { const r = resources.find(q => !q.dead && q.kind === 'tree'); setGather(u, r); } }"""); ff(20)
        check(not ev("!!PE_ROAM.info().goal"), "an order given to the walker still cancels his walk")

        # ------------------------------------------------------------------ c. the camp margin
        # (where he walks depends on the terrain and on which chunks were laid out, so a camp at a fixed bearing may never come near him: the camp is put AHEAD of him,
        #  once he is 40+ tiles out, 14-26 tiles further along his bearing from home)
        start(); wait_hob(); ev("PE_ROAM.camFree = false; PE_OW.econ.tune.scoutRadius = 80; PE_SCOUT.explore(PE_SCOUT.units()); 0")
        for _ in range(0, 4000, 40):
            ff(40)
            if ev("(() => { const i = PE_SCOUT.info()[0], hm = PE_ROAM.info().home; return !!i && Math.hypot(i.x - hm.x, i.y - hm.y) >= 40; })()"): break
        cinfo = ev("""() => { const home = PE_ROAM.info().home, S = PE_WINDOW.state(), sc = PE_SCOUT.info()[0]; let best = null;
            const base = Math.atan2(sc.y - home.y, sc.x - home.x);
            for (let da = 0; da <= 150 && !best; da += 15) for (let sg = -1; sg <= 1 && !best; sg += 2) for (let d = 14; d <= 26 && !best; d += 4) {
                const a = base + sg * da / 57.3, x = Math.round(sc.x + Math.cos(a) * d), y = Math.round(sc.y + Math.sin(a) * d); let ok = true;
                for (let j = -6; j <= 6; j += 2) for (let i = -6; i <= 6; i += 2) { PE_WINDOW.ensure(S, Math.floor((x + i) / S.CH), Math.floor((y + j) / S.CH)); const gi = (y + j) * S.G + x + i; if (S.T[gi] >= 2 || (S.FL[gi] & 4)) ok = false; }
                if (ok) best = { x, y }; }
            if (best) PE_SCOUT.extraCamps = [{ id: 'test-camp', x: best.x, y: best.y }]; return best; }""")
        check(cinfo is not None, "a bandit camp is placed %s" % cinfo)
        crow = []
        for _ in range(0, 4000, 40):
            ff(40); s_ = ev("(() => { const i = PE_SCOUT.info()[0]; return i ? [i.x, i.y, i.m] : null })()")
            if s_: crow.append(s_)
            if s_ and s_[2] != "x": break
        dmin = min(((c[0] - cinfo["x"]) ** 2 + (c[1] - cinfo["y"]) ** 2) ** 0.5 for c in crow)
        check(dmin >= 10 - 1.5, "he keeps the margin from the seen camp (closest %.1f tiles, margin 10)" % dmin)
        check(len(crow) > 20 and dmin <= 32, "and he kept exploring around it (%d samples, closest %.1f)" % (len(crow), dmin))
        ev("""(c) => { PE_ENDLESS.lookAt(c.x, c.y); zoom = Math.max(zMin(), 0.5); render(); }""", cinfo); p.wait_for_timeout(300); shot("camp")

        # ------------------------------------------------------------------ f. save / reload keeps the mission
        start(); wait_hob()
        ev("PE_OW.econ.tune.scoutRadius = 62; 0"); ev("PE_SCOUT.explore(PE_SCOUT.units()); 0")
        sim(500, until="PE_SCOUT.info()[0] && !PE_SCOUT.info()[0].live")
        before = ev(STATE); check(before["sc"] is not None and not before["sc"]["live"] and before["sc"]["m"] == "x", "(setup) he is a marching party on a mission %s" % (before["sc"],))
        r = ev("PE_ROAM.save()"); check(bool(r and r.get("ok")), "the roam world saves mid-mission %s" % json.dumps(r))
        side = ev("JSON.parse(localStorage.getItem('pe_roam_v1')).sc")
        check(side and side["u"] and side["u"][0]["m"] == "x" and side["u"][0]["r"] == 62, "the sidecar holds the mission and the radius %s" % json.dumps(side))
        # reload: the same page storage, a new page load
        p.reload(); p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=90000)
        after = ev(STATE)
        check(ev("PE_ROAM.restored") and after["sc"] is not None and after["sc"]["m"] == "x" and after["sc"]["r"] == 62, "reload keeps the mission: exploring, radius %s" % (after["sc"],))
        check(after["sc"] and abs(after["sc"]["x"] - before["sc"]["x"]) < 6 and abs(after["sc"]["y"] - before["sc"]["y"]) < 6, "he is where he was")
        ff(300); later = ev(STATE)
        check(later["disc"] > after["disc"], "and he goes on exploring after the reload (%d -> %d cells)" % (after["disc"], later["disc"]))
        check(ev("units.filter(u => u.team === 0 && u.type === 'hob').length + PE_SCOUT.units().filter(u => !units.includes(u)).length") == 1, "still exactly one Hobelar")
        # an old save without a Hobelar loads, and none is created
        ev("""() => { const h = PE_SCOUT.units()[0]; const i = units.indexOf(h); if (i >= 0) units.splice(i, 1); else PE_WINDOW.state().dormant.forEach(r => { const k = r.units.indexOf(h); if (k >= 0) r.units.splice(k, 1); }); PE_SCOUT.pend = false; recalcPop(); }""")
        ev("PE_ROAM.save(); 0")
        side = ev("(() => { const o = JSON.parse(localStorage.getItem('pe_roam_v1')); o.sc = undefined; localStorage.setItem('pe_roam_v1', JSON.stringify(o)); return 1 })()")
        p.reload(); p.wait_for_timeout(1800); ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=90000); p.wait_for_timeout(2500); ff(50)
        check(ev("PE_ROAM.restored") and ev("PE_SCOUT.units().length") == 0 and ev("units.filter(u => u.team === 0 && u.type === 'vill').length") == 5, "an old save without a Hobelar loads and none is created")
        br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
