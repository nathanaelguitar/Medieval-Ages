#!/usr/bin/env python3
"""Trebuchet accuracy and friendly fire (trebacc.js; docs/IMPERIAL_AGE.md "Trebuchet accuracy"). Headless WebKit against file://, seeded TREB_RNG.
    python3 tests/test_trebuchet_accuracy.py [--browser webkit|chromium] [--n 200]
Owner: "trebs should be pretty inaccurate but have splash damage. So they hit the radius of what you want, and if it's a building it'll hit, but if it's a unit
it might miss or hit a different unit nearby", and a friendly stone must hurt. Checks: the landing point stays inside the scatter disc; a lone unit is fully hit in a minority of shots;
everyone within the splash of the REAL landing point is hit (enemy and friendly, same damage); a building target is hit 200 of 200; a friend beside it is hurt, one 5 tiles away never;
the toast once per fight; the mangonel is untouched (exact landing, half friendly damage); the trebuchet never picks a friendly target.
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, STEP, open_game
from test_gun_accuracy import ARENA, HELPERS


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--n", type=int, default=200); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        page = open_game(ctx, "eng", "fra", errors, "")
        run(page, SETUP, ["eng", "fra", 6])
        run(page, HELPERS)
        xy = run(page, ARENA)
        run(page, "((xy) => { window.ARENA_XY = xy; })", xy)
        check(xy is not None, "found open ground")
        N = a.n
        T = run(page, "({smin: TREB_ACC.scatterMin, smax: TREB_ACC.scatterMax, fr: TREB_ACC.friendly, R: DEFS.treb.splash, rng: DEFS.treb.rng, mn: DEFS.treb.minRng, atk: DEFS.treb.atk})")
        print("TREB_ACC:", T)
        check(T["smin"] == 1.2 and T["smax"] == 3.0 and T["fr"] == 1.0, "the numbers: scatter 1.2 .. 3.0 tiles, friendly 1.0")
        x0, y0 = xy
        mid = (T["rng"] + T["mn"]) / 2; S = T["smin"] + (T["smax"] - T["smin"]) * (mid - T["mn"]) / (T["rng"] - T["mn"]); R = T["R"]

        # damage() scales what a swordsman really loses (armour / siege bonus): measure it once with a stone landing dead centre
        K = run(page, """(() => { const [x0, y0] = ARENA_XY, u = __mk(0, 'treb', x0, y0), e = __mk(1, 'swords', x0 + 9, y0 + 3); u._tt = e._tt = 1; time += 30; spawnStone(u, e.x, e.y); const a = arrows[arrows.length - 1]; a.tx = e.x; a.ty = e.y; const h = e.hp; __fl([], 400);
          u.dead = e.dead = true; return (h - e.hp) / a.dmg; })()""")
        print("swordsman damage factor:", K)

        # -- 1. a lone enemy unit at mid range: where the stone lands, and how often it is hit
        run(page, "(() => { window.__trb = null; TREB_RNG.seed(1234); })")
        run(page, "(() => { const [x0, y0] = ARENA_XY; window.__trb = __mk(0, 'treb', x0, y0); window.__trb._tt = 1; })")
        lone = run(page, """(([n, d, R]) => { const [x0, y0] = ARENA_XY, t = __mk(1, 'swords', x0 + d, y0), u = window.__trb; t._tt = 1; const out = []; const hp0 = t.hp;
          for (let i = 0; i < n; i++) { const h = t.hp; time += 30; spawnStone(u, t.x, t.y); const a = arrows[arrows.length - 1]; const L = [a.tx, a.ty], dmg = a.dmg; __fl([], 400);
            out.push({dx: L[0] - t.x, dy: L[1] - t.y, loss: h - t.hp, dmg}); }
          t.dead = true; return out; })""", [N, mid, R])
        rmax = max((o["dx"] ** 2 + o["dy"] ** 2) ** 0.5 for o in lone)
        hit = [o for o in lone if o["loss"] > 0]; direct = [o for o in lone if o["loss"] >= 0.9 * K * o["dmg"]]; full = sum(o["loss"] for o in lone) / (N * K * lone[0]["dmg"])
        mean_r = sum((o["dx"] ** 2 + o["dy"] ** 2) ** 0.5 for o in lone) / N
        print(f"mid range {mid:.1f} tiles: scatter disc {S:.2f}; max landing offset {rmax:.2f}, mean {mean_r:.2f} (uniform disc: {S*2/3:.2f}); "
              f"the target takes damage in {len(hit)/N:.0%} of shots, a direct (>=90%) hit in {len(direct)/N:.0%}, mean damage {full:.0%} of one stone")
        check(rmax <= S + 1e-6, f"every landing point is inside the scatter disc ({rmax:.2f} <= {S:.2f})")
        check(abs(mean_r - S * 2 / 3) < 0.25, "the landing points fill the disc (uniform)")
        check(0.15 <= len(hit) / N <= 0.65, f"the intended unit is hit in a minority of shots ({len(hit)/N:.0%}); {len(direct)/N:.0%} direct")
        check(all(abs(o["loss"] - (K * o["dmg"] * (1 - 0.4 * (o["dx"] ** 2 + o["dy"] ** 2) ** 0.5 / R) if (o["dx"] ** 2 + o["dy"] ** 2) ** 0.5 <= R else 0)) < 1e-3 for o in lone),
              "damage = splash falloff from the REAL landing point (dmg x (1 - 0.4 d / R))")

        # -- 2. neighbours of the intended unit: the splash hits whoever is near the landing point, enemy and friendly, at the same damage
        nb = run(page, """(([n, d, R, K]) => { TREB_RNG.seed(77); const [x0, y0] = ARENA_XY, u = window.__trb; const T = [x0 + d, y0];
          const E = [[1.0, 0.2], [-0.8, 0.9], [0.3, -1.2]].map(o => __mk(1, 'swords', T[0] + o[0], T[1] + o[1])),
                F = [[-1.1, -0.4], [0.9, 0.9], [-0.2, 1.3]].map(o => __mk(0, 'swords', T[0] + o[0], T[1] + o[1])), tgt = __mk(1, 'swords', T[0], T[1]);
          const all = E.concat(F, [tgt]); all.forEach(x => x._tt = 1); let wrong = 0, ehit = 0, fhit = 0, fdmgOk = 0, fcount = 0, otherThanTarget = 0, targetHit = 0, shots = 0;
          for (let i = 0; i < n; i++) { const hp = all.map(x => x.hp); time += 30; spawnStone(u, T[0], T[1]); const a = arrows[arrows.length - 1], L = [a.tx, a.ty], dmg = a.dmg; __fl([], 400); shots++;
            let others = false;
            all.forEach((x, j) => { const dd = Math.hypot(x.x - L[0], x.y - L[1]), exp = dd <= R ? K * dmg * (1 - 0.4 * dd / R) : 0, got = hp[j] - x.hp;
              if (Math.abs(got - exp) > 1e-3) wrong++;
              if (got > 0) { if (x.team === 0) { fhit++; fcount++; if (Math.abs(got - exp) < 1e-3) fdmgOk++; } else ehit++; if (x !== tgt) others = true; else targetHit++; } });
            if (others) otherThanTarget++; }
          all.forEach(x => x.dead = true); return {wrong, ehit, fhit, fdmgOk, fcount, otherThanTarget, targetHit, shots}; })""", [N, mid, R, K])
        print("neighbours:", nb)
        check(nb["wrong"] == 0, "every unit within the splash of the landing point took exactly the falloff damage, none outside took any")
        check(nb["fhit"] > 20 and nb["fdmgOk"] == nb["fcount"], f"friendly units in the splash are hurt ({nb['fhit']} hits) at the same damage as an enemy would take")
        check(nb["ehit"] > 20 and nb["otherThanTarget"] > 0.5 * nb["shots"], f"a different nearby unit takes the hit in {nb['otherThanTarget']/nb['shots']:.0%} of shots")
        full = run(page, """(() => { const [x0, y0] = ARENA_XY, u = window.__trb, f = __mk(0, 'swords', x0 + 9, y0 + 3), e = __mk(1, 'swords', x0 + 9, y0 + 3); f._tt = e._tt = 1;
          const o = {tx: f.x, ty: f.y, x: f.x, y: f.y, px: f.x, py: f.y, kind: 'stone', src: u, team: 0, dmg: 40, R: DEFS.treb.splash, life: 5, dead: false, sp: 6, trav: 0, h0: 0, h1: 0, arc: 0, trail: []};
          const fh = f.hp, eh = e.hp; stoneLands(o); const r = [fh - f.hp, eh - e.hp]; f.dead = e.dead = true; return r; })()""")
        check(abs(full[0] - 40 * K) < 1e-6 and full[0] == full[1], f"a stone landing on a friend does the FULL damage, same as on an enemy ({full})")

        # -- 3. a building target: 200 of 200 stones hurt it; a friend beside it is hurt; a friend 5 tiles away never
        bset = run(page, """(([n]) => { const [x0, y0] = ARENA_XY, u = window.__trb; TREB_RNG.seed(4242);
          const b = mkBuilding(1, 'barracks', Math.round(x0 + 8), Math.round(y0 - 1), true); b.hp = b.maxhp = 1e9; const sz = b.size;
          const near = __mk(0, 'swords', b.tx - 0.4, b.ty + sz / 2), far = __mk(0, 'swords', b.tx + sz + 5.2, b.ty + sz / 2), inside = __mk(0, 'swords', b.tx + sz / 2, b.ty + sz / 2);
          [near, far, inside].forEach(x => x._tt = 1); let hit = 0, nearHit = 0, farHit = 0, insideHit = 0, offFoot = 0, dmgOk = 0; const dists = [];
          for (let i = 0; i < n; i++) { const h = b.hp, hn = near.hp, hf = far.hp, hi = inside.hp; time += 30; const c = closestPoint(b, u.x, u.y); spawnStone(u, c[0], c[1], b);
            const a = arrows[arrows.length - 1], L = [a.tx, a.ty]; const cc = closestPoint(b, L[0], L[1]); const od = Math.hypot(cc[0] - L[0], cc[1] - L[1]); dists.push(od); if (od > 0) offFoot++; __fl([], 400);
            if (b.hp < h) { hit++; if (Math.abs((h - b.hp) - a.dmg * DEFS.treb.bld) < 1e-3) dmgOk++; } if (near.hp < hn) nearHit++; if (far.hp < hf) farHit++; if (inside.hp < hi) insideHit++; }
          const r = {hit, nearHit, farHit, insideHit, offFoot, dmgOk, maxOff: Math.max(...dists), sz, n}; [near, far, inside].forEach(x => x.dead = true); b.dead = true; b.hp = 0; return r; })""", [N])
        print("building:", bset)
        check(bset["hit"] == N, f"the stone hits the building {bset['hit']}/{N} times")
        check(bset["dmgOk"] == N, "each stone does dmg x bld to it")
        check(bset["maxOff"] <= R, f"the landing point never ends further than the splash from the footprint ({bset['maxOff']:.2f})")
        check(bset["nearHit"] > 0, f"a friendly unit standing beside the building takes damage ({bset['nearHit']} of {N} shots)")
        check(bset["insideHit"] > 0, f"... as does one on its footprint ({bset['insideHit']} of {N})")
        check(bset["farHit"] == 0, f"a friendly unit 5 tiles away takes none ({bset['farHit']} of {N})")
        print(f"building: aim point on the wall, scatter pulled {bset['offFoot']} of {N} landings back to the footprint")

        # -- 4. friendly fire toast: once per fight, English + Spanish string, never from the other team
        tst = run(page, """(() => { const [x0, y0] = ARENA_XY, u = window.__trb; TREBACC.resetToast(); const box = document.getElementById('toasts'); box.innerHTML = '';
          const f = __mk(0, 'swords', x0 + 9, y0 + 4); f._tt = 1; const o = () => ({tx: f.x, ty: f.y, x: f.x, y: f.y, px: f.x, py: f.y, kind: 'stone', src: u, team: 0, dmg: 40, R: 1.3, life: 5, dead: false, sp: 6, trav: 0, h0: 0, h1: 0, arc: 0, trail: []});
          time += 100; stoneLands(o()); const first = [...box.children].map(d => d.textContent); time += 2; stoneLands(o()); const second = [...box.children].length;
          time += 60; const before = [...box.children].length; stoneLands(o()); const third = [...box.children].map(d => d.textContent); f.dead = true;
          return {first, second, third, es: window.ES['Friendly fire!']}; })()""")
        print("toast:", tst)
        check(tst["first"] == ["Friendly fire!"], "the first friendly hit shows the toast")
        check(tst["second"] == 1, "no second toast right after")
        check(tst["es"] == "¡Fuego amigo!", "Spanish string present")
        check(len(tst["third"]) >= 1, "the toast comes back in a later fight")

        # -- 5. the mangonel keeps its exact landing and half friendly damage; the treb never picks a friendly target
        mg = run(page, """(() => { const [x0, y0] = ARENA_XY; const m = __mk(0, 'mangonel', x0, y0); m._tt = 1; let off = 0; for (let i = 0; i < 100; i++) { spawnStone(m, x0 + 5, y0 + 1); const a = arrows[arrows.length - 1]; if (a.tx !== x0 + 5 || a.ty !== y0 + 1) off++; __fl([], 400); }
          const f = __mk(0, 'swords', x0 + 5, y0 + 1), e = __mk(1, 'swords', x0 + 5, y0 + 1); f._tt = e._tt = 1; const o = {tx: f.x, ty: f.y, x: f.x, y: f.y, px: f.x, py: f.y, kind: 'stone', src: m, team: 0, dmg: 30, R: 1.0, life: 5, dead: false, sp: 4, trav: 0, h0: 0, h1: 0, arc: 0, trail: []};
          const h = f.hp; stoneLands(o); const loss = h - f.hp, eloss = h - e.hp; f.dead = e.dead = m.dead = true; return {off, loss, eloss}; })()""")
        print("mangonel:", mg)
        check(mg["off"] == 0 and mg["loss"] > 0 and abs(mg["loss"] - 0.5 * mg["eloss"]) < 1e-6, "the mangonel still lands exactly on its aim point and its own side takes half")
        tg = run(page, """(() => { const [x0, y0] = ARENA_XY; window.__trb.dead = true; const u = __mk(0, 'treb', x0, y0); u._tt = 1; const mine = [__mk(0, 'swords', x0 + 8, y0), __mk(0, 'swords', x0 + 9, y0 + 1)]; mine.forEach(x => x._tt = 1);
          const bd = mkBuilding(0, 'barracks', Math.round(x0 + 8), Math.round(y0 - 6), true); u.acqT = 0; time += 5; const r = trebTarget(u); mine.forEach(x => x.dead = true); bd.dead = true; u.dead = true; return r === null ? null : r.team; })()""")
        check(tg is None, "a trebuchet with only friendly units and buildings in reach picks nothing")

        # -- 6. the whole pipeline: a trebuchet ordered at an enemy building shells it
        pipe = run(page, """(() => { const [x0, y0] = ARENA_XY; for (const u of units) if (!u._tt && u.team !== 0) u.dead = true; TREB_RNG.seed(5); paused = false;
          const u = mkUnit(0, 'treb', x0, y0); const b = mkBuilding(1, 'barracks', Math.round(x0 + 11), Math.round(y0 - 1), true); b.hp = b.maxhp = 1e6; u.order = {type: 'attack', target: b}; window.__pipe = [u.id, b.id, TREB.shots]; return window.__pipe; })()""")
        run(page, STEP, 40)
        pp = run(page, "(() => { const [uid, bid, s0] = window.__pipe; const b = buildings.find(x => x.id === bid), u = units.find(x => x.id === uid); return {bhp: b.hp, shots: TREB.shots - s0, udead: u ? !!u.dead : true}; })()")
        print("pipeline:", pp)
        check(pp["shots"] >= 2 and pp["bhp"] < 1e6, f"an ordered trebuchet fires and hurts the building ({pp['shots']} stones)")

        # -- 7. "trebs should outrange bombards by 2 tiles": the gap holds for every civ, every age, with every range tech researched
        gap = run(page, """(() => { const out = {min: 1e9, capped: [], rows: 0, base: [DEFS.treb.rng, DEFS.cannon.rng]}; const old = [TEAM_CIV[0], AGE[0]];
          const civs = Object.keys(CIV).filter(k => k !== '_all'); const techs = (window.PE_IMP && PE_IMP.TECH) ? Object.keys(PE_IMP.TECH) : [];
          for (const tech of [0, 1]) { if (tech) { try { PE_IMP.merge(techs.length ? techs : ['warwolf', 'onager', 'yeomen', 'ballistics', 'imperial_castle']); } catch (e) {} }
            for (const c of civs) for (let age = 1; age <= 4; age++) { TEAM_CIV[0] = c; AGE[0] = age;
              const t = {type: 'treb', team: 0, x: 0, y: 0}, b = {type: 'cannon', team: 0, x: 0, y: 0}; const rt = urng(t), rb = urng(b); out.rows++; out.min = Math.min(out.min, rt - rb);
              const raw = DEFS.cannon.rng + (GUNACC.artAdd ? GUNACC.artAdd(b, 'rng') : 0) + PE_IMP.dRng(b); if (raw > rb + 1e-9 && !out.capped.includes(c)) out.capped.push(c); } }
          try { PE_IMP.reset(); } catch (e) {} TEAM_CIV[0] = old[0]; AGE[0] = old[1]; return out; })()""")
        print("range gap:", gap)
        check(gap["base"] == [16, 14], f"base ranges: trebuchet 16, Bombard 14 ({gap['base']})")
        check(gap["rows"] >= 8 and gap["min"] >= 2 - 1e-9, f"the trebuchet outranges the Bombard by at least 2 in every civ x age x tech case ({gap['rows']} cases, smallest gap {gap['min']})")
        print("civs whose Bombard hits the cap:", gap["capped"])
        check(gap["capped"] == ["fra"], "only France's Bombard (+1 artillery bonus) reaches the cap")

        br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print(f"\n{'FAILED: ' + str(len(fails)) if fails else 'ALL PASS'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
