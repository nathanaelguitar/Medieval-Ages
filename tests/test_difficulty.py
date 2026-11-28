#!/usr/bin/env python3
"""DIFFICULTY LEVELS + ADAPTIVE (ios/WebGame/difficulty.js, enemyage.js, docs/DIFFICULTY.md), headless WebKit against file://.

    python3 tests/test_difficulty.py [--browser webkit|chromium] [--out DIR] [--seeds N]

a. The kingdom picker shows the Easy / Medium / Hard chips and the Adaptive toggle (default Medium + Adaptive), Hard switches Adaptive to its default (Off), the choice is remembered (pe_diff)
   after a reload, and Start here begins the world at the chosen level.
b. The Settings (gear) card shows the control with a badge ("Easy · Adaptive"), changing it mid-game takes effect for the NEXT spawns only (the men on the map are untouched), Spanish strings exist.
c. Easy vs Medium vs Hard: the same tier and age gives smaller / bigger forces and garrisons, an age behind on Easy, a step ahead for tier 3+ on Hard, raid frequency / warning / first-raid delay.
d. Adaptive: a scripted STRONG player drifts adaptMul up (never over 1.35, never more than 5% an update), a scripted WEAK one drifts it down (never under 0.7); the real signals are finite numbers.
e. Save and reload keep the level, the adaptive flag and adaptMul (sidecar `df`); an old save (no `df`) is Medium + adaptive.
f. The remote key difficulty_ui false: no chips, Medium, no adaptive.
g. Measured: an age-matched player army against a tier-3 camp of each level (win rate over seeds).
No page errors. Screenshots in --out: difficulty_picker.png, difficulty_settings.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

PICKER_INIT = INIT.replace("window.PE_SKIP_CIVPICK=true;", "")
SKIP_INIT = INIT
TUNE_FAST = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidEnabled: false, vikingEnabled: false})"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview"); ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)

        def new_page(init):
            p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.add_init_script(init)
            return p

        # ------------------------------------------------------------------ a. the picker
        p = new_page(PICKER_INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + "#world"); p.wait_for_timeout(1500)
        p.click("#mmWorld")
        p.wait_for_function("window.PE_CIVPICK && PE_CIVPICK.isOpen()", timeout=30000)
        p.wait_for_timeout(500)
        chips = ev("[...document.querySelectorAll('#cpDiff .dfChip')].map(b => [b.textContent, b.classList.contains('on')])")
        ad = ev("(() => { const b = document.querySelector('#cpDiff .dfAd'); return b && [b.textContent, b.classList.contains('on')]; })()")
        check([c[0] for c in chips] == ["Easy", "Medium", "Hard"] and [c[1] for c in chips] == [False, True, False], "the picker shows Easy / Medium / Hard with Medium on (%s)" % json.dumps(chips))
        check(ad == ["Adaptive: On", True], "and the Adaptive toggle, on by default (%s)" % json.dumps(ad))
        check("Balanced" in ev("document.querySelector('#cpDiff .dfDesc').textContent"), "one-line description: Balanced")
        p.click("#cpDiff .dfChip[data-lv=hard]"); p.wait_for_timeout(200)
        ad = ev("document.querySelector('#cpDiff .dfAd').textContent")
        check(ev("PE_ENEMY.levelKey()") == "hard" and ad == "Adaptive: Off" and "veterans" in ev("document.querySelector('#cpDiff .dfDesc').textContent"), "Hard: adaptive defaults to Off, description 'For veterans: elite, fast enemies' (%s)" % ad)
        p.click("#cpDiff .dfAd"); p.wait_for_timeout(100)
        check(ev("PE_ENEMY.adaptive()") is True, "the player can switch Adaptive on for Hard")
        p.click("#cpDiff .dfChip[data-lv=easy]"); p.wait_for_timeout(200)
        check("Relaxed" in ev("document.querySelector('#cpDiff .dfDesc').textContent"), "Easy: 'Relaxed: smaller, slower enemies'")
        p.click("#cpDiff .dfChip[data-lv=hard]"); p.wait_for_timeout(300)
        p.screenshot(path=str(out / "difficulty_picker.png"))
        saved = ev("JSON.parse(localStorage.getItem('pe_diff'))")
        check(saved and saved["level"] == "hard", "the choice is stored (pe_diff %s)" % json.dumps(saved))
        p.reload(); p.wait_for_timeout(1500); p.click("#mmWorld"); p.wait_for_function("window.PE_CIVPICK && PE_CIVPICK.isOpen()", timeout=30000); p.wait_for_timeout(400)
        check(ev("[...document.querySelectorAll('#cpDiff .dfChip.on')].map(b => b.dataset.lv)") == ["hard"], "after a reload the picker remembers Hard")
        p.click("#cpDiff .dfChip[data-lv=easy]")
        p.click(".cpCard[data-civ=sco] .cpGo")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000); p.wait_for_timeout(1000)
        check(ev("PE_ROAM.err") is None and ev("PE_ENEMY.levelKey()") == "easy" and ev("PE_ENEMY.adaptive()") is True, "Start here begins the world at the chosen level (Easy, adaptive %s)" % ev("PE_ENEMY.adaptive()"))
        ev(TUNE_FAST)
        ff = lambda n, dt=0.05: ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])
        set_age = lambda n: ev("(n) => { AGE[0] = n; PE_ENEMY.sync(); return AGE[0]; }", n)
        set_level = lambda l: ev("(l) => { PE_ENEMY.setLevel(l); PE_ENEMY.sync(); }", l)

        # ------------------------------------------------------------------ b. the Settings card
        ev("setPaused(true)"); p.wait_for_timeout(500)
        vis = ev("(() => { const e = document.getElementById('pmDiff'); return { shown: e.style.display !== 'none', chips: e.querySelectorAll('.dfChip').length, badge: (e.querySelector('#dfBadge') || {}).textContent }; })()")
        check(vis["shown"] and vis["chips"] == 3 and vis["badge"] == "Easy · Adaptive", "the Settings card shows the control and a badge (%s)" % json.dumps(vis))
        p.screenshot(path=str(out / "difficulty_settings.png"))
        set_age(3)
        # a camp spawned on Easy keeps its men when the level changes; the next spawn follows the new level
        camp = ev("() => { const q = PE_RENC.list('bandits').filter(q => PE_RENC.place(q.id) && q.tier >= 3)[0]; return { id: q.id, tier: q.tier, civ: q.data.civ || null }; }")
        spawn = lambda: ev("""(c) => { const P = PE_RENC.place(c.id); PE_ROAM.teleport(P.gx - 22, P.gy); PE_ROAM.ff(30, 0.1); for (let i = units.length - 1; i >= 0; i--) if (units[i].enc === c.id) units.splice(i, 1);
            PE_RENC.spawn(c.id); return units.filter(u => u.enc === c.id && !u.dead).length; }""", camp)
        ev("setPaused(false)")
        n_easy = spawn()
        before = ev("(c) => units.filter(u => u.enc === c.id && !u.dead).map(u => u.id).join()", camp)
        p.click("#ppause"); p.wait_for_timeout(300)
        p.click("#pmDiff .dfChip[data-lv=hard]"); p.wait_for_timeout(300)
        after = ev("(c) => units.filter(u => u.enc === c.id && !u.dead).map(u => u.id).join()", camp)
        check(ev("PE_ENEMY.levelKey()") == "hard" and before == after, "changing the level in Settings leaves the men on the map alone (%d men)" % n_easy)
        check(ev("document.getElementById('dfBadge').textContent") == "Hard · Adaptive", "the badge follows (Adaptive was switched on by hand in the picker): %s" % ev("document.getElementById('dfBadge').textContent"))
        ev("setPaused(false)")
        n_hard = spawn()
        check(n_hard > n_easy, "the next spawn of the same camp (tier %d, Castle Age) is bigger on Hard: %d vs %d men" % (camp["tier"], n_hard, n_easy))
        check(ev("'Normal' === ES['Medium'] && 'Adaptativa' === ES['Adaptive'] && 'Fácil' === ES['Easy'] && 'Difícil' === ES['Hard']"), "Spanish strings: Fácil / Normal / Difícil / Adaptativa")
        # the same camp left behind: a level change must not re-roster the men asleep in its chunk (only the next spawn follows the level)
        set_level("easy"); n_sleep = spawn()
        ev("() => { const h = PE_ROAM.info().home; PE_ROAM.teleport(h.x, h.y); PE_ROAM.ff(40, 0.1); }")
        parked = ev("(c) => { const a = []; PE_WINDOW.state().dormant.forEach(r => r.units.forEach(u => { if (u.enc === c.id) a.push(u.id); })); return a; }", camp)
        check(len(parked) == n_sleep, "left behind, the camp sleeps with all its men (%d of %d)" % (len(parked), n_sleep))
        set_level("hard")
        woke = ev("""(c) => { const st = PE_WINDOW.state(); let ch = null;   /* its chunk entering the window is the wake that re-rostered it */
            st.dormant.forEach((r, k) => { if (ch || !r.units.some(u => u.enc === c.id)) return; const p = String(k).split(','); ch = [+p[0], +p[1]]; });
            if (!ch) return 'no chunk'; PE_RENC.wake(st, [ch]); return 'woke'; }""", camp)
        asleep = ev("(c) => { const a = []; PE_WINDOW.state().dormant.forEach(r => r.units.forEach(u => { if (u.enc === c.id) a.push(u.id); })); return a; }", camp)
        fresh = ev("(c) => units.filter(u => u.enc === c.id && !u.dead).map(u => u.id)", camp)
        check(woke == "woke" and asleep == parked and not fresh, "the men asleep in that chunk survive the level change (%d men in its chunk, %d kept, %d respawned)" % (len(asleep), len(set(asleep) & set(parked)), len(fresh)))

        # ------------------------------------------------------------------ c. the levels side by side
        rows = {}
        for lv in ("easy", "medium", "hard"):
            set_level(lv); ev("PE_ENEMY.setAdaptive(false)")
            rows[lv] = ev("""() => ({ camp3: PE_ENC.banditForce(3, 'fra'), camp4: PE_ENC.banditForce(4, 'fra'), town: PE_REALM.garrisonSize('town', 3), age: PE_ENEMY.age(), freq: PE_ENEMY.raidFreq(), warn: PE_ENEMY.warnAdd(75), first: PE_ENEMY.firstRaidSec(), eff3: PE_ENEMY.effAge(3), a1: AGE[1],
                   hpK: PE_ENEMY.hp('knight'), siege: PE_ENEMY.addSiege({ swords: 8 }, { kind: 'realm' }, 4, 3).ram || 0 })""")
        men = lambda r: sum(r.values())
        m = {k: rows[k] for k in rows}
        print("levels (Castle Age, tier 3 / 4 French camp, town tier 3): " + json.dumps({k: [men(v["camp3"]), men(v["camp4"]), v["town"], v["age"], v["eff3"], v["freq"], v["warn"], v["first"], v["hpK"], v["siege"]] for k, v in m.items()}))
        check(men(m["easy"]["camp3"]) < men(m["medium"]["camp3"]) < men(m["hard"]["camp3"]) and men(m["easy"]["camp4"]) < men(m["medium"]["camp4"]) < men(m["hard"]["camp4"]), "forces grow Easy < Medium < Hard (tier 3: %d / %d / %d men)" % (men(m["easy"]["camp3"]), men(m["medium"]["camp3"]), men(m["hard"]["camp3"])))
        check(m["easy"]["town"] < m["medium"]["town"] < m["hard"]["town"], "garrisons: %d / %d / %d" % (m["easy"]["town"], m["medium"]["town"], m["hard"]["town"]))
        check(m["easy"]["age"] == 2 and m["medium"]["age"] == 3 and m["hard"]["age"] == 3 and m["hard"]["eff3"] == 4 and m["medium"]["eff3"] == 3, "enemy age at a Castle player: Easy Feudal, Medium Castle, Hard Castle with tier 3+ one step ahead (%d / %d / %d, tier-3 %d)" % (m["easy"]["age"], m["medium"]["age"], m["hard"]["age"], m["hard"]["eff3"]))
        check(m["easy"]["a1"] == 2 and m["medium"]["a1"] == 3 and m["easy"]["hpK"] == 0 and m["hard"]["hpK"] > m["medium"]["hpK"] > 0, "team 1's AGE[1] and the stat layer follow the level (AGE[1] %d / %d, knight +HP %d / %d / %d)" % (m["easy"]["a1"], m["medium"]["a1"], m["easy"]["hpK"], m["medium"]["hpK"], m["hard"]["hpK"]))
        check(m["easy"]["freq"] < m["medium"]["freq"] < m["hard"]["freq"] and m["easy"]["warn"] == 105 and m["medium"]["warn"] == 75 and m["hard"]["warn"] == 55 and m["easy"]["first"] > 0 == m["medium"]["first"], "raid frequency %.2f / %.2f / %.2f, warning %d / %d / %d s, Easy's first raid later (+%d s)" % (m["easy"]["freq"], m["medium"]["freq"], m["hard"]["freq"], m["easy"]["warn"], m["medium"]["warn"], m["hard"]["warn"], m["easy"]["first"]))
        check(m["easy"]["siege"] == 0 and m["hard"]["siege"] >= m["medium"]["siege"] and m["medium"]["siege"] >= 1, "siege pieces: none on Easy, more on Hard")
        # a raid of each level: warning time through the real launch
        wn = {}
        for lv in ("easy", "medium", "hard"):
            set_level(lv)
            wn[lv] = ev("""() => { PE_RAID.reset(); PE_RAID._set({ n: 4 }); Object.assign(PE_OW.econ.tune, { raidEnabled: true }); const so = PE_RAID.sources; PE_RAID.sources = () => []; PE_RAID.start({ fake: true, tier: 3 }); const a = PE_RAID.act(); const o = a ? { total: a.total, men: a.men, tier: a.tier } : null; PE_RAID.sources = so; PE_RAID.reset(); Object.assign(PE_OW.econ.tune, { raidEnabled: false }); return o; }""")
        check(wn["easy"] and wn["easy"]["total"] >= 105 and wn["hard"]["total"] <= 55 + 31 and wn["easy"]["total"] > wn["medium"]["total"] - 31 and wn["hard"]["total"] < wn["medium"]["total"] + 1, "the real raid warning: Easy %s s, Medium %s s, Hard %s s" % (wn["easy"] and wn["easy"]["total"], wn["medium"] and wn["medium"]["total"], wn["hard"] and wn["hard"]["total"]))

        # ------------------------------------------------------------------ d. adaptive
        set_level("medium"); ev("PE_ENEMY.setAdaptive(true); PE_ENEMY.DF.mul = 1; PE_ENEMY.DF.score = 0; PE_ENEMY.DF.t = 0; 0")
        sig = ev("PE_ENEMY.signals()")
        check(all(v is None or (isinstance(v, (int, float)) and -1 <= v <= 1) for v in sig.values()) and sig["eco"] is not None, "the real signals are numbers in [-1, 1] (%s)" % json.dumps(sig))
        STEP = """(s) => { PE_ENEMY.signals = () => s; const m0 = PE_ENEMY.DF.mul; time += 301; PE_ENEMY.sync(); return [m0, PE_ENEMY.DF.mul]; }"""
        ev("() => { window.__sigOrig = PE_ENEMY.signals; }")
        ev("() => { time += 1; PE_ENEMY.sync(); }")   # starts the clock
        steps_ok = True; prev = 1.0; seq = []
        for i in range(40):
            r = ev(STEP, {"raid": 1, "eco": 1, "age": 1, "idle": 0.5})
            steps_ok = steps_ok and abs(r[1] - r[0]) <= 0.05 + 1e-9 and r[1] <= 1.35 + 1e-9
            seq.append(round(r[1], 3))
        up = ev("PE_ENEMY.DF.mul")
        check(steps_ok and up > 1.25 and up <= 1.35, "a scripted STRONG player drifts adaptMul up to %.3f (cap 1.35, steps <= 5%%): %s" % (up, seq[:8]))
        check(ev("PE_REALM.garrisonSize('town', 3)") > rows["medium"]["town"], "and the adaptive multiplier reaches the garrisons (%d vs %d)" % (ev("PE_REALM.garrisonSize('town', 3)"), rows["medium"]["town"]))
        ev("PE_ENEMY.DF.mul = 1; PE_ENEMY.DF.score = 0; 0")
        steps_ok = True; seq = []
        for i in range(40):
            r = ev(STEP, {"raid": -1, "eco": -1, "age": -1, "idle": -1})
            steps_ok = steps_ok and abs(r[1] - r[0]) <= 0.05 + 1e-9 and r[1] >= 0.7 - 1e-9
            seq.append(round(r[1], 3))
        down = ev("PE_ENEMY.DF.mul")
        check(steps_ok and down < 0.8 and down >= 0.7, "a scripted WEAK player drifts it down to %.3f (floor 0.7): %s" % (down, seq[:8]))
        for i in range(25):
            ev(STEP, {"raid": None, "eco": None, "age": None, "idle": None})
        check(abs(ev("PE_ENEMY.DF.mul") - 1) < 0.01, "with nothing happening it decays back to 1.0 (%.3f)" % ev("PE_ENEMY.DF.mul"))
        ev("PE_ENEMY.setAdaptive(false); PE_ENEMY.DF.mul = 1.3; 0")
        check(ev("PE_ENEMY.adaptMul()") == 1 and ev("(() => { const m = PE_ENEMY.DF.mul; time += 301; PE_ENEMY.sync(); return PE_ENEMY.DF.mul === m; })()"), "Adaptive Off: no multiplier and no updates")
        ev("() => { PE_ENEMY.signals = window.__sigOrig; }")

        # ------------------------------------------------------------------ e. save and reload
        ev("PE_ENEMY.setLevel('hard'); PE_ENEMY.setAdaptive(true); PE_ENEMY.DF.mul = 1.17; PE_ENEMY.DF.score = 0.4; PE_ENEMY.DF.t = time; 0")
        ev("PE_ROAM.save(); 0")
        side = ev("JSON.parse(localStorage.getItem('pe_roam_v1'))")
        check(side and side.get("df") and side["df"]["level"] == "hard" and side["df"]["ad"] is True and abs(side["df"]["mul"] - 1.17) < 1e-6, "the sidecar keeps the level, the adaptive flag and adaptMul (%s)" % json.dumps(side and side.get("df")))
        p.close()
        p2 = new_page(SKIP_INIT)
        ev2 = lambda js, arg=None: p2.evaluate(js, arg) if arg is not None else p2.evaluate(js)
        p2.goto(URL + "#world"); p2.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
        ev2("PE_ROAM.begin({ fresh: false })"); p2.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p2.wait_for_timeout(1200)
        st = ev2("({ restored: PE_ROAM.restored, level: PE_ENEMY.levelKey(), ad: PE_ENEMY.adaptive(), mul: PE_ENEMY.DF.mul, score: PE_ENEMY.DF.score })")
        check(st["restored"] and st["level"] == "hard" and st["ad"] is True and abs(st["mul"] - 1.17) < 1e-6 and abs(st["score"] - 0.4) < 1e-6, "reload restores the level, the flag and adaptMul (%s)" % json.dumps(st))
        # an old save: no `df`. The page that holds the sidecar reloads ITSELF with the field removed at document start: a page that is CLOSED
        # instead can write the field back after the next page's init script already ran (WebKit applies a closing page's autosave late).
        EDIT = "try{var s=JSON.parse(localStorage.getItem('pe_roam_v1'));if(s&&s.df){delete s.df;localStorage.setItem('pe_roam_v1',JSON.stringify(s));window.__dfCut=1}}catch(_){};"   # before any script: the saved world resumes by itself on load
        p2.evaluate("window.PE_SAVE = null; 0")   # this page must not autosave the fixture on the way out (pagehide -> autosaveNow)
        p2.add_init_script(EDIT)
        p2.reload(); p2.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
        p2.wait_for_timeout(1500)
        if not ev2("PE_ROAM.ready"):
            ev2("PE_ROAM.begin({ fresh: false })")
        p2.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p2.wait_for_timeout(1000)
        print("df cut before load: %s" % ev2("window.__dfCut || 0"))
        st = ev2("({ restored: PE_ROAM.restored, level: PE_ENEMY.levelKey(), ad: PE_ENEMY.adaptive(), mul: PE_ENEMY.DF.mul })")
        check(st["restored"] and st["level"] == "medium" and st["ad"] is True and st["mul"] == 1, "an old save without `df` is Medium + adaptive (%s)" % json.dumps(st))
        p2.close()

        # ------------------------------------------------------------------ f. the kill switch
        p3 = new_page(SKIP_INIT + "try{localStorage.setItem('pe_cfg',JSON.stringify({t:Date.now(),c:{difficulty_ui:false}}))}catch(_){};")
        ev3 = lambda js, arg=None: p3.evaluate(js, arg) if arg is not None else p3.evaluate(js)
        p3.goto(URL + "#world"); p3.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
        ev3("PE_ROAM.begin({ fresh: true })"); p3.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p3.wait_for_timeout(1000)
        ev3("PE_ENEMY.setLevel('hard'); PE_ENEMY.setAdaptive(true); setPaused(true)"); p3.wait_for_timeout(400)
        check(ev3("PE_ENEMY.levelKey()") == "medium" and ev3("PE_ENEMY.adaptive()") is False and ev3("document.querySelectorAll('#pmDiff .dfChip').length") == 0, "difficulty_ui false: Medium, fixed, no chips")
        ev3("localStorage.removeItem('pe_cfg')")
        p3.close()

        # ------------------------------------------------------------------ g. measured: an age-matched army against a tier-3 camp of each level
        p = new_page(SKIP_INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + "#world"); p.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
        ev("PE_ROAM.begin({ fresh: true })"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p.wait_for_timeout(1000)
        ev(TUNE_FAST)
        import math
        # "Empty" means empty where the sim fights, not an empty world. The sim builds its own
        # men, so the only thing a stray party can spoil is the ground it uses. Demanding zero
        # enemies on the whole map made this row depend on luck, and one teleport is not enough
        # to shake a party off: walk the group around until the ring it needs is clear.
        ARENA = """(r) => {
            const g = PE_WINDOW.group(); if (!g.length) return -1;
            const cx = g.reduce((a, u) => a + u.x, 0) / g.length, cy = g.reduce((a, u) => a + u.y, 0) / g.length;
            return units.filter(u => u.team === 1 && !u.dead && Math.hypot(u.x - cx, u.y - cy) < r).length; }"""
        ok_arena = False
        for k in range(20):
            ang = k * 0.7; rad = 90 + 30 * (k % 4)
            ev("(g) => { PE_ROAM.teleport(g[0], g[1]); PE_ROAM.ff(30, 0.25); }", [ev("PE_ROAM.home.x") + rad * math.cos(ang), ev("PE_ROAM.home.y") + rad * math.sin(ang)])
            if ev(ARENA, 34) == 0:
                ok_arena = True; break
        check(ok_arena, "an empty arena for the balance sim")
        BAL = """(o) => {
            const grp = PE_WINDOW.group().slice(), oldSel = selection; selection = grp;
            let gx = 0, gy = 0; grp.forEach(u => { gx += u.x; gy += u.y; }); gx /= Math.max(1, grp.length); gy /= Math.max(1, grp.length);
            let sd = o.seed * 7919 + 13; const R = () => { sd = (Math.imul(sd, 1103515245) + 12345) >>> 0; return sd / 4294967296; };
            let cx = gx, cy = gy, ok = false;
            for (let r = 3; r < 16 && !ok; r++) for (let q = 0; q < 12 && !ok; q++) { const x = Math.floor(gx + Math.cos(o.seed + q * 0.55) * r), y = Math.floor(gy + Math.sin(o.seed + q * 0.55) * r); let g = true; for (let j = -3; j <= 12 && g; j++) for (let i = -6; i <= 6 && g; i++) if (!passable(x + j, y + i, 1)) g = false; if (g) { cx = x; cy = y; ok = true; } }
            const mk = (team, list, x0, y0, ax, ay) => { const us = []; let k = 0; Object.keys(list).sort().forEach(t => { for (let i = 0; i < list[t]; i++) { const u = mkUnit(team, t, x0 + (k % 5) * 0.9 + R() * 0.3, y0 + Math.floor(k / 5) * 0.9 + R() * 0.3); k++; u.test = 1; u.sallyT = 0; applyStance(u, 'agg'); u.order = { type: 'amove', x: ax, y: ay, tgt: null }; u.path = null; u.nT = 0; setPath(u, ax, ay); us.push(u); } }); return us; };
            const en = mk(1, o.enemy, cx + 9, cy - 2, cx, cy), pl = mk(0, o.player, cx, cy - 2, cx + 9, cy);
            let t = 0; while (t < 150) { for (let i = 0; i < 20; i++) { time += 0.1; update(0.1); } t += 2; if (!en.some(u => !u.dead) || !pl.some(u => !u.dead)) break; }
            const res = { eAlive: en.filter(u => !u.dead).length, eN: en.length, pAlive: pl.filter(u => !u.dead).length, pN: pl.length };
            for (let i = units.length - 1; i >= 0; i--) if (units[i].test) units.splice(i, 1);
            arrows.length = 0; selection = oldSel; return res; }"""
        MIX = {2: {"swords": .45, "archer": .35, "pike": .2}, 3: {"swords": .35, "archer": .25, "pike": .15, "knight": .25}, 4: {"swords": .30, "archer": .25, "pike": .15, "knight": .30}}
        meas = []
        for age in (3, 4):
            ev("(n) => { AGE[0] = n; PE_ENEMY.sync(); }", age)
            if age == 4:
                ev("PE_IMP.grant(0, ['cavalier', 'halberdier', 'plate', 'arbalester'], false); 0")
            med_n = None
            for lv in ("easy", "medium", "hard"):
                ev("(l) => { PE_ENEMY.setLevel(l); PE_ENEMY.setAdaptive(false); PE_ENEMY.sync(); }", lv)
                force = ev("() => PE_ENC.banditForce(3, 'fra')")
                if lv == "medium":
                    med_n = sum(force.values())
                n_en = sum(force.values())
                for mult in (1.0, 1.5):
                    n_pl = round((med_n or n_en) * mult) if med_n else round(n_en * mult)
                    pl = {k: max(1, round(n_pl * v)) for k, v in MIX[age].items()}
                    wins = 0; valid = 0; seed = 0; sums = []
                    while valid < a.seeds and seed < a.seeds * 3:
                        seed += 1
                        r = ev(BAL, {"seed": seed, "enemy": force, "player": pl})
                        if (r["pN"] - r["pAlive"]) + (r["eN"] - r["eAlive"]) < 0.3 * min(r["pN"], r["eN"]):
                            continue
                        valid += 1
                        if r["pAlive"] / max(1, r["pN"]) > r["eAlive"] / max(1, r["eN"]):
                            wins += 1
                        sums.append("%d/%d vs %d/%d" % (r["pAlive"], r["pN"], r["eAlive"], r["eN"]))
                    meas.append((age, lv, mult, n_en, sum(pl.values()), wins, valid, sums))
                    print("MEASURED age %d %s tier-3 camp (%d men) vs an army of %d (x%.1f the Medium camp): %d/%d wins, survivors %s" % (age, lv, n_en, sum(pl.values()), mult, wins, valid, ",".join(sums)))
        json.dump(meas, open(str(out / "difficulty_balance.json"), "w"))
        wr = {(m[0], m[1], m[2]): m[5] / max(1, m[6]) for m in meas}
        check(all(wr[(g, "easy", mu)] >= wr[(g, "medium", mu)] >= wr[(g, "hard", mu)] - 0.01 for g in (3, 4) for mu in (1.0, 1.5)), "win rates fall from Easy to Medium to Hard at every age and army size")
        p.close()
        br.close()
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
