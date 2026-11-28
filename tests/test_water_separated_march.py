#!/usr/bin/env python3
"""The water comment before a far march (ios/WebGame/roam.js, the order the big Map gives on close).

The owner: "maybe if i pick a spot that has water separating it, there can be a little comment
about it before i start marching". The order must speak once, must not stop the march, and a dry
march must stay silent.

This test does not trust the game's own water reading. It labels every walkable cell of the baked
world into land components, measures the straight line between the two cells, and only then gives
the order:

a. A dry land-to-land order (same land component, no water on the line) says nothing about water,
   sets the goal, and the group marches toward it.
b. A sea-separated order (different land components, at least two cells of sea on the line) says
   exactly one water comment, naming the sea and how to get round it. The call is made while the
   group still stands on its old ground.
c. The water order still starts a march: a goal is set and the group closes the distance. The
   comment is not repeated once the men have left.
d. A river crossing (a river on the line, land either side) names the ford or the bridge and never
   a boat.
e. The Spanish lines are in ios/WebGame/lang_es.js.
f. No page errors.

The same file also covers the strategic map (overworld.js), whose harbour branch was only half
tested: tests/test_overworld.py covers harbours on both shores and a near shore without one.
g. Two shores that both have harbours: one water line naming the sea and the two harbours, the
   march waits out TUNE.crossHold, then sails.
h. A near shore with a harbour and a far shore without one: one water line that names the FAR
   shore, a partial march to the nearest ground that can be reached, and the men still walk.

    python3 tests/test_water_separated_march.py [--browser webkit|chromium]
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
        "localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;localStorage.setItem('pe_keys_seen2','1');")

# Find the three pairs from the map's own layers. A pair is a start cell (the civ's home) and a
# destination cell: dry (same component, no water), sea (another component, >= 2 cells of sea) and
# river (a river on the line, land either side). Components are 4-connected over w.isWalk.
FIND = """() => {
  const w = PE_OW.world(), W = w.W, H = w.H, N = W * H;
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
  /* widest run of water on the straight line, in cells, and what the run is made of */
  function profile(ax, ay, bx, by) {
    const n = Math.max(2, Math.ceil(Math.hypot(bx-ax, by-ay) * 4));
    let run = 0, best = 0, kind = null;
    for (let i = 1; i <= n; i++) {
      const x = Math.floor(ax + (bx-ax) * i / n), y = Math.floor(ay + (by-ay) * i / n);
      if (x < 0 || y < 0 || x >= W || y >= H) continue;
      const k = y * W + x, t = w.terrain[k], riv = (w.river[k] & 1) !== 0;
      if (t <= 2 || riv) { run++; if (run > best) { best = run; kind = riv ? 'river' : t === 2 ? 'lake' : 'sea'; } }
      else run = 0;
    }
    return { cells: best / 4, kind: kind };
  }
  const st = PE_WINDOW.state(), hm = PE_ROAM.home;
  const hx = Math.floor(st.c0x + (hm.x + 0.5) / st.F), hy = Math.floor(st.c0y + (hm.y + 0.5) / st.F);
  const hc = comp[hy * W + hx];
  const out = { home: [hx, hy], homeComp: hc, components: id };
  /* harbours are the map's own port nodes: the same list overworld.js counts for a crossing */
  const ports = w.nodes.filter(n => n.port > 0 && n.dock >= 0), portCount = new Map();
  ports.forEach(p => { const c = comp[p.y * W + p.x]; if (c > 0) portCount.set(c, (portCount.get(c) || 0) + 1); });
  const pc = c => portCount.get(c) || 0;
  out.homePorts = pc(hc);

  let sea = null;
  for (let r = 14; r <= 160 && !sea; r += 2) for (let k = 0; k < 720; k += 4) {
    const an = k * Math.PI / 360, bx = Math.round(hx + Math.cos(an) * r), by = Math.round(hy + Math.sin(an) * r);
    if (bx < 8 || by < 8 || bx >= W-8 || by >= H-8) continue;
    const bi = by * W + bx; if (!walk[bi] || comp[bi] === hc) continue;
    const pr = profile(hx + 0.5, hy + 0.5, bx + 0.5, by + 0.5);
    if (!(pr.kind === 'sea' && pr.cells >= 2)) continue;
    sea = { b: [bx, by], comp: comp[bi], ports: [pc(hc), pc(comp[bi])], pr: pr, dist: Math.hypot(bx-hx, by-hy) }; break;
  }
  out.sea = sea;

  /* two whole landmasses with no harbour at all: the shore where boats are owned but cannot sail from */
  const size = new Map(), rep = new Map();
  for (let i = 0; i < N; i++) { const c = comp[i]; if (c <= 0) continue; size.set(c, (size.get(c) || 0) + 1); if (!rep.has(c)) rep.set(c, i); }
  const bare = [...size.keys()].filter(c => size.get(c) >= 25 && !pc(c)).map(c => { const i = rep.get(c), x = i % W; return [c, x, (i - x) / W]; });
  let seaNoPort = null;
  for (let a = 0; a < bare.length && !seaNoPort; a++) for (let b = a + 1; b < bare.length; b++) {
    const ca = bare[a][0], ax = bare[a][1], ay = bare[a][2], cb = bare[b][0], bx = bare[b][1], by = bare[b][2], d = Math.hypot(ax-bx, ay-by);
    if (d < 14 || d > 80) continue;
    const pr = profile(ax + 0.5, ay + 0.5, bx + 0.5, by + 0.5);
    if (!(pr.kind === 'sea' && pr.cells >= 2)) continue;
    seaNoPort = { a: [ax, ay], ac: ca, b: [bx, by], bc: cb, ports: [0, 0], pr: pr, dist: d }; break;
  }
  out.seaNoPort = seaNoPort;

  let dry = null;
  for (let r = 18; r <= 60 && !dry; r += 2) for (let k = 0; k < 360; k += 5) {
    const an = k * Math.PI / 180, bx = Math.round(hx + Math.cos(an) * r), by = Math.round(hy + Math.sin(an) * r);
    if (bx < 8 || by < 8 || bx >= W-8 || by >= H-8) continue;
    const bi = by * W + bx; if (!walk[bi] || comp[bi] !== hc) continue;
    const pr = profile(hx + 0.5, hy + 0.5, bx + 0.5, by + 0.5);
    if (pr.cells > 0) continue;
    dry = { b: [bx, by], comp: comp[bi], pr: pr, dist: Math.hypot(bx-hx, by-hy) }; break;
  }
  out.dry = dry;

  let river = null;
  for (let r = 6; r <= 80 && !river; r += 2) for (let k = 0; k < 720; k += 4) {
    const an = k * Math.PI / 360, bx = Math.round(hx + Math.cos(an) * r), by = Math.round(hy + Math.sin(an) * r);
    if (bx < 8 || by < 8 || bx >= W-8 || by >= H-8) continue;
    const bi = by * W + bx; if (!walk[bi]) continue;
    const pr = profile(hx + 0.5, hy + 0.5, bx + 0.5, by + 0.5);
    if (pr.kind === 'river' && pr.cells >= 0.75) { river = { b: [bx, by], comp: comp[bi], pr: pr, dist: Math.hypot(bx-hx, by-hy) }; break; }
  }
  out.river = river;
  return out;
}"""

CELL_TO_GLOBAL = """([x, y]) => { const st = PE_WINDOW.state();
  return [Math.round((x + 0.5 - st.c0x) * st.F - 0.5), Math.round((y + 0.5 - st.c0y) * st.F - 0.5)]; }"""

# The strategic map (overworld.js) works in whole map cells, not global tiles. This finds, from the
# baked layers alone: (a) two cells on different land components with ports on both and a sea run on
# the straight line between them, and (b) a ported component and a harbour-less landmass of at least
# 25 cells across water from it. Ports are the map's own nodes (`port > 0 && dock >= 0`).
FIND_PORTS = """() => {
  const w = PE_OW.world(), W = w.W, H = w.H, N = W * H, nav = w.nav;
  const comp = new Int32Array(N).fill(-1), q = new Int32Array(N);
  let id = 0;
  for (let i = 0; i < N; i++) {
    if (comp[i] >= 0 || !w.isWalk(i % W, (i / W) | 0)) continue;
    id++; let h = 0, t = 0; q[t++] = i; comp[i] = id;
    while (h < t) {
      const j = q[h++], x = j % W, y = (j - x) / W;
      if (x > 0 && (nav[j-1] & 1) && comp[j-1] < 0) { comp[j-1] = id; q[t++] = j-1; }
      if (x < W-1 && (nav[j+1] & 1) && comp[j+1] < 0) { comp[j+1] = id; q[t++] = j+1; }
      if (y > 0 && (nav[j-W] & 1) && comp[j-W] < 0) { comp[j-W] = id; q[t++] = j-W; }
      if (y < H-1 && (nav[j+W] & 1) && comp[j+W] < 0) { comp[j+W] = id; q[t++] = j+W; }
    }
  }
  const ports = w.nodes.filter(n => n.port > 0 && n.dock >= 0);
  const portCount = new Map();
  ports.forEach(p => { const c = comp[p.y * W + p.x]; portCount.set(c, (portCount.get(c) || 0) + 1); });
  const rep = new Map(), cnt = new Map();
  for (let i = 0; i < N; i++) { const c = comp[i]; if (c <= 0) continue; cnt.set(c, (cnt.get(c) || 0) + 1); if (!rep.has(c)) rep.set(c, i); }
  function profile(ax, ay, bx, by) {
    const n = Math.max(2, Math.ceil(Math.hypot(bx-ax, by-ay) * 4));
    let run = 0, best = 0, kind = null;
    for (let i = 1; i < n; i++) {
      const x = Math.floor(ax + (bx-ax) * i / n), y = Math.floor(ay + (by-ay) * i / n);
      if (x < 0 || y < 0 || x >= W || y >= H) continue;
      const k = y * W + x, t = w.terrain[k], riv = (w.river[k] & 1) !== 0;
      if (t <= 2 || riv) { run++; if (run > best) { best = run; kind = riv ? 'river' : t === 2 ? 'lake' : 'sea'; } }
      else run = 0;
    }
    return { cells: best / 4, kind: kind };
  }
  const out = { both: null, far: null, ports: ports.length, components: id };
  for (let a = 0; a < ports.length && !out.both; a++) for (let b = a + 1; b < ports.length; b++) {
    const pa = ports[a], pb = ports[b], ca = comp[pa.y * W + pa.x], cb = comp[pb.y * W + pb.x];
    if (ca === cb) continue;
    const d = Math.hypot(pa.x - pb.x, pa.y - pb.y); if (d < 2 || d > 70) continue;
    const pr = profile(pa.x + 0.5, pa.y + 0.5, pb.x + 0.5, pb.y + 0.5);
    if (!(pr.kind === 'sea' && pr.cells >= 2)) continue;
    out.both = { a: [pa.x, pa.y], an: pa.n, ac: ca, b: [pb.x, pb.y], bn: pb.n, bc: cb, pr: pr, d: d };
  }
  let bestSize = 0;
  for (const p of ports) {
    for (const [cf, size] of cnt) {
      if (portCount.get(cf) || size < 25 || size <= bestSize) continue;
      const i = rep.get(cf), fx = i % W, fy = (i - fx) / W;
      const d = Math.hypot(fx + 0.5 - p.x - 0.5, fy + 0.5 - p.y - 0.5);
      if (d < 2 || d > 80) continue;
      const pr0 = profile(p.x + 0.5, p.y + 0.5, fx + 0.5, fy + 0.5);
      if (!(pr0.kind === 'sea' && pr0.cells >= 2)) continue;
      /* the cell of that landmass nearest the port: the shore the order walks toward */
      let fc = -1, fd = 1e9;
      for (let k = 0; k < N; k++) if (comp[k] === cf) { const x = k % W, y = (k - x) / W, dd = Math.hypot(x - p.x, y - p.y); if (dd < fd) { fd = dd; fc = k; } }
      if (fc < 0) continue;
      const fxx = fc % W, fyy = (fc - fxx) / W;
      const pr = profile(p.x + 0.5, p.y + 0.5, fxx + 0.5, fyy + 0.5);
      if (!(pr.kind === 'sea' && pr.cells >= 2)) continue;
      bestSize = size;
      out.far = { port: [p.x, p.y], portName: p.n, portComp: comp[p.y * W + p.x], far: [fxx, fyy], farComp: cf, farSize: size, pr: pr, d: fd };
    }
  }
  return out;
}"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    es = (Path(__file__).resolve().parents[1] / "ios" / "WebGame" / "lang_es.js").read_text(encoding="utf-8")
    for key in ("The sea lies between us and that ground.", "Build a boat, or march round the coast.",
                "A river lies between us and that ground.", "Find a ford or a bridge.",
                "A lake lies between us and that ground.", "March round the lake.",
                "No harbour on the far shore to sail to.", "No harbour on this shore to sail from.",
                "The boats cannot take us from this shore: there is no harbour here.",
                "The boats cannot land us on the far shore: there is no harbour there.",
                "No way through to that ground from here."):
        check('"%s":"' % key in es, "Spanish string present: " + key)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        p = ctx.new_page()
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
        p.add_init_script(SKIP)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        p.goto(URL + "#world")
        p.wait_for_timeout(1800)
        ev("PE_ROAM.begin()")
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=120000)
        p.wait_for_timeout(800)
        check(ev("PE_ROAM.ready"), "the roam world starts")
        check(ev("PE_OW.world().isWalk ? 1 : 0") == 1, "the baked world exposes its walkable layer")

        pairs = ev(FIND)
        print("pairs " + json.dumps(pairs))
        check(bool(pairs["dry"]), "a dry land-to-land pair exists (same land component, no water on the line)")
        check(bool(pairs["sea"]), "a sea-separated pair exists (another land component, >= 2 cells of sea)")
        check(bool(pairs["river"]), "a river crossing exists (a river on the line, land either side)")

        # count the toast() calls themselves: the DOM de-duplicates identical lines
        ev("""() => { window.__wt = []; const t = window.toast;
          window.toast = function (m) { let g = null; try { const q = PE_ROAM.info().group; g = [q.gx, q.gy]; } catch (_) {}
            window.__wt.push({ m: String(m), g: g }); return t.apply(this, arguments); }; }""")

        def water_calls():
            return [w for w in ev("() => window.__wt") if "lies between" in w["m"]]

        def order(pair, start=None):
            """stand on the home cell, give the order for the destination, and report the instant after it"""
            ev("PE_ROAM.cancelGoal()")
            hg = ev(CELL_TO_GLOBAL, start or pairs["home"])
            ev("([x, y]) => PE_ROAM.teleport(x, y)", hg)
            p.wait_for_timeout(250)
            bg = ev(CELL_TO_GLOBAL, pair["b"])
            ev("() => { window.__wt = []; }")
            return ev("""([gx, gy]) => { const before = PE_ROAM.info().group; PE_ROAM.go(gx, gy);
              return { calls: window.__wt, g0: before, g1: PE_ROAM.info().group, goal: PE_ROAM.info().goal }; }""", bg), bg

        def dist_to_goal():
            return ev("() => { const g = PE_ROAM.info().group, q = PE_ROAM.info().goal; return q ? Math.hypot(q.x - g.gx, q.y - g.gy) : null; }")

        # ------------------------------------------------ a: a dry land-to-land order stays silent
        if pairs["dry"]:
            dry = pairs["dry"]
            check(dry["comp"] == pairs["homeComp"] and dry["pr"]["cells"] == 0,
                  "dry pair is on the home land component and crosses no water (%s)" % json.dumps(dry["pr"]))
            r, bg = order(dry)
            check(r["goal"] is not None and abs(r["goal"]["x"] - bg[0]) <= 1.5 and abs(r["goal"]["y"] - bg[1]) <= 1.5,
                  "a dry order still sets the tapped ground as the goal (%s)" % json.dumps(r["goal"]))
            check(not water_calls(), "a dry land march says nothing about water (%s)" % json.dumps(r["calls"]))
            d0 = dist_to_goal()
            ev("PE_ROAM.ff(60)")
            p.wait_for_timeout(100)
            d1 = dist_to_goal()
            check(d0 is not None and (d1 is None or d1 < d0 - 1),
                  "the dry march starts at once (%.1f -> %s tiles)" % (d0 or 0, "arrived" if d1 is None else "%.1f" % d1))

        # ------------------------------------------- b/c: water separates the two ends
        if pairs["sea"]:
            sea = pairs["sea"]
            check(sea["comp"] != pairs["homeComp"], "the sea end is on another land component (%s != %s)" % (sea["comp"], pairs["homeComp"]))
            check(sea["pr"]["kind"] == "sea" and sea["pr"]["cells"] >= 2,
                  "the straight line crosses a sea run of %.2f cells" % sea["pr"]["cells"])
            r, bg = order(sea)
            wc = water_calls()
            check(len(wc) == 1, "exactly one water comment before the men move (%s)" % json.dumps(r["calls"]))
            check(len(wc) == 1 and wc[0]["m"].startswith("The sea lies between us and that ground."),
                  "the comment names the sea (%s)" % json.dumps(wc))
            check(len(wc) == 1 and wc[0]["m"] == "The sea lies between us and that ground. Build a boat, or march round the coast.",
                  "no ship owned: the old sea line is unchanged (%s)" % json.dumps(wc))
            check(len(wc) == 1 and wc[0]["g"] == [r["g0"]["gx"], r["g0"]["gy"]],
                  "the comment is made while the group still stands on its old ground (%s)" % json.dumps(wc))
            check(r["g0"] == r["g1"], "the group has not moved in the turn the comment is made")
            check(r["goal"] is not None and abs(r["goal"]["x"] - bg[0]) <= 1.5 and abs(r["goal"]["y"] - bg[1]) <= 1.5,
                  "the water order still sets the tapped ground as the goal (%s)" % json.dumps(r["goal"]))
            d0 = dist_to_goal()
            ev("PE_ROAM.ff(60)")
            p.wait_for_timeout(120)
            d1 = dist_to_goal()
            check(d0 is not None and (d1 is None or d1 < d0 - 1),
                  "the march still starts and closes the distance (%.1f -> %s tiles)" % (d0 or 0, "arrived" if d1 is None else "%.1f" % d1))
            check(len(water_calls()) == 1, "the comment is not repeated after the men have left (%s)" % json.dumps(water_calls()))

        # ------------------------- 1/2/4: the same sea line once the player owns a carrying hull
        np = pairs["seaNoPort"]
        check(bool(np), "two landmasses with no harbour at all exist (%s)" % json.dumps(np))
        if np:
            check(np["pr"]["kind"] == "sea" and np["pr"]["cells"] >= 2,
                  "the no-harbour shores are separated by %.2f cells of sea" % np["pr"]["cells"])
            pc = ev("([a, b]) => PE_OW.portCounts(a[0] + 0.5, a[1] + 0.5, b[0] + 0.5, b[1] + 0.5)", [np["a"], np["b"]])
            check(pc["near"] == 0 and pc["far"] == 0 and pc["nearComp"] != pc["farComp"],
                  "the game counts no harbour on either shore (%s)" % json.dumps(pc))
            check(ev("PE_SHIPS.hasCarrier()") is False, "the fresh roam world owns no ship that can carry a march")
            r, bg = order(np, np["a"])
            wc = water_calls()
            check(len(wc) == 1 and wc[0]["m"] == "The sea lies between us and that ground. Build a boat, or march round the coast.",
                  "no ship owned on a harbourless shore: the old line (%s)" % json.dumps(wc))
            check(r["g0"] == r["g1"], "no ship: the group has not moved in the turn the comment is made")
            d0 = dist_to_goal()
            ev("PE_ROAM.ff(60)")
            p.wait_for_timeout(100)
            d1 = dist_to_goal()
            check(d0 is not None and (d1 is None or d1 < d0 - 1),
                  "no ship: the march still starts (%.1f -> %s tiles)" % (d0 or 0, "arrived" if d1 is None else "%.1f" % d1))

            # own a carrack: the boats are real, so the missing thing is the harbour, never another boat
            ev("""() => { const st = PE_WINDOW.state(), g = PE_ROAM.info().group;
              const u = mkUnit(0, 'carrack', g.gx - st.ox + 0.5, g.gy - st.oy + 0.5);
              u.order = { type: 'idle' }; u.path = null; return u.id; }""")
            p.wait_for_timeout(150)
            check(ev("PE_SHIPS.hasCarrier()") is True, "the player now owns a carrack that can carry men")
            r, bg = order(np, np["a"])
            wc = water_calls()
            near = ("The sea lies between us and that ground. "
                    "The boats cannot take us from this shore: there is no harbour here.")
            check(len(wc) == 1 and wc[0]["m"] == near,
                  "ships owned, no harbour on this shore: the line names this shore (%s)" % json.dumps(wc))
            check(len(wc) == 1 and "Build a boat" not in wc[0]["m"],
                  "and never tells him to build a boat he already owns (%s)" % json.dumps(wc))
            check(len(wc) == 1 and wc[0]["g"] == [r["g0"]["gx"], r["g0"]["gy"]] and r["g0"] == r["g1"],
                  "the comment is made while the men still stand on their old ground (%s)" % json.dumps(wc))
            d0 = dist_to_goal()
            ev("PE_ROAM.ff(60)")
            p.wait_for_timeout(100)
            d1 = dist_to_goal()
            check(d0 is not None and (d1 is None or d1 < d0 - 1),
                  "the water order still marches after the comment (%.1f -> %s tiles)" % (d0 or 0, "arrived" if d1 is None else "%.1f" % d1))

            # a finished Harbor of the player's own on this shore: the far shore is the one now missing
            ev("""() => { const st = PE_WINDOW.state(), g = PE_ROAM.info().group, gx = Math.round(g.gx), gy = Math.round(g.gy);
              const key = 'zz-test-dock'; let rec = st.dormant.get(key);
              if (!rec) { rec = { units: [], buildings: [], res: null, resGen: false }; st.dormant.set(key, rec); }
              rec.buildings.push({ kind: 'bld', type: 'dock', team: 0, done: true, dead: false, tx: gx - 1, ty: gy - 1, size: 3, cx: gx, cy: gy, hp: 700, maxhp: 700 });
              return [gx, gy]; }""")
            r, bg = order(np, np["a"])
            wc = water_calls()
            farline = ("The sea lies between us and that ground. "
                       "The boats cannot land us on the far shore: there is no harbour there.")
            check(len(wc) == 1 and wc[0]["m"] == farline,
                  "a finished Harbor on this shore: the line names the FAR shore (%s)" % json.dumps(wc))
            check(len(wc) == 1 and "Build a boat" not in wc[0]["m"] and "this shore" not in wc[0]["m"],
                  "and neither asks for another boat nor blames this shore (%s)" % json.dumps(wc))

        # --------------------------------------------------- d: a river names the ford, never a boat
        if pairs["river"]:
            river = pairs["river"]
            check(river["pr"]["kind"] == "river", "the river pair crosses a river (%.2f cells)" % river["pr"]["cells"])
            r, bg = order(river)
            wc = water_calls()
            check(len(wc) == 1 and wc[0]["m"].startswith("A river lies between us and that ground."),
                  "exactly one river comment (%s)" % json.dumps(wc))
            check(len(wc) == 1 and ("ford" in wc[0]["m"] or "bridge" in wc[0]["m"]),
                  "the river comment names the ford or the bridge (%s)" % json.dumps(wc))
            check(len(wc) == 1 and "boat" not in wc[0]["m"].lower(),
                  "a river never says build a boat (%s)" % json.dumps(wc))
            check(r["goal"] is not None and dist_to_goal() is not None, "the river order sets a goal (%s)" % json.dumps(r["goal"]))

        # ------------------------- g/h: the strategic map (overworld.js), harbour on one shore or both
        ow = br.new_context(viewport={"width": 1100, "height": 620}).new_page()
        ow.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append("overworld: " + str(e)))
        ow.add_init_script(SKIP)
        ow.goto(URL + "#world")
        ow.wait_for_timeout(1500)
        ow.evaluate("PE_OW.open()")
        ow.wait_for_function("PE_OW.state().ready && PE_OW.state().army", timeout=90000)
        ow.wait_for_timeout(300)
        check(ow.evaluate("PE_OW.state().ready"), "the strategic map starts")
        # overworld.js keeps its own toast (a local function writing #owToast), so counting the DOM
        # writes is the only honest way to see one call; the setter still forwards to the real DOM
        ow.evaluate("""() => { window.__wt = []; const el = document.getElementById('owToast');
          const d = Object.getOwnPropertyDescriptor(Node.prototype, 'textContent');
          Object.defineProperty(el, 'textContent', { configurable: true,
            get: function () { return d.get.call(this); },
            set: function (v) { window.__wt.push(String(v)); d.set.call(this, v); } }); }""")
        owp = ow.evaluate(FIND_PORTS)
        print("ports " + json.dumps(owp))
        check(owp["ports"] > 0, "the map has harbour nodes (%d)" % owp["ports"])

        def ow_water_calls():
            return [m for m in ow.evaluate("() => window.__wt") if "lies between" in m]

        def ow_order(at, target):
            """warp onto a cell, clear the calls, give one order, and report the instant after"""
            ow.evaluate("([x, y]) => PE_OW.econ.warp(x, y)", [at[0] + 0.5, at[1] + 0.5])
            ow.wait_for_timeout(150)
            ow.evaluate("() => { window.__wt = []; }")
            return ow.evaluate("""([tx, ty]) => { const b = PE_OW.state().army; const r = PE_OW.orderTo(tx, ty); const s = PE_OW.state();
              return { b: b, r: r, toast: s.toast, route: s.route, hold: s.hold, moving: s.moving }; }""", target)

        # g: both shores have a harbour -> the crossing is named and the march waits, then sails
        both = owp["both"]
        check(bool(both), "two shores with harbours and sea between them exist (%s)" % json.dumps(both))
        if both:
            check(both["pr"]["kind"] == "sea" and both["pr"]["cells"] >= 2,
                  "the straight line between the two harbours crosses %.2f cells of sea" % both["pr"]["cells"])
            r = ow_order(both["a"], both["b"])
            wc = ow_water_calls()
            check(r["r"]["ok"] and r["r"]["route"] == "sail" and r["route"] == "sail",
                  "a far tap with a harbour on both shores sails (%s)" % json.dumps(r["r"]))
            check(len(wc) == 1 and wc[0].startswith("The sea lies between us and that ground."),
                  "exactly one water line before the crossing starts (%s)" % json.dumps(wc))
            check(len(wc) == 1 and "sails from there to" in wc[0],
                  "the line names the crossing (%s)" % json.dumps(wc))
            check(0 < r["hold"] <= 0.7 and r["moving"],
                  "the crossing holds the army for a readable beat, then marches (%s s, moving %s)" % (r["hold"], r["moving"]))
            a0 = r["b"]
            ow.evaluate("PE_OW.advance(0.2)")
            check(ow.evaluate("PE_OW.state().army") == a0, "the crossing waits out the comment before the army moves")
            ow.evaluate("PE_OW.advance(0.6)")
            ow.evaluate("PE_OW.advance(2.0)")
            a1 = ow.evaluate("PE_OW.state().army")
            check(a0 != a1, "the army moves on after the hold (%s -> %s)" % (json.dumps(a0), json.dumps(a1)))

        # h: a harbour on the near shore, none on the far one -> the far shore is named, and the men walk
        far = owp["far"]
        check(bool(far), "a harbour-less landmass across water from a harbour exists (%s)" % json.dumps(far))
        if far:
            check(far["pr"]["kind"] == "sea" and far["pr"]["cells"] >= 2,
                  "the line from the harbour to that landmass crosses %.2f cells of sea" % far["pr"]["cells"])
            r = ow_order(far["port"], far["far"])
            wc = ow_water_calls()
            check(r["r"]["reason"] == "noport" and r["r"].get("partial") and r["moving"],
                  "no harbour on the far shore: a partial march, not a stall (%s)" % json.dumps(r["r"]))
            check(len(wc) == 1 and wc[0].startswith("The sea lies between us and that ground."),
                  "exactly one water line (%s)" % json.dumps(wc))
            check(len(wc) == 1 and "No harbour on the far shore to sail to." in wc[0],
                  "the line names the FAR shore, the one without a harbour (%s)" % json.dumps(wc))
            check(len(wc) == 1 and "this shore" not in wc[0],
                  "and never blames the shore the army stands on (%s)" % json.dumps(wc))
            check(len(wc) == 1 and "Build a boat" in wc[0],
                  "the line tells the player a boat is what crosses the sea (%s)" % json.dumps(wc))
            d0 = math.hypot(r["b"]["x"] - far["far"][0] - 0.5, r["b"]["y"] - far["far"][1] - 0.5)
            ow.evaluate("PE_OW.advance(5.0)")
            a1 = ow.evaluate("PE_OW.state().army")
            d1 = math.hypot(a1["x"] - far["far"][0] - 0.5, a1["y"] - far["far"][1] - 0.5)
            check(d1 < d0 - 1.0, "the men still walk toward the nearest reachable ground (%.1f -> %.1f cells in 5 s)" % (d0, d1))

        # i: the no-route words for every kind of water. A lake takes no ship and a river is crossed
        # dry, so only the open sea may answer "build a boat"; and a pair of harbours with no lane
        # between them is not a boat problem either.
        nl = lambda kind, near, far: ow.evaluate("([k,n,f]) => PE_OW.noportLine(k,n,f)", [kind, near, far])
        sea_line = nl("sea", 1, 0)
        check("The sea lies between us and that ground." in sea_line and "Build a boat" in sea_line,
              "open sea: the line names the sea and the boat (%s)" % json.dumps(sea_line))
        lake_line = nl("lake", 1, 0)
        check("A lake lies between us and that ground." in lake_line and "boat" not in lake_line.lower(),
              "a lake never says build a boat (%s)" % json.dumps(lake_line))
        check("March round the lake." in lake_line, "a lake says to march round it (%s)" % json.dumps(lake_line))
        check("harbour" not in lake_line.lower(), "a lake mentions no harbour, since no ship sails it (%s)" % json.dumps(lake_line))
        river_line = nl("river", 1, 0)
        check("A river lies between us and that ground." in river_line and "boat" not in river_line.lower(),
              "a river never says build a boat (%s)" % json.dumps(river_line))
        check("ford" in river_line or "bridge" in river_line,
              "a river names the ford or the bridge (%s)" % json.dumps(river_line))
        check("harbour" not in river_line.lower(), "a river mentions no harbour (%s)" % json.dumps(river_line))
        nofrom_line = nl("sea", 0, 1)
        check("No harbour on this shore to sail from." in nofrom_line and "Build a boat" in nofrom_line,
              "no harbour on the near shore: it says so and names the boat (%s)" % json.dumps(nofrom_line))
        both_line = nl("sea", 1, 1)
        check("No way through to that ground from here." in both_line and "boat" not in both_line.lower(),
              "both shores have a harbour: no boat advice, just the plain answer (%s)" % json.dumps(both_line))

        # 2/3/4: the same map once the player owns a carrying hull. The sail line must not change; the
        # no-route lines must name the missing shore and stop telling him to build a boat.
        ow.evaluate("() => { const u = mkUnit(0, 'carrack', 1.5, 1.5); u.order = { type: 'idle' }; u.path = null; return u.id; }")
        ow.wait_for_timeout(100)
        check(ow.evaluate("PE_SHIPS.hasCarrier()") is True, "the map page sees the player's carrack")
        near_line = ("The sea lies between us and that ground. "
                     "The boats cannot take us from this shore: there is no harbour here.")
        far_line = ("The sea lies between us and that ground. "
                    "The boats cannot land us on the far shore: there is no harbour there.")
        if both:
            r = ow_order(both["a"], both["b"])
            wc = ow_water_calls()
            check(r["r"]["ok"] and r["r"]["route"] == "sail" and r["route"] == "sail",
                  "ships owned, both shores have a harbour: the crossing still sails (%s)" % json.dumps(r["r"]))
            check(len(wc) == 1 and "sails from there to" in wc[0] and "Build a boat" not in wc[0],
                  "the crossing line is unchanged (%s)" % json.dumps(wc))
            a0 = r["b"]
            ow.evaluate("PE_OW.advance(0.2)")
            check(ow.evaluate("PE_OW.state().army") == a0, "the crossing still waits out the comment first")
            ow.evaluate("PE_OW.advance(0.6)")
            ow.evaluate("PE_OW.advance(1.0)")
            check(ow.evaluate("PE_OW.state().army") != a0, "then the army moves")
        if far:
            r = ow_order(far["port"], far["far"])
            wc = ow_water_calls()
            check(len(wc) == 1 and wc[0] == far_line,
                  "ships owned, no harbour on the far shore: the line names that shore (%s)" % json.dumps(wc))
            check(len(wc) == 1 and "Build a boat" not in wc[0],
                  "and never tells him to build a boat he already owns (%s)" % json.dumps(wc))
            check(r["r"]["reason"] == "noport" and r["r"].get("partial") and r["moving"] and 0 < r["hold"] <= 0.7,
                  "the far shore still gets a held partial march (%s)" % json.dumps(r["r"]))
            a0 = r["b"]
            ow.evaluate("PE_OW.advance(0.2)")
            check(ow.evaluate("PE_OW.state().army") == a0, "the far-shore comment is read before the men move")
            ow.evaluate("PE_OW.advance(0.6)")
            ow.evaluate("PE_OW.advance(2.0)")
            check(ow.evaluate("PE_OW.state().army") != a0, "then the men walk")
        if np:
            r = ow_order(np["a"], np["b"])
            wc = ow_water_calls()
            check(len(wc) == 1 and wc[0] == near_line,
                  "ships owned, no harbour on this shore: the line names this shore (%s)" % json.dumps(wc))
            check(len(wc) == 1 and "Build a boat" not in wc[0],
                  "and never tells him to build a boat he already owns (%s)" % json.dumps(wc))
            check(r["r"]["reason"] == "noport" and r["r"].get("partial") and r["moving"] and 0 < r["hold"] <= 0.7,
                  "the near shore still gets a held partial march (%s)" % json.dumps(r["r"]))
            a0 = r["b"]
            ow.evaluate("PE_OW.advance(0.2)")
            check(ow.evaluate("PE_OW.state().army") == a0, "the near-shore comment is read before the men move")
            ow.evaluate("PE_OW.advance(0.6)")
            ow.evaluate("PE_OW.advance(2.0)")
            check(ow.evaluate("PE_OW.state().army") != a0, "then the men walk")

        check(not errors, "no page errors (%s)" % "; ".join(errors[:3]))
        br.close()

    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
