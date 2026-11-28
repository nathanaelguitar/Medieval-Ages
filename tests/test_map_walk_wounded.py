#!/usr/bin/env python3
"""A man wounded on the road keeps marching (owner: "If I set a far point on the map, my army
doesn't even go there").

damage() makes a hurt villager run for a drop-off with a plain move order. The long walk
(roam.js steerWalk) read any fresh order of a walker as a player order and stopped with
"Walk cancelled: new orders". So one arrow that wounded a marching villager ended the whole
far march 20 km short: measured with probe28's far tap, the walk cleared after 10 s with
20.5 km to go in one run of sixteen. A man under a march order now walks on; a plain
villager out gathering still runs for a drop-off.

Headless WebKit against file://, the roam world as tests/test_map_far_march.py starts it:
a real touch tap on the Map far from the group, then the game's own damage() on a walker.

    python3 tests/test_map_walk_wounded.py [--browser webkit] [--out /tmp/walkwound]
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try:
    import sys as _s, pathlib as _p
    _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests'))
    import pw_common  # noqa: E402,F401  (blocks the production Worker hosts)
except Exception:
    print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL          # art/source is excluded from this copy: test_overworld loads its manifest at import

SKIP = ("try{if(!sessionStorage.getItem('__t')){sessionStorage.setItem('__t','1');localStorage.removeItem('pe_world_v1');}}catch(_){};"
        "try{localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_tutorial_done','1');"
        "localStorage.setItem('pe_first_run','1');}catch(_){};window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;")

# A walkable cell on the army's own land component, far from the group and clear of towns and
# the HUD, in screen pixels for a real tap.
FIND = """() => {
  const OW = PE_OW, s = OW.state(), w = OW.world(), a = s.army;
  if (!s.ready || !a) return null;
  const towns = OW.drawnIds().map(id => OW.screenOf(id)).filter(Boolean);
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
  const mine = comp[Math.floor(a.y) * W + Math.floor(a.x)], out = [];
  for (let r = 60; r <= 150; r += 2) for (let k = 0; k < 360; k += 4) {
    const an = k * Math.PI / 180, x = Math.floor(a.x + Math.cos(an) * r / 4), y = Math.floor(a.y + Math.sin(an) * r / 4);
    if (x < 2 || y < 2 || x >= W - 2 || y >= H - 2) continue;
    if (!w.isWalk(x, y) || comp[y * W + x] !== mine) continue;
    const px = s.vw / 2 + (x + 0.5 - s.cx) * s.sc, py = s.vh / 2 + (y + 0.5 - s.cy) * s.sc;
    if (px < 24 || px > s.vw - 24 || py < 90 || py > s.vh - 60) continue;
    if (towns.some(t => Math.hypot(t[0] - px, t[1] - py) < 40)) continue;
    out.push({ x: x, y: y, px: Math.round(px), py: Math.round(py), d: Math.hypot(x + 0.5 - a.x, y + 0.5 - a.y) });
  }
  out.sort((p, q) => q.d - p.d);
  return out.length ? out[0] : null;
}"""

# wound one walker with the game's own damage() (the call an enemy arrow makes) and report it
WOUND = """() => {
  const us = units.filter(u => u.team === 0 && !u.dead && !u.sc && u.kind === 'unit');
  const u = us.find(u => u.type === 'vill' && u.order && u.order.rg);
  if (!u) return { err: 'no villager on the march', men: us.map(u => [u.type, u.order && u.order.type, !!(u.order && u.order.rg)]) };
  u.hp = u.maxhp * 0.2;
  damage(u, 1, 1);
  return { type: u.type, order: { type: u.order.type, rg: u.order.rg || 0 }, fleeing: !!u.path };
}"""

MARCH = """(g) => { const st = PE_WINDOW.state(), us = units.filter(u => u.team === 0 && !u.dead && !u.sc);
  return { goal: !!PE_ROAM.goal,
           km: Math.round(Math.min.apply(null, us.map(u => Math.hypot(u.x + st.ox - g[0], u.y + st.oy - g[1]))) * st.F) }; }"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--out", default="/tmp/walkwound")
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
        p.add_init_script(SKIP)
        p.goto(URL + "#world"); p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
        p.wait_for_timeout(1200)
        check(bool(ev("PE_ROAM.ready")), "the roam world starts")

        # the other half of the rule: a villager out working, with no march order, wounded
        # below half health still runs for a drop-off (the reaction damage() always had)
        plain = ev("""() => {
          const vills = units.filter(u => u.team === 0 && !u.dead && !u.sc && u.type === 'vill');
          let u = null; try { u = vills.find(u => !!findDrop(u)); } catch (_) {}
          if (!u) return { err: 'no villager with a drop-off' };
          u.order = { type: 'gather' }; u.path = null; u.hp = u.maxhp * 0.45; u.fleeT = 0;
          damage(u, 1, 1);              /* below half health, as after an arrow: the raid floor cannot raise it back */
          const out = { type: u.type, order: u.order && u.order.type, rg: !!(u.order && u.order.rg) };
          u.order = { type: 'idle' }; u.path = null; u.hp = u.maxhp; u.fleeT = 0;   /* put the man back: the march test below needs the group free */
          return out;
        }""")
        check(plain.get("order") == "move" and not plain.get("rg"),
              "a wounded villager with no march order still runs for a drop-off %s" % json.dumps(plain))

        ev("PE_ROAM.openMap()")
        p.wait_for_function("PE_OW.isOpen() && PE_OW.state().ready", timeout=60000)
        p.wait_for_timeout(500)
        spot = ev(FIND)
        check(bool(spot), "a far walkable point on the army's own land was found %s" % json.dumps(spot))
        if not spot:
            br.close(); return 1

        p.touchscreen.tap(spot["px"], spot["py"])
        try: p.wait_for_function("() => PE_OW.state().moving", timeout=15000)   # the tap order lands 280 ms after the touch
        except Exception: pass                                                   # the check below reports it
        check(bool(ev("PE_OW.state().moving")), "the tap marches (route %r, toast %r)" % (ev("PE_OW.state().route"), ev("PE_OW.state().toast")))
        ev("() => { const b = document.getElementById('toasts'); if (b) b.textContent = ''; }")   # from here, any toast is news
        ev("PE_OW.close()")
        p.wait_for_timeout(200)
        g = ev("() => PE_ROAM.goal ? [PE_ROAM.goal.x, PE_ROAM.goal.y] : null")
        check(g is not None, "closing the Map keeps the march %s" % json.dumps(g))
        if g is None:
            print("     map: %s" % json.dumps(ev("""() => { const s = PE_OW.state(); return { moving: s.moving, route: s.route, dest: s.dest,
              goal: PE_OW.armyGoal(), mapStart: PE_ROAM.mapStart, mapOpen: PE_ROAM.mapOpen, toasts: [...document.querySelectorAll('.toast')].map(e => e.textContent) }; }""")))
        if g is None:
            br.close(); return 1
        for _ in range(6):
            ev("PE_ROAM.ff(20)")
        before = ev(MARCH, g)
        w = ev(WOUND)
        print("     wounded on the road: %s (%.0f km to go)" % (json.dumps(w), before["km"]))
        check(not w.get("err") and w["order"]["rg"], "the wounded man keeps the march order (rg set) %s" % json.dumps(w))
        ev("PE_ROAM.ff(20)")                                   # one steering turn: where a new order would cancel the walk
        p.wait_for_timeout(200)
        after = ev(MARCH, g)
        toasts = ev("() => [...document.querySelectorAll('.toast')].map(e => e.textContent).filter(Boolean)")
        check(after["goal"], "the march is still on one turn after the wound (%d km to go)" % after["km"])
        check(not any("Walk cancelled" in t for t in toasts), "the walk is not cancelled by the wound (toasts %r)" % toasts[:3])
        fell = after["km"] <= before["km"]
        for turn in range(1, 5):
            ev("PE_ROAM.ff(20)"); m = ev(MARCH, g)
            print("     %d s later: %d km to go" % (turn + 1, m["km"]))
            if not m["goal"] or m["km"] > after["km"]:
                fell = False
            after = m
        check(fell, "the group walks on toward the tapped ground after the wound")
        p.screenshot(path=str(out / "walk_wounded.png"))

        check(not errors, "no page errors " + "; ".join(errors[:3]))
        br.close()
    print("")
    print("FAILED" if fails else "ALL PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
