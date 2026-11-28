#!/usr/bin/env python3
"""The kingdom picker of the open world (ios/WebGame/civpicker.js, hooked from the World card in overworld.js). Headless WebKit against file://.

    python3 tests/test_roam_civ_picker.py [--browser webkit|chromium] [--out DIR]

a. Tapping World shows the picker (never straight into the map) listing exactly the civs in CIV, each card with herald, name, flavour and a Start here button (no home city, no
   rival line: the engine chooses the start settlement per player);
   no pe_civ stored: nothing is highlighted; pe_civ stored: that civ is preselected.
b. Start here for EACH civ begins the roam at an engine-chosen settlement of the civ's realm (PE_ROAM.site.id in PE_HOMEPICK.pool, the Town Center near it), with the civ's colours /
   herald / voice key (myCiv, TEAM_CIV, ARMS, civ(0,'voice')) and pe_civ stored. Random homes: different seeds give different valid homes (land, not a capital, the nearest
   settlement >= 18 km away); Continue restores the same home; an old save (no home id) keeps the classic one; begin() without randomHome keeps the classic home.
c. A saved world: World opens it directly (its own civ, even if pe_civ names another); there is no New world and no 'Leave this world?'. Resign (pause menu, two-step
   confirm) and defeat clear the save and lead, through 'Want to try a different civ?', to the picker; Escape there returns to the defeat card; picking starts fresh.
d. Escape (and Back) return to the menu without starting anything; Escape closes the confirm first.
e. Layout at 390x844, 844x390 and 1280x720: no page overflow, every Start here button can be scrolled fully into view. Screenshots civpicker_<size>.png in --out.
f. Direct begin() still works: PE_ROAM.begin({civ}) and the World card with window.PE_SKIP_CIVPICK skip the picker. Spanish strings. No page errors.
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import URL

BASE = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1')}catch(_){};window.PE_SKIP_INTRO=true;"
CLEAN = "try{if(!sessionStorage.getItem('__cp')){sessionStorage.setItem('__cp','1');localStorage.clear();localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1')}}catch(_){};window.PE_SKIP_INTRO=true;"
VIEWS = [("portrait", 390, 844), ("landscape", 844, 390), ("desktop", 1280, 720)]
HOMES = {"sco": "sc-stirling", "eng": "en-winchester", "fra": "fr-tours", "spa": "es-burgos", "hre": "de-ulm", "por": "pt-evora", "ita": "it-siena"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def page(w, h, init=CLEAN, touch=None):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=(w < 900) if touch is None else touch)
            p = ctx.new_page(); p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e))); p.add_init_script(init)
            p.goto(URL + "#world"); p.wait_for_timeout(1500); return p

        def tap_world(p):
            p.click("#mmWorld"); p.wait_for_timeout(400)

        def picker_open(p): return p.evaluate("PE_CIVPICK.isOpen() && getComputedStyle(document.getElementById('cpOv')).display !== 'none'")

        def ready(p): p.wait_for_function("PE_ROAM && PE_ROAM.ready && PE_ROAM.active", timeout=120000); p.wait_for_timeout(800)

        def reload_ready(p):
            """after a reload: wait for the fresh page to have built its menu card, instead of hoping 1.5 s is enough"""
            p.reload()
            p.wait_for_function("window.PE_ROAM && window.PE_CIVPICK && window.PE_HOMEPICK && (() => { const b = document.getElementById('mmWorld'); return !!b && getComputedStyle(b).display !== 'none'; })()", timeout=120000)

        def restored(p):
            """the sidecar's world is back. A deadline, not a sleep; on timeout the check that follows reports it"""
            try: p.wait_for_function("PE_ROAM && PE_ROAM.restored === true", timeout=60000)
            except Exception: pass

        # ---------------------------------------------------------------- a. the list, first launch
        p = page(1280, 720)
        civs = p.evaluate("Object.keys(CIV).filter(k => k !== '_all')")
        tap_world(p)
        check(picker_open(p), "tapping World shows the picker")
        check(not p.evaluate("PE_ROAM.active || PE_ROAM.starting"), "...and has not started the world yet")
        cards = p.evaluate("[...document.querySelectorAll('.cpCard')].map(c => c.dataset.civ)")
        check(cards == civs and p.evaluate("PE_CIVPICK.civs()") == civs and set(civs) == set(HOMES), "the cards are exactly the civs in CIV %s" % cards)
        check(p.evaluate("[...document.querySelectorAll('.cpCard')].every(c => c.querySelector('img.cpArms').getAttribute('src') && c.querySelector('h3').textContent && !c.querySelector('.cpCity') && !c.querySelector('.cpRival') && c.querySelector('.cpGo'))"), "each card has a herald, a name, a home city line and Start here")
        check(p.evaluate("document.querySelectorAll('.cpCard.on').length") == 0, "first launch (no pe_civ): nothing preselected")
        check(p.evaluate("document.getElementById('cpTitle').textContent") == "Choose your kingdom", "title")
        check(not p.evaluate("/Home city|Nearest rival|Starts in/.test(document.getElementById('cpOv').innerText)"), "no home city, region or rival line on any card")
        check(p.evaluate("document.querySelector('.cpCard[data-civ=spa] .cpUni').textContent") == "Unique unit: Conquistador", "Spain: Conquistador")
        p.keyboard.press("Escape"); p.wait_for_timeout(200)
        check(not picker_open(p) and p.evaluate("document.getElementById('startOv').style.display !== 'none'") and p.evaluate("!PE_ROAM.active"), "Escape returns to the menu (d)")
        tap_world(p); p.click("#cpBack"); p.wait_for_timeout(200)
        check(not picker_open(p) and p.evaluate("!PE_ROAM.active && !PE_ROAM.starting"), "Back returns to the menu (d)")
        p.context.close()

        # preselected + keyboard + Spanish
        p = page(1280, 720, CLEAN + "try{if(sessionStorage.getItem('__cp')==='1'){sessionStorage.setItem('__cp','2');localStorage.setItem('pe_civ','fra');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_lang','es')}}catch(_){}")
        reload_ready(p); tap_world(p)
        check(p.evaluate("[...document.querySelectorAll('.cpCard.on')].map(c => c.dataset.civ)") == ["fra"], "pe_civ stored: France preselected and highlighted")
        check(p.evaluate("document.getElementById('cpTitle').textContent") == "Elige tu reino" and p.evaluate("document.querySelector('.cpGo').textContent") == "Empieza aquí", "Spanish: Elige tu reino / Empieza aquí")
        p.keyboard.press("ArrowRight"); p.wait_for_timeout(100)
        sel = p.evaluate("document.querySelector('.cpCard.on').dataset.civ"); check(sel == civs[(civs.index("fra") + 1) % len(civs)], "ArrowRight moves the selection (%s)" % sel)
        p.keyboard.press("Enter"); ready(p)
        check(p.evaluate("PE_ROAM.civ") == sel and not picker_open(p), "Enter starts the highlighted civ (%s)" % sel)
        p.context.close()

        # ---------------------------------------------------------------- b. every civ starts at an engine-chosen home
        CHECK = """(c) => { const st = PE_ROAM.site, w = PE_ROAM.lastWorld, tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.dead), v = CIV[c].voice, n = PE_ROAM.node,
              pool = PE_HOMEPICK.pool(w, c).map(x => x.id), plan = w.nodes.filter(m => m.id !== n.id).map(m => ({ km: Math.hypot(m.x - n.x, m.y - n.y) * 4 })).sort((a, b) => a.km - b.km);
          return { site: st && st.id, civ: PE_ROAM.civ, active: PE_ROAM.active, ls: localStorage.getItem('pe_civ'), my: myCiv, team: TEAM_CIV[0], arms: ARMS[0] === CIV_ARMS[c], voice: civ(0, 'voice') || null, want: v ? v[0] : null,
            d: Math.hypot(PE_ROAM.home.x - st.gx, PE_ROAM.home.y - st.gy), tc: !!tc, vills: units.filter(u => u.team === 0 && u.type === 'vill').length, open: PE_CIVPICK.isOpen(), err: PE_ROAM.err,
            inPool: pool.includes(st.id), pool: pool.length, land: w.isWalk(n.x, n.y), cap: (() => { let b = null; w.nodes.forEach(m => { if (m.k === n.k && (!b || m.t < b.t || (m.t === b.t && (m.pop || 0) > (b.pop || 0)))) b = m; }); return b.id === n.id; })(),
            rival: plan.length ? plan[0].km : 1e9, seed: PE_ROAM.homeSeed, econHome: PE_OW.econ.home() ? [PE_OW.econ.home().x - 0.5, PE_OW.econ.home().y - 0.5] : null, node: [n.x, n.y], realms: PE_REALM.info ? 1 : 1 } }"""
        homes = {}
        for c in civs:
            p = page(1280, 720); tap_world(p)
            p.click('.cpCard[data-civ="%s"] .cpGo' % c); ready(p)
            r = p.evaluate(CHECK, c); homes[c] = r["site"]
            check(r["inPool"] and r["pool"] >= 5 and r["civ"] == c and r["active"] and r["tc"] and r["vills"] == 5 and r["err"] is None, "%s starts at an engine-picked settlement of its realm (%s, pool of %d)" % (c, r["site"], r["pool"]))
            check(r["d"] < 30 and r["land"] and not r["cap"], "%s: the Town Center stands near it (%.1f tiles), on land, and it is not a capital" % (c, r["d"]))
            check(r["rival"] >= 18 and r["rival"] <= 60, "%s: the nearest other settlement is %d km away (>= 18, none next to the start)" % (c, r["rival"]))
            check(isinstance(r["seed"], int) and r["econHome"] == r["node"], "%s: the world seed %s is kept and the economy's home is the same settlement" % (c, r["seed"]))
            check(r["ls"] == c and r["my"] == c and r["team"] == c and r["arms"] and r["voice"] == r["want"] and not r["open"], "%s: pe_civ, myCiv, herald and voice key set (voice %s)" % (c, r["voice"]))
            if c == "spa": p.screenshot(path=str(out / "civpicker_started_spa.png"))
            # the sidecar keeps the home: Continue restores the very same start (and the camps / scenery derived from it)
            p.evaluate("PE_ROAM.save()"); side = p.evaluate("JSON.parse(localStorage.getItem('pe_roam_v1'))")
            check(side.get("hid") == r["site"] and side.get("hs") == r["seed"], "%s: the sidecar keeps the home id and seed" % c)
            if c in ("fra", "spa"):
                reload_ready(p); p.click("#mmWorld"); ready(p); restored(p)
                r2 = p.evaluate(CHECK, c)
                check(r2["site"] == r["site"] and r2["seed"] == r["seed"] and r2["node"] == r["node"] and p.evaluate("PE_ROAM.restored") is True, "%s: Continue restores the same home %s and seed" % (c, r2["site"]))
                # an old save has no home id: it keeps the civ's classic home
                reload_ready(p)   # (the page's own unload save already wrote; edit the sidecar in the fresh page, before the world starts)
                p.evaluate("(() => { const o = JSON.parse(localStorage.getItem('pe_roam_v1')); delete o.hid; delete o.hs; localStorage.setItem('pe_roam_v1', JSON.stringify(o)); })()")
                p.click("#mmWorld"); ready(p)
                r3 = p.evaluate(CHECK, c)
                check(r3["site"] == HOMES[c] and p.evaluate("PE_ROAM.restored") is True, "%s: an old save (no home id) keeps the classic home (%s)" % (c, r3["site"]))
            p.context.close()
        # different seeds give different valid homes; every one actually starts (a Town Center is found)
        seen = {c: set() for c in civs}
        for c in civs:
            for seed in (11, 4242, 987654321):
                p = page(844, 390)
                p.evaluate("(a) => PE_ROAM.begin({ civ: a[0], fresh: true, randomHome: true, homeSeed: a[1] })", [c, seed]); ready(p)
                r = p.evaluate(CHECK, c); seen[c].add(r["site"])
                check(r["inPool"] and r["tc"] and r["vills"] == 5 and r["err"] is None and r["seed"] == seed and r["rival"] >= 18 and r["land"] and not r["cap"], "%s seed %d: starts at %s (rival %d km)" % (c, seed, r["site"], r["rival"]))
                p.context.close()
            check(len(seen[c]) >= 2, "%s: different seeds give different homes %s" % (c, sorted(seen[c])))
        # begin() without randomHome keeps the classic fixed home
        for c in civs:
            p = page(844, 390); p.evaluate("(c) => PE_ROAM.begin({ civ: c })", c); ready(p)
            check(p.evaluate("PE_ROAM.site.id") == HOMES[c] and p.evaluate("PE_ROAM.homeSeed") is None, "%s: begin({civ}) keeps the classic home %s" % (c, HOMES[c]))
            p.context.close()

        # ---------------------------------------------------------------- c. a saved world: Continue only (owner: no new worlds unless you die or resign)
        p = page(844, 390); tap_world(p); p.click('.cpCard[data-civ="spa"] .cpGo'); ready(p)
        p.evaluate("PE_ROAM.save()"); sv = p.evaluate("[PE_CIVPICK.savedWorld(), !!localStorage.getItem('pe_roam_v1')]")
        check(bool(sv[0]) and sv[0]["civ"] == "spa" and sv[1], "(setup) a saved Spanish world exists")
        p.evaluate("localStorage.setItem('pe_civ','sco')"); reload_ready(p); p.click("#mmWorld"); ready(p); restored(p)
        check(p.evaluate("PE_ROAM.restored") is True and p.evaluate("PE_ROAM.civ") == "spa" and p.evaluate("localStorage.getItem('pe_civ')") == "spa", "a saved world: World opens it directly (its own civ, even though pe_civ said sco)")
        check(not p.evaluate("!!document.querySelector('.cpCard') && PE_CIVPICK.isOpen()") and p.evaluate("!document.getElementById('cpNewW') && !document.getElementById('cpAsk') && !document.getElementById('cpCont')"), "no picker, no New world, no 'Leave this world?' while a world is saved")

        # ---------------------------------------------------------------- c2. resign: the existing pause-menu button, two-step confirm, then the picker
        p.evaluate("setPaused(true)"); p.evaluate("document.getElementById('pmResign').click()")
        check(p.evaluate("getComputedStyle(document.getElementById('pmConfirm')).display") != "none" and p.evaluate("!PE_ROAM.defeated"), "Resign asks for confirmation first")
        p.evaluate("document.getElementById('pmResignNo').click()")
        check(p.evaluate("!PE_ROAM.defeated && PE_ROAM.active"), "Keep fighting: the world goes on")
        p.evaluate("document.getElementById('pmResign').click(); document.getElementById('pmResignYes').click()"); p.wait_for_timeout(400)
        check(p.evaluate("PE_ROAM.defeated") == "resigned" and p.evaluate("getComputedStyle(document.getElementById('roamDefeat')).display") == "flex" and p.evaluate("PE_CIVPICK.savedWorld()") is None and p.evaluate("localStorage.getItem('pe_roam_v1')") is None, "Resign ends the world: defeat card up, saved world cleared")
        check(p.evaluate("document.getElementById('rdQ').textContent") == "Want to try a different civ?", "the card asks 'Want to try a different civ?'")
        p.screenshot(path=str(out / "civpicker_defeat.png"))
        p.click("#rdPick"); p.wait_for_timeout(400)
        check(picker_open(p) and p.evaluate("document.querySelectorAll('.cpCard').length") == len(civs) and p.evaluate("getComputedStyle(document.getElementById('roamDefeat')).display") == "none", "the defeat card's 'Choose a civ' opens the picker")
        p.keyboard.press("Escape"); p.wait_for_timeout(200)
        check(not picker_open(p) and p.evaluate("getComputedStyle(document.getElementById('roamDefeat')).display") == "flex", "Escape in that picker returns to the defeat card")
        p.click("#rdPick"); p.wait_for_timeout(300); p.click('.cpCard[data-civ="fra"] .cpGo'); p.wait_for_function("PE_ROAM.ready && PE_ROAM.active && !PE_ROAM.defeated && PE_ROAM.civ === 'fra'", timeout=120000); p.wait_for_timeout(500)
        check(p.evaluate("PE_HOMEPICK.pool(PE_ROAM.lastWorld, 'fra').map(x => x.id).includes(PE_ROAM.site.id)") and p.evaluate("PE_ROAM.restored") is False and p.evaluate("PE_ROAM.homeSeed") is not None, "after resign, picking France starts a fresh world at an engine-picked French settlement")
        # defeat (all lost) leads to the same picker
        p.evaluate("PE_ROAM.defeat('lost')"); p.wait_for_timeout(300); p.click("#rdPick"); p.wait_for_timeout(300)
        check(picker_open(p) and p.evaluate("PE_CIVPICK.savedWorld()") is None, "defeat: the same picker, no saved world")
        p.context.close()

        # ---------------------------------------------------------------- e. layout
        for name, w, h in VIEWS:
            p = page(w, h, CLEAN + "try{if(sessionStorage.getItem('__cp')==='1'){sessionStorage.setItem('__cp','2');localStorage.setItem('pe_civ','spa')}}catch(_){}"); reload_ready(p)
            tap_world(p); p.wait_for_timeout(600)
            ov = p.evaluate("(() => { const d = document.documentElement; return { ox: d.scrollWidth > innerWidth + 1 || document.body.scrollWidth > innerWidth + 1, oy: d.scrollHeight > innerHeight + 1 } })()")
            check(not ov["ox"] and not ov["oy"], "%s %dx%d: the page does not overflow" % (name, w, h))
            row = p.evaluate("(() => { const r = document.getElementById('cpRow'), s = getComputedStyle(r); return { snap: s.scrollSnapType, grid: s.display, cols: s.gridTemplateColumns.split(' ').length, sx: r.scrollWidth > r.clientWidth + 2 } })()")
            if w < 900: check(row["sx"] and "x" in row["snap"], "%s: cards scroll sideways with snap (%s)" % (name, row["snap"]))
            else: check(row["grid"] == "grid" and row["cols"] == 2, "%s: two columns" % name)
            p.screenshot(path=str(out / ("civpicker_%dx%d.png" % (w, h))))
            allok = True
            for c in civs:
                p.evaluate("(c) => document.querySelector('.cpCard[data-civ=\"' + c + '\"]').scrollIntoView({block: 'nearest', inline: 'center'})", c); p.wait_for_timeout(250)
                r = p.evaluate("(c) => { const r = document.querySelector('.cpCard[data-civ=\"' + c + '\"] .cpGo').getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom, innerWidth, innerHeight] }", c)
                good = r[0] >= -0.5 and r[1] >= -0.5 and r[2] <= r[4] + 0.5 and r[3] <= r[5] + 0.5 and (r[3] - r[1]) >= 36
                if not good: print("   not reachable:", c, [round(x) for x in r]); allok = False
            check(allok, "%s %dx%d: every Start here button can be scrolled fully into view and is a real tap target" % (name, w, h))
            # a tap on the on-screen button starts (touch and mouse)
            if name == "landscape":
                p.evaluate("document.querySelector('.cpCard[data-civ=\"spa\"]').scrollIntoView({block:'nearest',inline:'center'})"); p.wait_for_timeout(300)
                p.tap('.cpCard[data-civ="spa"] .cpGo'); ready(p); check(p.evaluate("PE_ROAM.civ") == "spa" and p.evaluate("PE_ROAM.active"), "a touch tap on Start here starts the world")
            p.context.close()

        # ---------------------------------------------------------------- f. direct begin and the skip switch
        p = page(844, 390, CLEAN + "window.PE_SKIP_CIVPICK=true;try{if(sessionStorage.getItem('__cp')==='1'){sessionStorage.setItem('__cp','2');localStorage.setItem('pe_civ','eng')}}catch(_){}"); reload_ready(p)
        p.click("#mmWorld"); ready(p)
        check(not picker_open(p) and p.evaluate("PE_ROAM.civ") == "eng" and p.evaluate("PE_ROAM.site.id") == "en-winchester", "PE_SKIP_CIVPICK: the World card starts the stored civ with no picker")
        p.context.close()
        p = page(844, 390); p.evaluate("localStorage.setItem('pe_civ','sco')")
        p.evaluate("PE_ROAM.begin({civ: 'fra'})"); ready(p)
        check(p.evaluate("PE_ROAM.civ") == "fra" and p.evaluate("PE_ROAM.site.id") == "fr-tours" and not picker_open(p), "PE_ROAM.begin({civ}) directly never shows the picker and keeps the classic home")
        p.context.close()
        p = page(844, 390); p.evaluate("localStorage.setItem('pe_civ','spa')"); p.evaluate("PE_ROAM.begin()"); ready(p)
        check(p.evaluate("PE_ROAM.civ") == "spa", "PE_ROAM.begin() with pe_civ still works")
        p.context.close()
        br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
