#!/usr/bin/env python3
"""Point-blank gun accuracy (gunacc.js; docs/OVERWORLD_DESIGN.md "Gun accuracy"). Headless Chromium against file://, seeded GUN_RNG.
    python3 tests/test_gun_pointblank.py [--browser chromium|webkit] [--n 400]

Two rules, both checked here:
  1. A gun FIRES at point blank. The hand guns never had a minimum range, so they always fired on a target standing on the gunner.
     The Bombard did not: siegeCombat() and the attack-ground case backed it away from anything inside DEFS.cannon.minRng
     (2.5 tiles) and it never fired; trebTarget() also refused to acquire a target closer than 2.9 tiles.
  2. A gun HITS at close range, 100 percent, inside T.pbAt (2 tiles, the owner's "one or two tiles away"), whatever the
     target is doing. Outside that radius the old model applies (base at zero distance falling to 60 percent of base at
     max range), so misses still happen there and the far-range numbers do not move.
Also checks that the Bombard does not retreat, and that the lobbed trebuchet keeps its minimum range. No page errors.
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import run, SETUP, open_game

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
  window.__pb = (team, type, x, y) => { const u = mkUnit(team, type, x, y); u.hp = u.maxhp = 1e9; u.hold = false; return u; };
  window.__fly = (steps) => { const dt = 1 / 30;
    for (let s = 0; s < (steps || 240); s++) {
      for (const a of arrows) updArrow(a, dt);
      arrows = arrows.filter(a => !a.dead);
      if (!arrows.length) break; }
    arrows = []; };
  return true; })()"""

# n shots of a hand gun at a lone target `d` tiles away; the target's hp is the hit count (seeded)
GUN_POINT = """(([type, d, n, seed, civ]) => {
  const [x0, y0] = ARENA_XY; TEAM_CIV[0] = civ; GUN_RNG.seed(seed);
  const u = __pb(0, type, x0, y0), t = __pb(1, 'swords', x0 + d, y0), base = GUNACC.gunBase(type, civ, DEFS[type]);
  let hits = 0;
  for (let i = 0; i < n; i++) { const h = t.hp; time += 1; GUNACC.fire(u, t); __fly(); if (t.hp < h) hits++; }
  const model = GUNACC.accuracy({ base: base, dist: d, rng: urng(u), pb: GUNACC.T.pbAt });
  u.dead = t.dead = true; arrows = []; return { hits, n, rate: hits / n, base, model };
})"""

# the real update loop: hand gunners ordered onto a target inside 1 tile
GUN_GAME = """(([d, n, seed]) => {
  const [x0, y0] = ARENA_XY; GUN_RNG.seed(seed); TEAM_CIV[0] = 'spa';
  const g = [], t = __pb(1, 'swords', x0 + d, y0);
  for (let i = 0; i < n; i++) { const u = __pb(0, 'mhc', x0, y0 + (i - (n - 1) / 2) * 0.35); u.cd = 0; u.order = { type: 'attack', target: t }; g.push(u); }
  const S = GUNACC.stats, s0 = S.shots, hp0 = t.hp, p0 = g.map(u => [u.x, u.y]);
  for (let i = 0; i < 300; i++) { time += 1 / 30; update(1 / 30); }
  const out = { shots: S.shots - s0, dmg: hp0 - t.hp, mv: Math.max(...g.map((u, j) => Math.hypot(u.x - p0[j][0], u.y - p0[j][1]))) };
  g.concat([t]).forEach(u => u.dead = true); arrows = []; return out;
})"""

# the Bombard's own accuracy decision at `d`: n shots through spawnCannon (cshots / cmiss)
ART_MODEL = """(([d, n, seed, civ]) => {
  const [x0, y0] = ARENA_XY; TEAM_CIV[0] = civ; GUN_RNG.seed(seed);
  const u = __pb(0, 'cannon', x0, y0), S = GUNACC.stats, c0 = S.cshots || 0, m0 = S.cmiss || 0;
  for (let i = 0; i < n; i++) spawnCannon(u, x0 + d, y0);
  const out = { shots: (S.cshots || 0) - c0, miss: (S.cmiss || 0) - m0, base: GUNACC.artBase(civ),
    model: GUNACC.accuracy({ base: GUNACC.artBase(civ), dist: d, rng: urng(u), far: GUNACC.T.artFar, pb: GUNACC.T.pbAt }) };
  u.dead = true; arrows = []; return out;
})"""

# the real update loop: a Bombard ordered onto a unit or a ground spot inside its old minimum range
CANNON_GAME = """(([d, seed, ground]) => {
  const [x0, y0] = ARENA_XY; GUN_RNG.seed(seed); TEAM_CIV[0] = 'spa';
  const u = __pb(0, 'cannon', x0, y0), t = __pb(1, 'swords', x0 + d, y0); u.cd = 0;
  u.order = ground ? { type: 'agnd', x: x0 + d, y: y0 } : { type: 'attack', target: t };
  const S = GUNACC.stats, c0 = S.cshots || 0, hp0 = t.hp, p0 = [u.x, u.y];
  for (let i = 0; i < 600; i++) { time += 1 / 30; update(1 / 30); }
  const out = { shots: (S.cshots || 0) - c0, dmg: hp0 - t.hp, mv: Math.hypot(u.x - p0[0], u.y - p0[1]) };
  u.dead = t.dead = true; arrows = []; return out;
})"""

# the owner's case in the real update loop: a gunner ordered onto a target 1-2 tiles away. The target holds its
# ground (peace: no sighting of its own; stand: the game's Stand Ground rule refuses a return-fire chase), so the
# distance under test is the distance that stays; `tmv` proves it did not walk.
BAND_GAME = """(([type, d, secs, civ]) => {
  const [x0, y0] = ARENA_XY; GUN_RNG.seed(4); TEAM_CIV[0] = civ;
  const u = __pb(0, type, x0, y0), t = __pb(1, 'swords', x0 + d, y0); t.peace = true; t.stance = 'stand'; u.cd = 0;
  u.order = { type: 'attack', target: t };
  const S = GUNACC.stats, s0 = S.shots, h0 = S.hits, c0 = S.cshots || 0, hp0 = t.hp, p0 = [u.x, u.y], t0 = [t.x, t.y];
  for (let i = 0; i < secs * 30; i++) {
    for (const o of units) if (o !== u && o !== t) o.dead = true;   /* a clean duel: no stray AI man takes over the order */
    time += 1 / 30; update(1 / 30); }
  const out = { type, d, shots: type === 'cannon' ? (S.cshots || 0) - c0 : S.shots - s0, hits: S.hits - h0,
    dmg: hp0 - t.hp, moved: Math.hypot(u.x - p0[0], u.y - p0[1]), tmv: Math.hypot(t.x - t0[0], t.y - t0[1]),
    dist: Math.hypot(t.x - u.x, t.y - u.y) };
  u.dead = t.dead = true; arrows = []; return out;
})"""

# the lobbed trebuchet keeps its minimum range: it still backs away inside 4 tiles and never fires
TREB_BACKOFF = """(([d, seed]) => {
  const [x0, y0] = ARENA_XY; GUN_RNG.seed(seed);
  const u = __pb(0, 'treb', x0, y0), t = __pb(1, 'swords', x0 + d, y0); u.cd = 0; u.order = { type: 'attack', target: t };
  const hp0 = t.hp, p0 = [u.x, u.y];
  for (let i = 0; i < 300; i++) { time += 1 / 30; update(1 / 30); }
  const out = { dmg: hp0 - t.hp, mv: Math.hypot(u.x - p0[0], u.y - p0[1]) };
  u.dead = t.dead = true; arrows = []; return out;
})"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="chromium"); ap.add_argument("--n", type=int, default=400); a = ap.parse_args()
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

        # -- the hand gun (Spain's Conquistador): a sure hit everywhere inside the arm's-length radius
        for d in (0.1, 0.6, 1.0, 1.4, 1.7, 2.0):
            g = run(page, GUN_POINT, ["mhc", d, N, 11, "spa"])
            print(f"hand cannon at {d} tiles: {g['hits']}/{g['n']} = {g['rate']:.3f}, base {g['base']:.3f}, model {g['model']:.3f}")
            check(g["hits"] == g["n"], f"hand gun HITS every shot at point blank ({g['hits']}/{g['n']} at {d} tiles)")
            check(g["model"] == 1, f"the model itself says 1.0 inside the radius ({g['model']} at {d} tiles)")
        # -- and the guarantee ends at the radius: a step outside it, misses come back at the old rate
        for d in (2.1, 3.0):
            g = run(page, GUN_POINT, ["mhc", d, N, 11, "spa"])
            print(f"hand cannon just outside point blank at {d} tiles: {g['hits']}/{g['n']} = {g['rate']:.3f}, model {g['model']:.3f}")
            check(g["hits"] < g["n"], f"the guarantee stops at the radius ({g['hits']}/{g['n']} at {d} tiles)")
            check(abs(g["rate"] - g["model"]) <= 0.06, f"outside the radius the old model holds at {d} ({g['rate']:.2f} vs {g['model']:.2f})")
        # -- the owner's case: ordered onto a target 1-2 tiles away, in the real update loop, every family lands
        for typ, civ, secs in (("hcn", "hre", 16), ("mhc", "spa", 16), ("arquebusier", "spa", 16), ("cannon", "spa", 26)):
            for d in (1.0, 1.5, 2.0):
                b = run(page, BAND_GAME, [typ, d, secs, civ])
                print(f"{typ} ordered at a unit {d} tiles away:", b)
                check(b["shots"] >= 2, f"{typ} fires at {d} tiles ({b['shots']} shots)")
                check(b["dmg"] > 0, f"{typ} at {d} tiles deals damage ({b['dmg']:.1f})")
                check(b["tmv"] < 0.05 and b["dist"] <= d + 1e-6, f"{typ}: the target held the distance ({b['tmv']:.2f} tiles moved, ends {b['dist']:.3f} away)")
                if typ != "cannon":
                    check(b["hits"] == b["shots"], f"{typ} lands every shot at {d} tiles ({b['hits']}/{b['shots']})")
        gg = run(page, GUN_GAME, [0.6, 6, 7])
        print("hand guns in the update loop at 0.6 tiles:", gg)
        check(gg["shots"] >= 10 and gg["dmg"] > 0, f"the game fires and connects at point-blank ({gg['shots']} shots, {gg['dmg']:.0f} damage)")
        check(gg["mv"] < 0.5, f"the gunners do not back away ({gg['mv']:.2f} tiles)")

        # -- the Bombard: its accuracy decision inside the radius
        for d in (0.3, 0.5, 1.0, 1.4, 1.7, 2.0):
            b = run(page, ART_MODEL, [d, N, 9, "spa"])
            rate = 1 - b["miss"] / b["shots"]
            print(f"Bombard at {d} tiles: {rate:.3f} hits of the shot decision (base {b['base']:.3f}, model {b['model']:.3f})")
            check(b["miss"] == 0, f"the Bombard never misses at point blank ({b['miss']} misses of {b['shots']} at {d} tiles)")
            check(b["model"] == 1, f"the Bombard's model says 1.0 inside the radius ({b['model']} at {d} tiles)")
        # -- and it misses again just outside it
        for d in (2.2, 3.0):
            b = run(page, ART_MODEL, [d, N, 9, "spa"])
            rate = 1 - b["miss"] / b["shots"]
            print(f"Bombard just outside point blank at {d} tiles: {rate:.3f} (model {b['model']:.3f})")
            check(b["miss"] > 0, f"the Bombard's guarantee stops at the radius ({b['miss']} misses of {b['shots']} at {d} tiles)")
            check(abs(rate - b["model"]) <= 0.06, f"outside the radius the old artillery model holds at {d} ({rate:.2f} vs {b['model']:.2f})")
        # -- and in the update loop, on a unit at 1 tile and 0.3 tiles, and on ground at 0.8
        for d in (1.0, 0.3, 0.05):
            bg = run(page, CANNON_GAME, [d, 9, False])
            print(f"Bombard ordered at a unit {d} tiles away:", bg)
            check(bg["shots"] >= 2 and bg["dmg"] > 0, f"the Bombard fires and hits at {d} tiles ({bg['shots']} shots, {bg['dmg']:.0f} damage)")
            check(bg["mv"] < 0.5, f"the Bombard does not retreat at {d} tiles ({bg['mv']:.2f} tiles)")
        ba = run(page, CANNON_GAME, [0.8, 9, True])
        print("Bombard attack-ground at 0.8 tiles:", ba)
        check(ba["shots"] >= 2, f"the Bombard fires at attack-ground inside its old minimum range ({ba['shots']} shots)")
        check(ba["mv"] < 0.5, f"attack-ground does not retreat either ({ba['mv']:.2f} tiles)")

        # -- the lobbed trebuchet still cannot shoot its own feet
        tr = run(page, TREB_BACKOFF, [1.0, 9])
        print("trebuchet at 1.0 tiles:", tr)
        check(tr["mv"] > 1 and tr["dmg"] == 0, f"the trebuchet still backs away inside its minimum range ({tr['mv']:.2f} tiles, {tr['dmg']:.0f} damage)")

        page.close(); br.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
