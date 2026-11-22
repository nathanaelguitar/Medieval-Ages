#!/usr/bin/env python3
"""LONG-SESSION SOAK (docs/PRODUCTION_READINESS.md section 1). Plays a fighting skirmish for N game-minutes at accelerated speed (update() at 30 Hz
in a tight loop, render() every 4th step so the renderer's caches, tints and particle code run) and samples what grows:
the world arrays (units, buildings, arrows, parts, texts, stains, corpses, standardHits), the decoded-frame cache (PE_FRAMES), the tint patches (TSTAT),
live event listeners (addEventListener minus removeEventListener, wrapped at page start), live intervals, canvases created, DOM nodes, localStorage bytes
and, on Chromium only, the JS heap (performance.memory; WebKit has none, so the array and listener counts are the WebKit-side proxy).

    python3 tests/soak_session.py [--minutes 60] [--browser webkit|chromium] [--sample 5] [--out soak.json] [--quick]

--quick = 6 game-minutes, sample every 2 (a CI smoke). Exit 1 when a budget is broken: an array past its cap, listeners growing by more than 30 over the
run, DOM nodes by more than 300, intervals by more than 6, frame cache over FRAME_CAP, JS heap (Chromium) growing by more than 150 MB between the 25% sample and the end.
Linux WebKit numbers are a PROXY for the iPhone: they say a count grows, not what iOS would do with it."""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL, SETUP, STEP

INIT = """(() => {
  const add = EventTarget.prototype.addEventListener, rem = EventTarget.prototype.removeEventListener; window.__L = 0;
  EventTarget.prototype.addEventListener = function (t, f, o) { window.__L++; return add.call(this, t, f, o); };
  EventTarget.prototype.removeEventListener = function (t, f, o) { window.__L--; return rem.call(this, t, f, o); };
  const si = window.setInterval, ci = window.clearInterval; window.__I = new Set();
  window.setInterval = function (f, d) { const id = si.apply(window, arguments); window.__I.add(id); return id; };
  window.clearInterval = function (id) { window.__I.delete(id); return ci.call(window, id); };
  const ce = document.createElement.bind(document); window.__C = 0;
  document.createElement = function (n) { if (String(n).toLowerCase() === 'canvas') window.__C++; return ce(n); };
})();"""
SAMPLE = """() => { let ls = 0; try { for (let i = 0; i < localStorage.length; i++) ls += (localStorage.getItem(localStorage.key(i)) || '').length; } catch (_) {}
  const f = window.PE_FRAMES ? PE_FRAMES() : {}, t = window.PE_TINT ? PE_TINT.stats() : {}; const m = performance.memory;
  return { t: Math.round(time), units: units.length, bld: buildings.length, arrows: arrows.length, parts: parts.length, texts: texts.length, stains: stains.length, corpses: corpses.length,
    sh: typeof standardHits !== 'undefined' ? standardHits.length : 0, frameMB: f.mb, clips: f.clips, cap: f.cap, drops: f.drops, loads: f.loads, tintMB: t.mb, patches: t.patches,
    listeners: window.__L, intervals: window.__I.size, canvases: window.__C, domNodes: document.getElementsByTagName('*').length, lsKB: Math.round(ls / 1024),
    heapMB: m ? Math.round(m.usedJSHeapSize / 1048576) : null }; }"""
# keep both sides fighting: the player's army stands at its Town Center, the AI (level 7) keeps attacking, dead units are replaced so the fight never ends
FEED = """() => { for (const k of ['w','f','g','s']) { res[0][k] = 5000; res[1][k] = 5000; } popCap[0] = popCap[1] = 200;
  const mine = buildings.filter(b => b.team === 0 && b.done), tc = buildings.find(b => b.team === 0 && b.type === 'tc'); if (!tc) return 0;
  const have = units.filter(u => u.team === 0 && u.type !== 'vill').length;
  for (let i = have; i < 24; i++) { try { mkUnit(0, i % 3 ? 'swords' : 'archer', tc.cx + 4 + (i % 6), tc.cy + 4 + Math.floor(i / 6)); } catch (_) {} }
  return units.length; }"""
BUDGET = {"arrows": 600, "parts": 4000, "texts": 300, "stains": 3000, "corpses": 600, "sh": 400}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--minutes", type=float, default=60); ap.add_argument("--browser", default="webkit"); ap.add_argument("--sample", type=float, default=5)
    ap.add_argument("--out", default=""); ap.add_argument("--quick", action="store_true"); a = ap.parse_args()
    if a.quick: a.minutes, a.sample = 6, 2
    errors, rows, fails = [], [], []
    with sync_playwright() as pw:
        args = ["--enable-precise-memory-info", "--js-flags=--expose-gc"] if a.browser == "chromium" else []
        br = getattr(pw, a.browser).launch(args=args) if args else getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)[:200]))
        p.add_init_script(INIT)
        p.add_init_script("try{localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#menu"); p.wait_for_timeout(2500)
        p.evaluate(SETUP, ["sco", "eng", 7]); p.evaluate("paused = false; 0")
        total = int(a.minutes * 60); step = int(a.sample * 60); done = 0; t0 = time.time()
        rows.append(p.evaluate(SAMPLE))
        while done < total:
            chunk = min(step, total - done)
            # 30 Hz updates, a render every 4th step, the fight kept alive every 10 game seconds
            p.evaluate("""([secs, feed, ]) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { time += dt; update(dt); if (i % 4 === 0) render(); if (i % 300 === 0) (new Function('return ' + feed))()(); } return time; }""", [chunk, FEED])
            done += chunk; r = p.evaluate(SAMPLE); r["wall"] = round(time.time() - t0); rows.append(r)
            print("t=%4ds units %3d arrows %3d parts %4d texts %3d stains %4d corpses %3d | frames %s MB/%s | L %s I %s C %s dom %s ls %sKB heap %s | wall %ds" % (
                r["t"], r["units"], r["arrows"], r["parts"], r["texts"], r["stains"], r["corpses"], r["frameMB"], r["cap"], r["listeners"], r["intervals"], r["canvases"], r["domNodes"], r["lsKB"], r["heapMB"], r["wall"]), flush=True)
        br.close()
    first, last = rows[1] if len(rows) > 1 else rows[0], rows[-1]
    for k, cap in BUDGET.items():
        mx = max(r[k] for r in rows)
        if mx > cap: fails.append("%s peaked at %d (budget %d)" % (k, mx, cap))
    if last["listeners"] - first["listeners"] > 30: fails.append("listeners grew %d -> %d" % (first["listeners"], last["listeners"]))
    if last["domNodes"] - first["domNodes"] > 300: fails.append("DOM nodes grew %d -> %d" % (first["domNodes"], last["domNodes"]))
    if last["intervals"] - first["intervals"] > 6: fails.append("intervals grew %d -> %d" % (first["intervals"], last["intervals"]))
    if (last.get("frameMB") or 0) > (last.get("cap") or 1e9) * 1.05: fails.append("frame cache %s MB over cap %s" % (last["frameMB"], last["cap"]))
    q = rows[max(1, len(rows) // 4)]
    if last["heapMB"] is not None and q["heapMB"] is not None and last["heapMB"] - q["heapMB"] > 150: fails.append("JS heap grew %d -> %d MB" % (q["heapMB"], last["heapMB"]))
    if errors: fails.append("page errors: %s" % errors[:3])
    if a.out: json.dump({"args": vars(a), "rows": rows, "fails": fails}, open(a.out, "w"), indent=1)
    print("SOAK %s: %d game-minutes, %d samples" % ("FAIL: " + "; ".join(fails) if fails else "PASS", a.minutes, len(rows)))
    sys.exit(1 if fails else 0)


main()
