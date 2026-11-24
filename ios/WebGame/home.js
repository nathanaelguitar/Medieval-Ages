/* Medieval Ages: THE HOME VILLAGE KEEPS LIVING (roam slice R4, docs/OVERWORLD_DESIGN.md "Reference points: AoE gameplay, Clash of Clans meta").
 *
 * The engine only simulates the 56 tile ACTIVE WINDOW (window.js). Everything outside is dormant. This file makes the dormant world feel like a persistent home:
 *   1. CATCH-UP: a sleeping chunk is stamped with the game time it fell asleep (window.js parkRec). When a chunk that holds the player's village wakes, every
 *      sleeping chunk of the player is caught up by the time that passed (game seconds, capped; plus the wall clock while the app was closed, scaled and capped):
 *      gatherers turn time into resources at the engine's own rate (GATHER_RATE per second, GATHER_CARRY per trip, the walk to the nearest drop-off from the
 *      node), builders finish what they were building (DEFS time, one builder's dt each), training queues complete (the units appear, asleep), farms and
 *      nodes deplete as they do live. Pure arithmetic over the data, deterministic (sorted by chunk key and unit id), no fighting. The gain is credited to the
 *      home stock at wake and shown as one toast. Knobs: PE_OW.econ.tune.home (ECON), defaults K below.
 *   2. THE MARCHING PARTY: when the window leaves the group (the Home view), the group is not frozen: it becomes an abstract party that walks its long-walk goal
 *      through the dormant bookkeeping (position advanced at walk speed, unit records moved between chunk records), shown on the minimap, rewoken as real units
 *      when the window comes back to it (Back to group) or when it reaches the window. Orders other than a long walk simply wait.
 *   3. GHOSTS: sleeping buildings and units of the player near the camera are drawn read-only (not selectable) from the dormant data.
 * Loaded after endless.js, before roam.js; inert unless PE_ROAM is active.
 */
(function (root) {
  'use strict';
  var PW = root.PE_WINDOW, doc = root.document; if (!PW) return;
  var K = {
    ghost: true, ghostZoom: 0.3,   /* draw the sleeping village from this zoom up */
    capGameS: 1800,                /* a chunk is caught up by at most this many game seconds of sleep */
    offlineScale: 0.2, offlineCapS: 21600,   /* app closed: wall-clock seconds x scale, at most this many wall seconds counted */
    march: 1,                      /* the party's speed relative to its slowest unit's walk speed */
    toastMin: 6, minAwayS: 2, nodeR: 14,
    homeR: 70                      /* own units this near the home Town Center belong to the village, not to the marching party */
  };
  var H = root.PE_HOME = { K: K, away: null, boxB: [], last: null, stats: { runs: 0, ms: 0 } };
  function KN() { var t = root.PE_OW && root.PE_OW.econ && root.PE_OW.econ.tune; return t && t.home ? Object.assign({}, K, t.home) : K; }
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function clampn(v, a, b) { return v < a ? a : v > b ? b : v; }
  function on() { var r = root.PE_ROAM; return !!(r && r.active && r.ready && PW.state()); }
  var now = function () { return root.performance ? root.performance.now() : Date.now(); };

  /* ---------------------------------------------------------------- jobs ---------------------------------------------------------------- */
  /* what a villager was doing, as plain data that survives a save: gather {t:'g', k kind, c ctype, x, y of the node} or build {t:'b', x, y of the site} */
  function jobOf(u, p) {
    var o = u.order;
    if (o && o.type === 'gather') { var r = o.res; return { t: 'g', k: o.kind, c: o.ctype || KCT[o.kind] || 'f', res: r && !r.dead ? r : null, x: r ? r.gx : u.x, y: r ? r.gy : u.y }; }
    if (o && o.type === 'build' && o.b && !o.b.dead && !o.b.done) return { t: 'b', b: o.b, x: o.b.tx, y: o.b.ty };
    if (u.job) { var j = u.job; if (j.t === 'b' && p) { var b = p.buildings.filter(function (q) { return !q.dead && !q.done && q.tx === j.x && q.ty === j.y; })[0]; return b ? { t: 'b', b: b, x: j.x, y: j.y } : null; } return { t: 'g', k: j.k, c: j.c, res: null, x: j.x, y: j.y }; }
    return null;
  }
  H.pack = function (u) { var j = jobOf(u, null); return j ? (j.t === 'b' ? { t: 'b', x: j.x, y: j.y } : { t: 'g', k: j.k, c: j.c, x: j.x, y: j.y }) : undefined; };
  /* a woken villager picks his old work up again (he was saved as data, or his node was used up while he slept) */
  function reissue() {
    var st = PW.state(), ox = st.ox, oy = st.oy;
    units.forEach(function (u) {
      if (!u.job || u.dead) return; var j = u.job;
      if (u.order && u.order.type !== 'idle') { u.job = null; return; }
      var done = false;
      try {
        if (j.t === 'b') { var b = buildings.filter(function (q) { return !q.dead && !q.done && q.tx === j.x - ox && q.ty === j.y - oy; })[0]; if (b) { assignBuild(u, b); done = true; } }
        else {
          var jx = j.x - ox, jy = j.y - oy; if (jx < 0 || jy < 0 || jx >= MAP || jy >= MAP) return;   /* his work is still outside the window: he keeps the job */
          var r = j.k === 'farm' ? buildings.filter(function (q) { return q.type === 'farm' && !q.dead && q.done && Math.abs(q.cx - jx) < 1.6 && Math.abs(q.cy - jy) < 1.6; })[0] : null;
          if (!r && j.k !== 'farm') r = findResByKind(j.k, jx, jy, 14) || findResByKind(j.k, jx, jy, 28);
          if (!r && j.k === 'farm') r = buildings.filter(function (q) { return q.type === 'farm' && !q.dead && q.done && q.team === 0 && q.amt > 0 && !q.rest; }).sort(function (a, b2) { return Math.hypot(a.cx - jx, a.cy - jy) - Math.hypot(b2.cx - jx, b2.cy - jy); })[0];
          if (r) { setGather(u, r); done = true; }
        }
      } catch (_) {}
      if (done) u.job = null;
    });
  }

  /* ---------------------------------------------------------------- catch-up ---------------------------------------------------------------- */
  function simulate(parts, kn) {
    var rep = { gain: { w: 0, f: 0, g: 0, s: 0 }, built: 0, trained: 0 }, st = PW.state(), spd = (DEFS.vill && DEFS.vill.spd) || 2.4, GR = GATHER_RATE, GC = GATHER_CARRY;
    var nodes = [], drops = [], budget = new Map();   /* seconds a unit may still gather in pass 3: builders who finished already spent the whole interval, a unit trained mid-interval has only what was left (F5: no second credit for the same time) */
    parts.forEach(function (p) {
      (p.res || []).forEach(function (r) { if (!r.dead && r.amt > 0 && r.gx !== undefined) nodes.push({ o: r, x: r.gx + p.ox, y: r.gy + p.oy, k: r.kind, p: p }); });
      p.buildings.forEach(function (b) {
        if (b.dead || b.scenery) return;
        if (b.type === 'farm' && b.done && b.amt > 0) nodes.push({ o: b, x: b.cx + p.ox, y: b.cy + p.oy, k: 'farm', p: p });
        if (b.done && b.team === 0 && (b.type === 'tc' || b.type === 'woodyard' || b.type === 'mill' || b.type === 'mine')) drops.push({ x: b.cx + p.ox, y: b.cy + p.oy, type: b.type });
      });
    });
    function accepts(d, c) { return d.type === 'tc' || (c === 'w' && d.type === 'woodyard') || (c === 'f' && d.type === 'mill') || ((c === 'g' || c === 's') && d.type === 'mine'); }
    function nearestNode(x, y, kind, R) { var best = null, bd = R * R; for (var i = 0; i < nodes.length; i++) { var n = nodes[i]; if (n.gone || n.k !== kind || n.o.amt <= 0) continue; var d = (n.x - x) * (n.x - x) + (n.y - y) * (n.y - y); if (d < bd) { bd = d; best = n; } } return best; }
    function nearestDrop(x, y, c) { var best = null, bd = 1e12; for (var i = 0; i < drops.length; i++) { var d = drops[i]; if (!accepts(d, c)) continue; var q = (d.x - x) * (d.x - x) + (d.y - y) * (d.y - y); if (q < bd) { bd = q; best = d; } } return best; }
    function exhaust(n) { n.gone = true; n.o.amt = 0; if (n.p.live) { try { deplete(n.o); } catch (_) { n.o.dead = true; } } else { n.o.dead = true; n.p.dirty = true; } }
    function setJob(u, j) { u.job = j ? { t: 'g', k: j.k, c: j.c, x: j.x, y: j.y } : null; if (!u.order || u.order.type !== 'idle') { if (!(u.order && u.order.type === 'gather' && j && u.order.res && !u.order.res.dead && u.order.res.amt > 0)) u.order = { type: 'idle' }; } }
    function gatherFor(u, p, j, left) {
      if (!j || j.t !== 'g' || left <= 1e-6) return false;
      var ux = u.x + p.ox, uy = u.y + p.oy, c = j.c || KCT[j.k] || 'f', node = null, got = false;
      if (j.res) node = nodes.filter(function (n) { return n.o === j.res && !n.gone && n.o.amt > 0; })[0] || null;
      if (!node) node = nearestNode(ux, uy, j.k, kn.nodeR);
      while (left > 1e-6 && node) {
        var d = nearestDrop(node.x, node.y, c); if (!d) break;
        var dd = Math.max(0, Math.hypot(d.x - node.x, d.y - node.y) - 1.5), rate = GC / (GC / GR + 2 * dd / spd);
        var take = Math.min(rate * left, node.o.amt); node.o.amt -= take; rep.gain[c] += take; left -= take / rate; got = true;
        if (node.o.amt < 1e-6) { exhaust(node); node = nearestNode(node.x, node.y, j.k, kn.nodeR * 0.85); }
      }
      if (!node && left > 1e-6) { u.job = null; if (u.order && u.order.type === 'gather') u.order = { type: 'idle' }; }
      return got;
    }
    parts.sort(function (a, b) { return a.key < b.key ? -1 : a.key > b.key ? 1 : 0; });
    /* 1. builders: each adds dt / DEFS time of the structure; the crew of a finished building moves on to its work with the time that is left */
    parts.forEach(function (p) {
      var crews = [], us = p.units.slice().sort(function (a, b) { return a.id - b.id; });
      us.forEach(function (u) { var j = jobOf(u, p); if (j && j.t === 'b' && j.b && !j.b.done && !j.b.dead) { var e = crews.filter(function (c) { return c.b === j.b; })[0]; if (!e) crews.push(e = { b: j.b, us: [] }); e.us.push(u); } });
      crews.forEach(function (c) {
        var b = c.b, Tm = DEFS[b.type].t || 10, need = (1 - b.progress) * Tm / c.us.length, dt = p.dt;
        if (dt < need) { b.progress += dt * c.us.length / Tm; b.hp = Math.min(b.maxhp, b.maxhp * (0.3 + 0.7 * b.progress)); return; }
        var left = dt - need; c.us.forEach(function (u) { budget.set(u, 0); }); b.done = true; b.progress = 1; b.hp = b.maxhp; b.paidCost = null; rep.built++;
        if (p.live) { try { completeB(b); } catch (_) {} c.us.forEach(function (u) { gatherFor(u, p, jobOf(u, p), left); }); }
        else {
          if (b.type === 'farm' || b.type === 'woodyard' || b.type === 'mill' || b.type === 'mine') drops.push({ x: b.cx + p.ox, y: b.cy + p.oy, type: b.type });
          if (b.type === 'farm') nodes.push({ o: b, x: b.cx + p.ox, y: b.cy + p.oy, k: 'farm', p: p });
          var serves = DROP_SERVES[b.type];
          c.us.forEach(function (u) {
            var j = null;
            if (b.type === 'farm') j = { t: 'g', k: 'farm', c: 'f', res: b, x: b.cx, y: b.cy };
            else if (serves) { var bn = null; serves.forEach(function (k) { var n = nearestNode(b.cx + p.ox, b.cy + p.oy, k, 16); if (n && (!bn || (n.x - b.cx) * (n.x - b.cx) + (n.y - b.cy) * (n.y - b.cy) < (bn.x - b.cx) * (bn.x - b.cx) + (bn.y - b.cy) * (bn.y - b.cy))) bn = n; }); if (bn) j = { t: 'g', k: bn.k, c: KCT[bn.k] || 'f', res: bn.o, x: bn.o.gx, y: bn.o.gy }; }
            u.order = { type: 'idle' }; u.lastTask = null; setJob(u, j); if (j) gatherFor(u, p, j, left);
          });
        }
      });
    });
    st.dp = null; try { recalcPop(); } catch (_) {}
    /* 2. training queues: the same seconds, one after another. A building with Repeat on and an emptied queue keeps its leftover seconds for pass 4 */
    var rq = [];
    parts.forEach(function (p) {
      p.buildings.slice().sort(function (a, b) { return a.id - b.id; }).forEach(function (b) {
        if (b.dead || !b.done || b.team !== 0 || !b.queue) return;
        if (!b.queue.length) { if (b.rep) rq.push({ p: p, b: b, dt: p.dt }); return; }
        var dt = p.dt;
        while (b.queue.length && dt > 1e-9) {
          var q = b.queue[0], need = Math.max(0, q.total - q.t);
          if (dt < need) { q.t += dt; break; }
          if (q.type !== 'age' && !(root.PE_IMP && PE_IMP.isRes(q.type)) && !(popOf(0) < popCap[0])) { q.t = q.total; break; }          /* the house is full: it waits, as live */
          dt -= need; b.queue.shift();
          if (q.type === 'age') { try { advanceAge(0); } catch (_) {} continue; }
          if (root.PE_IMP && PE_IMP.isRes(q.type)) { try { PE_IMP.done(b, q); } catch (_) {} continue; }   // an Imperial upgrade / tech finished while away
          rep.trained++;
          if (p.live) { try { spawnFrom(b, q.type); } catch (_) {} } else { var su = spawnSleeper(p, b, q.type, nodes); budget.set(su, dt); }
        }
        if (b.rep && !b.queue.length) rq.push({ p: p, b: b, dt: dt });
      });
    });
    /* 3. gatherers */
    parts.forEach(function (p) {
      p.units.slice().sort(function (a, b) { return a.id - b.id; }).forEach(function (u) { var j = jobOf(u, p); if (j && j.t === 'g') gatherFor(u, p, j, budget.has(u) ? budget.get(u) : p.dt); });
      if (p.dirty && p.rec) { p.rec.res = (p.rec.res || []).filter(function (r) { return !r.dead; }); p.rec.buildings = p.rec.buildings.filter(function (b) { return !b.dead; }); }
    });
    /* 4. Repeat (owner 2026-11-21): a Town Center (or any trainer) with Repeat on keeps training by elapsed time within the food and the population room.
       Runs AFTER the gatherers, so these units gather nothing for the away time (no double credit, F5 is not made worse). */
    st.dp = null; try { recalcPop(); } catch (_) {}
    if (rq.length) {
      var seen = [], room = (popCap[0] || 0) - popOf(0);
      function countQ(b) { if (b.dead || b.team !== 0 || !b.queue || seen.indexOf(b) >= 0) return; seen.push(b); b.queue.forEach(function (q) { if (q.type !== 'age' && !(root.PE_IMP && PE_IMP.isRes(q.type))) room--; }); }
      parts.forEach(function (p) { p.buildings.forEach(countQ); }); buildings.forEach(countQ);
      rq.forEach(function (e) {
        var b = e.b, dt = e.dt;
        Object.keys(b.rep).sort().forEach(function (k) {
          var d = DEFS[k]; if (!d || dt <= 0 || (d.at && d.at !== b.type) || (d.minAge || 2) > AGE[0]) return;
          var plan = repeatPlan({ dt: dt, total: d.t, cost: d.cost, have: res[0], room: room });
          if (!plan.n && plan.part === null) return;
          Object.keys(plan.spent).forEach(function (c) { res[0][c] -= plan.spent[c]; });
          for (var i = 0; i < plan.n; i++) { rep.trained++; if (e.p.live) { try { spawnFrom(b, k); } catch (_) {} } else spawnSleeper(e.p, b, k, nodes); }
          room -= plan.n; dt -= plan.n * d.t;
          if (plan.part !== null) { b.queue.push({ type: k, t: plan.part, total: d.t }); room--; dt = 0; }
        });
      });
      st.dp = null; try { recalcPop(); } catch (_) {}
    }
    return rep;
  }
  /* PURE: how many units a repeating building trains in dt seconds. o = { dt, total (s per unit), cost {w,f,g,s}, have {w,f,g,s}, room (pop room), max }.
     Each unit is paid when queued: n = the most whole units that fit in the time, the stock (every cost resource) and the room, at most max (REPEAT_MAX).
     When the TIME is what stopped it and one more unit is affordable with room, that one is queued too and has `part` seconds done (0 < part < total),
     otherwise part is null (no food or no room: the building just waits, no progress is banked). spent = what the n units (and the part one) cost. */
  var REPEAT_MAX = 100;
  function repeatPlan(o) {
    var dt = +o.dt || 0, total = +o.total || 0, room = Math.floor(+o.room || 0), have = o.have || {}, cost = o.cost || {}, mx = o.max > 0 ? Math.min(o.max, REPEAT_MAX) : REPEAT_MAX;
    var out = { n: 0, part: null, spent: {} };
    if (!(dt > 0) || !(total > 0) || room < 1) return out;
    var byTime = Math.floor(dt / total + 1e-9), n = Math.min(byTime, room, mx), k;
    for (k in cost) if (cost[k] > 0) n = Math.min(n, Math.floor((have[k] || 0) / cost[k] + 1e-9));
    n = Math.max(0, n);
    var left = dt - n * total, more = n === byTime && n < room && n < mx && left > 1e-9;
    if (more) for (k in cost) if (cost[k] > 0 && (have[k] || 0) < cost[k] * (n + 1) - 1e-9) more = false;
    if (more) out.part = Math.min(left, total - 1e-6);
    var cnt = n + (out.part !== null ? 1 : 0);
    for (k in cost) if (cost[k] > 0) out.spent[k] = cost[k] * cnt;
    out.n = n; return out;
  }
  /* a trained unit appears beside its building, asleep (global coordinates, in the chunk record of the spot) */
  function spawnSleeper(p, b, type, nodes) {
    var st = PW.state(), CH = st.CH, n = b.sleepN = (b.sleepN || 0) + 1, sz = b.size, x = 0, y = 0, k, found = false;
    for (k = 0; k < 24 && !found; k++) {
      x = b.tx + sz + (k % 3) + (k > 8 ? 1 : 0); y = b.ty + (((k / 3) | 0) % (sz + 1)) - (k > 8 ? 1 : 0) + (n % 2);
      var cx = Math.floor(x / CH), cy = Math.floor(y / CH); if (x < 1 || y < 1 || x >= st.G - 1 || y >= st.G - 1) continue; PW.ensure(st, cx, cy);
      var gi = y * st.G + x; if (st.T[gi] >= 2 || (st.FL[gi] & 4)) continue;
      found = !p.buildings.some(function (o) { return !o.dead && x >= o.tx && x < o.tx + o.size && y >= o.ty && y < o.ty + o.size; });
    }
    if (!found) { x = b.tx + sz; y = b.ty + sz; }
    var u = mkUnit(0, type, 0, 0); var i = units.indexOf(u); if (i >= 0) units.splice(i, 1);
    u.x = x + 0.5; u.y = y + 0.5; u.lx = u.x; u.ly = u.y; u.dx = u.x; u.dy = u.y;
    if (type === 'vill') { var bn = null, bd = 144; nodes.forEach(function (q) { if (q.gone || q.o.amt <= 0 || q.k === 'farm') return; var d = (q.x - u.x) * (q.x - u.x) + (q.y - u.y) * (q.y - u.y); if (d < bd) { bd = d; bn = q; } }); if (bn) u.job = { t: 'g', k: bn.k, c: KCT[bn.k] || 'f', x: bn.o.gx, y: bn.o.gy }; }
    PW.recOf(Math.floor(u.x / CH) + ',' + Math.floor(u.y / CH)).units.push(u);
    (p.units || []).push(u);
    return u;
  }

  /* Owner (2026-11-20): while you are away everything your village earns simply goes into the GOLD stockpile. Food, wood and stone are valued at the
     market's sell price (mktSell, gold per 100) and added as gold; the raw gains are kept in rep.raw for the tests and the report. */
  function stock(rep) {
    rep.raw = { w: rep.gain.w, f: rep.gain.f, g: rep.gain.g, s: rep.gain.s };
    var gold = rep.gain.g + ['w', 'f', 's'].reduce(function (a, c) { var v = rep.gain[c] || 0; return a + v * (typeof mktSell === 'function' ? mktSell(c) : 50) / 100; }, 0);
    gold = Math.floor(gold + 1e-9); rep.gold = gold; rep.gain = { w: 0, f: 0, g: gold, s: 0 };
    if (gold > 0) res[0].g += gold;
    return rep;
  }
  function announce(rep) {
    var tot = rep.gold || 0;
    try {
      if (tot >= KN().toastMin) toast(T('Your village earned {0} gold while you were away', tot));
      if (rep.built || rep.trained) toast(T('While you were away: {0} built, {1} trained', rep.built, rep.trained));
    } catch (_) {}
  }
  /* the sleeping chunks of the player, caught up by their sleep time; called by window.js just before chunks wake. force = {key: seconds} for tests */
  function catchUpAll(entering, force) {
    var st = PW.state(), kn = KN(), parts = [], keys = Array.from(st.dormant.keys()).sort(), t0 = now(), ent = {};
    entering.forEach(function (k) { ent[k] = 1; });
    var trig = entering.some(function (k) { var r = st.dormant.get(k); return r && r.t !== undefined && (r.units.some(function (u) { return u.team === 0; }) || r.buildings.some(function (b) { return b.team === 0 && !b.scenery; })); });
    if (trig || force) {
      keys.forEach(function (k) {
        var r = st.dormant.get(k); if (!r || r.t === undefined) return;
        var dt = force !== undefined && force !== null ? force : Math.min(kn.capGameS, Math.max(0, (typeof time === 'number' ? time : 0) - r.t)) + (r.off || 0);
        if (dt < kn.minAwayS) return;
        var mine = r.units.filter(function (u) { return u.team === 0 && !u.dead; }), blds = r.buildings.filter(function (b) { return !b.dead; });
        if (!mine.length && !blds.some(function (b) { return b.team === 0 && !b.scenery; })) return;
        parts.push({ rec: r, key: k, dt: dt, units: mine, buildings: blds, res: r.res || [], ox: 0, oy: 0, live: false });
      });
    }
    var rep = null;
    if (parts.length) { rep = stock(simulate(parts, kn)); rep.secs = parts.reduce(function (m, p) { return Math.max(m, p.dt); }, 0); H.last = rep; H.stats.runs++; announce(rep); }
    var tn = typeof time === 'number' ? time : 0;
    keys.forEach(function (k) { var r = st.dormant.get(k); if (!r) return; if (ent[k]) { r.t = undefined; r.off = 0; } else if (parts.some(function (p) { return p.rec === r; })) { r.t = tn; r.off = 0; } });
    H.stats.ms += now() - t0; return rep;
  }
  H.beforeWake = function (entering) { return catchUpAll(entering); };
  /* test hook: catch every sleeping chunk up by `secs` seconds at once */
  H.repeatPlan = repeatPlan;
  H.catchUp = function (secs) { return catchUpAll([], secs); };

  /* the app was closed for `sec` wall seconds: the live village and the sleepers earn their share when it opens again */
  H.offline = function (sec) {
    var kn = KN(), st = PW.state(); sec = clampn(sec || 0, 0, kn.offlineCapS) * kn.offlineScale; if (sec < kn.minAwayS) return null;
    st.dormant.forEach(function (r) { if (r.t !== undefined) r.off = (r.off || 0) + sec; });
    var part = { rec: null, key: '~live', dt: sec, units: units.filter(function (u) { return u.team === 0 && !u.dead && !u.garrisoned; }), buildings: buildings.filter(function (b) { return !b.scenery && !b.dead; }), res: resources, ox: st.ox, oy: st.oy, live: true };
    var rep = stock(simulate([part], kn)); rep.secs = sec; rep.offline = true; H.last = rep; announce(rep); return rep;
  };

  /* ---------------------------------------------------------------- the marching party ---------------------------------------------------------------- */
  function okTile(st, gx, gy) {
    gx = Math.floor(gx); gy = Math.floor(gy); if (gx < 1 || gy < 1 || gx >= st.G - 1 || gy >= st.G - 1) return false;
    PW.ensure(st, Math.floor(gx / st.CH), Math.floor(gy / st.CH)); var gi = gy * st.G + gx; return st.T[gi] < 2 && !(st.FL[gi] & 4);
  }
  function inWindow(st, x, y) { return x >= st.ox + 1 && y >= st.oy + 1 && x < st.ox + MAP - 1 && y < st.oy + MAP - 1; }
  function centre(list) { var x = 0, y = 0; list.forEach(function (u) { x += u.x; y += u.y; }); return { x: x / list.length, y: y / list.length }; }
  /* the group becomes the party: its units are asleep in their chunk records and walk on from there */
  /* A unit of the home village (near the Town Center) does not join the marching party: workers (gatherer, builder, farmer) near home never join it: they keep their order, asleep in
     their chunk, and work on in the catch-up; without a long walk idle villagers near home stay too. Owner bug 2026-11-21: Home turned every
     villager the shift parked into 'the party' with a wiped order, so they stood idle as untouchable ghosts. */
  function worker(u) { var o = u.order; return !!(u.job || (o && (o.type === 'gather' || o.type === 'build'))); }
  function resident(u, hm, goal) { return !!hm && Math.hypot(u.x - hm.x, u.y - hm.y) < K.homeR && (worker(u) || (!goal && u.type === 'vill')); }
  H.leave = function (list, goal) {
    var st = PW.state(), R0 = root.PE_ROAM, hm = R0 && R0.home, sleepers = list.filter(function (u) { return !u.dead && units.indexOf(u) < 0 && !resident(u, hm, goal) && !(u.sc && u.sc.m); });   /* a scout on his own mission has his own driver (scout.js) */ if (!sleepers.length) { if (H.away && H.away.auto) return H.away; H.away = null; return null; }   /* (a party onShift made for the soldiers a shift left behind stays) */
    var prev = H.away;   /* a party that onShift already made for the soldiers a shift left behind: this one joins it (nobody is dropped) */
    if (prev) { prev.units.forEach(function (u) { if (!u.dead && units.indexOf(u) < 0 && sleepers.indexOf(u) < 0) sleepers.push(u); }); if (!goal && prev.goal) goal = prev.goal; }
    var c = centre(sleepers);
    sleepers.forEach(function (u) { u.order = { type: 'idle' }; u.path = null; u.job = null; u.lastTask = null; u.nT = 0; });
    H.away = { units: sleepers, x: c.x, y: c.y, goal: goal ? { x: goal.x, y: goal.y } : null, arrived: false, stall: 0, t0: typeof time === 'number' ? time : 0, acc: 0, lastD: 1e9 };
    return H.away;
  };
  var lastT = 0;
  H.tick = function () {
    var a = H.away, tn = typeof time === 'number' ? time : 0, dt = tn - lastT; lastT = tn; if (dt <= 0 || dt > 2) dt = dt > 2 ? 0.05 : 0;
    if (!a || !on()) return;
    a.units = a.units.filter(function (u) { return !u.dead; }); if (!a.units.length) { H.away = null; return; }
    var st = PW.state();
    /* a unit that is live again (the window came back to the party) ends the party */
    if (a.units.some(function (u) { return units.indexOf(u) >= 0; }) || inWindow(st, a.x, a.y)) { H.wake(); return; }
    if (!a.goal || dt <= 0) return;
    a.acc += dt; if (a.acc < 0.2) return; dt = a.acc; a.acc = 0;
    var R = root.PE_ROAM, spd = 99; a.units.forEach(function (u) { spd = Math.min(spd, (DEFS[u.type] && DEFS[u.type].spd) || 2.4); });
    var step = spd * KN().march * dt, vx = a.goal.x - a.x, vy = a.goal.y - a.y, L = Math.hypot(vx, vy);
    if (L < 2.5) { a.goal = null; a.arrived = true; try { toast(T('Your group has arrived. Tap Back to group.')); } catch (_) {} return; }
    var ux = vx / L, uy = vy / L, ANG = [0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9, 1.3, -1.3, 1.8, -1.8, 2.4, -2.4], moved = false, nx = a.x, ny = a.y;
    for (var k = 0; k < ANG.length; k++) {
      var cs = Math.cos(ANG[k]), sn = Math.sin(ANG[k]), tx = a.x + (ux * cs - uy * sn) * Math.min(step, L), ty = a.y + (ux * sn + uy * cs) * Math.min(step, L);
      if (okTile(st, tx, ty)) { nx = tx; ny = ty; moved = true; break; }
    }
    if (!moved) { a.stall += dt; if (a.stall > 14) { a.goal = null; try { toast(T('No way through there: the group stopped')); } catch (_) {} } return; }
    var d = Math.hypot(a.goal.x - nx, a.goal.y - ny); if (d < a.lastD - 3) { a.lastD = d; a.stall = 0; } else a.stall += dt; if (a.stall > 14) { a.goal = null; try { toast(T('No way through there: the group stopped')); } catch (_) {} return; }
    var dx = nx - a.x, dy = ny - a.y; a.x = nx; a.y = ny;
    a.units.forEach(function (u) { PW.moveUnit(u, u.x + dx, u.y + dy); });
    if (R && inWindow(st, a.x, a.y)) H.wake();
  };
  /* the party is real again: its units become live units of the window, the long walk (if any) goes on with them */
  H.wake = function (select) {
    var a = H.away, R = root.PE_ROAM, st = PW.state(); if (!a) return false;
    var list = a.units.filter(function (u) { return !u.dead; }), asleep = list.filter(function (u) { return units.indexOf(u) < 0; });
    if (asleep.length) PW.wakeUnits(asleep);
    list.forEach(function (u) { if (u.x < 1.5 || u.y < 1.5 || u.x > MAP - 2 || u.y > MAP - 2) { u.x = clampn(u.x, 1.5, MAP - 2.5); u.y = clampn(u.y, 1.5, MAP - 2.5); u.lx = u.x; u.ly = u.y; } });
    var goal = a.goal; H.away = null;
    if (select) selection = list.slice();
    if (R && goal && R.resumeWalk) R.resumeWalk(goal, list);
    try { refreshPanel(true); } catch (_) {}
    return list.length;
  };
  H.position = function () { var a = H.away; return a ? { x: a.x, y: a.y, goal: a.goal, arrived: a.arrived, n: a.units.length } : null; };
  H.stop = function () { if (H.away && H.away.goal) { H.away.goal = null; return true; } return false; };
  H.sendTo = function (gx, gy) { if (!H.away) return false; H.away.goal = { x: gx, y: gy }; H.away.arrived = false; H.away.stall = 0; H.away.lastD = 1e9; return true; };

  /* Owner bug 2026-11-21: 'my knights disappeared' when I built a second castle. Any shift (the window follows the SELECTED group: the villagers building the castle, a tapped
     ghost, the Idle button) parked the soldiers that were not in that group as plain sleepers: no party, no 'Back to group', a few pale dots. Now every soldier a shift leaves
     behind (window.js parked.own) becomes the marching party with no goal, when no soldier of yours is left in view: it stands where it is, the chip and the minimap find it, and it wakes when the window comes back. */
  function autoParty(po) {
    var R0 = root.PE_ROAM, list = po.filter(function (u) { return !u.dead && units.indexOf(u) < 0 && u.type !== 'vill' && !u.sc && !worker(u); }); if (!list.length) return;
    /* Soldiers still in view mean nothing to find -- but only while they stand WITH the sleepers. One knight who
       chased a raider into the new window used to veto the whole party, and the ten men left behind then had no
       chip and no way back (owner bug 2026-11-21, the disappearing knights). A live soldier further off than a
       clump's reach is not standing with them, so the sleepers still become the party. */
    var live = units.filter(function (u) { return u.team === 0 && !u.dead && !u.garrisoned && u.type !== 'vill' && !u.sc; });
    if (live.length) { var c0 = centre(list); if (live.every(function (u) { return Math.hypot(u.x - c0.x, u.y - c0.y) < 12; })) return; }
    var goal = null; if (R0 && R0.goal && R0.walkers && R0.walkers.some(function (u) { return list.indexOf(u) >= 0; })) { goal = { x: R0.goal.x, y: R0.goal.y }; R0.goal = null; R0.gw = null; R0.walkers = null; }   /* its long walk goes on */
    if (!H.leave(list, goal)) return; H.away.auto = true;
    if (!H.homing) try { toast(T('Your army stayed behind. Tap Back to group.')); } catch (_) {}
  }
  H.onShift = function () {
    idleT = -9;   /* the idle tally of the sleepers is recounted */
    var st = PW.state(), lr = st && st.log && st.log[st.log.length - 1], po = lr && lr.parked && lr.parked.own; if (lr && lr.parked) delete lr.parked.own;
    var a = H.away; if (a) { if (a.units.some(function (u) { return units.indexOf(u) >= 0; })) H.wake(); }
    else if (po && po.length && KN().autoParty !== false && on()) autoParty(po);
    reissue();
  };

  /* ---------------------------------------------------------------- save / restore ---------------------------------------------------------------- */
  H.exportState = function () {
    var a = H.away; return { v: 1, savedAt: Date.now(), away: a ? { ids: a.units.map(function (u) { return u.id; }), x: a.x, y: a.y, goal: a.goal, arrived: a.arrived } : null };
  };
  H.restore = function (o) {
    H.away = null; if (!o || o.v !== 1) return;
    if (o.away && o.away.ids) {
      var st = PW.state(), ids = {}, list = []; o.away.ids.forEach(function (i) { ids[i] = 1; });
      st.dormant.forEach(function (r) { r.units.forEach(function (u) { if (ids[u.id]) list.push(u); }); });
      if (list.length) H.away = { units: list, x: o.away.x, y: o.away.y, goal: o.away.goal, arrived: !!o.away.arrived, stall: 0, t0: 0, acc: 0, lastD: 1e9 };
    }
    lastT = typeof time === 'number' ? time : 0;
    if (o.savedAt && isFinite(o.savedAt)) { var sec = (Date.now() - o.savedAt) / 1000; if (sec > 5) H.offline(sec); }
  };

  /* ---------------------------------------------------------------- ghosts: the sleeping village, read-only ---------------------------------------------------------------- */
  var PB = new WeakMap(), PU = new WeakMap(), outB = [], outU = [];
  H.ghostB = function (L, R, T0, B, zoom) {
    outB.length = 0; if (!K.ghost || zoom < K.ghostZoom || !on()) return outB;
    var st = PW.state(), ox = st.ox, oy = st.oy;
    st.dormant.forEach(function (rec) {
      for (var i = 0; i < rec.buildings.length; i++) {
        var b = rec.buildings[i]; if (b.dead || b.scenery || b.team !== 0) continue;
        var cx = b.tx + b.size / 2 - ox, cy = b.ty + b.size / 2 - oy, sx = (cx - cy) * TW2, sy = (cx + cy) * TH2;
        if (sx < L - 120 || sx > R + 120 || sy < T0 - 120 || sy > B + 160) continue;
        var p = PB.get(b); if (!p) { p = Object.create(b); PB.set(b, p); }
        p.tx = b.tx - ox; p.ty = b.ty - oy; p.cx = cx; p.cy = cy; p.gx = cx; p.gy = cy; p.ghostHome = true; outB.push(p);
      }
    });
    return outB;
  };
  H.ghostU = function (L, R, T0, B, zoom) {
    outU.length = 0; if (!K.ghost || zoom < K.ghostZoom || !on()) return outU;
    var st = PW.state(), ox = st.ox, oy = st.oy;
    st.dormant.forEach(function (rec) {
      for (var i = 0; i < rec.units.length; i++) {
        var u = rec.units[i]; if (u.dead || u.team !== 0 || u.garrisoned) continue;
        var x = u.x - ox, y = u.y - oy, sx = (x - y) * TW2, sy = (x + y) * TH2; if (sx < L || sx > R || sy < T0 || sy > B) continue;
        var p = PU.get(u); if (!p) { p = Object.create(u); PU.set(u, p); }
        p.x = x; p.y = y; p.lx = x; p.ly = y; p.moving = false; p.path = null; p.order = { type: 'idle' }; p.ghostHome = true; outU.push(p);
      }
    });
    return outU;
  };
  /* the player's sleeping UNITS (the ghosts the renderer draws, the marching party): fn(u) for each, u in GLOBAL tile coordinates. The fog of war (endless.js) gives them sight:
     you see your own people, asleep or not (owner 2026-11-21). Sleeping buildings give none (the remembered, dimmed ground stays). */
  H.eachSleeper = function (fn) {
    if (!K.ghost || !on()) return 0; var n = 0;
    PW.state().dormant.forEach(function (rec) { for (var i = 0; i < rec.units.length; i++) { var u = rec.units[i]; if (u.dead || u.team !== 0 || u.garrisoned) continue; fn(u); n++; } });
    return n;
  };
  /* the player's sleeping BUILDINGS (finished or sites), fn(b, gx, gy), the centre in GLOBAL tiles: they see too (owner 2026-11-21: anywhere I have buildings I have line of sight) */
  H.eachSleeperB = function (fn) {
    if (!K.ghost || !on()) return 0; var n = 0;
    PW.state().dormant.forEach(function (rec) { for (var i = 0; i < rec.buildings.length; i++) { var b = rec.buildings[i]; if (b.dead || b.scenery || b.team !== 0) continue; fn(b, b.tx + b.size / 2, b.ty + b.size / 2); n++; } });
    return n;
  };
  /* a point of the home village for the minimap and the tests: where its Town Center sleeps or stands */
  H.homeAsleep = function () {
    var st = PW.state(), n = 0; st.dormant.forEach(function (r) { r.buildings.forEach(function (b) { if (!b.dead && b.team === 0 && !b.scenery) n++; }); }); return n;
  };

  /* ---------------------------------------------------------------- waking a sleeper on demand ---------------------------------------------------------------- */
  /* A ghost of your own villager is never a dead end: tapping it, boxing it, or the Idle button brings the window to it (one chunk shift, the camera keeps the same
     world spot), the village is caught up as for any wake, and the unit is a real, selectable unit with the order he kept. */
  function originFor(st, gx, gy) { var CH = st.CH, lim = Math.floor((st.G - MAP) / CH) * CH; return [clampn(Math.round((gx - MAP / 2) / CH) * CH, 0, lim), clampn(Math.round((gy - MAP / 2) / CH) * CH, 0, lim)]; }
  H.originFor = function (gx, gy) { return originFor(PW.state(), gx, gy); };
  H.pull = function (list) {
    if (!on()) return [];
    var st = PW.state(); list = list.filter(function (u) { return u && !u.dead && units.indexOf(u) < 0; }); if (!list.length) return [];
    var a = list[0], cl = list.filter(function (u) { return Math.hypot(u.x - a.x, u.y - a.y) < st.CH; }), cx = 0, cy = 0;
    cl.forEach(function (u) { cx += u.x; cy += u.y; }); cx /= cl.length; cy /= cl.length;
    var o = originFor(st, cx, cy); if (st.ox !== o[0] || st.oy !== o[1]) PW.shiftTo(o[0], o[1]);
    return list.filter(function (u) { return units.indexOf(u) >= 0; });
  };
  function ghostsOf() { return H.ghostU(-1e7, 1e7, -1e7, 1e7, typeof zoom === 'number' ? zoom : 1); }
  function srcOf(p) { return Object.getPrototypeOf(p); }
  /* the ghost under a tap (the same body box as unitAtScreen); wakes it and returns the live unit, else null */
  H.pickGhost = function (px, py) {
    if (!on() || !K.ghost) return null;
    var w = scr2wS(px, py), best = null, bd = 1e9;
    ghostsOf().forEach(function (g) { var q = w2s(g.x, g.y), dx = w[0] - q[0], dy = w[1] - q[1]; if (Math.abs(dx) < 10 && dy < 5 && dy > -38) { var d = dx * dx + (dy + 16) * (dy + 16); if (d < bd) { bd = d; best = g; } } });
    if (!best) return null; var u = srcOf(best); var live = H.pull([u]); return live.length ? live[0] : null;
  };
  /* the ghosts inside a screen box (rubber band): woken together when one chunk shift can hold them */
  H.pullBox = function (x0, y0, x1, y1) {
    if (!on() || !K.ghost) return 0;
    var list = []; ghostsOf().forEach(function (g) { var q = w2s(g.x, g.y), px = (q[0] - camX) * zoom + cw / 2, py = (q[1] - camY) * zoom + ch / 2; if (px >= x0 && px <= x1 && py >= y0 && py <= y1) list.push(srcOf(g)); });
    H.boxB = [];
    ghostsB().forEach(function (g) { var q = w2s(g.cx, g.cy), px = (q[0] - camX) * zoom + cw / 2, py = (q[1] - camY) * zoom + ch / 2; if (px >= x0 && px <= x1 && py >= y0 && py <= y1) H.boxB.push(srcOf(g)); });
    var n = list.length ? H.pull(list).length : 0, bl = H.boxB.slice(); H.boxB = [];
    if (bl.length) { var o = originFor(PW.state(), bl[0].tx + bl[0].size / 2, bl[0].ty + bl[0].size / 2), st = PW.state(), near = bl.filter(function (b2) { return Math.hypot(b2.tx - bl[0].tx, b2.ty - bl[0].ty) < st.CH; }); if (near.length) { var c0 = near.reduce(function (a, b2) { return [a[0] + b2.tx, a[1] + b2.ty]; }, [0, 0]); o = originFor(st, c0[0] / near.length, c0[1] / near.length); if (st.ox !== o[0] || st.oy !== o[1]) shiftKeeping(st, o); if (PW.wakeBuildings) PW.wakeBuildings(near); H.boxB = near.filter(function (b2) { return buildings.indexOf(b2) >= 0; }); } }
    return n + H.boxB.length;
  };
  /* ---- sleeping BUILDINGS of the player (owner bug 2026-11-21: the Town Center drawn by the ghost renderer could not be clicked) ---- */
  /* one window shift onto a building; the group that was awake and is left behind becomes the marching party (as the Home view does), its long walk goes on */
  function shiftKeeping(st, o) {
    var R0 = root.PE_ROAM, g = PW.group().slice(), goal = R0 && R0.goal ? { x: R0.goal.x, y: R0.goal.y } : null, had = !!H.away;
    if (R0) { R0.goal = null; R0.gw = null; R0.walkers = null; }
    H.homing = true; try { PW.shiftTo(o[0], o[1]); } finally { H.homing = false; }   /* Home / tap flows: onShift stays quiet, the leave below speaks */
    if (!had && g.length) {
      var live = g.filter(function (u) { return units.indexOf(u) >= 0; });
      if (live.length < g.length) H.leave(g, goal);
      else if (goal && R0) { R0.goal = goal; R0.walkers = live; R0.need = true; }
    }
  }
  H.pullBld = function (b) {
    if (!on() || !b || b.dead) return null;
    if (buildings.indexOf(b) >= 0) return b;
    var st = PW.state(), o = originFor(st, b.tx + b.size / 2, b.ty + b.size / 2);
    if (st.ox !== o[0] || st.oy !== o[1]) shiftKeeping(st, o);
    if (buildings.indexOf(b) < 0 && PW.wakeBuildings) PW.wakeBuildings([b]);   /* a building that straddles chunks is not woken by the shift itself */
    return buildings.indexOf(b) >= 0 ? b : null;
  };
  function ghostsB() { return H.ghostB(-1e7, 1e7, -1e7, 1e7, typeof zoom === 'number' ? zoom : 1); }
  /* the ghost building under a screen point (the footprint and the roof, as entityAt does for live buildings); the frontmost one */
  function ghostBAt(px, py) {
    if (!on() || !K.ghost) return null;
    var w = scr2wS(px, py), wx = (w[0] / TW2 + w[1] / TH2) / 2, wy = (w[1] / TH2 - w[0] / TW2) / 2, best = null, bd = -1e9;
    ghostsB().forEach(function (g) {
      var k = (g.hh || 32) / 32, hit = (wx > g.tx - 0.3 && wx < g.tx + g.size + 0.3 && wy > g.ty - 0.3 && wy < g.ty + g.size + 0.3) || (wx > g.tx - 0.3 - k && wx < g.tx + g.size + 0.3 - k && wy > g.ty - 0.3 - k && wy < g.ty + g.size + 0.3 - k);
      if (hit && g.tx + g.ty > bd) { bd = g.tx + g.ty; best = g; }
    });
    return best;
  }
  H.hoverGhostB = function (px, py) { return !!ghostBAt(px, py); };
  H.pickGhostB = function (px, py) { var g = ghostBAt(px, py); return g ? H.pullBld(srcOf(g)) : null; };
  /* idle villagers of yours that sleep (no order, no job, not walking with the party): the Idle counter counts them, the Idle button wakes them */
  var idleT = -9, idleN = 0;
  H.idleList = function () {
    var st = PW.state(), out = [], a = H.away && H.away.units; if (!st) return out;
    st.dormant.forEach(function (r) { for (var i = 0; i < r.units.length; i++) { var u = r.units[i]; if (u.team === 0 && u.type === 'vill' && !u.dead && !u.garrisoned && u.order && u.order.type === 'idle' && !u.job && !(a && a.indexOf(u) >= 0)) out.push(u); } });
    return out;
  };
  H.idleAsleep = function () { var tn = typeof time === 'number' ? time : 0; if (tn - idleT > 0.5 || tn < idleT) { idleT = tn; idleN = on() ? H.idleList().length : 0; } return idleN; };

  /* ---------------------------------------------------------------- RAIDS ON THE HOME VILLAGE: the pure resolver (docs/RAIDS.md) ---------------------------------------------------------------- */
  /* Slice D2. The raid scheduler, the live raiders and the UI are raid.js (PE_RAID); this is the part that has to be deterministic and testable: given what the village
     defends with and what the raid brings, what is the outcome? No engine globals but DEFS (read for the unit power), no randomness, inputs sorted by id.
     Every knob lives in PE_OW.econ.tune.raid<Key> (RAID_K below holds the defaults; H.raidTune() merges the overrides). */
  var RAID_K = {
    enabled: true, intervalMin: 6, warnSec: 75, cooldownMin: 8, reach: 30, firstP: 1, pBase: 0.3, pAge: 0.1, pPop: 0.0015, pMax: 0.85,   /* when: roll every intervalMin, P rises gently with Age and pop */
    maxStrength: 1.25, minDef: 30, minMen: 3, firstMaxMen: 6, maxMen: 40, ageMul: 0.15, popMul: 0.005, safeRaids: 2,                       /* who: raid power <= maxStrength x max(defence, minDef) */
    tcBase: 30, wallV: 0.6, gateV: 1, stakeV: 0.3, wallCap: 24, towerV: 14, garrisonV: 3, castleV: 50, defR: 45,                            /* defence value */
    repelRatio: 0.9, breachRatio: 1.6, lootCapPct: 0.15, lootCapGold: 250, breachPct: 0.25, breachGold: 450, bountyPerPower: 0.8, bountyMax: 120,
    hitPartial: 0.25, hitBreach: 0.4, hpFloor: 0.2, liveMaxS: 150, startDist: 48
  };
  H.RAID_K = RAID_K;
  H.raidTune = function (over) {
    var t = root.PE_OW && root.PE_OW.econ && root.PE_OW.econ.tune, o = Object.assign({}, RAID_K);
    [t, over].forEach(function (src) { if (!src) return; Object.keys(RAID_K).forEach(function (k) { var v = src['raid' + k.charAt(0).toUpperCase() + k.slice(1)]; if (v !== undefined && v !== null && (typeof v === typeof RAID_K[k])) o[k] = v; }); });
    return o;
  };
  var P_FALL = { vill: 10, swords: 29, archer: 14, pike: 19, hob: 18, knight: 46, mxbow: 20, mlong: 19, mhc: 27, jn: 20 };
  /* power of one unit: sqrt(hp x damage per second), from DEFS (a man-at-arms 29, an archer 14, a knight 46) */
  function unitPower(type) {
    var d = typeof DEFS !== 'undefined' ? DEFS[type] : null;
    if (d && d.hp && d.atk === 0) return 0;                                              /* a monk has no attack: he adds nothing to a defence (monk.js) */
    if (d && d.hp && d.atk) return Math.sqrt(d.hp * d.atk / (d.cdr || 1));
    return P_FALL[type] || 15;
  }
  H.raidUnitPower = unitPower;
  function rosterPower(r) { var p = 0; Object.keys(r || {}).sort().forEach(function (k) { p += unitPower(k) * Math.max(0, r[k] | 0); }); return p; }
  H.raidRosterPower = rosterPower;
  /* what the village defends with, as ONE number: a Town Center baseline, walls / gates / stakes (capped), towers and castles, the men garrisoned inside, and the soldiers at home */
  function raidDefenceValue(d, k) {
    d = d || {}; k = k || RAID_K;
    var walls = Math.min(k.wallCap, (d.walls | 0) * k.wallV + (d.gates | 0) * k.gateV + (d.stakes | 0) * k.stakeV);
    return (d.tc === 0 ? k.tcBase * 0.5 : k.tcBase) + walls + (d.towers | 0) * k.towerV + (d.castles | 0) * k.castleV + (d.garrison | 0) * k.garrisonV + rosterPower(d.soldiers);
  }
  H.raidDefenceValue = raidDefenceValue;
  var RAID_HIT = { farm: 1, house: 1, woodyard: 1, mill: 1, mine: 1, market: 1, barracks: 1, stable: 1, siege: 1 };
  /* PURE. defence = { tc, walls, gates, stakes, towers, castles, garrison, soldiers {type: n}, gold, buildings [{id, type, hp, maxhp, d}] }  (d = tiles from the Town Center)
     raid = { n (the raid's number, 1 for the first), roster {type: n} }.  Returns { outcome 'repelled' | 'partial' | 'breached', ratio, def, str, gold (stolen), bounty, dmg [{id, hp}], destroyed [] }.
     ratio = raid power / defence. Repelled below repelRatio (the raiders are destroyed, a small bounty); partial up to breachRatio (up to lootCapPct of the gold, at most lootCapGold, 1-2 outlying
     buildings damaged); breached above (up to breachPct / breachGold, 2-5 buildings damaged). The first safeRaids raids can never be breached. Damage only lowers hp (never below hpFloor of the
     maximum), nothing is deleted and the Town Center is never touched; gold never goes negative. A pure function: the same inputs always give the same answer, whatever the list order. */
  H.raidResolve = function (defence, raid, tune) {
    var k = Object.assign({}, RAID_K, tune || {}), d = defence || {}, r = raid || {}, def = raidDefenceValue(d, k), str = rosterPower(r.roster) * (r.pm > 0 ? r.pm : 1), ratio = str / Math.max(1e-6, def), n = r.n | 0;
    var out = { outcome: 'repelled', ratio: ratio, def: def, str: str, gold: 0, bounty: 0, dmg: [], destroyed: [] };
    var gold = Math.max(0, Math.floor(d.gold || 0)), f = 0;
    if (ratio < k.repelRatio) { out.bounty = Math.min(k.bountyMax, Math.round(str * k.bountyPerPower)); return out; }
    if (ratio >= k.breachRatio && n > k.safeRaids) out.outcome = 'breached'; else out.outcome = 'partial';
    var pct, cap, hit, cnt;
    if (out.outcome === 'partial') {
      f = Math.min(1, (ratio - k.repelRatio) / (k.breachRatio - k.repelRatio)); pct = k.lootCapPct * (0.3 + 0.7 * f); cap = k.lootCapGold * (0.3 + 0.7 * f); hit = k.hitPartial; cnt = 1 + Math.floor(f * 2 + 1e-9);
    } else {
      var g = Math.min(1, ratio - k.breachRatio); pct = k.lootCapPct + (k.breachPct - k.lootCapPct) * g; cap = k.lootCapGold + (k.breachGold - k.lootCapGold) * g; hit = k.hitBreach; cnt = 2 + Math.min(3, Math.floor(ratio - k.breachRatio + 1e-9));
    }
    out.gold = Math.max(0, Math.min(gold, Math.floor(gold * pct), Math.floor(cap)));
    var cands = (d.buildings || []).filter(function (b) { return b && RAID_HIT[b.type] && b.maxhp > 0 && b.hp > b.maxhp * k.hpFloor + 1e-6; }).slice().sort(function (a, b) { return (b.d - a.d) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); });
    cands.slice(0, cnt).forEach(function (b) { out.dmg.push({ id: b.id, hp: Math.max(b.maxhp * k.hpFloor, b.hp - b.maxhp * hit) }); });
    return out;
  };
})(typeof self !== 'undefined' ? self : this);
