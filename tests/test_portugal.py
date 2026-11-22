#!/usr/bin/env python3
"""Headless checks for Portugal (civ 'por', ios/WebGame/portugal.js), against file:// as the iOS app loads it.

    python3 tests/test_portugal.py [--out /tmp/ow_preview] [--browser webkit|chromium]

1. CIV.por (voice pt, unique Arcabuzeiro, Age of Discovery scoutSight 2); the World picker lists a card for it with the royal-arms herald (img/herald_portugal.png, 163x256), name, flavour and
   'Unique unit: Arcabuzeiro' in English and Spanish. Screenshot portugal_picker.png. With remote-config civ_paid containing 'por' (dev override pe_civ_paid) the card is LOCKED and Start does not begin a world.
2. Start here as Portugal: the world begins at an engine-picked settlement of region 15 (in PE_HOMEPICK's pool), the herald, myCiv / TEAM_CIV 'por', voice key 'pt'; the unit tint is red (DEF_COL.por),
   the default foe Spain is blue; diplomacy: Portugal is its own realm (15), the player's own, nobody is an enemy. Screenshot portugal_world_start.png.
3. The Castle (skirmish, Castle Age) offers the Arcabuzeiro (Q, 70 wood 90 gold, set arquebusier once decoded), trained, it shoots a 'shot' with the S-tier arquebus accuracy (0.95 vs the hand
   cannon 0.78); the Barracks arquebusier still waits for the Imperial Age; Spain keeps the Conquistador and has no Arcabuzeiro. Screenshot portugal_arcabuzeiro.png.
4. Age of Discovery: a Portuguese Hobelar sees 2 tiles further than a Spanish one (sightOf).
5. Others see Portugal: as Spain the Portuguese region is its own realm (PE_REALM.REALM_CIV[15] 'por', PE_DIPLO realmOf(15) 15, friendly to Spain), never Spain's own and never your pool.
6. The AI as Portugal (level 7, a Castle) trains the Arcabuzeiro. Imperial Age: Portugal trains the Barracks arquebusier. No page errors (but the audio decode error Linux WebKit always raises).
"""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, PANEL, STEP, open_game, train, fight_setup, state, shot
from test_spain import CASTLE
from test_overworld import URL

CLEAN = "try{if(!sessionStorage.getItem('__cp')){sessionStorage.setItem('__cp','1');localStorage.clear();localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1')}}catch(_){};window.PE_SKIP_INTRO=true;"
ERR = lambda errors: (lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="/tmp/ow_preview"); ap.add_argument("--browser", default="webkit")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        # ---- 1. the civ and the picker
        ctx = br.new_context(viewport={"width": 1280, "height": 720}); p = ctx.new_page()
        p.on("pageerror", ERR(errors)); p.add_init_script(CLEAN)
        p.goto(URL + "#world"); p.wait_for_timeout(1500)
        h = p.evaluate("({...CIV.por, name: CIV_NAME.por})")
        check(h["voice"] == ["pt", "pt"] and h["unique"] == ["arc", "arc"] and h["scoutSight"] == 2 and h["name"] == "Portugal" and "bonus" not in h, "CIV.por %s" % h)
        p.click("#mmWorld"); p.wait_for_timeout(500)
        cards = p.evaluate("[...document.querySelectorAll('.cpCard')].map(c => c.dataset.civ)")
        civs = p.evaluate("Object.keys(CIV).filter(k => k !== '_all')")
        check("por" in cards and cards == [c for c in civs if c in cards] and {"sco", "eng", "fra", "spa", "hre", "por"} <= set(cards), "the picker lists Portugal among the civs %s" % cards)
        c = p.evaluate("(() => { const k = document.querySelector('.cpCard[data-civ=por]'), im = k.querySelector('img.cpArms'); return { h: k.querySelector('h3').textContent, f: k.querySelector('.cpFlav').textContent, u: k.querySelector('.cpUni').textContent, src: im.getAttribute('src'), w: im.naturalWidth, hh: im.naturalHeight, go: k.querySelector('.cpGo').textContent, lk: k.dataset.locked || '' } })()")
        check(c["h"] == "Portugal" and c["u"] == "Unique unit: Arcabuzeiro" and "Arcabuzeiro" in c["f"] and c["src"] == "img/herald_portugal.png" and c["w"] == 163 and c["hh"] == 256 and c["go"] == "Start here" and not c["lk"], "Portugal's card %s" % c)
        p.evaluate("document.querySelector('.cpCard[data-civ=por]').scrollIntoView()"); p.wait_for_timeout(300)
        p.screenshot(path=os.path.join(a.out, "portugal_picker.png"))
        p.context.close()
        # Spanish
        ctx = br.new_context(viewport={"width": 1280, "height": 720}); p = ctx.new_page(); p.on("pageerror", ERR(errors))
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_lang','es')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#world"); p.wait_for_timeout(1500); p.click("#mmWorld"); p.wait_for_timeout(500)
        es = p.evaluate("(() => { const k = document.querySelector('.cpCard[data-civ=por]'); return [k.querySelector('h3').textContent, k.querySelector('.cpFlav').textContent, k.querySelector('.cpUni').textContent] })()")
        check(es[0] == "Portugal" and "Arcabuzeiro" in es[1] and "arcabucero" in es[1] and es[2] == "Unidad única: Arcabuzeiro", "Spanish card %s" % es)
        p.context.close()
        # locked when civ_paid lists por (the dev override of civ_unlock.js; the remote-config key is civ_paid)
        ctx = br.new_context(viewport={"width": 1280, "height": 720}); p = ctx.new_page(); p.on("pageerror", ERR(errors))
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ_paid','por')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#world"); p.wait_for_timeout(1500); p.click("#mmWorld"); p.wait_for_timeout(500)
        if p.evaluate("!!window.PE_CIVUNLOCK"):   # civ_unlock.js (the shared paid-civ lock) is in this build
            lk = p.evaluate("(() => { const k = document.querySelector('.cpCard[data-civ=por]'), s = document.querySelector('.cpCard[data-civ=spa]'); return { locked: !!k.dataset.locked, go: k.querySelector('.cpGo').textContent, spaLocked: !!s.dataset.locked, lockedFn: PE_CIVUNLOCK.locked('por') } })()")
            check(lk["locked"] and lk["lockedFn"] and "unlock" in lk["go"].lower() and not lk["spaLocked"], "civ_paid 'por': the card is locked %s" % lk)
            p.click('.cpCard[data-civ="por"] .cpGo'); p.wait_for_timeout(1200)
            check(p.evaluate("!(window.PE_ROAM && PE_ROAM.active)"), "a locked Portugal cannot be started from the picker")
            p.screenshot(path=os.path.join(a.out, "portugal_picker_locked.png"))
        p.context.close()

        # ---- 2. start as Portugal
        ctx = br.new_context(viewport={"width": 1280, "height": 720}); p = ctx.new_page(); p.on("pageerror", ERR(errors)); p.add_init_script(CLEAN)
        p.goto(URL + "#world"); p.wait_for_timeout(1500); p.click("#mmWorld"); p.wait_for_timeout(400)
        p.click('.cpCard[data-civ="por"] .cpGo'); p.wait_for_function("PE_ROAM && PE_ROAM.ready && PE_ROAM.active", timeout=120000); p.wait_for_timeout(1500)
        r = p.evaluate("""(() => { const w = PE_ROAM.lastWorld, n = PE_ROAM.node, tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.dead);
          return { site: PE_ROAM.site.id, k: n.k, civ: PE_ROAM.civ, my: myCiv, team: TEAM_CIV[0], voice: civ(0, 'voice'), arms: ARMS[0] === CIV_ARMS.por, inPool: PE_HOMEPICK.pool(w, 'por').some(x => x.id === PE_ROAM.site.id),
            d: tc ? Math.hypot(PE_ROAM.home.x - PE_ROAM.site.gx, PE_ROAM.home.y - PE_ROAM.site.gy) : 999, tc: !!tc, foe: TEAM_CIV[1], ls: localStorage.getItem('pe_civ'), err: PE_ROAM.err, col: TEAM_COL[0], foeCol: TEAM_COL[1], voiceKey: civ(0, 'voice') } })()""")
        check(r["k"] == 15 and r["inPool"] and r["civ"] == "por" and r["my"] == "por" and r["team"] == "por" and r["voice"] == "pt" and r["arms"] and r["tc"] and r["d"] < 30 and r["ls"] == "por" and r["err"] is None, "Portugal starts in Portuguese ground, in the pool, with its herald and voice %s" % r)
        check(r["foe"] == "spa" and r["col"] == "red" and r["foeCol"] == "blue", "default foe Spain; Portugal red, the foe blue (%s / %s)" % (r["col"], r["foeCol"]))
        d = p.evaluate("""(() => { PE_ROAM.save && PE_ROAM.save(); return { own: PE_DIPLO.realmOf(PE_ROAM.site.k), mutualOwn: PE_DIPLO.mutual(PE_DIPLO.realmOf(PE_ROAM.site.k)), war15: PE_DIPLO.atWar(15), war12: PE_DIPLO.atWar(12), war1: PE_DIPLO.atWar(1), war5: PE_DIPLO.atWar(5), tab: PE_DIPLO.table.por,
          enemies: PE_DIPLO.realms().filter(x => !x.yours && PE_DIPLO.atWar(x.id)).length } })()""")
        check(d["own"] == 15 and d["mutualOwn"] and not d["war15"] and not d["war12"] and not d["war1"] and not d["war5"] and d["enemies"] == 0 and d["tab"] == [1, 12], "diplomacy: Portugal is its own realm 15, nobody is an enemy, friends England and Spain %s" % d)
        v = p.evaluate("(() => { const A = Object.keys(window.PE_AUDIO || {}); return { banks: A } })()")
        p.screenshot(path=os.path.join(a.out, "portugal_world_start.png"))
        p.context.close()

        # ---- 3. the Castle: the Arcabuzeiro
        ctx = br.new_context(viewport={"width": 1100, "height": 620}, device_scale_factor=2)
        page = open_game(ctx, "por", "spa", errors, "#menu")
        s = run(page, SETUP, ["por", "spa", 6])
        check(s["civ"] == "por" and s["col"] == "red" and s["foe"] == "spa", "por v spa: civ %s colour %s" % (s["civ"], s["col"]))
        page.wait_for_function("POCKET_EMPIRES_SPRITES && POCKET_EMPIRES_SPRITES.arquebusier", timeout=60000)
        sid = run(page, CASTLE, 0); acts = run(page, PANEL, sid)
        check("Arcabuzeiro" in acts and "Conquistador" not in acts and "Doppelsoldner" not in acts, "por: Castle buttons %s" % acts)
        costs = run(page, "[...document.querySelectorAll('.pacts .abtn')].map(e => e.innerText.replace(/\\s+/g,' '))")
        check(any("Arcabuzeiro" in c and "70 90" in c for c in costs), "the Arcabuzeiro button shows 70 wood 90 gold %s" % costs)
        k = run(page, "({hk: HK.arc, d: DEFS.arc, set: DIR_UNIT.arc, ms: MS_ON.arc, pike: BONUS.arc && BONUS.arc.knight, arq: PE_IMP.arqCiv(0), imp: PE_IMP.unitOk(0, 'arquebusier'), age: AGE[0]})")
        d_ = k["d"]
        check(k["hk"] == "Q" and d_["hp"] == 70 and d_["atk"] == 16 and d_["cdr"] == 3.2 and d_["cost"] == {"w": 70, "g": 90} and d_["at"] == "castle" and d_["minAge"] == 3 and d_["gun"] and d_["ranged"] and d_["gunLag"] == 0.2, "Arcabuzeiro stats %s" % d_)
        check(k["set"] == "arquebusier" and k["ms"] is True and k["pike"] == 1.5, "set arquebusier once decoded, x1.5 against knights %s" % k)
        check(k["arq"] is True and k["imp"] is False and k["age"] == 3, "Castle Age: the Barracks arquebusier is not yet available (Imperial), the Arcabuzeiro is %s" % k)
        run(page, "res[0] = {w: 5000, f: 5000, g: 5000, s: 5000}")
        train(page, sid, "arc", 3); run(page, STEP, 100)
        arcs = run(page, "units.filter(u=>u.team===0&&u.type==='arc').map(u=>u.id)")
        check(len(arcs) == 3, "trained %d Arcabuzeiros" % len(arcs))
        if arcs:
            st_ = state(page, arcs[0])
            check(st_["set"] == "arquebusier" and st_["name"] == "Arcabuzeiro" and not st_["dism"], "the Arcabuzeiro draws the arquebusier set %s" % st_)
            fs = fight_setup(page, arcs[0], dist=3.8, n=3); run(page, STEP, 0.6)
            kinds = []
            for _ in range(300):
                run(page, STEP, 0.034); kinds += run(page, "arrows.filter(a=>a.src&&a.src.type==='arc').map(a=>a.kind)")
            check("shot" in kinds and run(page, "GUNACC.stats.shots") > 0, "the Arcabuzeiro fires a ball %s (%s shots)" % (sorted(set(kinds)), run(page, "GUNACC.stats.shots")))
            acc = run(page, "[GUNACC.gunHitFactor('arc', 'por'), GUNACC.gunHitFactor('hcn', 'por'), GUNACC.gunHitFactor('arc', 'spa'), GUNACC.gunHitFactor('mhc', 'spa')]")
            check(abs(acc[0] - 0.95 * 0.8) < 0.005 and abs(acc[1] - 0.78 * 0.8) < 0.005 and acc[0] > acc[2] > acc[3], "gun accuracy: Portugal's arquebus 0.95 (S tier) above its hand cannon 0.78 and Spain's %s" % acc)
            shot(page, a.out, "portugal_arcabuzeiro.png", arcs, z=3.2)
            check(state(page, arcs[0])["dir"], "the Arcabuzeiro's baked frames are on screen (arquebusier set registered and decoded, not the vector figure)")
        # tint screenshot: the red unit set against the blue foe
        # 4. Age of Discovery: the Hobelar's sight
        sight = run(page, "(() => { const a = mkUnit(0, 'hob', 20, 20), b = mkUnit(1, 'hob', 22, 22), c = mkUnit(0, 'swords', 24, 24); return [sightOf(a), sightOf(b), SIGHT.hob || 5, sightOf(c), SIGHT.swords || 5] })()")
        check(sight[0] - sight[2] == 2 and sight[1] == sight[2] and sight[3] == sight[4], "Age of Discovery: a Portuguese Hobelar sees +2 tiles (%s, a Spanish one %s), other units unchanged" % (sight[0], sight[1]))
        page.close()
        # Spain unchanged
        page = open_game(ctx, "spa", "fra", errors, "#menu"); run(page, SETUP, ["spa", "fra", 6])
        sid = run(page, CASTLE, 0); acts = run(page, PANEL, sid)
        check("Arcabuzeiro" not in acts and "Conquistador" in acts, "spa: the Castle keeps the Conquistador, no Arcabuzeiro %s" % acts)
        sight = run(page, "(() => { const a = mkUnit(0, 'hob', 20, 20); return [sightOf(a), SIGHT.hob || 5] })()")
        check(sight[0] == sight[1], "Spain's Hobelar sight is unchanged %s" % sight)
        page.close()

        # ---- 5. others see Portugal
        ctx5 = br.new_context(viewport={"width": 1280, "height": 720}); p = ctx5.new_page(); p.on("pageerror", ERR(errors)); p.add_init_script(CLEAN)
        p.goto(URL + "#world"); p.wait_for_timeout(1500); p.click("#mmWorld"); p.wait_for_timeout(400)
        p.click('.cpCard[data-civ="spa"] .cpGo'); p.wait_for_function("PE_ROAM && PE_ROAM.ready && PE_ROAM.active", timeout=120000); p.wait_for_timeout(1000)
        o = p.evaluate("""(() => { const w = PE_ROAM.lastWorld; const pt = w.nodes.filter(n => n.k === 15).length;
          return { k: PE_ROAM.node.k, realm15: PE_REALM.REALM_CIV[15], r14: PE_REALM.REALM_CIV[14], own15: PE_DIPLO.realmOf(15), table: PE_DIPLO.table.spa, ptNodes: pt, pool15: PE_HOMEPICK.pool(w, 'spa').filter(x => x.k === 15).length } })()""")
        check(o["k"] in (12, 13) and o["realm15"] == "por" and o["r14"] == "spa" and o["own15"] == 15 and 15 in o["table"] and o["ptNodes"] > 20 and o["pool15"] == 0, "as Spain, Portugal is another realm (region 15, a 'por' roster) %s" % o)
        p.evaluate("PE_DIPLO.set(15, 'enemy')"); check(p.evaluate("PE_DIPLO.atWar(15)"), "Spain can declare war on the Portuguese realm")
        p.context.close()

        # ---- 5b. Imperial Age (world start, like test_hre): Portugal trains the Barracks arquebusier too, a Castle-Age Portugal does not yet
        c2 = br.new_context(viewport={"width": 1100, "height": 620}); pg = c2.new_page(); pg.on("pageerror", ERR(errors))
        pg.add_init_script("try{localStorage.clear();localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','por');localStorage.setItem('pe_foe','spa')}catch(_){};window.PE_SKIP_INTRO=true;")
        pg.goto(URL + "#world"); pg.wait_for_timeout(1800); pg.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
        pg.evaluate("(c) => PE_ROAM.begin({ civ: c, fresh: true })", "por"); pg.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); pg.wait_for_timeout(1200)
        run(pg, "advanceAge(0); 0"); castle_ = run(pg, "[AGE[0], PE_IMP.unitOk(0, 'arquebusier'), PE_IMP.arqCiv(0)]")
        run(pg, "advanceAge(0); 0"); imp_ = run(pg, "[AGE[0], PE_IMP.unitOk(0, 'arquebusier'), PE_IMP.arqCiv(0)]")
        check(castle_ == [3, False, True] and imp_ == [4, True, True], "Castle Age: no Barracks arquebusier; Imperial Age: Portugal trains it %s %s" % (castle_, imp_))
        pg.close(); c2.close()

        # ---- 6. the AI as Portugal
        page = open_game(ctx, "fra", "por", errors, "#menu"); s = run(page, SETUP, ["fra", "por", 7])
        page.wait_for_function("POCKET_EMPIRES_SPRITES && POCKET_EMPIRES_SPRITES.arquebusier", timeout=60000)
        run(page, "(()=>{const tc=buildings.find(b=>b.team===1&&b.type==='tc');for(let r=6;r<16;r++)for(let a=0;a<24;a++){const tx=Math.round(tc.cx+Math.cos(a/24*6.283)*r-2.5),ty=Math.round(tc.cy+Math.sin(a/24*6.283)*r-2.5);if(canPlace(tx,ty,5)){mkBuilding(1,'castle',tx,ty,true);return}}})()")
        run(page, STEP, 150)
        n_ai = run(page, "units.filter(u=>u.team===1&&u.type==='arc').length")
        check(s["foe"] == "por" and n_ai > 0, "AI Portugal trained %d Arcabuzeiros" % n_ai)
        page.close(); br.close()

    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
