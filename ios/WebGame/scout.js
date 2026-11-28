/* Medieval Ages: THE STARTING HOBELAR and his AUTO-EXPLORE (roam, docs/OVERWORLD_DESIGN.md "Start kit addition" and "Scout behaviour").
 *
 * Every roam start has a Town Center, 5 villagers and ONE Hobelar (a light mounted scout). He is a normal unit of the player (selectable, the soldier voice, the
 * Idle count while he is idle and not on a mission). What makes him a scout is u.sc, plain data that is saved with the unit and in the roam sidecar:
 *     u.sc = { m, r, tx, ty, gx, gy, pt, nd, then }
 *       m  ''  idle            'x' exploring on his own        'h' riding back to the village        'w' a long walk the player ordered (gx, gy)
 *       r  the radius (tiles = km) around HOME he never leaves on his own (ECON scoutRadius, default 80)
 *       tx, ty  the target he is heading for now (global tiles)     pt, nd  the last time the discovered count grew, and that count (the long-idle rule)
 *       then  'x' when an Explore command was given from outside the radius: he rides home first, then explores
 *
 * EXPLORE: nearest frontier first. A coarse grid of 4 tile blocks inside the radius is searched breadth-first from where he stands; the goal is the nearest
 * block whose fog is still undiscovered (the discovered grid of endless.js, global tiles). Blocks that are water or impassable, that lie within the margin
 * (ECON scoutCampMargin, 10 tiles) of a bandit camp he has SEEN (a discovered cell, or the camp's chunk was awake), that were refused by the path finder, or
 * that lie outside the radius are not walkable, so the route never crosses them. When nothing unexplored is left, or no new cell was discovered for
 * ECON scoutIdleS seconds, he rides home (beside the Town Center) and idles; the Explore command resumes. Any order of the player (a move, a long walk, a
 * 'Go there') cancels it.
 *
 * WHERE HE IS: inside the active window he is a real unit (real path finding, the engine's own fog light). When he reaches the window's edge and the window
 * does not follow him (it follows the village / the focus: window.js group()), he is parked in his chunk and marches on as his own party: moved at his walk
 * speed through the dormant bookkeeping (PE_WINDOW.moveUnit), revealing the fog along his path (PE_ENDLESS.discoverDisc of his sight), never over water or
 * rock. When he comes back inside the window he wakes. Both halves run from the same state, so a save in the middle resumes either.
 * Loaded after roam.js; inert unless PE_ROAM is active.
 */
(function (root) {
  'use strict';
  var PW = root.PE_WINDOW, doc = root.document; if (!PW) return;
  var K = { radius: 80, margin: 10, idleS: 150, bs: 4, step: 0.4, arrive: 3.2, park: 4.5, wake: 7, hop: 16, maxNodes: 5000, homeDx: 0.5, homeDy: 4.5 };
  var S = root.PE_SCOUT = { K: K, pend: false, err: null, stats: { plans: 0, parks: 0, wakes: 0, spawned: 0 } };
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  var KEYS = { radius: 'scoutRadius', margin: 'scoutCampMargin', idleS: 'scoutIdleS' };
  function kn(k) { var t = root.PE_OW && root.PE_OW.econ && root.PE_OW.econ.tune, v = t && t[KEYS[k]]; return v !== undefined && isFinite(+v) ? +v : K[k]; }
  function RM() { return root.PE_ROAM; }
  function on() { var r = RM(); return !!(r && r.active && r.ready && PW.state()); }
  function tn() { return typeof time === 'number' ? time : 0; }
  function dist(ax, ay, bx, by) { return Math.hypot(ax - bx, ay - by); }
  function glob(u, live) { var st = PW.state(); return live ? { x: u.x + st.ox, y: u.y + st.oy } : { x: u.x, y: u.y }; }
  function isLive(u) { return units.indexOf(u) >= 0; }
  function okTile(st, gx, gy) {
    gx = Math.floor(gx); gy = Math.floor(gy); if (gx < 1 || gy < 1 || gx >= st.G - 1 || gy >= st.G - 1) return false;
    PW.ensure(st, Math.floor(gx / st.CH), Math.floor(gy / st.CH)); var gi = gy * st.G + gx; return st.T[gi] < 2 && !(st.FL[gi] & 4);
  }
  function homeSlot() { var h = RM().home; return { x: h.x + K.homeDx, y: h.y + K.homeDy }; }
  function refresh() { try { refreshPanel(true); } catch (_) {} }

  /* ---------------------------------------------------------------- who is a scout ---------------------------------------------------------------- */
  function scouts() {
    var st = PW.state(), out = [];
    units.forEach(function (u) { if (u.team === 0 && !u.dead && u.sc && !u.garrisoned) out.push({ u: u, live: true }); });
    st.dormant.forEach(function (rec) { rec.units.forEach(function (u) { if (u.team === 0 && !u.dead && u.sc) out.push({ u: u, live: false }); }); });
    return out;
  }
  S.list = scouts;
  S.units = function () { return scouts().map(function (r) { return r.u; }); };
  var RT = new WeakMap();
  function rtOf(u) { var r = RT.get(u); if (!r) { r = { path: null, t: -9, ot: -9, stall: 0, bad: new Map(), wp: null }; RT.set(u, r); } return r; }

  /* ---------------------------------------------------------------- bandit camps he has seen ---------------------------------------------------------------- */
  var campC = { t: -9, list: [] };
  function camps() {
    if (tn() - campC.t < 1 && tn() >= campC.t && campC.ex === S.extraCamps) return campC.list;
    campC.t = tn(); campC.list = []; campC.ex = S.extraCamps;
    var X = root.PE_RENC, st = PW.state(), E = root.PE_ENDLESS, h = RM().home; if (!st) return campC.list; if (!X || !X.active || !X.active()) { (S.extraCamps || []).forEach(function (c) { campC.list.push({ id: c.id, x: c.x, y: c.y }); }); return campC.list; }
    X.list('bandits').forEach(function (p) {
      var P = X.posOf ? X.posOf(p.id) : null, gx = P ? P.gx : (p.cx - st.c0x) * st.F, gy = P ? P.gy : (p.cy - st.c0y) * st.F;
      if (dist(gx, gy, h.x, h.y) > kn('radius') + kn('margin') + 40 || X.cleared(p.id)) return;
      var seen = X.seen(p.id) || (E && E.discovered(gx, gy));
      if (!seen) return;
      if (!X.seen(p.id) && X.markSeen) X.markSeen(p.id);   // seen from afar: it shows in the Targets list too
      campC.list.push({ id: p.id, x: gx, y: gy });
    });
    (S.extraCamps || []).forEach(function (c) { campC.list.push({ id: c.id, x: c.x, y: c.y }); });   // test hook: camps placed by hand
    return campC.list;
  }
  S.campsKnown = function () { return camps().map(function (c) { return { id: c.id, x: c.x, y: c.y }; }); };
  function campOK(cs, x, y, fx, fy, margin) {   // may he stand at (x, y)? Already inside a camp's margin he may only move away from it
    for (var i = 0; i < cs.length; i++) {
      var c = cs[i], d = dist(x, y, c.x, c.y); if (d >= margin) continue;
      if (fx === undefined || d < dist(fx, fy, c.x, c.y) - 0.01) return false;   // inside: only a step that does not get closer (away or sideways) is allowed
    }
    return true;
  }

  /* ---------------------------------------------------------------- the route: nearest frontier, breadth first over blocks ---------------------------------------------------------------- */
  function plan(st, g, home, R0, cs, margin, mode, slot, rt) {
    var B = K.bs, E = root.PE_ENDLESS, sbx = Math.floor(g.x / B), sby = Math.floor(g.y / B), memo = new Map(), tm = tn();
    function key(bx, by) { return bx * 8192 + by; }
    var startD = cs.map(function (c) { return dist(g.x, g.y, c.x, c.y); });
    function pass(bx, by) {
      var k = key(bx, by), v = memo.get(k); if (v !== undefined) return v;
      var cx = bx * B + B / 2, cy = by * B + B / 2, ok = true;
      if (bx < 0 || by < 0) ok = false;
      if (ok && rt && (rt.bad.get(k) || 0) > tm) ok = false;
      if (ok && mode === 'x' && dist(cx, cy, home.x, home.y) > R0 - B) ok = false;
      if (ok) for (var i = 0; i < cs.length; i++) { var d = dist(cx, cy, cs[i].x, cs[i].y); if (d < margin + 1.5 && d < startD[i] - 0.5) { ok = false; break; } }
      if (ok) { var n = (okTile(st, cx, cy) ? 1 : 0) + (okTile(st, cx - 1.2, cy - 1.2) ? 1 : 0) + (okTile(st, cx + 1.2, cy - 1.2) ? 1 : 0) + (okTile(st, cx - 1.2, cy + 1.2) ? 1 : 0) + (okTile(st, cx + 1.2, cy + 1.2) ? 1 : 0); ok = n >= 3 && okTile(st, cx, cy); }
      memo.set(k, ok); return ok;
    }
    function goal(bx, by) {
      var cx = bx * B + B / 2, cy = by * B + B / 2;
      if (mode === 'x') return !E || !E.discovered(cx, cy);
      return dist(cx, cy, slot.x, slot.y) <= B;
    }
    var q = [[sbx, sby]], prev = new Map(), head = 0, seen = new Set([key(sbx, sby)]), found = null;
    if (goal(sbx, sby)) found = [sbx, sby];
    while (!found && head < q.length && q.length < K.maxNodes) {
      var cur = q[head++];
      for (var dy = -1; dy <= 1 && !found; dy++) for (var dx = -1; dx <= 1; dx++) {
        if (!dx && !dy) continue; var nx = cur[0] + dx, ny = cur[1] + dy, k = key(nx, ny); if (seen.has(k)) continue; seen.add(k);
        if (!pass(nx, ny)) continue; if (dx && dy && (!pass(cur[0] + dx, cur[1]) || !pass(cur[0], cur[1] + dy))) continue;   // no cutting a corner of a blocked block
        prev.set(k, cur); q.push([nx, ny]); if (goal(nx, ny)) { found = [nx, ny]; break; }
      }
    }
    S.stats.plans++;
    if (!found) return null;
    var path = [], c = found; while (c && !(c[0] === sbx && c[1] === sby)) { path.push({ x: c[0] * B + B / 2, y: c[1] * B + B / 2 }); c = prev.get(key(c[0], c[1])); }
    path.reverse(); if (mode === 'h') path.push({ x: slot.x, y: slot.y }); else if (!path.length) path.push({ x: found[0] * B + B / 2, y: found[1] * B + B / 2 });
    return path;
  }

  /* ---------------------------------------------------------------- commands ---------------------------------------------------------------- */
  function sightR(u) { var E = root.PE_ENDLESS; try { return sightOf(u) * (E ? E.K.sightMul : 2.5); } catch (_) { return 22; } }
  function begin(u, why) {
    var sc = u.sc, E = root.PE_ENDLESS, rt = rtOf(u), live = isLive(u), g = glob(u, live), h = RM().home, R0 = kn('radius');   // the radius is re-read at every Explore (ECON scoutRadius)
    sc.r = R0; rt.path = null; rt.t = -9; rt.bad.clear(); rt.stall = 0; sc.pt = tn(); sc.nd = E ? E.fogInfo().discovered : 0; sc.tx = sc.ty = undefined; sc.gx = sc.gy = undefined;
    if (dist(g.x, g.y, h.x, h.y) > R0 - 2) { sc.m = 'h'; sc.then = 'x'; } else { sc.m = 'x'; sc.then = 0; }
    if (live) { u.order = { type: 'idle' }; u.path = null; u.nT = 0; }
  }
  /* the Explore command: every scout in the list (default: the selection) rides out on his own */
  S.explore = function (list) {
    if (!on()) return 0; list = (list || selection).filter(function (u) { return u && u.sc && !u.dead && u.team === 0; });
    list.forEach(function (u) { begin(u); }); if (list.length) { try { toast(T('Exploring...')); } catch (_) {} refresh(); } return list.length;
  };
  S.stop = function (u) { if (u && u.sc && u.sc.m) { u.sc.m = ''; u.sc.then = 0; rtOf(u).path = null; if (isLive(u)) { u.order = { type: 'idle' }; u.path = null; } refresh(); return true; } return false; };
  /* a plain order of the player (index.html setPath) wins over an Explore / walk / return: the mission clears and the unit obeys the order it was just given */
  S.cancel = function (u) {
    if (!u || !u.sc || !u.sc.m) return false;
    u.sc.m = ''; u.sc.then = 0; u.sc.tx = u.sc.ty = u.sc.gx = u.sc.gy = undefined; rtOf(u).path = null; refresh(); return true;
  };
  /* a long walk the player ordered, carried out by the scout engine (so it goes on as a marching party when he leaves the window) */
  S.walk = function (u, gx, gy) {
    if (!u || !u.sc) return false; var sc = u.sc, rt = rtOf(u), st = PW.state();
    sc.m = 'w'; sc.then = 0; sc.gx = Math.max(6, Math.min(st.G - 6, gx)); sc.gy = Math.max(6, Math.min(st.G - 6, gy)); sc.tx = sc.gx; sc.ty = sc.gy; rt.path = null; rt.t = -9; rt.bad.clear(); rt.stall = 0;
    if (isLive(u)) { u.order = { type: 'idle' }; u.path = null; u.nT = 0; } refresh(); return true;
  };
  S.label = function (u) { var m = u && u.sc && u.sc.m; return m === 'x' ? T('Exploring...') : m === 'h' ? T('Returning') : m === 'w' ? T('Walking') : ''; };
  S.busy = function (u) { return !!(u && u.sc && u.sc.m); };
  /* IDLE AT HOME: the Idle pill / button count him only when he is standing idle beside the village (K.homeNear tiles), never while he explores, rides back or stands somewhere out in the country */
  K.homeNear = 14;
  S.atHome = function (u) {
    if (!u || !u.sc || u.sc.m || u.dead || !on() || !u.order || u.order.type !== 'idle') return false;
    var g = glob(u, isLive(u)), h = RM().home; return dist(g.x, g.y, h.x, h.y) <= K.homeNear;
  };
  /* THE SCOUT CHIP: a scout on a mission (exploring, riding back, a long walk) that is not at hand has a small chip under the minimap: tap = bring him into view and select him
     (a sleeping one is woken by one window shift, as the Idle button wakes a sleeping villager), the small x = ride home. */
  S.mission = function () {
    if (!on()) return null; var rec = scouts().filter(function (r) { return r.u.sc.m; })[0]; if (!rec) return null;
    var u = rec.u, g = glob(u, rec.live), m = u.sc.m;
    return { id: u.id, live: rec.live, m: m, x: g.x, y: g.y, text: m === 'x' ? T('Scout exploring') : m === 'h' ? T('Scout returning') : T('Scout walking'), canRecall: m !== 'h' };
  };
  S.recall = function (u) {
    if (!u) { var r = scouts().filter(function (q) { return q.u.sc.m && q.u.sc.m !== 'h'; })[0]; u = r && r.u; } if (!u || !u.sc || !u.sc.m) return false;
    var sc = u.sc, rt = rtOf(u); sc.m = 'h'; sc.then = 0; sc.tx = sc.ty = undefined; sc.gx = sc.gy = undefined; rt.path = null; rt.t = -9; rt.bad.clear(); rt.stall = 0;
    if (isLive(u)) { u.order = { type: 'idle' }; u.path = null; u.nT = 0; } try { toast(T('Scout returning')); } catch (_) {} refresh(); return true;
  };
  S.locate = function () {
    var rec = scouts().filter(function (r) { return r.u.sc.m; })[0]; if (!rec) return false; var u = rec.u;
    if (!rec.live && root.PE_HOME && PE_HOME.pull) PE_HOME.pull([u]);
    if (!rec.live && !isLive(u)) { var st = PW.state(), lx = u.x - st.ox, ly = u.y - st.oy; if (lx >= 2 && ly >= 2 && lx <= MAP - 3 && ly <= MAP - 3 && PW.wakeUnits([u])) S.stats.wakes++; }   // the window now covers him: a real unit
    var live = isLive(u), g = glob(u, live); if (root.PE_ENDLESS && PE_ENDLESS.lookAt) PE_ENDLESS.lookAt(g.x, g.y);
    if (live) { selection = [u]; try { sfx('sel'); } catch (_) {} refresh(); } else { S.want = u.id; S.wantT = tn(); }   // still asleep: select him the moment he wakes (tick)
    return true;
  };
  function finish(u) {
    var sc = u.sc, rt = rtOf(u); rt.path = null;
    if (sc.then === 'x') { begin(u); sc.then = 0; refresh(); return; }
    sc.m = ''; sc.then = 0; sc.tx = sc.ty = undefined;
    if (isLive(u)) { u.order = { type: 'idle' }; u.path = null; u.nT = 0; }
    else { var st = PW.state(), lx = u.x - st.ox, ly = u.y - st.oy; if (lx >= 2 && ly >= 2 && lx <= MAP - 3 && ly <= MAP - 3 && PW.wakeUnits([u])) S.stats.wakes++; }   // back at the village: a real, selectable unit beside the Town Center
    refresh();
  }

  /* ---------------------------------------------------------------- moving him ---------------------------------------------------------------- */
  var ANG = [0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9, 1.3, -1.3, 1.8, -1.8, 2.4, -2.4];
  function passTile(x, y) { for (var r = 0; r <= 3; r++) for (var j = -r; j <= r; j++) for (var i = -r; i <= r; i++) if (passable(x + i, y + j, 0)) return [x + i, y + j]; return null; }
  function pathNearCamp(u, p, cs, margin, st) {
    if (!cs.length || !p) return false;
    for (var i = 0; i < p.length; i += 2) { var q = p[i]; if (!campOK(cs, q[0] + st.ox, q[1] + st.oy, undefined, undefined, margin - 1.5)) return true; }
    return false;
  }
  /* live: one hop of at most K.hop tiles toward the global point (tx, ty); the order is his own (sc:1), so the engine walks it and the player's orders replace it */
  function liveHop(u, tx, ty, rt, cs, margin, st, strict) {
    var lx = tx - st.ox, ly = ty - st.oy, vx = lx - u.x, vy = ly - u.y, L = Math.hypot(vx, vy); if (L < 0.8) return 'arrived';
    var D = Math.min(L, K.hop), ux = vx / L, uy = vy / L, lo = 3, hi = MAP - 4;
    for (var a = 0; a < ANG.length; a++) {
      var c = Math.cos(ANG[a]), s = Math.sin(ANG[a]), px = u.x + (ux * c - uy * s) * D, py = u.y + (ux * s + uy * c) * D;
      px = Math.max(lo, Math.min(hi, px)); py = Math.max(lo, Math.min(hi, py));
      var t = passTile(Math.floor(px), Math.floor(py)); if (!t) continue;
      if (Math.hypot(t[0] + 0.5 - u.x, t[1] + 0.5 - u.y) < 0.9) continue;
      var p = findPath(Math.floor(u.x), Math.floor(u.y), t[0], t[1], 0);
      if (!p || !p.length) continue; if (strict && pathNearCamp(u, p, cs, margin, st)) continue;
      u.order = { type: 'move', rg: 1, sc: 1 }; u.path = p; u.pi = 0; u.dx = t[0] + 0.5; u.dy = t[1] + 0.5; u.nT = 0; rt.ot = tn() + 2.2; rt.wp = { x: tx, y: ty };
      return 'ok';
    }
    return 'blocked';
  }
  /* parked: one step through the dormant bookkeeping, never onto water or rock, never into a camp's margin, never past the radius when exploring */
  function partyStep(u, g, tx, ty, dt, st, cs, margin, sc, rt, home) {
    var spd = (DEFS[u.type] && DEFS[u.type].spd) || 4.3, step = spd * Math.min(dt, 1.5), vx = tx - g.x, vy = ty - g.y, L = Math.hypot(vx, vy); if (L < 0.3) return true;
    var ux = vx / L, uy = vy / L, R0 = sc.r || kn('radius'), S0 = Math.min(step, L);
    for (var k = 0; k < ANG.length; k++) {
      var c = Math.cos(ANG[k]), s = Math.sin(ANG[k]), nx = g.x + (ux * c - uy * s) * S0, ny = g.y + (ux * s + uy * c) * S0;
      if (!okTile(st, nx, ny)) continue; if (!campOK(cs, nx, ny, g.x, g.y, margin)) continue;
      if (sc.m === 'x' && dist(nx, ny, home.x, home.y) > R0 + 1.5 && dist(nx, ny, home.x, home.y) > dist(g.x, g.y, home.x, home.y)) continue;
      PW.moveUnit(u, nx, ny); rt.stall = 0;
      var E = root.PE_ENDLESS; if (E) E.discoverDisc(nx, ny, sightR(u));
      return true;
    }
    rt.stall += dt; return false;
  }
  function nearEdge(u) { return u.x < K.park || u.y < K.park || u.x > MAP - K.park || u.y > MAP - K.park; }
  function soleGroup(u) { var g = PW.group(); return g.length === 1 && g[0] === u; }

  function drive(rec, dt) {
    var u = rec.u, sc = u.sc, st = PW.state(), E = root.PE_ENDLESS, Rm = RM(), live = rec.live, home = Rm.home;
    if (!sc.m || u.dead) return;
    if (live && u.order && u.order.type !== 'idle' && !u.order.sc) { sc.m = ''; sc.then = 0; rtOf(u).path = null; refresh(); return; }   // an order of the player wins
    var g = glob(u, live), rt = rtOf(u), R0 = sc.r || (sc.r = kn('radius')), margin = kn('margin'), cs = camps(), tm = tn();
    if (sc.m === 'x') {
      var di = E ? E.fogInfo().discovered : 0; if (di > sc.nd) { sc.nd = di; sc.pt = tm; }
      if (tm - sc.pt > kn('idleS')) { sc.m = 'h'; sc.then = 0; rt.path = null; refresh(); }
    }
    var tx, ty, strict = sc.m !== 'w';
    if (sc.m === 'x' || sc.m === 'h') {
      if (!rt.path || tm - rt.t > (sc.m === 'x' ? 1.0 : 2.0) || rt.path.length === 0) {
        rt.t = tm; var slot = homeSlot();
        rt.path = plan(st, g, home, R0, cs, margin, sc.m, slot, rt);
        if (!rt.path) {
          if (sc.m === 'x') { sc.m = 'h'; sc.then = 0; refresh(); rt.path = plan(st, g, home, R0, cs, margin, 'h', slot, rt) || [slot]; }
          else rt.path = [slot];
        }
      }
      var P = rt.path, slot2 = homeSlot();
      if (sc.m === 'h' && dist(g.x, g.y, slot2.x, slot2.y) < K.arrive) { finish(u); return; }
      while (P.length > 1 && dist(g.x, g.y, P[0].x, P[0].y) < 2.5) P.shift();
      var k = 0; while (k + 1 < P.length && dist(g.x, g.y, P[k + 1].x, P[k + 1].y) <= K.hop) k++;
      tx = P[k].x; ty = P[k].y; sc.tx = P[P.length - 1].x; sc.ty = P[P.length - 1].y;
    } else {   // 'w'
      if (dist(g.x, g.y, sc.gx, sc.gy) < K.arrive) { finish(u); return; }
      tx = sc.gx; ty = sc.gy;
    }
    if (!live) {   // parked: wake when he is well inside the window again, else march
      var lx = g.x - st.ox, ly = g.y - st.oy;
      if (lx >= K.wake && ly >= K.wake && lx <= MAP - K.wake && ly <= MAP - K.wake) { PW.wakeUnits([u]); S.stats.wakes++; return; }
      var ok = partyStep(u, g, tx, ty, dt, st, cs, margin, sc, rt, home);
      if (!ok && rt.stall > 5) { rt.bad.set(Math.floor(tx / K.bs) * 8192 + Math.floor(ty / K.bs), tm + 40); rt.path = null; rt.stall = 0; if (sc.m === 'w') { sc.m = ''; refresh(); } }
      return;
    }
    // live: at the window's edge, and the window is not following him: he becomes his own party
    if (nearEdge(u) && !soleGroup(u)) { if (PW.parkUnit(u)) { S.stats.parks++; return; } }
    var need = !u.path || !u.path.length || u.order.type === 'idle' || tm >= rt.ot || !rt.wp || dist(rt.wp.x, rt.wp.y, tx, ty) > 6;
    if (!need) return;
    var r = liveHop(u, tx, ty, rt, cs, margin, st, strict);
    if (r === 'blocked') {
      rt.stall += dt; rt.bad.set(Math.floor(tx / K.bs) * 8192 + Math.floor(ty / K.bs), tm + 40); rt.path = null;
      if (sc.m === 'w' && rt.stall > 14) { sc.m = ''; rt.stall = 0; u.order = { type: 'idle' }; refresh(); }
    } else if (r === 'ok') rt.stall = 0;
  }

  /* ---------------------------------------------------------------- the start Hobelar ---------------------------------------------------------------- */
  S.spawn = function () {
    if (!on()) return false;
    if (typeof HOB_ON !== 'undefined' && !HOB_ON) { S.pend = false; return false; }                                     // no Hobelar art in this build: no scout
    if (typeof PELoad !== 'undefined' && PELoad.typeReady && !PELoad.typeReady('hob', 0)) return false;                  // his sprite set is still loading: wait, never the vector fallback
    var tc = buildings.filter(function (b) { return b.team === 0 && b.type === 'tc' && !b.dead && !b.scenery; })[0]; if (!tc) return false;
    var s = freeTileAround(tc), u = mkUnit(0, 'hob', s[0] + 0.5, s[1] + 0.5);
    u.sc = { m: '', r: kn('radius'), then: 0 }; S.pend = false; S.stats.spawned++;
    try { recalcPop(); refreshPanel(true); } catch (_) {}
    return u;
  };
  var lastT = 0, acc = 0;
  S.tick = function () {
    if (!on()) return;
    var t = tn(), dt = t - lastT; lastT = t; if (dt <= 0) { if (dt < 0) acc = 0; return; } if (dt > 3) dt = K.step;
    acc += dt; if (acc < K.step) return; dt = acc; acc = 0;
    if (S.pend) S.spawn();
    if (S.want) { var wu = units.filter(function (q) { return q.id === S.want && q.sc && !q.dead; })[0]; if (wu) { selection = [wu]; S.want = 0; try { sfx('sel'); } catch (_) {} refresh(); } else if (tn() - (S.wantT || (S.wantT = tn())) > 8) { S.want = 0; S.wantT = 0; } }
    scouts().forEach(function (rec) { if (!rec.u.sc.m) return; try { drive(rec, dt); } catch (e) { S.err = String(e && e.stack || e); } });
  };

  /* ---------------------------------------------------------------- save / restore (the unit carries u.sc in the roam slot; the sidecar repeats it) ---------------------------------------------------------------- */
  S.exportState = function () {
    return { v: 1, pend: !!S.pend, u: scouts().map(function (r) { var sc = r.u.sc; return { id: r.u.id, m: sc.m || '', r: sc.r, tx: sc.tx, ty: sc.ty, gx: sc.gx, gy: sc.gy, then: sc.then || 0 }; }) };
  };
  S.restore = function (o) {
    S.pend = false; lastT = tn(); acc = 0; if (!o || o.v !== 1) return;
    S.pend = !!o.pend; var by = {}; (o.u || []).forEach(function (q) { by[q.id] = q; });
    scouts().forEach(function (r) { var q = by[r.u.id]; if (q && !r.u.sc.m && q.m) { r.u.sc.m = q.m; r.u.sc.r = q.r || r.u.sc.r; r.u.sc.tx = q.tx; r.u.sc.ty = q.ty; r.u.sc.gx = q.gx; r.u.sc.gy = q.gy; r.u.sc.then = q.then || 0; } });
    scouts().forEach(function (r) { var sc = r.u.sc; if (sc.m) { sc.pt = tn(); sc.nd = root.PE_ENDLESS ? PE_ENDLESS.fogInfo().discovered : 0; } });
  };
  S.info = function () { return scouts().map(function (r) { var u = r.u, g = glob(u, r.live); return { id: u.id, live: r.live, m: u.sc.m, x: g.x, y: g.y, r: u.sc.r, tx: u.sc.tx, ty: u.sc.ty }; }); };
  /* unit tests only (tests/unit/harness.cjs sets __PE_TEST__): the route planner and the camp rule */
  if (root.__PE_TEST__) S._test = { plan: plan, campOK: campOK, partyStep: partyStep, rtOf: rtOf };
})(typeof self !== 'undefined' ? self : this);
