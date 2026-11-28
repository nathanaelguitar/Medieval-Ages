#!/usr/bin/env python3
"""A far tap is walked to, and round what stands in the way.

The owner, twice: "If I set a far point on the map, my army doesn't even go there." The water
notice (`f48a4eeb`), the town dot that swallowed the tap and the wound that ended a march
(`a9f79acc`) all came before this. What was still wrong is that a march was planned as a
straight line at the goal: `hopFor` aimed every 20 or 30 tile hop directly at it, so where the
line met the sea or a bay the army walked into it and stopped.

The fix is in `ios/WebGame/roam.js`:

  routeFor/routeAim  a far tap asks the baked world for a walking route (`PE_OW.walkPath`), and
                     each hop aims at a point 20 to 30 tiles along THAT route, so the army
                     follows the road round the water instead of into it;
  hop direction      a candidate hop whose direction points sideways or backwards is skipped
                     (`if (c <= 0) continue`), so a hop that makes no progress cannot win.

This pins both halves of the owner's complaint, in order:

  a  a tap inside the window still plans no world route, because findPath is enough there;
  b  a far tap on open ground plans a short route and the army arrives;
  c  a far tap whose straight line is blocked but whose land route exists plans a real detour,
     no leg of which crosses open water, and the army makes progress along it rather than
     stalling at the obstacle;
  d  a far tap across the sea plans no land route at all (there is none), says so once, and
     still marches to the nearest reachable ground.

    python3 tests/test_far_march_route.py [--browser webkit|chromium]
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import sys as _s, pathlib as _p
    _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests'))
    import pw_common  # noqa: E402,F401  (blocks the production Worker hosts)
except Exception:
    print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL
from test_water_separated_march import SKIP, FIND, CELL_TO_GLOBAL

# A destination on the home land, far enough that the tap is far, whose straight line crosses at
# least one cell of water. This is the case the owner hit: the ground is walkable, the road to it
# exists, but the line is not it.
FIND_BLOCKED = """([hx, hy]) => {
  const w = PE_OW.world(), W = w.W, H = w.H, N = W * H, F = PE_WINDOW.state().F;
  const walk = new Uint8Array(N);
  for (let i = 0; i < N; i++) walk[i] = w.isWalk(i % W, (i / W) | 0) ? 1 : 0;
  const comp = new Int32Array(N).fill(-1), q = new Int32Array(N);
  let id = 0;
  for (let i = 0; i < N; i++) {
    if (!walk[i] || comp[i] >= 0) continue;
    id++; let h = 0, t = 0; q[t++] = i; comp[i] = id;
    while (h < t) {
      const j = q[h++], x = j % W, y = (j - x) / W;
      if (x > 0 && walk[j-1] && comp[j-1] < 0) { comp[j-1] = id; q[t++] = j-1; }
      if (x < W-1 && walk[j+1] && comp[j+1] < 0) { comp[j+1] = id; q[t++] = j+1; }
      if (y > 0 && walk[j-W] && comp[j-W] < 0) { comp[j-W] = id; q[t++] = j-W; }
      if (y < H-1 && walk[j+W] && comp[j+W] < 0) { comp[j+W] = id; q[t++] = j+W; }
    }
  }
  function water(ax, ay, bx, by) {
    const n = Math.max(2, Math.ceil(Math.hypot(bx-ax, by-ay) * 4));
    let run = 0, best = 0, kind = null;
    for (let i = 1; i <= n; i++) {
      const x = Math.floor(ax + (bx-ax) * i / n), y = Math.floor(ay + (by-ay) * i / n);
      if (x < 0 || y < 0 || x >= W || y >= H) continue;
      const k = y * W + x, t = w.terrain[k], riv = (w.river[k] & 1) !== 0;
      if (t <= 2 || riv) { run++; if (run > best) { best = run; kind = riv ? 'river' : t === 2 ? 'lake' : 'sea'; } } else run = 0;
    }
    return { cells: best / F, kind: kind };
  }
  const home = comp[hy * W + hx], MAPCELLS = Math.ceil(PE_ROAM.info().win / F);
  let best = null;
  for (let r = MAPCELLS + 4; r <= MAPCELLS + 40; r++) {
    if (best) break;
    for (let a = 0; a < 64; a++) {
      const x = Math.round(hx + Math.cos(a / 64 * 6.2832) * r), y = Math.round(hy + Math.sin(a / 64 * 6.2832) * r);
      if (x < 2 || y < 2 || x >= W - 2 || y >= H - 2) continue;
      if (comp[y * W + x] !== home) continue;
      const pr = water(hx, hy, x, y);
      if (pr.cells >= 1.0) { best = { b: [x, y], pr: pr, comp: home }; break; }
    }
  }
  return { homeComp: home, home: [hx, hy], blocked: best };
}"""

# progress along the planned route: tiles covered, and tiles off the road. A march that walks into
# the obstacle scores a stalled progress and a growing distance off the road.
PROGRESS = """(poly) => {
  const i = PE_ROAM.info();
  if (!poly || poly.length < 2) return null;
  const gx = i.group.gx, gy = i.group.gy;
  let best = Infinity, at = 0, cum = 0;
  for (let k = 0; k < poly.length - 1; k++) {
    const ax = poly[k][0], ay = poly[k][1], bx = poly[k+1][0], by = poly[k+1][1];
    const dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy;
    const t = l2 > 0 ? Math.max(0, Math.min(1, ((gx - ax) * dx + (gy - ay) * dy) / l2)) : 0;
    const qx = ax + dx * t - gx, qy = ay + dy * t - gy, d = Math.hypot(qx, qy);
    if (d < best) { best = d; at = cum + Math.sqrt(l2) * t; }
    cum += Math.sqrt(l2);
  }
  return { along: at, off: best, total: cum, toGoal: Math.hypot(poly[poly.length-1][0] - gx, poly[poly.length-1][1] - gy) };
}"""

# the widest run of open water on a straight line between two global tiles, in cells: the same
# measure test_water_separated_march uses to say "this line crosses the sea".
WATER_ON = """([ax, ay, bx, by]) => {
  const w = PE_OW.world(), st = PE_WINDOW.state(), F = st.F;
  const toCell = (gx, gy) => [Math.floor((gx + 0.5) / F + st.c0x), Math.floor((gy + 0.5) / F + st.c0y)];
  const n = Math.max(2, Math.ceil(Math.hypot(bx - ax, by - ay)));
  let run = 0, best = 0;
  for (let i = 1; i <= n; i++) {
    const [cx, cy] = toCell(ax + (bx - ax) * i / n, ay + (by - ay) * i / n);
    if (cx < 0 || cy < 0 || cx >= w.W || cy >= w.H) continue;
    const k = cy * w.W + cx, t = w.terrain[k], riv = (w.river[k] & 1) !== 0;
    if (t <= 2 || riv) { run++; if (run > best) best = run; } else run = 0;
  }
  return best / F;
}"""


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--browser', default='webkit', choices=['webkit', 'chromium'])
    args = a.parse_args()
    fails, errors = [], []

    def check(ok, msg):
        print(('PASS ' if ok else 'FAIL ') + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, args.browser).launch()
        ctx = br.new_context(viewport={'width': 1100, 'height': 620})
        p = ctx.new_page()
        p.on('pageerror', lambda e: None if 'EncodingError' in str(e) else errors.append(str(e)))
        p.add_init_script(SKIP)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + '#world')
        p.wait_for_timeout(1800)
        ev('PE_ROAM.begin()')
        p.wait_for_function('window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)', timeout=120000)
        p.wait_for_timeout(800)
        check(ev('PE_ROAM.ready'), 'the roam world starts')

        pairs = ev(FIND)
        check(bool(pairs.get('dry')), 'a far dry pair exists')

        def stand_home():
            ev('PE_ROAM.cancelGoal()')
            ev('([x, y]) => PE_ROAM.teleport(x, y)', ev(CELL_TO_GLOBAL, pairs['home']))
            p.wait_for_timeout(250)
            return ev('PE_ROAM.info().group')

        def order(bg):
            return ev("""([gx, gy]) => { PE_ROAM.go(gx, gy, true); const q = PE_ROAM.info().goal;
              return { goal: q, wp: q && q.wp ? q.wp : null }; }""", bg)

        # -------------------------------------------------- a: a tap inside the window plans no route
        stand_home()
        near = ev('() => { const i = PE_ROAM.info(); PE_ROAM.go(i.group.gx + 5, i.group.gy + 5, true); '
                  'const q = PE_ROAM.info().goal; return { wp: q && q.wp ? q.wp.length : 0 }; }')
        check(near['wp'] == 0, 'a tap inside the window plans no world route (%s waypoints)' % near['wp'])

        # ------------------------------------------- b: a far tap on open ground, and the army arrives
        g0 = stand_home()
        bg = ev(CELL_TO_GLOBAL, pairs['dry']['b'])
        r = order(bg)
        check(bool(r['wp']) and len(r['wp']) >= 2, 'a far tap on dry land plans a world route (%s waypoints)' % (len(r['wp']) if r['wp'] else 0))
        if r['wp']:
            end = r['wp'][-1]
            check(math.hypot(end['x'] - bg[0], end['y'] - bg[1]) <= 1.5,
                  'the route ends on the tapped ground (%.1f, %.1f vs %.1f, %.1f)' % (end['x'], end['y'], bg[0], bg[1]))
            worst = max(ev(WATER_ON, [r['wp'][k]['x'], r['wp'][k]['y'], r['wp'][k + 1]['x'], r['wp'][k + 1]['y']])
                        for k in range(len(r['wp']) - 1))
            check(worst < 1.0, 'no leg of it crosses open water (worst leg %.2f cells)' % worst)
        arrived = None
        for n in range(1, 7):
            ev('PE_ROAM.ff(600)')                       # 30 s of game time, dt 0.05 a step
            p.wait_for_timeout(60)
            g = ev('PE_ROAM.info().group')
            if math.hypot(g['gx'] - bg[0], g['gy'] - bg[1]) <= 4:
                arrived = n
                break
        check(arrived is not None,
              'the army reaches a far dry tap (%s, %s)' % ('in %d s of game time' % (arrived * 30) if arrived else 'never within 180 s',
                                                           'arrived' if arrived else 'still short'))

        # --------------------- c: a far tap whose line is blocked, so the road has to go round it
        blk = ev(FIND_BLOCKED, pairs['home'])
        check(bool(blk.get('blocked')), 'a far destination on the home land exists whose straight line crosses water (%s)'
              % json.dumps(blk.get('blocked', {}).get('pr')))
        if blk.get('blocked'):
            bcell = blk['blocked']['b']
            bb = ev(CELL_TO_GLOBAL, bcell)
            g0 = stand_home()
            r = order(bb)
            wp = r['wp']
            check(bool(wp) and len(wp) >= 2, 'a blocked far tap plans a world route (%s waypoints)' % (len(wp) if wp else 0))
            if wp:
                poly = [[g0['gx'], g0['gy']]] + [[w['x'], w['y']] for w in wp]
                straight = math.hypot(poly[-1][0] - poly[0][0], poly[-1][1] - poly[0][1])
                road = sum(math.hypot(poly[k + 1][0] - poly[k][0], poly[k + 1][1] - poly[k][1]) for k in range(len(poly) - 1))
                check(len(wp) >= 3, 'the road has intermediate waypoints, not just the two ends (%s)' % len(wp))
                check(road > straight, 'the road is longer than the straight line (%.0f vs %.0f tiles), so it goes round' % (road, straight))
                worst, where = 0.0, 0
                for k in range(len(wp) - 1):
                    v = ev(WATER_ON, [wp[k]['x'], wp[k]['y'], wp[k + 1]['x'], wp[k + 1]['y']])
                    if v > worst:
                        worst, where = v, k
                check(worst < 1.0, 'no leg of the road crosses open water (worst %.2f cells on leg %d of %d)' % (worst, where, len(wp) - 1))
                direct = ev(WATER_ON, [g0['gx'], g0['gy'], bb[0], bb[1]])
                check(direct >= 1.0, 'the straight line to that ground does cross water (%.2f cells), so going round was the only way' % direct)

                s0 = ev(PROGRESS, poly)
                check(bool(s0), 'the route can be measured (%s)' % json.dumps(s0))
                if s0:
                    check(s0['along'] < 1.0 and s0['off'] < 2.0,
                          'the army starts at the near end of that road (%s tiles along it, %.1f tiles off)' % (s0['along'], s0['off']))
                    along, off = [s0['along']], [s0['off']]
                    for _ in range(6):
                        ev('PE_ROAM.ff(600)')
                        p.wait_for_timeout(60)
                        s = ev(PROGRESS, poly)
                        if not s:
                            break
                        along.append(s['along'])
                        off.append(s['off'])
                    check(len(along) > 1 and along[-1] > along[0] + 2.0,
                          'the army advances along the road (%.1f -> %.1f of %.1f tiles)'
                          % (along[0], along[-1], s0['total']))
                    check(len(along) > 2 and all(along[i + 1] >= along[i] - 0.5 for i in range(len(along) - 1)),
                          'and never walks back along it (%s)' % json.dumps([round(x, 1) for x in along]))
                    check(max(off) < 15.0, 'it stays on the road it planned (worst %.1f tiles off)' % max(off))

        # ---------------------------- d: a far tap across the sea has no land route, and does not lie
        if pairs.get('sea'):
            g0 = stand_home()
            sb = ev(CELL_TO_GLOBAL, pairs['sea']['b'])
            r = order(sb)
            check(not r['wp'], 'a far tap across the sea plans no land route, because there is none (%s waypoints)'
                  % (len(r['wp']) if r['wp'] else 0))
            check(r['goal'] is not None and math.hypot(r['goal']['x'] - sb[0], r['goal']['y'] - sb[1]) <= 1.5,
                  'the tapped ground is still the goal (%s)' % json.dumps({k: r['goal'][k] for k in ('x', 'y', 'water')}))
            d0 = math.hypot(r['goal']['x'] - g0['gx'], r['goal']['y'] - g0['gy'])
            ev('PE_ROAM.ff(1200)')
            p.wait_for_timeout(80)
            g = ev('PE_ROAM.info().group')
            d1 = math.hypot(sb[0] - g['gx'], sb[1] - g['gy'])
            check(d1 < d0 - 1.0, 'and the army still marches toward the nearest reachable ground (%.1f -> %.1f tiles)' % (d0, d1))

        check(not errors, 'no page errors (%s)' % json.dumps(errors))
        br.close()

    print()
    if fails:
        print('FAILED %d of the checks above' % len(fails))
        for f in fails:
            print('  - ' + f)
        return 1
    print('ALL PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
