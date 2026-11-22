#!/usr/bin/env python3
"""Stills of the game's real title screen with its "Choose your banner" picker (Spark, Playwright WebKit,
540x960 @2x = 1080x1920), for the tie-in beat: one with Scotland (blue, Lion Rampant) selected and one with
England (red, Three Lions) selected, each taken twice so the button's glow can pulse between them.
Usage: capture_start.py GAMEDIR OUTDIR   -> OUTDIR/start_c0_{a,b}.png, start_c1_{a,b}.png
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
G, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
INIT = "localStorage.setItem('pe_tutorial_done','1'); localStorage.setItem('pe_intro_seen','1'); localStorage.setItem('pe_tut_voice','off'); localStorage.setItem('pe_side','0');"
with sync_playwright() as p:
    b = p.webkit.launch()
    ctx = b.new_context(viewport={"width": 540, "height": 960}, device_scale_factor=2, is_mobile=False, has_touch=True)
    ctx.add_init_script(INIT)
    pg = ctx.new_page(); pg.set_default_timeout(120000)
    pg.on("pageerror", lambda e: print("pageerror:", str(e)[:300]))
    pg.goto("file://" + os.path.join(os.path.abspath(G), "index.html"))
    pg.wait_for_timeout(2500)
    pg.evaluate("document.getElementById('introOv') && (document.getElementById('introOv').style.display='none')")
    pg.wait_for_timeout(2500)
    for c in (0, 1):
        pg.click(f'.sideBtn[data-c="{c}"]', force=True)
        pg.wait_for_timeout(300)
        for k, wait in (("a", 0), ("b", 550)):
            pg.wait_for_timeout(wait)
            pg.screenshot(path=os.path.join(OUT, f"start_c{c}_{k}.png"))
            print("shot", c, k, flush=True)
    b.close()
