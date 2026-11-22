#!/usr/bin/env python3
"""FREE FARMS in the roam world (ios/WebGame window.js spawnScenery + index.html claimFree), headless against file://.

    python3 tests/test_roam_free_farms.py [--browser webkit|chromium] [--out DIR]

The farm fields of a generated city are neutral scenery (team 1, flagged free, never a target) until a player's villager is ordered onto one (AoE rule):
a. an unclaimed field stays decoration: enemies never target it, soldiers ordered onto it just walk, a click selects nothing.
b. a villager's tap / right-click converts it on the spot into an ordinary team 0 farm (not scenery, 300 food, 'Field claimed'), he farms it, a second
   villager may too, selecting it shows the normal farm panel.
c. farming feeds the stock through a Mill at the engine rate.
d. a claimed farm that runs dry is gone like any farm and is not re-created as decoration.
e. a claimed field sleeps and wakes as a player building (exactly once, with its food, never scenery) and survives save + reload.
f. no page errors.
"""
import argparse, sys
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
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)

        p.goto(URL + "#world")
        p.wait_for_timeout(1200); p.click("#mmWorld")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
        err = ev("PE_ROAM.err"); p.wait_for_timeout(1500)
        check(err is None, "World card started the roam (%s)" % (err or "ok"))
        if err:
            return finish(br, errors, fails)

        # ---- a town or village with fields: stand beside one of them
        site = ev("""() => { const S = PE_WINDOW.state(); const c = (s) => PE_WINDOW.cityOf(S, s);
            const l = S.sites.filter(s => s.gx > 600 && s.gy > 400 && s.gx < 2200 && s.gy < 2200 && c(s).parts.filter(q => q.type === 'farm' && !q.enc).length >= 2).sort((x, y) => y.t - x.t);
            const s = l[0]; return s ? { idx: s.idx, name: s.name, gx: s.gx, gy: s.gy, n: c(s).parts.filter(q => q.type === 'farm').length } : null; }""")
        check(site is not None, "a settlement with fields exists (%s)" % (site and "%s, %d fields" % (site["name"], site["n"])))
        if not site:
            return finish(br, errors, fails)
        ev("([gx, gy]) => PE_ROAM.teleport(gx, gy + 3)", [site["gx"], site["gy"]]); p.wait_for_timeout(1800)

        setup = ev("""() => { const S = PE_WINDOW.state();
            const farms = buildings.filter(b => b.scenery && b.type === 'farm' && !b.enc);
            if (!farms.length) return { err: 'no farm scenery awake' };
            const open = (x, y) => x > 1 && y > 1 && x < MAP - 2 && y < MAP - 2 && passable(x, y, 0);
            const side = (f) => [[f.tx - 1, Math.floor(f.cy)], [f.tx + f.size, Math.floor(f.cy)], [Math.floor(f.cx), f.ty - 1], [Math.floor(f.cx), f.ty + f.size]].find(q => open(q[0], q[1])) || null;
            // a 2x2 free spot for a Mill within 6 tiles, and a free tile beside the field for the farmer
            let pick = null;
            for (const f of farms) { const sd = side(f); if (!sd) continue;
              for (let r = 2; r <= 7 && !pick; r++) for (let dx = -r; dx <= r && !pick; dx++) for (let dy = -r; dy <= r && !pick; dy++) {
                const x = Math.round(f.cx) + dx, y = Math.round(f.cy) + dy; if (Math.max(Math.abs(dx), Math.abs(dy)) !== r) continue;
                if ([0, 1].every(i => [0, 1].every(j => open(x + i, y + j))) && !farms.some(g => x + 2 > g.tx - 1 && x < g.tx + g.size + 1 && y + 2 > g.ty - 1 && y < g.ty + g.size + 1)) pick = { f, sd, x, y }; } }
            if (!pick) return { err: 'no room for a mill' };
            const f = pick.f; selection = []; window.__fk = f.fkey;
            const vs = units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead);
            const mill = mkBuilding(0, 'mill', pick.x, pick.y, true);
            vs.forEach((u, i) => { u.x = pick.sd[0] + 0.5; u.y = pick.sd[1] + 0.5; u.lx = u.x; u.ly = u.y; u.path = null; u.order = { type: 'idle' }; u.carry = 0; });
            const w = w2s(f.cx, f.cy); camX = w[0]; camY = w[1]; zoom = 1.0; clampCam(); followMute = 6;
            return { fx: f.cx, fy: f.cy, free: f.free, scen: f.scenery, team: f.team, amt: f.amt, amt0: f.amt0, fkey: f.fkey, hp: f.hp, nv: vs.length, millId: mill.id,
                     pop1: popCap[1], foe: buildings.filter(b => b.team === 1 && !b.scenery).length, over: over }; }""")
        if setup.get("err"):
            check(False, "setup: %s" % setup["err"]); return finish(br, errors, fails)
        check(setup["free"] and setup["scen"] and setup["team"] == 1 and setup["amt"] == 300, "a city field is a free farm: scenery, team 1, 300 food (%s)" % setup)
        ev("PE_ROAM.ff(3, 0.05)")

        # screen position of the field, found by inverting the iso projection around the camera
        scr = """() => { const f = buildings.find(b => b.fkey === window.__fk); const a = scr2w(0, 0), b = scr2w(100, 0), c = scr2w(0, 100);
            const m = [[(b[0] - a[0]) / 100, (c[0] - a[0]) / 100], [(b[1] - a[1]) / 100, (c[1] - a[1]) / 100]], dx = f.cx - a[0], dy = f.cy - a[1], det = m[0][0] * m[1][1] - m[0][1] * m[1][0];
            return [(dx * m[1][1] - dy * m[0][1]) / det, (m[0][0] * dy - m[1][0] * dx) / det]; }"""
        pos = ev(scr)
        tapcmd = lambda mode: ev("([x, y, m]) => { document.getElementById('toasts').innerHTML = ''; tap(x, y, m || undefined); }", [pos[0], pos[1], mode])
        F = "buildings.find(b => b.fkey === window.__fk)"
        V = "units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead)"

        # ---- a. an unclaimed field is decoration: never an attack target, soldiers just walk
        foe = ev("""() => { const f = %s; const e = mkUnit(1, 'swords', f.tx - 0.5, f.cy); units.push(e); e.order = { type: 'idle' }; return e.id; }""" % F)
        ev("units.forEach(u => { if (u.team === 0) { u.x += 12; u.y += 12; u.lx = u.x; u.ly = u.y; } })")
        ev("PE_ROAM.ff(200, 0.05)")
        o = ev("(id) => { const e = units.find(u => u.id === id); const f = %s; return { tg: !!(e && e.order && e.order.target === f), hp: f.hp, mx: f.maxhp, dead: f.dead, scen: f.scenery, team: f.team }; }" % F, foe)
        check(not o["tg"] and not o["dead"] and o["hp"] == o["mx"] and o["scen"] and o["team"] == 1, "an enemy soldier beside an unclaimed field never targets or damages it (%s)" % o)
        ev("(id) => { const e = units.find(u => u.id === id); if (e) { e.dead = true; e.hp = 0; } }", foe)
        ev("units.forEach(u => { if (u.team === 0 && !u.dead) { u.x = %s.tx - 3; u.y = %s.cy; u.lx = u.x; u.ly = u.y; u.path = null; } })" % (F, F))
        sold = ev("""() => { const f = %s; const s = mkUnit(0, 'swords', f.tx - 4, f.ty + 0.5); units.push(s); selection = [s]; return s.id; }""" % F)
        for mode in ("cmd", None):
            ev("(id) => { selection = [units.find(u => u.id === id)]; }", sold); tapcmd(mode)
            o = ev("(id) => { const s = units.find(u => u.id === id), f = %s; return { t: s.order.type, tg: s.order.target ? 1 : 0, scen: f.scenery, team: f.team }; }" % F, sold)
            check(o["t"] != "attack" and not o["tg"] and o["scen"] and o["team"] == 1, "a soldier ordered onto an unclaimed field (%s) walks, claims nothing, never attacks (%s)" % (mode or "tap", o))
        ev("(id) => { const s = units.find(u => u.id === id); s.dead = true; s.hp = 0; }", sold)
        ev("selection = []"); tapcmd("sel")
        check(ev("selection.length") == 0, "a click on an unclaimed field selects nothing (it is decoration)")

        # ---- b. a villager ordered onto it claims it
        ev("units.forEach(u => { if (u.team === 0 && !u.dead) { u.x = %s.tx - 1.5; u.y = %s.cy; u.lx = u.x; u.ly = u.y; u.path = null; u.order = { type: 'idle' }; } })" % (F, F))
        pre = ev("({ pop1: popCap[1], foe: buildings.filter(b => b.team === 1 && !b.scenery && !b.dead).length, mine: buildings.filter(b => b.team === 0 && !b.dead).length, over: over })")
        ev("selection = [%s[0]]" % V); tapcmd("cmd")
        o = ev("""(() => { const u = %s[0], f = %s; return { t: u.order.type, kind: u.order.kind, ct: u.order.ctype, res: u.order.res === f, team: f.team, scen: f.scenery, free: f.free, done: f.done, amt: f.amt, hp: f.hp, mx: f.maxhp, toast: document.getElementById('toasts').innerText,
            pop1: popCap[1], foe: buildings.filter(b => b.team === 1 && !b.scenery && !b.dead).length, mine: buildings.filter(b => b.team === 0 && !b.dead).length }; })()""" % (V, F))
        check(o["team"] == 0 and not o["scen"] and not o["free"] and o["done"] and o["amt"] == 300 and o["hp"] == o["mx"] and o["hp"] < 1e5, "right-click with a villager converts the field on the spot: team 0, not scenery, done, 300 food (%s)" % o)
        check(o["t"] == "gather" and o["kind"] == "farm" and o["ct"] == "f" and o["res"], "and he starts farming it (%s)" % o["t"])
        check("claimed" in o["toast"].lower(), "a short 'Field claimed' toast (%r)" % o["toast"])
        check(o["pop1"] == pre["pop1"] and o["foe"] == pre["foe"] and o["mine"] == pre["mine"] + 1 and not ev("over"), "it is now one more building of the player's; the enemy side and victory are untouched (%s)" % o)
        ev("selection = [%s[1]]" % V); tapcmd(None)
        o = ev("(() => { const u = %s[1]; return { t: u.order.type, res: u.order.res === %s }; })()" % (V, F))
        check(o["t"] == "gather" and o["res"], "a second villager can work the claimed farm like any own farm (%s)" % o)
        ev("selection = []"); tapcmd("sel")
        info = ev("({ sel: selection.length === 1 && selection[0].fkey === window.__fk, html: document.getElementById('panel').innerText })")
        check(info["sel"] and "food" in info["html"].lower() and "delete" in info["html"].lower(), "selecting it shows the normal farm panel with food left and Delete (%r)" % info["html"][:60])
        ev("selection = []")

        # ---- c. farming feeds the stock through the Mill at the engine rate
        f0 = ev("({ f: res[0].f, amt: %s.amt, t: time })" % F)
        ev("PE_ROAM.ff(600, 0.05)")
        f1 = ev("({ f: res[0].f, amt: %s.amt, t: time, carry: %s.reduce((n, u) => n + u.carry, 0) })" % (F, V))
        taken = f0["amt"] - f1["amt"]; gained = f1["f"] - f0["f"]
        print("DEBUG farming:", f0, f1)
        check(taken > 10 and abs(gained + f1["carry"] - taken) <= 3, "30 s of farming took %.1f from the field and the Mill paid %d (+%.1f carried)" % (taken, gained, f1["carry"]))
        check(gained > 0 and taken <= 1.1 * 2 * (f1["t"] - f0["t"]) * 1.05, "at no more than the engine rate (1.1/s per farmer, two farmers)")

        # ---- d. a claimed farm that runs out disappears like any farm and is not re-created as decoration
        ev("%s.amt = 3" % F); ev("PE_ROAM.ff(200, 0.05)")
        d = ev("(() => { const f = buildings.find(b => b.fkey === window.__fk && !b.dead); return { alive: !!f, any: buildings.filter(b => b.fkey === window.__fk).map(b => [b.dead, b.team, b.scenery]) }; })()")
        check(not d["alive"], "a claimed farm that runs dry is gone like any farm (%s)" % d["any"])
        ev("units.forEach(u => { if (u.team === 0) u.order = { type: 'idle' }; }); selection = []")

        # ---- e. a claimed field is an ordinary player building: sleeps, wakes, never decoration again; a dead one stays gone
        key = ev("window.__fk")
        two = ev("""() => { const o = buildings.filter(b => b.scenery && b.free && b.fkey !== window.__fk)[0]; if (!o) return null; claimFree(o); o.amt = 120; return { key: o.fkey }; }""")
        check(two is not None, "a second field to claim")
        away = ev("""(keys) => { const S = PE_WINDOW.state(), ox = S.ox, oy = S.oy; PE_WINDOW.shiftTo(Math.max(0, ox - 2 * S.CH), oy); window.__back = [ox, oy];
            return { gone: keys.every(k => !buildings.some(b => b.fkey === k)), dorm: [...S.dormant.values()].some(r => r.buildings.some(b => b.type === 'farm' && b.team === 0)) }; }""", [two["key"], key])
        check(away["gone"] and away["dorm"], "away: the claimed field sleeps as a player building in its chunk (%s)" % away)
        ev("time += 50")
        back = ev("""(keys) => { PE_WINDOW.shiftTo(window.__back[0], window.__back[1]);
            return keys.map(k => buildings.filter(b => b.fkey === k && !b.dead).map(b => ({ team: b.team, scen: b.scenery, amt: b.amt, free: b.free }))); }""", [two["key"], key])
        check(back[0] == [{"team": 0, "scen": False, "amt": 120, "free": False}], "the claimed field wakes as a team 0 farm with its food, exactly once (%s)" % back[0])
        check(back[1] == [], "the farm that ran dry is not re-created as decoration (%s)" % back[1])
        # save and reload while it sleeps
        ev("([gx, gy]) => PE_ROAM.teleport(gx + 120, gy + 10)", [site["gx"], site["gy"]]); ev("PE_ROAM.ff(40)")
        ev("autosaveNow()")
        p.reload(); p.wait_for_timeout(1200); p.click("#mmWorld")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000); p.wait_for_timeout(1500)
        check(ev("PE_ROAM.err") is None and ev("PE_ROAM.restored"), "re-entered the saved roam after a reload")
        ev("([gx, gy]) => PE_ROAM.teleport(gx, gy + 3)", [site["gx"], site["gy"]]); p.wait_for_timeout(1800)
        mine = ev("buildings.filter(b => b.type === 'farm' && !b.dead && !b.scenery && b.team === 0).length")
        sc = ev("PE_WINDOW.sceneryParts(PE_WINDOW.state()).filter(q => q.type === 'farm').length - buildings.filter(b => b.scenery && b.type === 'farm').length")
        check(mine == 1 and ev("buildings.filter(b => b.scenery && b.free && b.fkey === %s).length" % repr(two["key"])) == 0, "after the reload the claimed field is still a player farm and not decoration (player farms awake: %d, skipped parts: %d)" % (mine, sc))

        p.screenshot(path=str(out / "free_farm.png"))
        return finish(br, errors, fails)


def finish(br, errors, fails):
    br.close()
    if errors:
        print("PAGE ERRORS:", errors); fails.append("page errors")
    print("FAIL: %d" % len(fails) if fails else "ALL PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
