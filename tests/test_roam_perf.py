#!/usr/bin/env python3
"""ROAM RENDER COST (perf pass 2026-11-21). Headless against file://; loose budgets with a wide noise margin, measured against a baseline taken in the SAME run.
    python3 tests/test_roam_perf.py [--browser webkit|chromium]

  - DENSE CITY PAN: Paris (about 116 scenery buildings at the site, 50+ of them inside one window) at max zoom-out (0.3), the camera panning: median of 60 frames under 20 ms, and not more than 2.5x a baseline
    frame (open country, same zoom) plus 8 ms.
  - GHOST UNITS: 100 sleeping units of the player drawn as ghosts (dormant chunks): the extra cost over 0 sleepers under 20 ms (median of 40 frames).
  - the silhouette pass (a unit behind a building or a tree) only works on its own small box, not on screen-sized canvases (checked on the scratch canvases).
  - no page errors.
On a loaded machine (Linux load average > 4: the Spark is shared) the budgets only print a warning, they do not fail; a correctness check never does."""
import argparse, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

PAN = """(N) => { const ts = [], c0 = [camX, camY]; for (let i = 0; i < N; i++) { camX = c0[0] + i * 6; camY = c0[1] + i * 3; const t0 = performance.now(); render(); ts.push(performance.now() - t0); } camX = c0[0]; camY = c0[1]; ts.sort((a, b) => a - b); return { med: ts[N >> 1], p95: ts[Math.floor(N * 0.95)], max: ts[N - 1] }; }"""
FLAT = """(N) => { const ts = []; for (let i = 0; i < N; i++) { const t0 = performance.now(); render(); ts.push(performance.now() - t0); } ts.sort((a, b) => a - b); return { med: ts[N >> 1], p95: ts[Math.floor(N * 0.95)], max: ts[N - 1] }; }"""
SPAWN100 = """() => { const S = PE_WINDOW.state(), h = PE_ROAM.info().home; for (let i = 0; i < 100; i++) { const u = mkUnit(0, i % 3 ? 'swords' : 'vill', 0, 0); units.splice(units.indexOf(u), 1); const gx = h.x - 22 + (i % 10) * 4.4, gy = h.y - 22 + Math.floor(i / 10) * 4.4; u.x = gx; u.y = gy; u.lx = gx; u.ly = gy; u.dx = gx; u.dy = gy; PE_WINDOW.recOf(Math.floor(gx / S.CH) + ',' + Math.floor(gy / S.CH)).units.push(u); } S.dp = null; return 0; }"""


def load():
    try: return os.getloadavg()[0] if sys.platform.startswith("linux") else 0.0
    except OSError: return 0.0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg, soft=False):
        print(("PASS " if ok else ("WARN " if soft else "FAIL ")) + msg)
        if not ok and not soft: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;")
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + "#world"); p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000); p.wait_for_timeout(1500)
        busy = load(); soft = busy > 4
        if soft: print("WARN machine loaded (load average %.1f > 4): the time budgets below only warn" % busy)

        # ---- ghost units: 0 vs 100 sleepers, the home view
        ev("PE_ROAM.teleport(PE_ROAM.info().home.x, PE_ROAM.info().home.y); zoom = 0.6; PE_ROAM.snap()"); p.wait_for_timeout(800)
        ev(FLAT, 5)
        base = min(ev(FLAT, 40)["med"] for _ in range(3))
        ev(SPAWN100); ev("PE_ROAM.ff(3)"); ev(FLAT, 5)
        heavy = min(ev(FLAT, 40)["med"] for _ in range(3))
        print("INFO  ghost units: 0 sleepers %.1f ms, 100 sleepers %.1f ms per frame (median of 40, best of 3)" % (base, heavy))
        check(heavy - base < 20, "100 ghost units add %.1f ms per frame (budget 20)" % (heavy - base), soft)

        # ---- dense city pan at zoom 0.3
        ev("() => { const S = PE_WINDOW.state(), s = S.sites.find(x => x.id === 'fr-paris'); PE_ROAM.teleport(s.gx, s.gy + 3); zoom = 0.3; PE_ROAM.snap(); }"); p.wait_for_timeout(1500)
        scen = ev("buildings.filter(b => b.scenery).length"); check(scen >= 50, "Paris: a dense city in the window (%d scenery buildings, 53 to 59 across runs: the count follows where the 56-tile window lands on the city)" % scen)
        city = min((ev(PAN, 60) for _ in range(3)), key=lambda r: r["med"])
        ev("() => { const S = PE_WINDOW.state(); PE_ROAM.teleport(S.sites[0].gx + 400, S.sites[0].gy + 400); zoom = 0.3; PE_ROAM.snap(); }"); p.wait_for_timeout(1200)
        flat = min((ev(PAN, 60) for _ in range(3)), key=lambda r: r["med"])
        print("INFO  pan at zoom 0.3: Paris median %.1f p95 %.1f max %.1f ms; open country median %.1f ms" % (city["med"], city["p95"], city["max"], flat["med"]))
        check(city["med"] < 20, "dense-city pan at zoom 0.3: median %.1f ms (budget 20)" % city["med"], soft)
        check(city["med"] < flat["med"] * 2.5 + 8, "dense-city pan %.1f ms vs open country %.1f ms in the same run (limit 2.5x + 8)" % (city["med"], flat["med"]), soft)

        # ---- the silhouette scratch canvases stay small (they used to be as big as the screen)
        sz = ev("() => { const c = [...document.querySelectorAll('canvas')]; return typeof silC === 'object' ? [silC.width * silC.height, cv.width * cv.height] : null; }")
        if sz: check(sz[0] <= sz[1] * 0.2, "the silhouette scratch canvas is %d px, the screen %d px (the box of one unit, not the screen)" % (sz[0], sz[1]))
        check(not errors, "no page errors %s" % errors[:2])
        br.close()
    print("\nRESULT %s" % ("FAIL: " + "; ".join(fails) if fails else "ok"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
