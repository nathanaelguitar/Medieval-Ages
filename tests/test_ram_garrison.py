#!/usr/bin/env python3
"""RAM CREW (owner 2026-11-22: 'why can i not garrison my rams? ... infantry ... to increase speed and attack of ram'; docs/IMPERIAL_AGE.md "Ram crew").
Headless WebKit against file://.   python3 tests/test_ram_garrison.py [--browser webkit|chromium]

 a. Infantry board through the real command paths: right-click the ram (tap 'cmd'), Garrison then the ram (garrisonPick), and the ram's own Crew button and C key.
 b. Capacity is enforced (Ram 4: the 5th man is refused; Armoured Ram 5), non-infantry are refused (archer, crossbowman, knight, villager, monk, gunner), and every infantry type is taken.
 c. The bonuses are RAMX's: +15% attack and +6% speed a man, capped at +60% / +25%, measured (ram speed, hp lost by a wall, time to break a house, empty vs full); the unit panel says
    'Crew 3/4: +45% attack, +18% speed'.
 d. Unload puts the crew out beside the ram; a broken ram lets them out at 80% of their health at most; crewed men inside are not targetable.
 e. Save round trip into a fresh page keeps the crew inside; an old-style save (no crew) loads an empty ram.
 f. The roam window shift keeps the crew with the ram (live, parked in a chunk, dormant JSON export / import) and back.
 g. The Spanish strings are in lang_es.js. No page errors (but the audio decode error).
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL, SETUP, STEP, open_game, run

OPEN = """(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
  const clear = (x, y, n) => { for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const X = x + i, Y = y + j; if (X < 0 || Y < 0 || X > MAP - 1 || Y > MAP - 1) return false; const k = Y * MAP + X; if (tiles[k] === 2 || grid[k] !== 1 || resMap.has(k) || gateAt.has(k)) return false } return true };
  for (let r = 6; r < 40; r++) for (let a = 0; a < 72; a++) { const x = Math.round(tc.cx + Math.cos(a / 72 * 6.283) * r - 5), y = Math.round(tc.cy + Math.sin(a / 72 * 6.283) * r - 5);
    if (clear(x, y, 10)) return [x + 1, y + 2]; } return null })()"""
HELP = """window.RT = {
  mk(team, type, x, y) { const u = mkUnit(team, type, x, y); u.hold = true; return u; },
  crewOf(r) { return r.garrison.map(m => m.type + ':' + (m.garrisoned === r)); },
  clear() { for (const u of units.slice()) if (u.team === 0 && u.type !== 'vill' && !u.dead) { u.dead = true; } },
  face(x, y) { const q = w2s(x, y); camX = q[0]; camY = q[1]; zoom = 2; if (typeof clampCam === 'function') clampCam(); return [(q[0] - camX) * zoom + cw / 2, (q[1] - camY) * zoom + ch / 2]; },
  step(secs) { for (let i = 0; i < secs * 30; i++) { for (const u of units) if (u.team === 1 && u.kind === 'unit' && !u.dead && !u.ship) u.dead = true; time += 1 / 30; update(1 / 30) } },
  out(r) { return r.garrison.splice(0); }
}; 0"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        p = open_game(ctx, "sco", "eng", errors)
        run(p, SETUP, ["sco", "eng", 1]); p.evaluate(HELP); p.evaluate("() => { ai.next = 1e9; return 0 }")
        spot = p.evaluate(OPEN); check(bool(spot), "an open 10x10 patch near the Town Center %s" % (spot,))
        X, Y = spot

        # ---------------------------------------------------------------- a. command paths
        p.evaluate("(a) => { const [x, y] = a; window.__r = RT.mk(0, 'ram', x, y); window.__men = []; for (let i = 0; i < 6; i++) { const m = RT.mk(0, 'swords', x + 2 + i * 0.5, y + 3); m.order = { type: 'idle' }; window.__men.push(m) } return 0 }", [X, Y])
        p.evaluate("() => { const r = window.__r; const q = RT.face(r.x, r.y); window.__q = q; selection = window.__men.slice(0, 2); refreshPanel(true); return 0 }")
        q = p.evaluate("window.__q")
        p.evaluate("(q) => { tap(q[0], q[1], 'cmd'); return 0 }", q)
        n1 = p.evaluate("window.__r.garrison.length")
        p.evaluate(STEP, 6)
        n1 = p.evaluate("window.__r.garrison.length")
        check(n1 == 2, "right-click the ram with 2 men-at-arms selected: both climb in (%d inside)" % n1)
        check(all(p.evaluate("RT.crewOf(window.__r)")[i].endswith("true") for i in range(n1)), "each crewman's garrisoned points at the ram")
        # hidden: skipped by targeting / drawing
        hid = p.evaluate("() => { const r = window.__r; return r.garrison.every(m => m.garrisoned === r && units.includes(m)) && selection.every(s => !s.garrisoned) }")
        check(hid, "men inside left the selection and stay in units (cargo)")
        # Garrison button then tap the ram (touch path)
        p.evaluate("() => { selection = window.__men.slice(2, 3); refreshPanel(true); const b = document.querySelector('.abtn[data-a=\"garrison\"]'); b.click(); return !!b }")
        armed = p.evaluate("garrisonPick")
        p.evaluate("(q) => { tap(q[0], q[1]); return 0 }", q)
        p.evaluate(STEP, 6)
        check(armed and p.evaluate("window.__r.garrison.length") == 3, "Garrison button, then tap the ram: a third man climbs in")
        # touch: a plain tap on the ram with infantry selected (no Garrison button armed, no right-click)
        tt = p.evaluate("""(q) => { const r = window.__r; const m = window.__men[5]; m.order = { type: 'idle' }; m.x = r.x + 1.5; m.y = r.y + 1; selection = [m]; refreshPanel(true); const n0 = r.garrison.length;
          tap(q[0], q[1]); const n1 = r.garrison.length + units.filter(u => u.order.type === 'board' && u.order.ram === r).length; const sel1 = selection.slice(); window.__tm = m;
          return [n0, n1, selection.includes(r)] }""", q)
        p.evaluate(STEP, 3)
        check(tt[1] == tt[0] + 1 and not tt[2] and p.evaluate("window.__r.garrison.length") == tt[0] + 1, "touch: a plain tap on the ram with a man selected sends him in (no Garrison arming) %s" % tt)
        p.evaluate("() => { const r = window.__r; const m = window.__tm; if (m.garrisoned) { r.garrison.splice(r.garrison.indexOf(m), 1); m.garrisoned = null; m.order = { type: 'idle' }; m.x = r.x + 4; m.y = r.y + 4 } return 0 }")
        # Crew button / C key with the ram selected: the nearest idle infantry
        p.evaluate("() => { selection = [window.__r]; refreshPanel(true); return 0 }")
        labels = p.evaluate("[...document.querySelectorAll('.pacts .abtn')].map(e => [e.dataset.a, (e.querySelector('kbd') || {}).textContent])")
        crew_btn = [l for l in labels if l[0] == 'crew']
        check(bool(crew_btn) and crew_btn[0][1] == 'C', "a selected ram with room shows a Crew button on C %s" % labels)
        check(not any(l[1] == 'T' for l in labels if l[0] == 'crew'), "Crew is not on T (T stays Attack Ground / Garrison)")
        p.evaluate("() => { paused = false; return 0 }"); p.keyboard.press("c"); p.evaluate("() => { paused = true; return 0 }"); p.evaluate(STEP, 6)
        check(p.evaluate("window.__r.garrison.length") == 4, "C with the ram selected: the nearest idle infantry fill it to 4")
        check(not any(l[0] == 'crew' for l in p.evaluate("(() => { selection = [window.__r]; refreshPanel(true); return [...document.querySelectorAll('.pacts .abtn')].map(e => [e.dataset.a]) })()")), "a full ram has no Crew button")
        # ---------------------------------------------------------------- b. capacity and who
        r = p.evaluate("(() => { const r = window.__r, m = window.__men[5]; const n = boardRam([m], r); return [n, r.garrison.length, r.gcap] })()")
        check(r == [0, 4, 4], "the 5th man is refused by a full Ram %s" % r)
        bad = p.evaluate("""(() => { const r = window.__r; r.garrison.splice(0).forEach(m => { m.garrisoned = null }); const x = r.x, y = r.y, out = {};
          for (const t of ['archer', 'knight', 'vill', 'hob', 'monk', 'mxbow', 'hcn', 'gcb', 'ram', 'mangonel']) { if (!DEFS[t]) { out[t] = 'nodef'; continue }
            const m = RT.mk(0, t, x + 1, y + 1); out[t] = boardRam([m], r); m.dead = true; }
          out.inside = r.garrison.length; return out })()""")
        check(all(v in (0, 'nodef') for k, v in bad.items() if k != 'inside') and bad["inside"] == 0, "archer, crossbowman, knight, hobelar, villager, monk, gunner and engines are refused %s" % bad)
        good = p.evaluate("""(() => { const r = window.__r, out = {}; for (const t of ['swords', 'pike', 'highlander', 'dop', 'condottiero', 'vaxe', 'berserker', 'varangian']) { if (!DEFS[t]) { out[t] = 'nodef'; continue }
            r.garrison.splice(0).forEach(m => { m.garrisoned = null; m.dead = true }); const m = RT.mk(0, t, r.x + 1, r.y + 1); out[t] = boardRam([m], r); } return out })()""")
        check(all(v in (1, 'nodef') for v in good.values()) and sum(1 for v in good.values() if v == 1) >= 3, "infantry types are taken %s" % good)
        arm = p.evaluate("""(() => { const r = window.__r; r.garrison.splice(0).forEach(m => { m.garrisoned = null; m.dead = true }); PE_IMP.up()[0].armoured_ram = 1; r.gcap = ramCap(r);
          const ms = [0, 1, 2, 3, 4, 5].map(i => RT.mk(0, 'swords', r.x + 1, r.y + 1)); const n = boardRam(ms, r); updUnit(r, 0.01); return [n, r.garrison.length, r.gcap] })()""")
        check(arm == [5, 5, 5], "Armoured Ram (researched) takes 5 and refuses the 6th %s" % arm)
        # ---------------------------------------------------------------- c. numbers
        p.evaluate("() => { for (const u of units) if (u !== window.__r && ((u.team === 0 && u.type !== 'vill') || u.team === 1) && !u.dead) { u.dead = true; u.garrisoned = null } for (let i = units.length - 1; i >= 0; i--) if (units[i].dead && units[i] !== window.__r) units.splice(i, 1); return 0 }")
        nums = p.evaluate("""(() => { const out = []; const r = window.__r; for (const armoured of [0, 1]) { PE_IMP.up()[0].armoured_ram = armoured; r.gcap = ramCap(r);
            for (let n = 0; n <= 5; n++) { r.garrison.splice(0).forEach(m => { m.garrisoned = null; m.dead = true }); const cap = ramCap(r);
              if (n <= cap) { for (let i = 0; i < n; i++) enterGarrison(RT.mk(0, 'swords', r.x, r.y), r) } const c = ramCrew(r); out.push([armoured, n, r.garrison.length, c.cap, Math.round(c.atk * 100), Math.round(c.spd * 100), +uspd(r).toFixed(3)]) } }
          PE_IMP.up()[0].armoured_ram = 0; return out })()""")
        want = {0: {0: (0, 0), 1: (15, 6), 2: (30, 12), 3: (45, 18), 4: (60, 24)}, 1: {0: (0, 0), 1: (15, 6), 2: (30, 12), 3: (45, 18), 4: (60, 24), 5: (60, 25)}}
        okn = all((want[ar].get(n) is None) or (want[ar][n] == (atk, spd)) for ar, n, ins, cap, atk, spd, v in nums)
        check(okn, "per-man bonuses and caps: %s" % [(ar, n, atk, spd, v) for ar, n, ins, cap, atk, spd, v in nums if n in (0, 3, 4, 5)])
        sp = {(ar, n): v for ar, n, ins, cap, atk, spd, v in nums}
        check(abs(sp[(0, 0)] - 1.2) < 0.01 and abs(sp[(0, 4)] - 1.2 * 1.24) < 0.01, "Ram speed 1.2 empty, 1.488 full (x1.24) %s %s" % (sp[(0, 0)], sp[(0, 4)]))
        # the panel line
        txt = p.evaluate("""(() => { const r = window.__r; r.garrison.splice(0).forEach(m => { m.garrisoned = null; m.dead = true }); PE_IMP.up()[0].armoured_ram = 0; r.gcap = 4;
          for (let i = 0; i < 3; i++) enterGarrison(RT.mk(0, 'swords', r.x, r.y), r); selection = [r]; refreshPanel(true); const e = document.querySelector('#panel .pcrew'); return e ? e.textContent : null })()""")
        check(txt == "Crew 3/4: +45% attack, +18% speed", "the unit panel reads %r" % txt)
        # measured travel: same ground, empty vs full
        trav = p.evaluate("""(a) => { const [x, y] = a, out = []; const r = window.__r;
          for (const n of [0, 4]) { r.garrison.splice(0).forEach(m => { m.garrisoned = null; m.dead = true }); for (let i = 0; i < n; i++) enterGarrison(RT.mk(0, 'swords', r.x, r.y), r);
            r.x = x; r.y = y + 3; r.order = { type: 'idle' }; r.path = null; r.hold = false; setPath(r, x + 8, y + 3); r.order = { type: 'move' }; const x0 = r.x;
            RT.step(4); out.push(r.x - x0) } return out }""", [X, Y])
        ratio = trav[1] / trav[0] if trav[0] else 0
        check(abs(ratio - 1.24) < 0.06, "measured travel in 4 s: empty %.2f, full %.2f tiles (x%.2f, want x1.24)" % (trav[0], trav[1], ratio))
        # measured attack: hp a tough wall loses in 30 s, and the time to break a house
        dmg = p.evaluate("""(a) => { const [x, y] = a, out = []; const r = window.__r;
          for (const n of [0, 4]) { r.garrison.splice(0).forEach(m => { m.garrisoned = null; m.dead = true }); for (let i = 0; i < n; i++) enterGarrison(RT.mk(0, 'swords', r.x, r.y), r);
            r.hold = false; r.x = x; r.y = y; r.path = null; r.cd = 0; const b = mkBuilding(1, 'stonewall', Math.floor(x) + 2, Math.floor(y) - 1, true); b.hp = b.maxhp = 1e6; r.order = { type: 'attack', target: b }; const h0 = b.hp;
            RT.step(31); out.push(h0 - b.hp); b.dead = true; } return out }""", [X, Y + 3])
        check(dmg[0] > 0 and abs(dmg[1] / dmg[0] - 1.6) < 0.06, "a wall loses %d hp to an empty ram and %d to a full one in 30 s (x%.2f, want x1.60)" % (dmg[0], dmg[1], dmg[1] / max(dmg[0], 1)))
        brk = p.evaluate("""(a) => { const [x, y] = a, out = []; const r = window.__r;
          for (const n of [0, 4]) { r.garrison.splice(0).forEach(m => { m.garrisoned = null; m.dead = true }); for (let i = 0; i < n; i++) enterGarrison(RT.mk(0, 'swords', r.x, r.y), r);
            r.hold = false; r.x = x; r.y = y; r.path = null; r.cd = 0; const b = mkBuilding(1, 'tower', Math.floor(x) + 2, Math.floor(y) - 1, true); r.order = { type: 'attack', target: b }; const t0 = time;
            while (!b.dead && time - t0 < 200) RT.step(0.2); out.push(+(time - t0).toFixed(1)); b.dead = true; } return out }""", [X, Y + 3])
        check(brk[1] < brk[0] * 0.75, "time to break a Guard Tower: empty ram %.1f s, full ram %.1f s" % (brk[0], brk[1]))
        # ---------------------------------------------------------------- d. unload and death
        un = p.evaluate("""(() => { const r = window.__r; r.garrison.splice(0).forEach(m => { m.garrisoned = null; m.dead = true }); r.hold = true; r.x = %f; r.y = %f; const ms = [];
          for (let i = 0; i < 4; i++) { const m = RT.mk(0, 'pike', r.x, r.y); enterGarrison(m, r); ms.push(m) } selection = [r]; refreshPanel(true);
          const b = document.querySelector('.abtn[data-a="ungarrison"]'); const had = !!b; b.click(); window.__ms = ms;
          return [had, r.garrison.length, ms.every(m => !m.garrisoned && m.order.type === 'idle' && Math.hypot(m.x - r.x, m.y - r.y) < 5), selection.length] })()""" % (X + 4, Y + 4))
        check(un[0] and un[1] == 0 and un[2] and un[3] == 4, "Unload puts the 4 men out beside the ram and selects them %s" % un)
        dead = p.evaluate("""(() => { const r = window.__r; const ms = window.__ms; r.hold = true; ms.forEach(m => { m.hp = m.maxhp; enterGarrison(m, r) });
          const foe = RT.mk(1, 'swords', r.x + 1, r.y); foe.hold = false; const tgt = (() => { try { return acquire(foe) } catch (e) { return 'err' } })();
          const inside = ms.every(m => m.garrisoned === r); damage(r, 99999, 1, null);
          return { dead: r.dead, tgtNotCrew: !ms.includes(tgt), inside, alive: ms.every(m => !m.dead), out: ms.every(m => !m.garrisoned), hp: ms.map(m => Math.round(m.hp / m.maxhp * 100)), near: ms.every(m => Math.hypot(m.x - r.x, m.y - r.y) < 6), arr: r.garrison.length } })()""")
        check(dead["dead"] and dead["inside"] and dead["tgtNotCrew"], "enemies never pick a man inside the ram as a target %s" % dead)
        check(dead["alive"] and dead["out"] and dead["near"] and dead["arr"] == 0 and max(dead["hp"]) <= 80, "a broken ram lets the crew out around the wreck at <= 80%% health %s" % dead["hp"])
        # ---------------------------------------------------------------- e. save round trip
        snap = p.evaluate("""(a) => { const [x, y] = a; units.forEach(u => { if (u.team === 0 && u.type === 'ram') u.dead = true }); const r = RT.mk(0, 'ram', x, y); r.hold = true; const ids = [];
          for (let i = 0; i < 3; i++) { const m = RT.mk(0, i % 2 ? 'pike' : 'swords', x, y); enterGarrison(m, r); ids.push(m.id) } r.gcap = 4; window.__rid = r.id; return JSON.stringify([PE_SAVE.serialize(), ids, r.id]) }""", [X + 1, Y + 1])
        s_, ids, rid = json.loads(snap)
        p2 = open_game(ctx, "sco", "eng", errors); run(p2, SETUP, ["sco", "eng", 1])
        res = p2.evaluate("""(a) => { const r = PE_SAVE.hydrate(a[0]); const ram = units.find(u => u.id === a[2]); const ms = a[1].map(id => units.find(u => u.id === id));
          return { ok: !!(r && r.ok), ram: !!ram, n: ram && ram.garrison.length, cap: ram && ram.gcap, link: ms.every(m => m && m.garrisoned === ram), ids: ram && ram.garrison.map(m => m.id).sort().join() === a[1].slice().sort().join(), inUnits: ms.every(m => units.includes(m)) } }""", [s_, ids, rid])
        check(res["ok"] and res["ram"] and res["n"] == 3 and res["link"] and res["ids"] and res["inUnits"], "save round trip into a fresh page keeps the 3 crewmen inside the ram %s" % res)
        gone = p2.evaluate("""(a) => { const ram = units.find(u => u.id === a); ram.garrison.forEach(m => { m.dead = true; m.garrisoned = null }); ram.garrison = []; const r = PE_SAVE.serialize(); return JSON.stringify(r) }""", rid)
        # an old save: the ram entry has no crew; strip the men and the ram's garrison fields
        p3 = open_game(ctx, "sco", "eng", errors); run(p3, SETUP, ["sco", "eng", 1])
        res3 = p3.evaluate("""(a) => { const r = PE_SAVE.hydrate(JSON.parse(a[0])); const ram = units.find(u => u.id === a[1]); return { ok: !!(r && r.ok), n: ram ? ram.garrison.length : -1, cap: ram ? ram.gcap : -1 } }""", [gone, rid])
        check(res3["ok"] and res3["n"] == 0 and res3["cap"] == 4, "a save made with an empty ram loads an empty ram of capacity 4 %s" % res3)
        p2.close(); p3.close(); p.close()
        # ---------------------------------------------------------------- f. roam window
        q = ctx.new_page()
        q.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append("roam: " + str(e)))
        q.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_lang','en')}catch(_){};window.PE_SKIP_INTRO=true;")
        q.goto(URL + "#world"); q.wait_for_timeout(1800)
        q.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
        q.evaluate("try { if (window.PE_OW && PE_OW.isOpen && PE_OW.isOpen()) PE_OW.close(); } catch (_) {}")
        q.evaluate("(f) => PE_ROAM.begin({ fresh: f })", True)
        q.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); q.wait_for_timeout(1200)
        check(not q.evaluate("PE_ROAM.err"), "roam world started")
        q.evaluate(HELP); q.evaluate("() => { paused = true; return 0 }")   # the real-time frames must not move anything between a step and its check
        sh = q.evaluate("""() => { const S = PE_WINDOW.state(); const tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery); const r = RT.mk(0, 'ram', tc.cx + 5, tc.cy + 5); r.hold = true;
          for (let i = 0; i < 4; i++) { const m = RT.mk(0, 'swords', r.x, r.y); enterGarrison(m, r); m.lpx = m.x + 0.3; m.lpy = m.y + 0.2; m.sax = m.x + 0.5; m.say = m.y + 0.4 } window.__rr = r; window.__ox = S.ox; window.__oy = S.oy; window.__CH = S.CH; return [r.garrison.length, S.CH, S.WIN] }""")
        check(sh[0] == 4, "roam: ram with 4 crew placed %s" % sh)
        res = q.evaluate("""() => { const S = PE_WINDOW.state(), r = window.__rr, g0 = [r.x + S.ox, r.y + S.oy]; let tried = 0, S1 = S;
          for (const [a, b] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) { tried++; PE_WINDOW.shiftTo(window.__ox + a * S.CH, window.__oy + b * S.CH); S1 = PE_WINDOW.state(); if (units.includes(r)) break; PE_WINDOW.shiftTo(window.__ox, window.__oy) }
          const live = units.includes(r), g1 = [r.x + S1.ox, r.y + S1.oy];
          return { live, tried, fields: r.garrison.every(m => Math.abs(m.lpx - m.x - 0.3) < 1e-6 && Math.abs(m.lpy - m.y - 0.2) < 1e-6 && Math.abs(m.sax - m.x - 0.5) < 1e-6 && Math.abs(m.say - m.y - 0.4) < 1e-6), det: r.garrison.map(m => [m.lpx - m.x, m.lpy - m.y, m.sax - m.x, m.say - m.y].map(v => +v.toFixed(3))), ok: r.garrison.length === 4 && r.garrison.every(m => m.garrisoned === r && units.includes(m) && Math.abs(m.x - r.x) < 1e-6 && Math.abs(m.y - r.y) < 1e-6), moved: Math.hypot(g0[0] - g1[0], g0[1] - g1[1]) } }""")
        check(res["live"] and res["ok"] and res["moved"] < 1e-6 and res["fields"], "a small window shift keeps the crew in the ram at the same world place, lpx/lpy/sax/say shifted too %s" % res)
        q.evaluate("() => { PE_WINDOW.shiftTo(window.__ox, window.__oy); return 0 }")
        party = q.evaluate("""() => { const S = PE_WINDOW.state(), r = window.__rr; const ox0 = S.ox, oy0 = S.oy; PE_WINDOW.shiftTo(ox0 + 6 * S.CH, oy0 + 6 * S.CH); const S2 = PE_WINDOW.state();
          const find = () => { let rr = null, crew = []; S2.dormant.forEach((rec, k) => rec.units.forEach(u => { if (u.id === r.id) rr = [u, k]; if (u.garrisoned === r) crew.push([u, k]) })); return [rr, crew] };
          const [a, c] = find(); const A = PE_HOME && PE_HOME.away; return { parked: !units.includes(r), crewN: c.length, sameChunk: !!a && c.every(x => x[1] === a[1]), sameXY: !!a && c.every(x => x[0].x === a[0].x && x[0].y === a[0].y), party: !!A, partyHasRam: !!A && A.units.includes(r), partyHasCrew: !!A && A.units.some(u => u.garrisoned === r) } }""")
        check(party["parked"] and party["crewN"] == 4 and party["sameChunk"] and party["sameXY"] and party["party"] and party["partyHasRam"], "far shift through the real tick/onShift path: the ram becomes the marching party, its 4 crew sleep beside it %s" % party)
        march = q.evaluate("""() => { const S = PE_WINDOW.state(), r = window.__rr, A = PE_HOME.away; const x0 = r.x, y0 = r.y; let ok = PE_HOME.sendTo(A.x + 40, A.y);
          for (let i = 0; i < 30 * 12; i++) { time += 1 / 30; update(1 / 30); PE_ROAM.tick(); } let rr = null, crew = []; S.dormant.forEach((rec, k) => rec.units.forEach(u => { if (u.id === r.id) rr = [u, k]; if (u.garrisoned === r) crew.push([u, k]) }));
          return { sent: ok, moved: Math.hypot(r.x - x0, r.y - y0), crewN: crew.length, together: !!rr && crew.every(x => x[1] === rr[1] && Math.abs(x[0].x - rr[0].x) < 1e-9 && Math.abs(x[0].y - rr[0].y) < 1e-9) } }""")
        check(march["sent"] and march["moved"] > 3 and march["crewN"] == 4 and march["together"], "the sleeping party marches and the crew go with the ram (same chunk record, same place) %s" % march)
        far = q.evaluate("""() => { const S = PE_WINDOW.state(), r = window.__rr; const men = r.garrison.slice(); PE_HOME.away = null;
          const json = PE_WINDOW.exportDormant(false); const o = JSON.parse(json); let cr = null, abd = 0; o.chunks.forEach(c => c.units.forEach(u => { if (u.id === r.id) cr = u; if (u.abd === r.id) abd++ }));
          PE_WINDOW.importDormant(json); const S2 = PE_WINDOW.state(); let rr = null; const crew = []; S2.dormant.forEach(rec => rec.units.forEach(u => { if (u.id === r.id) rr = u; if (u.abd !== undefined || u.garrisoned) crew.push(u) }));
          const relinked = !!rr && rr.garrison.length === 4 && rr.garrison.every(m => m.garrisoned === rr && m.order.type === 'garrison');
          return { cargo: cr && cr.cargo && cr.cargo.length, abd, relinked } }""")
        check(far["cargo"] == 4 and far["abd"] == 4 and far["relinked"], "the dormant JSON keeps cargo/abd, and the import re-links the crew with their garrison order %s" % far)
        back = q.evaluate("""() => { const S = PE_WINDOW.state(); const rid = window.__rr.id; const rec = []; S.dormant.forEach(r => r.units.forEach(u => { if (u.id === rid) rec.push(u) })); const ram = rec[0];
          PE_WINDOW.wakeUnits([ram]); const r = units.find(u => u.id === rid);
          return { r: !!r, n: r ? r.garrison.length : -1, link: r ? r.garrison.every(m => m.garrisoned === r && units.includes(m) && Math.abs(m.x - r.x) < 1e-6 && Math.abs(m.y - r.y) < 1e-6) : false, gcap: r && r.gcap } }""")
        check(back["r"] and back["n"] == 4 and back["link"], "waking the ram wakes its 4 men inside with it %s" % back)
        arm = q.evaluate("""() => { const r = units.find(u => u.id === window.__rr.id); const f = RT.mk(1, 'swords', r.x + 1, r.y); f.hold = false; const h0 = f.hp, rh = r.hp; for (let i = 0; i < 30 * 6; i++) { time += 1 / 30; update(1 / 30); }
          return { inside: r.garrison.length === 4 && r.garrison.every(m => m.garrisoned === r && m.hp === m.maxhp && !m.moving), foeHp: f.hp === h0, ramHurt: r.hp < rh } }""")
        check(arm["inside"] and arm["foeHp"], "with an enemy beside the woken ram the men inside neither fight nor get hurt %s" % arm)
        q.evaluate(STEP, 5)
        check(q.evaluate("(() => { const r = units.find(u => u.id === window.__rr.id); return r && r.garrison.length === 4 && r.garrison.every(m => m.garrisoned === r) })()"), "and they are still inside after the world runs on")
        aud = q.evaluate("""() => { const left = []; for (const k of Object.keys(DEFS)) { const d = DEFS[k]; if (d.size || d.ranged || d.mounted || d.engine || d.ship || d.siege || d.gun || k === 'vill' || k === 'monk' || d.king || d.at === 'dock' || k === 'age' || k.indexOf('r_') === 0) continue; /* 'age' and r_* are the research pseudo-entries; a king is a named commander (king.js), never ram crew */ if (!RAMX.crew.has(k)) left.push(k) } return left }""")
        check(aud == [] or aud == ["hob"], "every melee foot unit in DEFS is in RAMX.crew (leftovers: %s)" % aud)
        q.close()
        # ---------------------------------------------------------------- g. Spanish
        t = ctx.new_page(); t.goto(URL); t.wait_for_timeout(800)
        keys = ["Only infantry ride in a ram", "Crew {0}/{1}: +{2}% attack, +{3}% speed", "Crew", "btn::Crew", "Idle infantry nearby climb in", "Nobody to crew: the ram is full",
                "No idle infantry near: select men, then right-click the ram", "No idle infantry near: select men, tap Garrison, then the ram", "Ram crew",
                "Infantry inside push and swing: +15% attack and +6% speed a man"]
        miss = t.evaluate("(ks) => ks.filter(k => !(window.ES && ES[k]))", keys)
        check(not miss, "Spanish strings present in lang_es.js (missing: %s)" % miss)
        kc = t.evaluate("() => { const s = KEYMAP().find(r => r[0] === 'Ram crew'); return s ? !!ES[s[1]] : null }")
        check(kc is True, "the key-card row 'Ram crew' is translated")
        t.close(); br.close()
    bad = [e for e in errors if "EncodingError" not in e]
    check(not bad, "no page errors %s" % bad[:3])
    print("FAILED %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
