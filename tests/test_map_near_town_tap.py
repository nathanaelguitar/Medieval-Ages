#!/usr/bin/env python3
"""A far tap on the Map a finger's width from a town marker marches (owner: "If I set a far
point on the map, my army doesn't even go there").

The Map's settlement hit test used one flat 26 px radius around each drawn marker, while the
marker itself is 2.8 to 5.4 px across. At the whole-map view (0.52 to 0.57 px per cell) that
carpet covered about 18% of the canvas: a tap aimed at empty far ground 20 px from a town
dot opened the town's card, set no destination, and the army stayed where it was. The card is
still what a tap on the dot itself opens; the hit area is now the drawn radius plus a 6 px
pad, so ground that is visibly empty is a march.

Uses real touch (page.touchscreen.tap) at 390x844 and 844x390 against the standalone Map,
which shares overworld.js hit/tapAt/landTap with the roam Map.

    python3 tests/test_map_near_town_tap.py [--browser webkit|chromium] [--out /tmp/neartown]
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
        "localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_keys_seen2','1')}catch(_){};"
        "window.PE_SKIP_INTRO=true;")

# A town and a point 20 px from its dot: over the canvas, clear of every other town by 20 px,
# and on the army's own land component so the order is a plain walk at any distance.
FIND = """() => {
  const OW = PE_OW, s = OW.state(), w = OW.world();
  if (!s.ready) return null;
  const towns = OW.drawnIds().map(id => { const q = OW.screenOf(id); return q ? { id: id, x: q[0], y: q[1] } : null; })
    .filter(Boolean);
  const cellAt = (px, py) => [Math.floor(s.cx + (px - s.vw / 2) / s.sc), Math.floor(s.cy + (py - s.vh / 2) / s.sc)];
  /* the army's land component (8-way, no corner cuts), the same flood the Map uses for a walk */
  const W = w.W, H = w.H, comp = new Int32Array(W * H), q = new Int32Array(W * H), NB = [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]];
  let id = 0;
  for (let i = 0; i < W * H; i++) {
    if (comp[i] || !(w.nav[i] & 1)) continue;
    id++; comp[i] = id; let h = 0, t = 0; q[t++] = i;
    while (h < t) { const c = q[h++], cx = c % W, cy = (c - cx) / W;
      for (let k = 0; k < 8; k++) { const nx = cx + NB[k][0], ny = cy + NB[k][1];
        if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
        const j = ny * W + nx; if (comp[j] || !(w.nav[j] & 1)) continue;
        if (k >= 4 && (!(w.nav[cy * W + nx] & 1) || !(w.nav[ny * W + cx] & 1))) continue;
        comp[j] = id; q[t++] = j; } } }
  const mine = comp[Math.floor(s.army.y) * W + Math.floor(s.army.x)];
  /* farthest first: 20 px at this zoom is about 39 cells (155 km), so any point found here is
     a far order; a dry line keeps it on the army's own land, where the order is a plain walk */
  const order = towns.slice().sort((a, b) => Math.hypot(b.x - s.army.x, b.y - s.army.y) - Math.hypot(a.x - s.army.x, a.y - s.army.y));
  for (const t of order) {
    for (let k = 0; k < 16; k++) {
      const an = k * Math.PI / 8, px = Math.round(t.x + Math.cos(an) * 20), py = Math.round(t.y + Math.sin(an) * 20);
      if (px < 30 || px > s.vw - 30 || py < 100 || py > s.vh - 60) continue;
      const el = document.elementFromPoint(px, py);
      if (!el || el.id !== 'owCv') continue;
      if (towns.some(q => Math.hypot(q.x - px, q.y - py) < 20)) continue;
      const c = cellAt(px, py);
      if (!w.isWalk(c[0], c[1]) || comp[c[1] * W + c[0]] !== mine) continue;
      return { id: t.id, town: [t.x, t.y], px: px, py: py, cell: c, gap: Math.hypot(t.x - px, t.y - py) };
    }
  }
  return null;
}"""


def run_one(pw, browser, width, height, out, errors, fails):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, has_touch=True)
    p = ctx.new_page()
    p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
    ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
    p.add_init_script(SKIP)
    p.goto(URL + "#world"); p.wait_for_timeout(1800)
    ev("PE_OW.open()")
    p.wait_for_function("PE_OW.state().ready && PE_OW.state().frames > 0", timeout=60000)
    ev("PE_OW.reveal('all')")
    p.click("#owFollow")                                   # Whole map: the only view with a far point on it
    p.wait_for_timeout(400)
    s = ev("PE_OW.state()")

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + "[%dx%d] " % (width, height) + msg)
        if not ok:
            fails.append("[%dx%d] " % (width, height) + msg)

    check(abs(s["sc"] - s["minSc"]) < 1e-9 and not s["follow"],
          "the whole-map view is up (%.3f px/cell)" % s["sc"])
    spot = ev(FIND)
    check(bool(spot), "a far town with empty ground 20 px from its dot was found %s" % json.dumps(spot))
    if not spot:
        ctx.close()
        return
    check(spot["gap"] >= 19, "the tap point is 20 px from the dot (%.1f px), not on it" % spot["gap"])

    p.touchscreen.tap(spot["px"], spot["py"])
    try: p.wait_for_function("() => PE_OW.state().moving", timeout=15000)   # the tap order lands 280 ms after the touch
    except Exception: pass                                                   # the check below reports it
    st = ev("PE_OW.state()")
    goal = ev("PE_OW.armyGoal()")
    check(not st["cardShown"], "a tap on empty ground 20 px from the town does not open its card")
    check(st["moving"] and st["route"] in ("walk", "sail") and not st["pending"],
          "the first touch tap marches (moving %s, route %s, toast %r)" % (st["moving"], st["route"], st["toast"]))
    check(goal is not None and abs(goal["x"] - spot["cell"][0] - 0.5) < 0.6 and
          abs(goal["y"] - spot["cell"][1] - 0.5) < 0.6,
          "the destination is the tapped ground %s (goal %s)" % (json.dumps(spot["cell"]), json.dumps(goal)))
    p.screenshot(path=str(out / ("near_town_march_%dx%d.png" % (width, height))))

    # the dot itself still opens its card
    ev("PE_OW.econ.warp(%r, %r)" % (s["army"]["x"], s["army"]["y"])); p.wait_for_timeout(250)
    p.touchscreen.tap(spot["town"][0], spot["town"][1])
    p.wait_for_timeout(520)
    st = ev("PE_OW.state()")
    check(st["cardShown"] and ev("document.getElementById('owName').textContent") != "",
          "a tap on the dot still opens the town card (%r)" % ev("document.getElementById('owName').textContent"))
    ctx.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--out", default="/tmp/neartown")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        for w, h in ((390, 844), (844, 390)):
            run_one(pw, br, w, h, out, errors, fails)
        br.close()
    check_errors = errors[:3]
    print(("PASS " if not check_errors else "FAIL ") + "no page errors " + "; ".join(check_errors))
    if check_errors:
        fails.append("page errors")
    print("")
    print(("ALL PASS" if not fails else "%d FAILED" % len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
