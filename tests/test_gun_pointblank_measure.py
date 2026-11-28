#!/usr/bin/env python3
"""MEASURE the point-blank gun accuracy of gunacc.js (docs/UNFINISHED.md B1).

    python3 tests/test_gun_pointblank_measure.py [--browser chromium|webkit] [--n 2000]

Every gunpowder unit in DEFS (mhc, hcn, arquebusier, arc) and the Bombard (cannon) fires at a lone
stationary swordsman at 0, 1, 2 and 3 tiles. Each cell is run twice: with T.pbAt as shipped (2) and
with T.pbAt forced to 0, so the table shows what the radius buys.

Per cell this reports: shots, the accuracy ROLL hits (GUNACC.stats.hits / cshots), the roll rate,
the model's own accuracy() output for the same inputs, the shots that physically removed hp from
the target, the mean / max damage of a roll hit, and how many roll-misses still connected (a miss
is a lane ball, by design).

The RNG is GUN_RNG.seed(), the same hook tests/test_gun_accuracy.py and tests/test_gun_lockstep_hash.py
use. A cell at 3 tiles is repeated with the same seed and must reproduce its hit/miss and damage
sequence exactly; a second seed must not. A two-page PE_MP check then proves the real multiplayer
path (Math.random swapped for mp-core's PCG32) gives both seats the same sequence.

The hard assertion is the owner's rule: at 0 tiles a gun hits every time. If that fails, the test
reports the number and fails; it does not weaken the assertion.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try:
    import sys as _s, pathlib as _p
    _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / "tests" / "pw_common.py").exists()) / "tests"))
    import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception:
    print("WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked", file=sys.stderr)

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
  window.__pb = (team, type, x, y) => { const u = mkUnit(team, type, x, y); u.hp = u.maxhp = 1e9; u.hold = true; u.cd = 1e12; u.order = { type: 'idle' }; return u; };
  window.__fly = (steps) => { const dt = 1 / 30;
    for (let s = 0; s < (steps || 240); s++) {
      for (const a of arrows) updArrow(a, dt);
      arrows = arrows.filter(a => !a.dead);
      if (!arrows.length) break; }
    arrows = [];
    if (typeof parts !== 'undefined') parts.length = 0;
    if (typeof texts !== 'undefined') texts.length = 0; };
  return true; })()"""

# One cell: n shots at range d, with T.pbAt forced to `pb`. `roll` is the model's own hit decision
# (GUNACC.stats.hits for a hand gun, cshots/cmiss for the Bombard); `dmg` is what the target lost.
CELL = """(([type, civ, d, n, seed, pb]) => {
  const [x0, y0] = ARENA_XY; TEAM_CIV[0] = civ;
  const oldPB = GUNACC.T.pbAt; GUNACC.T.pbAt = pb;
  try {
    const u = __pb(0, type, x0, y0), t = __pb(1, 'swords', x0 + d, y0);
    const isCannon = type === 'cannon';
    const base = isCannon ? GUNACC.artBase(civ) : GUNACC.gunBase(type, civ, DEFS[type]);
    const model = GUNACC.accuracy(isCannon
      ? { base: base, dist: d, rng: urng(u), far: GUNACC.T.artFar, pb: GUNACC.T.pbAt }
      : { base: base, dist: d, rng: urng(u), pb: GUNACC.T.pbAt });
    const real = isCannon ? null : GUNACC.gunAcc(u, t, d);
    GUN_RNG.seed(seed);
    const out = { type: type, civ: civ, d: d, pb: pb, n: n, base: base, model: model, real: real,
                  roll: 0, rollSeq: [], dmgSeq: [], dmgShots: 0, dmgSum: 0, dmgMax: 0, missDmg: 0, lostOnHit: 0 };
    for (let i = 0; i < n; i++) {
      time += 1;
      const hp0 = t.hp;
      let hit;
      if (isCannon) {
        const c0 = GUNACC.stats.cshots || 0, m0 = GUNACC.stats.cmiss || 0;
        spawnCannon(u, x0 + d, y0);
        hit = ((GUNACC.stats.cshots || 0) - c0) === 1 && ((GUNACC.stats.cmiss || 0) - m0) === 0;
      } else {
        const h0 = GUNACC.stats.hits, m0 = GUNACC.stats.miss;
        GUNACC.fire(u, t);
        hit = (GUNACC.stats.hits - h0) === 1 && (GUNACC.stats.miss - m0) === 0;
      }
      out.rollSeq.push(hit ? 1 : 0);
      if (hit) out.roll++;
      __fly();
      const dd = hp0 - t.hp;
      out.dmgSeq.push(dd);
      if (dd > 0) {
        out.dmgShots++; out.dmgSum += dd; if (dd > out.dmgMax) out.dmgMax = dd;
        if (!hit) out.missDmg++;
      } else if (hit) out.lostOnHit++;
    }
    u.dead = t.dead = true; arrows = [];
    return out;
  } finally { GUNACC.T.pbAt = oldPB; }
})"""

MP_INIT = """(([seat, seed]) => PE_MP.load().then(() => {
  PE_MP.init({ seat: seat, seats: 2, seed: seed, seedHi: 0, delay: 2, tpt: 2, hashEvery: 10, send: function () {} });
  PE_MP.on = false; PE_MP.hold = true;
  return { testSeed: !!GUN_RNG.f, rnd: typeof window.rnd, calls0: PE_MP.X.mp_rng_calls() };
}))"""

# n hand-gun shots inside PE_MP.sim so Math.random is mp-core's PCG32. Records the per-shot decision
# and the GUN_RNG draw count per shot (shotRoll must draw exactly 3, hit or miss).
MP_SEQ = """(([n, d, seed]) => {
  const [x0, y0] = ARENA_XY; TEAM_CIV[0] = 'spa';
  const u = __pb(0, 'mhc', x0, y0), t = __pb(1, 'swords', x0 + d, y0);
  const out = { seq: [], strides: [], calls: [0, 0] };
  const orig = GUN_RNG.next; let draws = 0;
  GUN_RNG.next = function () { draws++; return orig.call(GUN_RNG); };
  try {
    PE_MP.sim(() => {
      out.calls[0] = PE_MP.X.mp_rng_calls();
      for (let i = 0; i < n; i++) {
        time += 1; arrows = [];
        const at = draws, h0 = GUNACC.stats.hits, m0 = GUNACC.stats.miss;
        GUNACC.fire(u, t);
        out.strides.push(draws - at);
        out.seq.push((GUNACC.stats.hits - h0) === 1 && (GUNACC.stats.miss - m0) === 0 ? 1 : 0);
      }
      out.calls[1] = PE_MP.X.mp_rng_calls();
    });
  } finally { GUN_RNG.next = orig; }
  out.total = out.calls[1] - out.calls[0];
  u.dead = t.dead = true; arrows = [];
  return out;
})"""

UNITS = [
    ("mhc", "spa", "Conquistador"),
    ("hcn", "hre", "Hand Cannoneer"),
    ("arquebusier", "spa", "Arquebusier"),
    ("arc", "por", "Arcabuzeiro"),
    ("cannon", "fra", "Bombard"),
]
RANGES = (0, 1, 2, 3)
SEED = 20261128
SEED2 = 20261129
MP_SEED = 20261126


def pct(x):
    return "%.1f%%" % (100.0 * x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="chromium")
    ap.add_argument("--n", type=int, default=2000)
    a = ap.parse_args()
    errors, fails = [], []
    results = {}

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        page = open_game(ctx, "spa", "fra", errors)
        run(page, SETUP, ["spa", "fra", 6])
        run(page, HELPERS)
        xy = run(page, ARENA)
        run(page, "((xy) => { window.ARENA_XY = xy; })", xy)
        check(xy is not None, "found open ground")

        # Every DEFS row with gun:true must be on the list, and the Bombard must exist.
        have = run(page, "(() => Object.keys(DEFS).filter(k => DEFS[k] && DEFS[k].gun))()")
        print("DEFS rows with gun:true:", have)
        for typ, _civ, _name in UNITS:
            check(run(page, "((t) => !!DEFS[t])", typ), f"DEFS.{typ} exists")
        check(set(have) == {"mhc", "hcn", "arquebusier", "arc"},
              f"the four hand-gun DEFS rows are covered ({have})")

        def cell(typ, civ, d, pb, n, seed):
            return run(page, CELL, [typ, civ, d, n, seed, pb])

        # ---------------------------------------------------------------- the measured matrix
        for typ, civ, name in UNITS:
            for pb in (2, 0):
                for d in RANGES:
                    r = cell(typ, civ, d, pb, a.n, SEED)
                    results[(typ, civ, d, pb)] = r
                    print(f"measured {name:14s} {civ} d={d} pb={pb}: "
                          f"roll {r['roll']}/{r['n']} model {r['model']:.3f} real {r['real'] if r['real'] is None else round(r['real'], 3)} "
                          f"dmg-shots {r['dmgShots']} mean {r['dmgSum'] / max(1, r['dmgShots']):.2f} max {r['dmgMax']:.2f} "
                          f"roll-miss-that-hit {r['missDmg']}")
                    # the model these shots were fired at, read through the real accuracy()/gunAcc()
                    check(abs(r["roll"] / r["n"] - r["model"]) <= 0.035,
                          f"{name} {d}t pb={pb}: measured rate {r['roll'] / r['n']:.3f} matches the model {r['model']:.3f}")
                    if r["real"] is not None:
                        check(abs(r["real"] - r["model"]) < 1e-12,
                              f"{name} {d}t pb={pb}: gunAcc() is the accuracy() value ({r['real']:.3f})")
                    check(r["lostOnHit"] == 0,
                          f"{name} {d}t pb={pb}: every roll hit removes hp ({r['lostOnHit']} lost)")

        # The owner's property: at 0 tiles a gun hits EVERY time, for every unit.
        for typ, civ, name in UNITS:
            r = results[(typ, civ, 0, 2)]
            check(r["roll"] == r["n"], f"POINT BLANK: {name} at 0 tiles hits every shot ({r['roll']}/{r['n']})")
            for d in (1, 2):
                r = results[(typ, civ, d, 2)]
                check(r["roll"] == r["n"], f"inside the 2-tile radius: {name} at {d} tiles hits every shot ({r['roll']}/{r['n']})")
            r = results[(typ, civ, 3, 2)]
            check(r["roll"] < r["n"], f"outside the radius: {name} at 3 tiles can miss ({r['roll']}/{r['n']})")

        # Forcing the radius to 0 restores the base rate at 0 tiles and leaves 3 tiles untouched.
        for typ, civ, name in UNITS:
            r0 = results[(typ, civ, 0, 0)]
            check(r0["roll"] < r0["n"],
                  f"pb=0: {name} at 0 tiles misses some ({r0['roll']}/{r0['n']}, base {r0['base']:.2f})")
            check(abs(r0["roll"] / r0["n"] - r0["base"]) <= 0.035,
                  f"pb=0: {name} at 0 tiles is the civ base ({r0['roll'] / r0['n']:.3f} vs {r0['base']:.3f})")
            check(results[(typ, civ, 3, 2)]["rollSeq"] == results[(typ, civ, 3, 0)]["rollSeq"],
                  f"pb=2 and pb=0 give the identical 3-tile roll sequence for {name}")
            check(results[(typ, civ, 3, 2)]["dmgSeq"] == results[(typ, civ, 3, 0)]["dmgSeq"],
                  f"... and the identical 3-tile damage sequence for {name}")

        # Determinism: same seed + same shot list twice; a different seed differs.
        rep1 = cell("mhc", "spa", 3, 2, a.n, SEED)
        rep2 = cell("mhc", "spa", 3, 2, a.n, SEED)
        check(rep1["rollSeq"] == rep2["rollSeq"] and rep1["dmgSeq"] == rep2["dmgSeq"],
              "same seed and shot list reproduce the Conquistador's hit/miss and damage sequence exactly")
        rep3 = cell("mhc", "spa", 3, 2, a.n, SEED2)
        check(rep3["rollSeq"] != rep1["rollSeq"], "a different seed produces a different hit/miss sequence")
        dr = abs(rep3["roll"] / rep3["n"] - rep1["roll"] / rep1["n"])
        print(f"seed stability at 3 tiles: {rep1['roll']}/{rep1['n']} vs {rep3['roll']}/{rep3['n']} (difference {pct(dr)})")
        check(dr <= 0.03, f"the 3-tile rate is stable across seeds ({pct(dr)} apart)")

        # Portugal's civ bonus: the far number moves, the 0-tile number does not.
        spa3 = results[("mhc", "spa", 3, 2)]
        por3 = cell("mhc", "por", 3, 2, a.n, SEED)
        por0 = cell("mhc", "por", 0, 2, a.n, SEED)
        print(f"Portugal bonus: mhc 3t spa {spa3['roll']}/{spa3['n']} ({spa3['model']:.3f}) vs por {por3['roll']}/{por3['n']} ({por3['model']:.3f}); "
              f"0t por {por0['roll']}/{por0['n']} ({por0['model']:.3f})")
        check(por3["model"] > spa3["model"] + 0.10,
              f"Portugal's bonus raises the far-range model ({spa3['model']:.3f} -> {por3['model']:.3f})")
        check(por3["roll"] > spa3["roll"],
              f"Portugal's bonus raises the measured 3-tile hits ({spa3['roll']} -> {por3['roll']})")
        check(por0["roll"] == por0["n"] and results[("mhc", "spa", 0, 2)]["roll"] == a.n,
              f"the 0-tile number is 100% under both civs (por {por0['roll']}/{por0['n']}, spa {a.n}/{a.n})")
        check(abs(por3["roll"] / por3["n"] - por3["model"]) <= 0.035,
              f"Portugal's measured far rate matches its table value ({por3['roll'] / por3['n']:.3f} vs {por3['model']:.3f})")

        # Multiplayer determinism: two fresh pages, the real PE_MP.init seed, the same shot list.
        page0 = open_game(ctx, "spa", "fra", errors)
        run(page0, SETUP, ["spa", "fra", 6])
        run(page0, HELPERS)
        xy0 = run(page0, ARENA)
        run(page0, "((xy) => { window.ARENA_XY = xy; })", xy0)
        page1 = open_game(ctx, "spa", "fra", errors)
        run(page1, SETUP, ["spa", "fra", 6])
        run(page1, HELPERS)
        xy1 = run(page1, ARENA)
        run(page1, "((xy) => { window.ARENA_XY = xy; })", xy1)
        st0 = run(page0, MP_INIT, [0, MP_SEED])
        st1 = run(page1, MP_INIT, [1, MP_SEED])
        print("MP seats:", st0, st1)
        check(st0["testSeed"] is False and st1["testSeed"] is False and st0["rnd"] == "undefined" and st1["rnd"] == "undefined",
              "both MP seats run on the match-seeded mp-core stream (no test seed, no window.rnd)")
        m0 = run(page0, MP_SEQ, [64, 3.0, MP_SEED])
        m1 = run(page1, MP_SEQ, [64, 3.0, MP_SEED])
        print(f"MP seq seat0: hits {sum(m0['seq'])}/64 strides {sorted(set(m0['strides']))} core calls {m0['total']}")
        print(f"MP seq seat1: hits {sum(m1['seq'])}/64 strides {sorted(set(m1['strides']))} core calls {m1['total']}")
        check(m0["seq"] == m1["seq"], "two MP seats with the same match seed produce the same 64-shot hit/miss sequence")
        check(0 in m0["seq"] and 1 in m0["seq"], "the MP sequence contains both hits and misses")
        check(set(m0["strides"]) == {3}, f"every shot draws exactly 3 GUN_RNG values, hit or miss ({sorted(set(m0['strides']))})")
        check(m0["total"] > 0 and m1["total"] > 0, "the draws ran through mp-core's PCG32 (mp_rng_calls advanced)")

        # ---------------------------------------------------------------- the table
        print("\n| unit | civ | tiles | pbAt | shots | roll hits | roll rate | model | dmg hits | dmg rate | mean dmg | max dmg | roll-miss that hit |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for typ, civ, name in UNITS:
            for d in RANGES:
                for pb in (2, 0):
                    r = results[(typ, civ, d, pb)]
                    print(f"| {name} | {civ} | {d} | {pb} | {r['n']} | {r['roll']} | {pct(r['roll'] / r['n'])} | "
                          f"{r['model']:.3f} | {r['dmgShots']} | {pct(r['dmgShots'] / r['n'])} | "
                          f"{r['dmgSum'] / max(1, r['dmgShots']):.2f} | {r['dmgMax']:.2f} | {r['missDmg']} |")

        page0.close(); page1.close(); page.close(); br.close()

    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
