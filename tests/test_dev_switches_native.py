#!/usr/bin/env python3
"""NO DEVELOPER SWITCH IN THE NATIVE APPS (docs/PRODUCTION_READINESS.md section 5/6). Headless WebKit against file://.

    python3 tests/test_dev_switches_native.py

The iPhone, Mac and Android shells all load the game from file:// (or the Android asset host) and inject `window.OE_NATIVE_INTRO` at document start.
The developer switches (?fresh ?cheat ?spawn= ?spawnfoe= #sandbox, docs/DEV_SWITCHES.md) are allowed on file:// for the rigs, so with that shell flag set they must
do NOTHING even if a URL carrying them were somehow loaded (no app has a URL scheme, universal link or navigation entry that could, but the guard must not depend on that).
Control: without the flag the same URLs still work (the rigs keep their switches)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

BASE = "window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_save_v1:marker','keepme');localStorage.setItem('pe_roam_v1:marker','keepme')}catch(_){};"
FLAGS = {"iOS/Mac/Android shell (OE_NATIVE_INTRO)": "window.OE_NATIVE_INTRO=true;", "Mac (OE_MAC)": "window.OE_MAC=true;", "Android (OEAndroid)": "window.OEAndroid={};"}


# The ?cheat top-up is a 400 ms interval, but the game's own frame loop can hold the main thread for
# most of a second on a loaded machine (measured 1.5 s from the write to the top-up on the Spark), so
# "it happened" waits for it and "it must not happen" waits well past one interval before deciding.
STILL = 3000


def topped(p, ms=15000):
    try: p.wait_for_function("res[0].w === 99999", timeout=ms); return True
    except Exception: return False


def main():
    fails = []
    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = pw.webkit.launch()
        def page(init, url):
            ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page(); errs = []
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errs.append(str(e)[:160]))
            p.add_init_script(BASE + init); p.goto(url); p.wait_for_timeout(1800); return ctx, p, errs
        # control: the rigs keep their switches
        ctx, p, errs = page("", URL + "?fresh&cheat&spawn=monk#menu")
        check(p.evaluate("localStorage.getItem('pe_save_v1:marker')") is None and p.evaluate("typeof PE_DEVSPAWN") == "object", "control (no shell flag): ?fresh wipes the save keys and ?spawn loads devspawn.js")
        p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=120000); p.evaluate("res[0].w = 10; PE_ROAM.ff(4)")
        check(topped(p), "control (no shell flag): ?cheat tops the stock up (the test can fail)")
        ctx.close()
        for name, flag in FLAGS.items():
            ctx, p, errs = page(flag, URL + "?fresh&cheat&spawn=monk&spawnfoe=berserker#menu")
            check(p.evaluate("localStorage.getItem('pe_save_v1:marker')") == "keepme" and p.evaluate("localStorage.getItem('pe_roam_v1:marker')") == "keepme", "%s: ?fresh wipes nothing" % name)
            check(p.evaluate("typeof PE_DEVSPAWN") == "undefined" and p.evaluate("!document.querySelector('script[src=\"devspawn.js\"]')"), "%s: ?spawn does not load devspawn.js" % name)
            p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=120000); p.evaluate("res[0].w = 10; res[0].f = 10; PE_ROAM.ff(4)"); p.wait_for_timeout(STILL)
            check(p.evaluate("res[0].w < 99999 && res[0].f < 99999"), "%s: ?cheat does not top the stock up (wood %s)" % (name, p.evaluate("res[0].w")))
            ctx.close()
            ctx, p, errs = page(flag, URL + "#sandbox=fra"); p.wait_for_timeout(2500)
            check(p.evaluate("typeof started === 'undefined' || !started"), "%s: #sandbox does not start a sandbox match" % name)
            check(not errs, "%s: no page errors %s" % (name, errs[:2])); ctx.close()
        br.close()
    print("FAILED %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
