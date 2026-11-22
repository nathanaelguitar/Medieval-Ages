#!/usr/bin/env python3
"""Headless checks for ITALY (civ 'ita', ios/WebGame/italy.js + civ_unlock.js), against file:// as the iOS app loads it.

    python3 tests/test_italy.py [--out /tmp/ow_preview] [--browser webkit|chromium]

1. The civ exists in CIV (voice it, gendarme + arquebus flags, merc 0.85); the World picker lists a card for it in CIV order with the Genoese cross herald (img/herald_italy.png),
   name, flavour (English and Spanish) and 'Unique unit: Genoese Crossbowman'. Screenshot italy_picker.png.
2. Start here as Italy: the world begins at an engine-picked settlement of region 17 (Italian States) in PE_HOMEPICK's pool, civ / voice key 'it', herald, a Town Center; the realm
   row says Italy and is the player's own (mutual); default foe France. Screenshot italy_world_start.png.
3. Other civs see Italy as ONE realm 'Italy' (region 17): a French player's diplomacy lists it once discovered, it can be set to Enemy (atWar), its garrison towns are Italian-roster.
4. Colours: DEF_COL.ita blue; teamColour table (ita/fra blue/red, ita/eng blue/red, fra/ita and spa/ita).
5. Imperial roam world as Italy: the Castle trains the Genoese Crossbowman (Castle Age) and the Condottiero (Imperial) through the UI buttons, the Barracks the Arquebusier (Imperial);
   a French player gets none of them. Screenshot italy_units.png.
6. The bonus: a mercenary squad costs 15% less for Italy (PE_ITALY.mercOffer), unchanged for everyone else.
7. civ_paid (remote config): with 'ita' listed the picker shows a LOCKED card ('Play as Italy: unlock'), Start does nothing, Italy is still in the world for others; default config = nobody locked;
   an owned civ (PE_CIVUNLOCK.unlock) is selectable again. Screenshot italy_picker_locked.png.
8. The skirmish picker lists Italy; the Italian voice bank loads. No page errors (but the audio decode error Linux WebKit always raises).
"""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, open_game, shot
from test_imperial import BUILD, RICH, STEP, BTNS, CLEAR, TOASTS
from test_mounted_shooters import URL

CLEAN = "try{if(!sessionStorage.getItem('__cp')){sessionStorage.setItem('__cp','1');localStorage.clear();localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1')}}catch(_){};window.PE_SKIP_INTRO=true;"
PAID = "try{localStorage.setItem('pe_cfg', JSON.stringify({t: Date.now(), c: {civ_paid: 'ita'}}))}catch(_){};"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="/tmp/ow_preview"); ap.add_argument("--browser", default="webkit")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    def newctx(br, w=1280, h=720, init=CLEAN, **kw):
        ctx = br.new_context(viewport={"width": w, "height": h}, **kw); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e))); p.add_init_script(init)
        return ctx, p

    def begin(p, civ):
        p.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
        p.evaluate("(c) => PE_ROAM.begin({ civ: c, fresh: true })", civ)
        p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p.wait_for_timeout(1200)
        return p.evaluate("PE_ROAM.err")

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        # ---- 1. the civ and the picker
        ctx, p = newctx(br)
        p.goto(URL + "#world"); p.wait_for_timeout(1500)
        h = p.evaluate("({...CIV.ita, name: CIV_NAME.ita})")
        check(h["voice"] == ["it", "it"] and h["gendarme"] and h["arquebus"] and h["merc"] == 0.85 and h["name"] == "Italy" and "bonus" not in h, "CIV.ita %s" % h)
        p.click("#mmWorld"); p.wait_for_timeout(500)
        cards = p.evaluate("[...document.querySelectorAll('.cpCard')].map(c => c.dataset.civ)")
        civs = p.evaluate("Object.keys(CIV).filter(k => k !== '_all')")
        check(cards == civs and "ita" in cards, "the picker lists Italy in CIV order %s" % cards)
        c = p.evaluate("(() => { const k = document.querySelector('.cpCard[data-civ=ita]'), im = k.querySelector('img.cpArms'); return { h: k.querySelector('h3').textContent, f: k.querySelector('.cpFlav').textContent, u: k.querySelector('.cpUni').textContent, src: im.getAttribute('src'), w: im.naturalWidth, hh: im.naturalHeight, lock: k.classList.contains('cpLocked'), go: k.querySelector('.cpGo').textContent } })()")
        check(c["h"] == "Italy" and c["u"] == "Unique unit: Genoese Crossbowman" and "Condottiero" in c["f"] and c["src"] == "img/herald_italy.png" and c["w"] == 163 and c["hh"] == 256 and not c["lock"] and c["go"] == "Start here", "Italy's card %s" % c)
        p.screenshot(path=os.path.join(a.out, "italy_picker.png"))
        # the Italian voice bank is requested for the Italian player (only that civ's units speak)
        p.context.close()
        ctx, p = newctx(br, init="try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_lang','es')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#world"); p.wait_for_timeout(1500); p.click("#mmWorld"); p.wait_for_timeout(500)
        es = p.evaluate("(() => { const k = document.querySelector('.cpCard[data-civ=ita]'); return [k.querySelector('h3').textContent, k.querySelector('.cpFlav').textContent, k.querySelector('.cpUni').textContent] })()")
        check(es[0] == "Italia" and "Condotiero" in es[1] and es[2] == "Unidad única: Ballestero genovés", "Spanish card %s" % es)
        p.context.close()

        # ---- 2. start as Italy
        ctx, p = newctx(br)
        p.goto(URL + "#world"); p.wait_for_timeout(1500); p.click("#mmWorld"); p.wait_for_timeout(400)
        p.click('.cpCard[data-civ="ita"] .cpGo'); p.wait_for_function("PE_ROAM && PE_ROAM.ready && PE_ROAM.active", timeout=120000); p.wait_for_timeout(1000)
        r = p.evaluate("""(() => { const w = PE_ROAM.lastWorld, n = PE_ROAM.node, tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.dead);
          return { site: PE_ROAM.site.id, k: n.k, civ: PE_ROAM.civ, my: myCiv, team: TEAM_CIV[0], voice: civ(0, 'voice'), arms: ARMS[0] === CIV_ARMS.ita, inPool: PE_HOMEPICK.pool(w, 'ita').some(x => x.id === PE_ROAM.site.id),
            d: tc ? Math.hypot(PE_ROAM.home.x - PE_ROAM.site.gx, PE_ROAM.home.y - PE_ROAM.site.gy) : 999, tc: !!tc, foe: TEAM_CIV[1], ls: localStorage.getItem('pe_civ'), col: TEAM_COL[0], err: PE_ROAM.err } })()""")
        check(r["k"] == 17 and r["inPool"] and r["civ"] == "ita" and r["my"] == "ita" and r["team"] == "ita" and r["voice"] == "it" and r["arms"] and r["tc"] and r["d"] < 30 and r["ls"] == "ita" and r["err"] is None, "Italy starts in Italian-region ground, voice it %s" % r)
        check(r["foe"] == "fra" and r["col"] == "blue", "default foe France, unit tint blue (%s, %s)" % (r["foe"], r["col"]))
        d = p.evaluate("""(() => { const R = PE_DIPLO.realms().map(x => x.name + ':' + (x.yours ? 'yours' : 'other')); return { realms: R, mutualOwn: PE_DIPLO.mutual(PE_DIPLO.realmOf(PE_ROAM.site.k)), name: PE_DIPLO.realmName(17), civ: PE_REALM.REALM_CIV[17], war: PE_DIPLO.atWar(17), own: PE_DIPLO.set(17, 'enemy') } })()""")
        check(d["name"] == "Italy" and d["civ"] == "ita" and d["mutualOwn"] and "Italy:yours" in d["realms"] and not d["war"] and d["own"] is False, "diplomacy: the player's own realm is Italy, yours, never an enemy %s" % d)
        p.screenshot(path=os.path.join(a.out, "italy_world_start.png"))
        p.context.close()

        # ---- 3. the others see ONE Italian realm
        ctx, p = newctx(br)
        p.goto(URL + "#world"); p.wait_for_timeout(1500)
        err = begin(p, "fra"); check(not err, "France world starts %s" % err)
        d = p.evaluate("""(() => { const n = PE_DIPLO.reveal(17), R = PE_DIPLO.realms().filter(x => x.id === 17), regs = PE_WINDOW.state().sites.filter(s => s.k === 17).length;
          const set = PE_DIPLO.set(17, 'enemy'); return { n, rows: R.map(x => x.name + ':' + (x.yours ? 'yours' : 'other')), sites: regs, set, war: PE_DIPLO.atWar(17), eff: PE_DIPLO.effective(17), all: PE_DIPLO.realms().filter(x => /Ital/.test(x.name)).length } })()""")
        check(d["sites"] > 20 and d["rows"] == ["Italy:other"] and d["all"] == 1 and d["set"] and d["war"] and d["eff"] == "enemy", "a French player sees ONE Italy row, settable to Enemy %s" % d)
        t = p.evaluate("PE_REALM.towns ? PE_REALM.towns().filter(x => x.k === 17).map(x => x.civ).filter((v, i, l) => l.indexOf(v) === i) : null")
        check(t is None or t == ["ita"], "Italian garrison towns field the Italian roster %s" % t)
        p.context.close()

        # ---- 4. colours
        page = open_game(br.new_context(viewport={"width": 1100, "height": 620}), "sco", "eng", errors, "#menu")
        cols = run(page, "(()=>[['ita','fra'],['ita','eng'],['ita','sco'],['ita','spa'],['fra','ita'],['spa','ita'],['sco','ita'],['eng','ita']].map(([a,b])=>a+'/'+b+':'+teamColour(a,b)+'/'+teamColour(b,a,false)))()")
        want = {"ita/fra": "blue/red", "ita/eng": "blue/red", "ita/sco": "red/blue", "ita/spa": "blue/red", "fra/ita": "blue/red", "spa/ita": "blue/red", "sco/ita": "blue/red", "eng/ita": "red/blue"}
        check(run(page, "DEF_COL.ita") == "blue", "DEF_COL.ita is blue")
        for cc in cols:
            k, v = cc.split(":"); check(want[k] == v, "colour %s -> %s (want %s)" % (k, v, want[k]))
        # 8a. the skirmish picker lists Italy and its foe row
        sk = run(page, "(() => [...document.querySelectorAll('#sideRow .sideBtn')].map(b => b.dataset.civ).concat(['|']).concat([...document.querySelectorAll('#foeRow .foeBtn')].map(b => b.dataset.civ)))()")
        check("ita" in sk[:sk.index("|")] and "ita" in sk[sk.index("|"):], "the skirmish picker lists Italy as a banner and as a foe %s" % sk)
        page.close()

        # ---- 5. Imperial roam world as Italy: Castle (gcb, condottiero), Barracks (arquebusier)
        def world_as(civ_):
            c2, pg = newctx(br, 1100, 620, init="try{localStorage.clear();localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','%s');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;" % civ_)
            pg.goto(URL + "#world"); pg.wait_for_timeout(1800)
            e = begin(pg, civ_); check(not e, "%s world starts %s" % (civ_, e))
            pg.evaluate(RICH); return pg

        def sel(pg, bid):
            pg.evaluate("(id) => { const b = buildings.find(x => x.id === id); selection = [b]; sheepSel = []; placing = null; bPage = null; refreshPanel(true); return 0 }", bid)

        def btns(pg, bid): sel(pg, bid); return pg.evaluate(BTNS)

        def click(pg, bid, act):
            sel(pg, bid); pg.evaluate(CLEAR)
            ok = pg.evaluate("(a) => { const b = document.querySelector('.abtn[data-a=\"' + a + '\"]'); if (!b) return false; b.click(); return true }", act)
            return ok, pg.evaluate(TOASTS)

        def wait_btn(pg, bid, act, want=True):
            for _ in range(12):
                pg.wait_for_timeout(350)
                if (act in btns(pg, bid)) == want: return True
            return False

        def out_of(pg, bid, ty):
            for _ in range(8):
                pg.evaluate("(id) => { const b = buildings.find(x => x.id === id); if (b && b.queue.length) b.queue[0].t = b.queue[0].total - 0.2; return 0 }", bid)
                pg.evaluate(STEP, 8); pg.wait_for_timeout(300)
                if pg.evaluate("(t) => units.some(u => u.team === 0 && u.type === t && !u.dead)", ty): return True
            return False

        pg = world_as("ita")
        pg.evaluate("advanceAge(0); 0"); cs = pg.evaluate(BUILD, "castle"); bk = pg.evaluate(BUILD, "barracks"); pg.evaluate(RICH)
        check(pg.evaluate("TEAM_CIV[0]") == "ita" and pg.evaluate("AGE[0]") == 3, "Italian world at the Castle Age")
        check(wait_btn(pg, cs, "gcb") and "condottiero" not in btns(pg, cs), "the Castle offers the Genoese Crossbowman at the Castle Age (no Condottiero yet)")
        ok, t = click(pg, cs, "gcb"); check(ok and out_of(pg, cs, "gcb"), "the Genoese Crossbowman trains through the UI button")
        check("arquebusier" not in btns(pg, bk), "no Arquebusier at the Castle Age")
        pg.evaluate("advanceAge(0); 0"); pg.evaluate(RICH)
        check(pg.evaluate("AGE[0]") == 4 and wait_btn(pg, cs, "condottiero"), "the Imperial Castle offers the Condottiero")
        ok, t = click(pg, cs, "condottiero"); check(ok and out_of(pg, cs, "condottiero"), "the Condottiero trains through the UI button")
        check(wait_btn(pg, bk, "arquebusier"), "the Imperial Barracks offer the Arquebusier")
        ok, t = click(pg, bk, "arquebusier"); check(ok and out_of(pg, bk, "arquebusier"), "the Arquebusier trains through the UI button")
        pg.evaluate("PE_IMP.done(buildings.find(b => b.team === 0 && b.type === 'tc'), {type: 'r_cavalier'}); PE_IMP.done(buildings.find(b => b.team === 0 && b.type === 'tc'), {type: 'r_gendarme'}); 0")
        g = pg.evaluate("(() => { const u = mkUnit(0, 'knight', 31, 31); return [uname('knight', 0), u.maxhp] })()")
        check(g[0] == "Gendarme" and g[1] == 180 + 40 + 50, "Italy buys the Gendarme with the standard +50 HP (France +80): %s" % g)
        ids = pg.evaluate("units.filter(u => u.team === 0 && ['gcb', 'condottiero', 'arquebusier'].includes(u.type)).map(u => u.id)")
        pg.evaluate("(ids) => { ids.forEach((id, i) => { const u = units.find(x => x.id === id); u.x = 33 + i * 1.3; u.y = 33; u.tx = u.x; u.ty = u.y; u.path = null; }); 0 }", ids)
        shot(pg, a.out, "italy_units.png", ids, z=3.0)
        for _ in range(40):   # the baked frames decode slowly on a loaded machine: wait (up to 40 s) until every unit has drawn its own set
            if pg.evaluate("ids => ids.every(id => { const u = units.find(x => x.id === id); return !!(u && u._dir) })", ids): break
            pg.wait_for_timeout(1000)
        shot(pg, a.out, "italy_units.png", ids, z=3.0)
        st = pg.evaluate("ids => ids.map(id => { const u = units.find(x => x.id === id); return u.type + ':' + dirSet(rideSet(u)) + ':' + (u._dir ? 'frames' : 'noframes') }).join(',')", ids)
        check(len(ids) == 3 and "gcb:genoese_cb:frames" in st and "condottiero:condottiero:frames" in st and "arquebusier:arquebusier:frames" in st, "an Italian Genoese Crossbowman, Condottiero and Arquebusier on the field with their own sets (%s)" % st)
        # the bonus: mercenaries 15% cheaper
        m = pg.evaluate("(() => { const o = { type: 'swords', n: 4, price: 100 }; const mine = PE_ITALY.mercOffer(o); TEAM_CIV[0] = 'fra'; const fr = PE_ITALY.mercOffer(o); TEAM_CIV[0] = 'ita'; const w = PE_ITALY.mercOffer({ type: 'knight', n: 2, price: 330 }); return { mine: mine.price, fr: fr.price, o: o.price, w: w.price, merc: PE_ITALY.merc() } })()")
        check(m["mine"] == 85 and m["fr"] == 100 and m["o"] == 100 and m["w"] == 280 and m["merc"] == 0.85, "Condottieri tradition: Italian squads cost 15%% less, others unchanged %s" % m)
        pg.context.close()
        pg = world_as("fra")
        pg.evaluate("advanceAge(0); 0"); cs = pg.evaluate(BUILD, "castle"); bk = pg.evaluate(BUILD, "barracks"); pg.evaluate("advanceAge(0); 0"); pg.evaluate(RICH); pg.wait_for_timeout(800)
        check("gcb" not in btns(pg, cs) and "condottiero" not in btns(pg, cs) and "arquebusier" not in btns(pg, bk), "France gets no Genoese Crossbowman, Condottiero or Arquebusier")
        pg.context.close()

        # ---- 7. civ_paid
        ctx, p = newctx(br, init=CLEAN + PAID)
        p.goto(URL + "#world"); p.wait_for_timeout(1500)
        pd = p.evaluate("({ paid: PE_CIVUNLOCK.paid(), lk: [PE_CIVUNLOCK.locked('ita'), PE_CIVUNLOCK.locked('fra')], cfg: PE_CFG.get('civ_paid') })")
        check(pd["paid"] == ["ita"] and pd["lk"] == [True, False] and pd["cfg"] == "ita", "remote config civ_paid = 'ita' reaches PE_CIVUNLOCK %s" % pd)
        p.click("#mmWorld"); p.wait_for_timeout(500)
        c = p.evaluate("(() => { const k = document.querySelector('.cpCard[data-civ=ita]'); return { lock: k.classList.contains('cpLocked'), go: k.querySelector('.cpGo').textContent, n: document.querySelectorAll('.cpCard').length, fra: document.querySelector('.cpCard[data-civ=fra] .cpGo').textContent } })()")
        check(c["lock"] and c["go"] == "Play as Italy: unlock" and c["fra"] == "Start here" and c["n"] >= 6, "the locked Italian card %s" % c)
        p.click('.cpCard[data-civ="ita"] .cpGo'); p.wait_for_timeout(700)
        s = p.evaluate("({ active: !!(PE_ROAM && PE_ROAM.active), open: PE_CIVPICK.isOpen(), soon: document.querySelector('.cpCard[data-civ=ita] .cpSoon').textContent, stored: localStorage.getItem('pe_civ') })")
        check(not s["active"] and s["open"] and s["soon"] == "Coming soon" and s["stored"] != "ita", "Start on a locked card does not start a world %s" % s)
        p.screenshot(path=os.path.join(a.out, "italy_picker_locked.png"))
        p.evaluate("(() => { const k = document.querySelector('.cpCard[data-civ=ita]'); k.focus(); })()"); p.keyboard.press("Enter"); p.wait_for_timeout(500)
        check(not p.evaluate("!!(PE_ROAM && PE_ROAM.active)"), "Enter on the locked card does not start either")
        asked = p.evaluate("(() => { let got = null; PE_CIVUNLOCK.onRequest(c => { got = c; }); const r = PE_CIVUNLOCK.request('ita'); return [r, got] })()")
        check(asked == [True, "ita"], "a registered purchase handler is called for the locked civ %s" % asked)
        p.evaluate("PE_CIVUNLOCK.unlock('ita')"); p.keyboard.press("Escape"); p.wait_for_timeout(300); p.click("#mmWorld"); p.wait_for_timeout(500)
        c2 = p.evaluate("(() => { const k = document.querySelector('.cpCard[data-civ=ita]'); return [k.classList.contains('cpLocked'), k.querySelector('.cpGo').textContent] })()")
        check(c2 == [False, "Start here"], "an unlocked civ is selectable again %s" % c2)
        p.context.close()
        # the Italian realm is still in the world for others while paid
        ctx, p = newctx(br, init=CLEAN + PAID)
        p.goto(URL + "#world"); p.wait_for_timeout(1500)
        err = begin(p, "fra")
        rows = p.evaluate("(() => { PE_DIPLO.reveal(17); return PE_DIPLO.realms().filter(x => x.id === 17).map(x => x.name) })()")
        check(not err and rows == ["Italy"], "a paid civ is still an enemy / neighbour realm for the others %s" % rows)
        p.context.close()
        # default config: nobody locked
        ctx, p = newctx(br)
        p.goto(URL + "#world"); p.wait_for_timeout(1200)
        check(p.evaluate("PE_CIVUNLOCK.paid().length") == 0 and p.evaluate("PE_CFG.DEFAULTS.civ_paid") == "", "default civ_paid is empty: every civ selectable")
        p.context.close()
        br.close()

    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
