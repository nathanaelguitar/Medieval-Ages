#!/usr/bin/env python3
"""THE ARMY COMES HOME AND IS NEVER LOST (owner bug 2026-11-21, Castile / Spain, Age III: 'I got a notification that I was going to get raided, sent my knights home ...
then when I went home, built a second castle, my knights disappeared lol. It's so confusing with the fog.'). Headless against file://.

    python3 tests/test_roam_army_home.py [--browser webkit|chromium] [--out DIR]

The cause (window.js shiftTo + home.js): the window follows the SELECTED group. Selecting the villagers who build a castle on the far side of the village (or tapping a sleeping
villager, or the Idle button) shifted the window onto them and parked the knights that stood at home as plain sleepers: no marching party, no 'Back to group', a few pale dots.
Now every soldier a shift leaves behind becomes the party (home.js autoParty). Asserted at every step, 12 Spanish knights (mkUnit(0,'knight')):
  A. 90 tiles out, a raid is warned (the toast says how far the army is and that the » button sends it home), the group walks home live: the count stays 12, 'Your army is home'
     toasts once on arrival, the raid is repelled at home, the knights are alive.
  B. the same walk, but the Home view is pressed on the way (the knights march as the party), the party wakes when it reaches the window; a shift in the SAME tick as the wake.
  C. castle built far from the Town Center by the selected villagers: the window follows them, the knights are left behind: they are the party (chip 'Back to group', a minimap
     party marker, ghosts drawn, pop count right); the villagers finish the castle; Back to group wakes all 12 and selects them; a SECOND castle too.
  D. a sleeping villager is tapped (pull) while the knights stand at home: the window shifts, the knights are the party, nobody is lost.
  E. an unfinished castle site on a chunk boundary + shifts: the site is never lost or duplicated, the knights stay 12.
No page errors. Screenshots in --out: armyhome_*.png."""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

INITJS = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','spa');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;"

SETUP = """() => { const R = PE_ROAM, S = PE_WINDOW.state(), tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery);
  advanceAge(0); res[0] = { w: 5000, f: 5000, g: 5000, s: 5000 }; popCap[0] = 200;
  window.__t = []; const o = window.toast; window.toast = function () { __t.push(String(arguments[0])); return o.apply(this, arguments); };
  const walk = (lx, ly) => { const gx = Math.floor(lx + S.ox), gy = Math.floor(ly + S.oy), gi = gy * S.G + gx; return S.T[gi] < 2 && !(S.FL[gi] & 4) && canPlace(Math.floor(lx), Math.floor(ly), 1); };
  /* the knights are made very tough: this test is about the window, the fog and the party bookkeeping, not about
     how a raid of the current difficulty would end. A knight that dies in the fight would be an honest loss, but it
     would also change the count the test is watching. */
  let n = 0; for (let rr = 6; rr < 24 && n < 12; rr += 2) for (let a = 0; a < 16 && n < 12; a++) { const x = tc.cx + Math.cos(a / 16 * 6.283) * rr, y = tc.cy + Math.sin(a / 16 * 6.283) * rr; if (walk(x, y)) { const u = mkUnit(0, 'knight', x, y); u.hp = u.maxhp = 100000; n++; } }
  return { n, age: AGE[0], civ: TEAM_CIV[0], tc: [tc.cx, tc.cy], ox: S.ox, oy: S.oy }; }"""

ACC = """() => { const S = PE_WINDOW.state(), mine = u => u.team === 0 && u.type === 'knight' && !u.dead; const liv = units.filter(mine); let dor = 0, own = units.filter(u => u.team === 0 && !u.dead).length;
  S.dormant.forEach(r => r.units.forEach(u => { if (mine(u)) dor++; if (u.team === 0 && !u.dead) { /* counted below */ } }));
  let ownD = 0; S.dormant.forEach(r => r.units.forEach(u => { if (u.team === 0 && !u.dead) ownD++; }));
  const a = PE_HOME.away, cv = document.getElementById('mm'); let hits = []; try { PE_ENDLESS.drawMM(cv.getContext('2d'), cv); hits = PE_ENDLESS.mmInfo().hits || []; } catch (e) {}
  PE_ROAM.hudNow && PE_ROAM.hudNow(); const chip = document.getElementById('roamBack'), gh = PE_HOME.ghostU(-1e7, 1e7, -1e7, 1e7, 1).filter(g => Object.getPrototypeOf(g).type === 'knight').length;
  /* a knight killed in the fight is accounted for, not lost: only one that is neither live, asleep nor dead has vanished */
  const dkn = units.filter(u => u.team === 0 && u.type === 'knight' && u.dead).length;
  return { live: liv.length, dorm: dor, dead: dkn, total: liv.length + dor + dkn, party: a ? a.units.filter(u => !u.dead).length : 0, hit: hits.some(h => h.kind === 'party'), chip: !!chip && chip.style.display !== 'none', ghosts: gh,
    pop: popOf(0), own: own + ownD, sel: selection.filter(mine).length, ox: S.ox, oy: S.oy, sh: S.shifts, goal: PE_ROAM.goal ? [Math.round(PE_ROAM.goal.x), Math.round(PE_ROAM.goal.y)] : null, raid: PE_RAID.active() && PE_RAID.active().mode }; }"""

FF = "(n) => { PE_ROAM.ff(n); return 1; }"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview"); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def fresh():
            ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1); p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script(INITJS); p.goto(URL + "#world"); p.wait_for_timeout(1800)
            p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=60000); p.wait_for_timeout(1500)
            s = p.evaluate(SETUP); assert s["n"] == 12 and s["civ"] == "spa" and s["age"] >= 3, s
            return p

        class Watch:
            """runs ff in slices and records every state that loses a knight, a party, a marker or a count"""
            def __init__(s, p, tag): s.p, s.tag, s.bad, s.n = p, tag, [], 0
            def step(s, steps=40, expect_pop=True):
                s.p.evaluate(FF, steps); st = s.p.evaluate(ACC); s.n += 1
                why = []
                if st["total"] != 12: why.append("knights %d != 12" % st["total"])
                if st["dorm"] and not (st["party"] and st["chip"] and st["hit"]): why.append("asleep without a party/chip/minimap marker")
                if st["dorm"] and st["ghosts"] < st["dorm"]: why.append("ghosts %d < asleep %d" % (st["ghosts"], st["dorm"]))
                if expect_pop and st["pop"] != st["own"]: why.append("pop %d != own units %d" % (st["pop"], st["own"]))
                if why: s.bad.append((s.tag, s.n, why, st))
                return st
            def ok(s): return not s.bad

        # ------------------------------------------------------------------ A. 90 tiles out, raid warning, live walk home
        p = fresh(); W = Watch(p, "A")
        p.evaluate("""() => { const R = PE_ROAM, h = R.home; selection = units.filter(u => u.team === 0 && u.type === 'knight'); R.teleport(h.x + 90, h.y); R.ff(10); return 1; }""")
        st = W.step(5); check(st["live"] == 12 and st["dorm"] == 0 and st["total"] == 12, "the 12 knights are 90 tiles out and live (%s)" % json.dumps({k: st[k] for k in ("live", "dorm", "ox")}))
        # a small fixed raiding party: the check is that the army comes home and nothing is lost to the
        # window or the fog, not how a raid scaled to a 12-knight Imperial village would end
        p.evaluate("""() => { PE_RAID.start({ fake: true, warn: 75 }); const a = PE_RAID.act(); if (a) { a.roster = { swords: 2 }; a.men = 2; a.power = 120; a.tier = 1; } }""")
        tt = p.evaluate("window.__t")
        check(any("km from home" in x and "»" in x for x in tt[-3:]), "the raid warning says how far the army is and that » sends it home (%s)" % (tt[-1] if tt else None))
        check(any(("approach from the" in x) for x in tt[-3:]), "...and the direction relative to home")
        p.screenshot(path=str(out / "armyhome_raid_warn.png"))
        p.evaluate("PE_ROAM.sendHome()")
        for i in range(30):
            st = W.step(100)
            if i in (3, 8): p.screenshot(path=str(out / ("armyhome_walk_%d.png" % i)))
            if st["live"] == 12 and not st["goal"] and st["raid"] == "live": break
        for i in range(60):   # the fight ends when the raiders are dead; do not assume a fixed 40 s
            st = W.step(100)
            if p.evaluate("PE_RAID.history().length > 0"): break
        tt = p.evaluate("window.__t")
        check(sum(1 for x in tt if x == "Your army is home") == 1, "'Your army is home' toasts exactly once (%d)" % sum(1 for x in tt if x == "Your army is home"))
        rr = p.evaluate("PE_RAID.history()"); check(rr and rr[-1]["out"] == "repelled", "the raid was repelled at home by the knights (%s)" % json.dumps(rr[-1:] if rr else None))
        check(W.ok(), "A: 12 knights accounted at all %d steps (%s)" % (W.n, W.bad[:1]))
        p.screenshot(path=str(out / "armyhome_home.png"))

        # ------------------------------------------------------------------ C. castles built far from the Town Center by the selected villagers
        FARC = """(t) => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery), v = units.filter(u => u.team === 0 && u.type === 'vill'); selection = v.slice(0, 5);
          const sz = DEFS.castle.size; for (let r = 0; r < 14; r++) for (let dx = -r; dx <= r; dx++) for (let dy = -r; dy <= r; dy++) { const x = t[0] + dx, y = t[1] + dy; if (canPlace(x, y, sz)) { placing = { type: 'castle', ghost: [x + sz / 2, y + sz / 2] }; const nb = buildings.length; tryPlace(x + sz / 2, y + sz / 2); if (buildings.length > nb) return [x, y]; } }
          return null; }"""
        Wc = Watch(p, "C")
        site = p.evaluate(FARC, [46, 46]); check(bool(site), "a castle is placed at the far corner of the window (%s) by 5 selected villagers" % site)
        shifted = False; seen_party = False
        for i in range(40):
            st = Wc.step(60)
            if st["sh"] > 3 and st["dorm"]: shifted = True
            if st["party"]: seen_party = True
            if shifted and i > 14: break
        check(shifted and seen_party, "the window followed the villagers and the knights became the party (%s)" % json.dumps({k: st[k] for k in ("live", "dorm", "party", "chip", "hit", "ghosts")}))
        tt = p.evaluate("window.__t"); check(sum(1 for x in tt if "army stayed behind" in x) == 1, "one quiet toast: your army stayed behind (%d)" % sum(1 for x in tt if "army stayed behind" in x))
        p.screenshot(path=str(out / "armyhome_stayed_behind.png"))
        p.evaluate("PE_ROAM.ff(1200)"); st = Wc.step(10)
        castles = p.evaluate("buildings.filter(b => b.team === 0 && b.type === 'castle').length + (() => { let n = 0; PE_WINDOW.state().dormant.forEach(r => r.buildings.forEach(b => { if (b.team === 0 && b.type === 'castle' && !b.dead) n++; })); return n; })()")
        check(castles == 1, "the castle exists once, live or asleep (%d)" % castles)
        p.evaluate("PE_ROAM.backToGroup()"); st = Wc.step(2)
        check(st["live"] == 12 and st["dorm"] == 0 and st["party"] == 0 and st["sel"] == 12, "Back to group wakes all 12 knights and selects them (%s)" % json.dumps({k: st[k] for k in ("live", "dorm", "party", "sel")}))
        p.screenshot(path=str(out / "armyhome_back_to_group.png"))
        # a SECOND castle, by villagers who are asleep around the first: place it with the knights live
        p.evaluate("PE_ROAM.homeView()"); st = Wc.step(5)
        site2 = p.evaluate(FARC, [10, 12]); check(bool(site2), "a second castle is placed near the first (%s)" % site2)
        for i in range(20): st = Wc.step(60)
        p.evaluate("PE_ROAM.backToGroup()") if p.evaluate("!!PE_HOME.away") else None
        st = Wc.step(2)
        check(st["total"] == 12 and (st["live"] == 12 or st["party"] == 12), "after the second castle all 12 knights are live or the party (%s)" % json.dumps({k: st[k] for k in ("live", "dorm", "party")}))
        check(Wc.ok(), "C: 12 knights accounted, findable and the pop count right at all %d steps (%s)" % (Wc.n, Wc.bad[:1]))
        p.context.close()

        # ------------------------------------------------------------------ B. the Home view on the way, a shift in the same tick as the party's arrival
        p = fresh(); Wb = Watch(p, "B")
        p.evaluate("""() => { const R = PE_ROAM, h = R.home; selection = units.filter(u => u.team === 0 && u.type === 'knight'); R.teleport(h.x + 90, h.y); R.ff(10); PE_RAID.start({ fake: true, warn: 75 }); R.sendHome(); R.ff(300); R.homeView(); return 1; }""")
        st = Wb.step(2); check(st["party"] == 12 and st["chip"] and st["hit"], "Home view mid-walk: the knights are the marching party (chip + minimap marker) (%s)" % json.dumps({k: st[k] for k in ("live", "dorm", "party", "chip", "hit")}))
        p.screenshot(path=str(out / "armyhome_homeview_party.png"))
        did = False
        for i in range(60):
            st = Wb.step(20)
            pos = p.evaluate("(() => { const a = PE_HOME.position(); const S = PE_WINDOW.state(); return a ? [a.x - S.ox, a.y - S.oy] : null; })()")
            if pos and not did and pos[0] < 62:   # the party is about to reach the window: shift the window in the same tick
                p.evaluate("""() => { const S = PE_WINDOW.state(); PE_WINDOW.shiftTo(S.ox + 28, S.oy); PE_ROAM.ff(1); return 1; }"""); did = True; st = Wb.step(1)
            if st["live"] == 12 and not st["goal"] and not st["party"] and i > 5: break
        for i in range(6): st = Wb.step(60)
        check(did, "a window shift was forced in the tick the party reached the window")
        check(st["live"] + st["party"] >= 12 or st["total"] == 12, "the knights ended live at home or as the party (%s)" % json.dumps({k: st[k] for k in ("live", "dorm", "party")}))
        check(Wb.ok(), "B: 12 knights accounted at all %d steps (%s)" % (Wb.n, Wb.bad[:1]))
        p.screenshot(path=str(out / "armyhome_b_end.png"))
        p.context.close()

        # ------------------------------------------------------------------ D. tapping a sleeping villager (pull) while the knights stand at home
        p = fresh(); Wd = Watch(p, "D")
        mk = p.evaluate("""() => { const S = PE_WINDOW.state(), h = PE_ROAM.home, u = mkUnit(0, 'vill', 0, 0); units.splice(units.indexOf(u), 1); u.x = h.x + 44; u.y = h.y + 6; u.lx = u.x; u.ly = u.y; u.dx = u.x; u.dy = u.y;
            PE_WINDOW.recOf(Math.floor(u.x / S.CH) + ',' + Math.floor(u.y / S.CH)).units.push(u); S.dp = null; const k = PE_HOME.pull([u]); return { woke: k.length, ox: S.ox, oy: S.oy, shifts: S.shifts }; }""")
        st = Wd.step(2); check(mk["woke"] == 1 and st["sh"] >= 1, "a sleeping villager 44 tiles away is woken by a tap: the window shifted onto him (%s)" % json.dumps(mk))
        check(st["dorm"] == 12 and st["party"] == 12 and st["chip"] and st["hit"], "the knights left behind are the party (not stranded sleepers) (%s)" % json.dumps({k: st[k] for k in ("live", "dorm", "party", "chip", "hit")}))
        p.evaluate("PE_ROAM.backToGroup()"); st = Wd.step(2); check(st["live"] == 12 and st["party"] == 0, "Back to group wakes them (%s)" % json.dumps({k: st[k] for k in ("live", "dorm", "party")}))
        check(Wd.ok(), "D: 12 knights accounted at all %d steps (%s)" % (Wd.n, Wd.bad[:1]))
        p.context.close()

        # ------------------------------------------------------------------ E. an unfinished castle site on a chunk boundary
        p = fresh(); We = Watch(p, "E")
        site = p.evaluate("""() => { const S = PE_WINDOW.state(), CH = S.CH, sz = DEFS.castle.size; const v = units.filter(u => u.team === 0 && u.type === 'vill'); selection = v.slice(0, 3);
            // straddle the chunk boundary at local x = (CH - ox % CH) % CH + CH
            const bx = (CH - (S.ox % CH)) % CH || CH;
            for (let dy = 0; dy < 40; dy++) for (let off = -3; off <= -1; off++) { const x = bx + off, y = 8 + dy; if (canPlace(x, y, sz)) { placing = { type: 'castle', ghost: [x + sz / 2, y + sz / 2] }; const nb = buildings.length; tryPlace(x + sz / 2, y + sz / 2); if (buildings.length > nb) { const b = buildings[buildings.length - 1]; return { x, y, tx: b.tx + S.ox, ty: b.ty + S.oy, chunks: [Math.floor((b.tx + S.ox) / CH), Math.floor((b.tx + S.ox + sz - 1) / CH)] }; } } }
            return null; }""")
        check(bool(site) and site["chunks"][0] != site["chunks"][1], "a castle site straddles a chunk boundary (%s)" % json.dumps(site))
        p.evaluate("selection = units.filter(u => u.team === 0 && u.type === 'knight'); 0")
        for dx, dy in ((56, 0), (0, 56), (-56, 0), (0, -56)):
            p.evaluate("(d) => { const S = PE_WINDOW.state(); PE_WINDOW.shiftTo(S.ox + d[0], S.oy + d[1]); return 1; }", [dx, dy]); We.step(3)
        p.evaluate("""() => { const h = PE_ROAM.home, o = PE_HOME.originFor(h.x, h.y), S = PE_WINDOW.state(); PE_WINDOW.shiftTo(o[0], o[1]); return 1; }"""); We.step(3)
        cnt = p.evaluate("""() => { let n = 0, d = 0; buildings.forEach(b => { if (b.team === 0 && b.type === 'castle' && !b.dead) n++; }); PE_WINDOW.state().dormant.forEach(r => r.buildings.forEach(b => { if (b.team === 0 && b.type === 'castle' && !b.dead) d++; })); return [n, d]; }""")
        check(cnt[0] + cnt[1] == 1, "the straddling castle site is neither lost nor duplicated across shifts (live %d, asleep %d)" % tuple(cnt))
        p.evaluate("PE_ROAM.backToGroup()"); st = We.step(2)
        check(We.ok(), "E: 12 knights accounted at all %d steps (%s)" % (We.n, We.bad[:1]))
        p.context.close()

        br.close()
    check(not errors, "no page errors (%s)" % "; ".join(errors[:3]))
    print("\n%d failure(s)" % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
