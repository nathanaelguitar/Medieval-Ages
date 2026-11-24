#!/usr/bin/env python3
"""Roam long walks: a player command cancels the walk (a build order is not overridden), a walk that makes no progress stops by itself, and the HUD shows
the walk with a Stop button. Headless WebKit against file://.  python3 tests/test_roam_goal.py"""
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
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#world"); p.wait_for_timeout(1800)
        p.evaluate("PE_ROAM.begin()"); p.wait_for_timeout(2500)
        info = p.evaluate("PE_ROAM.info()")
        check(info["group"]["n"] == 5, "5 villagers at the start")
        p.evaluate("PE_ROAM.go(PE_ROAM.info().group.gx + 40, PE_ROAM.info().group.gy)")
        p.evaluate("PE_ROAM.ff(20)")
        check(p.evaluate("!!PE_ROAM.info().goal"), "a long walk is under way")
        p.wait_for_timeout(900)
        check(p.evaluate("getComputedStyle(document.getElementById('roamStop')).display") != "none", "the HUD shows a Stop button while walking")
        # a build order given to a villager cancels the walk
        p.evaluate("""(() => { const v = units.find(u => u.team === 0 && u.type === 'vill'); const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
            for (let r = 6; r < 18; r++) for (let a = 0; a < 24; a++) { const tx = Math.round(v.x + Math.cos(a / 24 * 6.283) * r), ty = Math.round(v.y + Math.sin(a / 24 * 6.283) * r);
              if (canPlace(tx, ty, 2)) { res[0].w += 500; const b = mkBuilding(0, 'house', tx, ty, false, DEFS.house.cost); assignBuild(v, b); return } } })()""")
        p.evaluate("PE_ROAM.ff(30)")
        check(p.evaluate("PE_ROAM.info().goal") is None, "a new order cancels the walk (it is not overridden)")
        check(p.evaluate("units.filter(u => u.team === 0 && u.order && u.order.type === 'build').length") >= 1, "the build order is still there")
        # the Stop button
        p.evaluate("(() => { const v = units.find(u => u.team === 0 && u.type === 'vill'); v.order = {type: 'idle'}; })()")
        p.evaluate("PE_ROAM.go(PE_ROAM.info().group.gx - 60, PE_ROAM.info().group.gy + 5)"); p.evaluate("PE_ROAM.ff(10)")
        p.evaluate("document.getElementById('roamStop').dispatchEvent(new MouseEvent('click', {bubbles: true}))")
        check(p.evaluate("PE_ROAM.info().goal") is None, "Stop cancels the walk")
        # no progress: a goal inside the sea / a wall stops by itself
        p.evaluate("window.__fp = findPath; findPath = function () { return null }; 0")      # nothing can path: the group cannot make progress
        p.evaluate("PE_ROAM.go(PE_ROAM.info().group.gx + 80, PE_ROAM.info().group.gy)")
        # the walk only gives up after the 14 s no-progress window, and that window starts once the men stop
        # moving: give it 120 s of game time, and stop as soon as the goal is cleared
        for _ in range(24):
            p.evaluate("PE_ROAM.ff(100)")
            if p.evaluate("PE_ROAM.info().goal") is None: break
        p.evaluate("findPath = window.__fp; 0")
        check(p.evaluate("PE_ROAM.info().goal") is None, "a walk that cannot progress stops by itself")
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
