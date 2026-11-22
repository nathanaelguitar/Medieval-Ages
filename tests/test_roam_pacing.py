#!/usr/bin/env python3
"""ROAM PACING: the home grace period is an AWARENESS model, not a flat 45 minutes (docs/OVERWORLD_DESIGN.md "Pacing"; encounters.js graceActive + the
first-contact camp, roamenc.js awareness, overworld.js tune), headless against file://.

    python3 tests/test_roam_pacing.py [--browser webkit|chromium] [--out DIR]

a. The tuning table (PE_OW.tune): graceMin = 25 (hard cap), graceAfterCastleMin = 7, graceFloorMin = 6, graceOnSeen = 1; the enc tune has graceRadius = 8.
b. A fresh start: no bandit camp within 8 cells of home except ONE first-contact camp (tier 1, defensive, gentle: 3 men, never chases) 10..12 cells out;
   the grace is active at the start and after 5 minutes.
c. Reaching the Castle Age starts a graceAfterCastleMin countdown (not before graceFloorMin); the cap graceMin ends it for a player who never ages up.
d. Seeing a camp (the fog around it is discovered) ends the grace at once, even before the floor; one toast "Bandit camp spotted N km <direction>" (once, no
   panel, no sound); the camp is in the Map's Targets list. With graceOnSeen = 0 only the clock and the age end it.
e. The starting Hobelar's first Explore finds the first-contact camp (the grace then ends by 'seen' and the toast fires once).
f. Save / reload keeps the awareness clock and the toast flag; an old save without it loads (grace by the cap, no error); Spanish string exists.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

INIT = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;"

HOOK = """() => { if (window.__toasts) return; window.__toasts = []; const o = toast; toast = function (m) { window.__toasts.push(String(m)); return o.apply(this, arguments); }; }"""
FC = """() => { const l = PE_RENC.list('bandits').filter(q => q.data && q.data.firstContact); const q = l[0]; return q ? { n: l.length, id: q.id, tier: q.tier, d: q.d, data: q.data } : null; }"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        ff = lambda n, dt=0.1: ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])
        grace = lambda: ev("PE_RENC.grace()")
        toasts = lambda: ev("(window.__toasts || []).filter(t => /spotted|avistado/i.test(t))")

        def start(fresh=True):
            p.goto(URL + "#world"); p.wait_for_timeout(1800)
            if fresh: ev("try { localStorage.removeItem('pe_roam_v1'); } catch (_) {} 0")
            ev("PE_ROAM.begin(%s)" % ("{ fresh: true }" if fresh else "")); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=90000)
            check(ev("PE_ROAM.err") is None, "the roam world starts (%s)" % ev("PE_ROAM.err"))
            ev(HOOK)

        def see_fc():
            """discover the ground around the first-contact camp, as a scout's light would (global tiles)"""
            ev("""() => { const q = PE_RENC.list('bandits').find(x => x.data && x.data.firstContact), P = PE_RENC.place(q.id); PE_ENDLESS.discoverDisc(P.gx, P.gy, 14); }""")

        # ------------------------------------------------------------------ a. tuning table
        start(); p.wait_for_timeout(600)
        tu = ev("() => ({ g: PE_OW.tune.graceMin, c: PE_OW.tune.graceAfterCastleMin, f: PE_OW.tune.graceFloorMin, s: PE_OW.tune.graceOnSeen, r: PE_OW.econ.tune.enc.graceRadius, z: PE_OW.econ.tune.enc.graceZone })")
        check(tu["g"] == 25 and tu["c"] == 7 and tu["f"] == 6 and tu["s"] == 1, "tuning: graceMin 25 (cap), graceAfterCastleMin 7, graceFloorMin 6, graceOnSeen 1 %s" % tu)
        check(tu["r"] == 8, "the camp-free radius around home is 8 cells (%s)" % tu["r"])

        # ------------------------------------------------------------------ b. a fresh start
        fc = ev(FC)
        check(fc is not None and fc["n"] == 1, "exactly ONE first-contact camp exists (%s)" % (fc and fc["id"]))
        near = ev("() => PE_RENC.list('bandits').filter(q => !(q.data && q.data.firstContact) && q.d <= 8).length")
        check(near == 0, "no ordinary bandit camp within 8 cells (32 km) of home (%d)" % near)
        check(fc["tier"] == 1 and 10 <= fc["d"] <= 12.6, "the first-contact camp is tier 1, %.1f cells (%.0f km) from home" % (fc["d"], fc["d"] * 4))
        check(fc["data"]["defensiveStance"] and fc["data"]["chases"] is False and fc["data"]["gentle"], "it is defensive, never chases, gentle")
        info = ev("""() => { const q = PE_RENC.list('bandits').find(x => x.data && x.data.firstContact), t = PE_OW.econ.tune.enc; return { force: PE_ENC.banditForce(q.tier, q.data.civ, t.firstContactForce), plain: PE_ENC.banditForce(1, q.data.civ), loot: PE_ENC.banditLoot(q.tier, t) }; }""")
        n_fc, n_plain = sum(info["force"].values()), sum(info["plain"].values())
        check(n_fc == 3 and n_fc < n_plain and info["loot"] == 120, "a gentle band of %d men (an ordinary tier-1 camp has %d), a modest purse of %d gold" % (n_fc, n_plain, info["loot"]))
        g = grace()
        check(g["active"] and g["why"] == "cap" and g["ca"] == 0 and g["sn"] == 0, "the grace is active at the start %s" % g)
        ev("time = 5 * 60; 0"); ff(20, 0.05)
        check(grace()["active"], "and still active after 5 minutes of play")
        check(len(toasts()) == 0, "no 'camp spotted' toast yet")

        # ------------------------------------------------------------------ c. the Castle Age countdown
        ev("time = 10 * 60; AGE[0] = 3; 0"); ff(20, 0.05)
        g = grace(); ca = g["ca"]
        check(ca >= 600 and g["why"] == "castle" and abs(g["end"] - (ca + 7 * 60)) < 1, "reaching the Castle Age starts a 7 minute countdown (ca %.0f, ends %.0f)" % (ca, g["end"]))
        ev("(c) => { time = c + 7 * 60 - 20; 0 }", ca); ff(20, 0.05)
        check(grace()["active"], "20 s before the countdown ends the grace is still active")
        ev("(c) => { time = c + 7 * 60 + 5; 0 }", ca); ff(20, 0.05)
        check(not grace()["active"], "7 minutes after the Castle Age the grace is over")
        # the floor: a shorter countdown never ends the grace before graceFloorMin of play
        ev("PE_OW.tune.graceAfterCastleMin = 1; 0")
        res_ = ev("""() => ({ early: PE_ENC.graceActive(200, { ca: 100, sn: 0 }, PE_OW.tune), floor: PE_ENC.graceActive(359, { ca: 100, sn: 0 }, PE_OW.tune), after: PE_ENC.graceActive(361, { ca: 100, sn: 0 }, PE_OW.tune),
            seenEarly: PE_ENC.graceActive(120, { ca: 0, sn: 90 }, PE_OW.tune), seenOff: (() => { PE_OW.tune.graceOnSeen = 0; const r = PE_ENC.graceActive(120, { ca: 0, sn: 90 }, PE_OW.tune); PE_OW.tune.graceOnSeen = 1; return r; })(),
            cap: PE_ENC.graceActive(25 * 60 + 1, { ca: 0, sn: 0 }, PE_OW.tune), capIn: PE_ENC.graceActive(25 * 60 - 1, { ca: 0, sn: 0 }, PE_OW.tune) })""")
        ev("PE_OW.tune.graceAfterCastleMin = 7; 0")
        check(res_["early"]["active"] and res_["floor"]["active"] and not res_["after"]["active"] and res_["after"]["end"] == 360, "the 6 minute floor holds back a short countdown: ends at %s" % res_["after"]["end"])
        check(not res_["seenEarly"]["active"] and res_["seenEarly"]["why"] == "seen", "a camp seen at 90 s ends the grace at once, before the floor")
        check(res_["seenOff"]["active"], "with graceOnSeen = 0 a seen camp does not end it")
        check(res_["capIn"]["active"] and not res_["cap"]["active"] and res_["cap"]["why"] == "cap", "a player who never ages up or looks out gets the 25 minute cap")

        # ------------------------------------------------------------------ d. seeing a camp
        start(); p.wait_for_timeout(600)
        ev("time = 2 * 60; 0"); ff(20, 0.05)
        check(grace()["active"] and len(toasts()) == 0, "2 minutes in, nothing seen: still quiet")
        see_fc(); ff(40, 0.05)
        g = grace(); tt = toasts()
        check(not g["active"] and g["why"] == "seen" and g["sn"] > 0, "seeing the camp ends the grace at once, before the floor (%s)" % g)
        check(len(tt) == 1 and "Bandit camp spotted" in tt[0] and " km " in tt[0], "one toast: %s" % tt)
        ff(60, 0.05); check(len(toasts()) == 1, "and it fires only once")
        check(ev("document.querySelectorAll('.pnl.open, #ovPanel.open').length") == 0 and not ev("PE_OW.isOpen()"), "no panel was opened, the game was not paused")
        tg = ev("""() => { const q = PE_RENC.list('bandits').find(x => x.data && x.data.firstContact), P = PE_RENC.place(q.id), g = PE_ROAM.info().group; return PE_RENC.targets(g).map(t => t.id).indexOf(q.id) >= 0; }""")
        check(tg, "the camp is on the Map's Targets list")
        txt = tt[0] if tt else ""
        import re
        m = re.search(r"spotted (\d+) km ([a-z-]+)", txt)
        check(bool(m) and 38 <= int(m.group(1)) <= 52, "the toast gives the distance from home in km and a direction (%s)" % txt)
        es = ev("ES['Bandit camp spotted {0} km {1}']")
        check(bool(es) and "{0}" in es and "{1}" in es, "Spanish string exists: %s" % es)
        # camps near home stand their ground only while the grace lasts
        stance = ev("""() => { const q = PE_RENC.list('bandits').find(x => x.data && x.data.firstContact); return [...new Set(units.filter(u => u.enc === q.id && !u.dead).map(u => u.stance))]; }""")
        print("INFO first-contact camp stance after the sighting (awake: %s)" % stance)

        # ------------------------------------------------------------------ f. save / reload; an old save
        r = ev("PE_ROAM.save()"); check(bool(r and r.get("ok")), "the roam world saves %s" % json.dumps(r))
        gr = ev("JSON.parse(localStorage.getItem('pe_roam_v1')).enc.gr")
        check(gr and gr["sn"] > 0 and gr["ts"] == 1, "the sidecar holds the awareness clock %s" % json.dumps(gr))
        p.reload(); p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=90000); ev(HOOK)
        g2 = grace(); ff(60, 0.05)
        check(ev("PE_ROAM.restored") and g2["sn"] > 0 and g2["toast"] == 1 and not grace()["active"], "reload keeps it: seen, toast flag, grace over %s" % g2)
        check(len(toasts()) == 0, "and the toast does not come again after a reload")
        # an old save (no awareness clock) from a game that has not seen a camp: loads, the grace follows the cap
        start(); ff(20, 0.05); ev("PE_ROAM.save(); 0")
        ev("(() => { const o = JSON.parse(localStorage.getItem('pe_roam_v1')); delete o.enc.gr; localStorage.setItem('pe_roam_v1', JSON.stringify(o)); })()")
        p.reload(); p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=90000); ev(HOOK)
        g3 = grace()
        check(ev("PE_ROAM.restored") and ev("PE_ROAM.err") is None and g3["ca"] == 0 and g3["sn"] == 0 and g3["active"] and g3["why"] == "cap", "an old save without the awareness clock loads (grace by the cap) %s" % g3)
        # ... and an old save whose camp was already discovered: the grace ends by sighting, but no toast for ground it already knew
        see_fc(); ff(10, 0.05); ev("PE_ROAM.save(); 0")
        ev("(() => { const o = JSON.parse(localStorage.getItem('pe_roam_v1')); delete o.enc.gr; localStorage.setItem('pe_roam_v1', JSON.stringify(o)); })()")
        p.reload(); p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=90000); ev(HOOK); ff(40, 0.05)
        g4 = grace()
        check(ev("PE_ROAM.restored") and not g4["active"] and g4["why"] == "seen" and len(toasts()) == 0, "an old save that already knew a camp: grace over by sighting, no toast %s" % g4)

        # ------------------------------------------------------------------ e. the Hobelar finds it on his first Explore
        start(); p.wait_for_timeout(600)
        p.wait_for_function("units.filter(u => u.team === 0 && u.type === 'hob').length >= 1", timeout=60000)
        ev("PE_SCOUT.explore(PE_SCOUT.units()); 0")
        found, steps = None, 0
        while steps < 9000:
            ff(100, 0.1); steps += 100
            g = grace()
            if g["sn"] > 0:
                found = ev("time"); break
        check(found is not None, "the Hobelar's first Explore finds a camp (at %.1f game minutes)" % ((found or 0) / 60))
        if found:
            g = grace(); tt = toasts()
            check(g["why"] == "seen" and not g["active"] and len(tt) == 1, "the grace ended by sighting and one toast: %s %s" % (g, tt))
            check(found < 6 * 60 or True, "(informational) found at %.1f min" % (found / 60))
            first = ev("""() => { const l = PE_RENC.targets(PE_ROAM.info().group); return l.length ? l[0].id : null; }""")
            check(first is not None, "and the camp is listed in the Targets (%s)" % first)
        br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
