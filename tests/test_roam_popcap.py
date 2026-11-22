#!/usr/bin/env python3
"""The open-world population ceiling is 200 (tunable PE_OW.econ.tune.popMax); a skirmish stays at 60. Headless WebKit.  python3 tests/test_roam_popcap.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

def main():
    errors, fails = [], []
    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = pw.webkit.launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','fra');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#world"); p.wait_for_timeout(1800)
        p.evaluate("PE_ROAM.begin()"); p.wait_for_timeout(2500)
        check(p.evaluate("popCap[0]") == 10, "a fresh start: the Town Center gives 5 and the starting House 5 more")
        n = p.evaluate("""(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); let n = 0;
            for (let r = 4; r < 28 && n < 45; r++) for (let a = 0; a < 40 && n < 45; a++) { const tx = Math.round(tc.cx + Math.cos(a / 40 * 6.283) * r * 1.1), ty = Math.round(tc.cy + Math.sin(a / 40 * 6.283) * r * 1.1);
              if (canPlace(tx, ty, 2)) { mkBuilding(0, 'house', tx, ty, true); n++ } } recalcPop(); return n })()""")
        cap = p.evaluate("popCap[0]")
        check(n >= 30 and cap == min(10 + 5 * n, 200), f"{n} houses lift the cap to {cap} (10 + 5 each), far past the old 60")
        p.evaluate("PE_OW.econ.tune.popMax = 300; recalcPop()")
        p.evaluate("(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); for (let r = 4; r < 40; r++) for (let a = 0; a < 60; a++) { const tx = Math.round(tc.cx + Math.cos(a / 60 * 6.283) * r), ty = Math.round(tc.cy + Math.sin(a / 60 * 6.283) * r); if (canPlace(tx, ty, 2)) mkBuilding(0, 'house', tx, ty, true) } recalcPop() })()")
        check(p.evaluate("popCap[0]") <= 300 and p.evaluate("popCap[0]") > 200, f"popMax 300 is honoured ({p.evaluate('popCap[0]')})")
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
