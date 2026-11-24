#!/usr/bin/env python3
"""HOME VIEW FOG AND GROUND (owner report 2026-11-23, build 16: 'I clicked home, saw a conq there but all the place around him was blurry until I clicked him').
Headless against file://. NOT YET RUN when written (the Spark lane was held): see docs/FOG_NOTES.md for the READY TO TEST block.
    python3 tests/test_roam_fog_home.py [--browser webkit|chromium] [--before]

Setup: a roam start, the group teleported 120 tiles away (the village sleeps), a sleeping soldier placed in its dormant chunk just OUTSIDE the window the Home view will use
(east of home), then the Home button handler (PE_ROAM.homeView) with the camera at zoom 0.5 (the phone). No selection click anywhere. Asserted:
  a. fog: on the first frame after the jump, and again after 1 s of game time, the fog alpha at the soldier and at 50 percent / 80 percent of his sight is ~0 (in sight);
  b. ground: the ghost ground around him is painted on the FIRST frame after the jump, not the blurry overview: PE_ENDLESS.stats.missing == 0 on frame 1 (K.warm*), sharp or soft chunk textures;
     and again at the minimum zoom (0.3), where the same jump needs many more chunk textures;
  c. the same after the soldier is tapped awake (PE_HOME.pull), as the control (the old 'clicked him' behaviour);
  d. the Army button hook (R.snap) and a minimap-style E.lookAt warm the ground too (stats.missing == 0 within 3 frames).
--before: sets K.warmPerFrame/K.warmBudgetMs to the old per-frame budget (2 chunks, 5 ms): check b is expected to FAIL at both zooms (measures the bug).
The jump and the first render are one evaluate: the page's own rAF loop otherwise renders between two evaluate calls and hides the cold textures.
The fog bound is 0.1, not 0.05: the 80 percent ring touches the 3x3 binomial blur of the discovered grid (dd 15/16, alpha 0.97/16 = 0.06 by design);
a sleeper whose sight was not lit would read 0.34 (discovered, out of sight) or 0.9+ (undiscovered)."""
import argparse, math, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

SPAWN = """(g) => {
    const S = PE_WINDOW.state(), u = mkUnit(0, 'swords', 0, 0); units.splice(units.indexOf(u), 1); u.x = g[0]; u.y = g[1]; u.lx = u.x; u.ly = u.y; u.dx = u.x; u.dy = u.y;
    PE_WINDOW.recOf(Math.floor(u.x / S.CH) + ',' + Math.floor(u.y / S.CH)).units.push(u); S.dp = null;
    return { id: u.id, gx: u.x, gy: u.y, sight: sightOf(u) * PE_ENDLESS.K.sightMul };
}"""
PROBE = """(m) => { const out = []; [0, 0.5, 0.8].forEach(k => { let mx = 0; for (let a = 0; a < 8; a++) { const q = PE_ENDLESS.fogAt(m.gx + Math.cos(a * 0.785) * m.sight * k, m.gy + Math.sin(a * 0.785) * m.sight * k); if (q.a > mx) mx = q.a; } out.push(mx); }); return out; }"""
FRAMES = """(n) => { for (let i = 0; i < n; i++) render(); return PE_ENDLESS.stats.missing; }"""
JUMP = """(m) => { PE_ROAM.homeView(); render(); const fog = [];
  [0, 0.5, 0.8].forEach(k => { let mx = 0; for (let a = 0; a < 8; a++) { const q = PE_ENDLESS.fogAt(m.gx + Math.cos(a * 0.785) * m.sight * k, m.gy + Math.sin(a * 0.785) * m.sight * k); if (q.a > mx) mx = q.a; } fog.push(mx); });
  return { miss: PE_ENDLESS.stats.missing, chunks: PE_ENDLESS.stats.chunks, cold: (PE_ENDLESS._list || []).filter(e => !e.tex).length, fog: fog }; }"""
HOOK = """() => { if (!window.__wg) { const E = PE_ENDLESS, o = E.warmGround; window.__wg = 0; E.warmGround = function () { window.__wg++; return o.apply(this, arguments); }; } return window.__wg; }"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--before", action="store_true")
    a = ap.parse_args(); errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','spa');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;")
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + "#world"); p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000); p.wait_for_timeout(1500)
        if a.before: ev("PE_ENDLESS.K.warmPerFrame = 2; PE_ENDLESS.K.warmBudgetMs = 5; 0")
        h = ev("PE_ROAM.info().home")
        ev("(h) => { PE_ROAM.teleport(h.x + 120, h.y); PE_ROAM.ff(8); }", h)
        m = ev(SPAWN, [h["x"] + 51.5, h["y"] + 2])          # outside every chunk-aligned window that holds the home well inside (window <= home + 50)
        ev("PE_ROAM.ff(2); zoom = 0.5; 0")
        j = ev(JUMP, m)                                      # the Home jump, the first render and the fog probe in one task (no rAF frame in between)
        r0 = j['fog']
        check(max(r0) < 0.1, "first frame after Home: fog alpha at the soldier, 50 percent and 80 percent of his sight = %s (want ~0, no selection; the 80 percent ring may sit on the discovery feather)" % r0)
        check(j['miss'] == 0, "the first frame after Home paints every ghost chunk (stats.missing=%s of %s chunks, %s still cold; the blurry overview shows while > 0)" % (j['miss'], j['chunks'], j['cold']))
        ev("PE_ROAM.ff(20); 0"); r1 = ev(PROBE, m)
        check(max(r1) < 0.1, "1 s of game time later: fog alpha %s (still clear, no selection)" % r1)
        ev("zoom = 0.3; 0"); j3 = ev(JUMP, m); ev("zoom = 0.5; 0")
        check(j3['miss'] == 0, "the first frame at the minimum zoom (0.3) paints every ghost chunk (stats.missing=%s of %s chunks, %s still cold)" % (j3['miss'], j3['chunks'], j3['cold']))
        SHARP = """(m) => { const C = PE_WINDOW.state().CH, uk = Math.floor(m.gx / C) + ',' + Math.floor(m.gy / C), list = (PE_ENDLESS._list || []).map(e => ({ k: e.cx + ',' + e.cy, px: e.tex && e.tex.px }));
          const mine = list.filter(e => e.k === uk)[0], others = list.filter(e => e.k !== uk && e.px); return { uk: uk, mine: mine ? mine.px : null, soft: others.filter(e => e.px === PE_ENDLESS.K.px).length, sharp: others.filter(e => e.px === PE_ENDLESS.K.pxHi).length }; }"""
        ev("zoom = 0.3; 0"); ev(JUMP, m); sh = ev(SHARP, m)
        check(sh['mine'] == 8, "zoomed out, the ghost chunk under your own soldier is painted sharp (%s texels/tile, K.pxHi=8) so the ground around him is not the smear (chunk %s)" % (sh['mine'], sh['uk']))
        check(sh['soft'] >= 1, "the empty ghost ground around it keeps the cheap soft texture (%d soft chunks, %d sharp)" % (sh['soft'], sh['sharp']))
        ev("zoom = 0.5; 0")
        ev(HOOK); w0 = ev("window.__wg")
        ev("PE_ROAM.camFree = false; PE_ROAM.snap(); 0"); mA = ev(FRAMES, 3); wS = ev("window.__wg") - w0
        check(wS >= 1, "the Army button hook (snap) calls warmGround (%d call(s))" % wS)
        check(mA == 0, "the Army button hook (snap) paints the ground at the destination within 3 frames (missing=%s)" % mA)
        w1 = ev("window.__wg")
        ev("(h) => PE_ENDLESS.lookAt(h.x, h.y)", h); mL = ev(FRAMES, 3); wL = ev("window.__wg") - w1
        check(wL >= 1, "a lookAt (minimap / scout / raid jump) calls warmGround (%d call(s))" % wL)
        check(mL == 0, "a lookAt (minimap / scout / raid jump) paints the ground within 3 frames (missing=%s)" % mL)
        ev("(id) => { const u = PE_WINDOW.state().dormant; let found = null; u.forEach(r => r.units.forEach(x => { if (x.id === id) found = x; })); if (found && PE_HOME.pull) PE_HOME.pull([found]); return 0; }", m["id"])
        ev("PE_ROAM.ff(10); 0"); r2 = ev(PROBE, m)
        check(max(r2) < 0.1, "control, after the soldier is pulled awake: fog alpha %s" % r2)
        check(not errors, "no page errors %s" % errors[:2])
        br.close()
    print("FAILED %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
