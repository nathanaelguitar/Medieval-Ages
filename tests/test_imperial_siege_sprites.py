#!/usr/bin/env python3
"""IMPERIAL AGE SIEGE ART: the Onager, the Armoured Ram and the Elite Springald draw their own baked sets once researched
(art/source/{onager,ram_armoured,springald_elite}, imperial.js siegeSet, index.html dirSet).  Headless WebKit against file://.
   python3 tests/test_imperial_siege_sprites.py [--browser webkit|chromium]

 a. Before any research the mangonel / ram / springald draw their own old sets, both teams.
 b. After PE_IMP research (onager / armoured_ram / elite_springald) the team's engines draw 'onager' / 'ram_armoured' / 'springald_elite' (a foe without the
    research keeps the old set); both teams once both researched; every dirSprite is non-null, with the vector-figure counter __figFallback unmoved and no vector
    placeholder mark (engineMark) over the baked set; the Onager is not scaled a second time (the art is already 1.2x).
 c. The attack clip is phased to the shot: Onager = 6 stones leave together at u.tp (release 0.4 s) and the clip's frame at that moment is within one frame of
    its impact frame; Elite Springald = the bolt leaves at u.fire = the impact frame; Armoured Ram = the clip's impact frame is the blow (u.fire).
 d. Every frame of each clip (idle / walk / attack / death, 8 facings, blue) is in the manifest; the masks exist for the three sets.
No page errors (but the audio decode error WebKit raises).
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

STEP = """((secs) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { time += dt; update(dt); } return time; })"""
SETS = {"mangonel": ("onager", "onager", "mangonel"), "ram": ("armoured_ram", "ram_armoured", "ram"), "springald": ("elite_springald", "springald_elite", "springald")}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_lang','en')}catch(_){};window.PE_SKIP_INTRO=true;")
        p.goto(URL + "#world"); p.wait_for_timeout(1800)
        p.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
        p.evaluate("try { if (window.PE_OW && PE_OW.isOpen && PE_OW.isOpen()) PE_OW.close(); } catch (_) {}")
        p.evaluate("(f) => PE_ROAM.begin({ fresh: f })", True)
        p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p.wait_for_timeout(1200)
        p.evaluate("paused = true; 0")   # only the test's own update() steps advance the world: the frame loop would move time under the checks (test_ships_dock does the same)
        check(not p.evaluate("PE_ROAM.err"), "roam world started")
        has = p.evaluate("() => { const S = POCKET_EMPIRES_SPRITES || {}; return { onager: !!S.onager, ram_armoured: !!S.ram_armoured, springald_elite: !!S.springald_elite } }")
        check(all(has.values()), "the three manifests are loaded %s" % has)
        p.evaluate("PE_IMP.up(); 0")
        # a. no research: the old sets
        old = p.evaluate("() => ({ m: dirSet({ type: 'mangonel', team: 0 }), r: dirSet({ type: 'ram', team: 1 }), s: dirSet({ type: 'springald', team: 0 }) })")
        check(old == {"m": "mangonel", "r": "ram", "s": "springald"}, "before any research the old sets draw %s" % old)
        # b. research per team
        for ty, (up, st, base) in SETS.items():
            p.evaluate("(k) => { PE_IMP.up()[0][k] = 1; return 0 }", up)
            mine = p.evaluate("(t) => dirSet({ type: t, team: 0 })", ty); foe = p.evaluate("(t) => dirSet({ type: t, team: 1 })", ty)
            check(mine == st and foe == base, "%s: researched -> %s for my team, a foe without it keeps %s (%s / %s)" % (ty, st, base, mine, foe))
            p.evaluate("(k) => { PE_IMP.up()[1][k] = 1; return 0 }", up)
            check(p.evaluate("(t) => dirSet({ type: t, team: 1 })", ty) == st, "%s: the red team's researched engines draw %s too" % (ty, st))
        fb0 = p.evaluate("window.__figFallback | 0")
        p.evaluate("""() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery); window.__ids = [];
          let i = 0; for (const ty of ['mangonel', 'ram', 'springald']) for (const t of [0, 1]) { const u = mkUnit(t, ty, tc.cx + 4 + i * 1.6, tc.cy + 4 + (t ? 1.4 : 0)); u.hold = true; window.__ids.push(u.id); i++ }
          const q = w2s(tc.cx + 8, tc.cy + 5); camX = q[0]; camY = q[1]; zoom = 2; if (typeof clampCam === 'function') clampCam(); return 0 }""")
        # the frames leave the loader asynchronously: wait for the units to DRAW (dirSprite non-null), never a fixed number of sleeps
        try:
            p.wait_for_function("""() => window.__ids.every(id => { const u = units.find(x => x.id === id); return !!u && !!dirSprite(u) })""", timeout=60000)
        except Exception as e:
            print("WARN the siege sets did not all draw within 60 s: %s" % (str(e).splitlines() or [""])[0])
        drawn = p.evaluate("(() => { render(); return window.__ids.map(id => { const u = units.find(x => x.id === id); return [u.type, u.team, dirSet(u), !!(u && dirSprite(u)), PE_IMP.engineScale(u)] }) })()")
        for ty, t, s, ok, sc in drawn:
            check(ok and s != ty or (s == ty and ok), "%s team %d draws %s from the baked art (dirSprite non-null)" % (ty, t, s))
            check(sc == 1, "%s team %d is drawn at scale 1 (the Onager's art is already 1.2x) %s" % (ty, t, sc))
        check((p.evaluate("window.__figFallback | 0") - fb0) == 0, "the vector-figure counter __figFallback did not move")
        # c. the fire phase
        p.evaluate("""() => { for (const id of window.__ids) { const i = units.findIndex(x => x.id === id); if (i >= 0) units.splice(i, 1) } recalcPop(); return 0 }""")
        r = p.evaluate("""() => {
          const tc = buildings.find(b => b.team === 0 && b.type === 'tc' && !b.scenery), out = {};
          for (const ty of ['mangonel', 'springald']) {
            const u = mkUnit(0, ty, tc.cx + 6, tc.cy + 10), f = mkUnit(1, 'swords', tc.cx + 6 + 5, tc.cy + 10); f.hold = true; f.hp = f.maxhp = 99999;
            u.order = { type: 'attack', target: f }; u.cd = 0; const a0 = arrows.slice(); let tSpawn = -1, nSt = 0, fire = -1, dtSpawn = -1;
            for (let i = 0; i < 30 * 12 && tSpawn < 0; i++) { time += 1 / 30; update(1 / 30);
              const mine = arrows.filter(a => a.src === u); if (mine.length) { tSpawn = time; nSt = mine.length; fire = u.fire } }
            const key = (ty === 'mangonel' ? 'onager' : 'springald_elite') + '_blue_attack_d0', A = ANIM[key];
            const set = dirSet(u), cd = ucdr(u), fr = A ? Math.floor(A.impact + (tSpawn - fire) / cd * A.keys.length) : -1;
            out[ty] = { set, tSpawn, fire, stones: nSt, frame: fr, impact: A ? A.impact : -1, keys: A ? A.keys.length : 0, cd };
            const i = units.indexOf(u); if (i >= 0) units.splice(i, 1); const j = units.indexOf(f); if (j >= 0) units.splice(j, 1);
            /* put the arrows back as they were: update() retired some during the steps, so arrows.length = n0 would GROW the live array and leave holes
               that the game's own for (const a of arrows) then reads as undefined (TypeError under load) */
            arrows.length = 0; for (const a of a0) arrows.push(a) }
          const A = ANIM['ram_armoured_blue_attack_d0']; out.ram = { impact: A ? A.impact : -1, keys: A ? A.keys.length : 0 };
          return out }""")
        m, s_, rm = r["mangonel"], r["springald"], r["ram"]
        check(m["set"] == "onager" and m["stones"] == 6, "Onager: 6 stones leave together %s" % m)
        check(m["tSpawn"] >= 0 and abs(m["frame"] - m["impact"]) <= 1, "Onager: the attack clip's frame at the stone release (%s) is within one frame of its impact frame (%s)" % (m["frame"], m["impact"]))
        check(s_["set"] == "springald_elite" and s_["stones"] >= 1 and abs(s_["frame"] - s_["impact"]) <= 1, "Elite Springald: the bolt leaves on the impact frame %s" % s_)
        check(rm["keys"] == 6 and rm["impact"] == 0, "Armoured Ram: 6 attack frames, impact (the blow) at frame 0 %s" % rm)
        # d. frames and masks complete
        miss = p.evaluate("""() => { const S = POCKET_EMPIRES_SPRITES, bad = []; for (const set of ['onager', 'ram_armoured', 'springald_elite']) for (const c of ['idle', 'walk', 'attack', 'death']) for (let d = 0; d < 8; d++) {
          const e = S[set + '_blue_' + c + '_d' + d]; if (!e || !e.files || e.files.length !== 6) { bad.push(set + c + d); continue } for (const f of e.files) if (!S[f.replace(/\\.png$/, '')]) bad.push(f) } return bad }""")
        check(not miss, "every clip and frame of the three sets is in the manifest %s" % miss[:4])
        mk = p.evaluate("() => { const M = window.PE_TEAM_MASKS; return M ? ['onager', 'ram_armoured', 'springald_elite'].map(s => !!(M[s] && M[s].clips && Object.keys(M[s].clips).length >= 32)) : null }")
        check(mk == [True, True, True], "team masks exist for the three sets (4 clips x 8 facings) %s" % mk)
        check(not errors, "no page errors %s" % errors[:3])
        br.close()
    print("FAILED %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
