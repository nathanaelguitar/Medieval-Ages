#!/usr/bin/env python3
"""A genuinely far tap on the World map (owner: "If I set a far point on the map, my
army doesn't even go there"). Far means at least 40% of the map width, about 300 cells
(1 cell = 4 km), which from a phone is only reachable with the whole map on the screen.

A. One tap on far dry land marches: the order starts on that same tap, and over several
   six-second turns the army's distance to the tapped ground falls every turn, until it
   stands on it.
B. The same far shore, tapped one pixel off: at whole-map zoom one screen pixel is about
   two cells, so a tap aimed at a far coastal cell resolves to the water cell beside it.
   That tap must still march to the shore the player aimed at instead of being dropped
   with "Armies march on land only." (this is the check that failed before the snap).
C. Open water, four or more cells from any land, is still refused, and the army stays.

    python3 tests/test_far_tap.py [--browser webkit|chromium] [--out /tmp/fartap]

Headless WebKit against file://, like tests/test_overworld.py.
"""
import argparse
import json
import math
import sys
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

INIT = ("try{if(!sessionStorage.getItem('__t')){sessionStorage.setItem('__t','1');localStorage.removeItem('pe_world_v1');}}catch(_){};"
        "try{localStorage.setItem('pe_civ','hre');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_tutorial_done','1');"
        "localStorage.setItem('pe_first_run','1');}catch(_){};window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;")

# The candidate finder. Works in the view the map really shows after 'Whole map': one screen
# pixel is about two cells, and the settlement hit radius (26 px) decides whether the tap
# opens a card instead of ordering a march, so the tap point must stay clear of the drawn
# towns (27 px, the same margin tests/test_map_far_march.py uses).
FIND = """([mode]) => {
  const OW = PE_OW, w = OW.world(), s = OW.state(), a = s.army, vw = s.vw, vh = s.vh, sc = s.sc;
  if (!a || !s.ready) return [];
  const towns = OW.drawnIds().map(id => OW.screenOf(id)).filter(Boolean);
  const toS = (x, y) => [Math.round(vw / 2 + (x + 0.5 - s.cx) * sc), Math.round(vh / 2 + (y + 0.5 - s.cy) * sc)];
  const cellAt = (px, py) => [Math.floor(s.cx + (px - vw / 2) / sc), Math.floor(s.cy + (py - vh / 2) / sc)];
  const onScreen = (px, py) => px > 40 && px < vw - 40 && py > 110 && py < vh - 80;
  const free = (px, py) => towns.every(q => Math.hypot(q[0] - px, q[1] - py) >= 27);
  const inside = (x, y) => x > 20 && y > 20 && x < w.W - 20 && y < w.H - 20;
  const dry = (x, y) => {
    const n = Math.max(2, Math.ceil(Math.hypot(x + 0.5 - a.x, y + 0.5 - a.y) * 6));
    for (let i = 1; i <= n; i++) {
      const qx = Math.floor(a.x + (x + 0.5 - a.x) * i / n), qy = Math.floor(a.y + (y + 0.5 - a.y) * i / n);
      if (w.terrain[qy * w.W + qx] <= 2) return false;
    }
    return true;
  };
  const out = [];
  for (let y = 22; y < w.H - 22; y += 2) for (let x = 22; x < w.W - 22; x += 2) {
    const d = Math.hypot(x + 0.5 - a.x, y + 0.5 - a.y); if (d < 0.40 * w.W) continue;
    const p = toS(x, y); if (!onScreen(p[0], p[1]) || !free(p[0], p[1])) continue;
    const c = cellAt(p[0], p[1]);
    if (mode === 'water') {
      if (!w.isWalk(x, y)) continue;
      if (c[0] === x && c[1] === y) continue;                       /* the tap would land on the land cell: not this case */
      if (w.isWalk(c[0], c[1]) || !inside(c[0], c[1])) continue;
      if (Math.hypot(c[0] - x, c[1] - y) > 2) continue;
      const t = w.terrain[c[1] * w.W + c[0]], riv = w.river && (w.river[c[1] * w.W + c[0]] & 1);
      if (!(t <= 2 || riv)) continue;                               /* sea, lake or a river's water: what a shore tap lands on */
    } else if (mode === 'deep') {
      if (w.isWalk(x, y) || w.terrain[y * w.W + x] > 2) continue;    /* open water */
      let shore = false;
      for (let j = -4; j <= 4 && !shore; j++) for (let i = -4; i <= 4; i++) if (w.isWalk(x + i, y + j)) { shore = true; break; }
      if (shore || !inside(x, y)) continue;
    } else {
      if (!w.isWalk(x, y)) continue;
      if (c[0] !== x || c[1] !== y) continue;                        /* the tap must resolve to this land cell */
      let open = true;
      for (let j = -1; j <= 1 && open; j++) for (let i = -1; i <= 1; i++) if (!w.isWalk(x + i, y + j)) { open = false; break; }
      if (!open || !dry(x, y)) continue;
    }
    out.push({ lx: x, ly: y, wx: c[0], wy: c[1], px: p[0], py: p[1], d: +d.toFixed(1) });
  }
  out.sort((p, q) => q.d - p.d);
  return out.slice(0, 12);
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--out", default="/tmp/fartap")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, has_touch=True)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.add_init_script(INIT)
        p.goto(URL + "#world"); p.wait_for_timeout(1800)
        ev("PE_OW.open()")
        p.wait_for_function("PE_OW.state().ready && PE_OW.state().frames > 0", timeout=60000)
        ev("PE_OW.reveal('all')")
        p.click("#owFollow")                                   # Whole map: the only view with a far point on it
        p.wait_for_timeout(400)
        s = ev("PE_OW.state()")
        W = ev("PE_OW.world().W")
        check(abs(s["sc"] - s["minSc"]) < 1e-9 and not s["follow"], f"the Whole map view is up ({(s['sc'] or 0):.3f} px/cell, {(W or 0)} cells wide)")
        start = s["army"]

        def distance_to_cell(cell):
            z = ev("PE_OW.state()")
            return math.hypot(z["army"]["x"] - cell[0] - 0.5, z["army"]["y"] - cell[1] - 0.5)

        def click(x, y, until):
            """Tap, then wait for the state that tap produces. The game defers an empty-ground tap by
               280 ms (DBLMS), so a fixed sleep leaves too little slack on a loaded box. A deadline that
               passes is not an error here: the check that follows reads the real state and reports it."""
            p.mouse.click(x, y)
            try: p.wait_for_function(until, timeout=15000)
            except Exception: pass

        # ------------------------------------------------------------ A. one tap on far dry land
        cands = ev(FIND, ["dry"])
        spot = None
        for c in cands:
            r = ev("([x, y]) => PE_OW.orderTo(x, y)", [c["lx"], c["ly"]])
            ev("PE_OW.econ.warp(%r, %r)" % (start["x"], start["y"]))
            if r["ok"] and r["route"] == "walk":
                spot = c
                break
        check(bool(spot), "A: found far dry land on the map (%.0f cells, %.0f%% of the width) %s" %
              (spot["d"] if spot else 0, 100 * spot["d"] / W if spot else 0, json.dumps(spot)))
        if spot:
            check(spot["d"] >= 0.40 * W, "A: the point is at least 40%% of the map width away (%.1f of %.0f cells)" % (spot["d"], W))
            click(spot["px"], spot["py"], "() => PE_OW.state().moving")
            st = ev("PE_OW.state()")
            goal = ev("PE_OW.armyGoal()")
            check(st["moving"] and st["route"] == "walk" and st["hold"] == 0 and not st["pending"],
                  f"A: the first tap marches (moving {st['moving']}, route {st['route']}, no second tap)")
            check(goal is not None and math.hypot(goal["x"] - spot["lx"] - 0.5, goal["y"] - spot["ly"] - 0.5) < 0.6,
                  f"A: the order is the tapped ground {json.dumps(goal)}")
            prev = distance_to_cell((spot["lx"], spot["ly"]))
            fell = True
            for turn in range(1, 5):
                ev("PE_OW.advance(6)")
                cur = distance_to_cell((spot["lx"], spot["ly"]))
                print(f"     turn {turn}: {cur:.1f} cells to go")
                if not cur < prev - 0.5:
                    fell = False
                prev = cur
            check(fell, "A: every 6 s turn closes the distance toward the tapped ground")
            arr = ev("""([x, y]) => { let n = 0; while (PE_OW.state().moving && n < 200) { PE_OW.advance(10); n++; }
              return { moving: PE_OW.state().moving, army: PE_OW.state().army, n }; }""", [spot["lx"], spot["ly"]])
            check(not arr["moving"] and abs(arr["army"]["x"] - spot["lx"] - 0.5) < 0.01 and abs(arr["army"]["y"] - spot["ly"] - 0.5) < 0.01,
                  f"A: the army stands on the far ground after {arr['n'] * 10} s ({arr['army']})")
            p.screenshot(path=str(out / "far_a.png"))

        # ------------------------------------------- B. a far shore tapped one pixel out on the water
        ev("PE_OW.econ.warp(%r, %r)" % (start["x"], start["y"]))
        cands = ev(FIND, ["water"])
        spot = cands[0] if cands else None
        check(bool(spot), "B: found a far shore whose pixel lands on the water beside it %s" % json.dumps(spot))
        if spot:
            check(spot["d"] >= 0.40 * W, "B: that shore is at least 40%% of the map width away (%.1f of %.0f cells)" % (spot["d"], W))
            click(spot["px"], spot["py"], "() => PE_OW.state().moving")
            st = ev("PE_OW.state()")
            goal = ev("PE_OW.armyGoal()")
            check(st["moving"] and st["route"] in ("walk", "sail"),
                  f"B: the tap a cell out on the water still marches to the shore (moving {st['moving']}, route {st['route']}, toast {st['toast']!r})")
            check("land only" not in st["toast"], f"B: it is not dropped as a water tap ({st['toast']!r})")
            check(goal is not None and
                  ev("([x, y]) => PE_OW.world().isWalk(Math.floor(x), Math.floor(y))", [goal["x"], goal["y"]]) and
                  math.hypot(goal["x"] - spot["lx"] - 0.5, goal["y"] - spot["ly"] - 0.5) <= 3.0,
                  f"B: the order is the land beside the tap, not open sea {json.dumps(goal)} for shore {spot['lx']},{spot['ly']}")
            b0 = ev("PE_OW.state().army")
            ev("PE_OW.advance(12)")
            b1 = ev("PE_OW.state().army")
            check(math.hypot(b1["x"] - b0["x"], b1["y"] - b0["y"]) > 3,
                  f"B: the army leaves on the order ({b0} -> {b1})")
            p.screenshot(path=str(out / "far_b.png"))

        # ------------------------------------------------------------ C. open water is still refused
        if ev("PE_OW.state().moving"):
            ev("""() => { let n = 0; while (PE_OW.state().moving && n < 200) { PE_OW.advance(10); n++; } }""")
        ev("PE_OW.econ.warp(%r, %r)" % (start["x"], start["y"]))
        deep = ev(FIND, ["deep"])
        spot = deep[0] if deep else None
        check(bool(spot), "C: found open water four or more cells from any land %s" % json.dumps(spot))
        if spot:
            before = ev("PE_OW.state().army")
            click(spot["px"], spot["py"], "() => PE_OW.state().toast.indexOf('land only') >= 0")
            st = ev("PE_OW.state()")
            check(not st["moving"] and st["army"] == before and "land only" in st["toast"],
                  f"C: open water is still refused and the army stays ({st['toast']!r})")
            ev("PE_OW.advance(12)")
            check(ev("PE_OW.state().army") == before, "C: and it is still standing where it was 12 s later")

        check(not errors, "no page errors " + "; ".join(errors[:3]))
        br.close()

    print(f"\n{'FAILED' if fails else 'OK'}: {len(fails)} failure(s)")
    for f in fails:
        print("  -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
