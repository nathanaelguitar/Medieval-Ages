#!/usr/bin/env python3
"""Repair (ios/WebGame/repair.js, docs/REPAIR.md), headless WebKit against file://.

    python3 tests/test_repair.py [--browser webkit|chromium] [--out /tmp/ow_preview]

Owner (2026-11-22): "Why can't my villagers repair my treb? It should cost gold but I should be able to do it. Make all buildings and siege engines/ships
repairable for what they cost." Desktop: select villagers, RIGHT-CLICK the damaged friendly building / siege engine. Touch: select a villager, tap the HAMMER,
then tap the damaged building / engine (or tap it straight away with villagers selected).

 1. Desktop: the hammer cursor and green ring on hover; right-click orders the repair; the HP rises and the wood and gold drop in proportion (a Trebuchet at 60% costs
    exactly 40 wood + 30 gold, and a full repair from nearly 0 costs 100 wood + 75 gold less the cent); right-click on an enemy still attacks, on the ground still moves.
 2. It stops with the 'Not enough <resource> to repair' toast when you cannot pay and the villager idles.
 3. A damaged Castle costs stone (+ some wood), a Tower stone + wood, a House wood only.
 4. Several villagers repair faster (diminishing returns, 4 villagers = 4^0.7 times one).
 5. Enemy buildings and other teams' siege cannot be repaired (a toast when you try with Repair armed); an undamaged one says 'Already at full health'.
 6. The villager goes on by itself to the next damaged building within 6 tiles.
 7. Touch (hasTouch): the hammer arms Repair ('Tap a damaged building to repair'), valid targets get the green ring, a tap on the building orders it; the hammer again calls it
    off; a direct tap on a damaged building with villagers selected does the same; the Repair button of a selected damaged building calls the nearest villagers.
 8. Spanish strings. 9. Save / load: hp persists, a repair order is not saved (the villagers are idle). 10. The skirmish AI repairs when idle, with nobody near, and not in the roam world.
 11. The roam world: the player repairs; the neutral towns' scenery cannot be repaired. No page errors.
Screenshots in --out: repair_treb_desktop.png, repair_castle_stone.png, repair_touch_armed.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, STEP, open_game
from test_gun_accuracy import ARENA

HELP = """(() => {
  window.__C = (wx, wy, dy) => { const [sx, sy] = w2s(wx, wy); return [(sx - camX) * zoom + cw / 2, (sy - camY) * zoom + ch / 2 + (dy || 0)]; };
  window.__T = []; const t0 = window.toast; window.toast = function (m) { window.__T.push(String(m)); return t0.apply(this, arguments); };
  window.__vill = (x, y) => { const u = mkUnit(0, 'vill', x, y); u.order = {type: 'idle'}; return u; };
  window.__treb = (x, y, hp, team) => { const u = mkUnit(team || 0, 'treb', x, y); u.hold = true; u.order = {type: 'idle'}; u.hp = hp; u.cd = 1e9; return u; };
  window.__bld = (type, x, y, f, team) => { const b = mkBuilding(team === undefined ? 0 : team, type, x, y, true); b.hp = b.maxhp * f; return b; };
  window.__look = (ents, z) => { zoom = z || 2.6; selection = selection; centreOn(ents); followMute = 99; const k = document.getElementById('keyCard'); if (k) k.hidden = true;
    const b = document.getElementById('ageBanner'); if (b) b.classList.remove('in'); };
  window.__tail = (n) => window.__T.slice(-(n || 3));
  return true; })()"""

ARENA_XY = "ARENA_XY"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview"); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    def fresh(ctx, civ="eng", foe="fra", extra_init=""):
        page = open_game(ctx, civ, foe, errors, "")
        run(page, SETUP, [civ, foe, 6])
        run(page, HELP)
        xy = run(page, ARENA)
        run(page, "((xy) => { window.ARENA_XY = xy; res[0] = {w: 1000, f: 1000, g: 1000, s: 1000}; res[1] = {w: 5000, f: 5000, g: 5000, s: 5000};"
                  " units.forEach(u => { if (u.team === 0) { u.x = xy[0] - 20; u.y = xy[1] - 20; } }); })", xy)
        return page, xy

    def click_at(page, x, y, button="right"):
        page.mouse.move(x, y); page.mouse.click(x, y, button=button)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620}, device_scale_factor=1)

        # ------------------------------------------------------------------ 1. desktop: the Trebuchet
        page, xy = fresh(ctx)
        x0, y0 = xy
        T = run(page, "({share: REPAIR.costShare, secs: REPAIR.siegeSecs, cost: DEFS.treb.cost, hk: HK.repair})")
        check(T["share"] == 0.5 and T["secs"] == 25 and T["cost"] == {"w": 200, "g": 150} and T["hk"] == "R", f"the numbers {T}")
        run(page, "(([x, y]) => { window.TR = __treb(x + 4, y + 4, 90); window.V = __vill(x + 2.4, y + 4.6); selection = [V]; refreshPanel(true); __look([TR, V], 3.2); })", [x0, y0])
        page.wait_for_timeout(400)
        cx, cy = run(page, "__C(TR.x, TR.y, -16 * zoom)")
        page.mouse.move(cx, cy); page.wait_for_timeout(150)
        hov = run(page, "({h: repairHover && repairHover.type, cur: document.getElementById('game').style.cursor})")
        check(hov["h"] == "treb" and "svg" in hov["cur"], f"hover over the damaged Trebuchet with a villager selected: hammer cursor + ring ({hov['h']})")
        labels = run(page, "[...document.querySelectorAll('.pacts .abtn')].map(e => e.getAttribute('aria-label'))")
        check("Repair" in labels, f"the villager's card has a Repair button {labels}")
        run(page, "(() => { window.__w0 = res[0].w; window.__g0 = res[0].g; })")
        page.mouse.click(cx, cy, button="right")
        st = run(page, "({o: V.order.type, t: V.order._t === TR, last: __tail(1)})")
        check(st["o"] == "repair" and st["t"], f"right-click orders the repair {st}")
        run(page, STEP, 5)
        mid = run(page, "({hp: TR.hp, dw: __w0 - res[0].w, dg: __g0 - res[0].g, n: V.order.type})")
        check(mid["hp"] > 90 and mid["n"] == "repair", f"the HP rises while the villager works ({mid['hp']:.1f}/150)")
        gained = mid["hp"] - 90
        check(abs(mid["dw"] - 200 * 0.5 * gained / 150) <= 1.01 and abs(mid["dg"] - 150 * 0.5 * gained / 150) <= 1.01,
              f"wood and gold dropped in proportion: {mid['dw']} wood, {mid['dg']} gold for {gained:.1f} hp")
        run(page, "(() => { selection = [V]; refreshPanel(true); __look([TR, V], 3.4); })")
        page.wait_for_timeout(500); page.screenshot(path=str(out / "repair_treb_desktop.png"))
        run(page, STEP, 20)
        end = run(page, "({hp: TR.hp, dw: __w0 - res[0].w, dg: __g0 - res[0].g, n: V.order.type})")
        check(end["hp"] == 150 and end["dw"] == 40 and end["dg"] == 30, f"a Trebuchet at 60% repaired in full cost exactly 40 wood + 30 gold ({end})")
        check(end["n"] == "idle", "the villager is idle again")
        # nearly dead: the full price (100 wood + 75 gold)
        run(page, "(() => { TR.hp = 0.001; window.__w0 = res[0].w; window.__g0 = res[0].g; V.order = {type: 'idle'}; assignRepair(V, TR); })")
        run(page, STEP, 40)
        e2 = run(page, "({hp: TR.hp, dw: __w0 - res[0].w, dg: __g0 - res[0].g})")
        check(e2["hp"] == 150 and e2["dw"] in (99, 100) and e2["dg"] in (74, 75), f"a full repair from almost 0 cost 100 wood + 75 gold ({e2})")
        # regression: right-click on an enemy attacks, on the ground moves
        run(page, "(([x, y]) => { window.EN = mkUnit(1, 'swords', x + 9, y + 2); EN.hold = true; EN.cd = 1e9; EN.hp = EN.maxhp = 1e9; window.EB = __bld('house', Math.floor(x + 8), Math.floor(y + 6), 1, 1); V.order = {type: 'idle'}; selection = [V]; refreshPanel(true); __look([TR, V, EN], 2.0); })", [x0, y0])
        page.wait_for_timeout(300)
        ex, ey = run(page, "__C(EN.x, EN.y, -14 * zoom)"); click_at(page, ex, ey)
        check(run(page, "V.order.type") == "attack", "right-click on an enemy still attacks")
        run(page, "(() => { V.order = {type: 'idle'}; V.path = null; })")
        gx, gy = run(page, "__C(V.x - 2.5, V.y - 2.5, 0)"); click_at(page, gx, gy)
        check(run(page, "V.order.type") == "move", "right-click on the ground still moves")
        page.close()

        # ------------------------------------------------------------------ 2. poor: the toast, the villager idles
        page, xy = fresh(ctx); x0, y0 = xy
        run(page, "(([x, y]) => { window.TR = __treb(x + 4, y + 4, 10); window.V = __vill(x + 2.4, y + 4.6); res[0] = {w: 1000, f: 0, g: 0, s: 0}; assignRepair(V, TR); })", [x0, y0])
        run(page, STEP, 6)
        r = run(page, "({hp: TR.hp, o: V.order.type, t: __tail(3), g: res[0].g})")
        check(r["o"] == "idle" and any("Not enough gold to repair" in t for t in r["t"]) and r["hp"] < 10 + 150 * 0.03, f"no gold: the toast, the villager idles, no free hit points ({r})")
        run(page, "(() => { res[0] = {w: 0, f: 0, g: 1000, s: 0}; V.order = {type: 'idle'}; assignRepair(V, TR); window.__T.length = 0; })")
        run(page, STEP, 6)
        r = run(page, "({o: V.order.type, t: __tail(3), hp: TR.hp})")
        check(r["o"] == "idle" and any("Not enough wood to repair" in t for t in r["t"]), f"no wood: the wood toast ({r['t']})")
        run(page, "(() => { res[0] = {w: 0, f: 0, g: 0, s: 0}; TR.hp = 50; V.order = {type: 'idle'}; assignRepair(V, TR); })")
        run(page, STEP, 3)
        check(run(page, "TR.hp") == 50, "with an empty stockpile not one hit point comes back")
        page.close()

        # ------------------------------------------------------------------ 3. castle: stone; tower; house: wood (one page each so nobody wanders on to the next building)
        page, xy = fresh(ctx); x0, y0 = xy
        run(page, """(([x, y]) => { window.CA = __bld('castle', Math.floor(x + 3), Math.floor(y + 1), 0.5);
          window.V1 = __vill(x + 1, y + 1); window.V2 = __vill(x + 1.6, y + 1.4); window.V3 = __vill(x + 1, y + 3);
          res[0] = {w: 1000, f: 1000, g: 1000, s: 1000}; selection = [CA]; refreshPanel(true); __look([CA, V1, V2], 2.3); })""", [x0, y0])
        page.wait_for_timeout(300)
        btn = run(page, "(() => { const b = [...document.querySelectorAll('.pacts .abtn')].find(e => e.dataset.a === 'repair'); return b ? [b.getAttribute('aria-label'), b.textContent, b.querySelector('span').innerHTML.includes('svg')] : null })()")
        check(btn is not None and btn[0] == "Repair: 50 wood + 163 stone (full)" and btn[2], f"the selected damaged Castle (50%) has a Repair button, its price in the tooltip and the stone icon ({btn and btn[0]})")
        run(page, "(() => { window.__s0 = res[0].s; window.__w0 = res[0].w; document.querySelector('.pacts .abtn[data-a=repair]').click(); })")
        who = run(page, "units.filter(u => u.type === 'vill' && u.order.type === 'repair' && u.order._t === CA).length")
        check(who == 3, f"the Repair button called the nearest villagers ({who})")
        run(page, STEP, 9)
        run(page, "(() => { selection = [CA]; refreshPanel(true); __look([CA, V1, V2, V3], 2.3); })")
        page.wait_for_timeout(500); page.screenshot(path=str(out / "repair_castle_stone.png"))
        run(page, STEP, 60)
        c = run(page, "({hp: CA.hp, ds: __s0 - res[0].s, dw: __w0 - res[0].w, g: 1000 - res[0].g})")
        check(c["hp"] == 4800 and c["ds"] == 162 and c["dw"] == 50 and c["g"] == 0, f"a Castle at 50% costs stone 162 (650/2 x 50%) + wood 50, no gold ({c})")
        page.close()
        page, xy = fresh(ctx); x0, y0 = xy
        run(page, """(([x, y]) => { window.TWR = __bld('tower', Math.floor(x + 2), Math.floor(y + 1), 0.5); window.V4 = __vill(x + 1, y + 1); res[0] = {w: 1000, f: 1000, g: 1000, s: 1000}; window.__s0 = 1000; window.__w0 = 1000; assignRepair(V4, TWR); })""", [x0, y0])
        run(page, STEP, 60)
        c = run(page, "({hp: TWR.hp, ds: __s0 - res[0].s, dw: __w0 - res[0].w})")
        check(c["hp"] == 700 and c["ds"] == 25 and c["dw"] == 20, f"a Tower at 50% costs stone 25 + wood 20 (as built: 80w 100s, half, at 50%) ({c})")
        page.close()
        page, xy = fresh(ctx); x0, y0 = xy
        run(page, """(([x, y]) => { window.HO = __bld('house', Math.floor(x + 2), Math.floor(y + 1), 0.4); window.V5 = __vill(x + 1, y + 1); res[0] = {w: 1000, f: 1000, g: 1000, s: 1000}; assignRepair(V5, HO); })""", [x0, y0])
        run(page, STEP, 30)
        c = run(page, "({hp: HO.hp, ds: 1000 - res[0].s, dw: 1000 - res[0].w, dg: 1000 - res[0].g, df: 1000 - res[0].f})")
        check(c["hp"] == 250 and c["dw"] in (8, 9) and c["ds"] == 0 and c["dg"] == 0 and c["df"] == 0, f"a House at 40% costs wood only (60% of 15 wood) ({c})")
        page.close()

        # ------------------------------------------------------------------ 4. several villagers repair faster
        page, xy = fresh(ctx); x0, y0 = xy
        run(page, """(([x, y]) => { window.A1 = __treb(x + 2, y + 2, 1); window.B1 = __treb(x + 2, y + 8, 1);
          window.VA = [__vill(x + 2.9, y + 2.9)]; window.VB = [-0.9, -0.3, 0.3, 0.9].map(d => __vill(x + 2 + d, y + 8.9));
          VA.forEach(v => assignRepair(v, A1)); VB.forEach(v => assignRepair(v, B1)); res[0] = {w: 9999, f: 0, g: 9999, s: 0}; })""", [x0, y0])
        run(page, STEP, 3)
        r = run(page, "({a: A1.hp - 1, b: B1.hp - 1})")
        ratio = r["b"] / r["a"] if r["a"] else 0
        check(2.2 < ratio < 3.0, f"4 villagers heal {ratio:.2f}x one villager (4^0.7 = 2.64; not 4, not 1)")
        page.close()

        # ------------------------------------------------------------------ 5 + 6. enemies, full health, auto-continue
        page, xy = fresh(ctx); x0, y0 = xy
        # ETREB, not ET: the game's global `ET` (the other team) shadows a window.ET from the test scope, and a
        # number in __look made the camera NaN, which killed the Playwright driver on the next mouse move
        run(page, """(([x, y]) => { window.EB = __bld('house', Math.floor(x + 8), Math.floor(y + 1), 0.3, 1); window.ETREB = __treb(x + 8, y + 6, 30, 1); window.GOOD = __bld('house', Math.floor(x + 2), Math.floor(y + 1), 1);
          window.MYD = __bld('house', Math.floor(x + 2), Math.floor(y + 6), 0.5); window.V = __vill(x + 4.5, y + 3); selection = [V]; refreshPanel(true); __look([EB, V, ETREB], 1.8); })""", [x0, y0])
        page.wait_for_timeout(300)
        bx, by = run(page, "__C(EB.cx, EB.cy, 0)"); click_at(page, bx, by)
        check(run(page, "V.order.type") != "repair", "right-click on an ENEMY damaged building does not repair it (it attacks)")
        run(page, "(() => { V.order = {type: 'idle'}; armRepair(); window.__T.length = 0; })")
        check(run(page, "repairPick") is True, "armRepair() (the Repair button) with damage around arms the pick")
        click_at(page, bx, by, "left")
        check("Cannot repair that" in run(page, "__tail(2)"), "armed, an enemy building: 'Cannot repair that'")
        run(page, "(() => { armRepair(); window.__T.length = 0; })")
        tx, ty = run(page, "__C(ETREB.x, ETREB.y, -16 * zoom)"); click_at(page, tx, ty, "left")
        check("Cannot repair that" in run(page, "__tail(2)") and run(page, "V.order.type") != "repair", "armed, another team's siege engine: 'Cannot repair that'")
        run(page, "(() => { armRepair(); window.__T.length = 0; })")
        # nothing damaged of mine -> nothing arms; a full-health house
        run(page, "(() => { repairPick = false; })")
        gx, gy = run(page, "__C(GOOD.cx, GOOD.cy, 0)")
        run(page, "(() => { armRepair(); window.__T.length = 0; })")
        click_at(page, gx, gy, "left")
        check("Already at full health" in run(page, "__tail(2)") and run(page, "repairPick") is False, "armed, an undamaged building: 'Already at full health'")
        # auto-continue: the second damaged house is 4 tiles from the first
        run(page, """(([x, y]) => { window.H1 = __bld('house', Math.floor(x - 3), Math.floor(y + 1), 0.9); window.H2 = __bld('house', Math.floor(x - 3), Math.floor(y + 5), 0.9); MYD.hp = MYD.maxhp;
          V.x = x - 1.2; V.y = y + 2; V.order = {type: 'idle'}; V.path = null; res[0] = {w: 500, f: 0, g: 0, s: 0}; assignRepair(V, H1); })""", [x0, y0])
        run(page, STEP, 20)
        r = run(page, "({h1: H1.hp === H1.maxhp, h2: H2.hp === H2.maxhp, o: V.order.type, w: 500 - res[0].w})")
        check(r["h1"] and r["h2"] and r["o"] == "idle", f"the villager finished the first house and went on to the second by itself ({r})")
        page.close()

        # ------------------------------------------------------------------ 7. touch: hammer, then tap
        tctx = br.new_context(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
        page, xy = fresh(tctx); x0, y0 = xy
        run(page, """(([x, y]) => { window.TR = __treb(x + 4, y + 4, 40); window.V = __vill(x + 2.4, y + 4.6); window.DB = __bld('house', Math.floor(x + 6), Math.floor(y + 0), 0.4);
          window.OK = __bld('house', Math.floor(x + 1), Math.floor(y + 0), 1); window.EB = __bld('house', Math.floor(x + 10), Math.floor(y + 5), 0.4, 1);
          selection = [V]; refreshPanel(true); __look([TR, V, DB], 2.2); })""", [x0, y0])
        page.wait_for_timeout(400)
        check(run(page, "DESK") is False, "touch layout")
        sw = page.locator("#sword").bounding_box()
        page.touchscreen.tap(sw["x"] + sw["width"] / 2, sw["y"] + sw["height"] / 2); page.wait_for_timeout(200)
        armed = run(page, "({a: repairPick, t: __tail(2), title: document.querySelector('.pname') && document.querySelector('.pname').textContent})")
        if not armed["a"]:   # the emulated touch did not reach the pointer handler: drive the same entry point
            run(page, "commandSelected()"); armed = run(page, "({a: repairPick, t: __tail(2), title: document.querySelector('.pname') && document.querySelector('.pname').textContent})")
            print("   (touch tap did not fire the pointer events; called commandSelected())")
        check(armed["a"] is True and "Tap a damaged building to repair" in armed["t"], f"the hammer arms Repair: toast {armed['t']}, panel '{armed['title']}'")
        page.wait_for_timeout(400); page.screenshot(path=str(out / "repair_touch_armed.png"))
        # tapping the hammer again calls it off
        page.touchscreen.tap(sw["x"] + sw["width"] / 2, sw["y"] + sw["height"] / 2); page.wait_for_timeout(200)
        if run(page, "repairPick"): run(page, "commandSelected()")
        check(run(page, "repairPick") is False, "the hammer again calls Repair off")
        run(page, "armRepair()")
        # invalid targets while armed
        px_, py_ = run(page, "__C(OK.cx, OK.cy, 0)"); page.touchscreen.tap(px_, py_); page.wait_for_timeout(150)
        if run(page, "repairPick"): run(page, "(([a, b]) => tap(a, b))", [px_, py_]); print("   (called tap())")
        check("Already at full health" in run(page, "__tail(2)"), "tapping an undamaged building while armed: 'Already at full health'")
        run(page, "armRepair()"); ex_, ey_ = run(page, "__C(EB.cx, EB.cy, 0)"); page.touchscreen.tap(ex_, ey_); page.wait_for_timeout(150)
        if run(page, "repairPick"): run(page, "(([a, b]) => tap(a, b))", [ex_, ey_])
        check("Cannot repair that" in run(page, "__tail(2)"), "tapping an enemy building while armed: 'Cannot repair that'")
        # the real order: hammer, then the Trebuchet
        run(page, "armRepair()"); tx_, ty_ = run(page, "__C(TR.x, TR.y, -16 * zoom)"); page.touchscreen.tap(tx_, ty_); page.wait_for_timeout(150)
        if run(page, "V.order.type") != "repair": run(page, "(([a, b]) => tap(a, b))", [tx_, ty_]); print("   (called tap())")
        check(run(page, "V.order.type") == "repair" and run(page, "V.order._t === TR"), "hammer, then tap the damaged Trebuchet = repair order")
        run(page, "(() => { V.order = {type: 'idle'}; V.path = null; selection = [V]; refreshPanel(true); })")
        # the direct tap (villagers selected, no hammer) on a damaged building
        dx_, dy_ = run(page, "__C(DB.cx, DB.cy, 0)"); page.touchscreen.tap(dx_, dy_); page.wait_for_timeout(150)
        if run(page, "V.order.type") != "repair": run(page, "(([a, b]) => tap(a, b))", [dx_, dy_]); print("   (called tap())")
        check(run(page, "V.order.type") == "repair" and run(page, "V.order._t === DB"), "tapping a damaged building straight away with villagers selected repairs it")
        # a tap on an undamaged one with villagers selected is not a repair (it selects it as before)
        run(page, "(() => { V.order = {type: 'idle'}; selection = [V]; refreshPanel(true); })")
        ox_, oy_ = run(page, "__C(OK.cx, OK.cy, 0)"); page.touchscreen.tap(ox_, oy_); page.wait_for_timeout(150)
        if run(page, "selection[0] !== OK"): run(page, "(([a, b]) => tap(a, b))", [ox_, oy_])
        check(run(page, "V.order.type") != "repair" and run(page, "selection[0] === OK"), "an undamaged building tapped with villagers selected is selected as before")
        tctx.close()

        # ------------------------------------------------------------------ 8. Spanish
        sctx = br.new_context(viewport={"width": 1100, "height": 620})
        sp = sctx.new_page(); sp.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        sp.add_init_script("try{localStorage.setItem('pe_lang','es');localStorage.setItem('pe_civ','eng');localStorage.setItem('pe_foe','fra');localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;")
        sp.goto(open_game.__globals__["URL"]); sp.wait_for_timeout(2500)
        run(sp, SETUP, ["eng", "fra", 6]); run(sp, HELP); xy = run(sp, ARENA); x0, y0 = xy
        run(sp, "(([x, y]) => { window.ARENA_XY = [x, y]; units.forEach(u => { if (u.team === 0) { u.x = x - 20; u.y = y - 20; } }); window.TR = __treb(x + 4, y + 4, 40); window.V = __vill(x + 2.4, y + 4.6); res[0] = {w: 0, f: 0, g: 0, s: 0}; selection = [V]; refreshPanel(true); })", [x0, y0])
        check(run(sp, "LANG") == "es", "Spanish")
        lab = run(sp, "[...document.querySelectorAll('.pacts .abtn')].map(e => e.textContent)")
        check(any("Reparar" in t for t in lab), f"the Repair button reads 'Reparar' {lab}")
        run(sp, "(() => { armRepair(); })")
        check(run(sp, "repairPick") is True and any("edificio dañado para repararlo" in x for x in run(sp, "__tail(2)")), f"arming toast in Spanish {run(sp, '__tail(2)')}")
        run(sp, "(() => { repairPick = false; assignRepair(V, TR); })")
        run(sp, STEP, 3)
        t = run(sp, "__tail(3)")
        check(any("No hay madera suficiente para reparar" in x for x in t), f"toast in Spanish {t}")
        t2 = run(sp, "[tr('Repair: {0} (full)', '40 madera'), tr('Already at full health'), tr('Cannot repair that'), tr('Tap a damaged building to repair'), tr('Click a damaged building to repair'), tr('Nothing needs repair'), tr('Repairing the {0}', 'Trebuchet'), tr('Not enough resources to repair')]")
        check(all(t2) and t2[0] == "Reparar: 40 madera (completo)" and t2[-1] == "Sin recursos para reparar" and all(x != y for x, y in zip(t2[1:], ["Already at full health", "Cannot repair that", "Tap a damaged building to repair", "Click a damaged building to repair", "Nothing needs repair", "Repairing the Trebuchet", "Not enough resources to repair"])),
              f"all the Spanish strings exist {t2}")
        sctx.close()

        # ------------------------------------------------------------------ 9. save / load
        page, xy = fresh(ctx); x0, y0 = xy
        run(page, "(([x, y]) => { window.TR = __treb(x + 4, y + 4, 20); window.V = __vill(x + 2.4, y + 4.6); window.TRID = TR.id; res[0] = {w: 1000, f: 1000, g: 1000, s: 1000}; assignRepair(V, TR); })", [x0, y0])
        run(page, STEP, 4)
        hp = run(page, "TR.hp"); check(hp > 20, f"repairing before the save (hp {hp:.1f})")
        snap = run(page, "(() => { const s = PE_SAVE.serialize(); return s ? JSON.stringify(s) : null; })()")
        check(snap is not None, "serialize works with a repair order in flight (no 'unsupported object' warning)")
        ok = run(page, "((j) => { const r = PE_SAVE.hydrate(JSON.parse(j), {paused: true}); return !!r && !r.reason; })", snap) if snap else False
        run(page, "paused = true")
        after = run(page, "(() => { const t = units.find(u => u.id === TRID), v = units.find(u => u.type === 'vill' && u.x > ARENA_XY[0] && u.x < ARENA_XY[0] + 6 && u.y > ARENA_XY[1] + 3); return {hp: t && t.hp, o: v && v.order.type, t: v && !!v.order._t}; })()")
        run(page, STEP, 2)
        after2 = run(page, "(() => { const t = units.find(u => u.id === TRID), v = units.find(u => u.type === 'vill' && u.x > ARENA_XY[0] && u.x < ARENA_XY[0] + 6 && u.y > ARENA_XY[1] + 3); return {hp: t && t.hp, o: v && v.order.type}; })()")
        check(ok and abs(after["hp"] - hp) < 0.01 and after2["o"] == "idle" and abs(after2["hp"] - hp) < 0.01, f"hp persists; the repair order is not saved (villager idles): {after} then {after2}")
        page.close()

        # ------------------------------------------------------------------ 10. the AI
        page, xy = fresh(ctx); x0, y0 = xy
        run(page, """(() => { const tc = buildings.find(b => b.team === 1 && b.type === 'tc'); let hs = null;
          for (let r = 4; r < 14 && !hs; r++) for (let a = 0; a < 24 && !hs; a++) { const tx = Math.round(tc.cx + Math.cos(a / 24 * 6.283) * r), ty = Math.round(tc.cy + Math.sin(a / 24 * 6.283) * r); if (canPlace(tx, ty, 2)) hs = [tx, ty]; }
          window.AH = mkBuilding(1, 'house', hs[0], hs[1], true); AH.hp = AH.maxhp * 0.3; window.AH0 = AH.hp;
          units.forEach(u => { if (u.team === 0) { u.x = 5; u.y = 5; } }); window.AV = units.filter(u => u.team === 1 && u.type === 'vill' && !u.dead);
          AV.forEach(v => { v.order = {type: 'idle'}; v.path = null; v.x = tc.cx + 1; v.y = tc.cy + 3; }); })()""")
        n_av = run(page, "AV.length")
        check(n_av > 0, f"the AI has villagers ({n_av})")
        run(page, "(() => { window.FOE = mkUnit(0, 'swords', AH.cx + 5, AH.cy); FOE.hold = true; FOE.hp = FOE.maxhp = 1e9; FOE.cd = 1e9; })")
        run(page, STEP, 12)
        check(abs(run(page, "AH.hp") - run(page, "AH0")) < 0.01, "an enemy soldier within 10 tiles of the damaged building: the AI does not repair")
        run(page, "(() => { FOE.dead = true; units = units.filter(u => !u.dead); window.__w1 = res[1].w; })")
        run(page, STEP, 30)
        ah = run(page, "AH.hp / AH.maxhp"); check(ah > 0.5, f"nobody near: the AI's idle villagers repair its damaged house ({ah:.0%})")
        run(page, "(() => { AH.hp = AH.maxhp * 0.2; AV.forEach(v => { v.order = {type: 'idle'}; }); window.PE_ROAM = {active: true}; aiRepT = 0; window.AH1 = AH.hp; })")
        run(page, "(() => { aiRepair(AV.filter(v => !v.dead)); })")
        n = run(page, "AV.filter(v => v.order.type === 'repair').length")
        run(page, "delete window.PE_ROAM")
        check(n == 0 and run(page, "AH.hp") == run(page, "AH1"), "in the roam world the AI does not repair (roam-active flag)")
        run(page, "(() => { REPAIR.ai.on = false; aiRepT = 0; })")
        run(page, "(() => { aiRepair(AV.filter(v => !v.dead)); })")
        check(run(page, "AV.filter(v => v.order.type === 'repair').length") == 0, "REPAIR.ai.on = false switches the AI repair off")
        page.close()

        # ------------------------------------------------------------------ 11. the roam world
        from test_overworld import INIT, URL
        rctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        rp = rctx.new_page(); rp.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        rp.add_init_script(INIT)
        rp.add_init_script("setInterval(() => { try { units.forEach(u => { if (u.team === 1 && !u.dead && !u.scenery) { u.hp = 0; u.dead = true } }) } catch (_) {} }, 200)")
        rp.goto(URL + "#world"); rp.wait_for_timeout(1200); rp.click("#mmWorld")
        rp.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
        check(run(rp, "PE_ROAM.err") is None, "roam world started"); rp.wait_for_timeout(1500)
        run(rp, "paused = true"); run(rp, HELP)
        run(rp, """(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); let hs = null;
          for (let r = 5; r < 16 && !hs; r++) for (let a = 0; a < 32 && !hs; a++) { const tx = Math.round(tc.cx + Math.cos(a / 32 * 6.283) * r), ty = Math.round(tc.cy + Math.sin(a / 32 * 6.283) * r); if (canPlace(tx, ty, 2)) hs = [tx, ty]; }
          window.RH = mkBuilding(0, 'house', hs[0], hs[1], true); RH.hp = RH.maxhp * 0.5; window.RV = units.find(u => u.team === 0 && u.type === 'vill' && !u.dead);
          RV.x = RH.cx + 2; RV.y = RH.cy + 2; RV.order = {type: 'idle'}; RV.path = null; res[0] = {w: 500, f: 500, g: 500, s: 500}; window.__w0 = res[0].w; })()""")
        run(rp, "assignRepair(RV, RH)"); run(rp, STEP, 20)
        r = run(rp, "({hp: RH.hp === RH.maxhp, dw: __w0 - res[0].w})")
        check(r["hp"] and r["dw"] in (7, 8), f"roam: the player's villager repairs a damaged house ({r})")
        sc = run(rp, "(() => { const s = buildings.find(b => b.scenery && !b.dead); if (!s) return null; s.hp = s.maxhp * 0.5; return {why: REPAIR.why(s, 0), why1: REPAIR.why(s, 1), team: s.team, can: REPAIR.repairable(s, 0)}; })()")
        check(sc is not None and sc["can"] is False and sc["why"] == "invalid" and sc["why1"] == "invalid", f"roam: a neutral town's scenery cannot be repaired by anyone ({sc})")
        run(rp, "(() => { window.PE_ROAM_ACTIVE = PE_ROAM.active; })")
        act = run(rp, "(() => { const s = buildings.find(b => b.scenery && !b.dead); const v = mkUnit(1, 'vill', s.cx, s.cy + 3); v.order = {type: 'idle'}; aiRepT = 0; aiRepair([v]); return {o: v.order.type, active: !!PE_ROAM.active}; })()")
        check(act["active"] and act["o"] == "idle", "roam: the garrison / town villagers do not repair (aiRepair is off in the roam world)")
        rctx.close()
        br.close()

    check(not errors, f"no page errors {errors[:3]}")
    print(f"\n{'FAILED: ' + str(len(fails)) if fails else 'ALL PASSED'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
