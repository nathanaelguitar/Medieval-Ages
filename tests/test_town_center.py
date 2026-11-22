#!/usr/bin/env python3
"""Town Centers can be built from the Castle Age (275 wood + 100 stone); losing the first one is not defeat while another stands; losing the last is.
Headless WebKit against file://. python3 tests/test_town_center.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, STEP, open_game

def main():
    errors, fails = [], []
    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = pw.webkit.launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620})
        p = open_game(ctx, "spa", "fra", errors, "#menu")
        run(p, SETUP, ["spa", "fra", 2])
        check(run(p, "JSON.stringify(DEFS.tc.cost)") == '{"w":275,"s":100}', "Town Center costs 275 wood + 100 stone")
        # Feudal Age: not allowed
        run(p, "AGE[0] = 2; res[0] = {w: 5000, f: 5000, g: 5000, s: 5000}; startPlace('tc'); 0")
        check(run(p, "placing === null"), "Feudal Age: placing a Town Center is refused")
        run(p, "AGE[0] = 3; 0")
        run(p, "(() => { const v = units.find(u => u.team === 0 && u.type === 'vill'); selection.length = 0; selection.push(v); refreshPanel(true); })()")
        has = run(p, "(() => { if (DESK) { bPage = 'eco'; refreshPanel(true) } return [...document.querySelectorAll('button')].some(b => /Town C/.test((b.getAttribute('aria-label') || '') + (b.title || '') + (b.textContent || ''))) })()")
        check(has, "the villager's build bar offers Town Center in the Castle Age")
        w0 = run(p, "res[0].w"); s0 = run(p, "res[0].s")
        n0 = run(p, "buildings.filter(b => b.team === 0 && b.type === 'tc').length")
        run(p, """(() => { startPlace('tc'); const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
           for (let r = 8; r < 20; r++) for (let a = 0; a < 24; a++) { const tx = Math.round(tc.cx + Math.cos(a/24*6.283)*r), ty = Math.round(tc.cy + Math.sin(a/24*6.283)*r);
             if (canPlace(tx, ty, 3)) { tryPlace(tx + 1.5, ty + 1.5); return } } })()""")
        n1 = run(p, "buildings.filter(b => b.team === 0 && b.type === 'tc').length")
        check(n1 == n0 + 1, f"a second Town Center site is placed ({n0} -> {n1})")
        check(run(p, "res[0].w") == w0 - 275 and run(p, "res[0].s") == s0 - 100, "the cost is paid")
        # finish it, then kill the first
        run(p, """(() => { const tcs = buildings.filter(b => b.team === 0 && b.type === 'tc'); const nb = tcs[tcs.length - 1]; nb.done = true; nb.progress = 1; nb.hp = nb.maxhp; recalcPop(); })()""")
        run(p, """(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); tc.hp = 0; tc.dead = true; checkEnd(); })()""")
        check(run(p, "over") is False, "losing the first Town Center is not defeat while another stands")
        run(p, """(() => { for (const b of buildings) if (b.team === 0 && b.type === 'tc' && !b.dead) { b.hp = 0; b.dead = true } checkEnd(); })()""")
        check(run(p, "over") is True, "losing the last Town Center is defeat")
        p.close(); br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
