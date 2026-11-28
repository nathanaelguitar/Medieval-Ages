#!/usr/bin/env python3
"""A tap on water on the big Map is an order with a comment, not a rejection.

The owner, 2026-11-28: "we have boats so i would have to build a boat. but in the big map you can
see rivers, and sea anyways. maybe if i pick a spot that has water separating it, there can be a
little comment about it before i start marching."

Before this test, overworld.js `orderTo` answered such a tap with a flat refusal
("Armies march on land only."), stored no destination at all, and the army therefore never moved
and never said anything about the water. `landTap` only snaps 2 cells (`TUNE.tapSnap`), so every
river wider than that, every lake, every bay and the whole sea landed in that refusal.

`landTap` is not exported, and the cell this test taps is more than `tapSnap` cells from any land,
so `landTap` would pass it to `orderTo` unchanged. Calling `PE_OW.orderTo` therefore exercises
exactly the code the tap reaches.

a. A water tap past the snap is an order, not a refusal: reason `noport` with `partial`, never
   `water`, and the tapped water stays the order's destination.
b. It speaks the water before anything moves, in the words the world's own layers choose.
c. The Map closes and the march is sent (a goal exists and holds the beat first).
d. The group stands still during the beat and moves after it.
e. A march that stops at the water says why in water words, not "No way through to that ground".
f. Every line used has Spanish.

    python3 tests/test_map_water_tap.py [--browser webkit|chromium]
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try:
    import sys as _s, pathlib as _p
    _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests'))
    import pw_common  # noqa: E402,F401  (blocks the production Worker hosts)
except Exception:
    print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

SKIP = ("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');"
        "localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;"
        "localStorage.setItem('pe_keys_seen2','1');")

# A water cell no land can be reached from within TUNE.tapSnap + 1 cells (so the tap's snap cannot
# rescue it), with land somewhere within 14 cells (a far shore: the owner's case), and far enough
# from home that closing the Map is not inside its 1.5 cell dead zone.
FIND_WATER = """() => {
  const w = PE_OW.world(), W = w.W, H = w.H, tapSnap = PE_OW.tune.tapSnap;
  const home = PE_ROAM.home || { x: W / 2, y: H / 2 };
  function walkAt(x, y) { return x >= 0 && y >= 0 && x < W && y < H && w.isWalk(x, y); }
  const gap = tapSnap + 1;
  for (let y = 8; y < H - 8; y += 2) for (let x = 8; x < W - 8; x += 2) {
    if (w.isWalk(x, y)) continue;
    if (Math.hypot(x - home.x, y - home.y) < 30) continue;
    let snapped = false;
    for (let j = -gap; j <= gap && !snapped; j++) for (let i = -gap; i <= gap && !snapped; i++) if (walkAt(x + i, y + j)) snapped = true;
    if (snapped) continue;
    let far = null;
    for (let r = gap + 1; r <= 14 && !far; r++) for (let j = -r; j <= r && !far; j++) for (let i = -r; i <= r && !far; i++) {
      if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue;
      if (walkAt(x + i, y + j)) far = [x + i, y + j];
    }
    if (!far) continue;
    const k = y * W + x, t = w.terrain[k], riv = !!(w.river && (w.river[k] & 1));
    return { cell: [x, y], far: far, kind: riv ? 'river' : t === 2 ? 'lake' : 'sea', tapSnap: tapSnap };
  }
  return null;
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--browser', default='webkit', choices=['webkit', 'chromium'])
    ap.add_argument('--out', default='/tmp/map_water_tap')
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    fails = []

    def check(ok, msg):
        print(('PASS ' if ok else 'FAIL ') + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as p:
        br = getattr(p, a.browser).launch()
        ctx = br.new_context(viewport={'width': 1280, 'height': 800}, device_scale_factor=2)
        pg = ctx.new_page()
        errors = []
        pg.on('pageerror', lambda e: errors.append(str(e)))
        pg.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)

        def ev(js, arg=None):
            return pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)

        pg.goto(URL + '#roam', wait_until='domcontentloaded')
        pg.evaluate(SKIP)
        pg.evaluate('PE_ROAM.begin()')
        pg.wait_for_function('window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)', timeout=120000)
        check(bool(ev('PE_ROAM.ready')), 'the roam world starts')

        # ---- e/f first: the words a stopped march gives, without waiting out the 14 s rule
        sea = ev("() => PE_ROAM.stallWhy({ goal: { wk: 'sea' } })")
        lake = ev("() => PE_ROAM.stallWhy({ goal: { wk: 'lake' } })")
        river = ev("() => PE_ROAM.stallWhy({ goal: { wk: 'river' } })")
        none = ev('() => PE_ROAM.stallWhy({ goal: { wk: null } })')
        check('sea' in sea.lower() and 'boat' in sea.lower(), 'e. a march stopped by the sea says so, and names the boat: %r' % sea)
        check('lake' in lake.lower(), 'e. a march stopped by a lake names the lake: %r' % lake)
        check('river' in river.lower(), 'e. a march stopped by a river names the river: %r' % river)
        check(none == 'No way through to that ground from here.', 'e. a march stopped by rock keeps the old line: %r' % none)
        # The stall line is composed from a water line and a way round it, each translated on its own,
        # so the check is that every sentence in it has an entry (a single-sentence line is itself).
        for s in (sea, lake, river, none):
            parts = [x.strip() for x in s.split('. ') if x.strip()]
            parts = [x if x.endswith('.') else x + '.' for x in parts]
            missing = ev('(ps) => ps.filter(p => !(window.ES && ES[p]))', parts)
            check(not missing, 'f. Spanish exists for every sentence of %r (%s)' % (s[:44], missing))

        # ---- the tap itself (the Map is open first: PE_OW.world() exists once the overlay prepared)
        opened = ev('PE_ROAM.openMap()')
        pg.wait_for_function('window.PE_OW && PE_OW.state().open', timeout=60000)
        check(bool(opened), 'the big Map opens on the army')
        ptr = ev(FIND_WATER)
        if not ptr:
            print('FAIL no deep water cell found; cannot test the water tap')
            fails.append('no deep water cell')
        else:
            print('water cell %s  far shore %s  kind %s  tapSnap %s'
                  % (ptr['cell'], ptr['far'], ptr['kind'], ptr['tapSnap']))
            px, py = ptr['cell']
            before = ev('() => PE_OW.state().toast')
            r = ev('([x, y]) => PE_OW.orderTo(x, y)', [px, py])
            toast = ev('() => PE_OW.state().toast') or ''
            check(r.get('reason') != 'water', 'a. a water tap is not refused as water: %s' % json.dumps(r))
            check(r.get('reason') == 'noport' and r.get('partial'), 'a. it is an order that stops at this shore: %s' % json.dumps(r))
            check(toast != before, 'b. the tap speaks where it was silent before: %r' % toast[:90])
            check('between us and that ground' in toast, 'b. it names the water in the way: %r' % toast)
            check(any(w in toast.lower() for w in ('boat', 'ford', 'bridge', 'harbour', 'lake')),
                  'b. it says what would carry the men over: %r' % toast)
            goal = ev('() => PE_OW.armyGoal()')
            check(goal is not None and math.hypot(goal['x'] - (px + 0.5), goal['y'] - (py + 0.5)) < 1.0,
                  'a. the tapped water stays the order (%.1f,%.1f): %s' % (px + 0.5, py + 0.5, json.dumps(goal)))

            # ---- the Map closes and the march is sent, after the beat
            ev('PE_OW.close()')
            info = ev('PE_ROAM.info()')
            check(info['goal'] is not None, 'c. closing the Map sends the march: %s' % json.dumps(info['goal']))
            hold = ev('() => { const g = PE_ROAM.info().goal; return g ? g.holdUntil || 0 : 0; }')
            check(hold > 0, 'c. the march waits out its comment first (holdUntil %.2f)' % hold)
            g0 = ev('PE_ROAM.info().group')
            ev('PE_ROAM.ff(8)')                     # 0.4 s: inside the beat
            g1 = ev('PE_ROAM.info().group')
            check(math.hypot(g1['gx'] - g0['gx'], g1['gy'] - g0['gy']) < 0.35,
                  'd. the men stand still while the comment is read (%.2f tiles)'
                  % math.hypot(g1['gx'] - g0['gx'], g1['gy'] - g0['gy']))
            ev('PE_ROAM.ff(80)')                    # 4 s more: the beat is over
            g2 = ev('PE_ROAM.info().group')
            check(math.hypot(g2['gx'] - g0['gx'], g2['gy'] - g0['gy']) > 0.35,
                  'd. then they march (%.2f tiles)' % math.hypot(g2['gx'] - g0['gx'], g2['gy'] - g0['gy']))

        print('page errors:', errors[:5])
        check(not errors, 'no page errors')
        br.close()

    print('\n%d failure(s)' % len(fails))
    sys.exit(1 if fails else 0)


main()
