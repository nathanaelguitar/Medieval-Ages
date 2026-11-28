#!/usr/bin/env python3
"""Far orders from the big Map (owner's live bug: "If I set a far point on the map, my army
doesn't even go there"). A tap on the Map is delayed by the 280 ms double-tap window, and the
roam glue used to compare the marker's momentary position with the one it had when the Map
opened. A tap followed by a quick close was therefore dropped, and a tap whose marker had
moved a fraction of a cell sent the group a couple of tiles instead of to the destination.

This test taps far land (40+ tiles, well outside the 56 tile window), closes the Map at once
(A) and after the double-tap window (B), and checks the group's goal is the tapped ground and
that the group closes the distance. It also checks the water comment for a sea (C) and a lake
(D) crossing, and the ordinary walking line for dry ground (E).

    python3 tests/test_map_far_march.py [--browser webkit|chromium] [--out /tmp/agmove]

Headless WebKit against file://, like tests/test_map_controls.py and tests/test_roam_water.py.
"""
import argparse, json, math, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try:
    import sys as _s, pathlib as _p
    _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests'))
    import pw_common  # noqa: E402,F401  (blocks the production Worker hosts)
except Exception:
    print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

SKIP = ("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');"
        "localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;localStorage.setItem('pe_keys_seen2','1');")

# Find a walkable Map cell at least 40 tiles from the army whose straight line has the wanted
# water profile. 'dry' crosses no water at all, 'sea' crosses a wide run of sea (terrain <= 1),
# 'lake' crosses a wide run of lake (terrain 2, no river bit) and no sea. Returns map cell and
# screen point, or a view cell to centre on when nothing suitable is on screen.
FIND = """(mode) => {
  const OW = PE_OW, s = OW.state(), w = OW.world(), st = PE_WINDOW.state(), a = s.army;
  if (!a || !s.ready) return null;
  const F = st.F, drawn = OW.drawnIds();
  function vis(mx, my) {
    const sx = s.vw / 2 + (mx + 0.5 - s.cx) * s.sc, sy = s.vh / 2 + (my + 0.5 - s.cy) * s.sc;
    if (sx < 40 || sx > s.vw - 80 || sy < 100 || sy > s.vh - 70) return null;
    const el = document.elementFromPoint(sx, sy); if (!el || el.id !== 'owCv') return null;
    for (const id of drawn) { const q = OW.screenOf(id); if (q && Math.hypot(q[0] - sx, q[1] - sy) < 48) return null; }
    return [sx, sy];
  }
  function prof(mx2, my2) {
    const n = Math.max(2, Math.ceil(Math.hypot(mx2 - a.x, my2 - a.y) * 8));
    let sea = 0, lake = 0, water = 0, cs = 0, cl = 0, cw = 0;
    for (let i = 1; i <= n; i++) {
      const x = Math.floor(a.x + (mx2 - a.x) * i / n), y = Math.floor(a.y + (my2 - a.y) * i / n);
      if (x < 0 || y < 0 || x >= w.W || y >= w.H) return null;
      const k = y * w.W + x, t = w.terrain[k], riv = w.river && (w.river[k] & 1);
      if (t <= 1) cs++; else cs = 0;
      if (t === 2 && !riv) cl++; else cl = 0;
      if (t <= 2 || riv) cw++; else cw = 0;
      if (cs > sea) sea = cs; if (cl > lake) lake = cl; if (cw > water) water = cw;
    }
    return { sea: sea / 8, lake: lake / 8, water: water / 8 };
  }
  function ok(mx, my) {
    if (!w.isWalk(mx, my)) return false;
    if (Math.hypot(mx + 0.5 - a.x, my + 0.5 - a.y) * F < 40) return false;
    const pr = prof(mx + 0.5, my + 0.5); if (!pr) return false;
    if (mode === 'dry' && pr.water > 0) return false;
    if (mode === 'sea' && !(pr.sea >= 3 && pr.sea > pr.lake)) return false;
    if (mode === 'lake' && !(pr.lake >= 3 && pr.sea === 0 && pr.lake >= pr.water - 0.01)) return false;
    return true;
  }
  for (let r = 12; r <= 26; r++) for (let k = 0; k < 360; k += 5) {
    const an = k * Math.PI / 180, mx = Math.floor(a.x + Math.cos(an) * r), my = Math.floor(a.y + Math.sin(an) * r);
    if (!ok(mx, my)) continue; const v = vis(mx, my); if (!v) continue;
    return { mx: mx, my: my, sx: v[0], sy: v[1], dist: Math.hypot(mx + 0.5 - a.x, my + 0.5 - a.y) * F, view: null };
  }
  for (let r = 12; r <= 140; r += 2) for (let k = 0; k < 360; k += 3) {
    const an = k * Math.PI / 180, mx = Math.floor(a.x + Math.cos(an) * r), my = Math.floor(a.y + Math.sin(an) * r);
    if (!ok(mx, my)) continue;
    return { mx: mx, my: my, sx: null, sy: null, dist: Math.hypot(mx + 0.5 - a.x, my + 0.5 - a.y) * F, view: [mx + 0.5, my + 0.5] };
  }
  return null;
}"""

# A wide lake with dry land on both sides: the group is moved to the near shore so the order really
# is a far land tap across water with no sea on the line.
FIND_LAKE = """() => {
  const w = PE_OW.world();
  function prof(ax, ay, bx, by) {
    const n = Math.max(2, Math.ceil(Math.hypot(bx - ax, by - ay) * 8));
    let lake = 0, sea = 0, cl = 0, cs = 0;
    for (let i = 1; i <= n; i++) {
      const x = Math.floor(ax + (bx - ax) * i / n), y = Math.floor(ay + (by - ay) * i / n);
      if (x < 0 || y < 0 || x >= w.W || y >= w.H) return null;
      const k = y * w.W + x, t = w.terrain[k], riv = w.river && (w.river[k] & 1);
      if (t === 2 && !riv) cl++; else cl = 0;
      if (t <= 1) cs++; else cs = 0;
      if (cl > lake) lake = cl; if (cs > sea) sea = cs;
    }
    return { lake: lake / 8, sea: sea / 8 };
  }
  for (let i = 0; i < w.terrain.length; i++) {
    if (w.terrain[i] !== 2 || (w.river && (w.river[i] & 1))) continue;
    const lx = i % w.W, ly = (i - lx) / w.W;
    for (let k = 0; k < 16; k++) {
      const an = k * Math.PI / 8, ux = Math.cos(an), uy = Math.sin(an);
      let A = null, B = null;
      for (let r = 1; r <= 10; r++) {
        const x = Math.floor(lx + 0.5 - ux * r), y = Math.floor(ly + 0.5 - uy * r);
        if (x < 2 || y < 2 || x >= w.W - 2 || y >= w.H - 2) break;
        if (w.isWalk(x, y)) { A = [x + 0.5, y + 0.5]; break; }
      }
      if (!A) continue;
      for (let r = 2; r <= 30; r++) {
        const x = Math.floor(lx + 0.5 + ux * r), y = Math.floor(ly + 0.5 + uy * r);
        if (x < 2 || y < 2 || x >= w.W - 2 || y >= w.H - 2) break;
        if (w.isWalk(x, y) && Math.hypot(x + 0.5 - A[0], y + 0.5 - A[1]) * 4 >= 40) { B = [x + 0.5, y + 0.5]; break; }
      }
      if (!B) continue;
      const pr = prof(A[0], A[1], B[0], B[1]);
      if (!pr || pr.sea > 0 || pr.lake < 0.75) continue;
      return { A: A, B: B, lake: [lx, ly], pr: pr };
    }
  }
  return null;
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--out", default="/tmp/agmove")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(SKIP)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + "#world"); p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
        p.wait_for_timeout(1200)
        check(ev("PE_ROAM.ready"), "the roam world starts")

        def toasts():
            return ev("() => [...document.querySelectorAll('#toasts .toast')].map(d => d.textContent)")

        def clear_toasts():
            ev("() => { const b = document.getElementById('toasts'); b.textContent = ''; }")

        def group():
            return ev("() => PE_ROAM.info().group")

        def open_map():
            ev("PE_ROAM.openMap()")
            p.wait_for_function("PE_OW.isOpen() && PE_OW.state().ready", timeout=60000)
            p.wait_for_timeout(500)

        def close_and_snapshot():
            """close the Map in the same JS turn and report the toasts and the group at that instant"""
            return ev("""() => { const g0 = PE_ROAM.info().group; PE_OW.close();
              return { toasts: [...document.querySelectorAll('#toasts .toast')].map(d => d.textContent),
                       g0: g0, g1: PE_ROAM.info().group, goal: PE_ROAM.goal,
                       map: PE_OW.isOpen(), paused: paused, mapGoal: PE_OW.econ.armyGoal ? PE_OW.econ.armyGoal() : null }; }""")

        def target_global(spot):
            return ev("""(c) => { const st = PE_WINDOW.state();
              return { gx: Math.round((c.mx + 0.5 - st.c0x) * st.F - 0.5), gy: Math.round((c.my + 0.5 - st.c0y) * st.F - 0.5) }; }""", spot)

        def place_on_screen(spot):
            s = ev("() => PE_OW.state()")
            return [s["vw"] / 2 + (spot["mx"] + 0.5 - s["cx"]) * s["sc"],
                    s["vh"] / 2 + (spot["my"] + 0.5 - s["cy"]) * s["sc"]]

        def pick(mode):
            spot = p.evaluate(FIND, mode)
            if spot and spot["view"]:
                ev("([x, y]) => PE_OW.setView(x, y, 12)", spot["view"]); p.wait_for_timeout(300)
                sx, sy = place_on_screen(spot)
                ok = ev("([x, y]) => { const e = document.elementFromPoint(x, y); return !!e && e.id === 'owCv'; }", [sx, sy])
                if not ok:
                    return None
                spot["sx"], spot["sy"] = sx, sy
            return spot

        def tap(x, y):
            p.mouse.move(x, y); p.mouse.down(); p.wait_for_timeout(30); p.mouse.up()

        def dist_to_goal():
            return ev("() => { const g = PE_ROAM.info().group, q = PE_ROAM.goal; return q ? Math.hypot(q.x - g.gx, q.y - g.gy) : null; }")

        def record_toasts():
            """count the toast() calls themselves: the DOM de-duplicates identical lines, so a second
               identical water comment would not show up as a second element"""
            ev("""() => { window.__wt = []; const t = window.toast;
              window.toast = function (m) { let g = null; try { const q = PE_ROAM.info().group; g = [q.gx, q.gy]; } catch (_) {} window.__wt.push({ m: String(m), g: g }); return t.apply(this, arguments); }; }""")

        def water_calls():
            return [w for w in ev("() => window.__wt") if "between us" in w["m"]]

        record_toasts()

        # ---------------------------------------------------------------- A: far tap, close at once
        open_map()
        spot = pick("dry")
        check(bool(spot), "A: found far dry land on the Map (%s)" % json.dumps(spot))
        if spot:
            tgt = target_global(spot)
            clear_toasts()
            tap(spot["sx"], spot["sy"])
            ev("() => { window.__wt = []; }")
            r = close_and_snapshot()
            check(not r["map"] and not r["paused"], "A: the Map closed and the game is not paused")
            check(r["goal"] is not None, "A: the tap followed by an immediate close still set a march (%s)" % json.dumps(r["goal"]))
            check(r["goal"] is not None and math.hypot(r["goal"]["x"] - tgt["gx"], r["goal"]["y"] - tgt["gy"]) < 1.5,
                  "A: the goal is the tapped ground %s, not the marker (goal %s)" % (json.dumps(tgt), json.dumps(r["goal"])))
            d0 = dist_to_goal()
            ev("PE_ROAM.ff(80)"); p.wait_for_timeout(120)
            d1 = dist_to_goal()
            check(d0 is not None and (d1 is None or d1 < d0 - 1.5), "A: the group marches toward it (%.1f -> %s tiles)" % (d0 or 0, "arrived" if d1 is None else "%.1f" % d1))
            arr = ev("""(t) => { for (let i = 0; i < 80 && PE_ROAM.goal; i++) PE_ROAM.ff(100);
              const g = PE_ROAM.info().group; return { walking: !!PE_ROAM.goal, d: Math.hypot(g.gx - t.gx, g.gy - t.gy) }; }""", tgt)
            check(not arr["walking"] and arr["d"] < 6, "A: and the group reaches the far ground (%s, %.1f tiles off)" % ("still walking" if arr["walking"] else "arrived", arr["d"]))
            p.screenshot(path=str(out / "far_a.png"))

        # ------------------------------------------- B: far tap, wait out the double-tap window, close
        ev("PE_ROAM.cancelGoal(); 0"); p.wait_for_timeout(100)
        open_map()
        spot = pick("dry")
        check(bool(spot), "B: found far dry land on the Map (%s)" % json.dumps(spot))
        if spot:
            tgt = target_global(spot)
            clear_toasts()
            tap(spot["sx"], spot["sy"])
            try: p.wait_for_function("([x, y]) => { const g = PE_OW.armyGoal(); return !!g && Math.hypot(g.x - x, g.y - y) < 1.5; }", arg=[spot["mx"] + 0.5, spot["my"] + 0.5], timeout=15000)   # the tap order lands 280 ms after the press
            except Exception: pass                                                        # the check below reports it
            ev("() => { window.__wt = []; }")
            r = close_and_snapshot()
            check(r["goal"] is not None and math.hypot(r["goal"]["x"] - tgt["gx"], r["goal"]["y"] - tgt["gy"]) < 1.5,
                  "B: a 400 ms wait before closing still marches to the destination %s (goal %s)" % (json.dumps(tgt), json.dumps(r["goal"])))
            d0 = dist_to_goal(); ev("PE_ROAM.ff(80)"); p.wait_for_timeout(120); d1 = dist_to_goal()
            check(d0 is not None and (d1 is None or d1 < d0 - 1.5), "B: and the group closes the distance (%.1f -> %s tiles)" % (d0 or 0, "arrived" if d1 is None else "%.1f" % d1))

        # ---------------------------------------------------------------------- C: a sea crossing
        ev("PE_ROAM.cancelGoal(); 0"); p.wait_for_timeout(100)
        open_map()
        spot = pick("sea")
        check(bool(spot), "C: found far land across the sea (%s)" % json.dumps(spot))
        if spot:
            tgt = target_global(spot)
            clear_toasts()
            tap(spot["sx"], spot["sy"])
            ev("() => { window.__wt = []; }")
            r = close_and_snapshot()
            water = [s for s in r["toasts"] if "between us" in s]
            check(len(water) == 1, "C: exactly one water comment before the men move (%s)" % json.dumps(r["toasts"]))
            check(len(water) == 1 and ("boat" in water[0].lower() or "coast" in water[0].lower()), "C: it names the boat or the coast (%s)" % json.dumps(water))
            check(r["g0"] == r["g1"], "C: the comment is in the same turn as the close, before any movement")
            wc = water_calls()
            check(len(wc) == 1 and wc[0]["g"] == [r["g0"]["gx"], r["g0"]["gy"]],
                  "C: exactly one toast call, made while the group still stood at its old ground (%s)" % json.dumps(wc))
            check(r["goal"] is not None and math.hypot(r["goal"]["x"] - tgt["gx"], r["goal"]["y"] - tgt["gy"]) < 1.5,
                  "C: the goal is the tapped ground across the water %s (goal %s)" % (json.dumps(tgt), json.dumps(r["goal"])))
            ev("PE_ROAM.ff(80)"); p.wait_for_timeout(150)
            check(len(water_calls()) == 1, "C: the comment is not repeated after the men have left (%s)" % json.dumps(water_calls()))
            p.screenshot(path=str(out / "far_c.png"))

        # --------------------------------------------------------------------- D: a lake crossing
        ev("PE_ROAM.cancelGoal(); 0"); p.wait_for_timeout(100)
        if ev("PE_OW.isOpen()"): ev("PE_OW.close()")
        lake = ev(FIND_LAKE)
        check(bool(lake), "D: found a wide lake with dry land on both sides (%s)" % json.dumps(lake))
        if lake:
            ga = ev("""([x, y]) => { const st = PE_WINDOW.state();
              return { gx: Math.round((x - st.c0x) * st.F - 0.5), gy: Math.round((y - st.c0y) * st.F - 0.5) }; }""", lake["A"])
            ev("([x, y]) => { PE_ROAM.teleport(x, y); return PE_ROAM.info().group; }", [ga["gx"], ga["gy"]])
            p.wait_for_timeout(300)
        open_map()
        spot = pick("lake")
        check(bool(spot), "D: found far land across a lake (%s)" % json.dumps(spot))
        if spot:
            clear_toasts()
            tap(spot["sx"], spot["sy"])
            ev("() => { window.__wt = []; }")
            r = close_and_snapshot()
            water = [s for s in r["toasts"] if "between us" in s]
            check(len(water) == 1 and "lake" in water[0].lower(), "D: exactly one lake comment before the men move (%s)" % json.dumps(r["toasts"]))
            check(len(water) == 1 and "boat" not in water[0].lower(), "D: a lake never says build a boat (%s)" % json.dumps(water))
            check(r["g0"] == r["g1"], "D: the comment is in the same turn as the close, before any movement")
            check(len(water_calls()) == 1, "D: one toast call only (%s)" % json.dumps(water_calls()))
        else:
            print("SKIP D: no wide lake on a land line within reach")

        # ------------------------------------------------------------------------ E: a dry march
        ev("PE_ROAM.cancelGoal(); 0"); p.wait_for_timeout(100)
        if ev("PE_OW.isOpen()"): ev("PE_OW.close()")
        hm = ev("PE_ROAM.home")
        ev("([x, y]) => PE_ROAM.teleport(x, y + 3)", [hm["x"], hm["y"]])   # back to the group's own dry ground
        p.wait_for_timeout(300)
        open_map()
        spot = pick("dry")
        check(bool(spot), "E: found far dry land on the Map (%s)" % json.dumps(spot))
        if spot:
            clear_toasts()
            tap(spot["sx"], spot["sy"])
            p.wait_for_timeout(420)
            r = close_and_snapshot()
            check(any(s.startswith("Walking") for s in r["toasts"]), "E: a dry far tap says the ordinary walking line (%s)" % json.dumps(r["toasts"]))
            check(not [s for s in r["toasts"] if "between us" in s], "E: and never a water line (%s)" % json.dumps(r["toasts"]))

        # ------------------------------------------------------ F: no errors, the Map closes, the game runs
        check(not r["map"] and not r["paused"], "F: the Map is closed and the game is unpaused")
        g0 = group(); ev("PE_ROAM.ff(40)"); p.wait_for_timeout(100); g1 = group()
        check((g0["gx"], g0["gy"]) != (g1["gx"], g1["gy"]), "F: the group moves again after the Map closes")

        # ------------------------------------------------------- G: a pan alone is not an order
        ev("PE_ROAM.cancelGoal(); 0"); p.wait_for_timeout(100)
        p.wait_for_timeout(200)
        gp = group(); open_map()
        p.mouse.move(550, 310); p.mouse.down()
        for i in range(1, 9):
            p.mouse.move(550 + 150 * i / 8, 310 + 70 * i / 8); p.wait_for_timeout(15)
        p.mouse.up(); p.wait_for_timeout(500)
        r = close_and_snapshot()
        check(r["goal"] is None, "G: closing after a pan alone sets no march (%s)" % json.dumps(r["goal"]))
        gn = group()
        check(abs(gn["gx"] - gp["gx"]) < 0.01 and abs(gn["gy"] - gp["gy"]) < 0.01, "G: and the group stayed where it was")

        check(not errors, "F: no page errors (%s)" % "; ".join(errors[:3]))
        br.close()

    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
