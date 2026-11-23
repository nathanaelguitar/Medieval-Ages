#!/usr/bin/env python3
"""ROAM CONTENT FIXES (QA Neon F07 F11 F15 F16 F21 F22; ios/WebGame roamenc.js, scout.js, roam.js, index.html, lang_es.js), headless against file://.

    python3 tests/test_roam_content_fixes.py [--browser webkit|chromium] [--out DIR]

a. F07 Merchant panel: every trade button names the resource and the quantity and the gold ('Buy 100 wood: 49g', 'Sell 100 stone: +61g'), from the merchant's own offers.
b. F11 Mercenary camp: the hire buttons state the squad ('Hire 4 Pikemen: 120g'); mercenaries may exceed the population cap (owner decision 2026-11-21, F11 by design: a hire at pop == cap works, pop 55/50
   is allowed, only a building's TRAINING waits for room). F21: the toast is plural and lower case ('Hired 4 pikemen'); the Wood Yard button is 'Wood Yard';
   an encounter's panel shows its own glyph, not the Barracks / House icon.
c. F15 Spanish: 'Mercenary camp' and every new string exists in lang_es.js; the camp's title and panel are Spanish; 'dominio público' has its accent; squads are plural in Spanish.
d. F16 Hobelar: the Idle count / button never mixes him in with idle villagers; he counts (and is selected alone) only when he is the only one idle at home; an exploring scout is
   no part of Idle, and the Scout chip under the minimap (a sleeping one too) selects him and the small x sends him home.
e. F22 The Defeat card's 'Choose a civ' grid centres its last row.
Screenshots in --out: qafix_content_merchant.png, _merc.png, _merc_es.png, _scout_chip.png, _defeat.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

INIT = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;"
PIN = "window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});"
INIT_EN = INIT + "try{localStorage.setItem('pe_lang','en')}catch(_){};" + PIN
INIT_ES = INIT + "try{localStorage.setItem('pe_lang','es')}catch(_){};" + PIN

PLURAL_EN = {"swords": "men-at-arms", "pike": "pikemen", "archer": "archers", "hob": "hobelars"}
RES = {"f": "food", "w": "wood", "s": "stone"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def session(init):
            ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script(init)
            p.goto(URL + "#world"); p.wait_for_timeout(1800)
            p.evaluate("try { localStorage.removeItem('pe_roam_v1'); } catch (_) {} 0")
            p.evaluate("PE_ROAM.begin({ fresh: true })"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=90000)
            check(p.evaluate("PE_ROAM.err") is None, "the roam world starts (%s)" % p.evaluate("PE_ROAM.err"))
            p.wait_for_function("units.filter(u => u.team === 0 && u.type === 'hob').length >= 1", timeout=60000); p.wait_for_timeout(600)
            return ctx, p

        def helpers(p):
            ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)

            def goto_place(pid, dy=5):
                return ev("""([id, dy]) => { const P = PE_RENC.place(id); PE_ROAM.teleport(P.gx, P.gy + dy); for (let i = 0; i < 12; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap(); return true; }""", [pid, dy])

            def pick(kind):
                return ev("""(kind) => { const l = PE_RENC.list(kind).filter(q => PE_RENC.place(q.id)).sort((a, b) => a.d - b.d); return l[0] ? { id: l[0].id, data: l[0].data, d: l[0].d } : null; }""", kind)

            def select_use(pid):
                ok = ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use); if (!b) return false; selection = [b]; refreshPanel(true); return true; }""", pid)
                p.wait_for_timeout(200); return ok

            def panel():
                return ev("""() => [...document.querySelectorAll('#panel .abtn[data-a="enc"]')].map(b => ({ t: b.getAttribute('data-t'), lbl: (b.querySelector('.albl') || {}).textContent || '', cost: ((b.querySelector('span') || {}).textContent || '').trim(), no: b.classList.contains('no') }))""")

            def toasts():
                return ev("[...document.querySelectorAll('#toasts .toast')].filter(d => !d.dataset.gone).map(d => d.textContent)")
            return ev, goto_place, pick, select_use, panel, toasts

        # ============================================================== English session
        ctx, p = session(INIT_EN); ev, goto_place, pick, select_use, panel, toasts = helpers(p)
        ev("recalcPop = () => { const n = popOf(0); popCap[0] = window.__cap === undefined ? 99 : window.__cap; popCap[1] = 99; }; window.__cap = 99; recalcPop(); 0")

        # ---------------------------------------------------------------- a. F07 the merchant
        mer = pick("merchant"); check(mer is not None, "found a merchant (%s)" % (mer and mer["id"]))
        goto_place(mer["id"], 5); check(select_use(mer["id"]), "tapping the merchant selects it")
        pn = panel(); offers = mer["data"]["offers"]
        exp = []
        for o in offers:
            if o["give"]["res"] == "g": exp.append(("Buy %d %s: %dg" % (o["get"]["qty"], RES[o["get"]["res"]], o["give"]["qty"]), "Buy %d %s" % (o["get"]["qty"], RES[o["get"]["res"]]), str(o["give"]["qty"])))
            else: exp.append(("Sell %d %s: +%dg" % (o["give"]["qty"], RES[o["give"]["res"]], o["get"]["qty"]), "Sell %d %s" % (o["give"]["qty"], RES[o["give"]["res"]]), "+" + str(o["get"]["qty"])))
        check([t["t"] for t in pn] == [e[0] for e in exp], "F07 the trade buttons say what and how much: %s (wanted %s)" % ([t["t"] for t in pn], [e[0] for e in exp]))
        check([t["lbl"] for t in pn] == [e[1] for e in exp] and [t["cost"] for t in pn] == [e[2] for e in exp], "F07 the visible label and gold figure on the button: %s" % [(t["lbl"], t["cost"]) for t in pn])
        icon = ev("document.querySelector('#panel .picon svg') ? document.querySelector('#panel .picon').innerHTML : ''")
        check("#c89b52" in icon and "M3 8.4" in icon, "F21 the merchant's panel carries its own stall glyph, not the House / Market icon")
        p.screenshot(path=str(out / "qafix_content_merchant.png"))

        # ---------------------------------------------------------------- b. F11 / F21 the mercenary camp
        merc = pick("merc"); check(merc is not None, "found a mercenary camp (%s)" % (merc and merc["id"]))
        ev("res[0].g = 5000; 0"); goto_place(merc["id"], 5); select_use(merc["id"])
        pn = panel(); offers = ev("PE_OW.econ.offersFor({ id: %s, d: PE_RENC.place(%s).d })" % (json.dumps(merc["id"]), json.dumps(merc["id"])))
        names = {"swords": "Men-at-Arms", "pike": "Pikemen", "archer": "Archers"}
        want = ["Hire 4 %s: %dg" % (names.get(o["type"], o["type"]), o["price"]) for o in offers]
        check([t["t"] for t in pn] == want, "F11 the hire buttons state the squad and the price: %s (wanted %s)" % ([t["t"] for t in pn], want))
        check(all(t["lbl"].startswith("4 ") for t in pn), "F11 the visible button label starts with the squad size: %s" % [t["lbl"] for t in pn])
        p.screenshot(path=str(out / "qafix_content_merc_panel.png"))
        icon = ev("document.querySelector('#panel .picon').innerHTML")
        check("M3 17" not in icon and "M10 3 2.5 17" in icon, "F21 the camp's panel shows a tent glyph, not the Stable icon")
        # owner decision 2026-11-21: mercenaries may EXCEED the population cap (F11 by design); only training in a building waits for room
        pop0 = ev("popOf(0)"); g0 = ev("Math.floor(res[0].g)")
        ev("window.__cap = popOf(0); recalcPop(); 0"); p.wait_for_timeout(700)
        select_use(merc["id"]); pn = panel()
        check(not any(t["no"] for t in pn), "F11 at pop == cap (%d/%d) the hire buttons are live, not greyed (%s)" % (ev("popOf(0)"), ev("popCap[0]"), [t["no"] for t in pn]))
        p.click('#panel .abtn[data-a="enc"] >> nth=0'); p.wait_for_timeout(250)
        typ = offers[0]["type"]; plural = PLURAL_EN.get(typ, typ)
        hired = [t for t in toasts() if t.startswith("Hired")]
        check(ev("popOf(0)") == pop0 + 4 and ev("popOf(0)") > ev("popCap[0]"), "F11 a hire at pop == cap succeeds: pop %d/%d" % (ev("popOf(0)"), ev("popCap[0]")))
        check(hired == ["Hired 4 %s" % plural], "F21 the toast is plural and lower case: %s (wanted Hired 4 %s)" % (hired, plural))
        check(not [t for t in toasts() if "Population limit" in t], "F11 no 'Population limit' toast on a hire")
        select_use(merc["id"]); p.click('#panel .abtn[data-a="enc"] >> nth=1'); p.wait_for_timeout(250)
        check(ev("popOf(0)") == pop0 + 8, "F11 a second hire while already over the cap works too: pop %d/%d" % (ev("popOf(0)"), ev("popCap[0]")))
        p.wait_for_timeout(500); pill = ev("document.getElementById('plp').innerText.replace(/\\s+/g, '')")
        check(pill == "%d/%d" % (pop0 + 8, pop0), "F11 the pop pill shows the overshoot normally (%s)" % pill)
        ev("recalcPop(); 0"); check(ev("popOf(0)") == pop0 + 8, "recalcPop with pop over the cap leaves the units alone")
        # a building cannot train a villager until pop < cap again
        ev("""() => { const h = PE_ROAM.home; PE_ROAM.teleport(h.x, h.y + 6); for (let i = 0; i < 20; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap(); return 1; }""")
        ev("window.__cap = popOf(0); recalcPop(); 0")
        r = ev("""() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc' && b.done && !b.scenery); res[0].f = 5000; const n0 = units.filter(u => u.team === 0 && u.type === 'vill').length, q0 = tc.queue.length;
            tryQueue(tc, 'vill'); const queued = tc.queue.length - q0; for (let i = 0; i < 600; i++) { time += 0.1; update(0.1); }
            const stuck = units.filter(u => u.team === 0 && u.type === 'vill').length === n0 && tc.queue.length > q0 - 0 && tc.queue.some(q => q.type === 'vill');
            window.__cap = popOf(0) + 1; recalcPop(); for (let i = 0; i < 100; i++) { time += 0.1; update(0.1); }
            return { queued, stuck, after: units.filter(u => u.team === 0 && u.type === 'vill').length - n0, left: tc.queue.filter(q => q.type === 'vill').length }; }""")
        check(r["queued"] == 1 and r["stuck"], "F11 over the cap the Town Center queues a villager but never trains him (%s)" % r)
        check(r["after"] == 1 and r["left"] == 0, "and once pop < cap he steps out (%s)" % r)
        p.screenshot(path=str(out / "qafix_content_merc.png"))
        wy = ev("(() => { const g = units.find(u => u.type === 'vill'); selection = [g]; refreshPanel(true); const b = document.querySelector('#panel .abtn[data-a=\"woodyard\"]'); return b ? b.querySelector('.albl').textContent : null })()")
        if wy is None:   # the villager's menu opens through Build economic on some layouts
            wy = ev("(() => { const b = document.querySelector('#panel .abtn[data-a=\"bEco\"]'); if (b) b.click(); const w = document.querySelector('#panel .abtn[data-a=\"woodyard\"]'); return w ? w.querySelector('.albl').textContent : null })()")
        check(wy == "Wood Yard", "F21 the lumber drop-off button is 'Wood Yard' like its completion toast (%s)" % wy)

        ctx.close()

        # ============================================================== a fresh start for the Hobelar (he is beside the village)
        ctx, p = session(INIT_EN); ev, goto_place, pick, select_use, panel, toasts = helpers(p)
        # ---------------------------------------------------------------- d. F16 the Hobelar and Idle
        r = ev("""() => { const v = units.filter(u => u.team === 0 && u.type === 'vill' && u.order.type === 'idle').length, h = units.find(u => u.team === 0 && u.type === 'hob');
            const n = idleOf(0); selectIdle(); return { asleep: PE_HOME.idleAsleep(), v, n, sel: selection.map(u => u.type), hobHome: PE_SCOUT.atHome(h) }; }""")
        check(r["hobHome"] and r["v"] >= 1 and r["n"] == r["v"] + r["asleep"], "F16 Idle counts the idle villagers only (%d awake + %d asleep), not the Hobelar beside them (counter %d)" % (r["v"], r["asleep"], r["n"]))
        check(r["sel"] and all(t == "vill" for t in r["sel"]) and len(r["sel"]) == r["v"], "F16 the Idle button selects only villagers: %s" % r["sel"])
        r = ev("""() => { units.forEach(u => { if (u.team === 0 && u.type === 'vill') u.order = { type: 'move', rg: 1 }; }); const n = idleOf(0); selectIdle(); return { n, sel: selection.map(u => u.type) }; }""")
        check(r["n"] == 1 and r["sel"] == ["hob"], "F16 when only the Hobelar waits idle at home he counts and is selected alone: %s" % r)
        ev("selection = units.filter(u => u.type === 'hob'); PE_SCOUT.explore(selection); 0"); p.wait_for_timeout(200)
        r = ev("""() => { const n = idleOf(0), v = units.filter(u => u.team === 0 && u.type === 'vill' && u.order.type === 'idle').length; selection = []; selectIdle(); return { n, v, sel: selection.map(u => u.type) }; }""")
        check(r["n"] == r["v"] and r["sel"] and "hob" not in r["sel"], "F16 an exploring Hobelar is not idle: counter %d (villagers %d), Idle selects %s" % (r["n"], r["v"], r["sel"]))
        ev("res[0].g = 5000; 0")
        dormant = False
        for i in range(40):
            ev("PE_ROAM.ff(100, 0.1)")
            if not ev("PE_SCOUT.info()[0].live"): dormant = True; break
        print("scout off-window: %s" % dormant)
        check(dormant, "the exploring Hobelar rode off the window (he sleeps in a chunk)")
        r = ev("""() => ({ sel: selection.length, m: PE_SCOUT.info()[0].m, disp: getComputedStyle(document.getElementById('roamScout')).display, txt: document.getElementById('roamScoutGo').textContent, idle: idleOf(0) })""")
        p.wait_for_timeout(500)
        r = ev("""() => ({ sel: selection.length, m: PE_SCOUT.info()[0].m, disp: getComputedStyle(document.getElementById('roamScout')).display, txt: document.getElementById('roamScoutGo').textContent, idle: idleOf(0), vill: units.filter(u => u.team === 0 && u.type === 'vill' && u.order.type === 'idle').length + PE_HOME.idleAsleep() })""")
        check(r["disp"] == "flex" and r["txt"] == "Scout exploring" and r["idle"] == r["vill"], "F16 the Scout chip shows 'Scout exploring' while he is away and Idle counts villagers only: %s" % r)
        p.screenshot(path=str(out / "qafix_content_scout_chip.png"))
        p.click("#roamScoutGo"); p.wait_for_timeout(600)
        r = ev("""() => ({ live: PE_SCOUT.info()[0].live, sel: selection.map(u => u.type), m: PE_SCOUT.info()[0].m })""")
        check(r["live"] and r["sel"] == ["hob"] and r["m"] == "x", "F16 tapping the chip brings him into view and selects him; he keeps exploring: %s" % r)
        p.click("#roamScoutX"); p.wait_for_timeout(400)
        r = ev("""() => ({ m: PE_SCOUT.info()[0].m, txt: document.getElementById('roamScoutGo').textContent, x: getComputedStyle(document.getElementById('roamScoutX')).display })""")
        p.wait_for_timeout(400)
        r = ev("""() => ({ m: PE_SCOUT.info()[0].m, txt: document.getElementById('roamScoutGo').textContent, x: getComputedStyle(document.getElementById('roamScoutX')).display })""")
        check(r["m"] == "h" and r["txt"] == "Scout returning" and r["x"] == "none", "F16 the small x sends him home ('Scout returning'): %s" % r)
        ctx.close()

        # ============================================================== Spanish session
        ctx, p = session(INIT_ES); ev, goto_place, pick, select_use, panel, toasts = helpers(p)
        ev("recalcPop = () => { popCap[0] = 99; popCap[1] = 99; }; recalcPop(); res[0].g = 5000; 0")
        keys = ["Mercenary camp", "Hire {0} {1}: {2}g", "Buy {0} {1}: {2}g", "Sell {0} {1}: +{2}g", "Buy {0} {1}", "Sell {0} {1}", "Scout exploring", "Scout returning", "Scout walking",
                "Scout: ride home", "Scout idle at home", "{0} gold lost, 1 building damaged", "1 man", "Population limit: build a House", "Walk up to it first", "Take relic", "Search the ruins",
                "Hired {0} {1}", "Rest", "Rested", "Wood Yard"]
        miss = ev("(ks) => ks.filter(k => !window.ES[k])", keys)
        check(miss == [], "F15 Spanish strings present for every key: missing %s" % miss)
        pub = ev("ES['Map data: Natural Earth (public domain), Copernicus DEM, GeoNames (CC BY 4.0).']")
        check("dominio público" in pub and "dominio publico" not in pub, "F15 'dominio público' has its accent: %s" % pub)
        check(ev("Object.values(ES).filter(v => /\\baqui\\b/.test(v)).length") == 0, "F15 no unaccented 'aqui' left in the table")
        merc = pick("merc"); goto_place(merc["id"], 5); select_use(merc["id"])
        title = ev("PE_RENC.title(buildings.find(q => q.enc === %s && q.use))" % json.dumps(merc["id"]))
        check(title == "Campamento mercenario", "F15 the camp's name is Spanish: %s" % title)
        pn = panel(); check(all(t["t"].startswith("Contratar 4 ") and t["t"].endswith("g") for t in pn), "F15 the hire buttons are Spanish with the squad: %s" % [t["t"] for t in pn])
        w = ev("[...document.querySelectorAll('#panel .abtn[data-a=\"enc\"] .albl')].map(b => [b.textContent, Math.round(b.scrollWidth), Math.round(b.parentElement.clientWidth)])")
        check(all(sw <= cw for _, sw, cw in w), "F15 the short Spanish labels fit their buttons: %s" % w)
        p.click('#panel .abtn[data-a="enc"] >> nth=0'); p.wait_for_timeout(250)
        hired = [t for t in toasts() if t.startswith("Contratados")]
        check(len(hired) == 1 and hired[0].startswith("Contratados 4 ") and hired[0].rstrip().endswith("s"), "F15 the hire toast is Spanish and plural: %s" % hired)
        p.screenshot(path=str(out / "qafix_content_merc_es.png"))
        mer = pick("merchant"); goto_place(mer["id"], 5); select_use(mer["id"]); pn = panel()
        w = ev("[...document.querySelectorAll('#panel .abtn[data-a=\"enc\"] .albl')].map(b => [b.textContent, Math.round(b.scrollWidth), Math.round(b.parentElement.clientWidth)])")
        check(all(sw <= cw for _, sw, cw in w), "F15 the short Spanish merchant labels fit their buttons: %s" % w)
        p.screenshot(path=str(out / "qafix_content_merchant_es.png"))
        check(all((t["t"].startswith("Comprar ") and t["t"].endswith("g")) or (t["t"].startswith("Vender ") and "+" in t["t"]) for t in pn), "F15 the merchant buttons are Spanish: %s" % [t["t"] for t in pn])

        # ---------------------------------------------------------------- e. F22 the Defeat grid
        # 'Choose a civ' opens the full civ picker now; the inline grid is its fallback (PE_SKIP_CIVPICK), and that grid is what F22 is about
        ev("window.PE_SKIP_CIVPICK = true; PE_ROAM.defeat('resigned'); 0"); p.wait_for_timeout(300); p.click("#rdPick"); p.wait_for_timeout(300)
        g = ev("""() => { const card = document.querySelector('#roamDefeat .rdCard').getBoundingClientRect(), bs = [...document.querySelectorAll('#roamDefeat .rdCivs button')].map(b => { const r = b.getBoundingClientRect(); return { l: r.left, r: r.right, t: r.top, w: r.width }; });
            return { cx: (card.left + card.right) / 2, bs }; }""")
        # every civ but the current one is a button (7 civs: 6 buttons, two per row); with an even count the last row is full, so also drop the last button to make the count odd
        check(len(g["bs"]) >= 3 and all(b["w"] > 20 for b in g["bs"]) and abs(g["bs"][0]["t"] - g["bs"][1]["t"]) < 2 and g["bs"][2]["t"] > g["bs"][0]["t"] + 10, "F22 the defeat grid lays out %d civ buttons two per row: %s" % (len(g["bs"]), g))
        g = ev("""() => { const bs0 = document.querySelectorAll('#roamDefeat .rdCivs button'); if (bs0.length % 2 === 0) bs0[bs0.length - 1].remove();
            const card = document.querySelector('#roamDefeat .rdCard').getBoundingClientRect(), bs = [...document.querySelectorAll('#roamDefeat .rdCivs button')].map(b => { const r = b.getBoundingClientRect(); return { l: r.left, r: r.right, t: r.top, w: r.width }; });
            return { cx: (card.left + card.right) / 2, bs }; }""")
        last = g["bs"][-1]; mid = (last["l"] + last["r"]) / 2
        check(len(g["bs"]) % 2 == 1 and abs(g["bs"][0]["t"] - g["bs"][1]["t"]) < 2 and last["t"] > g["bs"][0]["t"] + 10 and abs(mid - g["cx"]) < 3, "F22 the last (odd) civ button is centred under the row above: %s" % g)
        p.screenshot(path=str(out / "qafix_content_defeat.png"))
        ctx.close()

        br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILS: %d" % len(fails)); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
