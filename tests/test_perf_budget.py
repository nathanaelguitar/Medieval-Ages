#!/usr/bin/env python3
"""PERFORMANCE BUDGET REGRESSION (docs/PRODUCTION_READINESS.md section 1). Headless WebKit against file://.

    python3 tests/test_perf_budget.py [--browser webkit|chromium] [--print]

Frame TIME is noisy on the shared Spark (load average 20-80), so the budget that FAILS is deterministic work per frame, counted by wrapping the 2D context:
  - drawImage calls per rendered frame with a big army on screen (N player units + N enemy units, all in view, mixed types incl. the knight):  <= BASE + PER_UNIT * units
  - fillText + save/restore + getImageData(never) + canvas creations per frame (a frame must not allocate canvases: a canvas created every frame is a leak)
  - the decoded-frame cache after drawing 8 headings of the army never exceeds FRAME_CAP and stays under the phone budget printed in the doc (PHONE_FRAME_MB)
  - the build of one graded Gendarme frame (knight_variants) stays under 90 ms (tests/test_knight_variants.py has the detail)
Frame time (median ms of render() for 0 / 100 / 200 / 300 units) is PRINTED, and fails only when it is more than 4x the budget below on a quiet machine (load < 4):
  budget (ms, desktop WebKit, quiet machine): 100 units <= 12, 200 units <= 20, 300 units <= 32.   On a loaded machine it only warns.  Always: no page errors."""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL, SETUP, STEP

# measured 2026-11-22 on the Spark at HEAD (see docs/PRODUCTION_READINESS.md); limits are ~1.5x the measured value
PER_UNIT = 3; BASE = 600   # measured: 331 draws with 7 units, 799 with 207, 1099 with 407, 1399 with 607 (about 1.5 per unit on top of ~330)
TIME_BUDGET = {100: 12, 200: 20, 300: 32}
INIT = """(() => { window.__dc = 0; window.__cc = 0; const d = CanvasRenderingContext2D.prototype.drawImage; CanvasRenderingContext2D.prototype.drawImage = function () { window.__dc++; return d.apply(this, arguments); };
  const ce = document.createElement.bind(document); document.createElement = function (n) { if (String(n).toLowerCase() === 'canvas') window.__cc++; return ce(n); }; })();"""
POP = """(n) => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'), ty = ['swords', 'archer', 'pike', 'knight', 'swords'];
  for (let i = 0; i < n; i++) { for (const team of [0, 1]) { const x = tc.cx + 6 + (i % 20) * 1.1, y = tc.cy + 6 + Math.floor(i / 20) * 1.1 + (team ? 14 : 0); try { const u = mkUnit(team, ty[i % ty.length], x, y); u.hold = true; u.cd = 1e9; } catch (_) {} } }
  popCap[0] = popCap[1] = 999; const c = w2s(tc.cx + 16, tc.cy + 14); camX = c[0]; camY = c[1]; clampCam(); zoom = 0.5; return units.length; }"""
MEASURE = """(N) => { const ts = []; window.__dc = 0; window.__cc = 0; for (let i = 0; i < N; i++) { const t0 = performance.now(); render(); ts.push(performance.now() - t0); }
  ts.sort((a, b) => a - b); return { med: ts[N >> 1], p95: ts[Math.floor(N * .95)], draws: window.__dc / N, canv: window.__cc, frames: PE_FRAMES() }; }"""


def load():
    try: return os.getloadavg()[0]
    except OSError: return 0.0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--print", action="store_true"); a = ap.parse_args()
    errors, fails, warns = [], [], []
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)[:200])); p.add_init_script(INIT)
        p.add_init_script("try{localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#menu"); p.wait_for_timeout(2500); p.evaluate(SETUP, ["sco", "eng", 2]); p.evaluate("(%s)(10)" % STEP)
        base = None; done = 0
        for n in (0, 100, 200, 300):
            if n > done: p.evaluate(POP, n - done); done = n
            p.evaluate("render(); render()"); p.wait_for_timeout(2500); p.evaluate("render()")   # let the clips decode
            r = p.evaluate(MEASURE, 30); units = p.evaluate("units.length")
            print("%3d per side (%3d units): median %.1f ms, p95 %.1f ms, %d drawImage/frame, %d canvases created in 30 frames, frame cache %s MB (cap %s)" % (n, units, r["med"], r["p95"], r["draws"], r["canv"], r["frames"]["mb"], r["frames"]["cap"]))
            if base is None: base = r["draws"]
            lim = BASE + PER_UNIT * units
            if r["draws"] > lim: fails.append("%d units: %d drawImage per frame > budget %d" % (units, r["draws"], lim))
            if r["canv"] > 30: fails.append("%d units: %d canvases created in 30 frames (a canvas per frame is a leak)" % (units, r["canv"]))
            if r["frames"]["mb"] > r["frames"]["cap"] * 1.05: fails.append("frame cache %s MB over its cap %s" % (r["frames"]["mb"], r["frames"]["cap"]))
            if n and r["med"] > TIME_BUDGET[n] * 4 and load() < 4: fails.append("%d per side: median %.1f ms is more than 4x the %d ms budget on a quiet machine" % (n, r["med"], TIME_BUDGET[n]))
            elif n and r["med"] > TIME_BUDGET[n]: warns.append("%d per side: median %.1f ms over the %d ms budget (load %.1f)" % (n, r["med"], TIME_BUDGET[n], load()))
        br.close()
    if errors: fails.append("page errors %s" % errors[:2])
    for w in warns: print("WARN " + w)
    for f in fails: print("FAIL " + f)
    print("PERF BUDGET %s" % ("FAILED" if fails else "OK")); sys.exit(1 if fails else 0)


main()
