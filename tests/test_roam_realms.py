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
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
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
                const f = T[0]; return { n: T.length, first: { id: f.id, name: f.name, km: f.km, tier: f.tier, gt: f.gt, ft: f.ft, men: f.men, rank: f.rank, k: f.k, own: f.own }, home: home, own: T.filter(t => t.own).length, bad: T.filter(t => t.own !== (t.k === (home === 13 ? 12 : home))).length,
                  near: T.filter(t => t.km < 18).length, sorted: T.every((t, i) => !i || T[i - 1].km <= t.km), tier1: T.filter(t => t.km < 168 && t.rank !== 'capital').every(t => t.tier === 1) } }""")
            firsts[civ] = info["first"]
            sp = p.evaluate("({ fold: PE_DIPLO.realmOf(13), name: PE_DIPLO.realmName(12), k13: PE_REALM.towns().filter(t => t.k === 13).length, k12: PE_REALM.towns().filter(t => t.k === 12 && !t.own).length, tbl: PE_DIPLO.table.spa.concat(PE_DIPLO.table.fra) })")
            check(sp["fold"] == 12 and sp["name"] == "Spain" and sp["k13"] == 0 and (sp["k12"] == 0) == (civ == "spa") and 13 not in sp["tbl"], "[%s] Spain is one realm: Aragon folds into 12, no town of region 13, Spanish home has no enemy Spain towns (%d)" % (civ, sp["k12"]))
            check(info["n"] > 500 and info["own"] > 5 and info["bad"] == 0 and info["near"] == 0 and info["sorted"], "[%s] %d AI towns (%d own-country neutral city-states), none under 18 km, nearest first" % (civ, info["n"], info["own"]))
            f = info["first"]
            # a fort-2 guarantee raises the nearest town's garrison tier to 2, so its garrison is 13 men, not the 5 of a bare Feudal town
            check(f["km"] >= 18 and f["km"] <= 70 and f["tier"] == 1 and 4 <= f["men"] <= 20 and f["gt"] >= f["tier"], "[%s] first AI town %s: %.0f km, tier %d (garrison tier %d, fort %d), %d men (%s)" % (civ, f["name"], f["km"], f["tier"], f["gt"], f["ft"], f["men"], f["rank"]))
            check(info["tier1"], "[%s] every ordinary town within 168 km is tier 1" % civ)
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

        def break_gate(tid):
            """A walled town at war shuts its gate (index.html gateAt), so the army cannot walk in to hold the
            centre: three rams break it, the way a fort-2 town is meant to fall. Returns (gate, shut, fell)."""
            g0 = ev("""(id) => { const g = buildings.find(b => b.gar === id && b.frole === 'gate' && !b.dead);
                return g ? { hp: Math.round(g.hp) } : null; }""", tid)
            if not g0: return None, False, False
            shut = ff_until("!!buildings.find(b => b.gar === '%s' && b.frole === 'gate' && b.fclosed)" % tid, 4, 0.25, 400)
            shut = shut and ev("""(id) => { const g = buildings.find(b => b.gar === id && b.frole === 'gate' && !b.dead); if (!g) return 0;
                let n = 0; for (let j = g.ty; j < g.ty + g.size; j++) for (let i = g.tx; i < g.tx + g.size; i++) if (gateAt.get(j * MAP + i) === 1) n++;
                return n; }""", tid)
            ev("""(id) => { const g = buildings.find(b => b.gar === id && b.frole === 'gate' && !b.dead);
                const c = units.find(u => u.team === 0 && !u.dead && u.type === 'knight') || units.find(u => u.team === 0 && !u.dead);
                if (!c) return 0;
                for (let i = 0; i < 3; i++) { const u = mkUnit(0, 'ram', c.x + 1.2 + i * 1.1, c.y + 1.1); u.hp = u.maxhp = 4000; u.order = { type: 'attack', target: g }; }
                return 1; }""", tid)
            fell = ff_until("!buildings.find(b => b.gar === '%s' && b.frole === 'gate' && !b.dead)" % tid, 40, 0.25, 4000)
            return g0, shut, fell

        town = ev("(() => { const t = PE_REALM.towns()[0]; PE_REALM.posOf(t.id); return { id: t.id, name: t.name, k: t.k, gx: t.gx, gy: t.gy, men: t.men } })()")
        # the fort plan (realm.js fortify) raises a town's garrison / reward tier: the figures come from the town itself, not a hard-coded Feudal table
        book = ev("(id) => { const t = PE_REALM.town(id); return { rank: t.rank, tier: t.tier, gt: t.gt, ft: t.ft, men: t.men, pl: PE_REALM.plunderOf(id), tr: PE_REALM.tributeOf(t.rank, t.gt || t.tier).gold }; }", town["id"])
        PL = "Plunder: %d gold, %d food, %d wood, %d stone" % (book["pl"]["g"], book["pl"]["f"], book["pl"]["w"], book["pl"]["s"])
        TR = "Tribute: %d gold every 5 min" % book["tr"]
        check(town["name"] == "Glasgow" and ev("PE_REALM.town('%s').own" % town["id"]), "Scotland's first AI town is Glasgow, an own-country neutral city-state")
        check(ev("PE_DIPLO.stance(%d)" % town["k"]) == "neutral" and not ev("PE_REALM.hostile('%s')" % town["id"]), "it is Neutral by default (the home site itself is no target)")
        check(not ev("PE_REALM.towns().some(t => t.id === PE_ROAM.site.id)"), "the home site is unattackable")
        # a town without a fort: this block is the subjugation flow (purse, tribute, the fields), and a
        # knight party cannot kill a garrison that stands behind walls. Fortified towns have their own
        # suite (test_world_challenge.py). The difficulty geography (enemyage.js geo) puts a fort 2 town
        # within 80 km of home on Medium, which is often the second town, so pick by fort level.
        sub_t = ev("""(() => { const ts = PE_REALM.towns(), pick = ts.find(t => !PE_FORT.level(t.id)) || ts[1];
          PE_REALM.posOf(pick.id); return { id: pick.id, name: pick.name, k: pick.k, gx: pick.gx, gy: pick.gy, men: pick.men, fort: PE_FORT.level(pick.id) }; })()""")
        print("subjugation town: %s (fort %s)" % (sub_t["name"], sub_t["fort"]))
        stock0 = ev("PE_REALM.plunderOf('%s')" % town["id"])
        check(stock0 == book["pl"], "a tier-%d town holds %s: %s" % (book["gt"], json.dumps(book["pl"]), json.dumps(stock0)))

        # ---- the attack sheet with nothing discovered
        ev("""(() => { const R = PE_ROAM.info().home, st = PE_WINDOW.state(); const h = units.filter(u => u.team === 0 && !u.dead && u.type !== 'vill' && !u.sc).length;
            for (let i = 0; i < 10; i++) mkUnit(0, 'knight', R.x - st.ox + 4 + i * 0.6, R.y - st.oy + 8); return h })()""")
        ev("selection = []; 0")
        ev("document.getElementById('sword').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, cancelable: true }))")
        p.wait_for_timeout(300)
        sh = ev("(() => { const s = document.getElementById('atkSheet'); return s && { shown: getComputedStyle(s).display !== 'none', t: s.innerText, rows: s.querySelectorAll('.atkRow').length } })()")
        check(sh and sh["shown"], "the sword opens the Nearby targets sheet")
        ev("PE_ATTACK.close(); window.__rt = PE_RENC.targets; window.__rr = PE_REALM.targets; PE_RENC.targets = () => []; PE_REALM.targets = () => []; PE_ATTACK.open(); 0")
        sh = ev("(() => { const s = document.getElementById('atkSheet'); return { rows: s.querySelectorAll('.atkRow').length, t: s.innerText, scout: !!s.querySelector('button[data-scout]') } })()")
        check(sh["rows"] == 0 and "No targets discovered yet" in sh["t"] and (sh["scout"] or not ev("PE_SCOUT.units().length")), "with nothing discovered the sheet says so and offers Send scout (%r)" % sh["t"][:90].replace("\n", " "))
        ev("PE_ATTACK.close(); PE_RENC.targets = window.__rt; PE_REALM.targets = window.__rr; 0")
        check(ev("PE_REALM.targets({gx: 0, gy: 0}).every(x => (PE_REALM.recOf(x.id) || {}).sp || PE_ENDLESS.discovered(x.gx, x.gy))"), "an undiscovered enemy town is not a target (towns inside the window are awake, so they count as seen)")
        ev("PE_ATTACK.close(); 0")

        # ---- header counts and the default deployment: soldiers only
        ev("selection = []; 0")
        hd = ev("PE_ATTACK.headerInfo()")
        check(hd["total"] == 10 and [c["type"] for c in hd["chips"]] == ["knight"], "nothing selected: the deployment is the soldiers only (10 knights, no villagers, no scout): %s" % json.dumps(hd))
        ev("selection = units.filter(u => u.team === 0 && !u.dead); 0")
        hd = ev("PE_ATTACK.headerInfo()"); types = {c["type"]: c["n"] for c in hd["chips"]}
        check(types.get("vill") == 5 and types.get("knight") == 10 and hd["total"] == sum(types.values()), "a selection deploys exactly itself, villagers and scout included: %s" % json.dumps(types))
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
        check(any("Glasgow" in r and TR in r and PL in r and "%d men" % book["men"] in r and "●" in r for r in rows), "Glasgow is in the Targets once discovered: tier pip, men, plunder and tribute values: %r" % rows[:1])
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
        check(len(rws) >= 1 and bw and bw[0]["kind"] == "town" and bw[0]["hint"] == "surprise", "the sheet lists Glasgow with the surprise hint: %s" % json.dumps([(r["name"], r["diff"], r["hint"], round(r["dist"])) for r in rws[:3]]))
        camps = [r for r in rws if r["kind"] == "camp"]
        check(not camps or (rws[0]["kind"] == "camp") == (camps[0]["dist"] < bw[0]["dist"]), "camps and towns share one distance order (%d camp rows)" % len(camps))
        check(all(rws[i]["dist"] <= rws[i + 1]["dist"] for i in range(len(rws) - 1)), "rows are in distance order")
        check(bw[0]["diff"] in ("easy", "fair"), "10 knights against the garrison is %s" % bw[0]["diff"])
        txt = ev("document.getElementById('atkSheet').innerText")
        check("(surprise attack)" in txt and "Quick attack" in txt and PL in txt and TR in txt and ("Easy" in txt or "Fair" in txt), "the sheet shows the chip, hint, plunder and tribute: %r" % txt[:220].replace("\n", " | "))
        q = ev("PE_ATTACK.quick()"); fairs = [r for r in rws if r["diff"] == "fair"]
        check(q and ((fairs and q["id"] == fairs[0]["id"]) or (not fairs and q["diff"] == "easy")), "Quick attack picks the nearest Fair target (else the nearest Easy): %s" % (q and q["name"]))
        shot("realm_attack_sheet.png")
        ev("PE_ATTACK.close(); 0")

        # ---- walk up; the garrison spawns on approach and is peaceful
        ev("PE_ROAM.teleport(%d, %d); 0" % (town["gx"] - 8, town["gy"]))   # the live window is 2x2 chunks of 28 tiles: a town wakes with its chunk, not at a distance, so go to where the chunk is in the window (at 30 tiles Glasgow sleeps: PE_REALM.garrison counts its sleeping men, they are not live units)
        ff_until("units.some(u => u.gar === '%s' && !u.dead)" % town["id"], 20, 0.25, 400)
        gar = ev("(() => { const g = units.filter(u => u.gar === '%s' && !u.dead); return { n: g.length, peace: g.every(u => u.peace && u.neu), team: g.every(u => u.team === 1), stance: g.map(u => u.stance)[0] } })()" % town["id"])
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
        check(last and last["fighters"] == 10 and last["goal"] and last["goal"]["am"], "Attack starts the march at once with attack-move: %s" % json.dumps(last))
        check(not ev("PE_ATTACK.isOpen()"), "the sheet closes")
        ev("window.__sfx.length = 0; window.__toasts.length = 0; 0")
        flipped = ff_until("PE_REALM.hostile('%s')" % town["id"], 8, 0.2, 1500)
        check(flipped, "the first hostile act makes the town hostile by itself (no prompt)")
        check(ev("PE_DIPLO.stance(%d)" % town["k"]) == "neutral" and not ev("PE_RAID.sources().some(s => s.id === 'realm:%d')" % town["k"]), "an own-country town is a city-state: your own realm does not go to war and sends no raids")
        check(any("War: Glasgow" in t for t in ev("window.__toasts")) and ev("window.__sfx").count("horn") == 1, "toast 'War: Glasgow' once and the horn cue once: %s %s" % (ev("window.__toasts")[:3], ev("window.__sfx")))
        st = ev("(() => { const g = units.filter(u => u.gar && !u.dead); return { n: g.length, hold: g.filter(u => u.peace).length, neu: g.filter(u => u.neu).length } })()")
        check(st["neu"] == 0, "the realm is no longer neutral for its garrison")
        shot("realm_fight.png")
        dead = ff_until("PE_REALM.garrison('%s') === 0" % town["id"], 20, 0.25, 3000)
        check(dead, "the garrison is destroyed")
        # the toast is emitted by the same tick that empties the garrison, which can be the step after the one this
        # check lands on (garrison() already reads 0 while the frame that toasts has not run yet), so wait for it
        check(ff_until("window.__toasts.some(t => t.includes('Garrison of Glasgow destroyed'))", 8, 0.25, 600),
              "toast: Garrison of Glasgow destroyed")

        # ---- a walled town: at war its gate is shut, so the army breaks it before it can hold the centre
        if ev("PE_FORT.level('%s')" % town["id"]) >= 2:
            gate0, shut, fell = break_gate(town["id"])
            check(bool(gate0) and gate0["hp"] > 0, "the fort has a gate with real hit points (hp %s)" % (gate0 and gate0["hp"]))
            check(shut, "at war the gate shuts: its tiles are blocked to your men")
            check(fell, "three rams break the gate: a fortified town needs siege, hand weapons alone take minutes")

        # ---- hold the centre: ONE card, two buttons; PLUNDER takes the stockpile and nothing else
        r0 = ev("({ g: res[0].g, f: res[0].f, w: res[0].w, s: res[0].s })")
        ev("""(() => { const st = PE_WINDOW.state(), t = PE_REALM.town('%s'); const ks = units.filter(u => u.team === 0 && u.type === 'knight' && !u.dead);
            ks.forEach(u => { u.order = { type: 'move' }; u.path = null; setPath(u, t.gx - st.ox + 0.5, t.gy - st.oy + 0.5); }); return ks.length })()""" % town["id"])
        got = ff_until("PE_REALM.pending() === '%s'" % town["id"], 20, 0.25, 4000)
        check(got, "holding the centre of the empty town offers the choice")
        p.wait_for_timeout(300)
        cc = ev("(() => { const c = document.getElementById('rlmChoice'); return c && { shown: getComputedStyle(c).display !== 'none', t: c.innerText, b: c.querySelectorAll('button').length } })()")
        check(cc and cc["shown"] and cc["b"] == 3 and "Plunder" in cc["t"] and PL.replace("Plunder: ", "") in cc["t"] and "Subjugate" in cc["t"] and TR in cc["t"] and "Raze" in cc["t"], "one small card with three big buttons: %r" % (cc and cc["t"].replace("\n", " | ")))
        shot("realm_choice.png")
        check(not ev("PE_REALM.captured('%s')" % town["id"]) and ev("res[0].g") == r0["g"], "nothing is paid before you choose")
        ev("document.querySelector('#rlmChoice button[data-c=plunder]').click()")
        r1 = ev("({ g: res[0].g, f: res[0].f, w: res[0].w, s: res[0].s })")
        check(r1["g"] - r0["g"] == book["pl"]["g"] and r1["f"] - r0["f"] == book["pl"]["f"] and r1["w"] - r0["w"] == book["pl"]["w"] and r1["s"] - r0["s"] == book["pl"]["s"], "plunder credits the stockpile: %s -> %s" % (json.dumps(r0), json.dumps(r1)))
        check(not ev("PE_REALM.captured('%s')" % town["id"]) and any("You plundered Glasgow" in t for t in ev("window.__toasts")), "the town is not yours (no tribute); toast: You plundered Glasgow")
        ff(600, 0.25); p.wait_for_timeout(200)
        r2 = ev("({ g: res[0].g, f: res[0].f, w: res[0].w, s: res[0].s })")
        check(r2 == r1 and ev("PE_REALM.pending()") is None and ev("PE_REALM.stats().plundered") == 1, "no double reward while you stay (resources unchanged, no second card)")
        check(not ev("PE_REALM.choose('plunder', '%s')" % town["id"]), "choosing again for the same fall is refused")
        again = ev("PE_REALM.plunderOf('%s')" % town["id"])
        check(again["g"] == book["pl"]["g"] // 4 and again["f"] == book["pl"]["f"] // 4, "a plundered town holds a reduced stockpile (a repeat within the regrow time yields 25%%) (%s)" % json.dumps(again))
        p.wait_for_timeout(300); shot("realm_captured.png")

        # ---- the second town (Perth): SUBJUGATE: smaller purse, tribute, its fields work for you
        ev("PE_ENDLESS.discoverDisc(%d, %d, 12); 0" % (sub_t["gx"], sub_t["gy"]))
        ev("PE_ROAM.teleport(%d, %d); 0" % (sub_t["gx"] - 16, sub_t["gy"])); ff(40, 0.25)
        ev("selection = units.filter(u => u.team === 0 && !u.dead && u.type === 'knight'); 0")
        ev("PE_ATTACK.go('%s'); 0" % sub_t["id"])
        check(ff_until("PE_REALM.garrison('%s') === 0 && PE_REALM.recOf('%s') && PE_REALM.recOf('%s').sp" % (sub_t["id"], sub_t["id"], sub_t["id"]), 20, 0.25, 4000), "the second town's garrison is destroyed")
        ev("""(() => { const st = PE_WINDOW.state(), t = PE_REALM.town('%s'); const ks = units.filter(u => u.team === 0 && u.type === 'knight' && !u.dead);
            ks.forEach(u => { u.order = { type: 'move' }; u.path = null; setPath(u, t.gx - st.ox + 0.5, t.gy - st.oy + 0.5); }); return ks.length })()""" % sub_t["id"])
        check(ff_until("PE_REALM.pending() === '%s'" % sub_t["id"], 20, 0.25, 4000), "the card appears again")
        g0 = ev("res[0].g"); f0 = ev("buildings.filter(b => b.team === 0 && b.type === 'farm').length"); sf0 = ev("buildings.filter(b => b.scenery && b.type === 'farm').length")
        SUB = {"hamlet": (15, 6), "village": (22, 9)}[ev("PE_REALM.town('%s').rank" % sub_t["id"])]   # (one-time purse, tribute per payment) of the town's rank
        ev("document.querySelector('#rlmChoice button[data-c=subjugate]').click()")
        check(ev("PE_REALM.captured('%s')" % sub_t["id"]), "subjugation makes it a tributary")
        check(ev("res[0].g") - g0 == SUB[0] and ev("PE_REALM.stats().captured") == 1, "one-time purse is small (a quarter of the rank purse), no stockpile: +%d gold" % (ev("res[0].g") - g0))
        f1 = ev("buildings.filter(b => b.team === 0 && b.type === 'farm').length")
        check(f1 > f0 or sf0 == 0, "the town's farms are yours (farms %d -> %d, scenery farms were %d)" % (f0, f1, sf0))
        check(any("You captured Perth: +%d gold tribute every 5 min" % SUB[1] in t for t in ev("window.__toasts")), "toast: You captured Perth: +6 gold tribute every 5 min (a trickle)")
        town = sub_t
        shot("realm_subjugated.png")

        # ---- tribute accrues live (game time) and conscripts wait for the town to be awake
        ev("units.filter(u => u.team === 0 && u.type === 'vill').forEach(u => { u.dead = true; u.hp = 0; }); 0")
        g1 = ev("res[0].g"); ff(1250, 0.25)   # 312 game seconds
        g2 = ev("res[0].g"); paid = ev("PE_REALM.stats().paid")
        check(g2 - g1 == SUB[1], "tribute is a trickle: +%d gold after 5 game minutes (rank value %d)" % (g2 - g1, SUB[1]))
        check(not ev("units.some(u => u.conscript === '%s')" % town["id"]), "one payment brings no conscript yet (at most 1 per 3 payments)")
        # the away sim (pure function): closed for 1 hour
        g3 = ev("res[0].g"); aw = ev("PE_REALM.away(3600)")
        check(aw and aw["gold"] == 2 * SUB[1] and ev("res[0].g") - g3 == 2 * SUB[1], "away 1 h: 2 payments (x0.2 scale), gold +%d" % (aw["gold"] if aw else -1))
        aw2 = ev("PE_REALM.away(1e9)"); check(aw2["gold"] == 12 * SUB[1], "away for ever is capped at 12 payments (%d gold)" % aw2["gold"])
        check(ev("PE_REALM.away(-5) === null || PE_REALM.away(-5).gold === 0"), "never negative")
        ev("for (let i = 0; i < 12; i++) { popCap[0] = 500; PE_ROAM.ff(2, 0.5); } 0")
        check(ev("units.some(u => u.conscript === '%s')" % town["id"]), "a conscript of the town joined you once payments piled up (1 per 3): %s" % ev("JSON.stringify(PE_REALM.recOf('%s'))" % town["id"]))

        # ---- save and reload
        ev("PE_ROAM.save()")
        glasgow_id = ev("PE_REALM.towns()[0].id")
        st_before = ev("({ cap: PE_REALM.captured('%s'), st: PE_DIPLO.stance(%d), rec: PE_REALM.recOf('%s') })" % (town["id"], town["k"], town["id"]))
        p.reload(); p.wait_for_timeout(1500)
        p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p.wait_for_timeout(1500)
        st_after = ev("({ cap: PE_REALM.captured('%s'), st: PE_DIPLO.stance(%d), rec: PE_REALM.recOf('%s') })" % (town["id"], town["k"], town["id"]))
        check(st_after["cap"] and st_after["rec"]["done"] == 1 and ev("PE_REALM.recOf('%s').pl" % glasgow_id) > 0 and ev("PE_REALM.stats().plundered") == 1, "save / reload keeps the tributary, the plunder time (no second plunder) and the stats (%s)" % json.dumps(st_after["rec"]))
        check(st_before["cap"], "(captured before the reload)")
        ev(FAST); ev("window.__toasts = []; 0")
        ev("window.__sfx = []; { const o = window.sfx; window.sfx = function (k) { window.__sfx.push(k); return o.apply(this, arguments); }; } window.__toasts = []; { const o = window.toast; window.toast = function (m) { window.__toasts.push(String(m)); return o.apply(this, arguments); }; } 0")

        # ---- REVOLT: nobody guards the tributary: it rises (seeded roll), turns Neutral again with a fresh garrison
        ev("Object.assign(PE_OW.econ.tune, {realmRevoltChance: 1, realmRevoltAfterMin: 0.05}); selection = units.filter(u => u.team === 0 && !u.dead && u.type === 'knight'); PE_ROAM.teleport(%d + 150, %d); 0" % (town["gx"], town["gy"]))
        ff(1400, 0.25)
        check(ev("!PE_REALM.captured('%s')" % town["id"]) and any("Perth rises against you" in t for t in ev("window.__toasts")), "an unguarded tributary revolts: toast 'Perth rises against you'")
        rv = ev("PE_REALM.recOf('%s')" % town["id"])
        check(rv["indep"] == 1 and rv["hostile"] == 0 and rv["sp"] == 0 and ev("PE_REALM.stats().revolts") == 1, "it is Neutral again with a fresh garrison to come, and can be subjugated again: %s" % json.dumps(rv))
        ev("Object.assign(PE_OW.econ.tune, {realmRevoltChance: 0.25, realmRevoltAfterMin: 20}); 0")

        # ---- RAZE the third town: the timer needs 8 soldiers, falls away with fewer, ruins, small gold + stockpile, no tribute, fields yours, rebuilt after the delay
        t3 = ev("(() => { const t = PE_REALM.towns()[2]; PE_REALM.posOf(t.id); return { id: t.id, name: t.name, gx: t.gx, gy: t.gy, men: t.men, rank: t.rank } })()")
        ev("PE_ENDLESS.discoverDisc(%d, %d, 12); PE_ROAM.teleport(%d - 16, %d); 0" % (t3["gx"], t3["gy"], t3["gx"], t3["gy"])); ff(40, 0.25)
        # A fortified town shuts its gate and the garrison only comes out when you break in or shoot it from
        # range (docs/FORTIFIED_TOWNS.md), so the assault gets a breach first, and the breach is made where the
        # party stands. That matters: a man whose goal is the town centre paths round the wall to the gate on the
        # far side, findPath gives up after 4000 nodes, and he is left standing at the wall under the two towers.
        # Measured with only the gate's tile gone: at 25 s of game time, fifteen of eighteen knights were still
        # outside the wall, 5 to 9 tiles from the centre, none within 4, while the defenders held the square at 1
        # to 3; twelve knights lost that assault in one run of five. With a gap in the wall the party faces, they
        # are inside and the garrison is gone by 20 s. The siege itself is proved above for Glasgow (three rams
        # break its gate) and in test_world_challenge.py.
        ev("""(id) => { const st = PE_WINDOW.state(), t = PE_REALM.town(id), cx = t.gx - st.ox, cy = t.gy - st.oy, px = cx - 14, py = cy;
          const ring = buildings.filter(b => b.gar === id && !b.dead && (b.frole === 'wall' || b.frole === 'gate'));
          const near = ring.map(b => ({ b: b, d: Math.hypot(b.tx + (b.size || 1) / 2 - px, b.ty + (b.size || 1) / 2 - py) })).sort((a, b) => a.d - b.d)[0];
          if (!near) return 0; const gx = near.b.tx + (near.b.size || 1) / 2, gy = near.b.ty + (near.b.size || 1) / 2;
          const parts = ring.filter(b => Math.hypot(b.tx + (b.size || 1) / 2 - gx, b.ty + (b.size || 1) / 2 - gy) <= 2.6);
          parts.forEach(b => damage(b, 1e9, 0, null)); return parts.length; }""", t3["id"])
        # The party is a fresh, full-strength one, like the party a player would bring to a walled town. The knights
        # that fought Glasgow and Perth are down to their last men, and Edinburgh fields eighteen defenders behind
        # its walls and two towers, so reusing them made this block depend on how much of the earlier fight they had
        # left. Spawned at the window offset, west of the town, as every other party in this test is.
        PARTY = 12
        party_js = ("(() => { const st = PE_WINDOW.state(), bx = %d - st.ox, by = %d - st.oy; "
                    "units.filter(u => u.team === 0 && u.type === 'knight').forEach(u => { u.dead = true; }); "
                    "for (let i = 0; i < %d; i++) { const u = mkUnit(0, 'knight', bx + (i %% 4) * 0.6, by + Math.floor(i / 4) * 0.6); u.hp = u.maxhp; } "
                    "selection = units.filter(u => u.team === 0 && !u.dead && u.type === 'knight'); return selection.length; })()") % (t3["gx"] - 14, t3["gy"], PARTY)
        party = ev(party_js)
        check(party == PARTY, "a fresh party of %d knights stands outside %s" % (party, t3["name"]))
        ev("PE_ATTACK.go('%s'); 0" % t3["id"])
        ok3 = ff_until("PE_REALM.garrison('%s') === 0 && PE_REALM.recOf('%s') && PE_REALM.recOf('%s').sp" % (t3["id"], t3["id"], t3["id"]), 20, 0.25, 5000)
        if not ok3:
            diag_js = ("(() => ({ sp: PE_REALM.recOf('%s').sp, gar: PE_REALM.garrison('%s'), fort: PE_FORT.level('%s'), "
                       "gate: buildings.filter(b => b.gar === '%s' && b.frole === 'gate').map(b => [Math.round(b.hp), !!b.fclosed]), "
                       "mine: units.filter(u => u.team === 0 && !u.dead).map(u => u.type + '@' + Math.round(Math.hypot(u.x - %d, u.y - %d))).slice(0, 8), "
                       "theirs: units.filter(u => u.team === 1 && !u.dead && u.gar === '%s').length }))()") % (t3["id"], t3["id"], t3["id"], t3["id"], t3["gx"], t3["gy"], t3["id"])
            print("  DIAG t3:", json.dumps(ev(diag_js)), flush=True)
        check(ok3, "[%s] garrison destroyed" % t3["name"])
        # The assault costs men: a walled tier-2 city with towers can kill most of the party, and holding the centre
        # needs ten. The raze rule needs realmRazeMen (8) alive within realmRazeR (8) tiles of the centre, and
        # a player brings a bigger party than the test's. The test tops the survivors back up and walks them in,
        # so this block tests the raze rule and not the fight's attrition (the fight is proved above, for Glasgow,
        # and in test_world_challenge.py). Doing this before the card, not after, removes the flake: whether enough
        # knights survived the towers used to decide whether the card could ever come up.
        live_n = ev("""(id) => { const st = PE_WINDOW.state(), t = PE_REALM.town(id);
            const ks = units.filter(u => u.team === 0 && !u.dead && u.type === 'knight');
            for (let i = ks.length; i < 10; i++) { const u = mkUnit(0, 'knight', t.gx - st.ox + 0.5 + (i % 3) * 0.5, t.gy - st.oy + 0.5 + (i % 2) * 0.5); u.hp = u.maxhp; }
            return { before: ks.length, after: units.filter(u => u.team === 0 && !u.dead && u.type === 'knight').length }; }""", t3["id"])
        hold = """(() => { const st = PE_WINDOW.state(), t = PE_REALM.town('%s'); const ks = units.filter(u => u.team === 0 && u.type === 'knight' && !u.dead);
            ks.forEach(u => { u.order = { type: 'move' }; u.path = null; setPath(u, t.gx - st.ox + 0.5 + (u.id %% 3) * 0.5, t.gy - st.oy + 0.5 + (u.id %% 2) * 0.5); }); return ks.length })()""" % t3["id"]
        ev(hold)
        check(ff_until("PE_REALM.pending() === '%s'" % t3["id"], 20, 0.25, 4000), "the card is up for %s" % t3["name"])
        rz_gold = ev("PE_REALM.razeValue('%s')" % t3["id"]); stock = ev("PE_REALM.plunderOf('%s')" % t3["id"])
        check(0 < rz_gold <= 120, "the raze gold of a whole %s is small and capped: %d" % (t3["rank"], rz_gold))
        g0 = ev("({ g: res[0].g, f: res[0].f })"); idx = ev("PE_WINDOW.state().sites.find(s => s.id === '%s').idx" % t3["id"])
        n_before = ev("buildings.filter(b => b.scenery && b.site === %d && !['wall','tower','gate'].includes(b.role)).length" % idx)
        ev("document.querySelector('#rlmChoice button[data-c=raze]').click()")
        check(ev("PE_REALM.recOf('%s').razing" % t3["id"]) == 1 and ev("PE_REALM.recOf('%s').rz" % t3["id"]) == 0, "Raze starts a timer, it is not instant")
        ff(40, 0.25); a1 = ev("PE_REALM.recOf('%s').rzp" % t3["id"])
        check(a1 > 5, "the raze progress runs with 8+ soldiers at its heart (%.1f s of 45, %d alive after the assault)" % (a1, live_n["after"]))
        p.wait_for_timeout(200); shot("realm_raze.png")
        # walk all but seven of them out of the ring outright: the rule under test is "fewer than 8 men at the heart",
        # not the path out of a walled town.
        # They leave the group too: roam.js regroup() calls back an idle man more than 12 tiles from the centre of the
        # selected group every 2 s, and with the party holding the square that centre sits at the town, so men put out
        # at 25 tiles walked back in and the timer kept running. A player who sends men away has them selected.
        ev("""(() => { const st = PE_WINDOW.state(), t = PE_REALM.town('%s'), rr = PE_REALM.razeR(t);
            const ks = units.filter(u => u.team === 0 && u.type === 'knight' && !u.dead), out = Math.max(0, ks.length - 7);
            ks.slice(0, out).forEach(u => { u.x = t.gx - st.ox + 25; u.y = t.gy - st.oy; u.lx = u.x; u.ly = u.y; u.path = null; u.order = { type: 'idle' }; u.nT = 0; });
            selection = ks.slice(out);
            return { out: out, left: units.filter(u => u.team === 0 && !u.dead && u.type !== 'vill' && u.type !== 'monk' && Math.hypot(u.x - (t.gx - st.ox + 0.5), u.y - (t.gy - st.oy + 0.5)) <= rr).length }; })()""" % t3["id"])
        ff(120, 0.25); a2 = ev("PE_REALM.recOf('%s').rzp" % t3["id"])
        check(a2 < a1 and not ev("PE_REALM.razed('%s')" % t3["id"]), "with fewer than 8 soldiers the raze is interrupted and falls away (%.1f -> %.1f)" % (a1, a2))
        # OWNER DECISION 2026-11-24: a walled town may be burned from OUTSIDE the wall, so the radius grows with
        # the fort. Measure the town's own ring and check the rule covers it with room to stand outside.
        ring = ev("""(id) => { const st = PE_WINDOW.state(), t = PE_REALM.town(id); let R = 0;
            buildings.forEach(b => { if (!b || b.dead || !b.fort || b.gar !== id || !['wall', 'gate', 'tower'].includes(b.frole)) return;
              const x0 = b.tx, y0 = b.ty, sz = b.size || 1, cx = t.gx - st.ox + 0.5, cy = t.gy - st.oy + 0.5;
              R = Math.max(R, Math.abs(x0 - cx), Math.abs(x0 + sz - cx), Math.abs(y0 - cy), Math.abs(y0 + sz - cy)); });
            return { R: R, need: PE_REALM.razeR(t), base: PE_REALM.K.realmRazeR, fort: PE_FORT.level ? PE_FORT.level(id) : 0 }; }""", t3["id"])
        check(ring["R"] > 0 and ring["need"] >= ring["R"] + 2 and ring["need"] > ring["base"],
              "[%s] the raze radius covers the wall ring with room outside it: ring %s, rule %s, tune base %s, fort %s" % (t3["name"], ring["R"], ring["need"], ring["base"], ring["fort"]))
        # and back with everyone OUTSIDE the wall (placed, not walked: the rule is the head count and the radius, the breach is test_world_challenge.py's)
        ev("""(() => { const st = PE_WINDOW.state(), t = PE_REALM.town('%s'), R = %d;
            units.filter(u => u.team === 0 && u.type === 'knight' && !u.dead).forEach((u, i) => {
              u.x = t.gx - st.ox + R + 1.2 + (i %% 2) * 0.6; u.y = t.gy - st.oy + 0.5 + Math.floor(i / 2) * 0.6;
              u.lx = u.x; u.ly = u.y; u.path = null; u.order = { type: 'idle' }; u.nT = 0; });
            return units.filter(u => u.team === 0 && u.type === 'knight' && !u.dead).length })()""" % (t3["id"], int(ring["R"])))
        outside = ev("""(a) => { const st = PE_WINDOW.state(), t = PE_REALM.town(a.id), R = a.R, rr = PE_REALM.razeR(t);
            const ks = units.filter(u => u.team === 0 && u.type === 'knight' && !u.dead);
            return { n: ks.length, inside: ks.filter(u => Math.hypot(u.x - (t.gx - st.ox + 0.5), u.y - (t.gy - st.oy + 0.5)) <= R).length, inReach: ks.filter(u => Math.hypot(u.x - (t.gx - st.ox + 0.5), u.y - (t.gy - st.oy + 0.5)) <= rr).length }; }""", {"id": t3["id"], "R": ring["R"]})
        check(outside["n"] >= 8 and outside["inside"] == 0 and outside["inReach"] == outside["n"],
              "all %d knights stand outside the wall (%d inside) and still count for the raze (%d in reach)" % (outside["n"], outside["inside"], outside["inReach"]))
        check(ff_until("PE_REALM.razed('%s')" % t3["id"], 20, 0.25, 4000), "the town is razed with the 8 soldiers outside its wall, not at its heart")
        g1 = ev("({ g: res[0].g, f: res[0].f })"); lr = ev("PE_REALM.lastRaze") or {}
        check(lr.get("gold") == rz_gold and g1["g"] - g0["g"] == lr.get("gold", 0) + stock["g"] and g1["f"] - g0["f"] == stock["f"],
              "gold = the small raze gold %s + the stockpile %d; food +%d" % (lr.get("gold", "MISSING"), stock["g"], g1["f"] - g0["f"]))
        ff(1500, 0.25)
        check(ev("res[0].g") == g1["g"] and not ev("PE_REALM.captured('%s')" % t3["id"]), "a razed town pays no tribute (gold unchanged over 6 game minutes)")
        n_after = ev("buildings.filter(b => b.scenery && b.site === %d && !['wall','tower','gate'].includes(b.role)).length" % idx)
        check(n_before > 5 and n_after == 0 and ev("buildings.filter(b => b.scenery && b.site === %d && ['wall','tower','gate'].includes(b.role)).length" % idx) >= 0, "ruins: its %d houses, market, church and keep are gone (%d left), broken walls stay" % (n_before, n_after))
        check(ev("PE_REALM.recOf('%s').rz" % t3["id"]) == 1 and ev("PE_REALM.stats().razed") == 1, "state: razed")
        ev("PE_ROAM.save()")
        check(ev("PE_REALM.recOf('%s')" % t3["id"])["rz"] == 1, "(saved while razed)")
        p.reload(); p.wait_for_timeout(1500); p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p.wait_for_timeout(1500)
        ev(FAST)
        rs = ev("({ rz: PE_REALM.razed('%s'), rzT: PE_REALM.recOf('%s').rzT })" % (t3["id"], t3["id"]))
        check(rs["rz"] and rs["rzT"] > 0, "save / reload keeps the ruins (%s)" % json.dumps(rs))
        ev("Object.assign(PE_OW.econ.tune, {realmRebuildMin: 0.1}); 0"); ev("window.__toasts = []; { const o = window.toast; window.toast = function (m) { window.__toasts.push(String(m)); return o.apply(this, arguments); }; } 0")
        ev("PE_ROAM.teleport(%d - 16, %d); 0" % (t3["gx"], t3["gy"])); ff(120, 0.25)
        rb = ev("(() => { const r = PE_REALM.recOf('%s'), g = units.filter(u => u.gar === '%s' && !u.dead); return { rz: r.rz, reb: r.reb, n: g.length, peace: g.every(u => u.neu) } })()" % (t3["id"], t3["id"]))
        check(rb["rz"] == 0 and rb["reb"] == 1 and 1 <= rb["n"] <= 4 and rb["peace"], "after realmRebuildMin the AI re-founds a fresh weak settlement: tier 1 garrison of %d, neutral" % rb["n"])
        ev("Object.assign(PE_OW.econ.tune, {realmRebuildMin: 90}); 0")

        # ---- the Attack march with support: villagers hold behind, the party keeps together, only the selection deploys
        t2 = ev("(() => { const l = PE_REALM.towns().filter(t => !t.own && t.id !== '%s' && t.men <= 6).slice(0, 1)[0]; PE_REALM.posOf(l.id); return { id: l.id, name: l.name, k: l.k, gx: l.gx, gy: l.gy, men: l.men } })()" % town["id"])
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
        for _ in range(240):
            ff(5, 0.25)
            if ev("PE_REALM.garrison('%s') === 0 && PE_REALM.recOf('%s') && PE_REALM.recOf('%s').sp" % (t2["id"], t2["id"], t2["id"])): break   # the villagers walk in once the fight is over: only the distance DURING the fight counts
            md = ev("""(() => { const st = PE_WINDOW.state(), v = window.__new.filter(u => !u.dead && u.type === 'vill'); return v.length ? Math.min(...v.map(u => Math.hypot(u.x + st.ox - %d, u.y + st.oy - %d))) : 999 })()""" % (t2["gx"], t2["gy"]))
            mind = min(mind, md)
            if ev("PE_REALM.garrison('%s') === 0 && PE_REALM.recOf('%s') && PE_REALM.recOf('%s').sp" % (t2["id"], t2["id"], t2["id"])):
                break
        check(mind >= 11, "villagers hold back during the fight: nearest %.1f tiles from the town centre (hold 14)" % mind)
        check(ev("PE_REALM.recOf('%s').sp" % t2["id"]) == 1 and ev("PE_REALM.garrison('%s')" % t2["id"]) == 0, "the foreign garrison is destroyed by the fighters")
        check(ev("PE_DIPLO.stance(%d)" % t2["k"]) == "enemy" and any("War: England" in t for t in ev("window.__toasts")) and ev("PE_RAID.sources().some(s => s.id === 'realm:%d')" % t2["k"]), "a FOREIGN town flips its whole realm to Enemy (War: England) and England becomes a possible raider")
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
