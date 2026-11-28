#!/usr/bin/env python3
"""Gun and arrow accuracy (gunacc.js; docs/OVERWORLD_DESIGN.md "Gun accuracy", "Arrows and dodging"). Headless WebKit against file://, seeded GUN_RNG.
    python3 tests/test_gun_accuracy.py [--browser webkit|chromium] [--n 400]
Guns: per-civ table, range falloff, a miss flies on along its lane and hits the first ENEMY, never the shooter's side, mass volley.
Arrows (roam only): physical projectiles, aimed at the target now (no Ballistics) or at its lead (Ballistics), with scatter; dodging is emergent.
Ballistics: research at the Barracks (250f 150g, 45 s, Castle Age), no effect on gunners. Skirmish keeps homing arrows.
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, STEP, open_game

ARENA = """(() => {
  const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
  for (let r = 6; r < 60; r += 1.5) for (let a = 0; a < 64; a++) {
    const x = tc.cx + Math.cos(a / 64 * 6.283) * r, y = tc.cy + Math.sin(a / 64 * 6.283) * r; let ok = true;
    for (let j = -3; j <= 9 && ok; j++) for (let i = -3; i <= 9 && ok; i++) if (!passable(Math.floor(x + i), Math.floor(y + j), 0)) ok = false;
    if (ok) return [x, y];
  }
  return null;
})"""

HELPERS = """(() => {
  window.__fl = (movers, steps) => { const dt = 1 / 30;
    for (let s = 0; s < (steps || 150) && arrows.length; s++) {
      for (const m of movers) if (m._v && !m.dead) { m.x += m._v[0] * dt; m.y += m._v[1] * dt; }
      for (const a of arrows) updArrow(a, dt);
      arrows = arrows.filter(a => !a.dead); } arrows = []; };
  window.__mk = (team, type, x, y) => { const u = mkUnit(team, type, x, y); u.hold = true; u.cd = 1e12; u.hp = u.maxhp = 1e9; u.order = {type: 'idle'}; return u; };
  window.__clear = () => { for (const u of units) if (u.team !== 0 || u._tt) u.dead = true; };
  return true; })()"""

# n shots of a gunner at a lone target, `d` tiles away; returns the hit count (measured on the target's hp) and the stats
GUN_SHOTS = """(([type, d, n, seed, civ]) => {
  const [x0, y0] = ARENA_XY; if (civ) TEAM_CIV[0] = civ;
  GUN_RNG.seed(seed);
  const u = __mk(0, type, x0, y0), t = __mk(1, 'swords', x0 + d, y0); u._tt = t._tt = 1;
  let hits = 0; const S0 = Object.assign({}, GUNACC.stats), hp0 = t.hp;
  for (let i = 0; i < n; i++) { const h = t.hp; time += 1; GUNACC.fire(u, t); __fl([], 200); if (t.hp < h) hits++; }
  u.dead = t.dead = true;
  return {hits, n, stats: GUNACC.stats, acc: GUNACC.gunAcc(Object.assign({}, u, {moving: false}), Object.assign({}, t, {moving: false}), d)};
})"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--n", type=int, default=400); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        page = open_game(ctx, "spa", "fra", errors, "#spawn=arquebusier")
        run(page, SETUP, ["spa", "fra", 6])
        run(page, HELPERS)
        xy = run(page, ARENA)
        run(page, "((xy) => { window.ARENA_XY = xy; })", xy)
        check(xy is not None, "found open ground")
        N = a.n
        have_arq = run(page, "!!DEFS.arquebusier")
        print("arquebusier spawned:", have_arq)
        if not have_arq:
            run(page, "(() => { DEFS.arquebusier = Object.assign({}, DEFS.mhc, {gunLag: 0.2}); delete DEFS.arquebusier.mounted; })")

        def shots(typ, d, civ="spa", seed=11, n=N):
            return run(page, GUN_SHOTS, [typ, d, n, seed, civ])

        rng = run(page, "urng({type:'mhc',team:0})")
        mid = rng * 0.5
        # -- guns: lone shooter vs lone stationary target at mid range; expected = base * (1 - 0.4 * 0.5)
        h = shots("mhc", mid); exp = h["acc"]   # the model's value at this range (0.58 x (1 - 0.4 x d/range) with the unit's real range)
        r = h["hits"] / h["n"]; print(f"hand cannon (spa) mid range: {r:.3f} (expected {exp:.3f}, model {h['acc']:.3f})")
        check(abs(r - exp) <= 0.08, f"hand cannon lone shot hits about its accuracy ({r:.2f} vs {exp:.2f})")
        q = shots("arquebusier", mid); expq = q["acc"]; rq = q["hits"] / q["n"]
        print(f"arquebusier (spa) mid range: {rq:.3f} (expected {expq:.3f})")
        check(abs(rq - expq) <= 0.08, f"arquebusier hits about its accuracy ({rq:.2f} vs {expq:.2f})")
        check(rq > r + 0.08, "the arquebusier hits clearly more than the hand cannon")
        # -- range
        near = shots("mhc", 0.3, seed=3)["hits"] / N; far = shots("mhc", rng - 0.05, seed=4)["hits"] / N
        print(f"range: near {near:.3f} mid {r:.3f} far {far:.3f}")
        check(near > r > far and near - far > 0.12, "accuracy falls with range")
        # -- point blank (owner, 2026-11-21: "point blank should just hit", then "one or two tiles away"): inside T.pbAt a gun
        #    cannot miss; the guarantee stops at the radius and the old falloff resumes just outside it. This pins the HAND GUN
        #    boundary the way test_gun_pointblank.py pins the Bombard's, so a later tuning change cannot move either in silence.
        pb = run(page, "GUNACC.T.pbAt")
        inside = {d: shots("mhc", d, seed=60 + i) for i, d in enumerate([0.05, 1.0, pb])}
        outside = {d: shots("mhc", d, seed=70 + i) for i, d in enumerate([pb + 0.1, pb + 1.0])}
        print("point blank: pbAt %s, inside %s, outside %s" % (pb, {d: round(v["hits"] / N, 3) for d, v in inside.items()},
              {d: (round(v["hits"] / N, 3), round(v["acc"], 3)) for d, v in outside.items()}))
        check(all(v["hits"] == N for v in inside.values()),
              "a hand cannon never misses inside %s tiles (0.05, 1, %s: %s of %d)" % (pb, pb, [v["hits"] for v in inside.values()], N))
        check(outside[pb + 0.1]["hits"] < N, "just outside %s tiles a miss comes back (%d of %d hit)" % (pb, outside[pb + 0.1]["hits"], N))
        check(abs(outside[pb + 0.1]["hits"] / N - outside[pb + 0.1]["acc"]) <= 0.10,
              "and at the model rate just outside the radius (%.3f vs %.3f)" % (outside[pb + 0.1]["hits"] / N, outside[pb + 0.1]["acc"]))
        check(outside[pb + 1.0]["acc"] < outside[pb + 0.1]["acc"], "the model resumes its falloff past the radius (%.3f at %s, %.3f at %s)"
              % (outside[pb + 1.0]["acc"], pb + 1.0, outside[pb + 0.1]["acc"], pb + 0.1))
        # -- civ tiers: por (S) > hre (A) > spa/fra (B)
        rates = {c: shots("mhc", mid, civ=c, seed=21)["hits"] / N for c in ["por", "hre", "spa", "fra"]}
        print("civ hand cannon rates:", rates)
        check(rates["por"] > rates["hre"] > rates["fra"] - 0.02 and rates["hre"] > rates["spa"], f"Portugal > Empire > Spain / France {rates}")
        arq = {c: shots("arquebusier", mid, civ=c, seed=22)["hits"] / N for c in ["por", "hre", "spa"]}
        check(all(arq[c] > rates[c] for c in arq), f"arquebus beats hand cannon in each civ {arq}")
        run(page, "(() => { TEAM_CIV[0] = 'spa'; })")
        # -- a missed ball continues and hurts the unit behind (within the lane); the shooter's side is never hit
        # the mark stands just outside T.pbAt, where misses still exist (inside it the shot is a sure hit)
        beh = run(page, """((seed) => { const [x0, y0] = ARENA_XY; GUN_RNG.seed(seed);
          const u = __mk(0, 'mhc', x0, y0), t = __mk(1, 'swords', x0 + 2.1, y0), b = __mk(1, 'swords', x0 + 2.7, y0 + 0.1), f1 = __mk(0, 'swords', x0 + 2.5, y0 + 0.3), f2 = __mk(0, 'swords', x0 + 3.1, y0 - 0.2);
          [u, t, b, f1, f2].forEach(x => x._tt = 1);
          let miss = 0, behind = 0; const S = GUNACC.stats, m0 = S.miss;
          for (let i = 0; i < 300; i++) { const hb = b.hp, ht = t.hp; time += 1; GUNACC.fire(u, t); __fl([], 200); if (t.hp === ht) { miss++; if (b.hp < hb) behind++; } }
          const out = {miss, behind, fr: [f1.hp === f1.maxhp, f2.hp === f2.maxhp, u.hp === u.maxhp]}; [u, t, b, f1, f2].forEach(x => x.dead = true); return out; })""", 5)
        print("behind-target:", beh)
        check(beh["miss"] > 80 and beh["behind"] >= 0.8 * beh["miss"], f"a missed ball hits the man behind ({beh['behind']} of {beh['miss']} misses)")
        check(all(beh["fr"]), "friendly units in the lane are never hit")
        # -- mass volley: 12 gunners vs a dense block of 30 swordsmen at close range, against the old all-hit path
        mass = run(page, """(() => { const [x0, y0] = ARENA_XY; const res = {};
          for (const mode of ['all-hit', 'model']) { GUN_RNG.seed(77); time += 5;
            const g = [], bl = [];
            for (let i = 0; i < 12; i++) { const u = __mk(0, 'mhc', x0, y0 + i * 0.3); u._tt = 1; g.push(u); }
            for (let c = 0; c < 6; c++) for (let r = 0; r < 5; r++) { const s = __mk(1, 'swords', x0 + 2.4 + r * 0.35, y0 + 0.4 + c * 0.35); s._tt = 1; bl.push(s); }
            const S0 = Object.assign({}, GUNACC.stats);
            for (let round = 0; round < 3; round++) { time += 1;
              for (const u of g) { const live = bl.filter(s => !s.dead).sort((a, b) => Math.hypot(a.x - u.x, a.y - u.y) - Math.hypot(b.x - u.x, b.y - u.y)); if (!live.length) break;
                if (mode === 'all-hit') spawnArrow(u, live[0], uatk(u), 'shot'); else GUNACC.fire(u, live[0]); }
              __fl([], 200); }
            res[mode] = {dmg: bl.reduce((s, x) => s + (1e9 - x.hp), 0), shots: GUNACC.stats.shots - S0.shots, hits: GUNACC.stats.hits - S0.hits, laneHits: GUNACC.stats.laneHits - S0.laneHits};
            g.concat(bl).forEach(x => x.dead = true); }
          return res; })()""")
        print("mass volley:", mass)
        ratio = mass["model"]["dmg"] / mass["all-hit"]["dmg"]
        indep = mass["model"]["hits"] / max(1, mass["model"]["shots"])
        print(f"mass volley damage {ratio:.2f} of the all-hit result (independent-miss expectation about {indep:.2f}); lane hits {mass['model']['laneHits']}")
        check(ratio >= 0.85 and ratio > indep + 0.1, f"a dense block still takes >= 85% of the all-hit damage ({ratio:.2f} vs independent {indep:.2f})")
        # -- guns and Ballistics
        g0 = run(page, "GUNACC.gunBase('mhc', 'spa', DEFS.mhc)")
        run(page, "PE_IMP.merge(['ballistics'])")
        g1 = run(page, "GUNACC.gunBase('mhc', 'spa', DEFS.mhc)")
        check(g0 == g1 and run(page, "PE_IMP.has(0, 'ballistics')"), "Ballistics does not change gun accuracy")
        run(page, "PE_IMP.reset()")

        # -- artillery (the Bombard): France top tier with its civ bonus; a miss ploughs on past the aim point
        ART = """(([civ, n]) => { const [x0, y0] = ARENA_XY; TEAM_CIV[0] = civ; GUN_RNG.seed(9); const u = __mk(0, 'cannon', x0, y0); u._tt = 1;
          const S0 = Object.assign({}, GUNACC.stats), c0 = S0.cshots || 0, m0 = S0.cmiss || 0; let longer = 0, shots = 0;
          for (let i = 0; i < n; i++) { spawnCannon(u, x0 + 5.5, y0); const a = arrows[arrows.length - 1]; if (a.L > 5.6) longer++; shots++; }
          arrows = []; const out = {miss: (GUNACC.stats.cmiss || 0) - m0, shots: (GUNACC.stats.cshots || 0) - c0, longer, cdr: ucdr(u), rng: urng(u), base: DEFS.cannon.cdr, brng: DEFS.cannon.rng}; u.dead = true; TEAM_CIV[0] = 'spa'; return out; })"""
        trebReachNow = run(page, "trebReach(0)")
        af = run(page, ART, ["fra", N]); asp = run(page, ART, ["spa", N]); ah = run(page, ART, ["hre", N])
        print("artillery miss rates: fra", af["miss"] / af["shots"], "hre", ah["miss"] / ah["shots"], "spa", asp["miss"] / asp["shots"])
        check(abs(1 - af["miss"] / af["shots"] - 0.85 * 0.85) <= 0.08 and abs(1 - asp["miss"] / asp["shots"] - 0.70 * 0.85) <= 0.08, "artillery hit rates follow the civ table (France 0.85, standard 0.70, at mid range)")
        check(af["miss"] < ah["miss"] < asp["miss"], "France < Empire < Spain in artillery misses")
        check(af["longer"] == af["miss"] and asp["longer"] == asp["miss"], "every missed cannonball flies on past the aim point")
        check(abs(af["cdr"] - 0.9 * af["base"]) < 1e-9 and af["rng"] == min(af["brng"] + 1, trebReachNow - 2) and af["rng"] == af["brng"] and asp["rng"] == asp["brng"] and asp["cdr"] == asp["base"], "France's artillery bonus: reload x0.90; its +1 range is capped at treb - 2 (the trebuchet outranges the Bombard by 2); others unchanged")
        # -- arrows, skirmish: unchanged (homing, every arrow lands)
        sk = run(page, """(() => { const [x0, y0] = ARENA_XY; GUN_RNG.seed(5); GUNACC.roam = null;
          const u = __mk(0, 'archer', x0, y0), t = __mk(1, 'swords', x0 + 3, y0); u._tt = t._tt = 1; t.moving = true; t._v = [0, 2.1]; let hits = 0; const a0 = GUNACC.stats.ashots;
          for (let i = 0; i < 100; i++) { t.x = x0 + 3; t.y = y0; const h = t.hp; spawnArrow(u, t, uatk(u)); __fl([t], 200); if (t.hp < h) hits++; }
          u.dead = t.dead = true; return {hits, ashots: GUNACC.stats.ashots - a0}; })()""")
        check(sk["hits"] == 100 and sk["ashots"] == 0, f"skirmish: arrows stay homing and always hit {sk}")

        # -- arrows in the roam world (forced): physical projectiles
        ARROWS = """(([shooter, ttype, dist, n, seed, ball, mode]) => { const [x0, y0] = ARENA_XY; GUNACC.roam = () => true; GUN_RNG.seed(seed);
          PE_IMP.reset(); if (ball) PE_IMP.merge(['ballistics']);
          const u = __mk(0, shooter, x0, y0), t = __mk(1, ttype, x0 + dist, y0); u._tt = t._tt = 1;
          const sp = uspd(t); let hits = 0;
          for (let i = 0; i < n; i++) {
            let th = mode === 'lat' ? (i % 2 ? Math.PI / 2 : -Math.PI / 2) : mode === 'rad' ? (i % 2 ? 0 : Math.PI) : mode === 'still' ? null : (i % 8) * Math.PI / 4;
            t.x = x0 + dist; t.y = y0; t.hp = 1e9; t.moving = th !== null; t._v = th === null ? [0, 0] : [Math.cos(th) * sp, Math.sin(th) * sp];
            spawnArrow(u, t, uatk(u)); __fl([t], 200); if (t.hp < 1e9) hits++; }
          u.dead = t.dead = true; GUNACC.roam = null; PE_IMP.reset(); return hits / n; })"""

        def arr(shooter, ttype, dist, ball, mode, n=N, seed=31):
            return run(page, ARROWS, [shooter, ttype, dist, n, seed, ball, mode])
        d = 2.9
        res = {}
        for tt in ["swords", "hob", "vill"]:
            for ball in [0, 1]:
                for mode in ["still", "walk", "lat", "rad"]:
                    res[(tt, ball, mode)] = arr("archer", tt, d, ball, mode)
        for k, v in res.items(): print("arrow", k, round(v, 3))
        g = lambda tt, b, m: res[(tt, b, m)]
        check(0.82 <= g("swords", 0, "still") <= 0.97, f"stationary target is hit about 0.9 without Ballistics ({g('swords',0,'still'):.2f})")
        check(g("swords", 1, "still") > g("swords", 0, "still"), "Ballistics tightens the scatter on a stationary target")
        check(0.55 <= g("swords", 0, "walk") <= 0.75, f"a walking swordsman is hit about 0.6-0.7 without Ballistics ({g('swords',0,'walk'):.2f})")
        check(0.80 <= g("swords", 1, "walk") <= 0.95, f"... and about 0.85-0.9 with it ({g('swords',1,'walk'):.2f})")
        check(0.2 <= g("hob", 0, "walk") <= 0.38, f"a lone Hobelar dodges most arrows without Ballistics ({g('hob',0,'walk'):.2f})")
        check(0.68 <= g("hob", 1, "walk") <= 0.85, f"... much harder to dodge with it ({g('hob',1,'walk'):.2f})")
        check(g("hob", 0, "rad") > 0.8 and g("hob", 0, "lat") < 0.2, f"radial movement does not dodge, lateral does ({g('hob',0,'rad'):.2f} vs {g('hob',0,'lat'):.2f})")
        check(g("hob", 1, "lat") > 0.45 and g("hob", 1, "lat") > 10 * g("hob", 0, "lat"), f"Ballistics hits a laterally running Hobelar ({g('hob',1,'lat'):.2f})")
        # -- mass volley: 20 archers vs one running Hobelar
        MASS = """(([ball, seed, vol, mode]) => { const [x0, y0] = ARENA_XY; GUNACC.roam = () => true; GUN_RNG.seed(seed); PE_IMP.reset(); if (ball) PE_IMP.merge(['ballistics']);
          const ar = []; for (let i = 0; i < 20; i++) { const u = __mk(0, 'archer', x0 - (i % 2) * 0.4, y0 + (i - 10) * 0.35); u._tt = 1; ar.push(u); }
          const t = __mk(1, 'hob', x0 + 2.9, y0); t._tt = 1; const sp = uspd(t); let hits = 0;
          for (let v = 0; v < vol; v++) { t.x = x0 + 2.9; t.y = y0; t.hp = 1e9; t.moving = true; const th = mode ? (mode === 'lat' ? (v % 2 ? 1 : -1) * Math.PI / 2 : (v % 8) * Math.PI / 4) : 0; t._v = [Math.cos(th) * sp, Math.sin(th) * sp];
            const h0 = GUNACC.stats.ahits; for (const u of ar) spawnArrow(u, t, uatk(u)); __fl([t], 200); hits += GUNACC.stats.ahits - h0; }
          ar.concat([t]).forEach(x => x.dead = true); GUNACC.roam = null; PE_IMP.reset(); return hits / vol; })"""
        m0 = run(page, MASS, [0, 41, 40, 'mix']); m1 = run(page, MASS, [1, 41, 40, 'mix']); l0 = run(page, MASS, [0, 41, 40, 'lat']); l1 = run(page, MASS, [1, 41, 40, 'lat'])
        print(f"20 archers vs a running Hobelar (any direction): {m0:.1f} hits/volley without, {m1:.1f} with Ballistics; running purely sideways: {l0:.1f} / {l1:.1f}")
        check(m0 >= 3 and m1 >= 3, f"a block of 20 archers still lands at least 3 hits per volley on a lone Hobelar ({m0:.1f} / {m1:.1f})")
        check(m1 > m0, "Ballistics lands more of the volley")
        check(l0 < m0 and l1 > l0, f"a Hobelar running purely sideways dodges the most; Ballistics beats the dodge ({l0:.1f} / {l1:.1f})")
        # -- Ballistics research at the Barracks
        page.close()
        page = open_game(ctx, "sco", "fra", errors, "#menu")
        run(page, "(() => { document.getElementById('startBtn').click(); applyLevel(6); window.IMPERIAL_ON = true; res[0] = {w: 5000, f: 5000, g: 5000, s: 5000}; res[1] = {w: 5000, f: 5000, g: 5000, s: 5000}; popCap[0] = popCap[1] = 200; paused = true; })()")
        bid = run(page, """(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
          for (let r = 5; r < 14; r++) for (let a = 0; a < 24; a++) { const tx = Math.round(tc.cx + Math.cos(a / 24 * 6.283) * r - 1.5), ty = Math.round(tc.cy + Math.sin(a / 24 * 6.283) * r - 1.5);
            if (canPlace(tx, ty, 3)) { return mkBuilding(0, 'barracks', tx, ty, true).id; } } return null; })()""")
        check(bid is not None, "a Barracks")
        check(run(page, "AGE[0]") == 2 and not run(page, "PE_IMP.avail(0, 'ballistics')"), "Feudal Age: Ballistics is not available")
        check(not run(page, "((id) => PE_IMP.research(buildings.find(b => b.id === id), 'ballistics'))", bid), "and research refuses before the Castle Age")
        run(page, "(() => { advanceAge(0); })()")
        check(run(page, "AGE[0]") == 3 and run(page, "PE_IMP.avail(0, 'ballistics')"), "Castle Age: Ballistics is available")
        acts = run(page, "((id) => PE_IMP.acts(buildings.find(b => b.id === id)).map(a => [a.t, a.c, a.l]))", bid)
        print("barracks research buttons:", acts)
        check(any(x[0] == "r_ballistics" and x[1] == "250f 150g" for x in acts), "the Barracks panel offers Ballistics at 250f 150g")
        check(run(page, "PE_IMP.TECH.ballistics.t") == 45 and run(page, "tr('Ballistics: archers lead moving targets')") != "", "45 s, tooltip text present")
        f0 = run(page, "res[0].f"); g0 = run(page, "res[0].g")
        check(run(page, "((id) => PE_IMP.research(buildings.find(b => b.id === id), 'ballistics'))", bid), "research starts")
        check(f0 - run(page, "res[0].f") == 250 and g0 - run(page, "res[0].g") == 150, "it costs 250 food and 150 gold")
        check(run(page, "buildings.find(b => b.id === " + str(bid) + ").queue[0].total") == 45, "queued for 45 s")
        run(page, STEP, 30); check(not run(page, "PE_IMP.has(0, 'ballistics')"), "not done after 30 s")
        run(page, STEP, 20); check(run(page, "PE_IMP.has(0, 'ballistics')"), "done after 50 s")
        check("ballistics" in run(page, "PE_IMP.exportState()"), "saved with the other techs (SaveV1 / sidecar export)")
        check(not run(page, "PE_IMP.avail(0, 'ballistics')"), "cannot be researched twice")
        ES = run(page, "ES['Ballistics']")
        check(ES == "Balística", f"Spanish string present ({ES})")
        page.close(); br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
