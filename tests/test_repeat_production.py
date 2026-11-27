#!/usr/bin/env python3
"""REPEAT production (owner 2026-11-21: 'the TCs have to be continually producing villagers in AoE'). Headless WebKit against file://.

    python3 tests/test_repeat_production.py [--browser webkit|chromium] [--out DIR]

Skirmish (STEP drives update() with no income, so the arithmetic is exact):
a. the Repeat badge sits on the unit buttons of production buildings (Town Center villager, Barracks, ...), has a 28 px touch target, a clear off / on look
   and does not enlarge the panel; tapping it (or Shift + the unit's key) toggles it, per building and per unit type.
b. ON: villagers keep coming while food lasts (queue never over 2, cost paid at queue time), stops at the pop cap with ONE toast (at most one per 20 s)
   and resumes after a House, stops without food (badge dims: 'waiting') and resumes when food arrives.
c. tapping the queue strip cancels the last queued unit (refund) and turns Repeat off for that unit; selecting two Town Centers toggles both.
d. generic: a Barracks repeats Men-at-arms through the same code path.
e. SaveV1: the flag round-trips; a save without it (an old save) loads with Repeat off.
Open world (roam): a repeating Town Center keeps training while it is off-screen (catch-up) within the food and the pop room, and the flag survives the
dormant export and a save + reload. No page errors.  Screenshots: DIR/repeat_*.png
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, STEP, open_game, URL
from test_overworld import INIT, URL as WURL

VT = "DEFS.vill.t"
FREEZE = """(() => { units = units.filter(u => !(u.team === 0 && u.type === 'vill')); resources.length = 0; buildings.forEach(b => { if (b.type === 'farm') b.amt = 0 }); window.aiThink = function () {}; window.__toasts = []; const o = window.__toastOrig || toast; window.__toastOrig = o;
  window.toast = function (m) { window.__toasts.push([time, String(m)]); return o.apply(this, arguments); }; return units.filter(u => u.team === 0).length })()"""
TC = "buildings.find(b => b.team === 0 && b.type === 'tc' && !b.dead)"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        p = open_game(ctx, "spa", "fra", errors, "#menu")
        ev = lambda js, arg=None: run(p, js, arg)
        ev(SETUP, ["spa", "fra", 2])
        ev(FREEZE)
        ev("res[0].f = 5000; res[0].w = 5000; res[0].g = 5000; recalcPop(); popCap[0] = 200; 0")
        vt = ev(VT)
        step = lambda s: ev(STEP, s)
        vills = lambda: ev("units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead).length")
        sel = lambda js: ev("(() => { const l = (" + js + "); selection = l; refreshPanel(true); return l.length })()")
        tcid = ev(TC + ".id")

        # ---------------------------------------------------------------- a. the badge
        sel("[" + TC + "]")
        panel0 = ev("(() => { const r = document.getElementById('panel').getBoundingClientRect(); return [r.width, r.height] })()")
        info = ev("""(() => { const b = document.querySelector('#panel .abtn[data-a="vill"] .rpt'); if (!b) return null; const r = b.getBoundingClientRect(), cx = r.x + r.width / 2, cy = r.y + r.height / 2;
            let hit = 0, tot = 0; for (const dx of [-3, 10, 23]) for (const dy of [-3, 10, 23]) { tot++; const e = document.elementFromPoint(r.x + dx, r.y + dy); if (e && e.closest('.rpt') === b) hit++; }
            return { on: b.classList.contains('on'), aria: b.getAttribute('aria-checked'), label: b.getAttribute('aria-label'), w: r.width, hit, tot, desk: DESK, hk: (pActs.find(a => a.t === 'vill') || {}).hk } })()""")
        check(info is not None, "the Town Center's Villager button carries a Repeat badge")
        check(info and not info["on"] and info["aria"] == "false", "it starts OFF (%s)" % (info and info["label"]))
        check(info and info["hit"] >= 7, "its touch area is about 28 px (%d of %d probe points hit it)" % (info["hit"], info["tot"]))
        no_other = ev("[...document.querySelectorAll('#panel .abtn')].filter(b => b.querySelector('.rpt')).map(b => b.dataset.a)")
        check(no_other == ["vill"], "only the trainable unit button has one (%s)" % no_other)
        p.screenshot(path=str(out / "repeat_desktop_off.png"))
        p.locator('#panel .abtn[data-a="vill"] .rpt').click()
        check(ev(TC + ".rep && " + TC + ".rep.vill === 1") is True, "tapping the badge turns Repeat ON for that building and unit")
        check(ev("document.querySelector('#panel .abtn[data-a=\"vill\"] .rpt').classList.contains('on')"), "the badge shows the ON state")
        check(ev("document.querySelector('#panel .abtn[data-a=\"vill\"] .rpt').getAttribute('aria-checked')") == "true", "and says so for assistive tech")
        panel1 = ev("(() => { const r = document.getElementById('panel').getBoundingClientRect(); return [r.width, r.height] })()")
        check(panel1[0] <= panel0[0] + 1 and abs(panel1[1] - panel0[1]) <= 1, "the panel did not grow (%s -> %s)" % (panel0, panel1))
        p.screenshot(path=str(out / "repeat_desktop_on.png"))
        p.locator('#panel .abtn[data-a="vill"] .rpt').click()
        check(ev(TC + ".rep") is None, "tapping again turns it OFF (no flag left on the building)")
        if info and info["desk"] and info["hk"]:
            ev("paused = false; 0"); p.keyboard.press("Shift+" + info["hk"]); ev("paused = true; 0")
            check(ev(TC + ".rep && " + TC + ".rep.vill") == 1, "Shift + %s toggles it ON from the keyboard" % info["hk"])
            # Repeat is ON and keys need the game unpaused: freeze the world for the press, or a frame that lands between
            # these calls makes Repeat queue a villager of its own and the plain key adds a second (q0 + 2)
            ev("window.__upd = update; update = function () {}; 0")
            q0 = ev(TC + ".queue.length"); ev("paused = false; 0"); p.keyboard.press(info["hk"]); ev("paused = true; update = window.__upd; 0")
            check(ev(TC + ".queue.length") == q0 + 1, "the plain key still queues one villager")
            ev("paused = false; 0"); p.keyboard.press("Shift+" + info["hk"]); ev("paused = true; 0"); check(ev(TC + ".rep") is None, "Shift + the key again turns it OFF")
        else:
            print("SKIP keyboard (touch layout)")
        ev(TC + ".queue.length = 0; 0")

        # ---------------------------------------------------------------- b. food lasts: villagers keep coming; the queue stays short
        v0 = vills(); f0 = ev("res[0].f"); cost = ev("DEFS.vill.cost.f")
        sel("[" + TC + "]"); p.locator('#panel .abtn[data-a="vill"] .rpt').click()
        mx = 0
        for _ in range(10):
            step(vt * 0.5); mx = max(mx, ev(TC + ".queue.length"))
        step(vt * 3)
        got = vills() - v0
        check(got >= 5, "ON, food 5000: %d villagers came in %.0f s with no taps" % (got, vt * 8))
        check(mx <= 2, "the queue never holds more than 2 (max %d)" % mx)
        paid = f0 - ev("res[0].f")
        check(paid == cost * (got + ev(TC + ".queue.length")), "food is paid at queue time, one cost per unit (%d paid for %d out + %d queued)" % (paid, got, ev(TC + ".queue.length")))

        # ---------------------------------------------------------------- b2. the pop cap: one toast, then it resumes after a House
        ev("window.__toasts = []; 0")
        ev(TC + ".queue.length = 0; popCap[0] = popOf(0) + 3; 0"); v1 = vills(); t0 = ev("time")
        for _ in range(60):
            step(1)
            if any("Population limit" in x[1] for x in ev("window.__toasts")): break
        step(10)
        pt = [x for x in ev("window.__toasts") if "Population limit" in x[1]]
        check(len(pt) == 1, "ONE 'Population limit' toast when it first waits for room, and no second one 10 s later (%d)" % len(pt))
        step(vt * 3)
        check(vills() - v1 == 3 and ev("popOf(0) <= popCap[0]"), "at the pop cap it stops exactly there (%d trained, pop %d / %d)" % (vills() - v1, ev("popOf(0)"), ev("popCap[0]")))
        step(70)
        pt = [x for x in ev("window.__toasts") if "Population limit" in x[1]]
        gaps = [b[0] - a_[0] for a_, b in zip(pt, pt[1:])]
        check(len(pt) >= 2 and all(g >= 20 for g in gaps) and len(pt) <= (pt[-1][0] - pt[0][0]) // 20 + 1, "and at most one per 20 s afterwards (%d toasts, gaps %s)" % (len(pt), [round(g) for g in gaps]))
        check(not any("Not enough" in x[1] for x in ev("window.__toasts")), "no 'Not enough resources' spam from the auto-queue")
        v2 = vills()
        ev("""(() => { const tc = %s; for (let r = 5; r < 16; r++) for (let a = 0; a < 24; a++) { const tx = Math.round(tc.cx + Math.cos(a / 24 * 6.283) * r), ty = Math.round(tc.cy + Math.sin(a / 24 * 6.283) * r);
            if (canPlace(tx, ty, 2)) { const c0 = popCap[0]; mkBuilding(0, 'house', tx, ty, true); popCap[0] = c0 + 5; return } } })()""" % TC)
        step(vt * 8)
        check(vills() - v2 == 5, "after a House (+5 room) it resumes by itself and fills it (%d more)" % (vills() - v2))

        # ---------------------------------------------------------------- b3. food: stops without, dims the badge, resumes when food arrives
        ev("popCap[0] = 200; " + TC + ".queue.length = 0; res[0].f = %d; 0" % (cost + 10))
        v3 = vills(); step(vt * 5)
        check(vills() - v3 == 1 and ev("res[0].f") == 10, "food for one villager: one comes, then it waits (%d came, food %d)" % (vills() - v3, ev("res[0].f")))
        step(1)
        check(ev("document.querySelector('#panel .abtn[data-a=\"vill\"] .rpt').classList.contains('wait')"), "the badge dims: 'waiting for food'")
        p.screenshot(path=str(out / "repeat_desktop_wait.png"))
        n_nf = len([x for x in ev("window.__toasts") if "resources" in x[1].lower()])
        step(30); check(vills() - v3 == 1, "and nothing is queued while the food is short")
        ev("res[0].f += 500; 0"); v4 = vills(); step(vt * 3)
        check(vills() - v4 >= 2 and not ev("document.querySelector('#panel .abtn[data-a=\"vill\"] .rpt').classList.contains('wait')"), "food arrives: it resumes at once and the badge brightens (%d more)" % (vills() - v4))

        # ---------------------------------------------------------------- c. a manual cancel turns Repeat off; two Town Centers toggled together
        ev(TC + ".queue.length = 0; res[0].f = 5000; 0"); step(1)
        qn = ev(TC + ".queue.length"); f1 = ev("res[0].f")
        check(qn >= 1, "the repeating TC has units queued (%d)" % qn)
        p.locator("#panel .pq").click()
        check(ev(TC + ".queue.length") == qn - 1 and ev("res[0].f") == f1 + cost, "tapping the queue strip cancels the last queued villager and refunds it")
        check(ev(TC + ".rep") is None, "and that turns Repeat off for that button")
        check(not ev("document.querySelector('#panel .abtn[data-a=\"vill\"] .rpt').classList.contains('on')"), "the badge shows OFF")
        before = ev(TC + ".queue.length"); step(vt * 4)
        check(ev(TC + ".queue.length") <= before, "the TC does not queue again by itself after the cancel")
        ev(TC + ".queue.length = 0; 0")
        ev("""(() => { const tc = %s; for (let r = 7; r < 20; r++) for (let a = 0; a < 24; a++) { const tx = Math.round(tc.cx + Math.cos(a / 24 * 6.283) * r - 1.5), ty = Math.round(tc.cy + Math.sin(a / 24 * 6.283) * r - 1.5);
            if (canPlace(tx, ty, 3)) { mkBuilding(0, 'tc', tx, ty, true); recalcPop(); popCap[0] = 200; return } } })()""" % TC)
        check(ev("buildings.filter(b => b.team === 0 && b.type === 'tc' && !b.dead).length") == 2, "a second Town Center stands")
        sel("buildings.filter(b => b.team === 0 && b.type === 'tc' && !b.dead)")
        p.locator('#panel .abtn[data-a="vill"] .rpt').click()
        check(ev("buildings.filter(b => b.team === 0 && b.type === 'tc' && b.rep && b.rep.vill).length") == 2, "two Town Centers selected: one tap turns Repeat ON for both")
        v5 = vills(); step(vt * 4.2)
        per = ev("buildings.filter(b => b.team === 0 && b.type === 'tc').map(b => b.queue.length + (b.rep ? 100 : 0))")
        check(vills() - v5 >= 6, "both keep producing (%d villagers in %.0f s from two TCs)" % (vills() - v5, vt * 4.2))
        p.locator('#panel .abtn[data-a="vill"] .rpt').click()
        check(ev("buildings.filter(b => b.team === 0 && b.type === 'tc' && b.rep).length") == 0, "one more tap turns both OFF")

        # ---------------------------------------------------------------- d. generic: a Barracks repeats Men-at-arms
        bid = ev("""(() => { const tc = %s; for (let r = 5; r < 24; r++) for (let a = 0; a < 32; a++) { const tx = Math.round(tc.cx + Math.cos(a / 32 * 6.283) * r - 1.5), ty = Math.round(tc.cy + Math.sin(a / 32 * 6.283) * r - 1.5);
            if (canPlace(tx, ty, 3)) { const b = mkBuilding(0, 'barracks', tx, ty, true); recalcPop(); popCap[0] = 200; return b.id } } return null })()""" % TC)
        sel("[buildings.find(b => b.id === %d)]" % bid)
        bts = ev("[...document.querySelectorAll('#panel .abtn .rpt')].map(e => e.dataset.k)")
        check("swords" in bts and "archer" in bts, "every Barracks unit button has the badge (%s)" % bts)
        p.locator('#panel .abtn[data-a="swords"] .rpt').click()
        b0 = ev("units.filter(u => u.team === 0 && u.type === 'swords' && !u.dead).length"); step(ev("DEFS.swords.t") * 7)
        b1 = ev("units.filter(u => u.team === 0 && u.type === 'swords' && !u.dead).length")
        check(b1 - b0 >= 4, "the Barracks keeps training Men-at-arms by itself (%d)" % (b1 - b0))
        check(ev("(() => { const b = buildings.find(x => x.id === %d); return !!(b.rep && b.rep.swords && !b.rep.archer) })()" % bid), "per unit type: only Men-at-arms repeat, not archers")
        ev("buildings.find(b => b.id === %d).rep = undefined; 0" % bid)

        # ---------------------------------------------------------------- e. SaveV1
        ev("for (const b of buildings) delete b.rep; 0")
        old = json.dumps(json.loads(ev("JSON.stringify(PE_SAVE.serialize())")))   # exactly what a build without the feature writes: no 'rep' anywhere (checksum intact)
        check('"rep"' not in old, "a snapshot taken with Repeat off has no 'rep' field at all (what an old save looks like)")
        ev("(() => { const t = %s; t.rep = { vill: 1 }; t.queue.length = 0 })()" % TC)
        snap = ev("JSON.stringify(PE_SAVE.serialize())")
        sj = json.loads(snap)
        check(any(b.get("rep") == {"vill": 1} for b in sj["buildings"]), "SaveV1 carries the flag in the building record")
        p2 = open_game(ctx, "spa", "fra", errors, "#menu"); run(p2, SETUP, ["spa", "fra", 2])
        r1 = run(p2, "(s => { const r = PE_SAVE.hydrate(JSON.parse(s)); return [r.ok, buildings.filter(b => b.rep).length, buildings.filter(b => b.team === 0 && b.type === 'tc').length] })", snap)
        check(r1[0] and r1[1] >= 1, "a save with Repeat ON loads with Repeat ON (%s)" % r1)
        r2 = run(p2, "(s => { const r = PE_SAVE.hydrate(JSON.parse(s)); return [r.ok, buildings.filter(b => b.rep).length, buildings.filter(b => b.team === 0 && b.type === 'tc').length] })", old)
        check(r2[0] and r2[1] == 0, "an old save (no flag) loads with Repeat OFF (%s)" % r2)
        run(p2, "paused = true; 0"); st = run(p2, "(() => { for (let i = 0; i < 60; i++) { time += 1 / 30; update(1 / 30) } return buildings.filter(b => b.queue.length).length })()")
        check(run(p2, "buildings.filter(b => b.rep).length") == 0, "and the loaded old save keeps running without queueing by itself")
        p2.close()
        p.close()

        # ---------------------------------------------------------------- phone landscape look
        pctx = br.new_context(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
        pp = open_game(pctx, "spa", "fra", errors, "#menu"); run(pp, SETUP, ["spa", "fra", 2]); run(pp, FREEZE)
        run(pp, "res[0].f = 5000; popCap[0] = 200; 0")
        run(pp, "(() => { selection = [" + TC + "]; refreshPanel(true) })()"); pp.wait_for_timeout(300)
        pp.screenshot(path=str(out / "repeat_phone_off.png"))
        box = run(pp, "(() => { const r = document.querySelector('#panel .abtn[data-a=\"vill\"] .rpt').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2] })()")
        pp.touchscreen.tap(box[0], box[1]); pp.wait_for_timeout(200)
        check(run(pp, TC + ".rep && " + TC + ".rep.vill") == 1, "phone: a finger tap on the badge turns it ON")
        pp.screenshot(path=str(out / "repeat_phone_on.png"))
        run(pp, "res[0].f = 0; " + TC + ".queue.length = 0; 0"); run(pp, STEP, 3); pp.wait_for_timeout(200)
        pp.screenshot(path=str(out / "repeat_phone_wait.png"))
        pp.close(); pctx.close()

        # ---------------------------------------------------------------- open world: off-screen catch-up, dormant export, save + reload
        wctx = br.new_context(viewport={"width": 844, "height": 390}); w = wctx.new_page()
        w.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        w.add_init_script(INIT)
        wev = lambda js, arg=None: w.evaluate(js, arg) if arg is not None else w.evaluate(js)

        def enter_world():
            w.wait_for_timeout(1200); w.click("#mmWorld")
            w.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = wev("PE_ROAM.err"); w.wait_for_timeout(1500); return err
        w.goto(WURL + "#world"); err = enter_world()
        check(err is None, "the open world starts (%s)" % (err or "ok"))
        if not err:
            wev("PE_ROAM.save = () => ({ ok: false }); localStorage.removeItem('pe_roam_v1'); localStorage.removeItem('pe_save_v1:roam'); 0")
            w.reload(); enter_world()
            setup = wev("""() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); tc.rep = { vill: 1 }; tc.queue.length = 0; res[0].f = 600; PE_HOME.K.capGameS = 1e9;
                const S = PE_WINDOW.state(), us = units.filter(u => u.team === 0 && u.type === 'vill'); selection = [us[0]]; PE_ROAM.teleport(S.ox + 28 + 130, S.oy + 28); PE_ROAM.ff(10);
                return { vt: DEFS.vill.t, cost: DEFS.vill.cost.f, f: res[0].f, cap: popCap[0], pop: popOf(0), inWin: buildings.some(b => b.id === tc.id) } }""")
            check(not setup["inWin"], "the Town Center is off-screen now")
            exported = wev("(() => { const o = PE_WINDOW.exportDormant(true); return o.chunks.flatMap(c => c.buildings).filter(b => b.type === 'tc').map(b => b.rep || null) })()")
            check(exported and exported[0] == {"vill": 1}, "the dormant record keeps the Repeat flag (%s)" % json.dumps(exported))
            rep = wev("PE_HOME.catchUp(150)")
            exp = min(int(150 // setup["vt"]), setup["f"] // setup["cost"], setup["cap"] - setup["pop"])
            check(rep is not None and rep["trained"] == exp and exp >= 2, "150 s away: the repeating TC trained %s villagers (expected %d = min(time %d, food %d, pop room %d))" % (rep and rep["trained"], exp, 150 // setup["vt"], setup["f"] // setup["cost"], setup["cap"] - setup["pop"]))
            fl = wev("res[0].f"); q = wev("(() => { let n = 0; PE_WINDOW.state().dormant.forEach(r => r.buildings.forEach(b => { if (b.type === 'tc') n += b.queue.length })); return n })()")
            check(fl == setup["f"] - setup["cost"] * (exp + q) and fl >= 0, "food paid per unit, never negative (%d left, %d queued)" % (fl, q))
            wev("res[0].f = 0; PE_WINDOW.state().dormant.forEach(r => r.t !== undefined && (r.t = 0)); time = 400; 0")
            r2 = wev("PE_HOME.catchUp(400)")
            check(r2 is None or r2["trained"] == 0, "with no food the second catch-up trains nothing (%s)" % (r2 and r2["trained"]))
            wev("PE_ROAM.autosave && 0; autosaveNow()")
            w.reload(); enter_world()
            persisted = wev("(() => { const S = PE_WINDOW.state(); const out = []; S.dormant.forEach(r => r.buildings.forEach(b => { if (b.type === 'tc') out.push(b.rep || null) })); buildings.forEach(b => { if (b.type === 'tc') out.push(b.rep || null) }); return out })()")
            check(any(x == {"vill": 1} for x in persisted), "after a save and reload the Town Center still repeats (%s)" % json.dumps(persisted))
        w.close(); wctx.close()
        br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
