#!/usr/bin/env python3
"""Headless dry run of a springald scene (no screenshots): the scene's setup, after_warm and events, stepped at 30 fps,
printing a census every second (springalds, crossbowmen, TC hp, bolt hits). Usage: sim_spr.py SCENE [SECONDS] [--js 'overrides']
Run where capture_spr.py runs (Spark, Playwright WebKit), with the same --game."""
import argparse, os, sys
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); PROMO = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, PROMO)
import capture_init
capture_init.INIT += "\nlocalStorage.setItem('pe_civ','sco'); localStorage.setItem('pe_foe','fra'); localStorage.setItem('pe_side','0');\n"
from scenes import SCENES, COMMON_JS
import scenes_spr  # noqa: F401
ap = argparse.ArgumentParser(); ap.add_argument("scene"); ap.add_argument("secs", type=float, nargs="?", default=30)
ap.add_argument("--js", default=""); ap.add_argument("--dump", default=""); ap.add_argument("--game", default=os.path.expanduser("~/medieval/promo_springald/ios/WebGame"))
a = ap.parse_args(); S = SCENES[a.scene]
CENSUS = """(() => { const S = units.filter(u => !u.dead && u.type === 'springald').length, X = units.filter(u => !u.dead && u.team === 1 && u.type === 'archer').length;
  const tc = window.__rtc; return `S ${S}  X ${X}  TC ${tc ? (tc.dead ? 'DEAD' : Math.round(tc.hp) + ' fl ' + (tc.flash||0).toFixed(3) + ' n ' + buildings.filter(b=>b.type==='tc').length) : '-'}  bolts ${BOLT.hits}  over ${over}`; })()"""
with sync_playwright() as p:
    b = p.webkit.launch(); ctx = b.new_context(viewport={"width": 540, "height": 960}, device_scale_factor=1)
    ctx.add_init_script(capture_init.INIT); pg = ctx.new_page()
    pg.on("pageerror", lambda e: print("pageerror:", str(e)[:300]))
    pg.goto("file://" + os.path.join(a.game, "index.html")); pg.wait_for_timeout(1500)
    pg.evaluate("document.getElementById('introOv') && (document.getElementById('introOv').style.display='none')")
    pg.click("#startBtn", force=True); pg.evaluate("window.__step(2, 33.33)"); pg.evaluate(COMMON_JS)
    if a.js: pg.evaluate(a.js)
    pg.evaluate(S["setup"]); print("setup:", pg.evaluate(CENSUS), "civs", pg.evaluate("TEAM_CIV.join('/')+' '+TEAM_COL.join('/')+' '+uname('archer',1)+' rng '+urng(units.find(u=>u.team===1&&u.type==='archer')||{type:'archer',team:1})"))
    pg.evaluate(f"window.__step({int(S.get('warm', 1) * 30)}, 33.333)")
    if S.get("after_warm"): pg.evaluate(S["after_warm"])
    ev = {int(round(t * 30)): js for t, js in S.get("events", [])}
    sp = S.get("speed", 1)
    for f in range(int(a.secs * 30)):
        if f in ev: pg.evaluate(ev[f])
        if S.get("cam"): pg.evaluate(f"(f=>{{ {S['cam']} }})({f / 30})")
        pg.evaluate(f"window.__step({sp}, 33.333)")
        if f % 30 == 29: print(f"t {(f+1)/30:5.1f}  {pg.evaluate(CENSUS)}", flush=True)
    if a.dump: print(pg.evaluate(a.dump))
    b.close()
