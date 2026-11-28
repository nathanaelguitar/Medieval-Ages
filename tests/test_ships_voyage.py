#!/usr/bin/env python3
"""SHIPS, item 35 (docs/UNFINISHED.md "Long voyages stay compressed"; ios/WebGame/ships.js PE_SHIPS.far, roam.js R.far)

    python3 tests/test_ships_voyage.py [--browser webkit|chromium] [--out DIR]

a. A Harbor is raised on the Portsmouth coast and a cog is trained beside it on water; four men walk to the shore and board (4/34 slots).
b. A LONG voyage ordered past the window (PE_ROAM.far, the way index.html setPath sends a tap on the far ghost ground / the Map's Send army): the ship sails by hops with the window following it, covers 150+ tiles of Channel in bounded simulated time (minutes of play, not a real-time passage), keeps its own pace (SHIPS.cog.spd, about the walk of the same length), every sampled position is water, and the voyage ends (the global goal is cleared, the order idles).
c. The same order to a far point on the far SHORE (land): the ship closes on it and stops in water beside the coast, never a land tile and never a livelock in 'move'.
d. Docking, boarding and unloading still hold at the far shore: the ship moored by the coast lets its men off on land ('Unload all': every man on a land tile, none in the water, the hold empty).
e. A save taken mid-voyage keeps the global goal and the ship sails on after the reload (sh is a saved field), measured in GLOBAL tiles.
g. The pace is bounded both ways (2.0 to 6.0 tiles/s, and the longest single path 60 tiles), so a hop can never be a teleport.
h. A goal twenty-five tiles INLAND ends against that coast, within unloading reach, instead of stopping nine tiles out at sea.
i. The two order paths a player uses: X.move inside the window (a tap on the rim stays an ordinary sail, no global goal) and past it (a long voyage).
j. With the window following at margin 8 (the demo and ?margin=8), the voyage still makes ground: the hop aim lands past the shift line.
f. No page errors.
Screenshots in --out: ships_voyage_harbor.png, ships_voyage_arrived.png, ships_voyage_unload.png.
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
  /* a long voyage ordered the way the game orders one (PE_ROAM.far, window coords past the window): step it and sample */
  window.__voyage = (u, gx, gy, cap, until) => {
    const st = PE_WINDOW.state(), t0 = time, x0 = u.x + st.ox, y0 = u.y + st.oy;
    const out = { went: false, t0: t0, steps: 0, sim: 0, shifts: 0, water: true, land: 0, dist: 0, x0: x0, y0: y0, gx: gx, gy: gy, hops: 0, hopmax: 0 };
    const fin = () => { const e = PE_WINDOW.state(); out.sim = +(time - t0).toFixed(2); const ex = u.x + e.ox, ey = u.y + e.oy;
      out.end = { x: u.x, y: u.y, gx: ex, gy: ey, order: u.order.type, fx: u.sh.fx === undefined ? null : u.sh.fx, fy: u.sh.fy === undefined ? null : u.sh.fy };
      out.dist = +Math.hypot(ex - x0, ey - y0).toFixed(1); out.left = +Math.hypot(ex - gx, ey - gy).toFixed(1);
      out.tps = out.sim > 0 ? +(out.dist / out.sim).toFixed(2) : 0; return out; };
    out.went = PE_ROAM.far(u, gx - st.ox, gy - st.oy);
    out.first = { order: u.order.type, path: u.path ? u.path.length : 0, wet: u.path ? u.path.every(p => tiles[Math.floor(p[1]) * MAP + Math.floor(p[0])] === 2) : null, fx: u.sh.fx === undefined ? null : u.sh.fx };
    if (!out.went) return fin();
    let ox = st.ox, oy = st.oy, last = -1;
    for (let i = 0; i < cap; i++) {
      time += 0.05; update(0.05); PE_ROAM.tick(); out.steps++;
      const s2 = PE_WINDOW.state();
      if (s2.ox !== ox || s2.oy !== oy) { out.shifts++; ox = s2.ox; oy = s2.oy; }
      if (window.__tl(u.x, u.y) !== 2) { out.water = false; out.land++; }
      if (u.order.type === 'move' && u.path && u.pi === 0) { if (last !== (u.path.length | 0)) { out.hops++; out.hopmax = Math.max(out.hopmax, u.path.length | 0); last = u.path.length | 0; } }
      if (u.order.type === 'idle' && u.sh.fx === undefined) break;   /* idle with no global goal left: the voyage is over (a retry beat is idle too) */
      if (until && time - t0 >= until) break;
    }
    return fin();
  };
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
            ev("window.addEventListener('error', e => 0); res[0].w = 9000; res[0].f = 9000; res[0].g = 9000; res[0].s = 9000; zoom = %f; paused = true; 0" % a.zoom)
            return err

        # ================================================================== a. a Harbor, a cog, four men aboard
        err = start()
        check(err is None and ev("PE_ROAM.civ") == "eng", "England starts at Portsmouth (%s)" % (err or "ok"))
        pad = ev("""(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'), c = [tc.cx, tc.cy]; let best = null, bd = 1e9;
            for (let ty = 0; ty < MAP - 3; ty++) for (let tx = 0; tx < MAP - 3; tx++) { const d = Math.hypot(tx + 1.5 - c[0], ty + 1.5 - c[1]); if (d < bd && canPlace(tx, ty, 3, 'dock')) { bd = d; best = [tx, ty]; } }
            return best; })()""")
        check(pad is not None, "a coastal Harbour pad exists at %s" % pad)
        ev("(i) => { selection = units.filter(u => u.team === 0 && u.type === 'vill').slice(0, 3); placing = null; startPlace('dock'); placing.ghost = [i[0] + 1.5, i[1] + 1.5]; tryPlace(i[0] + 1.5, i[1] + 1.5); 0 }", pad)
        check(ev("(() => { const b = buildings.find(b => b.type === 'dock'); if (!b) return false; completeB(b); return b.done && b.team === 0; })()"), "the Harbour is raised on the coast")
        ev("window.__dock = buildings.find(b => b.type === 'dock'); __look(__dock.cx, __dock.cy); 0"); p.wait_for_timeout(600); shot("ships_voyage_harbor.png")
        check(ev("(() => { window.__cog = PE_SHIPS.spawn(__dock, 'cog'); return !!__cog && __cog.ship && __tl(__cog.x, __cog.y) === 2; })()"), "a cog is launched on a water tile beside the Harbour")
        ev("window.__noshift = true; 0")
        ev("""(() => { const sp = PE_SHIPS.accessTile(__dock, __dock.cx, __dock.cy); window.__men = []; for (let i = 0; i < 4; i++) __men.push(mkUnit(0, 'vill', sp[0] + 0.2 * i, sp[1] + 0.2 * i)); selection = __men; PE_SHIPS.board(__men, __cog); 0 })()""")
        for _ in range(80):
            if ev("__men.every(u => u.garrisoned === __cog)"):
                break
            ev("__step(10, 0.05)")
        ab = ev("({ n: __cog.garrison.length, used: PE_SHIPS.used(__cog), dock: !!PE_SHIPS.dockOf(__cog) })")
        check(ab["n"] == 4 and ab["used"] == 4 and ab["dock"], "four men walk to the shore and board at the Harbour: 4/34 (%s)" % json.dumps(ab))

        # ================================================================== b. a long voyage, past the window
        sel = ev("(() => { selection = [__cog]; return PE_WINDOW.group().length; })()")
        check(sel == 1, "the cog is the group (the window follows it): %s" % sel)
        goal = ev("(() => { const h = PE_ROAM.home; return [h.x, h.y + 176]; })()")
        v = ev("window.__noshift = false; __voyage(__cog, %d, %d, 4000)" % (goal[0], goal[1]))
        print("     voyage: %s" % json.dumps(v))
        check(v["went"] and v["first"]["order"] == "move" and v["first"]["path"] > 0 and v["first"]["wet"], "a far order past the window sets a water route, not a land walk (%s)" % json.dumps(v["first"]))
        check(v["water"] and v["land"] == 0, "every sampled position of the whole voyage is a WATER tile (%d steps, %d on land)" % (v["steps"], v["land"]))
        check(v["shifts"] >= 3, "the window followed it: %d shifts during the voyage" % v["shifts"])
        check(v["dist"] >= 150, "it covered %.1f tiles of Channel (%d steps, %d hops)" % (v["dist"], v["steps"], v["hops"]))
        check(v["end"]["order"] == "idle", "the voyage ends: the order idles (%s)" % v["end"]["order"])
        check(v["end"]["fx"] is None and v["end"]["fy"] is None, "arrival clears the global goal (%s/%s)" % (v["end"]["fx"], v["end"]["fy"]))
        check(v["sim"] < 120, "it took %.1f s of play, not a real-time passage (%.2f tiles/s, a walk of that length is about 2.3 tiles/s)" % (v["sim"], v["tps"]))
        check(v["tps"] >= 2.0, "the ship keeps its own pace, about the march of the same length (%.2f tiles/s)" % v["tps"])
        check(v["tps"] <= 6.0, "and no faster than a fast ship: %.2f tiles/s, so no hop is a teleport" % v["tps"])
        check(v["hops"] >= 3 and 0 < v["hopmax"] <= 60, "the leg is sailed in hops, not one jump (%d hops, the longest a %d-tile path)" % (v["hops"], v["hopmax"]))
        ev("__look(__cog.x, __cog.y); 0"); p.wait_for_timeout(800); shot("ships_voyage_arrived.png")

        # ================================================================== c. a far goal on the far SHORE: sails up to the coast, stops in water
        shore = ev("(() => { const st = PE_WINDOW.state(); return [Math.round(__cog.x + st.ox), Math.round(__cog.y + st.oy) + 40]; })()")
        back = ev("(() => { const h = PE_ROAM.home; return [h.x - 10, h.y + 20]; })()")
        v2 = ev("window.__noshift = false; __voyage(__cog, %d, %d, 4000, 30)" % (back[0], back[1]))
        print("     back north: %s" % json.dumps(v2))
        check(v2["went"] and v2["dist"] >= 60 and v2["water"], "the same ship turns north and takes the long leg back out into the Channel (%.1f tiles in %.1f s, water only)" % (v2["dist"], v2["sim"]))
        check(v2["end"]["order"] == "move" and v2["end"]["fx"] is not None, "the voyage is still under way after 30 s (order %s, goal kept)" % v2["end"]["order"])
        v3 = ev("window.__noshift = false; __voyage(__cog, %d, %d, 4000)" % (shore[0], shore[1]))
        print("     far shore: %s" % json.dumps(v3))
        check(v3["went"] and v3["water"] and v3["land"] == 0, "ordered onto the far shore it crosses back on water only, never a land tile (%d steps, %d on land)" % (v3["steps"], v3["land"]))
        check(v3["end"]["order"] == "idle" and v3["end"]["fx"] is None, "it stops at the coast and idles, the goal cleared (no livelock in 'move'): %s" % json.dumps(v3["end"]))
        check(v3["sim"] < 120, "the return crossing took %.1f s of play (%.2f tiles/s)" % (v3["sim"], v3["tps"]))
        shut = ev("""(() => { let w = 1e9; const u = __cog; for (let y = 0; y < MAP; y++) for (let x = 0; x < MAP; x++) if (__tl(x, y) !== 2) { const d = Math.hypot(x + 0.5 - u.x, y + 0.5 - u.y); if (d < w) w = d; } return +w.toFixed(2); })()""")
        check(shut <= 3.5, "it lies %.1f tiles off the coast (the shore, within unloading reach)" % shut)
        # the sea's own closest approach to that goal: the water tile nearest it, wherever on the window
        near_goal = ev("""(g) => { const st = PE_WINDOW.state(); let w = 1e9;
            for (let y = 2; y < MAP - 2; y++) for (let x = 2; x < MAP - 2; x++) if (__tl(x, y) === 2) { const d = Math.hypot(x + 0.5 + st.ox - g[0], y + 0.5 + st.oy - g[1]); if (d < w) w = d; }
            return +w.toFixed(1); }""", shore)
        check(abs(v3["left"] - near_goal) <= 3.0, "it stopped at the sea's CLOSEST water to the goal it was given, not part-way out (%.1f tiles left, the nearest water %.1f)" % (v3["left"], near_goal))
        # a goal twenty-five tiles INLAND (past the coast, past the sea): she must still end against that coast, where the men can land
        inland = ev("""(() => { const u = __cog, st = PE_WINDOW.state(), gx = Math.round(u.x + st.ox), gy = Math.round(u.y + st.oy);
            let bx = 0, by = 0, bd = 1e9;
            for (let y = 3; y < MAP - 3; y++) for (let x = 3; x < MAP - 3; x++) { if (__tl(x, y) === 2) continue;
              if (__tl(x + 1, y) !== 2 && __tl(x - 1, y) !== 2 && __tl(x, y + 1) !== 2 && __tl(x, y - 1) !== 2) continue;
              const d = Math.hypot(x - gx, y - gy); if (d < bd) { bd = d; bx = x; by = y; } }
            return [bx, by + 25]; })()""")
        v4 = ev("window.__noshift = false; __voyage(__cog, %d, %d, 5000)" % (inland[0], inland[1]))
        print("     inland goal %s: %s" % (inland, json.dumps(v4)))
        shut2 = ev("""(() => { let w = 1e9; const u = __cog; for (let y = 0; y < MAP; y++) for (let x = 0; x < MAP; x++) if (__tl(x, y) !== 2) { const d = Math.hypot(x + 0.5 - u.x, y + 0.5 - u.y); if (d < w) w = d; } return +w.toFixed(2); })()""")
        check(v4["went"] and v4["water"] and v4["end"]["order"] == "idle" and v4["end"]["fx"] is None, "a goal 25 tiles INLAND is taken and ends in water, no livelock (%s)" % json.dumps(v4["end"]))
        check(shut2 <= 4.5, "with a goal 25 tiles inland she still ends %.1f tiles off the coast: the men can land there" % shut2)

        # ================================================================== d. unload at the far shore still holds
        before = ev("__cog.garrison.length")
        ev("PE_SHIPS.unload(__cog, true); 0")
        ul = ev("""(() => { const out = units.filter(u => u.garrisoned === __cog); return { left: __cog.garrison.length, used: PE_SHIPS.used(__cog), n: __men.filter(u => units.indexOf(u) >= 0).length,
            land: __men.filter(u => units.indexOf(u) >= 0 && __tl(u.x, u.y) !== 2).length, water: __men.filter(u => units.indexOf(u) >= 0 && __tl(u.x, u.y) === 2).length, onmap: __men.filter(u => units.indexOf(u) >= 0).length }; })()""")
        check(ul["left"] == 0 and ul["used"] == 0 and ul["water"] == 0 and ul["land"] == before, "'Unload all' at the far shore puts every man on land, none in the water (%s)" % json.dumps(ul))
        ev("__look(__cog.x, __cog.y); 0"); p.wait_for_timeout(600); shot("ships_voyage_unload.png")
        # the order paths the player's panel and the Map use: X.move inside the window and past it
        rim = ev("""(() => { const u = __cog; u.sh.fx = u.sh.fy = undefined; u.order = { type: 'idle' }; u.path = null;
            const y = Math.max(4, Math.min(MAP - 5, Math.round(u.y)));
            PE_SHIPS.move([u], 1, y, true);
            return { fx: u.sh.fx === undefined ? null : u.sh.fx, order: u.order.type }; })()""")
        check(rim["fx"] is None, "a tap ON the window rim is an ordinary sail, not a far voyage that stops silently (global goal %s)" % rim["fx"])
        far_m = ev("""(() => { const u = __cog; u.sh.fx = u.sh.fy = undefined; u.order = { type: 'idle' }; u.path = null;
            const n = PE_SHIPS.move([u], MAP + 30, Math.round(u.y), true);
            const o = { n: n, fx: u.sh.fx === undefined ? null : u.sh.fx, order: u.order.type };
            u.sh.fx = u.sh.fy = undefined; u.order = { type: 'idle' }; u.path = null; return o; })()""")
        check(far_m["n"] == 1 and far_m["fx"] is not None and far_m["order"] == "move", "a goal past the window through X.move (the panel and the Map) becomes a long voyage (%s)" % json.dumps(far_m))
        # a window that follows at margin 8 must still follow (the hop aim has to land past the shift line, MAP - margin)
        m8 = ev("""(() => { const u = __cog, st = PE_WINDOW.state(), m0 = st.margin; st.margin = 8;
            u.sh.fx = u.sh.fy = undefined; u.order = { type: 'idle' }; u.path = null;
            const t0 = time, x0 = u.x + st.ox, y0 = u.y + st.oy, gx = Math.round(x0) + 90, gy = Math.round(y0);
            PE_ROAM.far(u, gx, gy); let ox = st.ox, oy = st.oy, shifts = 0, land = 0, steps = 0;
            for (let i = 0; i < 1600; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); steps++; const s2 = PE_WINDOW.state();
              if (s2.ox !== ox || s2.oy !== oy) { shifts++; ox = s2.ox; oy = s2.oy; } if (__tl(u.x, u.y) !== 2) land++; }
            const o = { shifts: shifts, land: land, steps: steps, order: u.order.type, gx: u.sh.fx === undefined ? null : u.sh.fx };
            st.margin = m0; return o; })()""")
        check(m8["shifts"] >= 1 and m8["land"] == 0, "with the window following at margin 8 the voyage still makes ground (%d shifts, %d land)" % (m8["shifts"], m8["land"]))
        # a save taken mid-voyage round-trips and the voyage resumes (sh is a saved field: the global goal comes back and the hop is planned again)
        ev("(() => { const h = PE_ROAM.home, st = PE_WINDOW.state(); PE_SHIPS.far(__cog, h.x - 10, h.y + 20); __step(300, 0.05); 0 })()")
        mid = ev("({ fx: __cog.sh.fx, order: __cog.order.type })")
        sv = ev("""(() => { const s = PE_SAVE.serialize(); const r = PE_SAVE.hydrate(JSON.parse(JSON.stringify(s)), { paused: false, gate: false, audio: false }); paused = true;
            const u = units.find(e => e.ship && e.team === 0); if (!u) return { ok: r.ok, none: true }; window.__cog = u; selection = [u];
            const b0 = PE_WINDOW.state(), before = { fx: u.sh && u.sh.fx, gx: u.x + b0.ox, gy: u.y + b0.oy };
            for (let i = 0; i < 500; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); }
            const b1 = PE_WINDOW.state();
            return { ok: r.ok, fx: before.fx, moved: +Math.hypot(u.x + b1.ox - before.gx, u.y + b1.oy - before.gy).toFixed(2), order: u.order.type, wet: __tl(u.x, u.y) === 2 }; })()""")
        check(mid["order"] == "move" and mid["fx"] is not None and sv["ok"] and sv["fx"] is not None and sv["moved"] > 5 and sv["wet"], "a save taken mid-voyage keeps the goal and the ship sails on after the reload (%s, %s)" % (json.dumps(mid), json.dumps(sv)))
        check(not errors, "no page errors (%s)" % errors[:3])
        br.close()
    print("\n%s: %d failed" % ("FAIL" if fails else "PASS", len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
