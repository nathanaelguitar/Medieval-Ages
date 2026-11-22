#!/usr/bin/env python3
"""MONASTERY + MONK (ios/WebGame/monk.js, docs/MONASTERY_RELICS.md). Headless WebKit against file://.

    python3 tests/test_monk.py [--browser webkit|chromium] [--out DIR]

Skirmish (STEP drives update() 1/30 s at a time):
a. the Monastery is a Castle Age building: refused in the Feudal Age; from the Castle Age the villager's military page offers it (175 wood + 100 gold,
   key T, no clash with another button on the page); a villager builds it in about 40 s of game time.
b. the Monastery trains Monks (100 gold charged when queued, 14 s, 30 hp, no attack, pop 1); the Monk button carries the Repeat badge and Repeat keeps them coming.
c. HEAL: a monk heals a wounded soldier within 3 tiles at about 6 hp/s (capped at maxhp) and not beyond; most wounded first; no healing of buildings, villagers (flag
   K.healVillagers on by default, off = not healed; monks heal other monks), siege engines; the light beam is set (and drawn: screenshot).
d. an idle monk walks to the most wounded soldier in 8 tiles and stops 2.5 tiles from him; he does not follow into a melee, and runs from an enemy within 4 tiles; he
   never attacks (a right click on an enemy does not make him fight); tapping a wounded soldier with only monks selected orders the heal.
Open world (roam): a monk is part of the group (roster chip 'monk', the window follows it), a wounded monk asleep in a dormant chunk keeps his hp (no away heal), and the
monks survive a save + reload. No page errors.  Screenshots: DIR/monk_*.png
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, STEP, open_game, URL
from test_overworld import INIT, URL as WURL

SETUP2 = SETUP.replace("advanceAge(0); advanceAge(1);", "advanceAge(1);")   # we reach the Castle Age ourselves
CLEAR = """(() => { units = units.filter(u => u.team === 0); window.aiThink = function () {}; window.__toasts = []; const o = window.__toastOrig || toast; window.__toastOrig = o;
  window.toast = function (m) { window.__toasts.push([time, String(m)]); return o.apply(this, arguments); }; return units.length })()"""
TC = "buildings.find(b => b.team === 0 && b.type === 'tc' && !b.dead)"
# an open square of ground near the Town Center (for loose units)
OPEN = """(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); let best = null, bd = 1e9;
  for (let y = 8; y < MAP - 8; y += 2) for (let x = 8; x < MAP - 8; x += 2) { let ok = true;
    for (let j = -7; j <= 7 && ok; j++) for (let i = -7; i <= 7 && ok; i++) if (!passable(Math.floor(x + i), Math.floor(y + j), 0)) ok = false;
    const d = (x - tc.cx) ** 2 + (y - tc.cy) ** 2; if (ok && d < bd) { bd = d; best = [x + 0.5, y + 0.5]; } }
  return best; })()"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        p = open_game(ctx, "spa", "fra", errors, "#menu")
        ev = lambda js, arg=None: run(p, js, arg)
        ev(SETUP2, ["spa", "fra", 2]); ev(CLEAR)
        step = lambda s: ev(STEP, s)
        sel = lambda js: ev("(() => { const l = (" + js + "); selection = l; refreshPanel(true); return l.length })()")
        mk = lambda typ, x, y, hp=None, team=0: ev("(([t, x, y, hp, team]) => { const u = mkUnit(team, t, x, y); if (hp !== null) u.hp = hp; u.order = {type: 'idle'}; return u.id })", [typ, x, y, hp, team])
        U = lambda i: "units.find(u => u.id === %d)" % i
        hp = lambda i: ev(U(i) + ".hp")

        # ---------------------------------------------------------------- a. the Monastery
        check(ev("AGE[0]") == 2, "the game starts in the Feudal Age")
        check(ev("DEFS.monastery.minAge") == 3 and ev("DEFS.monastery.size") == 3 and ev("DEFS.monastery.cost.w") == 175 and ev("DEFS.monastery.cost.g") == 100 and ev("DEFS.monastery.t") == 40,
              "DEFS.monastery: Castle Age, 3x3, 175 wood + 100 gold, 40 s")
        ev("res[0].w = 2000; res[0].g = 2000; 0")
        ev("startPlace('monastery'); 0")
        w0 = ev("res[0].w")
        check(ev("placing") is None and any("Castle" in t[1] for t in ev("window.__toasts")), "startPlace is refused in the Feudal Age with a toast")
        ev("(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); placing = {type: 'monastery'}; tryPlace(tc.cx + 6, tc.cy); })()")
        check(ev("buildings.filter(b => b.type === 'monastery').length") == 0 and ev("res[0].w") == w0, "refused in the Feudal Age (no site, nothing charged)")
        ev("placing = null; advanceAge(0); 0")
        check(ev("AGE[0]") == 3, "the Castle Age is reached")
        ev("res[0].w = 2000; res[0].g = 2000; res[0].f = 2000; popCap[0] = 200; 0")
        vid = ev("units.find(u => u.team === 0 && u.type === 'vill').id")
        sel("[" + U(vid) + "]")
        ev("if (DESK) { bPage = 'mil'; refreshPanel(true) } 0")
        check(ev("PE_MONK.K.playerMonastery") is False and ev("!document.querySelector('#panel .abtn[data-a=\"monastery\"]')"), "owner 2026-11-22: K.playerMonastery is off by default and the build bar offers no Monastery (tests/test_monastery_stations.py covers the open world)")
        ev("PE_MONK.K.playerMonastery = true; refreshPanel(true); 0")   # the switch is flipped for the rest of this file: the building and its Monk still work when it is on
        bar = ev("""(() => { const b = document.querySelector('#panel .abtn[data-a="monastery"]'); const keys = pActs.map(a => a.hk).filter(Boolean);
            return { has: !!b, cost: b ? b.textContent : '', desk: DESK, hk: (pActs.find(a => a.t === 'monastery') || {}).hk, dup: keys.length - new Set(keys).size, all: pActs.map(a => a.t + ':' + a.hk) }; })()""")
        check(bar["has"], "the villager's bar offers the Monastery from the Castle Age (%s)" % ("desktop military page" if bar["desk"] else "touch bar"))
        check("175" in bar["cost"] and "100" in bar["cost"], "its button shows 175 wood and 100 gold (%s)" % bar["cost"])
        check((not bar["desk"]) or (bar["hk"] == "T" and bar["dup"] == 0), "hotkey T, and no two buttons share a key on the page (%s)" % bar["all"])
        p.screenshot(path=str(out / "monk_build_bar.png"))
        g0 = ev("res[0].g"); w0 = ev("res[0].w")
        ev("startPlace('monastery'); 0")
        placed = ev("""(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
          for (let r = 6; r < 18; r++) for (let a = 0; a < 32; a++) { const tx = Math.round(tc.cx + Math.cos(a / 32 * 6.283) * r - 1.5), ty = Math.round(tc.cy + Math.sin(a / 32 * 6.283) * r - 1.5);
            if (canPlace(tx, ty, 3)) { tryPlace(tx + 1.5, ty + 1.5); const b = buildings.find(q => q.type === 'monastery' && !q.dead); return b ? b.id : null } } return null })()""")
        check(placed is not None, "a villager lays a Monastery site")
        check(ev("res[0].w") == w0 - 175 and ev("res[0].g") == g0 - 100, "175 wood and 100 gold were charged")
        t0 = ev("time"); done = None
        for i in range(70):
            step(1)
            if ev("buildings.find(b => b.id === %d).done" % placed): done = ev("time") - t0; break
        check(done is not None and 36 <= done <= 52, "one villager finishes it in about 40 s of game time (took %s s)" % (done and round(done, 1)))
        MID = "buildings.find(b => b.id === %d)" % placed
        ev("recalcPop(); popCap[0] = 200; 0")   # finishing a building recounts the cap
        check(ev(MID + ".hp") > 500, "a finished Monastery has its hit points (%s)" % ev(MID + ".hp"))

        # ---------------------------------------------------------------- b. the Monk
        ev("units.filter(u => u.team === 0 && u.type === 'vill').forEach(u => { u.order = {type: 'idle'}; u.path = null }); 0")
        sel("[" + MID + "]")
        mb = ev("""(() => { const b = document.querySelector('#panel .abtn[data-a="monk"]'); return b ? { cost: b.textContent, rep: !!b.querySelector('.rpt'), hk: (pActs.find(a => a.t === 'monk') || {}).hk, n: document.querySelectorAll('#panel .abtn[data-a]').length } : null })()""")
        check(mb is not None and "100" in mb["cost"], "the selected Monastery offers the Monk for 100 gold (%s)" % (mb and mb["cost"]))
        check(mb is not None and mb["rep"], "the Monk button carries the Repeat badge")
        p.screenshot(path=str(out / "monk_monastery_panel.png"))
        g1 = ev("res[0].g"); pop0 = ev("popOf(0)")
        ev("tryQueue(%s, 'monk'); 0" % MID)
        check(ev("res[0].g") == g1 - 100 and ev(MID + ".queue.length") == 1, "queuing a monk charges 100 gold")
        n0 = ev("units.filter(u => u.type === 'monk' && !u.dead).length")
        tq = ev("time")
        step(13)
        check(ev("units.filter(u => u.type === 'monk' && !u.dead).length") == n0, "no monk before 14 s")
        for _ in range(9):   # 14 s of training, then at most 6 s more while the monk's sprites load (PELoad.typeReady)
            step(1); p.wait_for_timeout(300)
            if ev("units.filter(u => u.type === 'monk' && !u.dead).length") > n0: break
        took = ev("time") - tq
        monks = ev("units.filter(u => u.type === 'monk' && !u.dead).map(u => u.id)")
        check(len(monks) == n0 + 1 and ev("popOf(0)") == pop0 + 1 and 14 <= took <= 22.5, "the monk steps out after 14 s of training (%.0f s with his sprites loading) and takes one population" % took)
        m = monks[-1]
        mon = ev("(u => ({ hp: u.hp, max: u.maxhp, spd: DEFS.monk.spd, atk: DEFS.monk.atk, name: uname(u.type, 0), set: dirSet(u) }))(" + U(m) + ")")
        check(mon["hp"] == 30 and mon["max"] == 30 and mon["spd"] == 2.0 and mon["atk"] == 0 and mon["name"] == "Monk", "30 hp, speed 2.0, no attack (%s)" % json.dumps(mon))
        # Repeat
        sel("[" + MID + "]")
        p.locator('#panel .abtn[data-a="monk"] .rpt').click()
        check(ev(MID + ".rep && " + MID + ".rep.monk") == 1, "tapping the badge turns Repeat ON for monks")
        g2 = ev("res[0].g"); step(30)
        n1 = ev("units.filter(u => u.type === 'monk' && !u.dead).length")
        check(n1 >= n0 + 2 and ev("res[0].g") <= g2 - 200, "Repeat keeps training monks (%d monks, %d gold spent in 30 s)" % (n1, g2 - ev("res[0].g")))
        p.locator('#panel .abtn[data-a="monk"] .rpt').click()
        check(ev(MID + ".rep") is None, "and turns OFF")
        ev(MID + ".queue.length = 0; 0")
        # park every monk but ours far away and out of the way
        ev("units.filter(u => u.type === 'monk' && u.id !== %d).forEach(u => { u.dead = true; u.hp = 0 }); units = units.filter(u => !u.dead); 0" % m)

        # ---------------------------------------------------------------- c. healing
        ox, oy = ev(OPEN)
        ev("(([id, x, y]) => { const u = units.find(q => q.id === id); u.x = x; u.y = y; u.path = null; u.order = {type: 'idle'}; })", [m, ox, oy])
        ev("PE_MONK.K.followSight = 0; 0")   # stand still: the range test must not be a follow test
        s1 = mk("swords", ox + 2, oy, 20)
        s_far = mk("swords", ox + 3.6, oy + 0.5, 20)
        step(2)
        g = hp(s1) - 20; hp0 = 20
        check(10.5 <= g <= 13.5, "a wounded soldier 2 tiles away gains about 6 hp/s (%.1f hp in 2 s)" % g)
        check(hp(s_far) == 20, "a soldier 3.6 tiles away is not healed")
        beam = ev("(u => !!(u._mk && u._mk.beam))(" + U(m) + ")")
        check(beam, "the healing beam is set while he heals")
        ev("(() => { selection = [%s]; zoom = 3; centreOn([%s]); const k = document.getElementById('keyCard'); if (k) k.hidden = true; })()" % (U(s1), U(m)))
        p.wait_for_timeout(1200); p.screenshot(path=str(out / "monk_heal.png"))
        t1 = ev("time"); mx = ev(U(s1) + ".maxhp")
        for _ in range(30):
            if hp(s1) >= mx: break
            step(1)
        check(hp(s1) == mx and abs((ev("time") - t1) - (mx - hp0) / 6 + 2) <= 1.6, "healing stops at max hp (%.1f of %.1f)" % (hp(s1), mx))
        # most wounded first
        a1 = mk("swords", ox + 1, oy + 1, 60); a2 = mk("swords", ox - 1, oy + 1, 15)
        step(1)
        check(hp(a2) > 15 and hp(a1) == 60, "the most wounded soldier is healed first (%.1f vs %.1f)" % (hp(a2), hp(a1)))
        ev("units.filter(u => u.id !== %d && u.team === 0 && u.type === 'swords').forEach(u => { u.dead = true }); units = units.filter(u => !u.dead); 0" % m)
        # not buildings / villagers / engines / monks
        ev("(() => { const t = buildings.find(b => b.team === 0 && b.type === 'tc'); window.__tchp = t.hp = t.maxhp - 300; })()")
        v = mk("vill", ox + 1, oy, 10); rm = mk("ram", ox - 1, oy, 50); m2 = mk("monk", ox, oy + 1, 5)
        ev("(u => { u.x = %f; u.y = %f; })(%s)" % (ox, oy + 1, U(m2)))
        ev("(() => { const mm = units.find(u => u.id === %d); mm.order = {type: 'move'}; mm.path = [[%f, %f]]; })()" % (m2, ox, oy + 1))
        step(2)
        check(hp(v) > 10, "villagers are healed by default (owner 2026-11-22: K.healVillagers on) (%.1f)" % hp(v))
        check(hp(rm) == 50, "siege engines are not healed")
        check(hp(m2) > 5, "other monks are healed too (owner 2026-11-22) (%.1f)" % hp(m2))
        check(ev("buildings.find(b => b.team === 0 && b.type === 'tc').hp") == ev("window.__tchp"), "buildings are not healed")
        ev("PE_MONK.K.healVillagers = false; 0"); v_hp = hp(v); step(1)
        check(hp(v) == v_hp, "with K.healVillagers off a villager is not healed (%.1f)" % hp(v))
        ev("PE_MONK.K.healVillagers = true; 0")
        ev("units.filter(u => u.id !== %d && u.team === 0).forEach(u => { u.dead = true }); units = units.filter(u => !u.dead); 0" % m)

        # ---------------------------------------------------------------- d. follow, flee, orders
        ev("PE_MONK.K.followSight = 8; 0")
        far_a = mk("swords", ox + 6, oy, 60); far_b = mk("swords", ox - 7, oy + 1, 20); too_far = mk("swords", ox, oy + 9.5, 5)
        step(1)
        o = ev("(u => ({ t: u.order.type, auto: !!u.order.auto, tid: u.order.target && u.order.target.id }))(" + U(m) + ")")
        check(o["t"] == "heal" and o["auto"] and o["tid"] == far_b, "an idle monk goes for the most wounded soldier within 8 tiles, not a closer one, not one 9.5 tiles off (%s)" % json.dumps(o))
        step(8)
        d = ev("(([m, t]) => { const a = units.find(u => u.id === m), b = units.find(u => u.id === t); return Math.hypot(a.x - b.x, a.y - b.y) })", [m, far_b])
        check(2.0 <= d <= 3.0 and hp(far_b) > 20, "he walked up to about 2.5 tiles and healed (%.2f tiles, hp %.1f)" % (d, hp(far_b)))
        check(hp(too_far) == 5, "the soldier 9.5 tiles off was left alone")
        ev("units.filter(u => u.id !== %d && u.team === 0).forEach(u => { u.dead = true }); units = units.filter(u => !u.dead); 0" % m)
        # flee
        ox, oy = ev(OPEN)
        ev("(([id, x, y]) => { const u = units.find(q => q.id === id); u.x = x; u.y = y; u.path = null; u.order = {type: 'idle'}; u._mk = null; })", [m, ox, oy])
        foe = mk("swords", ox + 3, oy, None, 1)
        ev("(u => { u.hold = true; u.cd = 1e9; u.stance = 'stand' })(" + U(foe) + ")")
        step(1.0)
        dd = ev("(([m, f]) => { const a = units.find(u => u.id === m), b = units.find(u => u.id === f); return Math.hypot(a.x - b.x, a.y - b.y) })", [m, foe])
        check(dd >= 3.9, "an enemy 3 tiles off sends the monk away (now %.2f tiles)" % dd)
        step(4)
        dd = ev("(([m, f]) => { const a = units.find(u => u.id === m), b = units.find(u => u.id === f); return Math.hypot(a.x - b.x, a.y - b.y) })", [m, foe])
        check(dd >= 4.0 and ev(U(m) + ".hp") == 30, "and he stays clear of it, unhurt (%.2f tiles)" % dd)
        # no follow into a melee
        ev("(([id, x, y]) => { const u = units.find(q => q.id === id); u.x = x; u.y = y; u.path = null; u.order = {type: 'idle'}; u._mk = null; })", [m, ox - 12, oy])
        ev("(u => { u.x = %f; u.y = %f; })(%s)" % (ox + 3, oy, U(foe)))
        w = mk("swords", ox + 4, oy + 0.4, 25)
        step(2)
        check(ev(U(m) + ".order.type") != "heal" and hp(w) == 25, "he does not walk into a fight to reach a wounded soldier (order %s)" % ev(U(m) + ".order.type"))
        ev("units.filter(u => u.team === 1).forEach(u => { u.dead = true }); units = units.filter(u => !u.dead); 0")
        # a right click on an enemy does not make him fight; tapHeal orders a heal
        ev("(([id, x, y]) => { const u = units.find(q => q.id === id); u.x = x; u.y = y; u.path = null; u.order = {type: 'idle'}; u._mk = null; })", [m, ox - 5, oy])
        e2 = mk("swords", ox - 40, oy - 40, None, 1)
        ev("(([m, e]) => { const a = units.find(u => u.id === m); a.order = {type: 'attack', target: units.find(u => u.id === e)}; })", [m, e2])
        step(0.2)
        check(ev(U(m) + ".order.type") != "attack", "a monk cannot be ordered to attack (order %s)" % ev(U(m) + ".order.type"))
        ev("units.filter(u => u.team === 1).forEach(u => { u.dead = true }); units = units.filter(u => !u.dead); units.filter(u => u.type === 'swords').forEach(u => { u.dead = true }); units = units.filter(u => !u.dead); 0")
        ev("PE_MONK.K.followSight = 0; 0")
        ws = mk("swords", ox + 1, oy + 6, 30)
        sel("[" + U(m) + "]")
        ok = ev("PE_MONK.tapHeal(" + U(ws) + ")")
        check(ok and ev(U(m) + ".order.type") == "heal" and ev(U(m) + ".order.target.id") == ws, "with only monks selected, tapping a wounded soldier orders the heal")
        step(12)
        check(hp(ws) > 30, "and the monk walks up and heals him (%.1f hp)" % hp(ws))
        vv = mk("vill", ox, oy + 3, 5); sel("[" + U(m) + ", " + U(vv) + "]")
        check(ev("PE_MONK.tapHeal(" + U(ws) + ")") is False, "with a villager selected too, the tap is an ordinary tap")
        ev("PE_MONK.K.followSight = 8; 0")

        # ---------------------------------------------------------------- roam
        w = ctx.new_page()
        w.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append("roam: " + str(e)))
        w.add_init_script(INIT)
        wev = lambda js, arg=None: w.evaluate(js, arg) if arg is not None else w.evaluate(js)

        def enter_world():
            w.wait_for_timeout(1200)
            w.click("#mmWorld")
            w.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = wev("PE_ROAM.err"); w.wait_for_timeout(1500)
            return err

        w.goto(WURL + "#world")
        err = enter_world()
        check(err is None, "the roam world started (%s)" % (err or "ok"))
        if not err:
            wev("selection = []; refreshPanel(true); 0")
            setup = wev("""() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); const s = freeTileAround(tc);
                const m1 = mkUnit(0, 'monk', s[0] + 0.5, s[1] + 0.5), m2 = mkUnit(0, 'monk', s[0] + 1.5, s[1] + 0.5); m2.hp = 17;
                return { m1: m1.id, m2: m2.id, roster: PE_OW.econ.roster(), grp: PE_WINDOW.group().map(u => u.type) } }""")
            check(setup["roster"].get("monk") == 2, "the roster chip counts the monks (%s)" % json.dumps(setup["roster"]))
            check("monk" in setup["grp"], "the monks are part of the group the window follows")
            wev("(m1) => { selection = []; const g = PE_ROAM.info().group; PE_ROAM.go(g.gx + 60, g.gy); }", setup["m1"])
            wev("PE_ROAM.ff(300)")
            walk = wev("""(ids) => { const g = PE_ROAM.info().group, S = PE_WINDOW.state(), ms = ids.map(id => units.find(u => u.id === id)).filter(Boolean);
                const all = [...units, ...[...S.dormant.values()].flatMap(r => r.units)].filter(u => u.type === 'monk');
                return { live: ms.length, total: all.length, dist: ms.map(u => Math.round(Math.hypot(u.x + S.ox - g.gx, u.y + S.oy - g.gy))), moved: ms.map(u => Math.round(Math.hypot(u.x - 30, u.y - 35))), roster: PE_OW.econ.roster(), hps: all.map(u => Math.round(u.hp)) } }""", [setup["m1"], setup["m2"]])
            check(walk["total"] == 2 and walk["roster"].get("monk") == 2 and walk["live"] == 2 and max(walk["dist"]) <= 15, "the monks marched with the group (within 15 tiles of its centre) and are all in the roster (%s)" % json.dumps(walk))
            check(17 not in walk["hps"] and all(h_ >= 17 for h_ in walk["hps"]), "the wounded monk is healed by the other monk as they march with the army (owner 2026-11-22: monks tag along and heal on the way; hp %s)" % walk["hps"])
            # a wounded monk asleep in a dormant chunk keeps his data
            for ddx, ddy in ((160, 0), (0, 160), (-160, 0), (0, -160)):   # the start of the world moved with the map monasteries: try every way until the villager really gets away (water and cliffs stop a walk)
                wev("([dx, dy]) => { selection = [units.find(u => u.team === 0 && u.type === 'vill')]; const g = PE_ROAM.info().group; PE_ROAM.go(g.gx + dx, g.gy + dy); PE_ROAM.ff(1500); }", [ddx, ddy])
                slept = wev("""() => { const dorm = [...PE_WINDOW.state().dormant.values()].flatMap(r => r.units).filter(u => u.type === 'monk'); return { n: dorm.length, hps: dorm.map(u => Math.round(u.hp)) } }""")
                if slept["n"] >= 1: break
            check(slept["n"] >= 1, "monks left behind sleep in dormant chunks (%s asleep; %s)" % (slept["n"], wev("({ live: units.filter(u => u.type === 'monk').length, ox: PE_WINDOW.state().ox, g: PE_ROAM.info().group, dc: PE_WINDOW.dormantCounts() })")))
            wev("PE_ROAM.ff(200)")
            slept2 = wev("""() => { const all = [...units, ...[...PE_WINDOW.state().dormant.values()].flatMap(r => r.units)].filter(u => u.type === 'monk'); return all.map(u => [Math.round(u.hp), u.maxhp]) }""")
            check(len(slept2) == 2 and all(hp_ <= 30 for hp_, _ in slept2), "both monks keep their data in a dormant chunk (monks now heal each other, so the 17 hp wound may have been healed): %s" % json.dumps(slept2))
            wev("autosaveNow()")
            w.reload(); err = enter_world()
            after = wev("""() => { const all = [...units, ...[...PE_WINDOW.state().dormant.values()].flatMap(r => r.units)].filter(u => u.type === 'monk'); return { n: all.length, hps: all.map(u => Math.round(u.hp)).sort(), restored: PE_ROAM.restored } }""")
            check(err is None and after["restored"] and after["n"] == 2 and all(h <= 30 for h in after["hps"]), "after a save and reload both monks are there with their hp (%s)" % json.dumps(after))
            w.screenshot(path=str(out / "monk_roam.png"))

        # ---------------------------------------------------------------- errors
        check(not errors, "no page errors (%s)" % "; ".join(errors[:3]))
        br.close()
    print("\nfailed: %d" % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
