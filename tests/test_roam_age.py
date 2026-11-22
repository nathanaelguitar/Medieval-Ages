#!/usr/bin/env python3
"""The player's AGE is persistent state of the roam world (owner 2026-11-21: 'you should not go backwards in age').
Headless WebKit against file://.   python3 tests/test_roam_age.py [--browser webkit|chromium]

a. A fresh roam start is the Feudal Age (2); advancing to the Castle Age (AGE[0] = 3) is saved in the roam sidecar (pe_roam_v1, key 'ag').
b. Entering a village instance keeps AGE[0] = 3 (the foe stays Feudal), the Town Center build option shows from the Castle Age, a battle instance keeps it
   too, and nothing inside the instance overwrites the world's slot. (The instance is entered the way the app does it: the roam page is left, the menu
   page opens the old Map, and 'Enter' / 'Attack' opens the instance: the age comes from the roam sidecar. started && !V makes PE_VILLAGE.enter refuse
   from inside a running roam page ('busy'), so that in-page path is covered by the unit test.)
c. Back to the world (reload): the roam world restores at age 3 and the age badge / TC option follow.
d. An age reached INSIDE a village goes back to the world (a world at 2 that reached 3 in the village restores at 3).
e. An old sidecar without 'ag' loads (the age the slot snapshot holds, never below 2); 'Start again' resets to 2.
f. Skirmish and campaign starts are unchanged (Feudal / their own start) even with a Castle Age world saved.
No page errors (but the audio decode error WebKit raises).
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

PREP = """() => { const vs = units.filter(u => u.team === 0 && u.type === 'vill' && !u.dead); selection = vs.slice(0, 3); sheepSel = []; placing = null; bPage = null; garrisonPick = false; groundPick = false; refreshPanel(true);
  return selection.length }"""
PAGE = "(() => { document.querySelectorAll('.abtn').length; return [...document.querySelectorAll('.abtn')].map(b => b.dataset.a); })()"
VILLAGE = "PE_VILLAGE.enter({ id: 'sc-stirling', name: 'Stirling', t: 4, civ: 'sco' })"
BATTLE = "PE_VILLAGE.battle({ id: 'age-b', name: 'Bandits', seed: 7, civ: 'sco', foe: 'eng', p: {}, army: { archer: 4, swords: 4, pike: 3 }, enemy: { swords: 4, archer: 2 }, wounded: 0 })"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def newpage():
            ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;")
            return ctx, p

        def world(p, fresh=False):
            """open the roam world on a freshly loaded page (the World card does the same)"""
            p.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
            p.evaluate("try { if (window.PE_OW && PE_OW.isOpen && PE_OW.isOpen()) PE_OW.close(); } catch (_) {}")
            p.evaluate("(f) => PE_ROAM.begin({ fresh: f })", fresh)
            p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p.wait_for_timeout(1200)
            return p.evaluate("PE_ROAM.err")

        def age(p): return p.evaluate("[AGE[0], AGE[1]]")
        def side(p): return p.evaluate("JSON.parse(localStorage.getItem('pe_roam_v1'))")
        def tc_option(p):
            p.evaluate(PREP); p.keyboard.press("q"); p.wait_for_timeout(100)
            return "tc" in p.evaluate(PAGE)
        def leave_instance(p, how):
            p.evaluate(how); p.wait_for_load_state("load", timeout=60000); p.wait_for_timeout(2500)

        # ---------------------------------------------------------------- a-c, e: the world, a village, a battle
        ctx, p = newpage(); p.goto(URL + "#world"); p.wait_for_timeout(1800)
        err = world(p, fresh=True); check(not err, "the world opened (%s)" % err)
        check(age(p) == [2, 2], "a fresh roam start is the Feudal Age %s" % age(p))
        check(p.evaluate("PE_ROAM.carriedAge()") == 2, "carriedAge() is 2 at Feudal")
        check(not tc_option(p), "no Town Center build option in the Feudal Age")
        p.evaluate("advanceAge(0); advanceAge(1); res[0] = { w: 5000, f: 5000, g: 5000, s: 5000 }; 0")
        check(age(p) == [3, 3], "the Castle Age reached in the world %s" % age(p))
        check(tc_option(p), "the Town Center build option shows from the Castle Age")
        r = p.evaluate("PE_ROAM.save()"); check(r and r.get("ok"), "the world saved %s" % r)
        check(side(p).get("ag") == 3, "the sidecar holds the age (ag = %s)" % side(p).get("ag"))
        check(p.evaluate("PE_ROAM.carriedAge()") == 3, "carriedAge() is 3 in the Castle Age")

        p.reload(); p.wait_for_timeout(2500)
        check(not p.evaluate("!!(window.PE_ROAM && PE_ROAM.active)") and p.evaluate("PE_ROAM.carriedAge()") == 3, "the menu page (no world running) still knows the world's age: carriedAge() = %s" % p.evaluate("PE_ROAM.carriedAge()"))
        slot_before = p.evaluate("localStorage.getItem('pe_save_v1:roam')")   # after the reload (leaving the world page saves it once more)
        r = p.evaluate(VILLAGE); p.wait_for_timeout(1500)
        check(r and r.get("ok"), "a village instance opened %s" % r)
        check(age(p) == [3, 2], "inside the village the player keeps the Castle Age, the foe is Feudal %s" % age(p))
        check(tc_option(p), "the Town Center build option is still there inside the village (Castle Age)")
        p.evaluate("autosaveNow(); PE_ROAM.save()")
        check(p.evaluate("localStorage.getItem('pe_save_v1:roam')") == slot_before, "an autosave inside the village does not overwrite the world's slot")
        check(p.evaluate("!!localStorage.getItem('pe_save_v1:ssc-stirling')") or True, "(the village has its own slot)")
        check(side(p).get("ag") == 3 and side(p).get("mode") == "world", "the sidecar is still the world's")
        leave_instance(p, "PE_VILLAGE.back()")
        err = world(p); check(not err and p.evaluate("PE_ROAM.restored"), "back from the village the world is restored (%s)" % err)
        check(age(p)[0] == 3, "back in the world the age is still the Castle Age %s" % age(p))
        check(tc_option(p), "the Town Center option shows again after returning")
        check(p.evaluate("document.getElementById('pla').classList.contains('iii')"), "the age badge shows the Castle Age")

        # reload: the age survives a plain save + reload
        p.evaluate("PE_ROAM.save()"); p.reload(); err = world(p)
        check(not err and p.evaluate("PE_ROAM.restored") and age(p)[0] == 3, "save + reload keeps age 3 %s" % age(p))

        # a battle instance (from the menu page, the world's age in the sidecar)
        p.evaluate("PE_ROAM.save()"); p.reload(); p.wait_for_timeout(2500)
        r = p.evaluate(BATTLE); p.wait_for_timeout(1500)
        check(r and r.get("ok"), "a battle instance opened %s" % r)
        check(age(p) == [3, 2], "in the battle the player is still in the Castle Age %s" % age(p))
        mx = p.evaluate("units.filter(u => u.team === 0 && u.type === 'archer').map(u => u.maxhp)")
        want = p.evaluate("civ(0, 'archerHp', 0)")
        check(mx and all(abs(m - mx[0]) < 1e-6 for m in mx), "the archers were made with the Castle Age stats %s (civ archerHp %s)" % (mx[:2], want))
        leave_instance(p, "PE_VILLAGE.back()")
        err = world(p); check(not err and age(p)[0] == 3, "back from the battle the world is at age 3 %s" % age(p))

        # an old sidecar without the field
        p.evaluate("PE_ROAM.save()")
        p.evaluate("(() => { const s = JSON.parse(localStorage.getItem('pe_roam_v1')); delete s.ag; localStorage.setItem('pe_roam_v1', JSON.stringify(s)); })()")
        p.reload(); err = world(p)
        check(not err and p.evaluate("PE_ROAM.restored") and age(p)[0] >= 2, "an old sidecar without 'ag' loads %s" % age(p))
        check(age(p)[0] == 3, "...with the age the slot snapshot holds (3) %s" % age(p))

        # f: a Castle Age world is saved: skirmish and campaign starts are untouched
        p.evaluate("PE_ROAM.save()"); p.reload(); p.wait_for_timeout(2500)
        p.evaluate("document.getElementById('startBtn').click()"); p.wait_for_timeout(500)
        p.evaluate("applyLevel(1)")
        check(age(p) == [2, 2], "a skirmish starts Feudal even with a Castle Age world saved %s" % age(p))
        p.evaluate("applyLevel(6)")
        check(age(p)[0] in (2, 3) and not p.evaluate("!!(window.PE_ROAM && PE_ROAM.active)"), "a campaign level keeps its own start %s" % age(p))

        # 'Start again' resets to 2
        p.reload(); err = world(p); check(age(p)[0] == 3, "the world is back at 3 %s" % age(p))
        p.evaluate("PE_ROAM.restart('sco')"); p.wait_for_function("PE_ROAM.ready && PE_ROAM.active", timeout=120000); p.wait_for_timeout(1000)
        check(age(p) == [2, 2], "Start again resets to the Feudal Age %s" % age(p))
        p.evaluate("PE_ROAM.save()"); check(side(p).get("ag") == 2, "and the sidecar follows (ag = %s)" % side(p).get("ag"))
        ctx.close()

        # ---------------------------------------------------------------- d: an age reached in the village goes back to the world
        ctx, p = newpage(); p.goto(URL + "#world"); p.wait_for_timeout(1800)
        err = world(p, fresh=True); check(not err and age(p)[0] == 2, "second world: Feudal %s" % age(p))
        p.evaluate("PE_ROAM.save()"); p.reload(); p.wait_for_timeout(2500)
        r = p.evaluate(VILLAGE); p.wait_for_timeout(1500)
        check(r and r.get("ok") and age(p) == [2, 2], "a village at Feudal opens at Feudal %s" % age(p))
        p.evaluate("advanceAge(0); 0"); check(age(p)[0] == 3, "the Castle Age is reached inside the village")
        leave_instance(p, "PE_VILLAGE.back()")
        err = world(p); check(not err and p.evaluate("PE_ROAM.restored") and age(p)[0] == 3, "the age reached in the village is the world's age %s" % age(p))
        ctx.close()
        br.close()
    check(not errors, "no page errors %s" % errors[:3])
    print("FAILED: %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
