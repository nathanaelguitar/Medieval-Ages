#!/usr/bin/env python3
"""The OLD canvas trebuchet in the game (drawTreb, before the baked set), next to a ram, a mangonel, a springald and a man-at-arms: /tmp/ow_preview/trebuchet_before_canvas.png
    python3 art/source/trebuchet/shot_before.py --out /tmp/ow_preview     (run from a tree that has no manifest_trebuchet.js, or with PE_TREB.draw switched off)"""
import argparse, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests"))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL
QUIET = "setInterval(() => { try { units.forEach(u => { if (u.team === 1 && !u.dead && !u.scenery && !u._keep) { u.hp = 0; u.dead = true } }) } catch (_) {} }, 200)"
ap = argparse.ArgumentParser(); ap.add_argument("--out", default="/tmp/ow_preview"); a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as pw:
    br = pw.webkit.launch(); ctx = br.new_context(viewport={"width": 1000, "height": 520}, device_scale_factor=2); p = ctx.new_page(); errs = []
    p.on("pageerror", lambda e: errs.append(str(e))); p.add_init_script(INIT); p.add_init_script(QUIET)
    p.add_init_script("window.addEventListener('load', function () { if (window.PE_TREB) PE_TREB.draw = function () { return false } })")   # the baked set off: the canvas figure
    p.goto(URL + "#world"); p.wait_for_timeout(1200); p.click("#mmWorld")
    p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000); p.wait_for_timeout(800)
    p.evaluate("""(() => { const tc = buildings.find(b => b.type === 'tc' && b.team === 0); const open = (bx, by) => { for (let j = -2; j <= 2; j++) for (let i = -10; i <= 7; i++) if (!passable(Math.floor(bx + i), Math.floor(by + j))) return false; return true };
            let bx = tc.tx + tc.size / 2, by = tc.ty + tc.size / 2, found = false;
            for (let r = 4; r < 40 && !found; r += 2) for (let a = 0; a < 16 && !found; a++) { const x = tc.tx + tc.size / 2 + Math.cos(a * 0.3927) * r, y = tc.ty + tc.size / 2 + Math.sin(a * 0.3927) * r; if (open(x, y)) { bx = x; by = y; found = true } }

        
        for (const u of units) if (u.team === 0 && u.type !== 'vill') u.dead = true;
        const row = [['swords', -8], ['ram', -5.5], ['mangonel', -2.5], ['springald', 0.5], ['treb', 4]];
        window.__row = row.map(([ty, dx]) => { const u = mkUnit(0, ty, bx + dx * 0.55, by - dx * 0.55); u._keep = true; u.hd = 0.3; u.face = 1; return u });
        window.__pin = window.__row.map(u => [u, u.x, u.y]); window.__pinT = setInterval(() => window.__pin.forEach(([u, x, y]) => { u.x = x; u.y = y; u.path = null; u.order = { type: 'idle' }; u.moving = false }), 20); zoom = 1.55; PE_ROAM.snap(); const pts = window.__row.map(u => w2s(u.x, u.y)); camX = pts.reduce((n, q) => n + q[0], 0) / pts.length; camY = pts.reduce((n, q) => n + q[1], 0) / pts.length - 22 })()""")
    p.wait_for_timeout(2500); p.screenshot(path=str(out / "trebuchet_before_canvas.png")); br.close()
print("page errors:", errs[:3])
