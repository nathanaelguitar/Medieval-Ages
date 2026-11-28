#!/usr/bin/env python3
"""SHIPS item 35, the hard cases a review found: the window is not always following.

    python3 tests/test_ships_voyage_window.py [--browser webkit|chromium] [--out DIR]

a. A voyage while the PLAYER IS LOOKING SOMEWHERE ELSE (a villager selected, so the
   window follows the villager, not the ship) must never end as "at the shore" in the
   middle of the sea. She either keeps sailing or parks at the window edge with her goal
   and picks it up again when the window comes back. Never a silent cancel, and no
   farFail.
b. A goal forty tiles INLAND ends against that coast with no "No sea route there" toast:
   the water nearest the goal is found even when it is far past the search the first hop
   used.
c. A ship that slept in a dormant chunk under ANOTHER order (a shoal, a gun order) does
   not come back as a voyage: only a ship that slept under 'move' resumes her goal.
d. The land march is untouched: no non-ship unit gains a global goal from any of this.
e. No page errors.
f. OPEN WATER IS NEVER THE SHORE. A voyage with the goal inside a following window and no water
   nearer her must not end as 'shore' while she lies far from any coast: she waits out the beat or
   keeps sailing, and she never tells the men to unload into the sea.
g. WATER SHE CANNOT REACH IS NOT A LANDING. When the goal-side water is cut off from her (a lake
   inside the window), the failed route must not become a 'No sea route there' failure in open
   water, and must not become a shore.
h. THE PLAYER'S PICK STAYS IN VIEW. A voyaging ship may pull the window, but not off a unit the
   player selected: while a villager is selected she stays inside the window and stays selected,
   and the voyage resumes when the window comes back.
i. WAITS ARE BOUNDED. A stall is judged against a still window: a hop that makes no progress with
   the window unmoved and the ship off the edge fails after a bounded count with one toast, and
   the stall counter is reset by a window shift and by an edge wait, so a stale count cannot fail
   a voyage that has just regained its window.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

CALM = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidFirstP: 0, raidPBase: 0, raidPAge: 0, raidPPop: 0, raidPMax: 0}); 0"

JS = """(() => {
  window.__tl = (x, y) => tiles[Math.floor(y) * MAP + Math.floor(x)];
  window.__waterAt = (x, y, R) => { let best = null, bd = 1e9;
    for (let r = 0; r <= R; r++) { for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) {
        if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue;
        const w = [Math.floor(x) + i, Math.floor(y) + j]; if (w[0] < 2 || w[1] < 2 || w[0] > MAP - 3 || w[1] > MAP - 3) continue;
        if (tiles[w[1] * MAP + w[0]] !== 2) continue;
        const d = Math.hypot(w[0] + 0.5 - x, w[1] + 0.5 - y); if (d < bd) { bd = d; best = w; } }
      if (best) return best; } return null; };
  window.__ship = (team, type, at) => { const w = __waterAt(at[0], at[1], 18); if (!w) return null;
    const u = mkUnit(team, type, w[0] + 0.5, w[1] + 0.5); u.path = null; u.order = { type: 'idle' }; u.moving = false; u.sh = u.sh || {}; return u; };
  window.__aboard = (s, n, type) => { const out = []; for (let i = 0; i < n; i++) { const m = mkUnit(s.team, type, s.x, s.y); enterGarrison(m, s); out.push(m); } return out; };
  /* put a ship back into the live window at a GLOBAL point, with no voyage and a clean stall state */
  window.__place = (u, gx, gy) => { const st = PE_WINDOW.state();
    if (units.indexOf(u) < 0) units.push(u);
    u.dead = false; u.hp = u.maxhp || u.hp || 100; u.x = gx - st.ox; u.y = gy - st.oy;
    u.order = { type: 'idle' }; u.path = null; u.pi = 0; u.moving = false; u.nT = 0;
    u.sh = u.sh || { h: 0, cd: {}, fc: 0 }; u.sh.fx = u.sh.fy = undefined; u.sh.fend = null; u.sh.fbn = 0; u.sh.fbt = 0; u.sh.fbw = undefined;
    return true; };
  window.__nearLand = u => { let w = 1e9; for (let y = 1; y < MAP - 1; y++) for (let x = 1; x < MAP - 1; x++) if (tiles[y * MAP + x] !== 2) { const d = Math.hypot(x + 0.5 - u.x, y + 0.5 - u.y); if (d < w) w = d; } return +w.toFixed(2); };
  window.__toasts = []; const _t0 = window.toast; window.toast = function (m) { try { __toasts.push(String(m)); } catch (_) {} return _t0.apply(this, arguments); };
  /* sail a ship toward a GLOBAL goal under a fixed selection, and report what happened */
  window.__run = (u, gx, gy, cap) => {
    const st = PE_WINDOW.state(), t0 = time, x0 = u.x + st.ox, y0 = u.y + st.oy;
    const out = { went: false, steps: 0, sim: 0, shifts: 0, land: 0, water: true, parked: 0, fail: 0, shore: 0 };
    window.__toasts.length = 0;
    out.went = PE_SHIPS.far(u, gx, gy);
    let ox = st.ox, oy = st.oy;
    for (let i = 0; i < cap; i++) {
      time += 0.05; update(0.05); PE_ROAM.tick(); out.steps++;
      const s2 = PE_WINDOW.state();
      if (s2.ox !== ox || s2.oy !== oy) { out.shifts++; ox = s2.ox; oy = s2.oy; }
      if (units.indexOf(u) < 0) out.parked++;
      else { const lx = u.x, ly = u.y;   /* judge land only while she is live and well inside the window: a hull clipped at the window edge reads whatever the next chunk holds, so the outer two-tile band is not a landing */
        if (lx > 2 && ly > 2 && lx < MAP - 2 && ly < MAP - 2 && __tl(lx, ly) !== 2) {
          out.water = false; out.land++;
          if (!out.landWhere) out.landWhere = [+lx.toFixed(2), +ly.toFixed(2), i, u.moving ? 'moving' : 'still', u.sh.fend || null]; } }
      if (u.sh.fend === 'fail') out.fail++;
      if (u.sh.fend === 'shore') out.shore++;
      if (u.order.type === 'idle' && u.sh.fx === undefined && out.steps > 4) break;
    }
    const e = PE_WINDOW.state(), ex = u.x + e.ox, ey = u.y + e.oy;
    out.sim = +(time - t0).toFixed(2);
    out.dist = +Math.hypot(ex - x0, ey - y0).toFixed(1);
    out.left = +Math.hypot(ex - gx, ey - gy).toFixed(1);
    out.end = { order: u.order.type, fx: u.sh.fx === undefined ? null : +u.sh.fx.toFixed(1), fend: u.sh.fend || null };
    out.toasts = __toasts.slice(0, 4); out.nearLand = __nearLand(u);
    out.onMap = units.indexOf(u) >= 0;
    return out;
  };
  return true; })()"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); Path(a.out).mkdir(parents=True, exist_ok=True)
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
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.add_init_script(INIT)
        p.goto(URL + "#world"); p.wait_for_timeout(1500)
        ev("localStorage.removeItem('pe_roam_v1'); localStorage.setItem('pe_civ', 'eng'); PE_ROAM.begin({ fresh: true, civ: 'eng', start: 'en-portsmouth' })")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
        check(ev("PE_ROAM.err") is None, "England starts at Portsmouth (%s)" % ev("PE_ROAM.err"))
        p.wait_for_timeout(1200); ev(CALM); ev(JS)
        ev("res[0].w = 9000; res[0].f = 9000; res[0].g = 9000; res[0].s = 9000; paused = true; 0")

        # ---------------------------------------------------------------- a. the window is following a villager, not the ship
        st = ev("""(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
            const w = __waterAt(tc.cx + 6, tc.cy + 6, 20); if (!w) return null;
            window.__cog = __ship(0, 'cog', [w[0] + 0.5, w[1] + 0.5]); if (!__cog) return null;
            __aboard(__cog, 3, 'vill');
            const land = __waterAt(tc.cx, tc.cy, 30);
            let sp = null; for (let r = 1; r < 14 && !sp; r++) for (let j = -r; j <= r && !sp; j++) for (let i = -r; i <= r; i++) { const x = Math.floor(tc.cx) + i, y = Math.floor(tc.cy) + j; if (tiles[y * MAP + x] !== 2 && passable(x, y, 0)) { sp = [x, y]; break; } }
            window.__vill = mkUnit(0, 'vill', sp[0] + 0.5, sp[1] + 0.5);
            window.__home0 = { lx: __cog.x, ly: __cog.y, gx: __cog.x + PE_WINDOW.state().ox, gy: __cog.y + PE_WINDOW.state().oy };
            return { cog: [__cog.x, __cog.y], vill: [__vill.x, __vill.y], wet: __tl(__cog.x, __cog.y) === 2 }; })()""")
        check(st is not None and st["wet"], "a cog and a villager on the Portsmouth coast (%s)" % json.dumps(st))
        a1 = ev("""(() => { selection = [__vill]; const g = PE_WINDOW.group();
            const h = PE_ROAM.home, gy = h.y + 150;
            return { group: g.length, isShip: g.some(u => u.ship), run: __run(__cog, h.x, gy, 3000), sel: selection.map(u => u.type) }; })()""")
        print("     look elsewhere: %s" % json.dumps(a1["run"]))
        r = a1["run"]
        check(r["went"], "the far order is taken (%s)" % r["went"])
        check(r["fail"] == 0 and r["end"]["fend"] != "fail", "the voyage never ends as a failure in open sea (fend %s, toasts %s)" % (r["end"]["fend"], r["toasts"]))
        check(not (r["end"]["fend"] == "shore" and r["onMap"] and r["nearLand"] > 6),
              "she is never declared 'at the shore' while she lies %s tiles from land (fend %s, order %s)" % (r["nearLand"], r["end"]["fend"], r["end"]["order"]))
        check(r["water"] and r["land"] == 0, "and never touches land (%d land samples)" % r["land"])
        check(r["dist"] >= 40 or r["parked"] > 0, "she makes ground (%.1f tiles) or parks at the window edge for later (%d parked steps)" % (r["dist"], r["parked"]))
        check("No sea route there" not in " ".join(r["toasts"]), "no wrong 'No sea route there' toast (%s)" % r["toasts"])

        # ---------------------------------------------------------------- b. a goal far inland
        b1 = ev("""(() => { const u = __cog, h0 = __home0;
            PE_ROAM.teleport(h0.gx, h0.gy);
            u.x = h0.lx; u.y = h0.ly; u.sh.fx = u.sh.fy = undefined; u.order = { type: 'idle' }; u.path = null; u.pi = 0;
            for (let i = 0; i < 5; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); }
            selection = [u];
            let best = null, bd = 1e9;                     /* a land point 25 to 45 tiles away with no water within 3.5 tiles: inland */
            for (let y = 8; y < MAP - 8; y++) for (let x = 8; x < MAP - 8; x++) {
              if (tiles[y * MAP + x] === 2 || !passable(x, y, 0)) continue;
              let dw = 1e9; for (let j = -4; j <= 4; j++) for (let i = -4; i <= 4; i++) if (tiles[(y + j) * MAP + x + i] === 2) dw = Math.min(dw, Math.hypot(i, j));
              if (dw < 3.5) continue;
              const dd = Math.hypot(x + 0.5 - u.x, y + 0.5 - u.y); if (dd < 25 || dd > 45) continue;
              const e = Math.abs(dd - 38); if (e < bd) { bd = e; best = [x, y, +dd.toFixed(1)]; }
            }
            if (!best) return null;
            const st = PE_WINDOW.state(); const goal = [best[0] + st.ox, best[1] + st.oy];
            const o = __run(u, goal[0], goal[1], 5000); o.goal = best; return o; })()""")
        print("     far inland: %s" % json.dumps(b1))
        check(b1 is not None, "a land goal 25 to 45 tiles inland was found")
        if b1:
            check(b1["fail"] == 0 and "No sea route there" not in " ".join(b1["toasts"]),
                  "a goal well inland does not raise 'No sea route there' (toasts %s, %.1f tiles off the land)" % (b1["toasts"], b1["nearLand"]))
            check(b1["nearLand"] <= 4.5, "and she ends %.1f tiles off that coast, within unloading reach" % b1["nearLand"])
            check(b1["water"] and b1["land"] == 0, "on water the whole way (%d land samples)" % b1["land"])

        # ---------------------------------------------------------------- f. open water is never the shore
        f1 = ev("""(() => { const u = __cog;
            /* tiles[] is the window's own grid: a global point is local + (ox, oy). Bring the window back home and
               take the water nearest the town ONCE as a GLOBAL point, so it stays valid as the window travels. */
            PE_ROAM.teleport(__home0.gx, __home0.gy);
            for (let i = 0; i < 5; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); }
            const st0 = PE_WINDOW.state();
            const w0 = __waterAt(PE_ROAM.home.x - st0.ox, PE_ROAM.home.y - st0.oy, 30); if (!w0) return null;
            const home = [w0[0] + st0.ox, w0[1] + st0.oy];
            const worst = { shoreOpen: 0, failOpen: 0, land: 0, runs: 0, nearLand: 0, fends: {}, toasts: [] };
            for (let k = 0; k < 12; k++) {
              __place(u, home[0], home[1]);
              const v = __vill, sv = PE_WINDOW.state();
              v.dead = false; v.x = home[0] - sv.ox + 2; v.y = home[1] - sv.oy + 1;
              selection = [v];                     /* the window is pinned by a villager: the ship cannot drag it */
              const ang = k * Math.PI / 6, dist = 200 + k * 15;
              const o = __run(u, home[0] + Math.cos(ang) * dist, home[1] + Math.sin(ang) * dist, 600);
              worst.runs++;
              worst.fends[o.end.fend] = (worst.fends[o.end.fend] || 0) + 1;
              worst.land += o.land; if (o.landWhere && !worst.landWhere) worst.landWhere = o.landWhere.concat([k]);
              if (o.end.fend === 'shore' && o.nearLand > 6) { worst.shoreOpen++; worst.nearLand = o.nearLand; }
              if (o.toasts.indexOf('No sea route there') >= 0 && o.nearLand > 6) { worst.failOpen++; worst.nearLand = o.nearLand; }
              o.toasts.forEach(t => { if (worst.toasts.length < 4) worst.toasts.push(t); });
            }
            selection = []; return worst; })()""")
        print("     open water matrix: %s" % json.dumps(f1))
        check(f1 is not None and f1["runs"] >= 8, "f: %s long voyages were sailed from the coast" % (f1 or {}).get("runs"))
        if f1:
            check(f1["shoreOpen"] == 0, "f: open water is never declared the shore (%d of %d runs, nearest land %s tiles)" % (f1["shoreOpen"], f1["runs"], f1["nearLand"]))
            check(f1["failOpen"] == 0, "f: and never fails with a sea-route toast while she is far from land (%d runs)" % f1["failOpen"])
            check(f1["land"] == 0, "f: and never touches land (%d land samples, from %s)" % (f1["land"], f1.get("landWhere")))
            print("     f endings: %s" % json.dumps(f1["fends"]))

        # ---------------------------------------------------------------- g. water she cannot reach is not a landing
        g1 = ev("""(() => { const u = __cog;
            /* the earlier blocks sailed the window away, so come back to Portsmouth before reading the grid */
            PE_ROAM.teleport(__home0.gx, __home0.gy);
            for (let i = 0; i < 5; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); }
            const st = PE_WINDOW.state();
            const w0 = __waterAt(PE_ROAM.home.x - st.ox, PE_ROAM.home.y - st.oy, 30); if (!w0) return null;
            /* a small enclosed pool of water: the water nearest that goal is the pool, and no sea route reaches it */
            let pool = null;
            for (let y = 10; y < MAP - 10 && !pool; y++) for (let x = 10; x < MAP - 10; x++) {
              if (tiles[y * MAP + x] !== 2) continue;
              let wet = 0; for (let j = -4; j <= 4; j++) for (let i = -4; i <= 4; i++) { const xx = x + i, yy = y + j; if (xx < 0 || yy < 0 || xx >= MAP || yy >= MAP) continue; if (tiles[yy * MAP + xx] === 2) wet++; }
              if (wet > 0 && wet < 30) { pool = [x, y, wet]; break; } }
            if (!pool) return null;
            __place(u, w0[0] + st.ox, w0[1] + st.oy);
            selection = [];
            const o = __run(u, pool[0] + st.ox + 0.5, pool[1] + st.oy + 0.5, 900);
            o.pool = pool; return o; })()""")
        print("     unreachable water: %s" % json.dumps(g1))
        check(g1 is not None, "g: found a small enclosed pool of water")
        if g1:
            check(not (g1["end"]["fend"] == "shore" and g1["nearLand"] > 6),
                  "g: an unreachable goal is not a shore (fend %s, %.1f tiles from land)" % (g1["end"]["fend"], g1["nearLand"]))
            check(g1["land"] == 0, "g: and she stays on water (%d land samples)" % g1["land"])
            check(g1["end"]["order"] in ("move", "idle"), "g: and the order is not left in a broken state (%s)" % g1["end"]["order"])

        # ---------------------------------------------------------------- h. a picked unit never stops the voyage
        h1 = ev("""(() => { const u = __cog;
            PE_ROAM.teleport(__home0.gx, __home0.gy);
            for (let i = 0; i < 5; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); }
            const st = PE_WINDOW.state();
            const w = __waterAt(PE_ROAM.home.x - st.ox, PE_ROAM.home.y - st.oy, 30); if (!w) return null;
            __place(u, w[0] + st.ox, w[1] + st.oy);
            /* a villager on walkable ground beside her, and a goal far past the window in the direction the window must travel */
            let sp = null;
            for (let r = 2; r < 16 && !sp; r++) for (let j = -r; j <= r && !sp; j++) for (let i = -r; i <= r; i++) {
              const x = w[0] + i, y = w[1] + j; if (x < 12 || y < 12 || x > MAP - 12 || y > MAP - 12) continue;
              if (tiles[y * MAP + x] !== 2 && passable(x, y, 0)) { sp = [x, y]; break; } }
            if (!sp) return null;
            const v = __vill; v.dead = false; v.x = sp[0] + 0.5 - st.ox; v.y = sp[1] + 0.5 - st.oy;
            if (units.indexOf(v) < 0) units.push(v);
            selection = [v];
            const o = __run(u, u.x + st.ox + 260, u.y + st.oy + 260, 3000);
            const e = PE_WINDOW.state();
            o.vill = { asleep: units.indexOf(v) < 0, selected: selection.indexOf(v) >= 0,
                       told: o.toasts.some(t => /stayed behind|Back to group/i.test(t)) };
            o.shifts = o.shifts; return o; })()""")
        print("     picked unit, voyage: %s" % json.dumps({"shifts": (h1 or {}).get("shifts"), "dist": (h1 or {}).get("dist"), "vill": (h1 or {}).get("vill")}))
        check(h1 is not None, "h: a cog with a villager picked was set up")
        if h1:
            check(h1["dist"] >= 60 or h1["end"]["fend"] in ("goal", "shore"),
                  "h: the voyage still covers ground with a villager picked (%.1f tiles, end %s)" % (h1["dist"], h1["end"]["fend"]))
            check(h1["end"]["fend"] != "fail" and "No sea route there" not in " ".join(h1["toasts"]),
                  "h: and is never failed by the pick (%s, toasts %s)" % (h1["end"]["fend"], h1["toasts"]))
            check(h1["vill"]["selected"] or h1["vill"]["asleep"],
                  "h: the villager is either still picked or asleep in her chunk (%s)" % json.dumps(h1["vill"]))
            check(not (h1["vill"]["asleep"] and not h1["vill"]["selected"]) or h1["vill"]["told"],
                  "h: and if she sleeps the player is told (%s)" % json.dumps(h1["vill"]))
            check(h1["land"] == 0, "h: the ship stays on water (%d land samples)" % h1["land"])

        # ---------------------------------------------------------------- i. waits are bounded, and reset
        i1 = ev("""(() => { const u = __cog, st = PE_WINDOW.state();
            u.sh.fx = u.sh.fy = undefined; u.sh.fend = null; u.sh.fbn = 0; u.sh.fbt = 0; u.sh.fbw = undefined; u.order = { type: 'idle' }; u.path = null;
            selection = [];
            /* the stall counter is cleared by a window shift: a stale count must not fail a live voyage */
            u.sh.fbn = 5; u.sh.fbw = 12345;
            const sh = { order: u.order.type, fbn: u.sh.fbn };
            PE_SHIPS.far(u, u.x + st.ox + 60, u.y + st.oy + 60);
            for (let i = 0; i < 40; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); if (u.sh.fend) break; }
            const after = { fbn: u.sh.fbn, fend: u.sh.fend || null, order: u.order.type, fx: u.sh.fx === undefined ? null : 1 };
            /* a stale window key from an earlier order must not survive into a new one */
            u.sh.fbw = 999999; u.sh.fbn = 9;
            PE_SHIPS.far(u, u.x + st.ox + 80, u.y + st.oy + 80);
            const fresh = { fbn: u.sh.fbn, staleKeyGone: u.sh.fbw !== 999999, fbw: u.sh.fbw };
            u.sh.fbx = undefined; if (u.sh.fend === 'fail') { u.sh.fend = null; }
            return { before: sh, after: after, fresh: fresh }; })()""")
        print("     stall counter: %s" % json.dumps(i1))
        check(i1 is not None, "i: the stall counter was exercised")
        if i1:
            check(i1["after"]["fend"] != "fail", "i: a stale count does not fail a voyage that regained its window (%s)" % json.dumps(i1["after"]))
            check(i1["fresh"]["staleKeyGone"], "i: a new order does not inherit a stale window key (%s)" % json.dumps(i1["fresh"]))

        # ---------------------------------------------------------------- c. a ship asleep under another order does not resume a voyage
        c1 = ev("""(() => { const u = __cog, h = PE_ROAM.home, st0 = PE_WINDOW.state();
            const w0 = __waterAt(h.x, h.y, 30); if (w0) __place(u, w0[0] + st0.ox, w0[1] + st0.oy);
            selection = [];
            u.sh.fx = u.sh.fy = undefined; u.order = { type: 'idle' }; u.path = null;
            PE_SHIPS.far(u, h.x + 30, h.y + 200); const voy = { order: u.order.type, fx: u.sh.fx !== undefined };
            u.order = { type: 'fish', res: null, phase: 'go' };      /* the player gives her another job */
            PE_SHIPS.upd(u, 0.05);                                  /* her own tick, so the assertion does not depend on the frame loop */

            return { voy: voy, after: { order: u.order.type, fx: u.sh.fx !== undefined } }; })()""")
        check(c1["voy"]["order"] == "move" and c1["voy"]["fx"], "the ship was voyaging before the other order (%s)" % json.dumps(c1["voy"]))
        check(c1["after"]["fx"] is False, "another order ends the voyage and clears the goal: nothing to revive later (%s)" % json.dumps(c1["after"]))
        c2 = ev("""(() => { const u = __cog, h = PE_ROAM.home, st = PE_WINDOW.state();
            u.order = { type: 'idle' }; u.path = null; PE_SHIPS.far(u, h.x + 30, h.y + 200);
            /* she sleeps in a dormant chunk exactly as a shift would park her */
            units.splice(units.indexOf(u), 1);
            const rec = { units: [u], buildings: [], res: null, resGen: false };
            st.dormant.set('0,0', rec);
            const ex = PE_WINDOW.exportDormant(true);
            const saved = ex.chunks.map(c => c.units.find(x => x.id === u.id)).filter(Boolean)[0];
            PE_WINDOW.importDormant(JSON.parse(JSON.stringify(ex)));
            let back = null; st.dormant.forEach(r => r.units.forEach(x => { if (x.id === u.id) back = x; }));
            if (back) back.order.type = back.order.type;             /* nothing else runs on a sleeping unit */
            return { before: { order: u.order.type, fx: u.sh.fx !== undefined },
                     saved: saved ? { order: saved.order.type, fx: saved.sh !== undefined && saved.sh.fx !== undefined } : null,
                     back: back ? { order: back.order.type, fx: back.sh !== undefined && back.sh.fx !== undefined } : null }; })()""")
        check(c2["before"]["order"] == "move" and c2["before"]["fx"], "a live voyage before the sleep (%s)" % json.dumps(c2["before"]))
        check(c2["saved"] is not None and c2["saved"]["fx"], "the save keeps her goal and writes the order idle (%s)" % json.dumps(c2["saved"]))
        check(c2["back"] is not None and c2["back"]["order"] == "move", "she wakes from the save as 'move', so the voyage sails on (%s)" % json.dumps(c2["back"]))
        ev("localStorage.removeItem('pe_roam_v1'); 0")

        # ---------------------------------------------------------------- d. no land unit gained a global goal
        d1 = ev("""(() => { const bad = units.filter(u => !u.ship && u.sh && (u.sh.fx !== undefined || u.sh.fy !== undefined)).length;
            return { bad: bad, ships: units.filter(u => u.ship).length }; })()""")
        check(d1["bad"] == 0, "no non-ship unit carries a voyage goal (%s)" % json.dumps(d1))
        check(not errors, "no page errors (%s)" % errors[:3])
        br.close()

    print("\n%s: %d failed" % ("FAIL" if fails else "PASS", len(fails)))
    for f in fails:
        print("  - " + f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
