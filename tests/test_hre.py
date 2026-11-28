#!/usr/bin/env python3
"""Headless checks for the Holy Roman Empire (civ 'hre', ios/WebGame/hre.js), against file:// as the iOS app loads it.

    python3 tests/test_hre.py [--out /tmp/ow_preview] [--browser webkit|chromium]

1. The civ exists in CIV (voice de, unique Doppelsoldner, gendarme + gothic + arquebus flags); the World picker lists SEVEN cards (sco, eng, fra, spa, hre, ita, por) in CIV order,
   the Empire's with its herald (img/herald_hre.png loads), name, flavour (English and Spanish) and 'Unique unit: Doppelsoldner'. Screenshot hre_picker.png.
2. Start here as the Empire: the world begins at an engine-picked settlement of region 16 (German / Austrian / Swiss ground, in PE_HOMEPICK's pool), with the civ's herald,
   myCiv / TEAM_CIV 'hre' and the German voice key 'de'; the Town Center stands near it. Unit tint: deep gold (DEF_COL.hre), the foe blue (red if the foe is a red-default civ's player rule).
3. The Castle (skirmish, Castle Age) offers the Doppelsoldner (Q) and the Hand Cannoneer (W): stats (hp 85, atk 14, cdr 1.4, speed 1.9, 70f 70g), set two_hander, x1.5 vs pikemen
   (a real hit on a pikeman), a Hand Cannoneer shoots a 'shot' (gun, set mhcf, accuracy table hre hc 0.68); screenshots hre_castle.png / hre_hand_cannoneer.png.
   Spain keeps the Conquistador (no Hand Cannoneer button), France / Spain show no Doppelsoldner.
4. Imperial Age: the knight line becomes the GOTHIC GENDARME for the Empire: label, standard Gendarme HP (France's +80 stays France's), no knights-vs-archers bonus, the
   fallback set / grey plume until 'gendarme_gothic' is baked, then that set; arquebusier trainable.
5. The AI as the Empire (level 7, a Castle) trains the Doppelsoldner. No page errors (but the audio decode error Linux WebKit always raises).
"""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
import test_mounted_shooters as T
from test_mounted_shooters import run, SETUP, PANEL, STEP, open_game, train, fight_setup, state, shot
from test_spain import CASTLE
from test_overworld import URL

CLEAN = "try{if(!sessionStorage.getItem('__cp')){sessionStorage.setItem('__cp','1');localStorage.clear();localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1')}}catch(_){};window.PE_SKIP_INTRO=true;"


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
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e))); p.add_init_script(CLEAN)
        p.goto(URL + "#world"); p.wait_for_timeout(1500)
        h = p.evaluate("({...CIV.hre, name: CIV_NAME.hre})")
        check(h["voice"] == ["de", "de"] and h["unique"] == ["dop", "dop"] and h["gendarme"] and h["gothic"] and h["arquebus"] and h["name"] == "Holy Roman Empire" and "bonus" not in h, "CIV.hre %s" % h)
        p.click("#mmWorld"); p.wait_for_timeout(500)
        cards = p.evaluate("[...document.querySelectorAll('.cpCard')].map(c => c.dataset.civ)")
        civs = p.evaluate("Object.keys(CIV).filter(k => k !== '_all')")
        check(cards == civs and sorted(cards) == sorted(["sco", "eng", "fra", "spa", "hre", "ita", "por"]), "the picker lists seven cards in CIV order %s" % cards)
        c = p.evaluate("(() => { const k = document.querySelector('.cpCard[data-civ=hre]'), im = k.querySelector('img.cpArms'); return { h: k.querySelector('h3').textContent, f: k.querySelector('.cpFlav').textContent, u: k.querySelector('.cpUni').textContent, src: im.getAttribute('src'), w: im.naturalWidth, hh: im.naturalHeight } })()")
        check(c["h"] == "Holy Roman Empire" and c["u"] == "Unique unit: Doppelsoldner" and "Doppelsoldner" in c["f"] and c["src"] == "img/herald_hre.png" and c["w"] == 163 and c["hh"] == 256, "the Empire's card %s" % c)
        p.screenshot(path=os.path.join(a.out, "hre_picker.png"))
        p.context.close()
        ctx = br.new_context(viewport={"width": 1280, "height": 720}); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_lang','es')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#world"); p.wait_for_timeout(1500); p.click("#mmWorld"); p.wait_for_selector(".cpCard[data-civ=hre]", timeout=15000)
        es = p.evaluate("(() => { const k = document.querySelector('.cpCard[data-civ=hre]'); return [k.querySelector('h3').textContent, k.querySelector('.cpFlav').textContent, k.querySelector('.cpUni').textContent] })()")
        check(es[0] == "Sacro Imperio Romano" and "Doppelsöldner" in es[1] and "Doppelsöldner" in es[2], "Spanish card %s" % es)
        p.context.close()

        # ---- 2. start as the Empire
        ctx = br.new_context(viewport={"width": 1280, "height": 720}); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e))); p.add_init_script(CLEAN)
        p.goto(URL + "#world"); p.wait_for_timeout(1500); p.click("#mmWorld"); p.wait_for_timeout(400)
        p.click('.cpCard[data-civ="hre"] .cpGo'); p.wait_for_function("PE_ROAM && PE_ROAM.ready && PE_ROAM.active", timeout=120000); p.wait_for_timeout(1000)
        r = p.evaluate("""(() => { const w = PE_ROAM.lastWorld, n = PE_ROAM.node, tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.dead);
          return { site: PE_ROAM.site.id, k: n.k, civ: PE_ROAM.civ, my: myCiv, team: TEAM_CIV[0], voice: civ(0, 'voice'), arms: ARMS[0] === CIV_ARMS.hre, inPool: PE_HOMEPICK.pool(w, 'hre').some(x => x.id === PE_ROAM.site.id),
            d: tc ? Math.hypot(PE_ROAM.home.x - PE_ROAM.site.gx, PE_ROAM.home.y - PE_ROAM.site.gy) : 999, tc: !!tc, foe: TEAM_CIV[1], ls: localStorage.getItem('pe_civ'), err: PE_ROAM.err } })()""")
        check(r["k"] == 16 and r["inPool"] and r["civ"] == "hre" and r["my"] == "hre" and r["team"] == "hre" and r["voice"] == "de" and r["arms"] and r["tc"] and r["d"] < 30 and r["ls"] == "hre" and r["err"] is None, "the Empire starts in German-region ground %s" % r)
        check(r["foe"] == "fra", "default foe is France (%s)" % r["foe"])
        d = p.evaluate("""(() => { PE_ROAM.save && PE_ROAM.save(); const R = PE_DIPLO.realms().map(x => x.name + ':' + (x.yours ? 'yours' : 'other')); return { realms: R, mutualOwn: PE_DIPLO.mutual(PE_DIPLO.realmOf(PE_ROAM.site.k)), bohemia: PE_DIPLO.realmOf(20), war: PE_DIPLO.atWar(16) } })()""")
        check(d["bohemia"] == 16 and d["mutualOwn"] and not d["war"], "diplomacy: Bohemia folds into the Empire's realm, which is the player's own %s" % d)
        p.screenshot(path=os.path.join(a.out, "hre_world_start.png"))
        p.context.close()

        # ---- 2b. colours
        page = open_game(br.new_context(viewport={"width": 1100, "height": 620}), "sco", "eng", errors, "#menu")
        cols = run(page, "(()=>[['hre','fra'],['hre','sco'],['hre','eng'],['hre','spa'],['fra','hre'],['spa','hre'],['sco','hre'],['eng','hre']].map(([a,b])=>a+'/'+b+':'+teamColour(a,b)+'/'+teamColour(b,a,false)))()")
        want = {"hre/fra": "gold/blue", "hre/sco": "gold/blue", "hre/eng": "gold/blue", "hre/spa": "gold/blue", "fra/hre": "blue/red", "spa/hre": "blue/red", "sco/hre": "blue/red", "eng/hre": "red/blue"}
        tab = run(page, "(()=>['sco','eng','fra','spa','hre','por','ita'].map(c=>c+':'+DEF_COL[c]).join(','))()")
        check(tab == "sco:blue,eng:red,fra:blue,spa:blue,hre:gold,por:red,ita:blue", "default tint table %s" % tab)
        for cc in cols:
            k, v = cc.split(":"); check(want[k] == v, "colour %s -> %s (want %s)" % (k, v, want[k]))
        page.close()

        # ---- 3. the Castle: Doppelsoldner and Hand Cannoneer
        ctx = br.new_context(viewport={"width": 1100, "height": 620}, device_scale_factor=2)
        page = open_game(ctx, "hre", "fra", errors, "#menu")
        s = run(page, SETUP, ["hre", "fra", 6])
        check(s["civ"] == "hre" and s["col"] == "gold", "hre v fra: civ %s colour %s" % (s["civ"], s["col"]))
        sid = run(page, CASTLE, 0); acts = run(page, PANEL, sid)
        check("Doppelsoldner" in acts and "Hand Cannoneer" in acts, "hre: Castle buttons %s" % acts)
        costs = run(page, "[...document.querySelectorAll('.pacts .abtn')].map(e => e.innerText.replace(/\\s+/g,' '))")
        check(any("Doppelsoldner" in c and "70 70" in c for c in costs) and any("Hand Cannoneer" in c and "70 90" in c for c in costs), "the Doppelsoldner button shows 70 food 70 gold, the Hand Cannoneer 70 wood 90 gold %s" % costs)
        k = run(page, "({hk: [HK.dop, HK.hcn], d: DEFS.dop, h: DEFS.hcn, set: [DIR_UNIT.dop, DIR_UNIT.hcn], pike: BONUS.dop.pike, ms: [MS_ON.dop, MS_ON.hcn]})")
        d_ = k["d"]
        check(k["hk"] == ["Q", "W"] and d_["hp"] == 85 and d_["atk"] == 14 and d_["cdr"] == 1.4 and d_["spd"] == 1.9 and d_["cost"] == {"f": 70, "g": 70} and d_["at"] == "castle" and d_["minAge"] == 3, "Doppelsoldner stats %s" % d_)
        check(k["set"] == ["two_hander", "mhcf"] and k["pike"] == 1.5 and k["ms"] == [True, True], "sets two_hander / mhcf, x1.5 vs pikemen %s" % k)
        check(k["h"]["gun"] and k["h"]["ranged"] and k["h"]["gunLag"] == 0.26 and k["h"]["at"] == "castle", "Hand Cannoneer is a foot gunner %s" % k["h"])
        run(page, "res[0] = {w: 5000, f: 5000, g: 5000, s: 5000}")
        train(page, sid, "dop", 2); train(page, sid, "hcn", 2)
        run(page, STEP, 100)
        dops = run(page, "units.filter(u=>u.team===0&&u.type==='dop').map(u=>u.id)"); hcs = run(page, "units.filter(u=>u.team===0&&u.type==='hcn').map(u=>u.id)")
        check(len(dops) == 2 and len(hcs) == 2, "trained %d Doppelsoldner, %d Hand Cannoneers" % (len(dops), len(hcs)))
        if dops:
            st_ = state(page, dops[0])
            check(st_["set"] == "two_hander" and st_["name"] == "Doppelsoldner", "Doppelsoldner draws the two_hander set %s" % st_)
            check(run(page, "((id)=>{const u=units.find(x=>x.id===id);return [u.maxhp,uatk(u)]})", dops[0]) == [85, 14], "hp 85 attack 14 on the field")
            # x1.5 against a pikeman: one blow on a hold-still pikeman, against a man-at-arms for the baseline
            dmg = run(page, """((id) => { const u = units.find(x => x.id === id), out = {};
              for (const t of ['pike', 'swords']) { const f = mkUnit(1, t, u.x + 0.5, u.y); const h0 = f.hp; damage(f, uatk(u), 0, u); out[t] = h0 - f.hp; f.dead = true; } return out })""", dops[0])
            check(dmg["swords"] > 0 and abs(dmg["pike"] / dmg["swords"] - 1.5) < 0.2, "x1.5 against pikemen: pike %s vs man-at-arms %s (a man-at-arms is also x1 for dop)" % (dmg["pike"], dmg["swords"]))
            shot(page, a.out, "hre_castle.png", dops + hcs, z=2.6)
            check(state(page, dops[0])["dir"], "the Doppelsoldner's baked frames are on screen (two_hander set decoded)")
            # the tint preview: red (default), yellow and black through the runtime mask tint (PE_HRE.setTint), no new bakes
            check(run(page, "DEF_COL.hre") == "gold" and run(page, "TEAM_COL[0]") == "gold", "the Empire's default unit tint is deep gold (DEF_COL.hre)")
            for name in ("red", "gold", "black"):
                run(page, "(n) => PE_HRE.setTint(n, 0)", name)
                shot(page, a.out, "hre_tint_%s.png" % name, dops[:1], z=5.0)
                check(run(page, "TEAM_COL[0]") == name, "tint preview %s" % name)
            run(page, "PE_HRE.setTint('gold', 0)")
        if hcs:
            st_ = state(page, hcs[0])
            check(st_["set"] == "mhcf" and st_["name"] == "Hand Cannoneer" and not st_["dism"], "Hand Cannoneer on foot, set %s" % st_["set"])
            fs = fight_setup(page, hcs[0], dist=3.8, n=3); run(page, STEP, 0.6)
            hp0 = run(page, "((id)=>units.find(u=>u.id===id).hp)", fs["foes"][0]); kinds = []
            for _ in range(240):
                run(page, STEP, 0.034); kinds += run(page, "((uid)=>arrows.filter(a=>a.src&&a.src.id===uid).map(a=>a.kind))", hcs[0])
            foe_hp = run(page, "((id)=>{const f=units.find(u=>u.id===id);return f?f.hp:-1})", fs["foes"][0])
            check("shot" in kinds, "the Hand Cannoneer fires a ball %s" % sorted(set(kinds)))
            acc = run(page, "[GUNACC.gunHitFactor('hcn', 'hre'), GUNACC.gunHitFactor('hcn', 'spa'), GUNACC.gunHitFactor('hcn', 'fra')]")
            check(abs(acc[0] - 0.68 * 0.8) < 0.005 and acc[0] > acc[1] > acc[2], "gun accuracy: the Empire's hand cannon is A tier (0.68) above Spain 0.58 and France 0.55 %s" % acc)
            shot(page, a.out, "hre_hand_cannoneer.png", hcs, z=3.2)
        page.close()

        # ---- 3b. the others unchanged
        for civ_, foe_ in (("spa", "fra"), ("fra", "eng")):
            page = open_game(ctx, civ_, foe_, errors, "#menu"); run(page, SETUP, [civ_, foe_, 6])
            sid = run(page, CASTLE, 0); acts = run(page, PANEL, sid)
            check("Doppelsoldner" not in acts and "Hand Cannoneer" not in acts, "%s: no Empire units at its Castle %s" % (civ_, acts))
            if civ_ == "spa": check("Conquistador" in acts, "spa: the Castle still offers the Conquistador")
            page.close()

        # ---- 4. Imperial Age: Gothic Gendarme
        def imp(civ_, foe_):
            c2 = br.new_context(viewport={"width": 1100, "height": 620}); pg = c2.new_page()
            pg.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            pg.add_init_script("try{localStorage.clear();localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','%s');localStorage.setItem('pe_foe','%s')}catch(_){};window.PE_SKIP_INTRO=true;" % (civ_, foe_))
            pg.goto(URL + "#world"); pg.wait_for_timeout(1800)
            pg.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
            pg.evaluate("(c) => PE_ROAM.begin({ civ: c, fresh: true })", civ_)
            pg.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); pg.wait_for_timeout(1200)
            run(pg, "advanceAge(0); advanceAge(0); 0")
            run(pg, "(() => { const b = buildings.find(x => x.team === 0 && x.type === 'tc'); PE_IMP.done(b, {type: 'r_cavalier'}); PE_IMP.done(b, {type: 'r_gendarme'}); })()")
            return pg
        INFO = "(() => { const u = mkUnit(0, 'knight', 31, 31), base = DEFS.knight.hp; const hp = u.maxhp; return { hp, name: uname('knight', 0), atk: uatk(u), set: PE_IMP.knightSet(u), age: AGE[0], arq: PE_IMP.arqCiv(0), civ: TEAM_CIV[0] } })()"
        pg = imp("hre", "fra"); h = run(pg, INFO)
        pg2 = imp("fra", "eng"); f = run(pg2, INFO)
        check(h["civ"] == "hre" and f["civ"] == "fra", "world civs %s %s" % (h["civ"], f["civ"]))
        check(h["age"] == 4 and h["name"] == "Gothic Gendarme" and f["name"] == "Gendarme", "Imperial Age: hre %s vs fra %s" % (h["name"], f["name"]))
        check(f["hp"] - h["hp"] == 30 and h["atk"] == f["atk"] and h["hp"] == 180 + 40 + 50, "the Empire's Gendarme has the standard +50 HP (France +80): hp %s vs %s" % (h["hp"], f["hp"]))
        check(run(pg, "CIV.hre.bonus") is None and run(pg2, "!!CIV.fra.bonus"), "the Empire has no knights-vs-archers bonus; France keeps it")
        check(h["arq"] is True and run(pg, "PE_IMP.unitOk(0, 'arquebusier')") is True, "the Empire trains the Arquebusier in the Imperial Age")
        fb = run(pg, """(() => { const u = mkUnit(0, 'knight', 31, 31), S = POCKET_EMPIRES_SPRITES, keep = [S.gendarme, S.gendarme_gothic], out = {};
          delete S.gendarme; delete S.gendarme_gothic; out.none = PE_IMP.knightSet(u); S.gendarme = {}; out.gend = PE_IMP.knightSet(u); S.gendarme_gothic = {}; out.goth = PE_IMP.knightSet(u);
          delete S.gendarme; delete S.gendarme_gothic; if (keep[0]) S.gendarme = keep[0]; if (keep[1]) S.gendarme_gothic = keep[1];
          let n = 0; const o = ctx.drawImage; ctx.drawImage = function () { n++; return o.apply(this, arguments) }; delete S.gendarme; PE_IMP.badge(u, 100, 100); ctx.drawImage = o; out.marker = n; return out })()""")
        # 89f40994: with no gendarme set the tier falls back to the baked cavalier, whose helm has no plume of its
        # own, so badge() draws the civ crest there (one image). The grey stand-in plume is still gone: one draw, not two.
        check(fb["goth"] == "gendarme_gothic" and fb["gend"] == "gendarme" and fb["marker"] == 1, "gothic set once baked; fallback gendarme draws the cavalier crest, not the grey plume (marker 1) %s" % fb)
        pg.close(); pg2.close()

        # ---- 5. the AI as the Empire
        page = open_game(ctx, "fra", "hre", errors, "#menu"); s = run(page, SETUP, ["fra", "hre", 7])
        run(page, "(()=>{const tc=buildings.find(b=>b.team===1&&b.type==='tc');for(let r=6;r<16;r++)for(let a=0;a<24;a++){const tx=Math.round(tc.cx+Math.cos(a/24*6.283)*r-2.5),ty=Math.round(tc.cy+Math.sin(a/24*6.283)*r-2.5);if(canPlace(tx,ty,5)){mkBuilding(1,'castle',tx,ty,true);recalcPop();popCap[0]=popCap[1]=200;return 1}}return 0})()")
        run(page, STEP, 150)
        n_ai = run(page, "units.filter(u=>u.team===1&&u.type==='dop').length")
        check(s["foe"] == "hre" and n_ai > 0, "AI Empire trained %d Doppelsoldner" % n_ai)
        page.close(); br.close()

    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
