#!/usr/bin/env python3
"""Two-seat GUN_RNG determinism for lockstep multiplayer (ios/WebGame/gunacc.js + mp.js/mp-core).
    python3 tests/test_gun_lockstep_hash.py [--browser chromium] [--guest-browser webkit] [--n 32]

What this proves. Two independent fresh game pages, one seat 0 and one seat 1, are started through the
real match path PE_MP.init({seed}) (which calls mp_rng_seed on the mp-core PCG32). The same scripted
sequence of shots is run inside PE_MP.sim(), where mp.js swaps Math.random for X.mp_rand. Both pages must
produce:
  * the same raw GUN_RNG stream (every value, in order),
  * the same hit/miss outcome for every shot, with at least one hit and one miss in the sequence,
  * the same number of GUN_RNG draws for every shot, whether it hit or missed.
Every GUN_RNG draw must also show up in X.mp_rng_calls(), which MP.hash() hashes: that is the lockstep
evidence, not just a same-seed replay. A third run on a different match seed must produce a different
stream, proving the values come from the match seed rather than from native Math.random.

Limit. These are two independent pages driven directly, not two seats exchanging TURN packets through the
relay. It does not exercise relay ordering, packet loss, snapshot resume, or the full update() loop. It does
exercise the real match seeding, the real Math.random substitution, GUNACC.fire, and GUNACC.cannon. The
full two-seat turn harness remains tests/test_mp_lockstep.py.

The draw-count check is the regression: before the fix a hit cost 1 draw and a miss cost 3, so the stride
set was {1, 3}. On the fixed file every shot costs exactly 3.
"""
import argparse, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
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
  return true; })()"""

# PE_MP.init is the real match start: it calls X.mp_rng_seed(seed, seedHi). PE_MP.on is then turned off so
# the page's requestAnimationFrame loop does not also step; PE_MP.sim still swaps Math.random for X.mp_rand.
INIT = """(([seat, seed]) => PE_MP.load().then(() => {
  PE_MP.init({ seat: seat, seats: 2, seed: seed, seedHi: 0, delay: 2, tpt: 2, hashEvery: 10, send: function () {} });
  PE_MP.on = false; PE_MP.hold = true;
  return { on: PE_MP.on, seeded: !GUN_RNG.f, calls: PE_MP.X.mp_rng_calls(), rnd: typeof window.rnd };
}))"""

# n shots from one gunner or one Bombard, all inside one PE_MP.sim() so Math.random is X.mp_rand.
# GUN_RNG.next is wrapped to record the raw stream and the per-shot draw count.
SEQ = """(([n, dist, kind]) => {
  const [x0, y0] = ARENA_XY; TEAM_CIV[0] = 'spa';
  const u = __pb(0, kind === 'cannon' ? 'cannon' : 'mhc', x0, y0);
  const t = __pb(1, 'swords', x0 + dist, y0);
  const out = { draws: [], strides: [], outcomes: [], calls: [0, 0] };
  const orig = GUN_RNG.next;
  GUN_RNG.next = function () { const v = orig.call(GUN_RNG); out.draws.push(v); return v; };
  try {
    PE_MP.sim(() => {
      out.calls[0] = PE_MP.X.mp_rng_calls();
      for (let i = 0; i < n; i++) {
        time += 1; arrows = [];
        const at = out.draws.length;
        let hit;
        if (kind === 'cannon') hit = !GUNACC.cannon(u, 1, 0, dist, dist, x0 + dist, y0).miss;
        else {
          const h0 = GUNACC.stats.hits, m0 = GUNACC.stats.miss;
          GUNACC.fire(u, t);
          hit = (GUNACC.stats.hits - h0) === 1 && GUNACC.stats.miss === m0;
        }
        out.strides.push(out.draws.length - at);
        out.outcomes.push(hit ? 1 : 0);
      }
      out.calls[1] = PE_MP.X.mp_rng_calls();
    });
  } finally { GUN_RNG.next = orig; }
  out.total = out.calls[1] - out.calls[0];
  u.dead = t.dead = true; arrows = [];
  return out;
})"""

MATCH_SEED = 20261126
DIST = 3.0   # outside T.pbAt (1.5), so both hits and misses occur


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="chromium"); ap.add_argument("--guest-browser", default="webkit")
    ap.add_argument("--n", type=int, default=32); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    def open_seat(pw, browser_name, seat):
        br = getattr(pw, browser_name).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        page = open_game(ctx, "spa", "fra", errors)
        run(page, SETUP, ["spa", "fra", 6])
        run(page, HELPERS)
        xy = run(page, ARENA)
        check(xy is not None, "found open ground")
        run(page, "((xy) => { window.ARENA_XY = xy; })", xy)
        st = run(page, INIT, [seat, MATCH_SEED])
        print(f"seat {seat} {browser_name}: {st}")
        check(st["seeded"] and st["rnd"] == "undefined" and st["calls"] == 0,
              f"seat {seat} uses the match-seeded mp-core stream, not a test seed or window.rnd")
        return br, page

    with sync_playwright() as pw:
        br0, page0 = open_seat(pw, a.browser, 0)
        br1, page1 = open_seat(pw, a.guest_browser, 1)

        first = {}
        for kind in ("fire", "cannon"):
            x = run(page0, SEQ, [a.n, DIST, kind])
            y = run(page1, SEQ, [a.n, DIST, kind])
            if kind == "fire": first = x
            label = "hand gun" if kind == "fire" else "Bombard"
            hits = sum(x["outcomes"])
            print(f"{label} seat 0: strides {Counter(x['strides'])}, hits {hits}/{len(x['outcomes'])}, rng calls {x['total']}")
            print(f"{label} seat 1: strides {Counter(y['strides'])}, hits {sum(y['outcomes'])}/{len(y['outcomes'])}, rng calls {y['total']}")
            check(x["draws"] == y["draws"], f"{label}: the two seats draw the identical GUN_RNG stream ({len(x['draws'])} values)")
            check(x["outcomes"] == y["outcomes"], f"{label}: the two seats get identical hit/miss outcomes")
            check(0 in x["outcomes"] and 1 in x["outcomes"], f"{label}: the scripted sequence contains a hit and a miss")
            check(len(set(x["strides"])) == 1, f"{label}: every shot costs the same number of draws ({Counter(x['strides'])})")
            check(x["strides"][0] == 3, f"{label}: that fixed cost is 3 draws, hit or miss ({x['strides'][0]})")
            check(x["total"] == 2 * len(x["draws"]) and y["total"] == 2 * len(y["draws"]),
                  f"{label}: every draw reached X.mp_rng_calls(), which MP.hash() hashes ({x['total']} core calls)")

        # seed dependence: the same page, a different match seed, must not replay the same values
        run(page1, "(() => { PE_MP.stop(); return true; })()")
        st = run(page1, INIT, [1, MATCH_SEED + 1])
        check(st["seeded"] and st["calls"] == 0, "the second match seed also starts from a fresh mp-core stream")
        z = run(page1, SEQ, [4, DIST, "fire"])
        check(z["draws"][:4] != first["draws"][:4],
              "a different match seed produces a different GUN_RNG stream")

        page0.close(); page1.close(); br0.close(); br1.close()
    check(not errors, f"no page errors {errors[:3]}")
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
