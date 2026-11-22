#!/usr/bin/env python3
"""Dev probe (not a regression test): screenshot sample units in candidate team tints against the foe colour, for the civ banner/tint pick.
    python3 tests/banner_tint_probe.py civ foe name=#fill,name=#fill,... [--out DIR]
Team 0 gets the candidate tint (runtime mask tint, like PE_HRE.setTint), team 1 the opposite default colour. Headless WebKit against file://."""
import sys, os
from pathlib import Path
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()
civ, foe, cands = sys.argv[1], sys.argv[2], sys.argv[3]
out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "/tmp/ow_preview"
os.makedirs(out, exist_ok=True)
with sync_playwright() as pw:
    br = pw.webkit.launch(); ctx = br.new_context(viewport={"width": 1280, "height": 720}); p = ctx.new_page()
    p.on("pageerror", lambda e: None)
    p.add_init_script("try{localStorage.setItem('pe_civ','%s');localStorage.setItem('pe_foe','%s');localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;" % (civ, foe))
    p.goto(URL); p.wait_for_timeout(2500)
    p.evaluate("(() => { document.getElementById('startBtn').click(); paused = true; })()")
    p.wait_for_timeout(800)
    for c in cands.split(","):
        name, fill = c.split("=")
        p.evaluate("""(([name, fill]) => {
          if (name !== 'blue' && name !== 'red') TINT_FILL[name] = fill; TEAM_COL[0] = name; TEAM_COL[1] = (name === 'red' ? 'blue' : 'red');
          const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
          let x0 = null, y0 = null;
          for (let r = 8; r < 30 && x0 === null; r++) for (let a = 0; a < 32; a++) {
            const x = tc.cx + Math.cos(a / 32 * 6.283) * r, y = tc.cy + Math.sin(a / 32 * 6.283) * r; let ok = true;
            for (let j = -2; j <= 6 && ok; j++) for (let i = -2; i <= 8 && ok; i++) if (!passable(Math.floor(x + i), Math.floor(y + j), 0)) ok = false;
            if (ok) { x0 = x; y0 = y; break; }
          }
          window.__ids = (window.__ids || []);
          units = units.filter(u => !window.__ids.includes(u.id)); window.__ids = [];
          const mk = (team, t, x, y) => { const u = mkUnit(team, t, x, y); u.hold = true; u.cd = 1e9; u.order = {type: 'idle'}; u.dir = team ? 5 : 1; window.__ids.push(u.id); return u };
          mk(0, 'swords', x0, y0); mk(0, 'swords', x0, y0 + 1.1); mk(0, 'archer', x0 + 1.1, y0); mk(0, 'archer', x0 + 1.1, y0 + 1.1);
          mk(1, 'swords', x0 + 4, y0); mk(1, 'swords', x0 + 4, y0 + 1.1); mk(1, 'archer', x0 + 5.1, y0); mk(1, 'archer', x0 + 5.1, y0 + 1.1);
          const l = units.filter(u => window.__ids.includes(u.id)); selection = []; zoom = 3.6; centreOn(l); followMute = 99;
          const k = document.getElementById('keyCard'); if (k) k.hidden = true; const b = document.getElementById('ageBanner'); if (b) b.classList.remove('in');
        })""", [name, fill])
        p.wait_for_timeout(2500)
        p.screenshot(path=os.path.join(out, "banner_tint_%s_%s.png" % (civ, name)))
        print("shot", name)
    br.close()
