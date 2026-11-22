#!/usr/bin/env python3
"""Opening the world map from the minimap must not suspend the audio context (the cut sounded like a beep). Headless WebKit.  python3 tests/test_roam_map_audio.py"""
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
        p.evaluate("window.__susp = 0; const o = acSuspend; acSuspend = function () { window.__susp++; return o.apply(this, arguments) }; 0")
        p.evaluate("PE_ROAM.openMap()"); p.wait_for_timeout(900)
        check(p.evaluate("PE_ROAM.mapOpen") is True or p.evaluate("PE_ROAM.info().map") is not False, "the map opened")
        check(p.evaluate("window.__susp") == 0, "opening the map did not suspend the audio")
        check(p.evaluate("paused") is True, "the game is still frozen behind the map")
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
