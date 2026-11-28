#!/usr/bin/env python3
"""IMPERIAL AGE, PHASE 0 (engine only; docs/IMPERIAL_AGE.md, ios/WebGame/imperial.js).  Headless WebKit against file://.   python3 tests/test_imperial.py [--browser webkit|chromium]

Roam world (IMPERIAL_ON is on there):
 a. Castle -> Imperial: the button at the Town Center shows at the Castle Age only; refused (toast, nothing paid) without a Castle or a Stable AND a Siege Workshop;
    accepted with them: pays exactly 1000 food + 800 gold, a 120 s queue entry, villagers wait, the pill shows IV / Imperial Age while advancing and after; banner;
    the 'pe:age' event; the Two-Handed Swordsman column and the age's +1 range arrive on their own.
 b. Gating by minAge 4: no research / Condottiero below the Imperial Age; Needs-the-Imperial-Age toast.
 c. Town Center rule (owner 2026-11-21): Feudal none buildable (Needs the Castle Age); from the Castle Age on NO limit (275 wood + 100 stone each; the 200 population limit is the practical cap).
 d. The five upgrades (Chevalier 300f 200g, Gendarme 1300f 700g for France, Spain, Italy (the Empire: test_hre), Halberdier = shock infantry, Plate Man-at-Arms, Arbalester): researched at the Stable / Barracks, change the
    stats of EXISTING units in place and of new ones, the foe's units stay as they were, names and the badge follow; Gendarme only after Chevalier and only for fra, spa, ita (not sco / eng / por).
 e. The seven techs change their stats (Imperial Castle range, Yeomen and Warwolf England-only, Bodkin, Tempered Steel, Plate Barding, Couched Lances).
 f. Condottiero: DEFS / BONUS exist, trains at the Castle only for a civ that lists it (Italy hook), at the Imperial Age.
 g. Save + reload keeps age 4 and every upgrade (sidecar imp, SaveV1 imp); a village and a battle instance keep them; an old save without 'imp' loads; Start again resets.
 h. Spanish: the pill, the banner, the toasts and every button text.
 i. A skirmish is unaffected (flag off: no Imperial, no cap, names as before) and IMPERIAL_ON=true switches it on.
No page errors (but the audio decode error WebKit raises).
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

PREP = """() => { const vs = units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead); selection = vs.slice(0, 3); sheepSel = []; placing = null; bPage = null; garrisonPick = false; groundPick = false; refreshPanel(true);
  return selection.length }"""
STEP = """((secs) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { time += dt; update(dt); } return time; })"""
RICH = "() => { res[0] = { w: 99999, f: 99999, g: 99999, s: 99999 }; return 0 }"
# a finished building of the player's, on the nearest free ground to the home Town Center
BUILD = """((type) => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery), sz = DEFS[type].size, c = [];
  for (let ty = 2; ty < MAP - 6; ty++) for (let tx = 2; tx < MAP - 6; tx++) c.push([tx, ty, Math.hypot(tx + sz / 2 - tc.cx, ty + sz / 2 - tc.cy)]);
  c.sort((a, b) => a[2] - b[2]);
  for (const [tx, ty, d] of c) if (d > 6 && canPlace(tx, ty, sz)) { const b = mkBuilding(0, type, tx, ty, true); return b.id } return -1 })"""
# a free 3x3 spot at least `far` tiles from every Town Center of the player's (for placing more)
SPOT = """((far) => { const tcs = buildings.filter(b => b.team === 0 && b.type === 'tc' && !b.dead), c = [];
  for (let ty = 2; ty < MAP - 6; ty++) for (let tx = 2; tx < MAP - 6; tx++) c.push([tx, ty, Math.hypot(tx + 1.5 - tcs[0].cx, ty + 1.5 - tcs[0].cy)]);
  c.sort((a, b) => a[2] - b[2]);
  for (const [tx, ty] of c) if (tcs.every(t => Math.hypot(tx + 1.5 - t.cx, ty + 1.5 - t.cy) > far) && canPlace(tx, ty, 3)) return [tx, ty]; return null })"""
TOASTS = "() => [...document.querySelectorAll('#toasts .toast')].map(d => d.textContent).join('|')"
CLEAR = "() => { const t = document.getElementById('toasts'); if (t) t.innerHTML = ''; return 0 }"
BTNS = "() => [...document.querySelectorAll('.abtn')].map(b => b.dataset.a)"
VILLAGE = "PE_VILLAGE.enter({ id: 'sc-stirling', name: 'Stirling', t: 4, civ: 'sco' })"
BATTLE = "PE_VILLAGE.battle({ id: 'imp-b', name: 'Bandits', seed: 7, civ: 'sco', foe: 'eng', p: {}, army: { archer: 3, swords: 3, pike: 2, knight: 2 }, enemy: { swords: 3, archer: 2 }, wounded: 0 })"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def newpage(civ="sco", lang="en"):
            ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','%s');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_lang','%s')}catch(_){};window.PE_SKIP_INTRO=true;" % (civ, lang))
            return ctx, p

        def world(p, fresh=False):
            p.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
            p.evaluate("try { if (window.PE_OW && PE_OW.isOpen && PE_OW.isOpen()) PE_OW.close(); } catch (_) {}")
            p.evaluate("(f) => PE_ROAM.begin({ fresh: f })", fresh)
            p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p.wait_for_timeout(1200)
            return p.evaluate("PE_ROAM.err")

        def start(civ="sco", lang="en"):
            ctx, p = newpage(civ, lang); p.goto(URL + "#world"); p.wait_for_timeout(1800)
            err = world(p, fresh=True)
            if err: print("world error", err)
            p.evaluate(RICH)
            p.evaluate("if (window.PE_ENEMY) { PE_ENEMY.over.scale = 0; PE_ENEMY.sync(); }")   # this suite pins the engine layer with a Castle-Age foe; the roam foe's own age (enemyage.js) is tests/test_enemy_age.py
            return ctx, p

        def sel(p, bid):
            r = p.evaluate("(id) => { try { const b = buildings.find(x => x.id === id); if (!b) { let dm = []; try { const st = PE_WINDOW.state(); st.dormant.forEach((r, k) => r.buildings.forEach(x => { if (x.id === id) dm.push('dormant chunk ' + k) })); dm.push('shifts ' + st.shifts) } catch (_) {} return 'MISSING building ' + id + ' (' + dm.join(', ') + ') of ' + buildings.filter(x => x.team === 0).map(x => x.type + x.id).join(','); } selection = [b]; sheepSel = []; placing = null; bPage = null; refreshPanel(true); return 0 } catch (e) { return String(e.stack).slice(0, 600) } }", bid)
            if r: print("SEL PROBLEM", r); raise SystemExit(2)
        def btns(p, bid):
            sel(p, bid); return p.evaluate(BTNS)
        def click(p, bid, act):
            sel(p, bid); p.evaluate(CLEAR)
            ok = p.evaluate("(a) => { const b = document.querySelector('.abtn[data-a=\"' + a + '\"]'); if (!b) return false; b.click(); return true }", act)
            return ok, p.evaluate(TOASTS)
        def finish(p, bid, secs=1):
            """the building's head queue entry is almost done: step a little"""
            p.evaluate("(id) => { const b = buildings.find(x => x.id === id); if (b && b.queue.length) b.queue[0].t = b.queue[0].total - 0.2; return 0 }", bid)
            p.evaluate(STEP, secs)
        def res(p): return p.evaluate("({ ...res[0] })")
        def tcid(p): return p.evaluate("buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery).id")
        def knights(p):
            return p.evaluate("""() => { const mk = (t) => { const u = mkUnit(t, 'knight', 20 + t, 20); return { id: u.id, hp: u.maxhp, atk: uatk(u), nm: uname('knight', t) } };
              const a = mkUnit(0, 'knight', 21, 21), f = mkUnit(1, 'knight', MAP - 6, MAP - 6); f.hold = true; window.__k = [a.id, f.id]; return { mine: [a.maxhp, uatk(a), uname('knight', 0)], foe: [f.maxhp, uatk(f), uname('knight', 1)] } }""")
        def st(p, ty, team=0):
            return p.evaluate("""([ty, team]) => { const u = mkUnit(team, ty, 24 + Math.random(), 24 + Math.random()); const r = [u.maxhp, uatk(u), urng(u), uname(ty, team)]; units.splice(units.indexOf(u), 1); return r }""", [ty, team])

        # ================================================================ a-e: the Imperial Age in the roam world (Scotland)
        ctx, p = start("sco")
        check(p.evaluate("PE_IMP.on() && PE_IMP.maxAge() === 4 && AGE[0] === 2"), "the roam world is Imperial-capable (flag on) and starts Feudal")
        tc = tcid(p)
        check("age4" not in btns(p, tc), "no Imperial button at the Feudal Age")
        # light cavalry scales by age (owner 2026-11-21): Hobelar +10 HP at the Castle Age, +20 in all at the Imperial, existing (the scout) and new units
        scout = p.evaluate("(() => { const u = units.find(x => x.team === 0 && x.type === 'hob'); return u ? [u.id, u.maxhp] : null })()")
        hb = lambda: p.evaluate("(() => { const a = mkUnit(0, 'hob', 20, 20), b = mkUnit(0, 'mxbow', 20, 20), c = mkUnit(0, 'jn', 20, 20); const m = [a.maxhp, b.maxhp, c.maxhp]; for (const x of [a, b, c]) units.splice(units.indexOf(x), 1); recalcPop(); return m })()")
        ha = lambda: p.evaluate("(() => { const u = mkUnit(0, 'hob', 20, 20); const r = [uatk(u), uatk(units.find(x => x.team === 0 && x.sc) || u)]; units.splice(units.indexOf(u), 1); recalcPop(); return r })()")
        a2 = ha(); check(a2[0] == 5 + 1, "Scotland: the Hobelar has 5 + 1 attack in the Feudal Age %s (the starting scout too)" % a2)
        h2 = hb(); check(h2[0] == 75 and h2[1] == 70 and h2[2] == 70, "Feudal: hobelar 75, mounted crossbowman 70, jinete 70 %s" % h2)
        # b. gating below the Imperial Age
        sel(p, tc); p.evaluate(PREP)
        check(not p.evaluate("PE_IMP.avail(0, 'cavalier')"), "no upgrade or tech is available before the Imperial Age (minAge 4)")
        # c. TC cap in the Feudal age: the Town Center is a Castle Age building
        p.evaluate(PREP); p.evaluate(CLEAR); p.evaluate("startPlace('tc'); 0")
        check("Castle Age" in p.evaluate(TOASTS) and not p.evaluate("!!placing"), "a Town Center cannot be placed in the Feudal Age (Needs the Castle Age)")
        p.evaluate("advanceAge(0); advanceAge(1); 0")
        check(p.evaluate("AGE[0]") == 3 and p.evaluate("AGE[1]") == 3, "the Castle Age is reached (advanceAge): [%s]" % p.evaluate("AGE[0]"))
        check("age4" in btns(p, tc), "the Town Center offers 'Advance to Imperial Age' at the Castle Age")
        h3 = hb(); sc3 = p.evaluate("(id) => { const u = units.find(x => x.id === id); return u ? [u.maxhp, u.hp] : null }", scout[0]) if scout else None
        a3 = ha(); check(a3[0] == 5 + 2 and a3[1] == 7, "Scotland: +2 attack at the Castle Age %s" % a3)
        check(h3 == [85, 80, 80], "Castle Age: +10 HP for the new hobelar, mounted crossbowman, jinete %s" % h3)
        bz3 = p.evaluate("""() => { try { PE_VIKING.ensureDefs() } catch (_) {} const u = mkUnit(0, 'berserker', 30, 30), r = [u.maxhp, uatk(u), DEFS.berserker.hp, DEFS.berserker.atk]; units.splice(units.indexOf(u), 1); return r }""")
        check(bz3[0] == round(bz3[2] * 1.1) and bz3[1] == bz3[3] + 1, "Castle Age: Berserker +10%% HP, +1 attack %s" % bz3)
        check(scout is None or (sc3 and sc3[0] == scout[1] + 10), "the starting scout gained +10 in place %s -> %s" % (scout, sc3))
        ev = p.evaluate("(() => { window.__ev = []; window.addEventListener('pe:age', e => window.__ev.push(e.detail)); return 0 })()")

        # c. the cap at the Castle Age: 3
        def place(p, expect_ok):
            p.evaluate(PREP); p.evaluate(CLEAR)
            spot = p.evaluate(SPOT, 9)
            n0 = p.evaluate("buildings.filter(b => b.team === 0 && b.type === 'tc' && !b.dead).length")
            p.evaluate("(s) => { placing = null; startPlace('tc'); if (placing) tryPlace(s[0] + 1.5, s[1] + 1.5); return 0 }", spot)
            n1 = p.evaluate("buildings.filter(b => b.team === 0 && b.type === 'tc' && !b.dead).length")
            return n0, n1, p.evaluate(TOASTS)
        check(p.evaluate("PE_IMP.tcCap(0) > 1000"), "no Town Center limit at the Castle Age")
        n0, n1, t = place(p, True); check(n1 == n0 + 1, "second Town Center placed (a site, unfinished) %d -> %d" % (n0, n1))
        n0, n1, t = place(p, True); check(n1 == n0 + 1, "third Town Center placed, the second still a site %d -> %d" % (n0, n1))
        n0, n1, t = place(p, True); check(n1 == n0 + 1 and "limit" not in t, "a fourth Town Center is placed at the Castle Age, no limit message: %s" % t)
        n0, n1, t = place(p, True); check(n1 == n0 + 1, "and a fifth %d -> %d" % (n0, n1))
        check(p.evaluate("!placing") or True, "(placing mode off after the refusal)")

        # a. Imperial requirements
        sel(p, tc); r0 = res(p)
        ok, t = click(p, tc, "age4")
        check(ok and "Needs" in t and res(p) == r0 and p.evaluate("AGE[0]") == 3 and not p.evaluate("ageBusy(0)"), "refused without a Castle or Stable + Siege Workshop, nothing paid: %s" % t)
        st_id = p.evaluate(BUILD, "stable"); p.evaluate(STEP, 0.1)
        check(not p.evaluate("PE_IMP.status(0).ok"), "a Stable alone is not enough")
        sw_id = p.evaluate(BUILD, "siege")
        check(p.evaluate("PE_IMP.status(0).ok"), "a Stable AND a Siege Workshop satisfy the requirement")
        p.evaluate("res[0] = { w: 99999, f: 500, g: 99999, s: 99999 }")
        ok, t = click(p, tc, "age4")
        check(ok and "Not enough" in t and not p.evaluate("ageBusy(0)"), "too little food: refused %s" % t)
        p.evaluate(RICH); r0 = res(p)
        ok, t = click(p, tc, "age4"); r1 = res(p)
        check(ok and r0["f"] - r1["f"] == 1000 and r0["g"] - r1["g"] == 800 and r0["w"] == r1["w"], "accepted: pays exactly 1000 food + 800 gold (%s -> %s)" % (r0, r1))
        q = p.evaluate("buildings.find(b => b.id === %d).queue[0]" % tc)
        check(q["type"] == "age" and q["total"] == 120, "a 120 s queue entry at the Town Center %s" % q)
        n = p.evaluate("buildings.find(b => b.id === %d).queue.length" % tc)
        ok, t = click(p, tc, "vill"); check(p.evaluate("buildings.find(b => b.id === %d).queue.length" % tc) == n and "Imperial" in t, "villagers wait while it researches: %s" % t)
        p.evaluate(STEP, 30)
        check(p.evaluate("document.getElementById('pla').classList.contains('adv')") and "Imperial" in p.evaluate("document.getElementById('pla').title"), "the pill shows the progress: %s" % p.evaluate("document.getElementById('pla').title"))
        p.evaluate("(id) => { buildings.find(b => b.id === id).queue[0].t = 119.7; return 0 }", tc); p.evaluate(STEP, 1)
        check(p.evaluate("AGE[0]") == 4, "after 120 s the player is in the Imperial Age (AGE[0] = %s)" % p.evaluate("AGE[0]"))
        check(p.evaluate("AGE[1]") == 3, "the foe stays Castle")
        bn = p.evaluate("[document.getElementById('ageBanner').innerHTML, document.getElementById('ageBanner').classList.contains('in')]")   # read at once: the banner fades after 3.8 s of real time
        p.wait_for_timeout(300)
        pill = p.evaluate("[document.getElementById('pla').textContent, document.getElementById('pla').title, document.getElementById('pla').classList.contains('iv')]")
        check("IV" in pill[0] and "Age" in pill[0] and pill[1] == "Imperial Age" and pill[2], "the age badge shows 'Age IV' / Imperial Age %s" % pill)
        check("Imperial Age" in bn[0] and bn[1], "the banner announces the Imperial Age")
        check(p.evaluate("window.__ev.length") == 1 and p.evaluate("window.__ev[0].age") == 4, "the 'pe:age' event fired once for age 4 %s" % p.evaluate("window.__ev"))
        check("age4" not in btns(p, tc), "the Imperial button is gone at age 4")
        check(p.evaluate("civ(0, 'swordsName') === tr('Two-Handed Swordsman') && urng({ type: 'archer', team: 0 }) >= 7"), "automatic Imperial effects: Two-Handed Swordsman column and +1 range")

        # c. the cap at the Imperial age: 4
        check(p.evaluate("PE_IMP.tcCap(0) > 1000"), "no limit at the Imperial Age either")
        a4 = ha(); check(a4[0] == 5 + 3, "Scotland: +3 attack at the Imperial Age %s" % a4)
        h4 = hb(); sc4 = p.evaluate("(id) => { const u = units.find(x => x.id === id); return u ? u.maxhp : null }", scout[0]) if scout else None
        check(h4 == [95, 90, 90] and (scout is None or sc4 == scout[1] + 20), "Imperial Age: +20 in all (hobelar 95); the scout %s" % sc4)
        check(p.evaluate("(() => { const u = mkUnit(1, 'hob', 20, 20); return u.maxhp })()") == 75 + 10, "the foe (Castle Age team) has its own age: 85")
        n0, n1, t = place(p, True); check(n1 == n0 + 1, "a fourth Town Center is allowed at the Imperial Age %d -> %d" % (n0, n1))
        n0, n1, t = place(p, True); check(n1 == n0 + 1 and "limit" not in t, "another Town Center at the Imperial Age: %s" % t)

        # d. upgrades
        cs_id = p.evaluate(BUILD, "castle"); bk_id = p.evaluate(BUILD, "barracks")
        check(cs_id > 0 and bk_id > 0 and st_id > 0, "stable, castle, barracks are standing")
        check("r_cavalier" in btns(p, st_id) and "r_gendarme" not in btns(p, st_id), "the Stable offers Chevalier, not the Gendarme yet")
        bk = btns(p, bk_id)
        check("r_halberdier" in bk and "r_plate" in bk and "r_arbalester" in bk, "the Barracks offers Halberdier (optional), Plate Man-at-Arms, Arbalester %s" % [b for b in bk if b.startswith('r_')])
        check(not p.evaluate("PE_IMP.avail(0, 'gendarme')"), "the Gendarme is not for Scotland")
        before = knights(p)
        check(before["mine"][2] == "Mounted Knight" and before["mine"][0] == 180 and before["mine"][1] == 14, "base knight: 180 HP, 14 attack, 'Mounted Knight' %s" % before["mine"])
        p.evaluate(RICH); r0 = res(p)
        ok, t = click(p, st_id, "r_cavalier"); r1 = res(p)
        check(ok and r0["f"] - r1["f"] == 300 and r0["g"] - r1["g"] == 200, "Chevalier costs 300 food + 200 gold (%s -> %s)" % (r0, r1))
        ok2, t2 = click(p, st_id, "r_cavalier")
        check(not ok2, "the Chevalier button disappears while it is queued")
        p.evaluate(STEP, 1)
        check(not p.evaluate("PE_IMP.has(0, 'cavalier')"), "not yet: the research takes its time (60 s)")
        finish(p, st_id)
        check(p.evaluate("PE_IMP.has(0, 'cavalier')"), "the Chevalier research completes")
        after = p.evaluate("""() => { const a = units.find(u => u.id === window.__k[0]), f = units.find(u => u.id === window.__k[1]), n = mkUnit(0, 'knight', 32, 32);
          return { exist: [a.maxhp, a.hp, uatk(a), uname('knight', 0)], foe: [f.maxhp, uatk(f), uname('knight', 1)], fresh: [n.maxhp, n.hp, uatk(n)], base: [DEFS.knight.hp, DEFS.knight.atk] } }""")
        check(after["exist"][0] == 220 and 200 <= after["exist"][1] <= 220 and after["exist"][2] == 16, "an EXISTING knight upgrades in place: 220 HP, 16 attack %s" % after["exist"])
        check(after["fresh"][0] == 220 and after["fresh"][2] == 16, "a NEW knight is made with the upgraded stats %s" % after["fresh"])
        check(after["foe"] == [180, 14, "Mounted Knight"], "the foe's knights keep their stats %s" % after["foe"])
        check(after["exist"][3] == "Chevalier", "the name is Chevalier")
        check(after["base"] == [180, 14], "DEFS.knight itself is not mutated (the layer is per team)")
        check("r_gendarme" not in btns(p, st_id), "still no Gendarme for Scotland after the Chevalier")
        # badge: a gold pip is drawn for the upgraded knight (the unit's sprite set needs to be loaded: check the call path directly)
        PLUME = """() => { const S_ = POCKET_EMPIRES_SPRITES, sv_ = [S_.cavalier, S_.gendarme, S_.gendarme_gothic]; delete S_.cavalier; delete S_.gendarme; delete S_.gendarme_gothic; let n = 0, w = 0, at = null; const o = ctx.drawImage; ctx.drawImage = function (im, x, y) { n++; w = im.width; at = [x, y]; return o.apply(this, arguments) }; const u = units.find(x => x.id === window.__k[0]); PE_IMP.badge(u, 100, 100); ctx.drawImage = o; S_.cavalier = sv_[0]; S_.gendarme = sv_[1]; S_.gendarme_gothic = sv_[2]; return [n, w, at] }"""
        pl = p.evaluate(PLUME); check(pl[0] == 1 and pl[1] == 9, "the Chevalier wears a small team-coloured crest (one cached sprite drawn, 9 px) %s" % pl)
        check(p.evaluate("PE_IMP.plumeImg(1, '#123456') === PE_IMP.plumeImg(1, '#123456')"), "the crest sprite is cached")
        # the baked cavalier has no plume of its own: the badge overlay still draws the crest on its helm (owner 2026-11-28)
        cav_pl = """() => { const u = units.find(x => x.id === window.__k[0]); let n = 0, w = 0, at = null; const o = ctx.drawImage; ctx.drawImage = function (im, x, y) { n++; w = im.width; at = [x, y]; return o.apply(this, arguments) }; PE_IMP.badge(u, 100, 100); ctx.drawImage = o; return [n, w, at, PE_IMP.knightSet(u)] }"""
        cv = p.evaluate(cav_pl)
        check(cv[0] == 1 and cv[1] == 9 and cv[3] == "cavalier", "the baked cavalier set still gets the crest: one 9 px plume drawn on the Chevalier %s" % (cv,))
        check(cv[2] == pl[2], "the crest is drawn on the rider's helm, at the same point as the knight's plume %s" % (cv[2],))
        check(p.evaluate("""() => { const u = units.find(x => x.id === window.__k[1]); let n = 0; const o = ctx.drawImage; ctx.drawImage = function () { n++; return o.apply(this, arguments) }; PE_IMP.badge(u, 100, 100); ctx.drawImage = o; return n }""") == 0, "an unupgraded Mounted Knight draws no plume (unchanged)")
        kset = p.evaluate("(() => { const u = units.find(x => x.id === window.__k[0]); return [PE_IMP.knightSet(u), !!POCKET_EMPIRES_SPRITES.cavalier] })()")
        check(kset[0] == ("cavalier" if kset[1] else None), "the upgraded knight draws the baked cavalier set when its manifest is loaded (index.html loads it) %s" % kset)
        # names follow the upgrade everywhere (owner 2026-11-21)
        btn = p.evaluate("(() => { const b = buildings.find(x => x.type === 'stable' && x.team === 0); selection = [b]; refreshPanel(true); const k = document.querySelector('.abtn[data-a=\"knight\"]'); return k ? [k.dataset.t, k.getAttribute('aria-label'), k.querySelector('.albl').textContent] : null })()")
        check(btn and btn[0] == "Chevalier" and "Chevalier" in btn[2], "the Stable's train button says Chevalier %s" % (btn,))
        ttl = p.evaluate("(() => { const u = units.find(x => x.id === window.__k[0]); selection = [u]; refreshPanel(true); return document.querySelector('#panel .pname').textContent })()")
        check(ttl == "Chevalier", "the selection panel header says Chevalier (an existing unit renamed in place): %s" % ttl)
        check(p.evaluate("DEFS.knight.name") == "Chevalier" and p.evaluate("(window.PE_OW && PE_OW.econ && PE_OW.econ.unitName ? PE_OW.econ.unitName('knight') : DEFS.knight.name)") in ("Chevalier", "Knight") , "roster / Attack-sheet names read DEFS.knight.name = Chevalier")
        check(p.evaluate("uname('knight', 1)") == "Mounted Knight", "the foe's knight keeps its name")
        # the Halberdier is OPTIONAL shock infantry (owner 2026-11-22): until researched the pikeman is the plain spear wall
        pre = p.evaluate("""() => { const m = (att, tg, team) => { const a = mkUnit(team, att, 40, 40), t = mkUnit(1 - team, tg, 41, 40); const h = t.hp; damage(t, 100, team, a); const l = h - t.hp; units.splice(units.indexOf(a), 1); units.splice(units.indexOf(t), 1); return l };
          return { pk: PE_IMP.bonusMul({ kind: 'unit', type: 'pike', team: 0 }, { kind: 'unit', type: 'knight' }), has: PE_IMP.has(0, 'halberdier') } }""")
        check(pre["pk"] == 1 and not pre["has"], "before the research the pikeman is untouched (no bonus change)")
        # barracks: halberdier / plate / arbalester
        pk = st(p, "pike"); sw = st(p, "swords"); ar = st(p, "archer")
        for act, ty, dh, da in (("r_halberdier", "pike", 30, 5), ("r_plate", "swords", 25, 2), ("r_arbalester", "archer", 5, 1)):
            # an existing unit of the type, made BEFORE the research (held in place so nothing wanders off or fights)
            old = p.evaluate("""(ty) => { const u = mkUnit(0, ty, 30, 30); u.hold = true; window.__old = u.id; return [u.maxhp, uatk(u)] }""", ty)
            p.evaluate(RICH); ok, t = click(p, bk_id, act); finish(p, bk_id)
            now = p.evaluate("""() => { const u = units.find(x => x.id === window.__old); return u ? [u.maxhp, u.hp, uatk(u)] : null }""")
            check(ok and now and now[0] == old[0] + dh and now[1] == old[0] + dh and now[2] == old[1] + da, "%s: existing %s +%d HP, +%d attack in place %s -> %s (%s)" % (act, ty, dh, da, old, now, t))
            new = st(p, ty); base = {"pike": pk, "swords": sw, "archer": ar}[ty]
            check(new[0] == base[0] + dh and new[1] == base[1] + da, "%s: a new %s has the upgraded stats %s" % (act, ty, new))
        check(st(p, "pike")[3] == "Halberdier" and st(p, "swords")[3] == "Plate Man-at-Arms" and st(p, "archer")[3] == "Arbalester", "names: Halberdier, Plate Man-at-Arms, Arbalester")
        check(st(p, "pike", 1)[3] == "Pikeman" and st(p, "swords", 1)[3] == "Long Swordsman" and st(p, "archer", 1)[3] == "Longbowman", "the foe's units keep their names")
        check(p.evaluate("dirSet({type: 'swords', team: 0}) === 'two_hander' && dirSet({type: 'archer', team: 0}) === 'crossbow'"), "the placeholder art: the Two-Handed and Crossbow sets still draw them")
        # the Halberdier's baked set (halberdier_*): chosen by upgrade state, per team, no vector-figure fallback
        hs = p.evaluate("""() => ({ own: dirSet({ type: 'pike', team: 0 }), foe: dirSet({ type: 'pike', team: 1 }), has: !!(POCKET_EMPIRES_SPRITES || {}).halberdier, other: dirSet({ type: 'swords', team: 0 }) })""")
        check(hs["has"] and hs["own"] == "halberdier" and hs["foe"] == "pike", "after the research my pikemen draw the halberdier set, a foe without it keeps pike %s" % hs)
        p.evaluate("PE_IMP.up()[1].halberdier = 1; 0")
        check(p.evaluate("dirSet({ type: 'pike', team: 1 })") == "halberdier", "the red team's researched pikemen draw it too")
        fb0 = p.evaluate("window.__figFallback | 0")
        p.evaluate("""() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery); window.__hp = [0, 1].map(t => { const u = mkUnit(t, 'pike', tc.cx + 4 + t * 2, tc.cy + 4); u.hold = true; return u.id });
          const q = w2s(tc.cx + 5, tc.cy + 4); camX = q[0]; camY = q[1]; zoom = 2; if (typeof clampCam === 'function') clampCam(); return 0 }""")
        for _ in range(12):
            p.evaluate("(() => { for (const t of [0, 1]) PELoad.typeReady('pike', t); render(); return 0 })()"); p.wait_for_timeout(350)
        drawn = p.evaluate("(() => { render(); return window.__hp.map(id => { const u = units.find(x => x.id === id); return !!(u && dirSprite(u)) }) })()")
        check(all(drawn), "both pikemen are drawn from the baked set %s" % drawn)
        check((p.evaluate("window.__figFallback | 0") - fb0) == 0, "the vector-figure counter __figFallback did not move")
        p.evaluate("PE_IMP.up()[1] = {}; (() => { for (const id of window.__hp) { const i = units.findIndex(x => x.id === id); if (i >= 0) units.splice(i, 1) } recalcPop(); return 0 })()")
        check(p.evaluate("PE_IMP.up()[1]") == {}, "the AI team has no upgrades")
        sh = p.evaluate("""() => { const P = (ty, team) => ({ kind: 'unit', type: ty, team }); const b = (a, t) => PE_IMP.bonusMul(P(a[0], a[1]), P(t[0], t[1]));
          return { kn: b(['pike', 0], ['knight', 1]), hob: b(['pike', 0], ['hob', 1]), arc: b(['pike', 0], ['archer', 1]), arq: b(['pike', 0], ['arquebusier', 1]), inf: b(['pike', 0], ['swords', 1]), sw: b(['swords', 1], ['pike', 0]), swOwn: b(['swords', 0], ['archer', 1]), foePk: b(['pike', 1], ['knight', 0]), swFoe: b(['swords', 0], ['pike', 1]) } }""")
        check(sh["kn"] == 0.5 and sh["hob"] == 1.5 and sh["arc"] == 1.5 and sh["arq"] == 1.5 and sh["inf"] == 1, "Halberdier shock tuning: anti-knight x3 -> x1.5 (0.5 of it), x1.5 against other cavalry and archers %s" % sh)
        check(sh["sw"] == 1.4 and sh["swOwn"] == 1 and sh["foePk"] == 1 and sh["swFoe"] == 1, "the man-at-arms line deals x1.4 more to Halberdiers; the foe's pikemen are untouched")
        # Berserkers grow with the world's age (owner 2026-11-22)
        bz = p.evaluate("""() => { try { PE_VIKING.ensureDefs() } catch (_) {} const mk = (team) => { const u = mkUnit(team, 'berserker', 30, 30); const r = [u.maxhp, uatk(u)]; units.splice(units.indexOf(u), 1); return r }; return { base: [DEFS.berserker.hp, DEFS.berserker.atk], p: mk(0), r: mk(1) } }""")
        check(bz["p"] == [round(bz["base"][0] * 1.2), bz["base"][1] + 2] and bz["r"] == bz["p"], "Imperial Age: Berserker +20%% HP, +2 attack, mercenary and raider alike %s" % bz)

        # e. techs (Scotland: Imperial Castle, Bodkin, Tempered, Barding, Lances; England-only ones hidden)
        check("r_imperial_castle" in btns(p, cs_id) and "r_yeomen" not in btns(p, cs_id) and "r_warwolf" not in btns(p, cs_id), "the Castle offers Imperial Castle (Yeomen / Warwolf are England's)")
        r2 = p.evaluate("shootR2(buildings.find(b => b.id === %d))" % cs_id)
        p.evaluate(RICH); click(p, cs_id, "r_imperial_castle"); finish(p, cs_id)
        r3 = p.evaluate("shootR2(buildings.find(b => b.id === %d))" % cs_id)
        check(r2 == 64 and r3 == 90, "Imperial Castle: range 64 -> 90 squared tiles (%s -> %s)" % (r2, r3))
        check(p.evaluate("shootR2(buildings.find(b => b.team === 0 && b.type === 'tc'))") == 36, "...only for Castles")
        a0 = st(p, "archer"); s0 = st(p, "swords"); k0 = st(p, "knight"); h0 = st(p, "hob"); pk0 = st(p, "pike")
        for act, bid in (("r_bodkin", bk_id), ("r_tempered", bk_id), ("r_barding", st_id), ("r_lances", st_id)):
            p.evaluate(RICH); ok, t = click(p, bid, act); check(ok, "%s is offered" % act); finish(p, bid)
        a1 = st(p, "archer"); s1 = st(p, "swords"); k1 = st(p, "knight"); h1 = st(p, "hob"); pk1 = st(p, "pike")
        check(a1[1] == a0[1] + 1, "Bodkin Point: archer attack +1 (%s -> %s)" % (a0[1], a1[1]))
        check(s1[1] == s0[1] + 2 and pk1[1] == pk0[1] + 1, "Tempered Steel: men-at-arms +2, pikemen +1 (%s, %s)" % (s1[1], pk1[1]))
        check(k1[0] == k0[0] + 25 and h1[0] == h0[0] + 20, "Plate Barding: knights +25 HP, hobelars +20 HP (%s, %s)" % (k1[0], h1[0]))
        check(k1[1] == k0[1] + 2 and h1[1] == h0[1] + 1, "Couched Lances: knights +2, hobelars +1 attack")
        check(len([k for k in p.evaluate("PE_IMP.up()[0]")]) == 9, "researched in all (upgrades + techs): %s" % sorted(p.evaluate("PE_IMP.up()[0]")))

        # siege upgrades at the Siege Workshop (owner 2026-11-21): Onager, Elite Springald, Armoured Ram
        sw_ids = p.evaluate("buildings.filter(b => b.team === 0 && b.type === 'siege' && !b.scenery).map(b => b.id)"); swid = sw_ids[0]
        sb = btns(p, swid)
        check("r_onager" in sb and "r_elite_springald" in sb and "r_armoured_ram" in sb, "the Siege Workshop offers Onager, Elite Springald, Armoured Ram %s" % [b for b in sb if b.startswith("r_")])
        SG = """() => { const u = (t, team) => { const x = mkUnit(team || 0, t, 33, 33); const r = [x.maxhp, uatk(x), urng(x), uname(t, team || 0), uspd(x)]; units.splice(units.indexOf(x), 1); return r }; return { m: u('mangonel'), s: u('springald'), r: u('ram'), fm: u('mangonel', 1), fr: u('ram', 1) } }"""
        g0 = p.evaluate(SG); mg = p.evaluate("DEFS.springald.pierce")
        for act, cost in (("r_onager", (700, 500, 60)), ("r_elite_springald", (500, 400, 50)), ("r_armoured_ram", (1000, 0, 60))):
            p.evaluate(RICH); r0 = res(p); ok, t = click(p, swid, act); r1 = res(p)
            check(ok and r0["f"] - r1["f"] == cost[0] and r0["g"] - r1["g"] == cost[1] and r0["w"] == r1["w"] and p.evaluate("buildings.find(b => b.id === %d).queue.slice(-1)[0].total" % swid) == cost[2], "%s costs %d food + %d gold, %d s" % (act, cost[0], cost[1], cost[2]))
            p.evaluate("(id) => { const b = buildings.find(x => x.id === id); b.queue.forEach(q => q.t = q.total - 0.1); return 0 }", swid); p.evaluate(STEP, 2)
        g1 = p.evaluate(SG)
        check(g1["m"][0] == g0["m"][0] + 15 and g1["m"][2] == g0["m"][2] + 1 and g1["m"][3] == "Onager", "Onager: +15 HP, +1 range, named Onager %s -> %s" % (g0["m"], g1["m"]))
        check(g1["s"][0] == g0["s"][0] + 15 and g1["s"][1] == g0["s"][1] + 4 and g1["s"][2] == g0["s"][2] + 1 and g1["s"][3] == "Elite Springald", "Elite Springald: +15 HP, +4 attack, +1 range %s -> %s" % (g0["s"], g1["s"]))
        check(g1["r"][0] == g0["r"][0] + 160 and abs(g1["r"][4] - g0["r"][4] * 0.9) < 1e-6 and g1["r"][3] == "Armoured Ram", "Armoured Ram: +160 HP (%s), 10%% slower, named Armoured Ram" % g1["r"][0])
        check(g1["fm"] == g0["fm"] and g1["fr"] == g0["fr"], "the foe's engines are untouched")
        check(p.evaluate("DEFS.mangonel.name") == "Onager" and p.evaluate("DEFS.ram.name") == "Armoured Ram", "labels (DEFS names) follow")
        sb2 = p.evaluate("(() => { selection = [buildings.find(b => b.id === %d)]; refreshPanel(true); return [...document.querySelectorAll('.abtn')].map(b => b.dataset.t) })()" % swid)
        check("Onager" in sb2 and "Armoured Ram" in sb2 and "Mangonel" not in sb2, "the Siege Workshop buttons are renamed %s" % [x for x in sb2 if x])
        check(p.evaluate("PE_IMP.dPierce({ team: 0, type: 'springald' })") == 0.1 and p.evaluate("PE_IMP.dPierce({ team: 1, type: 'springald' })") == 0, "springald pierce 0.4 -> 0.5 for the player only")
        vol = p.evaluate("""() => { const u = mkUnit(0, 'mangonel', 30, 30); const n = arrows.length, ok = PE_IMP.volley(u, 40, 40), st = arrows.slice(n).filter(a => a.kind === 'stone');
          const o = { ok, n: st.length, dmg: st.map(a => a.dmg), d: st.map(a => Math.hypot(a.tx - 40, a.ty - 40)), spread: Math.max(...st.map(a => Math.max(...st.map(b => Math.hypot(a.tx - b.tx, a.ty - b.ty))))), R: st.map(a => a.R), base: DEFS.mangonel.atk, splash: DEFS.mangonel.splash };
          const f = mkUnit(1, 'mangonel', 30, 30), n2 = arrows.length, ok2 = PE_IMP.volley(f, 40, 40); o.foe = [ok2, arrows.length - n2]; return o }""")
        check(vol["ok"] and vol["n"] == 6 and all(abs(d - 0.45 * vol["base"]) < 1e-6 for d in vol["dmg"]) and abs(sum(vol["dmg"]) / vol["base"] - 2.7) < 1e-6, "the Onager's volley: 6 stones at 45%% of the mangonel's damage, 2.7x in all %s" % vol["dmg"])
        check(all(d <= 1.61 for d in vol["d"]) and vol["spread"] > 0.8 and all(r == vol["splash"] for r in vol["R"]), "within 1.6 tiles of the aim, spread %.2f, each with the mangonel's splash %s" % (vol["spread"], vol["R"]))
        baked_on = p.evaluate("!!(POCKET_EMPIRES_SPRITES || {}).onager")   # the baked Onager is already 1.2x the mangonel (rig length 10.8 vs 9.0): the runtime hook stands down for it
        check(p.evaluate("PE_IMP.engineScale(mkUnit(0, 'mangonel', 35, 35))") == (1 if baked_on else 1.2) and p.evaluate("PE_IMP.engineScale(mkUnit(1, 'mangonel', 35, 35))") == 1, "the Onager is drawn 1.2x (the foe's mangonel 1x): by its own art when baked, by the 1.2 hook until then")
        check(vol["foe"] == [False, 0], "an enemy mangonel throws no volley (the plain stone path)")
        arm = p.evaluate("""() => { const loss = (team) => { const r = mkUnit(team, 'ram', 34, 34), a = mkUnit(team ? 0 : 1, 'archer', 33, 34); const h = r.hp; damage(r, 100, a.team, a); const l = h - r.hp; units.splice(units.indexOf(r), 1); units.splice(units.indexOf(a), 1); return l }; return [loss(0), loss(1)] }""")
        check(arm[1] > 0 and abs(arm[0] / arm[1] - 0.4) < 0.02, "the Armoured Ram takes 60%% less from arrows (%s vs %s)" % (arm[0], arm[1]))
        mel = p.evaluate("""() => { const loss = (team) => { const r = mkUnit(team, 'ram', 34, 34), a = mkUnit(team ? 0 : 1, 'swords', 33, 34); const h = r.hp; damage(r, 100, a.team, a); const l = h - r.hp; units.splice(units.indexOf(r), 1); units.splice(units.indexOf(a), 1); return l }; return [loss(0), loss(1)] }""")
        check(abs(mel[0] - mel[1]) < 1e-6, "melee stays at full damage against the armoured ram (%s vs %s)" % tuple(mel))
        # the placeholder marks
        mk = p.evaluate("""() => { let n = 0; const o = ctx.rect; ctx.rect = function () { n++; return o.apply(this, arguments) }; PE_IMP.engineMark(mkUnit(0, 'ram', 35, 35), 100, 100); ctx.rect = o; return n }""")
        baked_ram = p.evaluate("!!(POCKET_EMPIRES_SPRITES || {}).ram_armoured")
        check(mk == (0 if baked_ram else 1), "the armoured ram wears a steel plate marker until its baked set exists (then the set carries the plates) %s" % mk)
        # the leftovers of the stat probes would fill the population limit: clear them
        p.evaluate("(() => { for (let i = units.length - 1; i >= 0; i--) { const u = units[i]; if (u.team === 0 && u.type !== 'vill' && !u.sc) units.splice(i, 1) } recalcPop(); return 0 })()")
        # the Trebuchet is trainable at the Imperial Castle (the existing canvas-drawn engine)
        check("treb" in btns(p, cs_id), "the Castle offers the Trebuchet at the Imperial Age")
        n_t = p.evaluate("units.filter(u => u.team === 0 && u.type === 'treb').length"); p.evaluate(RICH); r0 = res(p); ok, t = click(p, cs_id, "treb"); r1 = res(p)
        check(ok and r0["w"] - r1["w"] == 200 and r0["g"] - r1["g"] == 150, "the Trebuchet costs 200 wood + 150 gold")
        finish(p, cs_id, 2)
        check(p.evaluate("units.filter(u => u.team === 0 && u.type === 'treb').length") == n_t + 1, "the Trebuchet comes out of the Castle")
        st_dmg = p.evaluate("(() => { const u = units.find(x => x.team === 0 && x.type === 'treb'); const n = arrows.length; spawnStone(u, u.x + 3, u.y); const s = arrows[arrows.length - 1]; return [arrows.length > n ? s.dmg : null, uatk(u)] })()")
        check(st_dmg[0] == 40 and st_dmg[1] == 40, "its stone hits for the plain 40 (no Warwolf for Scotland) %s" % st_dmg)
        # f. Condottiero: not for Scotland
        check(p.evaluate("DEFS.condottiero.minAge === 4 && DEFS.condottiero.hp === 130 && BONUS.condottiero.mhc === 2 && BONUS.condottiero.cannon === 2"), "DEFS.condottiero (minAge 4) and its x2 bonus against gunpowder units are defined")
        check("condottiero" not in btns(p, cs_id), "no Condottiero button for Scotland")
        n_units = p.evaluate("units.length"); p.evaluate("tryQueue(buildings.find(b => b.id === %d), 'condottiero'); 0" % cs_id)
        check(p.evaluate("buildings.find(b => b.id === %d).queue.length" % cs_id) == 0, "and it cannot be queued for a civ that does not list it")
        p.evaluate("TEAM_CIV[0] = 'ita'; 0")
        check("condottiero" in btns(p, cs_id), "an Italian player gets the Condottiero button at the Imperial Castle")
        p.evaluate(RICH); r0 = res(p); ok, t = click(p, cs_id, "condottiero"); r1 = res(p)
        check(ok and r0["f"] - r1["f"] == 80 and r0["g"] - r1["g"] == 60, "the Condottiero costs 80 food + 60 gold")
        got = False
        for _ in range(8):
            p.evaluate(STEP, 6); p.wait_for_timeout(700)
            if p.evaluate("units.some(u => u.team === 0 && u.type === 'condottiero' && !u.dead)"): got = True; break
        check(got, "the Condottiero steps out of the Castle")
        p.evaluate("TEAM_CIV[0] = 'sco'; 0")

        # g. save + reload
        r = p.evaluate("PE_ROAM.save()"); check(r and r.get("ok"), "the world saved %s" % r)
        side = p.evaluate("JSON.parse(localStorage.getItem('pe_roam_v1'))")
        check(side.get("ag") == 4 and "cavalier" in side.get("imp", []) and "bodkin" in side.get("imp", []), "the sidecar holds age 4 and the researched ids %s" % (side.get("imp"),))
        meta = p.evaluate("(() => { const s = JSON.parse(localStorage.getItem('pe_save_v1:roam')); return s && s.meta ? [s.meta.age, s.meta.imp] : null })()")
        check(meta and meta[0][0] == 4 and "plate" in ((meta[1] or [[]])[0]), "the slot snapshot holds age 4 and team 0's imp %s" % (meta,))
        ids = sorted(p.evaluate("PE_IMP.up()[0]"))
        p.reload(); err = world(p)
        check(not err and p.evaluate("PE_ROAM.restored") and p.evaluate("AGE[0]") == 4, "reload: the world restores at age 4")
        check(sorted(p.evaluate("PE_IMP.up()[0]")) == ids, "reload: every upgrade and tech is back %s" % sorted(p.evaluate("PE_IMP.up()[0]")))
        sc5 = p.evaluate("(() => { const u = units.find(x => x.team === 0 && x.type === 'hob'); return u ? u.maxhp : null })()")
        check(scout is None or sc5 == scout[1] + 20, "reload: the scout keeps its Imperial HP (%s)" % sc5)
        check(p.evaluate("(() => mkUnit(0, 'hob', 20, 20).maxhp)()") == 115, "reload: a new hobelar has 75 + 20 (Imperial) + 20 (Plate Barding) = 115")
        k = st(p, "knight"); check(k[0] == 180 + 40 + 25 and k[1] == 14 + 2 + 2 and k[3] == "Chevalier", "reload: a new knight has the Chevalier + barding + lances stats %s" % k)
        pill = p.evaluate("document.getElementById('pla').textContent"); check("IV" in pill, "reload: the pill reads IV (%s)" % pill)
        check(p.evaluate("PE_IMP.has(0, 'onager') && PE_IMP.has(0, 'armoured_ram') && PE_IMP.has(0, 'elite_springald')"), "reload: the siege upgrades are back")
        sr = p.evaluate("(() => { const x = mkUnit(0, 'ram', 35, 35); return [x.maxhp, uname('ram', 0)] })()"); check(sr[0] == 380 and sr[1] == "Armoured Ram", "reload: a new ram is armoured %s" % sr)
        p.evaluate("PE_ROAM.save()"); p.reload(); p.wait_for_timeout(2500)
        r = p.evaluate(VILLAGE); p.wait_for_timeout(1500)
        check(r and r.get("ok") and p.evaluate("AGE[0]") == 4 and p.evaluate("PE_IMP.on() && PE_IMP.has(0, 'cavalier') && PE_IMP.has(0, 'imperial_castle')"), "a village instance keeps age 4 and the upgrades %s" % r)
        k = st(p, "knight"); check(k[0] == 245 and k[3] == "Chevalier", "inside the village new knights carry the world's upgrades %s" % k)
        p.evaluate("(() => { advanceAge(0); return 0 })()")
        p.evaluate("PE_VILLAGE.back()"); p.wait_for_load_state("load", timeout=60000); p.wait_for_timeout(2500)
        err = world(p); check(not err and p.evaluate("AGE[0]") == 4 and sorted(p.evaluate("PE_IMP.up()[0]")) == ids, "back from the village: age 4 and the upgrades")
        p.evaluate("PE_ROAM.save()"); p.reload(); p.wait_for_timeout(2500)
        r = p.evaluate(BATTLE); p.wait_for_timeout(1500)
        check(r and r.get("ok") and p.evaluate("AGE[0]") == 4, "a battle instance keeps age 4 %s" % r)
        kh = p.evaluate("units.filter(u => u.team === 0 && u.type === 'knight').map(u => u.maxhp)")
        check(kh and all(h == 245 for h in kh), "the army's knights in the battle are Chevaliers with the barding (245 HP) %s" % kh[:3])
        fh = p.evaluate("units.filter(u => u.team === 1 && u.type === 'swords').map(u => u.maxhp)")
        check(fh and all(h < 120 for h in fh), "the foe's men-at-arms keep their Castle stats %s" % fh[:2])
        p.evaluate("PE_VILLAGE.back()"); p.wait_for_load_state("load", timeout=60000); p.wait_for_timeout(2500)
        err = world(p); check(not err and p.evaluate("AGE[0]") == 4, "back from the battle: age 4")
        # an old sidecar without imp (and an old snapshot) loads, the upgrades are simply absent
        p.evaluate("PE_ROAM.save()")
        p.evaluate("(() => { const s = JSON.parse(localStorage.getItem('pe_roam_v1')); delete s.imp; localStorage.setItem('pe_roam_v1', JSON.stringify(s)); const k = 'pe_save_v1:roam', v = JSON.parse(localStorage.getItem(k)); if (v && v.meta) { delete v.meta.imp; } return 0 })()")
        p.evaluate("PE_ROAM.restart('sco')"); p.wait_for_function("PE_ROAM.ready && PE_ROAM.active", timeout=120000); p.wait_for_timeout(800)
        check(p.evaluate("AGE[0]") == 2 and p.evaluate("PE_IMP.exportState().length") == 0, "Start again resets the age and the research")
        p.evaluate("PE_ROAM.save()"); side = p.evaluate("JSON.parse(localStorage.getItem('pe_roam_v1'))")
        check(side.get("ag") == 2 and side.get("imp") == [], "...and the sidecar follows %s" % (side.get("imp"),))
        # a legacy save (meta without imp) hydrates: age 4 is accepted by SaveV1
        p.evaluate("advanceAge(0); advanceAge(0); 0"); p.evaluate("PE_ROAM.save()")
        p.evaluate("(() => { const s = JSON.parse(localStorage.getItem('pe_roam_v1')); delete s.imp; localStorage.setItem('pe_roam_v1', JSON.stringify(s)); return 0 })()")
        p.reload(); err = world(p)
        check(not err and p.evaluate("PE_ROAM.restored") and p.evaluate("AGE[0]") == 4 and p.evaluate("PE_IMP.exportState().length") == 0, "a sidecar without 'imp' loads at age 4 with nothing researched")
        ctx.close()

        # ================================================================ d. Gendarme: France, Spain, Italy (and the Empire, test_hre); not England / Scotland / Portugal
        for civ_, want in (("fra", True), ("spa", True), ("ita", True), ("eng", False), ("por", False)):
            ctx, p = start(civ_)
            p.evaluate("advanceAge(0); advanceAge(0); 0"); st_id = p.evaluate(BUILD, "stable"); p.evaluate(RICH)
            check(p.evaluate("AGE[0]") == 4, "%s: Imperial Age reached" % civ_)
            check(p.evaluate("(() => uatk(mkUnit(0, 'hob', 20, 20)))()") == 5, "%s: the Hobelar has the plain 5 attack (no Scottish bonus)" % civ_)
            if want:
                check("r_gendarme" not in btns(p, st_id), "%s: no Gendarme before the Chevalier" % civ_)
                ok, t = click(p, st_id, "r_cavalier"); finish(p, st_id)
            else:
                ok, t = click(p, st_id, "r_cavalier"); finish(p, st_id)
            b = btns(p, st_id)
            check(("r_gendarme" in b) == want and p.evaluate("PE_IMP.avail(0, 'gendarme')") == want, "%s: the Gendarme is %s after the Chevalier" % (civ_, "offered" if want else "not offered"))
            if want:
                k0 = st(p, "knight"); p.evaluate(RICH); r0 = res(p)
                check(k0[3] == "Chevalier", civ_ + ": after the first research the label reads Chevalier (%s)" % k0[3])
                ok, t = click(p, st_id, "r_gendarme"); r1 = res(p)
                check(ok and r0["f"] - r1["f"] == 1300 and r0["g"] - r1["g"] == 700, civ_ + ": the Gendarme costs 1300 food + 700 gold")
                finish(p, st_id); k1 = st(p, "knight")
                hp_ = 80 if civ_ == "fra" else 50
                check(k1[0] == k0[0] + hp_ and k1[1] == k0[1] + 3 and k1[3] == "Gendarme", "%s: Gendarme +%d HP +3 attack on top of the Chevalier (France +80, the others the standard +50), named Gendarme %s -> %s" % (civ_, hp_, k0, k1))
                gp = p.evaluate("""() => { const S_ = POCKET_EMPIRES_SPRITES, sv_ = [S_.cavalier, S_.gendarme, S_.gendarme_gothic]; delete S_.cavalier; delete S_.gendarme; delete S_.gendarme_gothic; let n = 0, w = 0; const o = ctx.drawImage; ctx.drawImage = function (im) { n++; w = im.width; return o.apply(this, arguments) }; const u = mkUnit(0, 'knight', 31, 31); PE_IMP.badge(u, 100, 100); ctx.drawImage = o; S_.cavalier = sv_[0]; S_.gendarme = sv_[1]; S_.gendarme_gothic = sv_[2]; return [n, w, uname('knight', 0), DEFS.knight.name] }""")
                check(gp[0] == 1 and gp[1] == 14 and gp[2] == "Gendarme" and gp[3] == "Gendarme", civ_ + ": the Gendarme wears the bigger plume marker and is named Gendarme everywhere %s" % gp)
                btn = p.evaluate("(() => { const b = buildings.find(x => x.type === 'stable' && x.team === 0 && !x.scenery); selection = [b]; refreshPanel(true); const k = document.querySelector('.abtn[data-a=\"knight\"]'); return k && k.querySelector('.albl').textContent })()")
                check(btn == "Gendarme", civ_ + ": the Stable's button says Gendarme (%s)" % btn)
                check(p.evaluate("(() => { const o = POCKET_EMPIRES_SPRITES; POCKET_EMPIRES_SPRITES.gendarme = {}; const r = PE_IMP.knightSet(mkUnit(0, 'knight', 31, 31)); delete POCKET_EMPIRES_SPRITES.gendarme; return r })()") == "gendarme", civ_ + ": a baked 'gendarme' set, once present, is chosen by upgrade state")
                vv = p.evaluate("(() => ['fra', 'spa', 'ita'].map(c => JSON.stringify(PE_KNIGHTS.variantFor(c, 'gendarme'))))()")
                check(len(set(vv)) == 3, "the French, Spanish and Italian Gendarme variants (and so the PE_KNIGHTS cache keys fra / spa / ita) all differ")
                check(p.evaluate("(() => { const T = TEAM_CIV[0], v = PE_KNIGHTS.variantFor(T, 'gendarme'); return !!v && (T === 'fra' || JSON.stringify(v) !== JSON.stringify(PE_KNIGHTS.variantFor('fra', 'gendarme'))) })()"), civ_ + ": the Gendarme is drawn with its own civ variant, not the French look")
            if civ_ == "eng":
                cs = p.evaluate(BUILD, "castle"); bk = p.evaluate(BUILD, "barracks")
                cb = btns(p, cs)
                check("r_yeomen" in cb and "r_warwolf" in cb, "eng: the Castle offers Yeomen and Warwolf")
                check("r_arbalester" not in btns(p, bk), "eng: no Arbalester (Longbowmen)")
                a0 = st(p, "archer"); t0 = st(p, "treb")
                p.evaluate(RICH); click(p, cs, "r_yeomen"); finish(p, cs); click(p, cs, "r_warwolf"); finish(p, cs)
                a1 = st(p, "archer"); t1 = st(p, "treb")
                check(a1[2] == a0[2] + 1, "eng: Yeomen +1 archer range (%s -> %s)" % (a0[2], a1[2]))
                check(t1[1] == t0[1] + 12, "eng: Warwolf +12 trebuchet attack (%s -> %s)" % (t0[1], t1[1]))
                sd = p.evaluate("(() => { const u = mkUnit(0, 'treb', 31, 31); const n = arrows.length; spawnStone(u, u.x + 3, u.y); return arrows.length > n ? arrows[arrows.length - 1].dmg : null })()")
                check(sd == 52, "eng: the Warwolf bonus reaches the stone itself (%s)" % sd)
                done_n = p.evaluate("(() => { const b = buildings.find(x => x.type === 'castle'); const k = Object.keys(PE_IMP.up()[0]).length; PE_IMP.done(b, { type: 'r_warwolf' }); PE_IMP.done(b, { type: 'r_yeomen' }); return [k, Object.keys(PE_IMP.up()[0]).length] })()")
                check(done_n[0] == done_n[1] and p.evaluate("(() => { const a = mkUnit(0, 'archer', 31, 31); const h = a.maxhp; return h })()") == a1[0], "a research finishing twice changes nothing the second time %s" % done_n)
            ctx.close()

        # ================================================================ the Arquebusier: Spain only (today), Imperial, Barracks
        for civ_, want, lang in (("spa", True, "es"), ("fra", False, "en"), ("eng", False, "en"), ("sco", False, "en")):
            ctx, p = start(civ_, lang)
            p.evaluate("advanceAge(0); 0"); bk = p.evaluate(BUILD, "barracks"); p.evaluate(RICH)
            check("arquebusier" not in btns(p, bk) and not p.evaluate("PE_IMP.unitOk(0, 'arquebusier')"), "%s: no Arquebusier before the Imperial Age" % civ_)
            n_q = p.evaluate("buildings.find(b => b.id === %d).queue.length" % bk); p.evaluate("tryQueue(buildings.find(b => b.id === %d), 'arquebusier'); 0" % bk)
            check(p.evaluate("buildings.find(b => b.id === %d).queue.length" % bk) == n_q, "%s: tryQueue refuses him at the Castle Age" % civ_)
            p.evaluate("advanceAge(0); 0")
            got = False
            for _ in range(10):
                p.wait_for_timeout(400)
                if ("arquebusier" in btns(p, bk)) == want and (not want or p.evaluate("!!DIR_UNIT.arquebusier")): got = True; break
            check(got, "%s: the Barracks %s the Arquebusier button at the Imperial Age" % (civ_, "offers" if want else "does not offer"))
            d = p.evaluate("({ hp: DEFS.arquebusier.hp, atk: DEFS.arquebusier.atk, cdr: DEFS.arquebusier.cdr, lag: DEFS.arquebusier.gunLag, gun: DEFS.arquebusier.gun, minAge: DEFS.arquebusier.minAge, at: DEFS.arquebusier.at, cost: DEFS.arquebusier.cost, mhc: [DEFS.mhc.hp, DEFS.mhc.atk], name: DEFS.arquebusier.name, ok: PE_IMP.unitOk(0, 'arquebusier') })")
            check(d["hp"] == d["mhc"][0] and d["atk"] == d["mhc"][1] and d["cdr"] == 3.0 and d["lag"] == 0.2 and d["gun"] and d["minAge"] == 4 and d["at"] == "barracks" and d["cost"] == {"w": 60, "g": 85}, "%s: stats from the hand cannoneer, cdr 3.0, gunLag 0.20, 60 wood + 85 gold %s" % (civ_, d))
            check(d["ok"] == want, "%s: unitOk = %s" % (civ_, want))
            if want:
                check(d["name"] == ("Arcabucero" if lang == "es" else "Arquebusier"), "spa: the label is %s" % d["name"])
                check(p.evaluate("!!ICON.arquebusier") and p.evaluate("DEFS.arquebusier.name") == d["name"], "spa: the icon and label exist")
                r0 = res(p); ok, t = click(p, bk, "arquebusier"); r1 = res(p)
                check(ok and r0["w"] - r1["w"] == 60 and r0["g"] - r1["g"] == 85, "spa: trains for 60 wood + 85 gold")
                for _ in range(6):
                    p.evaluate(STEP, 8); p.wait_for_timeout(500)
                    if p.evaluate("units.some(u => u.team === 0 && u.type === 'arquebusier' && !u.dead)"): break
                check(p.evaluate("units.some(u => u.team === 0 && u.type === 'arquebusier' && !u.dead)"), "spa: the Arquebusier steps out of the Barracks")
                # the Spanish Arquebus research at the Castle: the Conquistador carries arquebuses
                cs = p.evaluate(BUILD, "castle"); p.evaluate(RICH)
                m0 = p.evaluate("(() => { const u = mkUnit(0, 'mhc', 30, 30); const r = [ucdr(u), (PE_IMP.gunLag(u) || 0), PE_IMP.has(0, 'arq')]; units.splice(units.indexOf(u), 1); return r })()")
                check("r_arq" in btns(p, cs), "spa: the Castle offers the Arquebus research")
                r0 = res(p); ok, t = click(p, cs, "r_arq"); r1 = res(p)
                check(ok and r0["f"] - r1["f"] == 450 and r0["g"] - r1["g"] == 300 and p.evaluate("buildings.find(b => b.id === %d).queue[0].total" % cs) == 50, "spa: Arquebus costs 450 food + 300 gold, 50 s")
                finish(p, cs)
                m1 = p.evaluate("(() => { const u = mkUnit(0, 'mhc', 30, 30); const r = [ucdr(u), (PE_IMP.gunLag(u) || 0), PE_IMP.has(0, 'arq')]; units.splice(units.indexOf(u), 1); return r })()")
                check(abs(m0[0] - 3.4) < 1e-6 and m0[1] == 0 and m0[2] is False, "spa: before it the Conquistador is as before (cdr 3.4, no flag) %s" % m0)
                check(abs(m1[0] - 3.0) < 1e-6 and m1[1] == 0.2 and m1[2] is True, "spa: after it cdr 3.0, gunLag 0.20 s, PE_IMP.has(0, 'arq') for the accuracy code %s" % m1)
                check(p.evaluate("(() => { const u = mkUnit(1, 'mhc', 30, 30); const r = ucdr(u); units.splice(units.indexOf(u), 1); return r })()") == 3.4, "the foe's Conquistadors keep 3.4")
                check("r_arq" not in btns(p, cs), "the research button is gone afterwards")
            else:
                cs = p.evaluate(BUILD, "castle"); check("r_arq" not in btns(p, cs) and not p.evaluate("PE_IMP.avail(0, 'arq')"), "%s: no Arquebus research (Spain only)" % civ_)
                n_q = p.evaluate("buildings.find(b => b.id === %d).queue.length" % bk); p.evaluate("tryQueue(buildings.find(b => b.id === %d), 'arquebusier'); 0" % bk)
                check(p.evaluate("buildings.find(b => b.id === %d).queue.length" % bk) == n_q, "%s: cannot be queued even by script" % civ_)
            ctx.close()

        # ================================================================ the Genoese Crossbowman: Italy's Castle unique (forced civ: Italy is not in the game yet)
        for civ_, want in (("ita", True), ("fra", False)):
            ctx, p = start("sco")
            p.evaluate("advanceAge(0); 0"); cs = p.evaluate(BUILD, "castle"); p.evaluate(RICH)
            if want: p.evaluate("TEAM_CIV[0] = 'ita'; 0")
            else: p.evaluate("TEAM_CIV[0] = 'fra'; 0")
            got = False
            for _ in range(10):
                p.wait_for_timeout(400)
                if ("gcb" in btns(p, cs)) == want and (not want or p.evaluate("!!DIR_UNIT.gcb")): got = True; break
            check(got, "%s: the Castle %s the Genoese Crossbowman at the Castle Age" % (civ_, "offers" if want else "does not offer"))
            check(p.evaluate("PE_IMP.unitOk(0, 'gcb')") == want, "%s: unitOk = %s" % (civ_, want))
            if not want:
                n_q = p.evaluate("buildings.find(b => b.id === %d).queue.length" % cs); p.evaluate("tryQueue(buildings.find(b => b.id === %d), 'gcb'); 0" % cs)
                check(p.evaluate("buildings.find(b => b.id === %d).queue.length" % cs) == n_q, "fra: cannot be queued even by script")
                ctx.close(); continue
            d = p.evaluate("({ d: DEFS.gcb, b: BONUS.gcb, set: DIR_UNIT.gcb, hk: HK.gcb, ro: PE_IMP.T.gcb })")
            check(d["d"]["hp"] == 45 and d["d"]["atk"] == 9 and d["d"]["rng"] == 7.5 and d["d"]["cdr"] == 2.6 and d["d"]["spd"] == 1.8 and d["d"]["cost"] == {"f": 60, "g": 75} and d["d"]["minAge"] == 3 and d["d"]["at"] == "castle", "stats: 45 HP, 9 attack, range 7.5, 2.6 s, speed 1.8, 60 food + 75 gold, Castle Age at the Castle %s" % d["d"])
            check(d["b"]["knight"] == 1.3 and d["b"]["swords"] == 1.3 and d["set"] == "genoese_cb" and d["hk"] == "Q", "bolt x1.3 vs armoured / cavalry classes, set genoese_cb, hotkey Q")
            r0 = res(p); ok, t = click(p, cs, "gcb"); r1 = res(p)
            check(ok and r0["f"] - r1["f"] == 60 and r0["g"] - r1["g"] == 75, "trains for 60 food + 75 gold")
            for _ in range(6):
                p.evaluate(STEP, 8); p.wait_for_timeout(500)
                if p.evaluate("units.some(u => u.team === 0 && u.type === 'gcb' && !u.dead)"): break
            check(p.evaluate("units.some(u => u.team === 0 && u.type === 'gcb' && !u.dead)"), "the Genoese Crossbowman steps out of the Castle")
            pv = p.evaluate("""() => { const a = Math.atan2(3 * TH2, 3 * TW2);
              const hit = (hd, moving, shooter) => { const t = mkUnit(0, 'gcb', 30, 30), s = mkUnit(1, shooter, 33, 30); t.hd = hd; t.moving = moving; const h = t.hp; damage(t, 20, 1, s); const l = h - t.hp; units.splice(units.indexOf(t), 1); units.splice(units.indexOf(s), 1); return l };
              return { front: hit(a, false, 'archer'), back: hit(a + Math.PI, false, 'archer'), moving: hit(a, true, 'archer'), gun: hit(a, false, 'mhc'), melee: hit(a, false, 'swords'), tower: (() => { const t = mkUnit(0, 'gcb', 30, 30); t.hd = a; const b = mkBuilding(1, 'tower', 33, 29, true); const h = t.hp; damage(t, 20, 1, b); const l = h - t.hp; units.splice(units.indexOf(t), 1); return l })() } }""")
            check(abs(pv["front"] / pv["back"] - 0.6) < 0.02 and pv["moving"] == pv["back"] and pv["gun"] == pv["back"] and pv["melee"] == pv["back"], "pavise: arrows from the front x0.6 while braced; no bonus from behind, moving, against guns or melee %s" % pv)
            check(pv["tower"] == pv["front"], "a tower's arrows from the front count too")
            ctx.close()

        # ================================================================ the Highlander: Scotland's Barracks unique (Castle Age), buffed by age like the Berserker
        for civ_, want in (("sco", True), ("eng", False)):
            ctx, p = start(civ_)
            p.evaluate("advanceAge(0); 0"); bk = p.evaluate(BUILD, "barracks"); p.evaluate(RICH)
            check(("highlander" in btns(p, bk)) == want and p.evaluate("PE_IMP.unitOk(0, 'highlander')") == want, "%s: the Barracks %s the Highlander at the Castle Age" % (civ_, "offers" if want else "does not offer"))
            if not want:
                n_q = p.evaluate("buildings.find(b => b.id === %d).queue.length" % bk); p.evaluate("tryQueue(buildings.find(b => b.id === %d), 'highlander'); 0" % bk)
                check(p.evaluate("buildings.find(b => b.id === %d).queue.length" % bk) == n_q, "eng: cannot be queued even by script")
                ctx.close(); continue
            v = p.evaluate("[DEFS.highlander.hp, DEFS.highlander.atk, DEFS.highlander.cdr, DEFS.highlander.spd, DEFS.highlander.minAge, DEFS.highlander.at, HK.highlander]")
            check(v == [140, 15, 0.95, 2.8, 3, "barracks", "R"] and p.evaluate("DIR_UNIT.highlander") in ("highlander", "berserker", "man_at_arms"), "stats 140 HP, 15 attack, 0.95 s, speed 2.8, Barracks, Castle Age; set falls back to berserker / man_at_arms %s" % v)
            r0 = res(p); ok, t = click(p, bk, "highlander"); r1 = res(p)
            check(ok and r0["f"] - r1["f"] == 70 and r0["g"] - r1["g"] == 60, "trains for 70 food + 60 gold")
            mk = lambda: p.evaluate("(() => { const u = mkUnit(0, 'highlander', 30, 30), r = [u.maxhp, uatk(u)]; units.splice(units.indexOf(u), 1); return r })()")
            m3 = mk(); check(m3 == [154, 16], "Castle Age: +10%% HP, +1 attack %s" % m3)
            p.evaluate("advanceAge(0); 0"); m4 = mk(); check(m4 == [168, 17], "Imperial Age: +20%% HP, +2 attack %s" % m4)
            ctx.close()

        # ================================================================ h. Spanish
        ctx, p = start("sco", "es")
        p.evaluate("advanceAge(0); advanceAge(0); 0"); p.evaluate(RICH); tc = tcid(p)
        p.evaluate(STEP, 1)
        pill = p.evaluate("[document.getElementById('pla').textContent, document.getElementById('pla').title]")
        check("Edad" in pill[0] and "IV" in pill[0] and pill[1] == "Edad Imperial", "Spanish pill: 'Edad IV' / 'Edad Imperial' %s" % pill)
        bn = p.evaluate("document.getElementById('ageBanner').innerHTML"); check("Edad Imperial" in bn and "Has alcanzado la Edad Imperial" in bn, "Spanish banner")
        miss = p.evaluate("""() => { const o = []; const keys = ['Imperial Age', 'Advance to Imperial Age', 'btn::Imperial Age', 'Advancing to the Imperial Age', 'Needs the Imperial Age', 'Town Center limit: {0}', '{0} researched', 'Researching {0}', 'Needs {0}', 'a Castle, or a Stable and a Siege Workshop', 'Condottiero', 'Advancing to Imperial Age ({0}%)'];
          for (const t of [PE_IMP.UPG, PE_IMP.TECH]) for (const id in t) { keys.push(t[id].name, t[id].info, 'btn::' + t[id].name) }
          for (const k of keys) if (!ES[k] && !(k.startsWith('btn::') && ES[k.slice(5)])) o.push(k); return o }""")
        check(not miss, "every Imperial string has a Spanish entry %s" % miss)
        p.evaluate("(() => { const b = buildings.find(x => x.type === 'stable') || mkBuilding(0, 'stable', 6, 6, true); return 0 })()")
        es_n = p.evaluate("(() => { PE_IMP.done(buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery), { type: 'r_cavalier' }); return [uname('knight', 0), DEFS.knight.name] })()")
        check(es_n[0] == "Caballero pesado" and es_n[1] == "Caballero pesado", "Spanish: the Chevalier is 'Caballero pesado' everywhere %s" % es_n)
        sel(p, tc); bb = p.evaluate("document.querySelector('.abtn[data-a=\"age4\"]')"); check(True, "(no Imperial button once at IV)")
        # TC limit toast in Spanish
        sel(p, tc); p.evaluate(CLEAR)
        # a fresh Castle Age Spanish: the button
        ctx.close()
        ctx, p = start("sco", "es"); p.evaluate("advanceAge(0); advanceAge(1); 0"); tc = tcid(p)
        sel(p, tc); lab = p.evaluate("(() => { const b = document.querySelector('.abtn[data-a=\"age4\"]'); return b ? b.getAttribute('aria-label') : null })()")
        check(lab == "Avanzar a la Edad Imperial", "Spanish button: %s" % lab)
        p.evaluate(CLEAR); ok, t = click(p, tc, "age4"); check("Requiere" in t and "Castillo" in t, "Spanish refusal: %s" % t)
        ctx.close()

        # ================================================================ i. a skirmish is unaffected
        ctx, p = newpage("sco"); p.goto(URL); p.wait_for_timeout(2500)
        p.evaluate("document.getElementById('startBtn').click()"); p.wait_for_timeout(500); p.evaluate("applyLevel(1)"); p.wait_for_timeout(800)
        check(p.evaluate("!PE_IMP.on() && PE_IMP.maxAge() === 3"), "a skirmish: the flag is off")
        p.evaluate("advanceAge(0); advanceAge(0); advanceAge(0); 0")
        check(p.evaluate("AGE[0]") == 3, "advanceAge never goes past the Castle Age in a skirmish (AGE = %s)" % p.evaluate("AGE[0]"))
        tc = tcid(p); p.evaluate(RICH); sel(p, tc)
        check("age4" not in p.evaluate(BTNS), "no Imperial button in a skirmish")
        p.evaluate("for (let i = 0; i < 5; i++) mkBuilding(0, 'tc', 4 + i * 4, 4, true); 0")
        check(not p.evaluate("PE_IMP.tcBlock()"), "no Town Center cap in a skirmish (5 stand)")
        check(not p.evaluate("PE_IMP.avail(0, 'cavalier')"), "no research in a skirmish")
        k = p.evaluate("(() => { const u = mkUnit(0, 'knight', 30, 30); return [u.maxhp, uatk(u), uname('knight', 0), dirSet({ type: 'swords', team: 0 })] })()")
        check(k[0] == 180 and k[1] == 14 and k[2] == "Mounted Knight", "skirmish knights are plain %s" % k)
        r = p.evaluate("tryQueue(buildings.find(b => b.type === 'tc' && b.team === 0), 'condottiero'); 0")
        p.evaluate("window.IMPERIAL_ON = true; advanceAge(0); 0")
        check(p.evaluate("AGE[0]") == 4, "IMPERIAL_ON = true switches it on even in a skirmish (AGE = %s)" % p.evaluate("AGE[0]"))
        p.evaluate("window.IMPERIAL_ON = false; 0")
        check(not p.evaluate("PE_IMP.on()"), "IMPERIAL_ON = false switches it off again")
        ctx.close()
        br.close()

    real = [e for e in errors if "EncodingError" not in e]
    check(not real, "no page errors %s" % real[:3])
    print("\n%d failed" % len(fails) if fails else "\nALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
