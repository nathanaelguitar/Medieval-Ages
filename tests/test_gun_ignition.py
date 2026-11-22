#!/usr/bin/env python3
"""The Conquistador's hand cannon fires in two beats: the priming powder catches (gunIgnite: flash and hiss), and GUN_LAG (0.26 s) later the ball,
report, smoke and recoil follow (gunFire -> spawnArrow 'shot' + gunShot). Headless WebKit against file://.
    python3 tests/test_gun_ignition.py [--browser webkit|chromium]
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, PLACE, STEP, open_game, train, fight_setup


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        page = open_game(ctx, "spa", "fra", errors, "#menu")
        run(page, SETUP, ["spa", "fra", 6])
        sid = run(page, PLACE, 0)
        castle = run(page, "((team)=>{const tc=buildings.find(b=>b.team===team&&b.type==='tc');for(let r=6;r<16;r++)for(let a=0;a<24;a++){const tx=Math.round(tc.cx+Math.cos(a/24*6.283)*r-2.5),ty=Math.round(tc.cy+Math.sin(a/24*6.283)*r-2.5);if(canPlace(tx,ty,5)){return mkBuilding(team,'castle',tx,ty,true).id}}return null})", 0)
        train(page, castle, "mhc")
        run(page, STEP, 28)
        ids = run(page, "units.filter(u=>u.team===0&&u.type==='mhc').map(u=>u.id)")
        check(len(ids) == 1, "trained a Conquistador")
        uid = ids[0]
        fs = fight_setup(page, uid, dist=3.8, n=2)
        run(page, """(() => { window.__ev = []; const gi = gunIgnite, gs = gunShot; gunIgnite = function(u, c){ window.__ev.push(['ignite', time]); return gi(u, c) };
            gunShot = function(u, c){ window.__ev.push(['bang', time]); return gs(u, c) }; })()""")
        for _ in range(260):
            run(page, STEP, 0.034)
        ev = run(page, "window.__ev")
        ig = [t for k, t in ev if k == "ignite"]; bg = [t for k, t in ev if k == "bang"]
        check(len(ig) >= 2 and len(bg) >= 2, f"fired at least twice (ignitions {len(ig)}, bangs {len(bg)})")
        gaps = [round(b - i, 3) for i, b in zip(ig, bg)]
        check(all(0.24 <= g <= 0.32 for g in gaps), f"each bang follows its ignition by about 0.26 s: {gaps}")
        check(all(i < b for i, b in zip(ig, bg)), "ignition always comes before the bang")
        hp = run(page, "((ids)=>ids.map(id=>{const f=units.find(u=>u.id===id);return f?f.hp:-1}))", fs["foes"])
        check(min(hp) < 100, f"the delayed ball still hits (foe hp {hp})")
        page.close(); br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
