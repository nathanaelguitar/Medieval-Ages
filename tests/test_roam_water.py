#!/usr/bin/env python3
"""Roam water orders (ios/WebGame/roam.js): a tap on the sea, a lake or a river is not a marching
goal, so the order snaps to the shore that faces the group and one short comment says what is in the
way. A dry march on the group's own piece of land says nothing. Headless WebKit against file://.

    python3 tests/test_roam_water.py [--browser webkit|chromium]

a. A water tap snaps to walkable land within a few tiles of the tap, and the goal that is set is that
   shore tile, never the water itself.
b. Exactly one comment appears before the march, and it names the water in the way.
c. The group then makes progress toward the goal instead of stopping in silence.
d. A dry march of about 40 tiles on the same land says nothing about water.
e. No page errors.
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
from test_mounted_shooters import URL


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    a = ap.parse_args()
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
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#world")
        p.wait_for_timeout(1800)
        p.evaluate("PE_ROAM.begin()")
        p.wait_for_timeout(2500)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)

        def toasts():
            return ev("() => [...document.querySelectorAll('#toasts .toast')].map(d => d.textContent)")

        def clear_toasts():
            ev("() => { const b = document.getElementById('toasts'); b.textContent = ''; }")

        def goal():
            return ev("() => PE_ROAM.info().goal")

        def walked():
            return ev("() => PE_ROAM.info().walked")

        g0 = ev("PE_ROAM.info().group")
        check(g0["n"] == 5, "5 villagers at the start")

        # a water tile in the window with land beside it, at least 18 tiles from the group
        spot = ev("""() => { const st = PE_WINDOW.state(), g = PE_ROAM.info().group;
          let best = null, bd = 0;
          for (let gy = 1; gy < st.WIN - 1; gy++) for (let gx = 1; gx < st.WIN - 1; gx++) {
            if (tiles[gy * MAP + gx] !== 2) continue;
            let land = 0; for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { if (!dx && !dy) continue; if (tiles[(gy + dy) * MAP + gx + dx] !== 2) land++; }
            if (!land) continue;
            const wx = gx + st.ox, wy = gy + st.oy, d = Math.hypot(wx - g.gx, wy - g.gy);
            if (d > bd && d > 18) { bd = d; best = { gx: wx, gy: wy, d: d }; }
          }
          return best; }""")
        check(bool(spot), "found a water tile with a shore near the group (%s)" % json.dumps(spot))
        if not spot:
            br.close()
            print("FAILED: %d" % len(fails))
            return 1

        clear_toasts()
        ev("([x, y]) => PE_ROAM.go(x, y)", [spot["gx"], spot["gy"]])
        t = toasts()
        gl = goal()
        check(bool(gl), "the order set a goal (%s)" % json.dumps(gl))
        check(gl is not None and (abs(gl["x"] - spot["gx"]) > 0.01 or abs(gl["y"] - spot["gy"]) > 0.01),
              "a tap on the water snapped the goal off the water tile (%s -> %s)" % (json.dumps([spot["gx"], spot["gy"]]), json.dumps([gl["x"], gl["y"]] if gl else None)))
        land = ev("([x, y]) => { const st = PE_WINDOW.state(), gx = Math.floor(x) - st.ox, gy = Math.floor(y) - st.oy; return gx < 0 || gy < 0 || gx >= MAP || gy >= MAP ? null : tiles[gy * MAP + gx] !== 2; }", [gl["x"], gl["y"]] if gl else [0, 0])
        check(land is True, "the snapped goal is walkable land (%s)" % land)
        wt = [s for s in t if "between us" in s]
        check(len(wt) == 1, "exactly one comment named the water in the way (%s)" % json.dumps(t))
        check(len(wt) == 1 and any(w in wt[0] for w in ("sea", "lake", "river", "Water")), "the comment names the water (%s)" % json.dumps(wt))
        check(len(wt) == 1 and ("boat" in wt[0] or "ford" in wt[0] or "lake" in wt[0]), "the comment says how to get round it (%s)" % json.dumps(wt))

        # it marches: the distance to the goal shrinks and the walk is still on
        def dist():
            return ev("() => { const g = PE_ROAM.info().group, l = PE_ROAM.info().goal; return l ? Math.hypot(l.x - g.gx, l.y - g.gy) : null; }")
        d0 = dist()
        ev("PE_ROAM.ff(80)")
        d1 = dist()
        check(d0 is not None and (d1 is None or d1 < d0 - 2), "the group made progress toward the shore (%.1f -> %s)" % (d0 or 0, "arrived" if d1 is None else "%.1f" % d1))

        # a LAND tap must not be moved: the shore snap exists for water goals only, and a snap on dry
        # ground would silently stop the army short of where the player tapped
        clear_toasts()
        landpt = ev("""() => { const st = PE_WINDOW.state(), g = PE_ROAM.info().group;
          for (let gy = 1; gy < st.WIN - 1; gy++) for (let gx = 1; gx < st.WIN - 1; gx++) {
            if (tiles[gy * MAP + gx] === 2) continue;
            const wx = gx + st.ox, wy = gy + st.oy; if (Math.hypot(wx - g.gx, wy - g.gy) < 20) continue;
            return { gx: wx, gy: wy }; }
          return null; }""")
        if landpt:
            ev("([x, y]) => PE_ROAM.go(x, y)", [landpt["gx"], landpt["gy"]])
            gl2 = goal()
            t_land = toasts()
            check(gl2 is not None and abs(gl2["x"] - landpt["gx"]) < 0.01 and abs(gl2["y"] - landpt["gy"]) < 0.01,
                  "a tap on dry land is left exactly where it was tapped (%s -> %s)" % (json.dumps([landpt["gx"], landpt["gy"]]), json.dumps([gl2["x"], gl2["y"]] if gl2 else None)))
            check(not [s for s in t_land if "between us" in s], "and a land tap says nothing about water (%s)" % json.dumps(t_land))

        # a dry march on the same land says nothing about water: toward home, which is the group's own
        # land by definition, so no comment is right whatever the coast does on the other side
        clear_toasts()
        ev("""() => { const g = PE_ROAM.info().group, h = PE_ROAM.home, dx = h.x - g.gx, dy = h.y - g.gy, d = Math.hypot(dx, dy) || 1;
          PE_ROAM.go(g.gx + dx / d * 40, g.gy + dy / d * 40); }""")
        t2 = toasts()
        check(not [s for s in t2 if "between us" in s], "a dry march on the same land says nothing about water (%s)" % json.dumps(t2))

        # a lake is impassable to land units AND to ships, so it must never say "build a boat"
        lake = ev("""() => { const st = PE_WINDOW.state(), g = PE_ROAM.info().group, w = st.world;
          for (let gy = 1; gy < st.WIN - 1; gy++) for (let gx = 1; gx < st.WIN - 1; gx++) {
            if (tiles[gy * MAP + gx] !== 2) continue;
            const wx = Math.floor(st.c0x + (gx + st.ox + 0.5) / st.F), wy = Math.floor(st.c0y + (gy + st.oy + 0.5) / st.F);
            if (wx < 0 || wy < 0 || wx >= w.W || wy >= w.H || w.terrain[wy * w.W + wx] !== 2) continue;
            const ggx = gx + st.ox, ggy = gy + st.oy; if (Math.hypot(ggx - g.gx, ggy - g.gy) < 12) continue;
            return { gx: ggx, gy: ggy }; }
          return null; }""")
        if lake:
            clear_toasts()
            ev("([x, y]) => PE_ROAM.go(x, y)", [lake["gx"], lake["gy"]])
            t3 = [s for s in toasts() if "between us" in s]
            check(len(t3) == 1 and "lake" in t3[0].lower() and "boat" not in t3[0].lower(),
                  "a lake says march round it, never build a boat (%s)" % json.dumps(t3))
        else:
            # no lake inside the window: take the nearest lake cell anywhere in the baked world, so the
            # wording is still exercised (the order snaps to that lake's shore)
            far = ev("""() => { const st = PE_WINDOW.state(), w = st.world, g = PE_ROAM.info().group;
              let best = null, bd = 1e9;
              for (let i = 0; i < w.terrain.length; i++) {
                if (w.terrain[i] !== 2) continue;
                const x = i % w.W, y = (i - x) / w.W, gx = (x + 0.5 - st.c0x) * st.F - 0.5, gy = (y + 0.5 - st.c0y) * st.F - 0.5;
                const d = Math.hypot(gx - g.gx, gy - g.gy); if (d < bd) { bd = d; best = { gx: gx, gy: gy, d: d }; } }
              return best; }""")
            if far:
                clear_toasts()
                ev("([x, y]) => PE_ROAM.go(x, y)", [far["gx"], far["gy"]])
                t3 = [s for s in toasts() if "between us" in s]
                check(len(t3) == 1 and "lake" in t3[0].lower() and "boat" not in t3[0].lower(),
                      "a lake %.0f tiles off says march round it, never build a boat (%s)" % (far["d"], json.dumps(t3)))
            else:
                print("SKIP no lake cell in the baked world")

        check(not errors, "no page errors (%s)" % "; ".join(errors[:3]))
        br.close()

    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
