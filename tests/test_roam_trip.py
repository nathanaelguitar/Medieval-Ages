#!/usr/bin/env python3
"""A gatherer far from his sleeping Town Center does not go idle: he makes the round trip abstractly, the load is credited and he keeps gathering.
Headless WebKit.  python3 tests/test_roam_trip.py"""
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
        p.evaluate("PE_ROAM.go(PE_ROAM.info().group.gx + 90, PE_ROAM.info().group.gy)")
        for _ in range(8): p.evaluate("PE_ROAM.ff(300)")
        check(not p.evaluate("buildings.some(b => b.team === 0 && b.type === 'tc')"), "the Town Center is asleep (not in the window)")
        setup = p.evaluate("""(() => { const u = units.find(x => x.team === 0 && x.type === 'vill' && !x.dead); const r = findResByKind('tree', u.x, u.y, 40);
            if (!r) return null; setGather(u, r); u.carry = GATHER_CARRY; u.order.phase = 'ret'; u.path = null; window.__vid = u.id; window.__w0 = res[0].w; return { id: u.id, carry: u.carry } })()""")
        check(setup is not None, "a villager is gathering a tree far from home with a full load")
        p.evaluate("PE_ROAM.ff(200)")
        st = p.evaluate("(() => { const u = units.find(x => x.id === window.__vid); return { type: u.order.type, trip: !!u.order.trip, d: u.order.trip && u.order.trip.d } })()")
        check(st["type"] == "gather" and st["trip"], f"he did not go idle: he is on the trip home ({st})")
        p.evaluate("PE_ROAM.ff(%d)" % int(st["d"] / 1.8 * 2 / 0.05 + 400))
        st2 = p.evaluate("(() => { const u = units.find(x => x.id === window.__vid); return { type: u.order.type, trip: !!u.order.trip, w: res[0].w - window.__w0, carry: u.carry } })()")
        check(st2["w"] > 0, f"the load was credited to the stock (+{st2['w']} wood)")
        check(st2["type"] == "gather", f"he is still gathering after the trip ({st2})")
        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
main()
