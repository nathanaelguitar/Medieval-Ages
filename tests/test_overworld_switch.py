#!/usr/bin/env python3
"""Holding the title for 2 s on the main menu toggles the hidden World card (for testing on a phone). Headless WebKit against file://."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

def main():
    fails = []
    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = pw.webkit.launch(); ctx = br.new_context(viewport={"width": 900, "height": 420}); p = ctx.new_page()
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#menu"); p.wait_for_timeout(2000)
        check(p.evaluate("!document.getElementById('mmWorld')"), "no World card by default")
        p.evaluate("document.querySelector('#startOv .title').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}))")
        p.wait_for_timeout(500)
        p.evaluate("document.querySelector('#startOv .title').dispatchEvent(new PointerEvent('pointerup',{bubbles:true}))")
        p.wait_for_timeout(2300)
        check(p.evaluate("localStorage.getItem('pe_world')") is None, "a short press does nothing")
        p.evaluate("document.querySelector('#startOv .title').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}))")
        p.wait_for_timeout(3500)
        check(p.evaluate("localStorage.getItem('pe_world')") == "1", "a 2 s hold turns the flag on and reloads")
        check(p.evaluate("!!document.getElementById('mmWorld')"), "the World card is there after the reload")
        p.evaluate("document.querySelector('#startOv .title').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}))")
        p.wait_for_timeout(3500)
        check(p.evaluate("localStorage.getItem('pe_world')") is None and p.evaluate("!document.getElementById('mmWorld')"), "holding again turns it off")
        br.close()
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
