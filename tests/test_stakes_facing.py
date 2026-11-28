#!/usr/bin/env python3
"""Headless WebKit checks for Archer Stakes facing (b.face, DEFS.palisade 'Archer Stakes'), against file:// as the iOS app loads it.

    python3 tests/test_stakes_facing.py [--browser webkit|chromium] [--out /tmp/ow_preview]

Skirmish:
 a. Default: a row drawn and planted without turning faces the nearest enemy (b.face = stakeAutoFace), the ghost shows the arrow.
 b. The R key turns the row to be planted in 45-degree steps from the way it would face by itself (the nearest enemy), Shift+R in 15;
    four facings are planted; b.face is stored exactly, the screenshots stakes_facing_<n>.png show the turned rows.
 c. The mouse wheel turns it (and does not zoom); dragging on the drawn row aims it freely; a tap on the row plants it unturned.
 d. Touch: the Turn stakes button (emulated touch, 45 degrees a tap) and a touch drag on the drawn row.
 e. Gameplay: a horseman riding into the pointed side takes STAKE_DMG, from behind and from the side STAKE_BACK_MUL of it, his charge
    stops in every case, and a stake with no face hurts from every side at full damage.
 f. Save / reload: serialize + hydrate into a fresh page keeps b.face (and old saves without it hydrate to no face).
Campaign (Agincourt, #camp=hyw3eng): a tap on Deploy Stakes plants toward the enemy as before (b.face toward him); dragging off the button
    plants that way with that face (measured from the archer to the pointer, so every direction works).
Roam world: a turned stakes row survives the window asleep and awake (dormant export) with its face, and still hurts by its facing.
Spanish: the new strings. No page errors (but the audio decode error Linux WebKit always raises).
"""
import argparse
import json
import math
import sys
from pathlib import Path

try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from test_mounted_shooters import run, open_game  # noqa: E402
from test_overworld import INIT as OW_INIT  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SAVE_JS = ROOT / "ios" / "WebGame" / "save.js"
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()

SETUP = """(() => {
  document.getElementById('startBtn').click();
  applyLevel(8); advanceAge(0); advanceAge(1);
  res[0] = {w: 5000, f: 5000, g: 5000, s: 5000}; res[1] = {w: 5000, f: 5000, g: 5000, s: 5000};
  popCap[0] = popCap[1] = 200;
  window.__cl = (wx, wy) => { const s = w2s(wx, wy); return [(s[0] - camX) * zoom + cw / 2, (s[1] - camY) * zoom + ch / 2]; };
  // an open square of n x n tiles near the player's Town Center
  window.__open = (n) => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
    for (let r = 7; r < 30; r++) for (let a = 0; a < 48; a++) { const x = Math.round(tc.cx + Math.cos(a / 48 * 6.283) * r), y = Math.round(tc.cy + Math.sin(a / 48 * 6.283) * r);
      if (x > 3 && y > 3 && canPlace(x, y, n)) return [x, y]; } return null; };
  window.__look = (wx, wy, z) => { zoom = z || 2.2; const s = w2s(wx, wy); camX = s[0]; camY = s[1]; followMute = 999; clampCam();
    const k = document.getElementById('keyCard'); if (k) k.hidden = true; const bn = document.getElementById('ageBanner'); if (bn) bn.classList.remove('in'); };
  return true;   // not paused: keys are ignored while paused; the gameplay section pauses itself and steps update()
})()"""

STEP = "((secs) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { time += dt; update(dt); } return time; })"
PLANTED = "(() => buildings.filter(b => b.team === 0 && b.type === 'palisade' && !b.scenery).sort((a, b) => a.id - b.id).map(b => ({id: b.id, tx: b.tx, ty: b.ty, face: b.face === undefined ? null : b.face})))()"


def ang_norm(a):
    a = math.fmod(a, 2 * math.pi)
    if a > math.pi:
        a -= 2 * math.pi
    elif a <= -math.pi:
        a += 2 * math.pi
    return a


def ang_diff(a, b):
    return abs(ang_norm(a - b))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 700}, device_scale_factor=1)
        page = open_game(ctx, "sco", "eng", errors)
        ev = lambda js, arg=None: run(page, js, arg)
        ev(SETUP)

        spot = ev("__open(9)")
        check(spot is not None, f"found open ground {spot}")
        x0, y0 = spot

        def clear_stakes():
            ev("(() => { buildings.filter(b => b.type === 'palisade' && !b.scenery).forEach(b => { b.dead = true; gridBlock(b, false); }); buildings = buildings.filter(b => !b.dead); })()")

        def look(row_y):
            ev("([x, y]) => __look(x, y, 2.2)", [x0 + 1.5, y0 + row_y + 0.5])

        def cl(wx, wy):
            return ev("([x, y]) => __cl(x, y)", [wx, wy])

        def draw_row(row_y, drag=True):
            """press / drag / release with the mouse over three tiles of row y0+row_y"""
            look(row_y)
            ev("startPlace('palisade')")
            sx, sy = cl(x0 + 0.5, y0 + row_y + 0.5)
            ex, ey = cl(x0 + 2.5, y0 + row_y + 0.5)
            page.mouse.move(sx, sy)
            page.mouse.down()
            if drag:
                page.mouse.move((sx + ex) / 2, (sy + ey) / 2, steps=6)
                page.mouse.move(ex, ey, steps=6)
            page.mouse.up()
            page.wait_for_timeout(80)
            return ev("({pend: !!placing.pend, line: placing.line, face: placing.face === undefined ? null : placing.face})")

        # ------------------------------------------------------------------ a. default
        r = draw_row(0)
        check(r["pend"] and r["line"] and r["face"] is None, f"a row drawn by dragging is pending, not turned yet ({r})")
        auto0 = ev("stakeGhostFace(true)")
        check(ev("stakeGhostFace() === stakeAutoFace(stakeRowCentre()[0], stakeRowCentre()[1])"), f"the ghost faces the nearest enemy by default ({auto0:.3f})")
        btn = ev("(() => { const b = document.getElementById('wallRot'); return {hidden: b.hidden, text: b.textContent, title: b.title}; })()")
        check(not btn["hidden"] and "Turn stakes" in btn["text"], f"the placement bar offers the Turn stakes button ({btn})")
        page.keyboard.press("Enter")
        page.wait_for_timeout(100)
        pl = ev(PLANTED)
        check(len(pl) == 3 and all(p["face"] is not None and ang_diff(p["face"], auto0) < 1e-9 for p in pl), f"unturned row: 3 stakes facing the nearest enemy {auto0:.3f} ({pl})")
        page.screenshot(path=str(out / "stakes_facing_0_default.png"))
        clear_stakes()

        # ------------------------------------------------------------------ b. R key, four facings
        shots = []
        for i, (presses, shift) in enumerate([(1, False), (2, False), (4, False), (5, True)]):
            draw_row(0)
            auto = ev("(() => { const c = stakeRowCentre(); return stakeAutoFace(c[0], c[1]); })()")
            for _ in range(presses):
                page.keyboard.press("Shift+r" if shift else "r")
            face = ev("placing.face")
            step = math.pi / 12 if shift else math.pi / 4
            want = ang_norm(auto + presses * step)
            check(face is not None and ang_diff(face, want) < 1e-9, f"R x{presses}{' (Shift, 15 deg)' if shift else ''}: face {face} = auto {auto:.3f} + {presses} steps")
            page.wait_for_timeout(150)
            page.screenshot(path=str(out / f"stakes_facing_{i + 1}.png"))
            page.keyboard.press("Enter")
            page.wait_for_timeout(100)
            pl = ev(PLANTED)
            check(len(pl) == 3 and all(p["face"] is not None and ang_diff(p["face"], face) < 1e-12 for p in pl), f"planted row {i + 1} stores b.face = {face:.3f}")
            # finish the sites and photograph the planted row
            ev("buildings.filter(b => b.type === 'palisade' && !b.scenery).forEach(b => { b.done = true; b.progress = 1; b.hp = b.maxhp; })")
            look(0)
            page.wait_for_timeout(250)
            page.screenshot(path=str(out / f"stakes_facing_{i + 1}_planted.png"))
            shots.append(face)
            if i < 3:
                clear_stakes()
        check(len({round(f, 3) for f in shots}) == 4, "four distinct facings planted")
        # the turned stakes keep their face on screen: draw a frame with the last row selected, no errors
        ev("selection = buildings.filter(b => b.type === 'palisade' && !b.scenery)")
        look(0)
        page.wait_for_timeout(200)
        page.screenshot(path=str(out / "stakes_facing_planted.png"))
        ev("selection = []")
        clear_stakes()

        # ------------------------------------------------------------------ c. wheel, drag, tap
        draw_row(0)
        # hold the world still for this section: the nearest enemy is recomputed at each turn and plant, and a
        # building finishing elsewhere during a check would move it between the reading and the assertion below
        ev("paused = true")
        z0 = ev("zoom")
        sx, sy = cl(x0 + 1.5, y0 + 0.5)
        page.mouse.move(sx, sy)
        auto = ev("(() => { const c = stakeRowCentre(); return stakeAutoFace(c[0], c[1]); })()")
        page.mouse.wheel(0, 100)
        page.wait_for_timeout(150)
        f1 = ev("placing.face")
        page.mouse.wheel(0, -100)
        page.wait_for_timeout(150)
        page.mouse.wheel(0, -100)
        page.wait_for_timeout(150)
        f2 = ev("placing.face")
        check(f1 is not None and ang_diff(f1, auto + math.pi / 4) < 1e-9 and ang_diff(f2, auto - math.pi / 4) < 1e-9 and abs(ev("zoom") - z0) < 1e-9,
              f"wheel down +45, up -45 twice, no zoom (auto {auto:.3f}: {f1:.3f}, {f2:.3f}, zoom {ev('zoom')})")
        # drag on the drawn row aims it: toward screen right-down-ish, then straight up the screen
        for tgt in [(90, 30), (-20, -110), (-100, 0)]:
            sx, sy = cl(x0 + 1.5, y0 + 0.5)
            page.mouse.move(sx, sy)
            page.mouse.down()
            page.mouse.move(sx + tgt[0] / 2, sy + tgt[1] / 2, steps=4)
            page.mouse.move(sx + tgt[0], sy + tgt[1], steps=4)
            mid = ev("({face: placing.face, line: placing.line, pend: placing.pend})")
            page.mouse.up()
            page.wait_for_timeout(60)
            exp = ev("([sx, sy, dx, dy]) => { const a = scr2w(sx, sy), b = scr2w(sx + dx, sy + dy); return Math.atan2(b[1] - a[1], b[0] - a[0]); }", [sx, sy, tgt[0], tgt[1]])
            after = ev("({face: placing.face, line: placing.line, pend: placing.pend, n: buildings.filter(b => b.type === 'palisade' && !b.scenery).length})")
            check(ang_diff(after["face"], exp) < 1e-6 and after["pend"] and after["n"] == 0 and after["line"] == mid["line"],
                  f"drag {tgt} aims the row freely (face {after['face']:.3f}, want {exp:.3f}); the line is kept and nothing is planted yet")
        page.screenshot(path=str(out / "stakes_facing_drag.png"))
        # a tap on the row plants it with whatever facing it has now
        sx, sy = cl(x0 + 1.5, y0 + 0.5)
        want = ev("placing.face")
        page.mouse.click(sx, sy)
        page.wait_for_timeout(100)
        pl = ev(PLANTED)
        check(len(pl) == 3 and all(ang_diff(p["face"], want) < 1e-12 for p in pl), "a tap on the drawn row plants it")
        clear_stakes()
        # a tap with no turning plants unturned
        draw_row(0)
        sx, sy = cl(x0 + 1.5, y0 + 0.5)
        # the default aimed at the nearest enemy can move while the earlier sections run (enemies walk and their
        # builders finish houses), so read it for this row now instead of reusing the one from section a
        want = ev("(() => { const c = stakeRowCentre(); return stakeAutoFace(c[0], c[1]); })()")
        page.mouse.click(sx, sy)
        page.wait_for_timeout(100)
        pl = ev(PLANTED)
        check(len(pl) == 3 and all(ang_diff(p["face"], want) < 1e-9 for p in pl),
              f"tap = plant with the default (toward the nearest enemy) {want:.3f} ({pl})")
        clear_stakes()
        ev("paused = false")
        # Esc cancels
        draw_row(0)
        page.keyboard.press("Escape")
        check(ev("placing") is None and not ev(PLANTED), "Esc cancels the placement")

        # ------------------------------------------------------------------ d. touch
        tctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1, has_touch=True, is_mobile=True)
        tp = open_game(tctx, "sco", "eng", errors)
        tev = lambda js, arg=None: run(tp, js, arg)
        tev(SETUP)
        tspot = tev("__open(9)")
        tx0, ty0 = tspot
        tev("([x, y]) => __look(x, y, 2.0)", [tx0 + 1.5, ty0 + 0.5])
        tev("startPlace('palisade')")
        # touch drag over the row with synthetic touch pointer events (what a finger sends)
        TOUCH = """([pts, type]) => { const el = document.getElementById('game');
          const mk = (t, x, y) => new PointerEvent(t, {pointerId: 7, pointerType: 'touch', isPrimary: true, clientX: x, clientY: y, bubbles: true, cancelable: true, button: 0, buttons: t === 'pointerup' ? 0 : 1});
          el.dispatchEvent(mk('pointerdown', pts[0][0], pts[0][1])); for (const p of pts.slice(1)) el.dispatchEvent(mk('pointermove', p[0], p[1])); const l = pts[pts.length - 1]; el.dispatchEvent(mk('pointerup', l[0], l[1])); }"""
        s = tev("([x, y]) => __cl(x, y)", [tx0 + 0.5, ty0 + 0.5])
        e = tev("([x, y]) => __cl(x, y)", [tx0 + 2.5, ty0 + 0.5])
        tev(TOUCH, [[s, [(s[0] + e[0]) / 2, (s[1] + e[1]) / 2], e], "x"])
        tp.wait_for_timeout(500)
        st = tev("({pend: !!placing.pend, line: !!placing.line, face: placing.face === undefined ? null : placing.face, barHidden: document.getElementById('wallBar').hidden, DESK})")
        check(st["pend"] and st["line"] and st["face"] is None and not st["barHidden"], f"touch: a finger-drawn row is pending and the bar shows ({st})")
        auto = tev("(() => { const c = stakeRowCentre(); return stakeAutoFace(c[0], c[1]); })()")
        tp.wait_for_timeout(300)
        tp.tap("#wallRot")
        tp.wait_for_timeout(100)
        f1 = tev("placing.face")
        tp.tap("#wallRot")
        tp.wait_for_timeout(100)
        f2 = tev("placing.face")
        check(ang_diff(f1, auto + math.pi / 4) < 1e-9 and ang_diff(f2, auto + math.pi / 2) < 1e-9, f"touch: the Turn stakes button turns 45 degrees a tap ({f1:.3f}, {f2:.3f}, auto {auto:.3f})")
        # touch drag on the row
        c = tev("([x, y]) => __cl(x, y)", [tx0 + 1.5, ty0 + 0.5])
        tev(TOUCH, [[c, [c[0] - 20, c[1] + 40], [c[0] - 40, c[1] + 80]], "x"])
        exp = tev("([sx, sy, dx, dy]) => { const a = scr2w(sx, sy), b = scr2w(sx + dx, sy + dy); return Math.atan2(b[1] - a[1], b[0] - a[0]); }", [c[0], c[1], -40, 80])
        fa = tev("placing.face")
        check(ang_diff(fa, exp) < 1e-6 and tev("!!placing.pend"), f"touch: a finger drag on the row aims it ({fa:.3f}, want {exp:.3f})")
        tp.screenshot(path=str(out / "stakes_facing_touch.png"))
        tp.tap("#wallOk")
        tp.wait_for_timeout(100)
        pl = tev(PLANTED)
        check(len(pl) == 3 and all(ang_diff(p["face"], fa) < 1e-12 for p in pl), "touch: Build plants the turned row")
        tctx.close()

        # ------------------------------------------------------------------ e. gameplay: front / behind / side
        clear_stakes()
        ev('paused = true')
        lane = ev("__open(9)")
        lx, ly = lane
        RIDE = """(([lx, ly, face, from, kind]) => {
          // one stakes tile in the middle of the lane, a horseman rides through it along the lane or across it
          const cx = lx + 4, cy = ly + 4;
          const sb = mkBuilding(0, 'palisade', cx, cy, true); if (face !== null) sb.face = face;
          const f = Math.cos(face === null ? 0 : face), g = Math.sin(face === null ? 0 : face);
          const px = -g, py = f;       // across the stakes
          let sx, sy, ex, ey;
          if (from === 'front') { sx = cx + .5 + f * 4; sy = cy + .5 + g * 4; ex = cx + .5 - f * 4; ey = cy + .5 - g * 4; }
          else if (from === 'back') { sx = cx + .5 - f * 4; sy = cy + .5 - g * 4; ex = cx + .5 + f * 4; ey = cy + .5 + g * 4; }
          else { sx = cx + .5 + px * 4; sy = cy + .5 + py * 4; ex = cx + .5 - px * 4; ey = cy + .5 - py * 4; }
          const u = mkUnit(1, kind || 'knight', sx, sy); u.hold = false; u.order = {type: 'move'}; u.path = null; u.nT = 0; setPath(u, ex, ey);
          window.__rider = u; window.__stk = sb; window.__hp0 = u.hp; window.__minRun = 99; window.__hits = 0; window.__lastHp = u.hp;
          return {id: u.id, hp: u.hp, sx, sy, ex, ey};
        })"""
        TICK = """((secs) => { const u = window.__rider, dt = 1 / 30; let crossed = false;
          for (let i = 0; i < secs * 30 && !u.dead; i++) { u.order = u.order.type === 'move' ? u.order : {type: 'move'}; time += dt; update(dt); if (u.hp < __lastHp) { __hits++; __lastHp = u.hp; }
            if (Math.floor(u.x) === __stk.tx && Math.floor(u.y) === __stk.ty) { crossed = true; __minRun = Math.min(__minRun, u.runD === undefined ? 99 : u.runD); } }
          return {hp: u.hp, lost: __hp0 - u.hp, hits: __hits, crossed, runD: u.runD, x: u.x, y: u.y, dead: !!u.dead, minRun: __minRun}; })"""

        def ride(face, frm, kind="knight"):
            ev(RIDE, [lx, ly, face, frm, kind])
            r = ev(TICK, 6)
            ev("(() => { __rider.dead = true; __stk.dead = true; gridBlock(__stk, false); units = units.filter(u => !u.dead); buildings = buildings.filter(b => !b.dead); })()")
            return r
        base = ride(None, "front")
        check(base["crossed"] and base["lost"] == 12 and base["hits"] == 1, f"no-face stakes: the knight loses STAKE_DMG once ({base})")
        for face in (0.0, 1.0, -2.2):
            fr = ride(face, "front")
            bk = ride(face, "back")
            sd = ride(face, "side")
            check(fr["crossed"] and abs(fr["lost"] - 12) < 1e-6, f"face {face}: from the front the knight loses 12 ({fr['lost']})")
            check(bk["crossed"] and abs(bk["lost"] - 6) < 1e-6, f"face {face}: from behind he loses STAKE_BACK_MUL x 12 = 6 ({bk['lost']})")
            check(sd["crossed"] and abs(sd["lost"] - 12) < 1e-6 or sd["crossed"] and abs(sd["lost"] - 6) < 1e-6, f"face {face}: from the side half or full ({sd['lost']})")
            check(fr["minRun"] == 0 and bk["minRun"] == 0, f"face {face}: the charge is stopped from both sides (runD {fr['minRun']}, {bk['minRun']})")
        check(ev("STAKE_BACK_MUL") == 0.5, "STAKE_BACK_MUL is 0.5")
        # a side approach is 90 degrees off the points: inside the 100 degree front arc, so full damage
        sd = ride(0.0, "side")
        check(abs(sd["lost"] - 12) < 1e-6, f"a rider crossing at 90 degrees is inside the +-100 degree front arc: full ({sd['lost']})")

        # ------------------------------------------------------------------ f. save / reload
        page.add_script_tag(path=str(SAVE_JS))
        clear_stakes()
        ev("([x, y]) => { const a = mkBuilding(0, 'palisade', x, y, true); a.face = 2.5; const b = mkBuilding(0, 'palisade', x + 1, y, true); const c = mkBuilding(0, 'palisade', x + 2, y, true); c.face = -0.7853981633974483; }", [x0, y0])
        snap = ev("JSON.stringify(PE_SAVE.serialize())")
        sj = json.loads(snap)
        faces = sorted([b.get("face") for b in sj["buildings"] if b["type"] == "palisade" and not b.get("scenery")], key=lambda v: (v is None, v))
        check(faces == [-0.7853981633974483, 2.5, None], f"the snapshot carries b.face (and omits it where unset): {faces}")
        page2 = open_game(ctx, "sco", "eng", errors, "#menu")
        page2.add_script_tag(path=str(SAVE_JS))
        ok = run(page2, "(s => PE_SAVE.hydrate(JSON.parse(s)).ok)", snap)
        got = run(page2, "buildings.filter(b => b.type === 'palisade' && !b.scenery).sort((a, b) => a.tx - b.tx).map(b => b.face === undefined ? null : b.face)")
        check(ok is True and got == [2.5, None, -0.7853981633974483], f"hydrate into a fresh page keeps the facing ({ok}, {got})")
        # an old save (no face anywhere) hydrates to no face and the old default
        ev("buildings.filter(b => b.type === 'palisade').forEach(b => { delete b.face; })")
        old = ev("JSON.stringify(PE_SAVE.serialize())")
        check('"face"' not in json.dumps([b for b in json.loads(old)["buildings"] if b["type"] == "palisade"]), "an old-style snapshot has no face field")
        ok2 = run(page2, "(s => PE_SAVE.hydrate(JSON.parse(s)).ok)", old)
        got2 = run(page2, "buildings.filter(b => b.type === 'palisade' && !b.scenery).map(b => b.face === undefined ? null : b.face)")
        check(ok2 is True and got2 == [None, None, None], f"an old save without face hydrates to the old default ({ok2}, {got2})")
        page2.close()
        clear_stakes()

        # ------------------------------------------------------------------ campaign: Agincourt
        cp = open_game(ctx, "sco", "eng", errors, "#camp=hyw3eng")
        cp.wait_for_timeout(2500)
        cev = lambda js, arg=None: run(cp, js, arg)
        info = cev("({camp: !!CAMP, stakes: CAMP && CAMP.stakes, arch: units.filter(u => u.team === 0 && u.type === 'archer').length, started})")
        check(info["camp"] and info["stakes"] == 3 and info["arch"] > 3, f"Agincourt loads with 3 stakes to deploy ({info})")
        cev("PE_CAMP.begin()")
        cp.wait_for_timeout(500)
        cev("""(() => { const k = document.getElementById('keyCard'); if (k) k.hidden = true; window.__cl = (wx, wy) => { const s = w2s(wx, wy); return [(s[0] - camX) * zoom + cw / 2, (s[1] - camY) * zoom + ch / 2]; }; })()""")
        base_n = cev("buildings.filter(b => b.type === 'palisade').length")
        cev("(() => { const a = units.filter(u => u.team === 0 && u.type === 'archer' && !u.dead)[0]; window.__arch = a; selection = [a]; zoom = 1.6; centreOn([a]); followMute = 999; refreshPanel(true); })()")
        cp.wait_for_timeout(300)
        exp_tap = cev("(() => { const a = __arch, f = campNearestFoe(CAMP.side, [a.x, a.y]); return f ? Math.atan2(f[1] - a.y, f[0] - a.x) : 0; })()")
        cp.click('.abtn[data-a="stakes"]')
        cp.wait_for_timeout(150)
        n1 = cev("buildings.filter(b => b.type === 'palisade').length")
        newb = cev("buildings.filter(b => b.type === 'palisade').slice(-1)[0]").get("face") if False else cev("(() => { const l = buildings.filter(b => b.type === 'palisade'); const b = l[l.length - 1]; return {face: b.face === undefined ? null : b.face, left: CAMP.stakes}; })()")
        check(n1 == base_n + 1 and newb["face"] is not None and ang_diff(newb["face"], exp_tap) < 1e-9 and newb["left"] == 2, f"a tap on Deploy Stakes plants one toward the enemy as before, facing him ({n1 - base_n}, {newb}, want {exp_tap:.3f})")
        n_prev = n1
        for k, (dx, dy) in enumerate([(70, -500), (-150, -8)]):   # above the archer, then below him (the button sits at the foot of the screen)
            cev("refreshPanel(true)")
            cp.wait_for_timeout(200)
            box = cp.locator('.abtn[data-a="stakes"]').bounding_box()
            bx, by = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            cp.mouse.move(bx, by)
            cp.mouse.down()
            cp.mouse.move(bx + dx / 2, by + dy / 2, steps=4)
            cp.mouse.move(bx + dx, by + dy, steps=4)
            aim = cev("stakeAim && stakeAim.face")
            cp.mouse.up()
            cp.wait_for_timeout(200)
            last = cev("(() => { const l = buildings.filter(b => b.type === 'palisade'); const b = l[l.length - 1]; return {face: b.face === undefined ? null : b.face, left: CAMP.stakes, n: l.length, ax: __arch.x, ay: __arch.y, cx: b.cx, cy: b.cy}; })()")
            # the aim goes through a screen-to-world conversion and a mouse released on a snapped plant point, so the planted
            # face lands within ~0.002 rad of the exact release vector (measured: 0.0015 and 0.0008). 0.01 rad is 0.57 degrees:
            # still far under the 45 degree turn granularity, so a real mis-aim cannot slip through
            exp = cev("([px, py]) => { const a = __arch, b = scr2w(px, py); return Math.atan2(b[1] - a.y, b[0] - a.x); }", [bx + dx, by + dy])
            check(last["n"] == n_prev + 1 and last["face"] is not None and ang_diff(last["face"], exp) < 0.01 and last["left"] == 1 - k and aim is not None,
                  f"dragging off Deploy Stakes toward ({dx},{dy}) plants that way with that face ({last}, want {exp:.3f}, off by {ang_diff(last["face"], exp):.4f})")
            check(math.hypot(last["cx"] - last["ax"], last["cy"] - last["ay"]) < 2.5, "the aimed stakes are planted beside the archer")
            n_prev = last["n"]
        cp.screenshot(path=str(out / "stakes_facing_campaign.png"))
        cp.close()

        # ------------------------------------------------------------------ Spanish
        sctx = br.new_context(viewport={"width": 844, "height": 390})
        sp = sctx.new_page()
        sp.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(f"es: {e}"))
        sp.add_init_script("try{localStorage.setItem('pe_lang','es');localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;")
        sp.goto(URL)
        sp.wait_for_timeout(2000)
        es = run(sp, "[tr('\\u21bb Turn stakes'), tr('R: turn the stakes'), tr('Stakes: Turn or drag on them to aim, then Build'), LANG]")
        check(es[3] == "es" and es[0] == "↻ Girar estacas" and es[1] == "R: rotar" and es[2].startswith("Estacas:"), f"Spanish strings ({es})")
        sctx.close()

        # ------------------------------------------------------------------ roam world
        wctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        wp = wctx.new_page()
        wp.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(f"roam: {e}"))
        wp.add_init_script(OW_INIT)
        wp.goto(URL + "#world")
        wp.wait_for_timeout(1500)
        wp.click("#mmWorld")
        wp.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=180000)
        wp.wait_for_timeout(1200)
        wev = lambda js, arg=None: run(wp, js, arg)
        check(wev("PE_ROAM.err") is None, "roam world started")
        wev("""(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); window.__tc = tc; return !!tc; })()""")
        place = wev("""(() => { const tc = __tc; for (let r = 5; r < 24; r++) for (let a = 0; a < 48; a++) { const x = Math.round(tc.cx + Math.cos(a / 48 * 6.283) * r), y = Math.round(tc.cy + Math.sin(a / 48 * 6.283) * r);
          if (canPlace(x, y, 3)) { const l = [0, 1, 2].map(i => mkBuilding(0, 'palisade', x + i, y, true)); l.forEach(b => { b.face = 1.0; }); return [x, y]; } } return null; })()""")
        check(place is not None, f"a turned row planted in the roam world {place}")
        gx = wev("(() => { const S = PE_WINDOW.state(); return [S.ox, S.oy]; })()")
        wev("PE_ROAM.teleport(%d, %d)" % (gx[0] + place[0] + 150, gx[1] + place[1] + 150))
        wev("PE_ROAM.ff(12, 0.05)")
        away = wev("buildings.filter(b => b.type === 'palisade' && !b.scenery && b.face === 1.0).length")
        dorm = wev("[...PE_WINDOW.state().dormant.values()].reduce((n, r) => n + r.buildings.filter(b => b.type === 'palisade' && b.face === 1.0).length, 0)")
        check(away == 0 and dorm == 3, f"asleep: the three stakes sit in the dormant export with their face ({away} live, {dorm} dormant)")
        wev("PE_ROAM.teleport(%d, %d)" % (gx[0] + place[0], gx[1] + place[1] + 4))
        wev("PE_ROAM.ff(12, 0.05)")
        back = wev("buildings.filter(b => b.type === 'palisade' && !b.scenery && b.face === 1.0).length")
        check(back == 3, f"awake again: the same 3 stakes keep face 1.0 ({back})")
        wev("""(() => { const b = buildings.find(q => q.type === 'palisade' && q.face === 1.0); window.__wb = b; })()""")
        mul = wev("""(() => { const sb = __wb, f = Math.cos(sb.face), g = Math.sin(sb.face); const u = mkUnit(1, 'knight', sb.cx + f * 2, sb.cy + g * 2); u.lx = sb.cx + f * 2.1; u.ly = sb.cy + g * 2.1; const front = stakeMul(sb, u);
          u.lx = sb.cx - f * 2.1; u.ly = sb.cy - g * 2.1; u.x = sb.cx - f * 2; u.y = sb.cy - g * 2; u.lx = sb.cx - f * 2.1; u.ly = sb.cy - g * 2.1; const back = stakeMul(sb, {x: sb.cx - f * 1.9, y: sb.cy - g * 1.9, lx: sb.cx - f * 2.1, ly: sb.cy - g * 2.1});
          const frontU = stakeMul(sb, {x: sb.cx + f * 1.9, y: sb.cy + g * 1.9, lx: sb.cx + f * 2.1, ly: sb.cy + g * 2.1}); u.dead = true; return [frontU, back]; })()""")
        check(mul == [1, 0.5], f"roam: the woken stakes hurt by their facing (front, behind) = {mul}")
        wctx.close()

        br.close()

    check(not errors, f"page errors: {errors[:3]}")
    print(f"{len(fails)} failed" if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
