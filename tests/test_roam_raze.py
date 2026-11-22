#!/usr/bin/env python3
"""Raiding: every enemy building razed pays a little gold (not scenery, not your own). Headless WebKit.  python3 tests/test_roam_raze.py"""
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
        mk = """(type, team, scenery) => { const v = units.find(u => u.team === 0); for (let r = 6; r < 20; r++) for (let a = 0; a < 24; a++) {
            const tx = Math.round(v.x + Math.cos(a / 24 * 6.283) * r), ty = Math.round(v.y + Math.sin(a / 24 * 6.283) * r);
            if (canPlace(tx, ty, DEFS[type].size)) { const b = mkBuilding(team, type, tx, ty, true); if (scenery) b.scenery = true; return b.id } } return -1 }"""
        g0 = p.evaluate("res[0].g")
        bid = p.evaluate("(" + mk + ")('house', 1, false)")
        p.evaluate("(id => { const b = buildings.find(x => x.id === id); b.hp = 0; kill(b); })", bid)
        g1 = p.evaluate("res[0].g")
        check(g1 > g0 and (g1 - g0) % 5 == 0, f"razing an enemy house paid a little gold ({g1 - g0})")
        bid = p.evaluate("(" + mk + ")('barracks', 1, false)")
        p.evaluate("(id => { const b = buildings.find(x => x.id === id); b.hp = 0; kill(b); })", bid)
        g2 = p.evaluate("res[0].g")
        check(g2 - g1 > g1 - g0, f"a barracks pays more than a house ({g2 - g1} vs {g1 - g0})")
        bid = p.evaluate("(" + mk + ")('house', 1, true)")
        p.evaluate("(id => { const b = buildings.find(x => x.id === id); b.hp = 0; kill(b); })", bid)
        check(p.evaluate("res[0].g") == g2, "scenery (a neutral city) pays nothing")
        bid = p.evaluate("(" + mk + ")('house', 0, false)")
        p.evaluate("(id => { const b = buildings.find(x => x.id === id); b.hp = 0; kill(b); })", bid)
        check(p.evaluate("res[0].g") == g2, "losing your own building pays nothing")
        check(p.evaluate("PE_ROAM.razed") == 2, "two buildings razed counted")
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
