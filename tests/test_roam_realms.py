#!/usr/bin/env python3
"""ENEMY REALMS (slice D4: ios/WebGame/realm.js + attack.js, docs/ENEMY_REALMS.md), headless against file://.

    python3 tests/test_roam_realms.py [--browser webkit|chromium] [--out DIR]

a. Every civ (sco/eng/fra/spa): the nearest enemy town is 60+ km away, tier 1, 4 to 6 men, in another region than home; the home region has no garrison towns.
b. Targets: an enemy town is listed on the Map only once SEEN/DISCOVERED (nearest first, tier pips, men, tribute); a neutral realm needs NO declare-war prompt.
c. Approach: the garrison spawns when the army comes near; a NEUTRAL garrison is peaceful (does not attack, is not auto-attacked); the first hostile act flips the realm to Enemy ("War: <Realm>", horn),
   the struck town holds for the surprise window then fights; kill them: "Garrison of X destroyed"; hold the centre: captured (purse, tribute toast); tribute accrues live and in the away sim.
d. Save / reload keeps the captured town, the stance and the tribute clock.
e. The ATTACK sheet: the sword opens it, nearest discovered targets in order with difficulty chips and the surprise hint, Quick attack picks the right row, Attack sets an attack-move march, no-targets message,
   the deployment is exactly the selection (default: soldiers only), type chips include / exclude, villagers hold back at the hold point, the party keeps the slowest speed, a woken ghost selection deploys.
No page errors. Screenshots in --out: realm_targets.png, realm_attack_sheet.png, realm_fight.png, realm_captured.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

FAST = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidEnabled: false}); 0"


def mk_init(civ):
    return INIT.replace("'pe_civ','sco'", "'pe_civ','%s'" % civ).replace("'pe_foe','eng'", "'pe_foe','%s'" % ("fra" if civ == "eng" else "eng"))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def new_page(civ, w=844, h=390):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script(mk_init(civ))
            return ctx, p

        def enter_world(p):
            p.wait_for_timeout(1200)
            p.click("#mmWorld")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = p.evaluate("PE_ROAM.err"); p.wait_for_timeout(1200)
            return err

        # ------------------------------------------------------------------ a. the first enemy town of each civ
        firsts = {}
        for civ in ("sco", "eng", "fra", "spa"):
            ctx, p = new_page(civ)
            p.goto(URL + "#world")
            err = enter_world(p)
            check(err is None, "[%s] World card started the roam (%s)" % (civ, err or "ok"))
            if err:
                ctx.close(); continue
            p.evaluate(FAST)
            info = p.evaluate("""() => { const T = PE_REALM.towns(), st = PE_WINDOW.state(), h = PE_ROAM.site, home = h.k;
                const f = T[0]; return { n: T.length, first: { id: f.id, name: f.name, km: f.km, tier: f.tier, men: f.men, rank: f.rank, k: f.k }, home: home, inHome: T.filter(t => t.k === home).length,
                  near: T.filter(t => t.km < 60).length, sorted: T.every((t, i) => !i || T[i - 1].km <= t.km), tier1: T.filter(t => t.km < 210 && t.rank !== 'capital').every(t => t.tier === 1) } }""")
            firsts[civ] = info["first"]
            sp = p.evaluate("({ fold: PE_DIPLO.realmOf(13), name: PE_DIPLO.realmName(12), k13: PE_REALM.towns().filter(t => t.k === 13).length, k12: PE_REALM.towns().filter(t => t.k === 12).length, tbl: PE_DIPLO.table.spa.concat(PE_DIPLO.table.fra) })")
            check(sp["fold"] == 12 and sp["name"] == "Spain" and sp["k13"] == 0 and (sp["k12"] == 0) == (civ == "spa") and 13 not in sp["tbl"], "[%s] Spain is one realm: Aragon folds into 12, no town of region 13, Spanish home has no enemy Spain towns (%d)" % (civ, sp["k12"]))
            check(info["n"] > 500 and info["inHome"] == 0 and info["near"] == 0 and info["sorted"], "[%s] %d enemy towns, none in the home region (%d) or under 60 km, nearest first" % (civ, info["n"], info["home"]))
            f = info["first"]
            check(f["km"] >= 60 and f["tier"] == 1 and 4 <= f["men"] <= 6 and f["k"] != info["home"], "[%s] first enemy town %s: %.0f km, tier %d, %d men (%s)" % (civ, f["name"], f["km"], f["tier"], f["men"], f["rank"]))
            check(info["tier1"], "[%s] every ordinary town within 210 km is tier 1" % civ)
            ctx.close()
        print("FIRSTS " + json.dumps(firsts))

        # ------------------------------------------------------------------ the main story, as Scotland
        ctx, p = new_page("sco")
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        shot = lambda name: p.screenshot(path=str(out / name))
        p.goto(URL + "#world")
        err = enter_world(p)
        check(err is None, "World card started the roam (%s)" % (err or "ok"))
        if err:
            return finish(br, errors, fails)
        ev(FAST)
        ev("window.__sfx = []; { const o = window.sfx; window.sfx = function (k) { window.__sfx.push(k); return o.apply(this, arguments); }; } 0")
        ev("window.__toasts = []; { const o = window.toast; window.toast = function (m) { window.__toasts.push(String(m)); return o.apply(this, arguments); }; } 0")
        ff = lambda n, dt=0.05: ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])

        def ff_until(cond, steps=20, dt=0.25, limit=4000):
            done = 0
            while done < limit:
                if ev(cond):
                    return True
                ff(steps, dt); done += steps
            return bool(ev(cond))

        town = ev("(() => { const t = PE_REALM.towns()[0]; PE_REALM.posOf(t.id); return { id: t.id, name: t.name, k: t.k, gx: t.gx, gy: t.gy, men: t.men } })()")
        check(town["name"] == "Berwick", "Scotland's first enemy town is Berwick")
        check(ev("PE_DIPLO.stance(%d)" % town["k"]) == "neutral", "its realm is Neutral by default")

        # ---- the attack sheet with nothing discovered
        ev("""(() => { const R = PE_ROAM.info().home, st = PE_WINDOW.state(); const h = units.filter(u => u.team === 0 && !u.dead && u.type !== 'vill' && !u.sc).length;
            for (let i = 0; i < 6; i++) mkUnit(0, 'knight', R.x - st.ox + 4 + i, R.y - st.oy + 8); return h })()""")
        ev("selection = []; 0")
        ev("document.getElementById('sword').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true }))")
        p.wait_for_timeout(300)
        sh = ev("(() => { const s = document.getElementById('atkSheet'); return s && { shown: getComputedStyle(s).display !== 'none', t: s.innerText, rows: s.querySelectorAll('.atkRow').length } })()")
        check(sh and sh["shown"], "the sword opens the Nearby targets sheet")
        ev("PE_ATTACK.close(); window.__rt = PE_RENC.targets; window.__rr = PE_REALM.targets; PE_RENC.targets = () => []; PE_REALM.targets = () => []; PE_ATTACK.open(); 0")
        sh = ev("(() => { const s = document.getElementById('atkSheet'); return { rows: s.querySelectorAll('.atkRow').length, t: s.innerText, scout: !!s.querySelector('button[data-scout]') } })()")
        check(sh["rows"] == 0 and "No targets discovered yet" in sh["t"] and (sh["scout"] or not ev("PE_SCOUT.units().length")), "with nothing discovered the sheet says so and offers Send scout (%r)" % sh["t"][:90].replace("\n", " "))
        ev("PE_ATTACK.close(); PE_RENC.targets = window.__rt; PE_REALM.targets = window.__rr; 0")
        check(ev("PE_REALM.targets({gx: 0, gy: 0}).length") == 0, "an undiscovered enemy town is not a target")
        ev("PE_ATTACK.close(); 0")

        # ---- header counts and the default deployment: soldiers only
        ev("selection = []; 0")
        hd = ev("PE_ATTACK.headerInfo()")
        check(hd["total"] == 6 and [c["type"] for c in hd["chips"]] == ["knight"], "nothing selected: the deployment is the soldiers only (6 knights, no villagers, no scout): %s" % json.dumps(hd))
        ev("selection = units.filter(u => u.team === 0 && !u.dead); 0")
        hd = ev("PE_ATTACK.headerInfo()"); types = {c["type"]: c["n"] for c in hd["chips"]}
        check(types.get("vill") == 5 and types.get("knight") == 6 and hd["total"] == sum(types.values()), "a selection deploys exactly itself, villagers and scout included: %s" % json.dumps(types))
        ev("PE_ATTACK.exclude('vill'); 0")
        hd2 = ev("PE_ATTACK.headerInfo()")
        check(hd2["total"] == hd["total"] - 5 and any(c["type"] == "vill" and c["off"] for c in hd2["chips"]), "the villager chip excludes them (total %d -> %d)" % (hd["total"], hd2["total"]))
        ev("PE_ATTACK.exclude('vill'); 0")
        check(ev("PE_ATTACK.deploy().length") == hd["total"], "the chip toggles back")

        # ---- discover Berwick: it is listed on the Map, nearest first, with tier pips, men and tribute
        ev("PE_ENDLESS.discoverDisc(%d, %d, 12); 0" % (town["gx"], town["gy"]))
        ev("selection = units.filter(u => u.team === 0 && !u.dead && u.type === 'knight'); 0")
        ev("PE_ROAM.openMap()")
        p.wait_for_function("PE_OW.isOpen() && document.querySelectorAll('#rtTargets .rtRow').length > 0", timeout=20000)
        rows = ev("[...document.querySelectorAll('#rtTargets .rtRow')].map(r => r.textContent)")
        check(any("Berwick" in r and "Scotland" not in r and "England" in r and "Tribute" in r and "4 men" in r and "●" in r for r in rows), "Berwick (England) is in the Targets once discovered: tier pip, 4 men, tribute: %r" % rows[:2])
        check(ev("!!document.querySelector('#rtTargets button[data-atk]')"), "the Targets panel has the Attack entry")
        shot("realm_targets.png")
        # the big map card of the town: realm and garrison line, no declare-war prompt anywhere
        ev("PE_OW.close(); 0")
        check(ev("!document.getElementById('rlmAsk') && !/Declare war/.test(document.body.innerText)"), "there is no Declare war prompt")

        # ---- the sheet lists the discovered target with a difficulty chip, the surprise hint, Quick attack
        ev("document.getElementById('sword').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true }))")
        p.wait_for_timeout(300)
        rws = ev("PE_ATTACK.rows()")
        bw = [r for r in rws if r["id"] == town["id"]]
        check(len(rws) >= 2 and bw and bw[0]["kind"] == "town" and bw[0]["hint"] == "surprise", "the sheet lists Berwick with the surprise hint: %s" % json.dumps([(r["name"], r["diff"], r["hint"], round(r["dist"])) for r in rws[:3]]))
        check(rws[0]["kind"] == "camp" and rws[0]["dist"] < bw[0]["dist"], "the nearer bandit camp is listed first (distance order)")
        check(all(rws[i]["dist"] <= rws[i + 1]["dist"] for i in range(len(rws) - 1)), "rows are in distance order")
        check(bw[0]["diff"] in ("easy", "fair"), "6 knights against 4 men is %s" % bw[0]["diff"])
        txt = ev("document.getElementById('atkSheet').innerText")
        check("(surprise attack)" in txt and "Quick attack" in txt and "Attack" in txt and ("Easy" in txt or "Fair" in txt), "the sheet shows the chip, the hint and Quick attack: %r" % txt[:150].replace("\n", " | "))
        q = ev("PE_ATTACK.quick()"); fairs = [r for r in rws if r["diff"] == "fair"]
        check(q and ((fairs and q["id"] == fairs[0]["id"]) or (not fairs and q["diff"] == "easy")), "Quick attack picks the nearest Fair target (else the nearest Easy): %s" % (q and q["name"]))
        shot("realm_attack_sheet.png")
        ev("PE_ATTACK.close(); 0")

        # ---- walk up; the garrison spawns on approach and is peaceful
        ev("PE_ROAM.teleport(%d, %d); 0" % (town["gx"] - 30, town["gy"]))
        ff(40, 0.25)
        gar = ev("(() => { const g = units.filter(u => u.gar && !u.dead); return { n: g.length, peace: g.every(u => u.peace && u.neu), team: g.every(u => u.team === 1), stance: g.map(u => u.stance)[0] } })()")
        check(gar["n"] == town["men"] and gar["team"], "the garrison of %d live team-1 men spawned on approach" % gar["n"])
        check(gar["peace"], "a neutral realm's garrison is peaceful (does not attack, you do not auto-attack it)")
        hp0 = ev("units.filter(u => u.team === 0 && !u.dead).map(u => u.hp).reduce((a, b) => a + b, 0)")
        ev("PE_ROAM.teleport(%d, %d); 0" % (town["gx"] - 16, town["gy"]))
        ff(120, 0.25)
        hp1 = ev("units.filter(u => u.team === 0 && !u.dead).map(u => u.hp).reduce((a, b) => a + b, 0)")
        check(hp1 >= hp0 and ev("PE_DIPLO.stance(%d)" % town["k"]) == "neutral", "standing near a neutral town starts nothing (hp %d -> %d, stance still neutral)" % (hp0, hp1))

        # ---- ATTACK through the sheet: one tap on Attack = a marching attack-move
        ev("selection = units.filter(u => u.team === 0 && !u.dead && u.type === 'knight'); 0")
        ev("document.getElementById('sword').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true }))")
        p.wait_for_timeout(300)
        check(ev("PE_ATTACK.isOpen()"), "sword opens the sheet again")
        ev("document.querySelector('#atkSheet button.atkGo[data-id=\"%s\"]').click()" % town["id"])
        last = ev("PE_ATTACK.last")
        check(last and last["fighters"] == 6 and last["goal"] and last["goal"]["am"], "Attack starts the march at once with attack-move: %s" % json.dumps(last))
        check(not ev("PE_ATTACK.isOpen()"), "the sheet closes")
        ev("window.__sfx.length = 0; window.__toasts.length = 0; 0")
        flipped = ff_until("PE_DIPLO.stance(%d) === 'enemy'" % town["k"], 8, 0.2, 1500)
        check(flipped, "the first hostile act flips the realm to Enemy by itself (no prompt)")
        check(any("War: England" in t for t in ev("window.__toasts")) and ev("window.__sfx").count("horn") == 1, "toast 'War: England' once and the horn cue once: %s %s" % (ev("window.__toasts")[:3], ev("window.__sfx")))
        st = ev("(() => { const g = units.filter(u => u.gar && !u.dead); return { n: g.length, hold: g.filter(u => u.peace).length, neu: g.filter(u => u.neu).length } })()")
        check(st["neu"] == 0, "the realm is no longer neutral for its garrison")
        shot("realm_fight.png")
        dead = ff_until("PE_REALM.garrison('%s') === 0" % town["id"], 20, 0.25, 3000)
        check(dead, "the garrison is destroyed")
        check(any("Garrison of Berwick destroyed" in t for t in ev("window.__toasts")), "toast: Garrison of Berwick destroyed")

        # ---- hold the centre: captured
        g0 = ev("res[0].g")
        ev("""(() => { const st = PE_WINDOW.state(), t = PE_REALM.town('%s'); const ks = units.filter(u => u.team === 0 && u.type === 'knight' && !u.dead);
            ks.forEach(u => { u.order = { type: 'move' }; u.path = null; setPath(u, t.gx - st.ox + 0.5, t.gy - st.oy + 0.5); }); return ks.length })()""" % town["id"])
        cap = ff_until("PE_REALM.captured('%s')" % town["id"], 20, 0.25, 4000)
        check(cap, "holding the centre captures the town")
        check(any("You captured Berwick: +30 gold tribute every 5 min" in t for t in ev("window.__toasts")), "toast: You captured Berwick: +30 gold tribute every 5 min  %s" % [t for t in ev("window.__toasts") if "captured" in t])
        check(ev("res[0].g") - g0 >= 60 - 5, "the one-time purse was paid (gold %d -> %d)" % (g0, ev("res[0].g")))
        check(ev("window.__sfx").count("horn") == 2, "horn cue on the capture only (war + capture = 2)")
        p.wait_for_timeout(300); shot("realm_captured.png")
        check(ev("PE_REALM.subdued(%d)" % town["k"]) is False, "a hamlet is not the capital: the realm is not subdued")

        # ---- tribute accrues live (game time) and conscripts wait for the town to be awake
        ev("units.filter(u => u.team === 0 && u.type === 'vill').forEach(u => { u.dead = true; u.hp = 0; }); 0")
        g1 = ev("res[0].g"); ff(1250, 0.25)   # 312 game seconds
        g2 = ev("res[0].g"); paid = ev("PE_REALM.stats().paid")
        check(g2 - g1 >= 30, "tribute accrues live: +%d gold after 5 game minutes" % (g2 - g1))
        ev("for (let i = 0; i < 12; i++) { popCap[0] = 500; PE_ROAM.ff(2, 0.5); } 0")
        check(ev("units.some(u => u.conscript === '%s')" % town["id"]), "a conscript of the town joined you (the trickle of soldiers): %s" % ev("JSON.stringify(PE_REALM.recOf('%s'))" % town["id"]))
        # the away sim (pure function): closed for 1 hour
        g3 = ev("res[0].g"); aw = ev("PE_REALM.away(3600)")
        check(aw and aw["gold"] == 2 * 30 and ev("res[0].g") - g3 == 60, "away 1 h: 2 payments (x0.2 scale), gold +%d" % (aw["gold"] if aw else -1))
        aw2 = ev("PE_REALM.away(1e9)"); check(aw2["gold"] == 12 * 30, "away for ever is capped at 12 payments (%d gold)" % aw2["gold"])
        check(ev("PE_REALM.away(-5) === null || PE_REALM.away(-5).gold === 0"), "never negative")

        # ---- save and reload
        ev("PE_ROAM.save()")
        st_before = ev("({ cap: PE_REALM.captured('%s'), st: PE_DIPLO.stance(%d), rec: PE_REALM.recOf('%s') })" % (town["id"], town["k"], town["id"]))
        p.reload(); p.wait_for_timeout(1500)
        p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p.wait_for_timeout(1500)
        st_after = ev("({ cap: PE_REALM.captured('%s'), st: PE_DIPLO.stance(%d), rec: PE_REALM.recOf('%s') })" % (town["id"], town["k"], town["id"]))
        check(st_after["cap"] and st_after["st"] == "enemy", "save / reload keeps the captured town and the stance (%s)" % json.dumps(st_after["rec"]))
        check(st_before["cap"], "(captured before the reload)")
        ev(FAST)

        # ---- the Attack march with support: villagers hold behind, the party keeps together, only the selection deploys
        t2 = ev("(() => { const l = PE_REALM.towns().filter(t => t.id !== '%s' && t.men <= 6).slice(0, 1)[0]; PE_REALM.posOf(l.id); return { id: l.id, name: l.name, k: l.k, gx: l.gx, gy: l.gy, men: l.men } })()" % town["id"])
        ev("PE_ENDLESS.discoverDisc(%d, %d, 12); 0" % (t2["gx"], t2["gy"]))
        ev("PE_ROAM.teleport(%d, %d); window.__id0 = uid; 0" % (t2["gx"] - 40, t2["gy"]))
        ev("""(() => { const st = PE_WINDOW.state(), x = %d - st.ox, y = %d - st.oy; for (let i = 0; i < 6; i++) mkUnit(0, 'knight', x + i * 0.7, y); for (let i = 0; i < 3; i++) mkUnit(0, 'vill', x + i * 0.7, y + 1.5); mkUnit(0, 'monk', x, y + 3);
            window.__new = units.filter(u => u.team === 0 && !u.dead && u.id >= window.__id0); selection = window.__new.slice(); return selection.length })()""" % (t2["gx"] - 34, t2["gy"]))
        hd = ev("PE_ATTACK.headerInfo()"); tp = {c["type"]: c["n"] for c in hd["chips"]}
        check(tp.get("knight") == 6 and tp.get("vill") == 3 and tp.get("monk") == 1, "header chips: 6 knights, 3 villagers, 1 monk: %s" % json.dumps(tp))
        ap_all = ev("PE_ATTACK.rows()")[0]["foe"]; fa = ev("PE_ATTACK.armyPower(PE_ATTACK.deploy(), PE_HOME.raidUnitPower)")
        ev("selection = window.__new.filter(u => u.type === 'knight'); 0")
        check(abs(ev("PE_ATTACK.armyPower(PE_ATTACK.deploy(), PE_HOME.raidUnitPower)") - fa) < 1e-6, "villagers and monks add 0 power")
        ev("selection = window.__new.slice(); 0")
        ev("document.getElementById('sword').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true }))")
        p.wait_for_timeout(200)
        ev("document.querySelector('#atkSheet button.atkGo[data-id=\"%s\"]').click()" % t2["id"])
        last = ev("PE_ATTACK.last")
        check(last and last["fighters"] == 6 and last["support"] == 4 and last["goal"] is not None, "Attack deploys the whole selection: 6 fighters + 4 support: %s" % json.dumps(last))
        sp = ev("(() => { const l = window.__new.filter(u => u.spd); return { n: l.length, spds: [...new Set(l.map(u => u.spd))], min: Math.min(...window.__new.map(u => DEFS[u.type].spd)) } })()")
        check(sp["n"] == 10 and len(sp["spds"]) == 1 and abs(sp["spds"][0] - sp["min"]) < 1e-9, "the party walks at its slowest unit's speed: %s" % json.dumps(sp))
        gcen = "Math.hypot(PE_WINDOW.state().ox + %s - %d, PE_WINDOW.state().oy + %s - %d)"
        mind = 1e9
        for _ in range(60):
            ff(20, 0.25)
            md = ev("""(() => { const st = PE_WINDOW.state(), v = window.__new.filter(u => !u.dead && u.type === 'vill'); return v.length ? Math.min(...v.map(u => Math.hypot(u.x + st.ox - %d, u.y + st.oy - %d))) : 999 })()""" % (t2["gx"], t2["gy"]))
            mind = min(mind, md)
            if ev("PE_REALM.garrison('%s') === 0 && PE_REALM.recOf('%s') && PE_REALM.recOf('%s').sp" % (t2["id"], t2["id"], t2["id"])):
                break
        check(mind >= 11, "villagers hold back during the fight: nearest %.1f tiles from the town centre (hold 14)" % mind)
        check(ev("PE_REALM.recOf('%s').sp" % t2["id"]) == 1 and ev("PE_REALM.garrison('%s')" % t2["id"]) == 0, "the second garrison is destroyed by the fighters (neutral -> war by the first hit; same realm is already Enemy)")
        ff(400, 0.25)
        check(ev("PE_ATTACK.paced()") == 0 or ev("PE_ROAM.info().goal") is not None, "the pace limit is released when the march ends")
        # ---- a woken ghost selection deploys
        ev("""(() => { const k = window.__new.filter(u => u.type === 'knight' && !u.dead).slice(0, 2); k.forEach(u => PE_WINDOW.parkUnit(u)); window.__park = k; selection = window.__new.filter(u => !u.dead && units.indexOf(u) >= 0); return k.length })()""")
        ev("PE_ROAM.teleport(%d, %d); 0" % (t2["gx"] + 90, t2["gy"] + 20))
        check(ev("window.__park.every(u => units.indexOf(u) < 0)"), "two knights sleep as ghosts")
        ev("PE_HOME.pull(window.__park); selection = window.__park.filter(u => units.indexOf(u) >= 0); 0")
        check(ev("PE_ATTACK.deploy().length") == 2, "a ghost selection woken by the box select deploys (2 knights)")

        # ---- Quick attack message when nothing good is near
        ev("PE_ATTACK.exclude('knight'); 0")
        check(ev("PE_ATTACK.quick()") is None, "with nothing deployable there is no quick pick")
        ctx.close()

        # ------------------------------------------------------------------ the Spanish strings
        ctx, p = new_page("sco")
        p.goto(URL + "#world"); err = enter_world(p)
        if not err:
            miss = p.evaluate("""() => ['War: {0}','Garrison of {0} destroyed','You captured {0}: +{1} gold tribute every {2} min','Nearby targets','Quick attack','Attack','(surprise attack)','Easy','Fair','Hard','Deadly',
                'No good targets nearby: explore with your scout','Tributary','Subdued','Enemy town of {0}','Send scout'].filter(k => !window.ES[k])""")
            check(not miss, "Spanish strings exist for the new texts (missing %s)" % miss)
        ctx.close()
        rc = finish(br, errors, fails)
        br.close()
    return rc


def finish(br, errors, fails):
    if errors:
        print("PAGE ERRORS:", errors[:5]); fails.append("page errors")
    else:
        print("PASS no page errors")
    print("\n%s" % ("ALL PASSED" if not fails else "FAILED: %d" % len(fails)))
    for f in fails:
        print(" -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
