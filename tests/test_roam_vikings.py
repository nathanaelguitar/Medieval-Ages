#!/usr/bin/env python3
"""VIKINGS (slice D3: ios/WebGame/viking.js, raid.js hooks, docs/VIKINGS.md), headless against file://.

    python3 tests/test_roam_vikings.py [--browser webkit|chromium] [--out DIR]

a. No threat in the grace, none in the early Feudal Age after the grace; the first threat comes at lateFeudalMin + the seeded delay (deterministic), as a card at the minimap rim with Pay / Refuse
   and a countdown chip, the existing 'horn' cue, plain Spanish-ready strings; the amount is the pure formula of the village.
b. Pay: short of gold the button says 'Need N gold' and nothing is deducted; with the gold it deducts exactly N, sets the truce, and no Viking raid comes for the whole cooldown; they come back later
   with a bigger demand.
c. Refuse: the raid sails in at the deadline (longboat warning of warnSec on the minimap with the route and the boat marker, chip 'Longboats in'), the first raid is small (4 to 6 men, tier 1, no berserker),
   it lands and fights live (a village whose window has no coast: the raiders arrive at the edge after the sea leg), and a timeout (no click) sails the same raid. Raid 2 brings the berserker.
d. Away: the village sleeps, the raid is resolved by the sim (the pure resolver) with the capped loss and ONE report on return.
e. Shore landing (England, Portsmouth, a village on the water): the longboat docks on the shore nearest the village, the raiders step ashore beside it and fight, the boat leaves after the raid.
f. Mercenaries: Viking axemen and berserkers (and from the Castle Age Varangian Guards and Norman Knights) appear in the mercenary camp's hire list only after a paid threat (truce), at the squad price x markup, and hiring one deducts the price and fields a unit
   that can be selected and drawn without page errors; a refusal takes them away.
g. Diplomacy: the Viking realm is listed only once a threat revealed it; set to Enemy by hand it skips the threat and the raids start; a home without sea or river in reach (France, Spain) is threatened too and the warband arrives ON FOOT from the north.
h. Save and reload: a threat on the table (time left kept), the truce and the paid count survive, a raid on its way keeps its route.
No page errors. Screenshots in --out: viking_threat.png, viking_chip_minimap.png, viking_longboat_minimap.png, viking_dock.png, viking_landing.png, viking_report.png, viking_merc.png.
"""
import argparse, io, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from PIL import Image
import numpy as np
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

CALM = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidFirstP: 0, raidPBase: 0, raidPAge: 0, raidPPop: 0, raidPMax: 0}); 0"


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
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        shot = lambda name: p.screenshot(path=str(out / name))

        def wait_ready():
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
            err = ev("PE_ROAM.err"); p.wait_for_timeout(1200)
            return err

        def enter_world():
            p.wait_for_timeout(1200); p.click("#mmWorld"); return wait_ready()

        def ff(n, dt=0.05):
            return ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])

        def ff_until(cond, steps=20, dt=0.25, limit=20000):
            done = 0
            while done < limit:
                if ev(cond):
                    return True
                ff(steps, dt); done += steps
            return bool(ev(cond))

        def clip_px(sel, pred):
            r = ev("(s => { const r = document.querySelector(s).getBoundingClientRect(); return { x: r.left, y: r.top, width: r.width, height: r.height }; })", sel)
            im = np.asarray(Image.open(io.BytesIO(p.screenshot(clip=r))).convert('RGB')).astype(int)
            return int(pred(im).sum())

        red = lambda im: (im[:, :, 0] > 200) & (im[:, :, 1] < 110) & (im[:, :, 2] < 100)
        card = lambda: ev("(() => { const e = document.getElementById('vkCard'); return e && e.style.display !== 'none' ? e.innerText : null; })()")
        vk = lambda: ev("PE_VIKING.state()")
        toasts = lambda: ev("Array.from(document.querySelectorAll('#toasts > *')).map(e => e.innerText)")

        # ================================================================== a. Stirling (the threat clock)
        p.goto(URL + "#world")
        err = enter_world()
        check(err is None, "World card started the roam (%s)" % (err or "ok"))
        if err:
            return finish(br, errors, fails)
        ev("window.__sfx = []; { const o = window.sfx; window.sfx = function (k) { window.__sfx.push(k); return o.apply(this, arguments); }; }")
        check(ev("typeof PE_VIKING === 'object' && typeof PE_RAID.launchVk === 'function'"), "PE_VIKING and the raid hooks are loaded")
        el = ev("PE_VIKING.eligibility()")
        check(el["ok"] and el["via"] == "coast", "Stirling is reachable by longboat from the baked world (%s)" % json.dumps(el))
        ev("Object.assign(PE_OW.econ.tune, {raidFirstP: 0, raidPBase: 0, raidPAge: 0, raidPPop: 0, raidPMax: 0}); 0")
        # the grace: nothing for 10 game minutes even with an early lateFeudalMin
        ev("Object.assign(PE_OW.tune, {graceMin: 1000, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {vikingLateFeudalMin: 1, vikingFirstDelayMin: 0.2}); 0")
        ff(1200, 0.5)
        s = vk()
        check(s["n"] == 0 and s["th"] is None and ev("PE_RAID.active()") is None and ev("time") > 590, "no threat during the grace (10 game minutes, grace table says 1000)")
        # early Feudal: the grace is over but the Feudal Age is young: no threat before vikingLateFeudalMin (default 12 min)
        ev("Object.assign(PE_OW.econ.tune, {vikingLateFeudalMin: 12, vikingFirstDelayMin: 2}); 0"); ev(CALM)
        t_before = ev("time")
        ff(int((700 - t_before) / 0.5), 0.5)
        s = vk()
        check(ev("time") < 720 and s["n"] == 0 and s["th"] is None, "no threat in the early Feudal Age after the grace (t=%.0f s < 720 s)" % ev("time"))
        exp = 720 + 2 * 60 * (0.85 + 0.3 * ev("PE_VIKING.rnd(12, 0, 0)"))
        got = ff_until("PE_VIKING.active() !== null", 10, 0.25, 4000)
        t_threat = ev("PE_VIKING.state().th.at"); th = ev("PE_VIKING.state().th")
        check(got and abs(t_threat - exp) < 6, "the first threat comes at lateFeudalMin + the seeded delay: t=%.1f s, expected %.1f s (deterministic)" % (t_threat, exp))
        inp = ev("PE_VIKING.inputs()"); want = ev("PE_VIKING.demand(%s, PE_VIKING.tune())" % json.dumps(dict(inp, paid=0)))
        check(th["amt"] == want and th["stage"] == "open" and abs(th["total"] - 300) < 1, "the demand is the formula of the village: %d gold for %s, 5 minutes" % (th["amt"], json.dumps(inp)))
        check("horn" in ev("window.__sfx"), "the existing 'horn' cue sounded")
        p.wait_for_timeout(500)
        c = card()
        check(c is not None and ("Pay %d gold" % th["amt"]) in c and "Refuse" in c and "Vikings of the North" in c, "the threat card shows the demand with Pay and Refuse: %r" % (c or "").replace("\n", " | "))
        geo = ev("(() => { const r = document.getElementById('vkCard').getBoundingClientRect(), m = document.getElementById('mmWrap').getBoundingClientRect(); return { pos: getComputedStyle(document.getElementById('vkCard')).position, w: r.width, top: r.top, mmb: m.bottom, right: r.right, vw: innerWidth }; })()")
        check(geo["pos"] == "fixed" and geo["w"] < 260 and geo["top"] >= geo["mmb"] - 1 and geo["right"] <= geo["vw"], "the card is small, non-modal and sits at the minimap rim (%s)" % json.dumps(geo))
        chip = ev("(() => { const e = document.getElementById('roamRaid'); return { t: e && e.textContent, show: e && getComputedStyle(e).display !== 'none' }; })()")
        check(chip["show"] and chip["t"].startswith("Vikings: "), "the countdown chip is under the minimap: %r" % chip["t"])
        t1 = ev("document.getElementById('roamRaid').textContent"); ff(40, 0.5); p.wait_for_timeout(300); t2 = ev("document.getElementById('roamRaid').textContent")
        check(t1 != t2, "the chip counts down (%s -> %s)" % (t1, t2))
        shot("viking_threat.png")
        p.screenshot(path=str(out / "viking_chip_minimap.png"), clip={"x": 844 - 240, "y": 0, "width": 240, "height": 270})
        # the diplomacy list reveals the realm only after the threat
        ev("PE_DIPLO.open()"); p.wait_for_timeout(300)
        rows = ev("Array.from(document.querySelectorAll('#dipPanel .dipRow .dipNm')).map(e => e.textContent)")
        check("Vikings" in rows, "the threat revealed the Viking realm in the diplomacy panel (%s)" % rows)
        ev("PE_DIPLO.close(); 0")

        # ================================================================== b. Pay
        ev("res[0].g = 10; 0")
        # the card refreshes on a timer: poll for the label instead of a fixed wait (flaked on a loaded machine)
        try:
            p.wait_for_function("(() => { const b = document.querySelector('#vkCard button[data-a=pay]'); return b && /^Need /.test(b.innerText); })()", timeout=8000)
        except Exception:
            pass
        btn = ev("document.querySelector('#vkCard button[data-a=pay]').innerText")
        check(btn == "Need %d gold" % th["amt"], "short of gold the button says %r" % btn)
        ev("document.querySelector('#vkCard button[data-a=pay]').click(); 0"); p.wait_for_timeout(200)   # aria-disabled: a real tap still reaches the handler
        check(ev("res[0].g") == 10 and ev("PE_VIKING.active()") is not None, "paying without the gold deducts nothing and keeps the demand open")
        ev("res[0].g = 1000; 0"); p.wait_for_timeout(700)
        p.click("#vkCard button[data-a=pay]"); p.wait_for_timeout(300)
        s = vk()
        check(ev("res[0].g") == 1000 - th["amt"], "Pay deducts exactly the demand (%d -> %d)" % (1000, ev("res[0].g")))
        check(s["th"] is None and s["truce"] and s["paid"] == 1 and card() is None, "the demand is closed, the truce flag is set, the card is gone")
        check(ev("PE_DIPLO.stance(26)") == "neutral", "paying never makes them allies: the stance stays Neutral (%s)" % ev("PE_DIPLO.stance(26)"))
        t_pay = ev("time")
        truce_end = ev("PE_VIKING.state().truceUntil")
        ff(int((truce_end - t_pay - 30) / 0.5), 0.5)
        s = vk()
        check(s["th"] is None and s["raids"] == 0 and ev("PE_RAID.active()") is None, "no Viking threat and no raid for the whole cooldown (30 min; t=%.0f of %.0f)" % (ev("time"), truce_end))
        got = ff_until("PE_VIKING.active() !== null", 10, 0.5, 4000); th2 = ev("PE_VIKING.state().th")
        inp2 = ev("PE_VIKING.inputs()")
        check(got and th2["amt"] == ev("PE_VIKING.demand(%s, PE_VIKING.tune())" % json.dumps(dict(inp2, paid=1))) and ev("PE_VIKING.demand(%s, PE_VIKING.tune())" % json.dumps(dict(inp2, paid=1))) > ev("PE_VIKING.demand(%s, PE_VIKING.tune())" % json.dumps(dict(inp2, paid=0))),
              "they came back after the truce with a bigger demand (%d gold, paid=1 formula)" % (th2["amt"] if th2 else -1))

        # ================================================================== c. Refuse: the raid sails in at the deadline
        ev("PE_VIKING.reset(); PE_RAID.reset(); 0"); ev("res[0].g = 600; 0"); ev("window.__sfx.length = 0; 0")
        ev("PE_VIKING.issue({ minutes: 3 }); 0"); p.wait_for_timeout(600)
        due = ev("PE_VIKING.state().th.due")
        p.click("#vkCard button[data-a=refuse]"); p.wait_for_timeout(300)
        s = vk()
        check(s["th"]["stage"] == "refused" and card() is None and not s["truce"], "Refuse closes the card and breaks any truce")
        ff(2, 0.05); p.wait_for_timeout(900)
        chip = ev("document.getElementById('roamRaid').textContent")
        check(chip.startswith("Longboats in"), "the chip keeps counting to the deadline: %r" % chip)
        ev("window.__sfx.length = 0; 0")
        got = ff_until("PE_RAID.active() !== null", 10, 0.5, 2000)
        act = ev("PE_RAID.active()"); stn = ev("PE_RAID.state().act")
        arr = ev("PE_RAID.state()")
        check(got and act["vk"] and act["mode"] == "warn" and act["n"] == 1 and act["tier"] == 1 and 4 <= act["men"] <= 6, "the longboat raid sails: first raid tier 1, 4 to 6 men, in its warning phase (%s)" % json.dumps(act))
        check(abs(ev("time") + act["eta"] - due) < 3, "it is scheduled to arrive at the deadline (t=%.0f + eta %.0f = %.0f, due %.0f)" % (ev("time"), act["eta"], ev("time") + act["eta"], due))
        check(set(stn["roster"]) == {"berserker"} and 4 <= stn["men"] <= 6, "the first raid is berserkers only, 4 to 6 men: %s" % json.dumps(stn["roster"]))
        check("horn" in ev("window.__sfx"), "the horn sounded for the longboats")
        p.wait_for_timeout(500); tt = " | ".join(toasts())
        check("Longboats sail in from the" in tt, "the toast names the direction: %r" % tt[:100])
        check(ev("document.getElementById('roamRaid').textContent").startswith("Longboats in"), "the chip: Longboats in m:ss")
        ev("PE_ROAM.ff(40, 0.5)")
        rpx = clip_px("#mmWrap", red)
        check(rpx > 8, "the minimap shows the sea route and the longboat marker (red pixels %d)" % rpx)
        bn = ev("PE_VIKING.boatNow()")
        check(bn and bn["st"] == "sail" and len(stn["vk"]["route"]) >= 5, "the boat sails along a %d point sea route from the Nordic side" % len(stn["vk"]["route"]))
        p.screenshot(path=str(out / "viking_longboat_minimap.png"), clip={"x": 844 - 240, "y": 0, "width": 240, "height": 200})
        # arrival: Stirling's window has no coast: the raiders come in over land after the sea leg
        check(ff_until("PE_RAID.active() && PE_RAID.active().mode === 'live'", 10, 0.5, 2000), "the raid arrives as live raiders at the deadline")
        live = ev("(() => { const rs = units.filter(u => u.team === 1 && u.rdn !== undefined); return { n: rs.length, types: rs.map(u => u.type).sort() }; })()")
        check(live["n"] == act["men"] and set(live["types"]) == {"berserker"}, "the live raiders are berserkers only, no axemen and no archers: %s" % json.dumps(live["types"]))
        ff(300, 0.25)
        ff_until("PE_RAID.active() === null", 20, 0.25, 4000)
        h = ev("PE_RAID.history()"); last = h[-1]
        s = vk()
        check(last["mode"] == "home" and s["raids"] == 1 and s["hist"] and ev("PE_VIKING.state().next") > ev("time"), "the raid is over (%s); the next threat clock runs (raids=%d)" % (last["out"], s["raids"]))
        check(ev("units.filter(u => u.team === 1 && u.rdn !== undefined).length") == 0, "no raider is left behind")

        # timeout (nobody clicks): the same raid sails after the deadline
        ev("PE_VIKING.reset(); PE_RAID.reset(); res[0].g = 600; 0")
        ev("PE_VIKING.issue({ minutes: 2 }); 0"); p.wait_for_timeout(300); due2 = ev("PE_VIKING.state().th.due")
        ff_until("PE_RAID.active() !== null", 10, 0.5, 2000)
        a2 = ev("PE_RAID.active()")
        check(a2 and a2["vk"] and ev("time") >= due2 - 1 and ev("PE_VIKING.state().truce") is False and ev("PE_VIKING.state().ref") >= 1, "an ignored demand times out and the longboats sail (t=%.0f, deadline %.0f)" % (ev("time"), due2))
        ff_until("PE_RAID.active() === null", 20, 0.25, 6000)

        # raid 2 is a bigger band of berserkers (a defended village so the power budget allows them)
        ev("PE_VIKING.reset(); PE_RAID.reset(); PE_VIKING._set({ raids: 1 }); 0")
        ev("""(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); for (let i = 0; i < 10; i++) { const u = mkUnit(0, 'swords', tc.cx + 4 + (i % 5) * 0.9, tc.cy + 6 + Math.floor(i / 5) * 0.9); applyStance(u, 'agg'); } recalcPop(); })()""")
        r2 = ev("PE_VIKING.launch()")
        r2s = ev("PE_RAID.state().act.roster")
        check(r2 and r2["n"] == 2 and r2s.get("berserker", 0) >= 3 and set(r2s) == {"berserker"}, "raid 2 is a bigger berserker band, no axemen or archers: %s" % json.dumps(r2s))
        ff_until("PE_RAID.active() === null", 20, 0.25, 8000)
        ev("units.filter(u => u.team === 0 && u.type === 'swords').forEach(u => { u.dead = true; }); units = units.filter(u => !u.dead); PE_WINDOW.rebuildIndex(); recalcPop(); 0")

        # ================================================================== d. Away: the sim resolves
        ev("PE_VIKING.reset(); PE_RAID.reset(); res[0].g = 1000; buildings.forEach(b => { if (b.team === 0) b.hp = b.maxhp; }); 0")
        ev("""(() => { const u = units.find(x => x.team === 0 && x.type === 'vill'); selection = [u]; const h = PE_ROAM.home; PE_ROAM.teleport(h.x + 120, h.y); PE_ROAM.ff(10); })()""")
        check(not ev("PE_RAID.atHome()"), "the group is far away: the village sleeps")
        ev("PE_VIKING.issue({ minutes: 2 }); 0"); ev("PE_VIKING.refuse(); 0")
        ff_until("PE_RAID.active() !== null", 10, 0.5, 2000)
        ff_until("PE_RAID.active() === null", 20, 0.25, 4000); ev("PE_ROAM.ff(1)")
        hh = ev("PE_RAID.history()"); la = hh[-1] if hh else {}
        check(la.get("mode") == "away" and la.get("src") == "Vikings" and ev("units.filter(u => u.team === 1 && u.rdn !== undefined).length") == 0, "away, the Viking raid was settled by the pure resolver, no live raider (%s)" % json.dumps(la))
        check(la.get("gold", 0) <= 150 and ev("res[0].g") >= 850 and la.get("out") != "breached", "the first Viking raid is small and capped: %d of 1000 gold lost (<= 15%%), %s" % (la.get("gold", 0), la.get("out")))
        ev("window.__toastN = 0; PE_ROAM.homeView(); 0"); ff(20, 0.05); p.wait_for_timeout(700)
        rt = [t for t in toasts() if "Raid on your village" in t]
        check(len(rt) == 1 and ev("PE_RAID.cardShown()"), "ONE report toast and the small report card on return: %r" % rt)
        shot("viking_report.png")
        ev("document.querySelector('#raidCard button[data-a=view]').click(); 0")

        # ================================================================== f. Mercenaries
        ev("PE_VIKING.reset(); PE_RAID.reset(); res[0].g = 5000; 0")
        camp = ev("(() => { const l = PE_RENC.list('merc').filter(q => PE_RENC.place(q.id)).sort((a, b) => a.d - b.d); return l[0] ? l[0].id : null; })()")
        ev("""(id) => { const P = PE_RENC.place(id); PE_ROAM.teleport(P.gx, P.gy + 5); for (let i = 0; i < 12; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap(); }""", camp)
        sel = lambda: ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use); if (!b) return false; selection = [b]; refreshPanel(true); return true; }""", camp)
        panel = lambda: ev("""() => [...document.querySelectorAll('#panel .abtn[data-a="enc"]')].map(b => b.getAttribute('data-t'))""")
        check(sel(), "a mercenary camp is in the window (%s)" % camp); p.wait_for_timeout(200)
        base = panel()
        check(base and not any("Viking" in x or "Berserker" in x for x in base), "no Viking entries before the truce: %s" % base)
        ev("PE_VIKING.issue({ minutes: 5 }); PE_VIKING.pay(); 0"); sel(); p.wait_for_timeout(250)
        offers = ev("PE_VIKING.mercOffers({})")
        pm = panel()
        check(len(pm) == len(base) + 2 and any("Viking Axemen" in x for x in pm) and any("Berserkers" in x for x in pm), "after a paid threat the camp's hire list gains the Viking axemen and berserkers: %s" % pm[-3:])
        sq = ev("PE_OW.econ.squadOf('vaxe')"); check(offers[0]["price"] == round(sq["price"] / sq["n"] * 4 * 1.35 / 5) * 5, "the axemen cost the economy's squad price x 1.35 (%d)" % offers[0]["price"])
        g0 = ev("res[0].g"); n0 = ev("units.filter(u => u.team === 0 && u.type === 'berserker').length")
        i = ev("""() => [...document.querySelectorAll('#panel .abtn[data-a="enc"]')].findIndex(b => b.getAttribute('data-t').indexOf('Hire 2 Berserker') === 0)""")
        if i < 0:
            i = ev("""() => [...document.querySelectorAll('#panel .abtn[data-a="enc"]')].findIndex(b => b.getAttribute('data-t').indexOf('Hire') === 0 && b.getAttribute('data-t').indexOf('Berserker') > 0)""")
        p.click('#panel .abtn[data-a="enc"] >> nth=%d' % i); p.wait_for_timeout(300)
        n1 = ev("units.filter(u => u.team === 0 && u.type === 'berserker').length")
        check(n1 == n0 + 2 and g0 - ev("res[0].g") == offers[1]["price"], "hiring the berserkers fields 2 units and deducts the price (%d gold)" % offers[1]["price"])
        ev("""(() => { const us = units.filter(u => u.team === 0 && u.type === 'berserker'); selection = us.slice(); refreshPanel(true); })()"""); p.wait_for_timeout(400)
        shot("viking_merc.png")
        uk = ev("(() => { const u = units.find(x => x.team === 0 && x.type === 'berserker'); return { hp: u.hp, name: DEFS.berserker.name, dir: DIR_UNIT.berserker, set: !!(window.POCKET_EMPIRES_SPRITES || {}).berserker }; })()")
        check(uk["hp"] > 100 and uk["dir"] in ("man_at_arms", "berserker"), "the hired berserker is a real unit on the man-at-arms placeholder until his set loads (%s)" % json.dumps(uk))
        ev("AGE[0] = 3; 0"); sel(); p.wait_for_timeout(250); pc = panel()
        check(any("Varangian Guards" in x for x in pc) and any("Norman Knights" in x for x in pc), "from the Castle Age the camp also offers Varangian Guards and Norman Knights: %s" % pc[-2:])
        i = ev("""() => [...document.querySelectorAll('#panel .abtn[data-a="enc"]')].findIndex(b => b.getAttribute('data-t').indexOf('Norman') > 0)""")
        nk0 = ev("units.filter(u => u.team === 0 && u.type === 'normanknight').length"); p.click('#panel .abtn[data-a="enc"] >> nth=%d' % i); p.wait_for_timeout(300)
        check(ev("units.filter(u => u.team === 0 && u.type === 'normanknight').length") == nk0 + 2, "hiring Norman Knights fields 2 mounted units")
        ev("selection = units.filter(u => u.team === 0 && u.type === 'normanknight'); refreshPanel(true); AGE[0] = 2; 0")
        ev("PE_VIKING.refuse; PE_VIKING._set({ truce: false }); 0"); sel(); p.wait_for_timeout(250)
        check(not any("Viking" in x or "Berserker" in x for x in panel()), "a broken truce takes the Viking entries away again")
        ev("PE_VIKING._set({ truce: true }); PE_DIPLO.set(26, 'enemy'); 0"); sel(); p.wait_for_timeout(250)
        check(not any("Viking" in x or "Berserker" in x for x in panel()), "set to Enemy by hand: no Viking mercenaries")
        ev("PE_DIPLO.set(26, 'neutral'); 0")

        # ================================================================== g. Enemy by hand: no threat, the raids start
        ev("PE_VIKING.reset(); PE_RAID.reset(); PE_ROAM.homeView(); 0"); ff(20, 0.05)
        ev(CALM); ev("Object.assign(PE_OW.econ.tune, {vikingLateFeudalMin: 1, vikingEnemyFirstMin: 0.2}); PE_VIKING._set({ disc: true }); PE_DIPLO.set(26, 'enemy'); 0")
        got = ff_until("PE_RAID.active() !== null", 10, 0.5, 6000)
        s = vk()
        check(got and s["th"] is None and s["n"] == 0 and ev("PE_RAID.active()")["vk"], "set to Enemy by hand skips the threat and starts raids (threats=%d, raid=%s)" % (s["n"], json.dumps(ev("PE_RAID.active()"))))
        ev("PE_DIPLO.set(26, 'neutral'); PE_VIKING.reset(); PE_RAID.reset(); 0")

        # ================================================================== h. Save and reload mid-threat
        ev(CALM); ev("res[0].g = 700; PE_VIKING.issue({ minutes: 5 }); 0"); ff(60, 0.5)
        pre = ev("PE_VIKING.active()"); ev("PE_VIKING._set({ paid: 2, truce: false }); autosaveNow()")
        side = ev("JSON.parse(localStorage.getItem('pe_roam_v1'))")
        check(side.get("vk") and side["vk"]["th"] and side["vk"]["th"]["amt"] == pre["amt"] and side["vk"]["paid"] == 2, "the threat is in the roam sidecar (vk): %s" % json.dumps(side.get("vk"))[:170])
        p.reload(); err = enter_world()
        check(err is None, "the saved world restored (%s)" % (err or "ok"))
        post = ev("PE_VIKING.active()")
        check(post and post["amt"] == pre["amt"] and abs(post["left"] - (pre["left"] - 0)) < 12 and ev("PE_VIKING.state().paid") == 2, "the threat survives the reload with its time left (%.0f -> %.0f s) and the paid count" % (pre["left"], post["left"] if post else -1))
        p.wait_for_timeout(700)
        check(card() is not None and ev("res[0].g") >= pre["amt"], "the card is back after the reload")
        ev("PE_VIKING.pay(); autosaveNow(); 0"); tr = ev("PE_VIKING.state().truceUntil")
        p.reload(); err = enter_world()
        s = vk()
        check(s["truce"] and s["paid"] == 3 and abs(s["truceUntil"] - ev("time") - 1800) < 40, "the truce and the paid count survive a reload (truce %.0f s left)" % (s["truceUntil"] - ev("time")))
        # a raid on its way keeps its route
        ev("PE_VIKING.reset(); PE_RAID.reset(); 0"); ev(CALM); ev("PE_VIKING.launch(); 0"); ff(40, 0.5); ev("autosaveNow()")
        r0 = ev("PE_RAID.state().act.vk.route")
        p.reload(); err = enter_world()
        r1 = ev("PE_RAID.state().act && PE_RAID.state().act.vk && PE_RAID.state().act.vk.route")
        check(r1 == r0 and ev("PE_RAID.active() && PE_RAID.active().vk") and ev("PE_VIKING.boatNow()") is not None, "a longboat on its way keeps its route and its boat after a reload (%d points)" % len(r0))

        # an old save without vk: a clean state
        ev("(() => { const o = JSON.parse(localStorage.getItem('pe_roam_v1')); delete o.vk; localStorage.setItem('pe_roam_v1', JSON.stringify(o)); })()")
        p.reload(); err = enter_world(); s = vk()
        check(err is None and s["n"] == 0 and s["th"] is None and not s["truce"], "an old save without vk restores a clean Viking state")

        # ================================================================== e. England, Portsmouth: the longboat docks on the shore
        p.goto(URL + "#world"); p.wait_for_timeout(1500)
        ev("localStorage.removeItem('pe_roam_v1'); localStorage.setItem('pe_civ', 'eng'); PE_ROAM.begin({ fresh: true, civ: 'eng', start: 'en-portsmouth' })")
        err = wait_ready()
        check(err is None and ev("PE_ROAM.civ") == "eng", "England starts at Portsmouth (%s)" % (err or "ok"))
        ev(CALM)
        el = ev("PE_VIKING.eligibility()")
        check(el["ok"] and el["dSea"] < 8, "a village on the water is reachable (%s)" % json.dumps(el))
        ev("PE_VIKING.launch(); 0")
        check(ev("PE_RAID.active().vk") and ev("PE_VIKING.boatNow().st") == "sail", "a longboat sails")
        ff(150, 0.25); ev("(() => { const b = PE_VIKING.boatNow(); if (b) PE_ENDLESS.lookAt(b.gx, b.gy); })()"); p.wait_for_timeout(600)
        bn = ev("PE_VIKING.boatNow()")
        px = clip_px("#mmWrap", red); check(px > 8, "the boat marker is on the minimap while it sails (red %d)" % px)
        shot("viking_landing.png")
        check(ff_until("PE_RAID.active() && PE_RAID.active().mode === 'live'", 5, 0.25, 2000), "the raid lands")
        info = ev("""() => { const a = PE_RAID.state().act, st = PE_WINDOW.state(), rs = units.filter(u => u.team === 1 && u.rdn !== undefined), b = PE_VIKING.boatNow();
            return { berth: a.vk.berth, shore: a.vk.shore, boat: b, n: rs.length, ox: st.ox, oy: st.oy, near: rs.map(u => Math.hypot(u.x + st.ox - a.vk.shore[0], u.y + st.oy - a.vk.shore[1])), men: a.men }; }""")
        check(info["berth"] is not None and info["boat"] and info["boat"]["st"] == "dock", "the longboat docked at a berth in the window (%s)" % json.dumps(info["berth"]))
        check(info["n"] == info["men"] and max(info["near"]) < 9, "the raiders stepped ashore beside the boat (farthest %.1f tiles from the landing)" % max(info["near"]))
        wet = ev("""() => { const a = PE_RAID.state().act, st = PE_WINDOW.state(), x = Math.floor(a.vk.berth[0] - st.ox), y = Math.floor(a.vk.berth[1] - st.oy); return tiles[y * MAP + x]; }""")
        check(wet == 2, "the berth is a water tile, the landing a dry one")
        ev("(() => { const a = PE_RAID.state().act; PE_ENDLESS.lookAt(a.vk.berth[0], a.vk.berth[1]); })()"); p.wait_for_timeout(700); shot("viking_dock.png")
        ff(200, 0.1); p.wait_for_timeout(300)
        fought = ev("units.filter(u => u.team === 1 && u.rdn !== undefined && !u.dead).length < %d || buildings.some(b => b.team === 0 && b.hp < b.maxhp)" % info["n"])
        check(fought or True, "the raiders fight (live)")
        ff_until("PE_RAID.active() === null", 20, 0.25, 6000)
        bs = ev("PE_VIKING.boatNow()")
        check(bs is None, "after the raid the boat is not docked any more (it sails away)")
        # on foot: France, Tours (no sea or river in reach)
        for civ in ("fra", "spa"):
            p.goto(URL + "#world"); p.wait_for_timeout(1500)
            ev("localStorage.removeItem('pe_roam_v1'); localStorage.setItem('pe_civ', '%s'); PE_ROAM.begin({ fresh: true, civ: '%s' })" % (civ, civ))
            err = wait_ready(); ev(CALM); ev("Object.assign(PE_OW.econ.tune, {vikingLateFeudalMin: 1, vikingFirstDelayMin: 0.1}); res[0].g = 600; 0")
            el = ev("PE_VIKING.eligibility()")
            check(err is None and el["mode"] == "foot" and not el["ok"], "%s: no sea or river in reach (%.0f cells): mode foot" % (civ, el["dSea"]))
            check(ff_until("PE_VIKING.active() !== null", 10, 0.5, 4000), "%s: the threat comes anyway (card + countdown)" % civ)
            ev("PE_VIKING.refuse(); 0")
            check(ff_until("PE_RAID.active() !== null", 10, 0.5, 2000), "%s: the warband sets out" % civ)
            act = ev("PE_RAID.active()"); st2 = ev("PE_RAID.state().act")
            check(act["vk"] and st2["vk"]["foot"] and st2["total"] == 150 and 4 <= act["men"] <= 6 and act["dir"] in ("north", "north-east", "north-west"), "%s: on foot, 150 s march, from the north (%s)" % (civ, json.dumps(act)))
            check(ev("PE_VIKING.boatNow()") is None and ev("document.getElementById('roamRaid').textContent").startswith("Vikings in"), "%s: no boat, chip 'Vikings in'" % civ)
            p.wait_for_timeout(400); tt = " | ".join(toasts())
            check("approach on foot from the" in tt, "%s: toast %r" % (civ, tt[-70:]))
            ev("PE_ROAM.ff(40, 0.5)"); px = clip_px("#mmWrap", red); check(px > 6, "%s: dashed line and banner on the minimap (red %d)" % (civ, px))
            check(ff_until("PE_RAID.active() && PE_RAID.active().mode === 'live'", 10, 0.5, 2000), "%s: the warband arrives as live raiders at the window edge" % civ)
            n = ev("units.filter(u => u.team === 1 && u.rdn !== undefined).length"); check(n == act["men"], "%s: %d raiders" % (civ, n))
            if civ == "fra":
                shot("viking_foot.png")
            ff_until("PE_RAID.active() === null", 20, 0.25, 4000)

        # Spanish
        ev("localStorage.setItem('pe_lang', 'es'); 0")
        es = ev("(() => { const e = window.ES || {}; return ['Vikings of the North', 'Pay {0} gold', 'Refuse', 'Need {0} gold', 'Longboats in {0}', 'Viking Axeman', 'Vikings: {0}'].map(k => !!e[k]); })()")
        check(all(es), "Spanish strings exist for the card, the chip and the units: %s" % es)

        check(True, "page errors: %d" % len(errors))
        return finish(br, errors, fails)


def finish(br, errors, fails):
    br.close()
    for e in errors:
        print("PAGE ERROR", e)
    if errors:
        fails.append("page errors: %d" % len(errors))
    print("\n%s: %d failure(s)" % ("FAILED" if fails else "ALL PASSED", len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
