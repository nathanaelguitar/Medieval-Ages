#!/usr/bin/env python3
"""Headless WebKit checks for the save/load layer (ios/WebGame/save.js, docs/SAVE_V1.md), against file:// as the iOS app loads it.

    python3 tests/test_save.py [--browser webkit|chromium] [--out DIR]

index.html does not load save.js yet, so it is injected with add_script_tag. Pages are the skirmish (CAMP null).

a. A mid-game skirmish (Castle Age, 24 buildings, gatherers, builders, fighters, garrisons, rally flags, production queues, queued
   orders, a ram with soldiers inside, an AI enemy) runs 60 s, is serialized, round-tripped through a JSON string, hydrated into a
   FRESH page, and an independent generic dump of the live world (every field except the named renderer-only ones) must match the
   source world: ids, positions (1e-6), hp, orders, queues, resources, grid / elev / tiles hashes, resMap, gateAt, stakeAt.
b. Both worlds then run 30 s from the same snapshot with Math.random replaced by the same LCG; the dumps must stay equal every 5 s
   (proof that nothing hidden was dropped). A second run leaves PELoad.typeReady real, to show what the sprite gate does.
c. Snapshot size caps (raw JSON and gzip), and PE_SAVE.pack/unpack.
d. hydrate rejects wrong-version / corrupt / truncated / dangling snapshots without throwing and without touching the world, and a
   constructor failing halfway rolls the world back; a campaign mission is refused by serialize().
e. Autosave: localStorage 'pe_save_v1', last good kept when the quota is hit, fallback to :prev on corruption, summary().
f. Fog of war (not used by skirmishes today) round-trips its explored plane.
g. In-flight projectiles (arrows, stone, bolt, cannon ball) with their Set / reference fields round-trip and keep flying alike.
h. hydrate leaves the game started and paused without the title flow, does not consume the random stream, and the game then runs.
No page errors (but the audio decode error Linux WebKit always raises).
"""
import argparse
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
import test_mounted_shooters as T
from test_mounted_shooters import run, open_game

ROOT = Path(__file__).resolve().parents[1]
SAVE_JS = ROOT / "ios" / "WebGame" / "save.js"

# ---------------------------------------------------------------------------------------------------------------- scenario
SCENARIO = r"""((opts) => {
  const lvl = (opts && opts.level) || 8;
  document.getElementById('startBtn').click();
  applyLevel(lvl);
  advanceAge(0); advanceAge(1);
  res[0] = {w: 4000, f: 4000, g: 4000, s: 4000}; res[1] = {w: 900, f: 900, g: 900, s: 900};
  paused = true;
  const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
  const place = (type, team, rmin) => {
    const sz = DEFS[type].size, c = buildings.find(b => b.team === team && b.type === 'tc');
    for (let r = rmin || 4; r < 24; r++) for (let a = 0; a < 40; a++) {
      const x = Math.round(c.cx + Math.cos(a / 40 * 6.283) * r - sz / 2), y = Math.round(c.cy + Math.sin(a / 40 * 6.283) * r - sz / 2);
      if (canPlace(x - 1, y - 1, sz + 2)) return [x, y];
    }
    return null;
  };
  const B = {};
  for (const type of ['barracks', 'stable', 'siege', 'castle', 'market', 'mill', 'woodyard', 'mine', 'tower', 'farm', 'farm', 'house', 'house', 'house', 'house', 'house']) {
    const p = place(type, 0); if (!p) continue;
    const b = mkBuilding(0, type, p[0], p[1], true); (B[type] = B[type] || []).push(b);
  }
  // a wall line: archer stakes, stone wall, a gate, on the first free run of 7 tiles around the Town Center
  {
    const run7 = (cx, cy) => { for (let i = 0; i < 7; i++) if (!canPlace(cx + i, cy, 1)) return false; return true; };
    let done = false;
    for (let r = 6; r < 22 && !done; r++) for (let a = 0; a < 48 && !done; a++) {
      const x = Math.round(tc.cx + Math.cos(a / 48 * 6.283) * r), y = Math.round(tc.cy + Math.sin(a / 48 * 6.283) * r);
      if (!run7(x, y)) continue;
      ['palisade', 'palisade', 'palisade', 'stonewall', 'stonewall', 'gate', 'stonewall'].forEach((type, i) => { const b = mkBuilding(0, type, x + i, y, true); (B[type] = B[type] || []).push(b); });
      done = true;
    }
  }
  // an unfinished house with a builder
  { const p = place('house', 0, 6); if (p) { const b = mkBuilding(0, 'house', p[0], p[1], false, {w: 30}); b.progress = 0.4; B.pend = b; } }
  recalcPop(); popCap[0] = popCap[1] = 200;
  const V = []; for (let i = 0; i < 12; i++) { const s = freeTileAround(tc); V.push(mkUnit(0, 'vill', s[0] + 0.5, s[1] + 0.5)); }
  const kinds = ['tree', 'berry', 'gold', 'stone', 'boar', 'sheep', 'tree', 'tree', 'berry', 'gold'];
  V.slice(0, 10).forEach((u, i) => { const r = findResByKind(kinds[i], u.x, u.y, 40); if (r) setGather(u, r); });
  if (B.farm && B.farm[0]) setGather(V[10], B.farm[0]);
  if (B.pend) assignBuild(V[11], B.pend);
  const S = {};
  const sp = (type, k) => { const s = freeTileAround(B.barracks ? B.barracks[0] : tc); const u = mkUnit(0, type, s[0] + 0.5, s[1] + 0.5 + k * 0.01); (S[type] = S[type] || []).push(u); return u; };
  for (let i = 0; i < 4; i++) sp('swords', i); for (let i = 0; i < 4; i++) sp('archer', i); for (let i = 0; i < 2; i++) sp('pike', i);
  sp('knight', 0); sp('hob', 0); sp(civ(0, 'mshoot') || 'mxbow', 0);
  const sw = (B.siege || [])[0];
  if (sw) for (const t of ['ram', 'mangonel', 'springald', 'cannon']) { const s = freeTileAround(sw); const u = mkUnit(0, t, s[0] + 0.5, s[1] + 0.5); (S[t] = S[t] || []).push(u); }
  if (S.ram) boardRam(S.swords.slice(0, 2), S.ram[0]);
  const tw = (B.tower || [])[0], cs = (B.castle || [])[0];
  garrisonVillagers(V.slice(0, 3), tc);
  if (tw) { enterGarrison(S.archer[0], tw); enterGarrison(S.archer[1], tw); }
  if (cs) { enterGarrison(S.archer[2], cs); enterGarrison(V[3], cs); }
  if (B.barracks) B.barracks[0].rally = {x: tc.cx + 5, y: tc.cy + 2};
  if (B.mill) { const r = findResByKind('berry', tc.cx, tc.cy, 40); if (r) { B.mill[0].rally = {x: r.gx, y: r.gy}; B.mill[0].rallyRes = r; } }
  tc.rally = {x: tc.cx + 3, y: tc.cy + 3}; { const r = findResByKind('tree', tc.cx, tc.cy, 40); if (r) tc.rallyRes = r; }
  for (let i = 0; i < 3; i++) tryQueue(tc, 'vill');
  if (B.barracks) { tryQueue(B.barracks[0], 'swords'); tryQueue(B.barracks[0], 'archer'); tryQueue(B.barracks[0], 'pike'); }
  if (B.stable) { tryQueue(B.stable[0], 'knight'); tryQueue(B.stable[0], 'hob'); }
  if (sw) { tryQueue(sw, 'ram'); tryQueue(sw, 'cannon'); }
  if (cs) { const u = civ(0, 'unique'); if (u) tryQueue(cs, u); }
  const goalx = tc.cx - 6, goaly = tc.cy - 3;
  S.swords[2].order = {type: 'move'}; setPath(S.swords[2], goalx, goaly);
  S.swords[3].order = {type: 'amove', x: goalx + 2, y: goaly, tgt: null}; setPath(S.swords[3], goalx + 2, goaly);
  { const u = S.pike[0]; const r = findResByKind('tree', u.x, u.y, 40);
    u.order = {type: 'move', wp: 1}; setPath(u, goalx, goaly + 3);
    u.oq = [{t: 'move', x: goalx + 3, y: goaly + 3}, {t: 'move', x: goalx, y: goaly - 3}]; if (r) u.oq.push({t: 'gather', r}); }
  const E = [];
  for (let i = 0; i < 6; i++) { const e = mkUnit(1, i % 3 === 0 ? 'archer' : 'swords', S.swords[0].x + 5 + i * 0.4, S.swords[0].y + 1 + (i % 2)); E.push(e); }
  E.forEach(e => { e.order = {type: 'amove', x: tc.cx, y: tc.cy, tgt: null}; setPath(e, tc.cx, tc.cy); });
  S.archer[3].order = {type: 'attack', target: E[1]}; S.swords[0].order = {type: 'attack', target: E[0]};
  ai.next = 5; ai.wave = 2;
  selection = [S.swords[0], S.archer[3], tc]; groups[1] = [S.swords[0], S.swords[1]]; groups[2] = V.slice(0, 3);
  return {buildings: buildings.length, units: units.length, enemies: E.map(e => e.id)};
})"""

# engines, a tower and a castle against stationary enemies, so projectiles of every kind are in the air
ARROWS = r"""(() => {
  document.getElementById('startBtn').click();
  applyLevel(6); advanceAge(0); advanceAge(1);
  res[0] = {w: 4000, f: 4000, g: 4000, s: 4000}; paused = true; popCap[0] = popCap[1] = 200;
  const tc = buildings.find(b => b.team === 0 && b.type === 'tc');
  let x0 = null, y0 = null;
  for (let r = 9; r < 30 && x0 === null; r++) for (let k = 0; k < 32; k++) {
    const x = tc.cx + Math.cos(k / 32 * 6.283) * r, y = tc.cy + Math.sin(k / 32 * 6.283) * r; let ok = true;
    for (let j = -2; j <= 12 && ok; j++) for (let i = -2; i <= 12 && ok; i++) if (!passable(Math.floor(x + i), Math.floor(y + j), 0)) ok = false;
    if (ok) { x0 = x; y0 = y; break; }
  }
  const mk = (t, x, y) => mkUnit(0, t, x, y);
  const eng = [mk('mangonel', x0, y0), mk('springald', x0 + 1, y0 + 1), mk('cannon', x0 + 2, y0 + 2), mk('archer', x0 + 3, y0), mk('archer', x0 + 3, y0 + 1)];
  const foes = [];
  for (let k = 0; k < 5; k++) { const f = mkUnit(1, 'swords', x0 + 7 + (k % 2) * 0.6, y0 + 1 + k * 0.7); f.hold = true; f.cd = 1e9; f.hp = f.maxhp = 900; f.order = {type: 'idle'}; foes.push(f); }
  eng.forEach((u, i) => { u.order = {type: 'attack', target: foes[i % foes.length]}; u.path = null; u.nT = 0; });
  return {x0, y0};
})()"""

# an independent, generic dump of the live world: every own field except the renderer-only ones named here (these are NOT save.js's
# lists: the point is to catch state hydrate failed to restore); references become ids, typed arrays become hashes
DUMP = r"""(() => {
  const IGN = new Set(['flash', 'drove', 'lpx', 'lpy', 'trail', 'gateAt_', 'gateOpen', 'dustT', 'smk', 'popT', 'sailT', 'sailV', 'sailA', 'mv', 'hd']);   // hd: the sprite heading, re-derived by the renderer every frame (trackHeading), so it is not logic
  const um = new Map(units.map(u => [u, u.id])), bm = new Map(buildings.map(b => [b, b.id])), rm = new Map(resources.map((r, i) => [r, i]));
  const norm = v => {
    if (v === null || v === undefined) return null;
    const t = typeof v;
    if (t === 'number') return Number.isFinite(v) ? v : String(v);
    if (t === 'string' || t === 'boolean') return v;
    if (t === 'function') return '<fn>';
    if (Array.isArray(v)) return v.map(norm);
    if (v instanceof Set) return {set: [...v].map(norm).sort((a, b) => JSON.stringify(a) < JSON.stringify(b) ? -1 : 1)};
    if (um.has(v)) return '#u' + um.get(v);
    if (bm.has(v)) return '#b' + bm.get(v);
    if (rm.has(v)) return '#r' + rm.get(v);
    if (v.kind === 'unit') return 'ghost:u' + v.id;
    if (v.kind === 'bld') return 'ghost:b' + v.id;
    if (typeof v.tx === 'number' && typeof v.gx === 'number' && 'amt' in v) return 'ghost:r' + v.kind + '@' + v.tx + ',' + v.ty;
    const o = {}; for (const k of Object.keys(v).sort()) if (!IGN.has(k) && k[0] !== '_') o[k] = norm(v[k]); return o;
  };
  const ent = o => { const r = {}; for (const k of Object.keys(o).sort()) if (!IGN.has(k) && k[0] !== '_' && o[k] !== undefined) r[k] = norm(o[k]); return r; };
  const fnv = a => { let h = 0x811c9dc5; for (let i = 0; i < a.length; i++) { h ^= (typeof a[i] === 'string' ? a[i].length * 31 + a[i].charCodeAt(1) : a[i]) & 0xffffffff; h = Math.imul(h, 16777619) >>> 0; } return h; };
  const q = a => Array.from(a, x => Math.round(x * 1e6));
  return {
    time, uid, AGE: [...AGE], res: JSON.parse(JSON.stringify(res)), popCap: [...popCap], ai: {...ai}, level, civ: [...TEAM_CIV], col: [...TEAM_COL],
    units: units.filter(u => !u.dead).map(ent), buildings: buildings.filter(b => !b.dead).map(ent), resources: resources.map(ent),
    arrows: arrows.filter(a => !a.dead).map(ent),
    hash: {grid: fnv(grid), elev: fnv(elev), tiles: fnv(tiles), decor: fnv(decor), waterD: fnv(waterD), vh: fnv(q(vhCache)), tileCol: fnv(Array.from(tileCol).map(c => c || '??'))},
    resMap: [...resMap.entries()].map(([k, r]) => [k, rm.get(r)]).sort((a, b) => a[0] - b[0]),
    gateAt: [...gateAt.entries()].sort((a, b) => a[0] - b[0]),
    stakeAt: [...stakeAt.entries()].map(([k, b]) => [k, bm.get(b)]).sort((a, b) => a[0] - b[0]),
    selection: selection.map(norm), groups: groups.map(g => g ? g.filter(x => um.has(x) || bm.has(x)).map(norm) : null).map(g => g && g.length ? g : null),
    fog: FOG ? {n: FOG.n, exp: fnv(FOG.exp)} : null,
  };
})()"""

STEP = "((secs) => { const dt = 1 / 30; for (let i = 0; i < Math.round(secs * 30); i++) { time += dt; update(dt); } return time; })"
# the same, with Math.random replaced by a fixed LCG INSIDE the same evaluate: the page's own rAF render also draws from Math.random
# between our calls, so a stream seeded in an earlier call would drift
STEPS = "(([secs, seed]) => { let s = seed >>> 0; Math.random = () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; }; const dt = 1 / 30; for (let i = 0; i < Math.round(secs * 30); i++) { time += dt; update(dt); } return time; })"
SEED = "((seed) => { let s = seed >>> 0; Math.random = () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; }; })"
# playS draws its pitch jitter from Math.random only when an AudioContext + decoded bank exist (page A clicked Begin, a freshly hydrated page has
# not), which shifts the stream: a known gap (docs/SAVE_V1.md), neutralised here in BOTH pages
QUIET = "(() => { playS = () => false; })"
NO_GATE = "(() => { QUIET_(); if (typeof PELoad !== 'undefined') PELoad.typeReady = () => true; })".replace("QUIET_()", "playS = () => false")
QUIET_ONLY = QUIET


def diffs(a, b, path="", out=None, tol=1e-6, stat=None):
    """structural diff; floats within tol are equal; stat['max'] tracks the largest float deviation seen"""
    if out is None:
        out = []
    if stat is None:
        stat = {"max": 0.0}
    if len(out) >= 12:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{path}.{k}: missing in A (B={json.dumps(b[k])[:80]})")
            elif k not in b:
                out.append(f"{path}.{k}: missing in B (A={json.dumps(a[k])[:80]})")
            else:
                diffs(a[k], b[k], f"{path}.{k}", out, tol, stat)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diffs(x, y, f"{path}[{i}]", out, tol, stat)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        d = abs(a - b)
        stat["max"] = max(stat["max"], d)
        if d > tol:
            out.append(f"{path}: {a} vs {b}")
    elif a != b:
        out.append(f"{path}: {json.dumps(a)[:80]} vs {json.dumps(b)[:80]}")
    return out


def fresh(ctx, errors, tag, civ="sco", foe="eng"):
    page = open_game(ctx, civ, foe, errors, "#menu")
    page.add_script_tag(path=str(SAVE_JS))
    return page


def wait_started(page, ms=20000):
    try:
        page.wait_for_function("started === true", timeout=ms)
        return True
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--out", default="/tmp/save_out")
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    errors, fails = [], []
    info = {}

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620}, device_scale_factor=1)

        # ------------------------------------------------------------------ a. build, run 60 s, serialize
        A = fresh(ctx, errors, "A")
        info["scenario"] = run(A, SCENARIO, {"level": 8})
        check(wait_started(A), "page A: the match started (Begin -> PELoad.gate -> started)")
        run(A, "paused = true")
        run(A, NO_GATE)
        unclassified = set()
        sweep, seen_orders, seen_feat = [], set(), set()
        Bsweep = fresh(ctx, errors, "Bsweep")
        run(Bsweep, QUIET)
        checkpoints = [1, 3, 6, 10, 15, 20, 30, 40, 50, 60]
        t = 0
        for cp in checkpoints:                    # run on, and at each checkpoint round-trip the world into a (re-used) page
            run(A, STEP, cp - t); t = cp
            unclassified.update(run(A, "PE_SAVE.audit()"))
            feat = run(A, """(() => { const f = []; if (units.some(u => u.oq && u.oq.length)) f.push('oq'); if (arrows.length) f.push('arrows');
              if (units.some(u => u.garrisoned)) f.push('garrison'); if (buildings.some(b => b.queue.length)) f.push('queue'); if (buildings.some(b => !b.done)) f.push('unfinished');
              if (units.some(u => u.order.type === 'attack' && !u.order.auto)) f.push('attack'); if (units.some(u => u.order.type === 'attack' && u.order.auto)) f.push('auto-attack');
              if (units.some(u => u.order.type === 'amove')) f.push('amove'); if (units.some(u => u.order.type === 'build')) f.push('build');
              if (units.some(u => u.order.type === 'gather' && u.carry > 0)) f.push('carrying'); if (units.some(u => u.garrison && u.garrison.length)) f.push('ram-load');
              if (units.some(u => u.path && u.path.length)) f.push('path'); if (units.some(u => u.hp < u.maxhp)) f.push('wounded'); if (buildings.some(b => b.hp < b.maxhp && b.done)) f.push('damaged-building');
              return [f, [...new Set(units.map(u => u.order.type))]] })()""")
            seen_feat.update(feat[0]); seen_orders.update(feat[1])
            sn = run(A, "JSON.stringify(PE_SAVE.serialize())")
            ok_cp = run(Bsweep, "(s => PE_SAVE.hydrate(JSON.parse(s)).ok)", sn)
            dd = diffs(run(A, DUMP), run(Bsweep, DUMP), "", [], 1e-6)
            sweep.append((cp, ok_cp, dd[:3]))
        bad = [x for x in sweep if not x[1] or x[2]]
        for x in bad:
            print("   DIFF at t=%s:" % x[0], x[1], x[2])
        check(not bad, f"(a) round trip equal at {len(sweep)} checkpoints {checkpoints}; features seen: {sorted(seen_feat)}; orders: {sorted(seen_orders)}")
        for need in ("oq", "attack", "amove", "build", "garrison", "queue", "unfinished", "ram-load", "path", "carrying"):
            check(need in seen_feat, f"(a) checkpoints covered '{need}'")
        Bsweep.close()
        check(not unclassified, f"audit: every runtime entity field is classified in save.js (unclassified: {sorted(unclassified)})")
        t_a = run(A, "time")
        check(abs(t_a - 60) < 0.01, f"world A at t={t_a:.3f}")
        counts = run(A, "({units: units.length, blds: buildings.length, res: resources.length, arrows: arrows.length, "
                        "garr: units.filter(u => u.garrisoned).length, queues: buildings.reduce((n, b) => n + b.queue.length, 0), "
                        "types: [...new Set(units.map(u => u.type))].sort(), orders: [...new Set(units.map(u => u.order.type))].sort(), "
                        "oq: units.filter(u => u.oq && u.oq.length).length, rally: buildings.filter(b => b.rally).length, "
                        "player: units.filter(u => u.team === 0).length, foe: units.filter(u => u.team === 1).length})")
        info["counts"] = counts
        print("  world A:", json.dumps(counts))
        check(counts["units"] >= 40 and counts["blds"] >= 24 and counts["garr"] >= 3 and counts["queues"] >= 3,
              "world A is a real mid-game skirmish (>=40 units, >=24 buildings, garrisons, queues)")
        check(counts["foe"] > 0 and counts["player"] > 0, "both sides alive")

        snap = run(A, "PE_SAVE.serialize()")
        check(isinstance(snap, dict) and snap.get("v") == 1, f"serialize() returned a SaveV1 snapshot ({run(A, 'PE_SAVE.lastReason')!r})")
        text = json.dumps(snap, separators=(",", ":"))
        snap2 = json.loads(text)                  # the JSON round trip through a string
        raw, gz = len(text.encode()), len(gzip.compress(text.encode(), 6))
        info["size"] = {"json": raw, "gzip": gz, **{k: len(json.dumps(snap[k], separators=(",", ":"))) for k in ("terrain", "units", "buildings", "resources", "arrows", "ghosts")}}
        print("  snapshot size:", json.dumps(info["size"]))
        check(snap["meta"]["unclassified"] == [], "snapshot lists no unclassified fields")
        dumpA = run(A, DUMP)

        # ------------------------------------------------------------------ a. hydrate into a FRESH page
        B = fresh(ctx, errors, "B")
        run(B, NO_GATE)
        started_before = run(B, "started")
        # the fresh page built its own random world; hydrate must replace all of it
        pre = run(B, "({units: units.length, blds: buildings.length, tc: buildings[0].cx})")
        rr = run(B, """((s) => { const lcg = (seed) => { let x = seed >>> 0; return () => { x = (Math.imul(x, 1664525) + 1013904223) >>> 0; return x / 4294967296; }; };
          Math.random = lcg(12345); const r = PE_SAVE.hydrate(JSON.parse(s)); const after = Math.random();
          Math.random = lcg(12345); const first = Math.random(); return [r, after, first]; })""", text)
        res_h, random_after, random_first = rr
        check(res_h.get("ok") is True, f"hydrate into a fresh page ok ({res_h})")
        check(random_after == random_first, "hydrate did not consume the game's random stream (Math.random)")
        check(started_before is False, "fresh page had not started before hydrate")
        st = run(B, "({started, paused, over, startOv: document.getElementById('startOv').style.display, camX, zoom, level, civ: TEAM_CIV.slice(), col: TEAM_COL.slice()})")
        check(st["started"] and st["paused"] and not st["over"] and st["startOv"] == "none", f"hydrate leaves the game started + paused, title hidden ({st})")
        dumpB = run(B, DUMP)
        stat = {"max": 0.0}
        d = diffs(dumpA, dumpB, "", [], 1e-6, stat)
        for x in d:
            print("   DIFF", x)
        check(not d, f"(a) logical state equal after hydrate: ids, positions (max float dev {stat['max']:.2e}), hp, orders, queues, resources, hashes")
        check(dumpA["hash"] == dumpB["hash"], f"(a) terrain hashes equal: {dumpB['hash']}")
        check(dumpA["resMap"] == dumpB["resMap"] and dumpA["gateAt"] == dumpB["gateAt"] and dumpA["stakeAt"] == dumpB["stakeAt"] and dumpA["gateAt"] and dumpA["stakeAt"],
              f"(a) resMap ({len(dumpB['resMap'])}), gateAt ({len(dumpB['gateAt'])}), stakeAt ({len(dumpB['stakeAt'])}) rebuilt exactly")
        # serialize(hydrate(S)) == S for everything except savedAt and the checksum
        snapB = run(B, "PE_SAVE.serialize()")
        for s in (snap2, snapB):
            s["meta"].pop("savedAt"); s.pop("check")
            for u in s["units"]:
                u.pop("hd", None)                 # the sprite heading is re-derived by every rendered frame
        d2 = diffs(snap2, snapB, "", [], 0)
        check(not d2, f"(a) serialize(hydrate(S)) == S exactly {d2[:3]}")

        # ------------------------------------------------------------------ b. both worlds run 30 s from the same snapshot
        first_div = None
        for step in range(6):
            # reseed before every slice: rendering (rAF) also draws from Math.random between our calls, so a stream seeded once would drift
            run(A, STEPS, [5, 777 + step]); run(B, STEPS, [5, 777 + step])
            dA, dB = run(A, DUMP), run(B, DUMP)
            d = diffs(dA, dB, "", [], 1e-6, {"max": 0.0})
            if d and first_div is None:
                first_div = (5 * (step + 1), d)
        if first_div:
            print("   first divergence by t+%ds:" % first_div[0])
            for x in first_div[1]:
                print("    ", x)
        check(first_div is None, "(b) A and B stay equal for 30 s (units, buildings, resources, arrows, queues, AI, hashes) with the same seeded RNG")
        cA = run(A, "({u: units.length, b: buildings.length, t: time, uid})")
        print("  after +30 s:", cA)
        check(cA["u"] != counts["units"] or cA["uid"] != dumpA["uid"], "(b) the world really moved on (entities spawned/died, ids advanced)")

        # b3. the strongest form: every Math.random call (with its call site) of the live world and of its freshly hydrated copy, in order
        PROBE = """(([secs, seed]) => { let s = seed >>> 0; const log = []; let tick = 0;
          Math.random = () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; log.push(tick + ':' + new Error().stack.split('\\n').slice(1, 5).map(x => x.split('@')[0]).join('<')); return s / 4294967296; };
          const dt = 1 / 30; for (let i = 0; i < Math.round(secs * 30); i++) { tick = i; time += dt; update(dt); } return log; })"""
        calls, bad3 = 0, []
        for trial in range(6):
            sn3 = run(A, "JSON.stringify(PE_SAVE.serialize())")
            run(B, "(s) => PE_SAVE.hydrate(JSON.parse(s)).ok", sn3)
            la, lb = run(A, PROBE, [3, 40 + trial]), run(B, PROBE, [3, 40 + trial])
            calls += len(la)
            first = next((i for i, (x, y) in enumerate(zip(la, lb)) if x != y), None)
            if first is not None or len(la) != len(lb):
                bad3.append((trial, len(la), len(lb), first, la[first] if first is not None else None, lb[first] if first is not None else None))
        check(not bad3, f"(b3) {calls} Math.random calls in 6 x 3 s: same count, same order, same call site, live vs hydrated {bad3[:2]}")
        # B has run on from a different state now; resync it so the later checks see the (b) worlds again
        run(B, "(s) => PE_SAVE.hydrate(JSON.parse(s)).ok", text)

        # b2. the same with the real sprite gate (what a hydrated game sees before PELoad has the sets)
        A2 = fresh(ctx, errors, "A2"); B2 = fresh(ctx, errors, "B2")
        run(A2, SCENARIO, {"level": 8}); wait_started(A2); run(A2, "paused = true"); run(A2, QUIET); run(B2, QUIET)
        run(A2, STEP, 60)
        sn = run(A2, "JSON.stringify(PE_SAVE.serialize())")
        ok2 = run(B2, "(s => PE_SAVE.hydrate(JSON.parse(s)).ok)", sn)
        for k in range(6):
            run(A2, STEPS, [5, 99 + k]); run(B2, STEPS, [5, 99 + k])
        d = diffs(run(A2, DUMP), run(B2, DUMP), "", [], 1e-6)
        print("  (b2, real PELoad.typeReady) divergence:", "none" if not d else d[:3])
        info["b2_real_gate"] = d[:3]
        check(ok2 is True, "(b2) hydrate ok with the real sprite gate")
        A2.close(); B2.close()

        # ------------------------------------------------------------------ c. size caps
        check(gz < 150 * 1024, f"(c) gzip {gz} bytes < 150 KB (raw JSON {raw} bytes)")
        check(raw < 400 * 1024, f"(c) raw JSON {raw} bytes < 400 KB")
        packed = run(A, "(async () => { const p = await PE_SAVE.pack(PE_SAVE.serialize()); const u = await PE_SAVE.unpack(p); return [p.length, p.slice(0, 2), u.v, u.units.length]; })()")
        print("  pack():", packed)
        check(packed[3] > 0 and packed[2] == 1, f"(c) pack/unpack round trip ({packed[1]}, {packed[0]} chars)")
        ls_bytes = run(A, "(() => { PE_SAVE.clear(); const r = PE_SAVE.autosave(); return r })()")
        check(ls_bytes["ok"], f"(c) autosave of the mid-game snapshot fits localStorage ({ls_bytes})")

        # ------------------------------------------------------------------ d. rejection
        base = run(B, DUMP)
        reasons = []

        def attempt(name, s, expect_in=None):
            out = run(B, "((s) => { try { return PE_SAVE.hydrate(typeof s === 'string' && s[0] !== '{' ? JSON.parse(s) : s) } catch (e) { return {threw: String(e)} } })", s)
            ok = out.get("ok") is False and "threw" not in out and (expect_in is None or expect_in in out["reason"])
            reasons.append((name, out.get("reason")))
            check(ok, f"(d) reject {name}: {out.get('reason') or out}")
            same = run(B, DUMP) == base
            check(same, f"(d) world untouched after rejecting {name}")

        s = json.loads(text); s["v"] = 2
        attempt("wrong version", s, "version")
        s = json.loads(text); s["units"][3]["hp"] = 1
        attempt("corrupt field (checksum)", s, "checksum")
        s = json.loads(text); s["terrain"]["grid"]["d"] = s["terrain"]["grid"]["d"][:-40]
        attempt("truncated terrain", s)
        s = json.loads(text); s["kind"] = "campaign"
        attempt("wrong kind", s, "kind")
        s = json.loads(text); s["meta"]["map"] = 48
        attempt("wrong map size", s, "map")
        for k, name in enumerate(["null", "number", "array", "empty object", "string"]):
            out = run(B, "((k) => { const v = [null, 5, [], {}, 'oops'][k]; try { return PE_SAVE.hydrate(v) } catch (e) { return {threw: String(e)} } })", k)
            check(out.get("ok") is False and "threw" not in out, f"(d) reject {name}: {out.get('reason')}")
        # a structurally dangling reference with a VALID checksum, and a duplicate id: the structural checks must catch them
        s = json.loads(text)
        u = next(x for x in s["units"] if x.get("order", {}).get("type") == "gather")
        u["order"]["res"] = {"@r": 99999}
        s.pop("check")
        s["check"] = run(B, """((s) => { const f = (str) => { let h = 0x811c9dc5; for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; } return h.toString(16); }; return f(JSON.stringify(s)) })""", s)
        attempt("dangling reference with a good checksum", s, "dangling")
        s = json.loads(text); s["units"][1]["id"] = s["units"][0]["id"]; s.pop("check")
        s["check"] = run(B, """((s) => { let h = 0x811c9dc5; const str = JSON.stringify(s); for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; } return h.toString(16); })""", s)
        attempt("duplicate id with a good checksum", s, "duplicate")
        # a constructor throwing halfway: the world rolls back
        run(B, "(() => { const real = mkBuilding; let n = 0; window.__real = real; mkBuilding = function () { if (++n === 5) throw new Error('boom'); return real.apply(this, arguments) }; })")
        out = run(B, "((s) => PE_SAVE.hydrate(JSON.parse(s)))", text)
        run(B, "(() => { mkBuilding = window.__real; return 0 })")
        check(out.get("ok") is False and "boom" in out.get("reason", ""), f"(d) a failure halfway is reported ({out.get('reason')})")
        check(run(B, DUMP) == base, "(d) ... and the world was rolled back exactly")
        # and the healthy snapshot still loads after all of that
        out = run(B, "((s) => PE_SAVE.hydrate(JSON.parse(s)))", text)
        check(out.get("ok") is True, "(d) the good snapshot still hydrates afterwards")
        # campaign refusal
        C = open_game(ctx, "sco", "eng", errors, "#camp=1sco")
        C.add_script_tag(path=str(SAVE_JS))
        C.wait_for_timeout(1500)
        c_out = run(C, "({snap: PE_SAVE.serialize(), reason: PE_SAVE.lastReason, camp: !!CAMP})")
        check(c_out["camp"] and c_out["snap"] is None and "campaign" in c_out["reason"], f"(d) campaign mission refused: {c_out['reason']!r}")
        C.close()

        # ------------------------------------------------------------------ e. autosave
        e = run(A, """(() => {
          const out = {}; PE_SAVE.clear();
          out.has0 = PE_SAVE.has(); out.sum0 = PE_SAVE.summary();
          out.r1 = PE_SAVE.autosave(); out.has1 = PE_SAVE.has(); out.sum = PE_SAVE.summary();
          const l = PE_SAVE.load(); out.loaded = !!l && l.v === 1; const first = localStorage.getItem('pe_save_v1');
          // quota: setItem throws on the big key; the previous save must survive intact
          const real = Storage.prototype.setItem; let big = 0;
          Storage.prototype.setItem = function (k, v) { if (String(k).indexOf('pe_save_v1') === 0) { big++; throw new DOMException('quota', 'QuotaExceededError'); } return real.apply(this, arguments); };
          out.r2 = PE_SAVE.autosave(); Storage.prototype.setItem = real;
          out.kept = localStorage.getItem('pe_save_v1') === first; out.big = big;
          // corruption of the main key falls back to the previous good one
          time += 1; PE_SAVE.autosave(); localStorage.setItem('pe_save_v1', '{"v":1,garbage');
          const fb = PE_SAVE.load(); out.fallback = !!fb && fb.v === 1; out.hasCorrupt = PE_SAVE.has();
          out.slot = PE_SAVE.autosave('manual').ok && PE_SAVE.has('manual') && !!PE_SAVE.load('manual');
          PE_SAVE.clear(); PE_SAVE.clear('manual'); out.cleared = !PE_SAVE.has() && PE_SAVE.load() === null;
          return out; })()""")
        print("  autosave:", json.dumps({k: v for k, v in e.items() if k not in ("r1",)}))
        check(not e["has0"] and e["sum0"] is None, "(e) nothing saved at first")
        check(e["r1"]["ok"] and e["has1"] and e["loaded"], f"(e) autosave -> has -> load ({e['r1']})")
        s_ = e["sum"]
        check(s_ and s_["civ"] == "sco" and s_["foe"] == "eng" and s_["age"] == 3 and s_["mins"] == 1 and s_["units"] > 0 and s_["savedAt"] > 0,
              f"(e) summary() = {s_}")
        check(e["r2"]["ok"] is False and e["kept"], f"(e) a quota failure keeps the last good save ({e['r2'].get('reason')})")
        check(e["fallback"] and e["hasCorrupt"], "(e) a corrupted save falls back to the previous good one")
        check(e["slot"] and e["cleared"], "(e) named slots and clear()")

        # ------------------------------------------------------------------ f. fog of war
        F1 = fresh(ctx, errors, "F1"); F2 = fresh(ctx, errors, "F2")
        run(F1, SCENARIO, {"level": 5}); wait_started(F1); run(F1, "paused = true")
        run(F1, "(() => { const tc = buildings.find(b => b.team === 0 && b.type === 'tc'); fogInit([[tc.cx, tc.cy, 8]]); })")
        run(F1, STEP, 40)
        run(F1, "fogUpdate()")
        fsnap = run(F1, "JSON.stringify(PE_SAVE.serialize())")
        fo = json.loads(fsnap)["fog"]
        check(fo is not None and fo["n"] == 224, f"(f) fog plane saved ({len(json.dumps(fo))} bytes)")
        ok_f = run(F2, "(s => PE_SAVE.hydrate(JSON.parse(s)).ok)", fsnap)
        dF1, dF2 = run(F1, DUMP), run(F2, DUMP)
        check(ok_f and dF1["fog"] == dF2["fog"] and dF1["fog"]["exp"], f"(f) explored plane equal: {dF1['fog']} vs {dF2['fog']}")
        seenA = run(F1, "buildings.filter(b => b.seen).map(b => b.id)"); seenB = run(F2, "buildings.filter(b => b.seen).map(b => b.id)")
        check(seenA == seenB, f"(f) enemy buildings seen flags equal ({seenA})")
        dd = diffs(dF1, dF2, "", [], 1e-6)
        check(not dd, f"(f) whole world equal with fog on {dd[:3]}")
        F1.close(); F2.close()

        # ------------------------------------------------------------------ g. projectiles in flight
        G1 = fresh(ctx, errors, "G1"); G2 = fresh(ctx, errors, "G2")
        run(G1, ARROWS); wait_started(G1); run(G1, "paused = true"); run(G1, NO_GATE); run(G2, NO_GATE)
        kinds = set()
        gsnap = None
        for i in range(600):                       # a tenth of a second at a time until several kinds are airborne
            run(G1, STEP, 0.1)
            k = run(G1, "arrows.filter(a => !a.dead).map(a => a.kind || 'arrow')")
            kinds |= set(k)
            if len(set(k)) >= 3 and "bolt" in k or ({"stone", "bolt", "cannon"} <= kinds and len(set(k)) >= 2):
                gsnap = run(G1, "JSON.stringify(PE_SAVE.serialize())")
                kinds_snap = sorted(set(k))
                break
        check(gsnap is not None, f"(g) projectiles of several kinds in the air at once: {sorted(kinds)}")
        if gsnap:
            g = json.loads(gsnap)
            has_set = any(a.get("hit") is not None for a in g["arrows"])
            print("  arrows in snapshot:", [a.get("kind", "arrow") for a in g["arrows"]], "ghosts:", len(g["ghosts"]))
            ok_g = run(G2, "(s => PE_SAVE.hydrate(JSON.parse(s)).ok)", gsnap)
            dG1, dG2 = run(G1, DUMP), run(G2, DUMP)
            dd = diffs(dG1, dG2, "", [], 1e-6)
            check(ok_g and not dd and has_set, f"(g) in-flight projectiles round-trip incl. a Set field ({dd[:3]})")
            ok_run = True
            for k in range(4):
                run(G1, STEPS, [2.5, 5 + k]); run(G2, STEPS, [2.5, 5 + k])
                dd = diffs(run(G1, DUMP), run(G2, DUMP), "", [], 1e-6)
                if dd:
                    ok_run = False; print("   DIFF", dd[:3]); break
            check(ok_run, "(g) both worlds keep matching for 10 s of siege fire")
        G1.close(); G2.close()

        # ------------------------------------------------------------------ i. other civs: mounted shooters that dismount, Spain's conquistador
        for civ, foe in (("eng", "sco"), ("spa", "fra")):
            P = fresh(ctx, errors, civ, civ, foe); Q = fresh(ctx, errors, civ + "q", civ, foe)
            run(P, SCENARIO, {"level": 7}); wait_started(P); run(P, "paused = true"); run(P, QUIET); run(Q, QUIET)
            run(P, "(() => { const c = buildings.find(b => b.team === 0 && b.type === 'castle'), u = civ(0, 'unique'); if (c && u) for (let i = 0; i < 2; i++) tryQueue(c, u); })")
            bad_civ, t = [], 0
            for cp in (4, 12, 25, 40):
                run(P, STEP, cp - t); t = cp
                unclassified.update(run(P, "PE_SAVE.audit()"))
                sn = run(P, "JSON.stringify(PE_SAVE.serialize())")
                ok_q = run(Q, "(s => PE_SAVE.hydrate(JSON.parse(s)).ok)", sn)
                dd = diffs(run(P, DUMP), run(Q, DUMP), "", [], 1e-6)
                if not ok_q or dd:
                    bad_civ.append((cp, dd[:3]))
            mounted = run(P, "[...new Set(units.filter(u => DEFS[u.type].mounted).map(u => u.type))].sort()")
            check(not bad_civ, f"(i) {civ} v {foe}: round trip equal at 4 checkpoints (mounted types present: {mounted}) {bad_civ}")
            check(not unclassified, f"(i) {civ}: no unclassified fields ({sorted(unclassified)})")
            P.close(); Q.close()

        # ------------------------------------------------------------------ j. the options: sprite gate and audio start, a world hydrated into a RUNNING page
        J = fresh(ctx, errors, "J")
        oj = run(J, "(async (s) => { const r = PE_SAVE.hydrate(JSON.parse(s), {gate: true, audio: true}); const had = typeof AC !== 'undefined' && !!AC;"
                    " for (let i = 0; i < 300 && PELoad.busy(); i++) await new Promise(r => setTimeout(r, 100));"
                    " return {ok: r.ok, ac: had, busy: PELoad.busy(), paused, started, tcs: [ptc && ptc.id, etc && etc.id], real: [buildings.find(b => b.team === 0 && b.type === 'tc').id, buildings.find(b => b.team === 1 && b.type === 'tc').id]}; })", text)
        check(oj["ok"] and oj["started"] and oj["paused"] and not oj["busy"], f"(j) hydrate({{gate:true, audio:true}}) runs, the loading card closes ({oj})")
        check(oj["ac"] and oj["tcs"] == oj["real"], "(j) audio context started, ptc/etc repointed at the loaded Town Centers")
        J.close()

        # ------------------------------------------------------------------ h. the hydrated game runs
        run(B, "paused = false")
        B.wait_for_function("time > %r + 0.3" % t_a, timeout=20000)
        adv = run(B, "time") - t_a
        check(adv > 0.3, f"(h) the hydrated game runs once unpaused (+{adv:.2f} s of game time)")
        B.screenshot(path=str(Path(a.out) / "hydrated.png"))
        A.screenshot(path=str(Path(a.out) / "source.png"))

        check(not errors, f"(e) no page errors {errors[:3]}")
        br.close()

    print(json.dumps(info, indent=1))
    print("\nFAILED: %d" % len(fails) if fails else "\nALL PASSED")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
