#!/usr/bin/env python3
"""In-game QA shots of the trebuchet (Playwright WebKit, file://): the lineup next to the ram, the mangonel, the springald and a man-at-arms for scale,
the old canvas figure (the fallback path) next to the new set, and the engine firing at a target.

    python3 art/source/trebuchet/qa_ingame.py --out /tmp/ow_preview
Writes trebuchet_lineup.png, trebuchet_before.png, trebuchet_ingame.png (all 2x, zoomed on the engines).
"""
import argparse, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests"))
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

QUIET = "setInterval(() => { try { units.forEach(u => { if (u.team === 1 && !u.dead && !u.scenery && !u._dev && !u._keep) { u.hp = 0; u.dead = true } }) } catch (_) {} }, 200)"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="/tmp/ow_preview"); ap.add_argument("--browser", default="webkit")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1000, "height": 520}, device_scale_factor=2)
        p = ctx.new_page(); p.on("pageerror", lambda e: errors.append(str(e)))
        p.add_init_script(INIT); p.add_init_script(QUIET)
        p.goto(URL + "?spawn=treb#world"); p.wait_for_timeout(1200); p.click("#mmWorld")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000); p.wait_for_timeout(800)
        p.wait_for_function("PE_DEVSPAWN.spawned > 0", timeout=30000)
        p.evaluate("""(() => { const t = units.find(x => x.type === 'treb' && x.team === 0); window.__t0 = t;
            for (const u of units) if (u !== t && u.team === 0 && u.type !== 'vill') u.dead = true;
            const bx = t.x, by = t.y; const row = [['swords', -9], ['ram', -5.5], ['mangonel', -2.5], ['springald', 0.5]];
            window.__row = row.map(([ty, dx]) => { const u = mkUnit(0, ty, bx + dx, by + 6 - dx * 0.0); u._keep = true; u.hd = 0.3; return u });
            t.x = bx + 5; t.y = by + 6; t.hd = 0.3; t.moving = false; zoom = 2.6; PE_ROAM.snap();
            const pts = window.__row.concat([t]).map(u => w2s(u.x, u.y)); camX = pts.reduce((n, q) => n + q[0], 0) / pts.length; camY = pts.reduce((n, q) => n + q[1], 0) / pts.length - 22 })()""")
        p.wait_for_timeout(2500)
        p.screenshot(path=str(out / "trebuchet_lineup.png"))
        # the old canvas figure: switch the baked draw off and shoot the same engine
        p.evaluate("window.__realDraw = PE_TREB.draw; PE_TREB.draw = () => false")
        p.wait_for_timeout(500)
        p.screenshot(path=str(out / "trebuchet_before.png"))
        p.evaluate("PE_TREB.draw = window.__realDraw")
        # firing at a target: a foe clump 8 tiles away
        p.evaluate("""(() => { const t = window.__t0; window.__row.forEach(u => u.dead = true); t.x = t.x - 2;
            const foes = [[1, 0], [0, 1], [1, 1]].map(([i, j]) => { const f = mkUnit(1, 'swords', t.x - 8 + i * 0.7, t.y - 8 + j * 0.7); f._keep = true; f.hp = f.maxhp = 400; f.order = { type: 'idle' }; return f });
            t.order = { type: 'attack', target: foes[0], auto: true }; zoom = 2.0; PE_ROAM.snap();
            const pts = [t].concat(foes).map(u => w2s(u.x, u.y)); camX = pts.reduce((n, q) => n + q[0], 0) / pts.length; camY = pts.reduce((n, q) => n + q[1], 0) / pts.length - 20 })()""")
        for i, ms in enumerate([300, 700, 700, 700]):
            p.wait_for_timeout(ms)
            p.screenshot(path=str(out / ("trebuchet_ingame_%d.png" % i)))
        p.screenshot(path=str(out / "trebuchet_ingame.png"))
        br.close()
    print("page errors:", errors[:3]); sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
