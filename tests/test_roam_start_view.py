#!/usr/bin/env python3
"""The starting Town Center is always in view (owner rule 2026-11-20): after the first start, a restart (same civ and another civ) and a village
start, in a phone portrait (390x844), phone landscape (844x390) and desktop (1280x720) viewport, the Town Center's screen rectangle lies inside the
canvas, inside the 8% margin, and clear of the HUD (resource bar, minimap, command bar, buttons); it is still there a few seconds later (nothing moves
the camera away). Headless WebKit against file://.  python3 tests/test_roam_start_view.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

VIEWS = [("portrait 390x844", 390, 844), ("landscape 844x390", 844, 390), ("desktop 1280x720", 1280, 720)]
SKIP = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;"

def main():
    errors, fails = [], []
    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = pw.webkit.launch()
        for name, w, h in VIEWS:
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=(w < 900)); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script(SKIP)
            def view(tag, wait=1200):
                p.wait_for_timeout(wait)
                v = p.evaluate("PE_ROAM.tcView()")
                ok = v and v["inside"] and v["margin"] and v["clear"]
                check(bool(ok), "%s, %s: the Town Center is fully in view, inside the margin and clear of the HUD (rect %s, zoom %.2f, hud %d)" % (name, tag, {k: round(x) for k, x in v["rect"].items()} if v else None, v["zoom"] if v else 0, len(v["ui"]) if v else 0))
                return v
            p.goto(URL + "#world"); p.wait_for_timeout(1800)
            p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000)
            view("first start"); p.evaluate("PE_ROAM.ff(10)"); view("after 10 s of play", 100)
            check(p.evaluate("units.filter(u => u.team === 0 && u.type === 'vill').length") == 5, "%s: five villagers beside it" % name)
            p.evaluate("PE_ROAM.restart('sco')"); p.wait_for_function("PE_ROAM.ready && PE_ROAM.active", timeout=60000); view("restart, same civ")
            p.evaluate("PE_ROAM.restart('spa')"); p.wait_for_function("PE_ROAM.ready && PE_ROAM.active && PE_ROAM.civ === 'spa'", timeout=60000); view("restart, picked civ")
            # the helper really recentres: throw the camera far away (and put a villager panel in play), then ask again
            p.evaluate("camX += 3000; camY += 1500; zoom = 1.4; PE_ROAM.camFree = false; 0"); check(not p.evaluate("PE_ROAM.tcView().inside"), "%s: (test setup) the Town Center is off screen" % name)
            p.evaluate("PE_ROAM.ensureTcInView(); 0"); view("recentred by ensureTcInView", 100)
            ctx.close()
        # a village instance
        ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(SKIP)
        p.goto(URL); p.wait_for_timeout(1500)
        r = p.evaluate("PE_VILLAGE.enter({ id: 'sc-stirling', name: 'Stirling', t: 4, civ: 'sco' })")
        p.wait_for_timeout(1200)
        v = p.evaluate("PE_ROAM.tcView()")
        check(bool(r and r.get("ok")) and v and v["inside"] and v["margin"] and v["clear"], "village start (portrait): the Town Center is in view %s %s" % (r, v and v["rect"]))
        ctx.close(); br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
