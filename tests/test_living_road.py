#!/usr/bin/env python3
"""The living road (overworld slice 5): encounters from ios/WebGame/encounters.js wired into the overworld walk view (ios/WebGame/livingroad.js, battle
instance in village.js), headless WebKit against file://.

    python3 tests/test_living_road.py [--browser webkit|chromium] [--out DIR]

Places appear after discovery and not before; monastery rest / hire / relic once; relic and ruin collected once and persisted across a reload; hunting
ground fills a world food stock (shown only if non-zero); merchant trades and refuses; the bandit prompt (tier, force), Attack disabled without soldiers;
a battle with hired soldiers starts with the right unit counts, bandits on hold (they never move while the army stays away); victory pays the loot and
clears the camp (re-grows on the clock); defeat removes the soldiers and keeps the settlers; Retreat and leaving the page keep the survivors; nothing in
a battle touches the Continue slot, a village slot or the rest of pe_world_v1; state persists across a reload; no page errors.
Writes screenshots road_*.png into --out.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL
from test_mounted_shooters import STEP

PLACES = "(k) => PE_LIVINGROAD.places(k).map(p => ({ id: p.id, kind: p.kind, x: p.x, y: p.y, tier: p.tier, d: p.d, data: p.enc.data }))"
SAVES = "Object.keys(localStorage).filter(k => k.indexOf('pe_save_v1') === 0)"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/road_out")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    def page_of(ctx, hash_="#world"):
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError: Decoding failed" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT); p.goto(URL + hash_); p.wait_for_timeout(1500); return p

    later = [False]

    def open_world(p):
        p.evaluate("PE_OW.open()")
        p.wait_for_function("PE_OW.state().ready && PE_OW.state().frames > 0 && PE_OW.state().army", timeout=60000); p.wait_for_timeout(200)
        if later[0]: p.evaluate("PE_OW.econ.tune.now = () => Date.now() + 4 * 3600 * 1000")   # the page's clock runs 4 h on (a reload drops it)

    def reopen(p):                                          # a fresh load of the same page: the world comes back from pe_world_v1
        p.reload(); p.wait_for_timeout(1500); open_world(p)

    def warp(p, pl, dx=0.0):
        return p.evaluate("([x, y]) => PE_OW.econ.warp(x, y)", [pl["x"] + dx, pl["y"]])

    def away(p, pl, d=9.0):
        # walk off the place to land that is actually walkable (the east bake changed the coast and the frontier, so a fixed +9 east can be sea or wilderness)
        for ox, oy in ((d, 0), (-d, 0), (0, d), (0, -d), (d, d), (-d, -d), (d, -d), (-d, d)):
            if p.evaluate("([x, y]) => PE_OW.econ.warp(x, y)", [pl["x"] + ox, pl["y"] + oy]): return True
        return False

    def prompt(p): return p.evaluate("PE_LIVINGROAD.prompt()")
    def rows(p): return [r["text"] for r in (prompt(p) or {"rows": []})["rows"]]
    def toast(p): return p.evaluate("document.getElementById('owToast').textContent")
    def ext(p): return p.evaluate("PE_LIVINGROAD.state()")
    def gold(p): return p.evaluate("PE_OW.econ.gold()")
    def click_row(p, i): p.click('#owEnc .owMRow[data-i="%d"]' % i); p.wait_for_timeout(120)
    def chip(p): return p.evaluate("(() => { const e = document.getElementById('owRel'); return e.hidden ? null : e.textContent; })()")
    def stock_chip(p): return p.evaluate("(() => { const e = document.getElementById('owStock'); return e.hidden ? null : e.textContent; })()")

    def pick(places, pred=lambda q: True):
        l = sorted([q for q in places if pred(q)], key=lambda q: q["d"]); return l[0] if l else None

    def wait_battle(p):
        p.wait_for_function("PE_VILLAGE.active() && PE_VILLAGE.battleInfo() && started && units.length > 0", timeout=30000); p.wait_for_timeout(2500)

    def back_to_walk(p):
        p.click("#btEnd button"); p.wait_for_timeout(1200)
        p.wait_for_function("window.PE_OW && PE_OW.isOpen() && PE_OW.state().ready && PE_OW.state().army && PE_OW.state().frames > 0", timeout=60000); p.wait_for_timeout(300)
        if later[0]: p.evaluate("PE_OW.econ.tune.now = () => Date.now() + 4 * 3600 * 1000")

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        P = page_of(ctx); open_world(P); ev = P.evaluate

        # ---------------------------------------------------------------- placement, tuning, determinism
        kinds = {k: ev(PLACES, k) for k in ("bandits", "monastery", "relic", "ruin", "hunt", "merchant")}
        check(all(len(v) > 20 for v in kinds.values()), "every kind is placed: " + str({k: len(v) for k, v in kinds.items()}))
        tune = ev("PE_OW.econ.tune.enc")
        check(tune["sight"] == 14 and tune["kinds"]["bandits"]["per1000"] > 0 and tune["banditRegrowMin"] > 0, "PE_ENC.tuneDefault() is merged into the ECON table (econ.tune.enc) with the regrow knob")
        sig = "PE_LIVINGROAD.places().map(p => p.id + ':' + p.x + ',' + p.y + ':' + p.tier).join('|')"
        s1 = ev(sig); ev("PE_OW.econ.rebuild()"); s2 = ev(sig)
        check(s1 == s2 and len(s1) > 2000, "placement is identical on a rebuild")
        P2 = page_of(ctx); open_world(P2); check(P2.evaluate(sig) == s1, "and in a fresh page"); P2.close()
        home = ev("PE_OW.econ.home()")
        check(all(q["d"] > tune["graceRadius"] for q in kinds["bandits"]), "no bandits in the home region (grace radius)")
        check(max(q["tier"] for q in kinds["bandits"]) >= 3 and min(q["tier"] for q in kinds["bandits"]) == 1, "bandit tiers grow with distance from home (1..%d)" % max(q["tier"] for q in kinds["bandits"]))
        ms = ev("(() => { const w = PE_OW.world(), t0 = performance.now(); PE_ENC.placeAll(w, PE_OW.econ.tune.seed, Object.assign({}, PE_OW.econ.tune.enc, { home: { x: 211, y: 122 } })); return performance.now() - t0; })()")
        print("placeAll on the full map: %.0f ms" % ms)
        check(ms < 1500, "placement is cheap (%.0f ms, once per world build)" % ms)

        # ---------------------------------------------------------------- hidden before discovery, drawn after
        far = pick(kinds["relic"], lambda q: q["d"] > 60 and not ev("(id) => PE_OW.econ.visible(PE_LIVINGROAD.places().find(p => p.id === id))", q["id"]))
        ev("([x, y]) => PE_OW.setView(x, y, 10)", [far["x"], far["y"]]); P.wait_for_timeout(300)
        check(ev("PE_OW.econ.drawn()") == 0, "a relic shrine over undiscovered ground is not drawn")
        warp(P, far, 5.0); ev("([x, y]) => PE_OW.setView(x, y, 10)", [far["x"], far["y"]]); P.wait_for_timeout(300)
        check(ev("PE_OW.econ.drawn()") >= 1, "after the army comes within sight it is drawn (%d markers)" % ev("PE_OW.econ.drawn()"))

        # ---------------------------------------------------------------- walking (no warp): a ruin ~30 cells away, the prompt opens by itself
        ev("PE_OW.setFollow(true)")
        ev("([x, y]) => PE_OW.econ.warp(x, y)", [home["x"], home["y"]])
        ruin = None
        for q in sorted(kinds["ruin"], key=lambda q: q["d"])[:25]:
            if q["d"] < 22: continue
            r = ev("([x, y]) => PE_OW.orderTo(Math.floor(x), Math.floor(y))", [q["x"], q["y"]])
            if r and r.get("ok"): ruin = q; break
        check(ruin is not None, "found a ruin the army can walk to (%s)" % (ruin and ruin["id"]))
        for _ in range(120):
            if prompt(P): break
            ev("PE_OW.advance(0.5)")
        pr = prompt(P)
        check(pr is not None and pr["kind"] in ("ruin", "monastery", "relic", "hunt", "merchant", "bandits"), "walking up to an encounter opens the small prompt by itself (%s)" % (pr and pr["id"]))
        P.screenshot(path=str(out / "road_walk_prompt.png"))
        # take what this ruin holds: exact gold, once
        if pr and pr["id"] == ruin["id"]:
            g0 = gold(P); click_row(P, 0)
            check(gold(P) == g0 + ruin["data"]["gold"] and "+%d gold" % ruin["data"]["gold"] == toast(P), "ruin: '+%d gold' into the treasury" % ruin["data"]["gold"])
            check(prompt(P) is None and ext(P)["st"]["cleared"].get(ruin["id"]) == 1, "ruin: looted once, the prompt closes")
        ev("PE_OW.econ.warp(%f, %f)" % (home["x"], home["y"]))

        # ---------------------------------------------------------------- ruin (warp): once, persisted across a reload
        ru = pick(kinds["ruin"], lambda q: q["id"] != ruin["id"] and q["d"] > 30)
        warp(P, ru); check(rows(P) == ["Search"], "ruin prompt: Search")
        g0 = gold(P); click_row(P, 0)
        check(gold(P) == g0 + ru["data"]["gold"], "ruin: gold cache %d added once" % ru["data"]["gold"])
        warp(P, ru); check(prompt(P) is None and ev("PE_LIVINGROAD.cleared(PE_LIVINGROAD.places().find(p => p.id === '%s'))" % ru["id"]), "ruin: nothing left, no second prompt")
        reopen(P)
        g1 = gold(P); warp(P, ru)
        check(prompt(P) is None and ru["id"] in ext(P)["st"]["cleared"] and gold(P) == g1, "ruin stays looted after a reload")

        # ---------------------------------------------------------------- relic shrine: collect once, chip with count, persisted
        check(chip(P) is None, "no Relics chip before any relic")
        rl = pick(kinds["relic"], lambda q: q["d"] > 30)
        warp(P, rl); check(rows(P) == ["Collect"], "relic shrine prompt: Collect")
        click_row(P, 0)
        check(chip(P) == "Relics 1" and rl["data"]["relicId"] in ext(P)["st"]["relics"], "relic collected: top bar chip 'Relics 1'")
        P.click("#owRel"); P.wait_for_timeout(150)
        check(rl["data"]["relicName"] in ev("document.getElementById('owRelP').textContent"), "tapping the chip lists the relic by name")
        P.screenshot(path=str(out / "road_relics_chip.png")); P.click("#owRel")
        warp(P, rl); check(prompt(P) is None, "relic: collected once only")
        reopen(P)
        check(chip(P) == "Relics 1" and rl["id"] in ext(P)["st"]["cleared"], "relics persist across a reload")

        # ---------------------------------------------------------------- hunting ground: food stock, shown only if non-zero
        check(stock_chip(P) is None, "the world food stock chip is hidden while it is zero")
        hu = pick(kinds["hunt"], lambda q: q["d"] > 25)
        warp(P, hu); check(rows(P) == ["Hunt"], "hunting ground prompt: Hunt")
        click_row(P, 0)
        check(ext(P)["stock"]["f"] == hu["data"]["food"] and stock_chip(P) == "Food %d" % hu["data"]["food"], "hunt: %d food in the stock, chip shows it" % hu["data"]["food"])
        warp(P, hu); check(prompt(P) is None, "hunt: once")

        # ---------------------------------------------------------------- merchant: trade and refusal
        mc = pick(kinds["merchant"], lambda q: q["d"] > 25)
        warp(P, mc); offs = mc["data"]["offers"]
        check(len(rows(P)) == len(offs) >= 3, "merchant prompt: one row per offer (%d)" % len(offs))
        ev("PE_OW.econ.setGold(500)")
        buy = next(i for i, o in enumerate(offs) if o["id"] == "buy_food"); sell = next(i for i, o in enumerate(offs) if o["id"] == "sell_wood")
        f0 = ext(P)["stock"]["f"]; click_row(P, buy)
        check(gold(P) == 500 - offs[buy]["give"]["qty"] and ext(P)["stock"]["f"] == f0 + offs[buy]["get"]["qty"], "merchant: buying food deducts gold and adds food")
        g0 = gold(P); click_row(P, sell)
        check(gold(P) == g0 and "Not enough resources" in toast(P), "merchant: selling wood we do not have is refused with a toast")
        ev("(() => { PE_LIVINGROAD.state(); const x = PE_OW.econ.ext(); x.enc.stock.w = 300; })()"); warp(P, mc)
        click_row(P, sell)
        check(gold(P) == g0 + offs[sell]["get"]["qty"] and ext(P)["stock"]["w"] == 300 - offs[sell]["give"]["qty"], "merchant: selling wood adds gold and removes wood")
        ev("PE_OW.econ.setGold(5)"); warp(P, mc); click_row(P, next(i for i, o in enumerate(offs) if o["id"] == "buy_stone"))
        check(gold(P) == 5 and "Not enough resources" in toast(P), "merchant: a purchase without the gold is refused with a toast")

        # ---------------------------------------------------------------- monastery: rest heals, hire a monk, one relic only
        mo = pick(kinds["monastery"], lambda q: q["d"] > 20 and q["data"]["relicId"] and q["data"]["relicId"] != rl["data"]["relicId"])   # (relic ids repeat across the map, F7: a monastery whose relic the shrine already gave would add none)
        age0 = ev("AGE[0]")
        ev("PE_OW.econ.ext().enc.wd = 3; PE_OW.econ.setGold(400)")
        warp(P, mo); check(not any("Teutonic" in r for r in rows(P)), "Feudal Age: the monastery does not offer the knight %s" % rows(P))
        ev("AGE[0] = 3; 0")
        warp(P, mo); r0 = rows(P)
        check(r0[0] == "Rest" and r0[1].startswith("Hire a monk"), "monastery prompt: Rest and Hire a monk %s" % r0)
        P.screenshot(path=str(out / "road_monastery_prompt.png"))
        click_row(P, 0)
        e = ext(P)
        check(e["wd"] == 0 and mo["data"]["relicId"] in e["st"]["relics"] and chip(P) == "Relics 2", "Rest: the wounded are healed and the monastery hands over its relic")
        ev("PE_OW.econ.ext().enc.wd = 2"); warp(P, mo); click_row(P, 0)
        check(len(ext(P)["st"]["relics"]) == 2 and ext(P)["wd"] == 0, "a second Rest heals again but gives no second relic")
        tk = ev("PE_TEUTONIC.K.price")
        warp(P, mo); check([r[:11] for r in rows(P)] == ["Hire a monk", "Hire a Teut"] and rows(P)[1].endswith(str(tk)),
                           "healthy army, relic given: only Hire a monk and Hire a Teutonic Knight are left %s" % rows(P))
        g0 = gold(P); click_row(P, 0)
        check(ev("PE_OW.econ.roster().monk") == 1 and gold(P) == g0 - mo["data"]["monkCost"], "hire a monk: -%d gold, 1 monk in the roster" % mo["data"]["monkCost"])
        check(ext(P)["st"]["monasteryVisited"].get(mo["id"]) == 1, "the monastery is recorded as used")
        ros0 = ev("PE_OW.econ.roster()")
        warp(P, mo); g0 = gold(P); click_row(P, 0)
        check(ev("PE_OW.econ.roster().teutonic") == 1 and gold(P) == g0 - tk, "hire a Teutonic Knight: -%d gold, 1 in the roster" % tk)
        check(ext(P)["st"]["teutonicHired"].get(mo["id"]) == 1, "the knight is recorded at this house")
        check(ev("PE_LIVINGROAD.isSoldier('teutonic') && PE_LIVINGROAD.soldiers().teutonic === 1"),
              "the hired knight counts as a soldier in the world army")
        ev("(r) => PE_OW.econ.setRoster(r)", ros0)
        warp(P, mo); check(prompt(P) is None, "one knight per monastery: the offer is gone")
        ev("(a) => { AGE[0] = a; }", age0)

        # ---------------------------------------------------------------- bandits: prompt, disabled Attack, a screenshot of a busy stretch of road
        ev("PE_OW.econ.ext().enc.wd = 0")
        bd = pick(kinds["bandits"], lambda q: q["tier"] == 1)
        force = ev("(id) => PE_LIVINGROAD.force(PE_LIVINGROAD.places().find(p => p.id === id))", bd["id"]); nforce = sum(force.values())
        warp(P, bd); pr = prompt(P)
        check(pr and pr["title"] == "Bandits (tier 1): their force %d" % nforce, "bandit prompt: '%s'" % (pr and pr["title"]))
        check(rows(P) == ["Attack", "Walk away"] and pr["rows"][0]["disabled"] and "You need soldiers" in ev("document.getElementById('owEL').textContent"),
              "no soldiers (only settlers): Attack is disabled and says what to do")
        ev("document.querySelector('#owEnc .owMRow').click()"); P.wait_for_timeout(200)
        check(not ev("PE_VILLAGE.active()"), "a disabled Attack starts nothing; villagers never fight")
        P.screenshot(path=str(out / "road_bandit_prompt_nosoldiers.png"))
        click_row(P, 1); check(prompt(P) is None, "Walk away closes the prompt, the bandits stay put")
        warp(P, bd, 0.3); check(prompt(P) is None, "and it stays closed while the army lingers beside the camp")
        away(P, bd); warp(P, bd, 0.2); check(prompt(P) is not None, "walking off and coming back re-arms it")

        # busiest spot for the overview screenshot
        best = ev("""(() => { const L = PE_LIVINGROAD.places(), seen = {}; let b = null;
          for (const p of L) { if (p.kind !== 'monastery') continue; const ks = new Set(L.filter(q => Math.hypot(q.x - p.x, q.y - p.y) < 11).map(q => q.kind));
            if (!b || ks.size > b[0]) b = [ks.size, p.x, p.y]; } return b; })()""")
        ev("(b) => { PE_OW.econ.warp(b[1] + 3, b[2]); PE_OW.setFollow(true); }", best); P.wait_for_timeout(500)
        P.screenshot(path=str(out / "road_walk_icons.png"))
        print("icons on the overview screenshot: %d kinds within 11 cells" % best[0])
        ev("([x, y]) => PE_OW.econ.warp(x, y)", [home["x"], home["y"]])

        # ---------------------------------------------------------------- battle 1: hired soldiers, victory
        ev("PE_OW.econ.setRoster({ vill: 3, swords: 4, archer: 2, monk: 1 }); PE_OW.econ.setGold(100)")
        warp(P, bd); pr = prompt(P)
        before_world = json.loads(ev("localStorage.getItem('pe_world_v1')")); keep = {k: before_world[k] for k in ("civ", "x", "y", "disc")}
        check(not pr["rows"][0]["disabled"], "with soldiers Attack is enabled")
        click_row(P, 0); wait_battle(P)
        info = ev("({ mine: units.filter(u => u.team === 0 && !u.dead).length, villagers: units.filter(u => u.team === 0 && u.type === 'vill').length, foes: units.filter(u => u.team === 1 && !u.dead).length, hold: units.filter(u => u.team === 1).every(u => u.hold), mapsz: MAP, pic: units.filter(u => u.team === 0).map(u => u.type).sort().join(',') })")
        check(info["mine"] == 6 and info["villagers"] == 0 and info["pic"] == "archer,archer,swords,swords,swords,swords", "battle: the roster's 6 soldiers spawn, no villagers, no monk (%s)" % info["pic"])
        check(info["foes"] == nforce and info["hold"] and info["mapsz"] == 56, "battle: %d bandits (the prompt's force) on hold on the 56x56 map" % nforce)
        check(ev("!!(BANK.soldier_de_sassa && BANK.soldier_de_sassa.bufs.length)"), "the battle instance has the Teutonic voice bank")
        check(ev("document.getElementById('btRetreat').className") == "on" and not ev("PE_OW.isOpen()"), "a Retreat button is on screen; the walk view is closed")
        pos0 = ev("units.filter(u => u.team === 1).map(u => u.x.toFixed(2) + ',' + u.y.toFixed(2)).join('|')")
        ev(STEP, 25)
        check(ev("units.filter(u => u.team === 1).map(u => u.x.toFixed(2) + ',' + u.y.toFixed(2)).join('|')") == pos0 and ev("units.filter(u => u.team === 1 && !u.dead).length") == nforce,
              "the bandits stay where they are for 25 s while the army keeps away: no chasing")
        P.screenshot(path=str(out / "road_battle.png"))
        # the saves: autosave, hide and the pause menu's leave path must not touch Continue or a village slot
        ev("autosaveNow(); document.dispatchEvent(new Event('visibilitychange'))")
        check(ev("localStorage.getItem('pe_save_v1')") is None and ev(SAVES) == [], "battle: autosave / visibilitychange write no slot (Continue untouched, no village slot)")
        ev("(() => { try { PE_SAVE.autosave(PE_VILLAGE.slot()); } catch (e) {} })()")   # even a direct save goes to a b<id> slot, never the Continue slot
        check(ev("localStorage.getItem('pe_save_v1')") is None, "the battle's own slot is never the Continue slot")
        ev("Object.keys(localStorage).filter(k => k.indexOf('pe_save_v1:b') === 0).forEach(k => localStorage.removeItem(k))")
        ev("units.filter(u => u.team === 0 && u.type === 'archer').slice(0, 1).forEach(u => { u.hp = u.maxhp * 0.2; })")
        ev("units.filter(u => u.team === 1).forEach(u => { u.dead = true; u.hp = 0; })")
        P.wait_for_function("(document.getElementById('btEnd') || {}).className === 'on'", timeout=10000)
        check("Victory" in ev("document.querySelector('#btEnd b').textContent") and ("+%d gold" % bd["data"]["loot"]) in ev("document.querySelector('#btEnd span').textContent"), "victory card: Victory, +%d gold" % bd["data"]["loot"])
        P.screenshot(path=str(out / "road_battle_victory.png"))
        back_to_walk(P)
        check(gold(P) == 100 + bd["data"]["loot"], "victory pays the loot into the treasury (%d)" % gold(P))
        check(ev("PE_OW.econ.roster()") == {"vill": 3, "swords": 4, "archer": 2, "monk": 1}, "roster after victory = the survivors exactly, settlers and monk untouched %s" % ev("PE_OW.econ.roster()"))
        check(ext(P)["wd"] == 1, "one soldier came back wounded")
        bp = "PE_LIVINGROAD.places().find(p => p.id === '%s')" % bd["id"]
        check(ev("PE_LIVINGROAD.cleared(%s)" % bp) and prompt(P) is None, "the camp is cleared: no prompt (it is drawn as an empty camp)")
        P.screenshot(path=str(out / "road_empty_camp.png"))
        check(ev("localStorage.getItem('pe_save_v1')") is None and ev(SAVES) == [] and ev("document.getElementById('mmCont').hidden"), "Continue slot untouched, no Continue card, no leftover slot")
        after = json.loads(ev("localStorage.getItem('pe_world_v1')")); check(all(after[k] == keep[k] for k in keep), "the world position and discoveries are untouched by the battle")
        reopen(P); warp(P, bd)
        check(ev("PE_LIVINGROAD.cleared(%s)" % bp) and prompt(P) is None and ev("PE_OW.econ.roster().swords") == 4, "cleared camp and survivors persist across a reload")
        later[0] = True; ev("PE_OW.econ.tune.now = () => Date.now() + 4 * 3600 * 1000"); ev("PE_OW.econ.warp(%f, %f)" % (home["x"], home["y"])); warp(P, bd)
        check(not ev("PE_LIVINGROAD.cleared(%s)" % bp) and prompt(P) is not None, "after the long timer the camp holds a band again")

        # ---------------------------------------------------------------- battle 2: defeat, battle 3: Retreat, battle 4: leaving the page
        ev("PE_OW.econ.setRoster({ vill: 3, swords: 2, pike: 1, monk: 1 })"); away(P, bd); warp(P, bd)
        click_row(P, 0); wait_battle(P)
        ev("units.filter(u => u.team === 0).forEach(u => { u.dead = true; u.hp = 0; })")
        P.wait_for_function("(document.getElementById('btEnd') || {}).className === 'on'", timeout=10000)
        check("fell" in ev("document.querySelector('#btEnd b').textContent"), "defeat card: your soldiers fell")
        back_to_walk(P)
        check(ev("PE_OW.econ.roster()") == {"vill": 3, "monk": 1} and ext(P)["st"]["armyLost"] and ext(P)["st"]["gameOver"] is False, "defeat: the soldiers are gone, the settlers stay, never a game over %s" % ev("PE_OW.econ.roster()"))
        check(not ev("PE_LIVINGROAD.cleared(%s)" % bp) and ev("PE_OW.state().army") is not None, "the bandits stay; the army is where it was")
        away(P, bd); warp(P, bd); check(prompt(P)["rows"][0]["disabled"], "no soldiers left: Attack is disabled again")
        ev("PE_OW.econ.setRoster({ vill: 3, swords: 3, archer: 3 })"); away(P, bd); warp(P, bd); click_row(P, 0); wait_battle(P)
        ev("units.filter(u => u.team === 0 && u.type === 'swords').slice(0, 2).forEach(u => { u.dead = true; u.hp = 0; })")
        P.click("#btRetreat"); P.wait_for_timeout(1200)
        P.wait_for_function("window.PE_OW && PE_OW.isOpen() && PE_OW.state().ready && PE_OW.state().army && PE_OW.state().frames > 0", timeout=60000)
        ev("PE_OW.econ.tune.now = () => Date.now() + 4 * 3600 * 1000")
        check(ev("PE_OW.econ.roster()") == {"vill": 3, "swords": 1, "archer": 3}, "Retreat: back in the walk view, the survivors come back, losses stand %s" % ev("PE_OW.econ.roster()"))
        check(not ev("PE_LIVINGROAD.cleared(%s)" % bp) and ev("localStorage.getItem('pe_save_v1')") is None, "Retreat: the bandits stay, no save slot written")
        away(P, bd); warp(P, bd); click_row(P, 0); wait_battle(P)
        ev("units.filter(u => u.team === 0 && u.type === 'archer').slice(0, 1).forEach(u => { u.dead = true; u.hp = 0; })")
        P.reload(); P.wait_for_timeout(1500)
        check(ev("localStorage.getItem('pe_save_v1')") is None and ev(SAVES) == [], "leaving the page mid-battle writes no save slot")
        open_world(P)
        check(ev("PE_OW.econ.roster()") == {"vill": 3, "swords": 1, "archer": 2}, "leaving to the menu mid-battle is a retreat: the survivors stand %s" % ev("PE_OW.econ.roster()"))
        P.close(); br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
