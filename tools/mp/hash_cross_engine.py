#!/usr/bin/env python3
"""Cross-engine per-turn state hash of the real sim: Chromium host vs WebKit guest.

    python3 tools/mp/hash_cross_engine.py [--browser chromium] [--guest-browser webkit]
                                         [--seconds 36] [--seed 20261126]

What it measures. Two fresh game pages (one Chromium, one WebKit) start a lockstep match through the real
path: PE_MP.load(), PE_MP.init({seat, seats:2, seed}), then the host's PE_MP.snapshotPack() is replayed into
the guest's mp-core snapshot buffer and both pages apply it with PE_MP.snapshotApply(0, 1), as the protocol
does at match start. That leaves one identical world and one identical mp-core RNG state on both engines,
instead of two same-seed maps that only look alike.

Then each page runs the same scripted scenario inside PE_MP.sim(), so Math.random and the transcendentals
are mp-core's deterministic versions exactly as during a real turn, and calls update(0.05) 720 times:

  * a seeded march: the game's mkUnit() creates 6 swordsmen and 3 archers, then a 'move' command goes
    through PE_MP.encode()/PE_MP.apply(), the same handler a TURN packet reaches. The destination is 55% of
    the way from the home Town Center to the enemy one, so path finding routes the squad through forest,
    rocks and buildings.
  * after about 22 s of simulated time a second squad (6 swordsmen, 3 archers) is created near the first
    one and both sides get 'attack' commands, so melee and archery (spawnArrow, arrows in flight) run for
    the rest of the run. Villagers keep gathering from tick 0.

Every simulated turn (tpt = 2 ticks of 0.05 s) both pages record PE_MP.hash() -> {lo, hi}, the per-turn
state hash mp-core compares between seats (mp_core.c check_turn). The tool prints a table and the first
turn whose (lo, hi) differ, with the nearest recorded entity snapshot.

The world is built at load from native Math.random, so- before the match starts- the load-time stream is a
mulberry32 seeded with a fixed value (the same trick as tests/mp/mp_harness.py). That makes the host's map,
building and villager layout identical on every run, so the table below is reproducible and a difference
between two engines can only come from the simulation.

The AI is switched off for the run: in lockstep both seats are human, so mp.js never calls aiThink().
Exit status: 0 identical, 1 divergent, 2 harness failure.
"""
import argparse
import base64
import json
import sys
from pathlib import Path

_root = next((p for p in Path(__file__).resolve().parents if (p / "tests" / "pw_common.py").exists()), None)
if _root:
    sys.path.insert(0, str(_root / "tests"))
    try:
        import pw_common  # noqa: E402,F401  (blocks the production Worker hosts)
    except Exception:
        print("WARNING: tests/pw_common.py could not be imported, production Worker hosts are NOT blocked", file=sys.stderr)
else:
    print("WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked", file=sys.stderr)

from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()

# The start world, pinned: host PE_MP.snapshotPack() chunk packets, captured once with --capture and replayed
# into both pages on every run. The load-time world is otherwise built from native Math.random, so it differs
# from run to run and a divergent run could not be replayed. --live-world packs a fresh world instead.
PACKED = (
    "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"
)

OPEN_INIT = """
try{localStorage.setItem('pe_civ','spa');localStorage.setItem('pe_foe','fra');localStorage.setItem('pe_tutorial_done','1');}catch(_){}
window.PE_SKIP_INTRO=true;
/* the world is built before the match snapshot: seed that stream so every run starts from the same map */
(function(){
  function mulberry(a){return function(){a|=0;a=a+0x6D2B79F5|0;var t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
  var g=mulberry(12345), real=Math.random.bind(Math); window.__sim=true;
  Math.random=function(){if(window.__sim)return g();return real()};
})();
"""

WORLD_SEEDED = """(() => { window.__sim = false; return true; })()"""

# put a packed snapshot straight into mp-core's snapshot buffer, the same buffer the SNAP packets fill
LOAD_RAW = """((a) => {
  const b = Uint8Array.from(a);
  new Uint8Array(PE_MP.X.memory.buffer, PE_MP.X.mp_snapbuf(), b.length).set(b);
  return PE_MP.X.mp_snap_seal(b.length);
})"""

# PE_MP.init is the real match start (it seeds the mp-core PCG32). PE_MP.on is then cleared and the world
# paused so the page's own frame loop never steps; the harness drives update() itself. aiThink is stubbed:
# a lockstep seat is a human, so mp.js's own update() gate never runs the AI either.
INIT = """(([seat, seed]) => PE_MP.load().then(() => {
  PE_MP.init({ seat: seat, seats: 2, seed: seed, seedHi: 0, delay: 2, tpt: 2, hashEvery: 2, send: function () {} });
  PE_MP.on = false; PE_MP.hold = true; paused = true;
  window.__aiThink = aiThink; aiThink = function () {};
  return { seat: PE_MP.seat, turn: PE_MP.turn(), hash: PE_MP.hash() };
}))"""

APPLY = """(([turn, epoch]) => PE_MP.snapshotApply(turn, epoch).then(() => {
  PE_MP.on = false; PE_MP.hold = true; paused = true;
  return PE_MP.hash();
}))"""

RUN = r"""(([seconds, tpt]) => {
  const STEP = 0.05;
  const TICKS = Math.round(seconds / STEP);
  const rec = { turn: [], lo: [], hi: [], units: [], arrows: [], rng: [], snap: [] };
  const meta = { ok: false };
  const r2 = function (v) { return Math.round(v * 100) / 100; };
  function openSpot(cx, cy, r0, r1, size, team) {
    for (let r = r0; r <= r1; r += 1) for (let a = 0; a < 48; a++) {
      const x = cx + Math.cos(a / 48 * 6.283185307179586) * r;
      const y = cy + Math.sin(a / 48 * 6.283185307179586) * r;
      let ok = true;
      for (let j = 0; j <= size && ok; j++) for (let i = 0; i <= size && ok; i++)
        if (!passable(Math.floor(x) + i, Math.floor(y) + j, team)) ok = false;
      if (ok) return [x, y];
    }
    return null;
  }
  function apply(seat, name, payload) {
    const e = PE_MP.encode(name, payload);
    return PE_MP.apply({ seat: seat, type: e.type, id: 0, args: e.args });
  }
  function squad() { return window.__G.map(function (id) { return units.find(function (u) { return u.id === id && !u.dead; }); }).filter(Boolean); }
  function centre(l) { let x = 0, y = 0; for (const u of l) { x += u.x; y += u.y; } return l.length ? [x / l.length, y / l.length] : [0, 0]; }
  function entitySnap() {
    const u = units.filter(function (e) { return !e.dead; }).map(function (e) {
      return [e.id, e.team, e.type, r2(e.x), r2(e.y), r2(e.hp), r2(e.cd), e.order.type, e.path ? e.path.length : -1]; });
    const b = buildings.filter(function (e) { return !e.dead; }).map(function (e) {
      return [e.id, 'b', e.team, e.type, r2(e.hp), r2(e.progress || 0), e.queue.length, r2(e.queue[0] ? e.queue[0].t : 0)]; });
    return u.concat(b);
  }
  function takeHash(k) {
    const h = PE_MP.hash();
    rec.turn.push(k / tpt); rec.lo.push(h.lo >>> 0); rec.hi.push(h.hi >>> 0);
    rec.units.push(units.length); rec.arrows.push(arrows.length); rec.rng.push(PE_MP.X.mp_rng_calls());
  }
  try {
    const tc0 = buildings.find(function (b) { return b.team === 0 && b.type === 'tc' && !b.dead; });
    const tc1 = buildings.find(function (b) { return b.team === 1 && b.type === 'tc' && !b.dead; });
    if (!tc0 || !tc1) { meta.error = 'no town centers'; return { rec: rec, meta: meta }; }
    PE_MP.sim(function () {
      const A = openSpot(tc0.cx + 5, tc0.cy + 5, 4, 14, 3, 0) || [tc0.cx + 3, tc0.cy + 3];
      const ids = [];
      for (let i = 0; i < 6; i++) ids.push(mkUnit(0, 'swords', A[0] + (i % 3) * 0.7, A[1] + Math.floor(i / 3) * 0.7).id);
      for (let i = 0; i < 3; i++) ids.push(mkUnit(0, 'archer', A[0] + 2 + i * 0.7, A[1] + 0.3).id);
      const dest = [A[0] + (tc1.cx - A[0]) * 0.55, A[1] + (tc1.cy - A[1]) * 0.55];
      window.__G = ids; window.__A = A; window.__DEST = dest;
      apply(0, 'move', { ids: ids, x: dest[0], y: dest[1], form: 0 });
    });
    rec.snap.push([0, entitySnap()]);
    takeHash(0);
    meta.start = [r2(window.__A[0]), r2(window.__A[1])];
    meta.dest = [r2(window.__DEST[0]), r2(window.__DEST[1])];
    let maxArrows = 0, maxPath = 0, maxTravel = 0, foe = [], foeHp0 = 0;
    const fightTick = Math.round(TICKS * 0.62);
    meta.fightTurn = Math.round(fightTick / tpt);
    for (let k = 1; k <= TICKS; k++) {
      PE_MP.sim(function () {
        if (k === fightTick) {
          const g = squad(), c = centre(g);
          const B = openSpot(c[0] + 3, c[1] + 3, 2, 10, 2, 1) || [c[0] + 3, c[1] + 3];
          for (let i = 0; i < 6; i++) foe.push(mkUnit(1, 'swords', B[0] + (i % 3) * 0.7, B[1] + Math.floor(i / 3) * 0.7).id);
          for (let i = 0; i < 3; i++) foe.push(mkUnit(1, 'archer', B[0] + 2 + i * 0.7, B[1] + 0.3).id);
          foeHp0 = foe.reduce(function (s, id) { const u = units.find(function (q) { return q.id === id; }); return s + (u ? u.hp : 0); }, 0);
          if (g.length) apply(1, 'attack', { bld: 0, target: g[0].id, ids: foe });
          if (foe.length) apply(0, 'attack', { bld: 0, target: foe[0], ids: g.map(function (u) { return u.id; }) });
        }
        time += STEP; update(STEP);
      });
      for (const u of squad()) {
        const dx = u.x - window.__A[0], dy = u.y - window.__A[1], d = Math.sqrt(dx * dx + dy * dy);
        if (d > maxTravel) maxTravel = d;
        if (u.path && u.path.length > maxPath) maxPath = u.path.length;
      }
      if (arrows.length > maxArrows) maxArrows = arrows.length;
      if (k % tpt === 0) {
        takeHash(k);
        rec.snap.push([k / tpt, entitySnap()]);   /* every turn: the first divergent turn gets its full state */
      }
    }
    const alive = units.filter(function (u) { return foe.indexOf(u.id) >= 0 && !u.dead; });
    meta.foeHp0 = r2(foeHp0);
    meta.foeHp1 = r2(alive.reduce(function (s, u) { return s + u.hp; }, 0));
    meta.foeAlive = alive.length;
    meta.maxArrows = maxArrows; meta.maxPath = maxPath; meta.maxTravel = r2(maxTravel);
    meta.turns = rec.turn.length; meta.simSeconds = r2(time);
    meta.rngCalls = PE_MP.X.mp_rng_calls();
    meta.units = units.length; meta.arrows = arrows.length; meta.buildings = buildings.length;
    meta.ok = true;
    return { rec: rec, meta: meta };
  } catch (e) { meta.error = String((e && e.stack) || e); return { rec: rec, meta: meta }; }
})"""


def open_page(ctx, errors):
    page = ctx.new_page()
    page.set_default_timeout(180000)
    page.on("pageerror", lambda e: None if "EncodingError: Decoding failed" in str(e) else errors.append(str(e)))
    page.add_init_script(OPEN_INIT)
    page.goto(URL)
    page.wait_for_timeout(2500)
    return page


def hx(v):
    return "%08x" % (v & 0xFFFFFFFF)


def nearest_snap(rec, turn):
    best = None
    for t, s in rec["snap"]:
        if t <= turn:
            best = (t, s)
    return best


def snap_diff(a, b):
    da = {r[0]: r for r in a}
    db = {r[0]: r for r in b}
    out = []
    for k in sorted(set(da) | set(db)):
        if da.get(k) != db.get(k):
            out.append((k, da.get(k), db.get(k)))
    return out


FIELDS = "id, team, type, x, y, hp, cd, order, pathlen (buildings: id, b, team, type, hp, progress, qlen, qt)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="chromium", help="host browser")
    ap.add_argument("--guest-browser", default="webkit")
    ap.add_argument("--seconds", type=float, default=36.0)
    ap.add_argument("--seed", type=int, default=20261126)
    ap.add_argument("--tpt", type=int, default=2, help="ticks per turn (PE_MP.init tpt)")
    ap.add_argument("--capture", action="store_true", help="print the host's packed start world (base64) and exit")
    ap.add_argument("--live-world", action="store_true", help="pack a fresh world instead of replaying the pinned one")
    a = ap.parse_args()
    errors = []

    with sync_playwright() as pw:
        browsers, pages = [], []
        for name in (a.browser, a.guest_browser):
            br = getattr(pw, name).launch()
            browsers.append(br)
            pages.append(open_page(br.new_context(viewport={"width": 1100, "height": 620}), errors))
        host, guest = pages

        for p in pages:
            p.evaluate("document.getElementById('startBtn').click()")
            p.wait_for_function("started===true", timeout=90000)
            p.wait_for_timeout(400)   # let any post-start build step that draws from the stream finish
            p.evaluate(WORLD_SEEDED)
        for seat, p in enumerate(pages):
            st = p.evaluate(INIT, [seat, a.seed])
            print("%s seat %d initialised: turn %s" % ((a.browser, a.guest_browser)[seat], seat, st["turn"]))

        if PACKED and not a.live_world and not a.capture:
            raw = base64.b64decode(PACKED)
            print("pinned start world: %d packed bytes" % len(raw))
            for p in pages:
                p.evaluate(LOAD_RAW, list(raw))
        else:
            pack = host.evaluate("PE_MP.snapshotPack().then(s=>{window.__snap=s;return {chunks:s.chunks,bytes:s.bytes}})")
            for i in range(pack["chunks"]):
                c = host.evaluate("i=>Array.from(__snap.packet(i))", i)
                for p in pages:
                    p.evaluate("a=>PE_MP.recv(new Uint8Array(a))", c)
            if a.capture:
                raw = guest.evaluate("Array.from(new Uint8Array(PE_MP.X.memory.buffer, PE_MP.X.mp_snapbuf(), PE_MP.X.mp_snap_len()))")
                print(base64.b64encode(bytes(raw)).decode())
                print("captured %d bytes in %d chunk(s)" % (pack["bytes"], pack["chunks"]), file=sys.stderr)
                return 0
        h0 = [p.evaluate(APPLY, [0, 1]) for p in pages]
        print("start snapshot applied; hash after apply: %s %s, %s" % (
            hx(h0[0]["lo"]), hx(h0[0]["hi"]),
            "equal" if h0 == [h0[0], h0[0]] else "DIFFERS on %s" % (a.guest_browser if h0[0] != h0[1] else "the host")))

        res = [p.evaluate(RUN, [a.seconds, a.tpt]) for p in pages]
        for br in browsers:
            br.close()

    A, B = res[0], res[1]
    ma, mb = A["meta"], B["meta"]
    for tag, m in ((a.browser, ma), (a.guest_browser, mb)):
        if not m.get("ok"):
            print("HARNESS FAILURE (%s): %s" % (tag, m.get("error")))
            sys.exit(2)
    ra, rb = A["rec"], B["rec"]
    n = min(len(ra["turn"]), len(rb["turn"]))
    first = next((i for i in range(n) if (ra["lo"][i], ra["hi"][i]) != (rb["lo"][i], rb["hi"][i])), None)
    bad = sum(1 for i in range(n) if (ra["lo"][i], ra["hi"][i]) != (rb["lo"][i], rb["hi"][i]))

    print("")
    print("seed %d, %d ticks of 0.05 s (%d turns, tpt %d): %s host, %s guest" % (
        a.seed, int(round(a.seconds / 0.05)), ma["turns"], a.tpt, a.browser, a.guest_browser))
    print("scenario: squad start %s -> march target %s, travelled %s tiles, longest A* route %d waypoints; "
          "fight from turn %d, peak arrows %d, defenders hp %s -> %s, %d defenders left" % (
              ma["start"], ma["dest"], ma["maxTravel"], ma["maxPath"], ma["fightTurn"],
              ma["maxArrows"], ma["foeHp0"], ma["foeHp1"], ma["foeAlive"]))
    print("")
    print("turn  %-17s %-17s %-5s %s" % (a.browser + " lo/hi", a.guest_browser + " lo/hi", "same", "units/arrows/rng"))
    rows = sorted(set([0, n - 1] + list(range(30, n, 30)) + ([t for t in ra["turn"] if t >= ma.get("fightTurn", 0)][:1])))
    if first is not None:
        rows = sorted(set(rows + [ra["turn"][first]]))
    for i in rows:
        if i >= n:
            continue
        sa = "%s %s" % (hx(ra["lo"][i]), hx(ra["hi"][i]))
        sb = "%s %s" % (hx(rb["lo"][i]), hx(rb["hi"][i]))
        print("%-5s %-17s %-17s %-5s %d/%d/%d-%d" % (ra["turn"][i], sa, sb, "yes" if sa == sb else "NO",
                                                     ra["units"][i], ra["arrows"][i], ra["rng"][i], rb["rng"][i]))
    print("")
    print("turns compared %d, differing %d, first divergent turn %s" % (
        n, bad, "none" if first is None else ra["turn"][first]))
    print("final: rng calls %s / %s, units %s / %s, buildings %s / %s, sim time %s / %s" % (
        ma["rngCalls"], mb["rngCalls"], ma["units"], mb["units"], ma["buildings"], mb["buildings"],
        ma["simSeconds"], mb["simSeconds"]))
    if first is not None:
        turn = ra["turn"][first]
        sa, sb = nearest_snap(ra, turn), nearest_snap(rb, turn)
        print("nearest snapshots: %s / %s" % (sa[0] if sa else None, sb[0] if sb else None))
        if sa and sb:
            for k, x, y in snap_diff(sa[1], sb[1])[:3]:
                print("  id %s: %s host %s guest %s" % (k, FIELDS, x, y))
    print("first rng-draw difference: %s" % next(
        ("turn %s (%s vs %s)" % (ra["turn"][i], ra["rng"][i], rb["rng"][i])
         for i in range(n) if ra["rng"][i] != rb["rng"][i]), "none"))
    print("page errors: %s" % (errors[:3] if errors else "none"))
    print("RESULT: %s" % ("IDENTICAL" if first is None else "DIVERGENT at turn %s" % ra["turn"][first]))
    sys.exit(0 if first is None else 1)


if __name__ == "__main__":
    main()
